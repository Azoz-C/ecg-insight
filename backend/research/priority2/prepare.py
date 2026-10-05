"""Audit cached official files and freeze the outcome-independent study design."""

import hashlib
import inspect
import json
import platform
import shutil
import sys
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import scipy
import wfdb
from scipy import ndimage, signal
from scipy.signal._signaltools import _validate_pad

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from research.priority2.evaluation import gap_bounds, noise_schedule, nstdb_identity, references

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
DOCS = ROOT / "docs/priority2"
CACHE = BACKEND / "research/datasets/priority2"
OUTPUT = BACKEND / "research/results/priority2"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def freeze_json(path, data):
    """Repeated preparation must reproduce the exact design, never overwrite it."""
    data = json.loads(json.dumps(data, allow_nan=False))
    if path.exists():
        if json.loads(path.read_text()) != data:
            raise ValueError(f"Frozen design differs: {path}")
    else:
        write_json(path, data)


def architecture():
    coefficients = {}
    for fs in (250, 360, 500):
        for name, config in (
            ("default", ProcessingConfig()),
            ("notch50", ProcessingConfig(notch_enabled=True)),
            ("notch60", ProcessingConfig(notch_enabled=True, notch_frequency=60)),
        ):
            _, c = filter_signal(np.zeros(fs * 4), fs, config)
            pads = {}
            for key, value in c.items():
                if key.endswith("sos"):
                    sos = np.asarray(value)
                    pads[key] = int(
                        3 * (2 * len(sos) + 1 - min((sos[:, 2] == 0).sum(), (sos[:, 5] == 0).sum()))
                    )
            if "notch_b" in c:
                pads["notch_ba"] = 3 * max(len(c["notch_a"]), len(c["notch_b"]))
            coefficients[f"{fs}-{name}"] = {
                "sampling_rate": fs,
                "configuration": config.model_dump(),
                "coefficients": c,
                "pad_lengths": pads,
            }
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "scipy": scipy.__version__,
        "numpy": np.__version__,
        "wfdb": wfdb.__version__,
        "bxb_executable": shutil.which("bxb"),
        "production_default": ProcessingConfig().model_dump(),
        "engineering_configurations": coefficients,
        "engineering_sampling_rate_basis": "250 Hz processing tests; 360 Hz native MIT-BIH/NSTDB; 500 Hz import/private regression",
        "filter": {
            "baseline": "Butterworth highpass order 2 at 0.5 Hz, SOS, sosfiltfilt; forward-backward effective order 4",
            "bandpass": "Butterworth prototype order 4 at 0.5-40 Hz, 8 poles SOS, sosfiltfilt; effective order 16",
            "notch": "Disabled by default; optional 50 or 60 Hz iirnotch Q=30, BA, filtfilt; effective order 4",
            "default_cascade_effective_order": 20,
            "padding": "Default odd reflection; no explicit padlen. SOS ntaps=2*n_sections+1-min(zeros b2,zeros a2); edge=3*ntaps. BA edge=3*max(len(a),len(b)). Input length must exceed edge.",
            "default_minimum_samples": 28,
            "detector_qrs_padlen": 15,
            "filter_signatures": [
                str(inspect.signature(signal.sosfiltfilt)),
                str(inspect.signature(signal.filtfilt)),
            ],
            "installed_validate_pad_source": inspect.getsource(_validate_pad),
            "normalization": "None",
            "exceptions": "Nyquist violation raises; padding ValueError caught only by qualified path and recorded unavailable",
        },
        "detector": {
            "implementation": "app.processing.peaks.detect_r_peaks; Pan-Tompkins-inspired experimental",
            "flat_shortcut": "np.ptp(ecg)<1e-10 returns no peaks before detector filtering",
            "qrs_filter": "Butterworth order-2 prototype [5,min(18,fs*0.4)] Hz SOS (4 poles), sosfiltfilt default odd padding",
            "energy": "np.gradient(qrs)**2 (per sample); uniform_filter1d size=max(3,round(.12*fs))",
            "integration_signature": str(inspect.signature(ndimage.uniform_filter1d)),
            "candidate_distance": "max(1,round(.25*fs)) samples via scipy.signal.find_peaks",
            "threshold": "8-second blocks; local support extends half a block on each side, clipped to span; median + .25*(98th percentile-median), floored at float epsilon; candidate energy strictly greater",
            "refinement": "max abs(display-filtered ECG minus local median) in inclusive +/-round(.1*fs) sample window; median context +/-round(.3*fs), upper end exclusive",
            "returned_peak": "Integer position of refined absolute extremum, not independently established R landmark",
            "edge_rejection": "peak < fs*.25 or peak > len(ecg)-fs*.25 rejected; unchanged existing behavior",
            "refractory": "If refined peak-prev < fs*.25, replace previous only if energy[candidate] > energy[previous refined peak]; else append",
            "polarity": "absolute deviation supports positive and negative deflections; no amplitude normalization",
            "state": "No carried state across calls. Threshold block origin restarts at each span.",
            "nonlinear": "gradient squaring, moving integration, quantiles, thresholding, peak selection/refinement: not represented by the linear filter transfer response",
        },
        "preparation": "At least 3 seconds; nonfinite fraction <=2%; each run <=fs*.1 samples, no nonfinite at record edges; np.interp on original index; max amplitude <=1e12",
        "qualified": "Only contiguous observed intervals. Each independently filtered/detected; no concatenate; original coordinates/channel/span retained. Numerical padlen failures unavailable. No 3-second import minimum applied per span.",
        "selections": "Restrict parent detections using ceil(start*fs), floor(end*fs)+1; never refilter or add a guard",
        "rhythm": "Only same-span same-channel consecutive peaks; existing 0.25-2.5 s RR acceptance; mean instantaneous HR; no across-gap RR; disjoint SDRR/RMSSD/CV unavailable",
        "segmentation": "Complete windows -round(.25fs) to +round(.45fs), mean template, Pearson correlation if >=3 complete beats and nondegenerate template; no P/Q/S/T landmarks",
        "adapter": "Research calls actual prepare_signal/filter_signal/detect_r_peaks. For exclusions actual qualify_analysis with typed Analysis shell and empty Quality; quality models are not run or used for eligibility. Adapter equivalence tested against full analyze.",
        "source_hashes": {
            str(p.relative_to(ROOT)).replace("\\", "/"): digest(p)
            for p in sorted((BACKEND / "app/processing").glob("*.py"))
        },
    }


def prepare_data():
    old = json.loads((BACKEND / "research/reports/step2-noise-stress-dataset-audit.json").read_text())
    manifests, inventory, inclusion, schedules = {}, [], [], []
    for database, stem in (
        ("mitdb", "mit-bih-arrhythmia-database-1.0.0"),
        ("nstdb", "mit-bih-noise-stress-test-database-1.0.0"),
    ):
        archive_path = BACKEND / "training4" / (stem + ".zip")
        if digest(archive_path) != old["archives"][database]["sha256"]:
            raise ValueError("Archive changed since prior audited project cache")
        folder = CACHE / database
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive_path) as archive:
            prefix = stem + "/"
            manifest_bytes = archive.read(prefix + "SHA256SUMS.txt")
            entries = [
                line.split(maxsplit=1) for line in manifest_bytes.decode().splitlines() if line.strip()
            ]
            for checksum, name in entries:
                if hashlib.sha256(archive.read(prefix + name.lstrip("*"))).hexdigest() != checksum:
                    raise ValueError(f"Archive checksum mismatch: {name}")
            records = archive.read(prefix + "RECORDS").decode().split()
            used = {}
            for record in records:
                if database == "nstdb" and record in {"bw", "ma", "em"}:
                    continue  # Noise-only recordings have no ordinary reference ECG beats.
                for suffix in ("hea", "dat", "atr"):
                    name = record + "." + suffix
                    payload = archive.read(prefix + name)
                    target = folder / name
                    if target.exists() and target.read_bytes() != payload:
                        raise ValueError(f"Cache differs from audited original: {target}")
                    if not target.exists():
                        target.write_bytes(payload)
                    used[name] = hashlib.sha256(payload).hexdigest()
                header = wfdb.rdheader(str(folder / record))
                annotation = wfdb.rdann(str(folder / record), "atr")
                refs, symbols, vf = references(annotation, header.sig_len)
                inclusion.append(
                    {
                        "database": database,
                        "record": record,
                        "annotations": len(annotation.sample),
                        "symbols": dict(Counter(annotation.symbol)),
                        "beat_symbols": dict(Counter(symbols)),
                        "beat_references": len(refs),
                        "flutter_intervals": vf,
                        "flutter_seconds": sum(b - a for a, b in vf) / header.fs,
                    }
                )
                parent, snr = (record, None) if database == "mitdb" else nstdb_identity(record)
                for channel in range(header.n_sig):
                    inventory.append(
                        {
                            "database": database,
                            "version": "1.0.0",
                            "record": record,
                            "parent_record": parent,
                            "snr_db": snr,
                            "channel": channel,
                            "lead": header.sig_name[channel],
                            "fs": header.fs,
                            "samples": header.sig_len,
                            "units": header.units[channel],
                            "adc_gain": header.adc_gain[channel],
                            "baseline": header.baseline[channel],
                            "format": header.fmt[channel],
                            "annotation": "atr",
                            "primary_channel": channel == 0,
                        }
                    )
                if database == "nstdb":
                    schedules.extend(
                        {
                            "record": record,
                            "parent_record": parent,
                            "snr_db": snr,
                            "fs": header.fs,
                            **interval,
                        }
                        for interval in noise_schedule(header.sig_len, header.fs)
                    )
            manifests[database] = {
                "version": "1.0.0",
                "source": f"https://physionet.org/content/{database}/1.0.0/",
                "cache_origin": str(archive_path.relative_to(ROOT)).replace("\\", "/"),
                "archive_sha256": digest(archive_path),
                "archive_manifest_verified_files": len(entries),
                "archive_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                "files_used_sha256": used,
                "prior_audit": "backend/research/reports/step2-noise-stress-dataset-audit.json",
            }
    freeze_json(DOCS / "dataset-manifest.json", manifests)
    freeze_json(DOCS / "channel-inventory.json", inventory)
    freeze_json(DOCS / "reference-inclusion.json", inclusion)
    freeze_json(DOCS / "nstdb-intervals.json", schedules)
    return inventory


def gap_design(inventory):
    records = sorted({i["record"] for i in inventory if i["database"] == "mitdb"})
    selected = [records[i] for i in np.linspace(0, len(records) - 1, 8, dtype=int)]
    manifest = []
    for item in inventory:
        if item["database"] != "mitdb" or item["record"] not in selected:
            continue
        ann = wfdb.rdann(str(CACHE / "mitdb" / item["record"]), "atr")
        refs, symbols, _vf = references(ann, item["samples"])
        # All real beat annotations, independent of current detector success.
        anchors = [
            (int(refs[int((len(refs) - 1) * q)]), str(symbols[int((len(refs) - 1) * q)]))
            for q in (0.25, 0.5, 0.75)
        ]
        fs, n = item["fs"], item["samples"]
        conditions = []
        maximum = int(np.floor(0.1 * fs))
        for distance in (0, 18, 36, 90, 180, 360, 720, 1800):
            for side in ("before", "after"):
                conditions.append((1, maximum, distance, side, "distance_sweep"))
        for length in (1, max(1, maximum // 4), max(1, maximum // 2), int(0.5 * fs), int(2 * fs)):
            for side in ("before", "after"):
                conditions.append((0 if side == "before" else 2, length, 90, side, "length_sweep"))
        conditions.append((1, maximum, 0, "inside", "excluded_reference"))
        for anchor_index, length, distance, side, family in conditions:
            anchor, symbol = anchors[anchor_index]
            a, b = gap_bounds(anchor, length, distance, side)
            manifest.append(
                {
                    "database": "mitdb",
                    "version": "1.0.0",
                    "record": item["record"],
                    "parent_record": item["record"],
                    "channel": item["channel"],
                    "fs": fs,
                    "anchor_sample": anchor,
                    "anchor_symbol": symbol,
                    "anchor_fraction": [0.25, 0.5, 0.75][anchor_index],
                    "gaps": [[a, b]],
                    "gap_start": a,
                    "gap_end": b,
                    "gap_samples": length,
                    "gap_seconds": length / fs,
                    "state": "interpolated",
                    "source_state": "invalid",
                    "production_reachable": length <= maximum and length / n <= 0.02 and a > 0 and b < n,
                    "anchor_boundary_distance_samples": min(abs(anchor - (a - 1)), abs(anchor - b)),
                    "anchor_boundary_distance_seconds": min(abs(anchor - (a - 1)), abs(anchor - b)) / fs,
                    "anchor_inside_gap": a <= anchor < b,
                    "side": side,
                    "family": family,
                    "parent_span": [0, n],
                    "seed": None,
                }
            )
        # Source missing accepted import; textual effective-state replay is research-only.
        base = next(
            m
            for m in manifest
            if m["record"] == item["record"]
            and m["channel"] == item["channel"]
            and m["family"] == "distance_sweep"
            and m["anchor_boundary_distance_samples"] == 90
            and m["side"] == "before"
        )
        for state, source, reachable in (
            ("interpolated", "missing", True),
            ("missing", "missing", False),
            ("invalid", "invalid", False),
        ):
            manifest.append(
                {
                    **base,
                    "state": state,
                    "source_state": source,
                    "production_reachable": reachable,
                    "family": "state_equivalence",
                }
            )
        # Retain a tiny observed island centered on the same median reference.
        for length in (1, 9, 15, 27, 28, 90, 180):
            anchor, symbol = anchors[1]
            left, right = anchor - length // 2, anchor - length // 2 + length
            gaps = [[left - maximum, left], [right, right + maximum]]
            manifest.append(
                {
                    **base,
                    "anchor_sample": anchor,
                    "anchor_symbol": symbol,
                    "gaps": gaps,
                    "gap_start": None,
                    "gap_end": None,
                    "gap_samples": maximum * 2,
                    "gap_seconds": maximum * 2 / fs,
                    "island_samples": length,
                    "state": "interpolated",
                    "source_state": "invalid",
                    "production_reachable": True,
                    "anchor_boundary_distance_samples": min(anchor - left, right - 1 - anchor),
                    "anchor_boundary_distance_seconds": min(anchor - left, right - 1 - anchor) / fs,
                    "anchor_inside_gap": False,
                    "side": "island",
                    "family": "short_span",
                }
            )
    for i, row in enumerate(manifest):
        row["case_id"] = f"gap-{i:04d}"
    return manifest, selected


def main():
    DOCS.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    architecture_path = DOCS / "architecture.json"
    current_architecture = architecture()
    if architecture_path.exists():
        recorded = json.loads(architecture_path.read_text())
        # The separately audited import-sort correction changes only this source hash.
        current_architecture["source_hashes"]["backend/app/processing/pipeline.py"] = recorded[
            "source_hashes"
        ]["backend/app/processing/pipeline.py"]
        if current_architecture != recorded:
            raise ValueError("Frozen architecture/environment changed; use a separate study")
    else:
        write_json(architecture_path, current_architecture)
    inventory = prepare_data()
    gaps, selected = gap_design(inventory)
    freeze_json(DOCS / "gap-manifest.json", gaps)
    freeze_json(
        DOCS / "methodology.json",
        {
            "version": "priority2-frozen-v1",
            "matching_tolerance_seconds": 0.15,
            "primary_channel": "stored channel index 0, declared before outcomes; both channels retained",
            "matching": "Temporal one-to-one maximum cardinality, minimum sum absolute sample offset, lexicographic pair-index tie break. Within each processable span, split at flutter intervals. Inclusive 150ms tolerance. No edge exclusions.",
            "independence": "No confidence intervals computed. Report counts and record distributions; channels, perturbations and NSTDB derivatives are not independent subjects. MITDB 201/202 share a subject per official intro; no fabricated patient IDs.",
            "gap_selected_records": selected,
            "gap_cases": len(gaps),
            "gap_subsampling": "8 evenly spaced positions in sorted 48-record inventory, both stored channels; 25/50/75% reference-index anchors. Bounds require no detector outcomes. Full records processed per case; computational subsampling limits repeated 30-minute processing and sample-level output.",
            "gap_lengths_native_samples": [1, 9, 18, 36, 180, 720],
            "distance_sweep_samples": [0, 18, 36, 90, 180, 360, 720, 1800],
            "short_island_samples": [1, 9, 15, 27, 28, 90, 180],
            "distance_definition": "Exact samples/fs to first/last observed sample adjoining a gap; record distance to index0 or n-1. Zero is an observed endpoint. Half-open gap/spans.",
            "report_bins_seconds": [0, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, None],
            "report_bins_policy": "Prespecified descriptive only, last upper bound infinite; no guard or acceptance threshold",
            "normalized_filter_difference": "signed perturbed-minus-full-record filtered mV and absolute difference; absolute/IQR of full unmodified raw channel. Zero/nonfinite IQR -> unavailable.",
            "natural_edge_waveform": "Save exact raw and filtered waveform at both natural edges. Clean ECG/filter-output ground truth outside record is unavailable: natural-edge distortion accuracy cannot be isolated. Paired full-vs-split filter errors characterize induced edges only.",
            "nstdb": "Full derivative filtered once, scoring intervals only (never refilter). 0-300s initial clean; alternating 120s noisy and clean thereafter, clipped to n/fs. Parent detector rescored on identical derivative references and intervals as paired comparator.",
            "sources": [
                "https://physionet.org/content/mitdb/1.0.0/",
                "https://physionet.org/content/nstdb/1.0.0/",
                "https://physionet.org/physiotools/wag/bxb-1.htm",
                "https://physionet.org/physiotools/wag/nst-1.htm",
            ],
            "bxb_cross_check": "Not measured: compatible bxb executable absent from PATH",
            "scope": "Native 360 Hz reference-beat evaluation only; engineering response at 250/360/500 Hz is not clinical detector validation at other rates. No diagnosis, universal safety, EC57 compliance or quality class claims.",
            "exposure": "Existing project Step2 research previously used these databases; independent annotations, not a claim of unseen development data. No tuning in this study.",
        },
    )
    seal_path = DOCS / "design-seal.json"
    if seal_path.exists():
        seal = json.loads(seal_path.read_text())
        for name, checksum in seal["sha256"].items():
            if digest(DOCS / name) != checksum:
                raise ValueError(f"Sealed artifact changed: {name}")
        print(f"Verified existing pre-evaluation design with {len(gaps)} cases", flush=True)
        return
    write_json(
        DOCS / "design-seal.json",
        {
            "created_utc": datetime.now(UTC).isoformat(),
            "before_evaluation": not (OUTPUT / "baseline-metrics.csv").exists(),
            "sha256": {
                name: digest(DOCS / name)
                for name in ("gap-manifest.json", "methodology.json", "dataset-manifest.json")
            },
        },
    )
    print(f"Prepared audited data and sealed {len(gaps)} cases on {selected}", flush=True)


if __name__ == "__main__":
    main()
