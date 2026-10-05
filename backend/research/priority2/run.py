"""Run frozen production measurements. All large arrays/rows stay in ignored research output."""

import argparse
import csv
import gzip
import hashlib
import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from itertools import pairwise

import numpy as np
import pandas as pd
import scipy
import wfdb
from scipy import signal

from research.priority2.evaluation import (
    DISTANCE_BINS,
    boundary_distance,
    core,
    inside,
    perturb,
    qualified,
    references,
    robust_scale,
    score,
)
from research.priority2.prepare import CACHE, DOCS, OUTPUT, digest, freeze_json, write_json


def csv_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)


def read_record(database, record):
    path = str(CACHE / database / record)
    data = wfdb.rdrecord(path)
    ann = wfdb.rdann(path, "atr")
    refs, symbols, flutter = references(ann, data.sig_len)
    return data, refs, symbols, flutter


def verify_seal():
    seal = json.loads((DOCS / "design-seal.json").read_text())
    if not seal["before_evaluation"]:
        raise ValueError("Study design was not sealed before evaluation")
    for name, checksum in seal["sha256"].items():
        if digest(DOCS / name) != checksum:
            raise ValueError(f"Design changed: {name}")
    architecture = json.loads((DOCS / "architecture.json").read_text())
    if scipy.__version__ != architecture["scipy"] or np.__version__ != architecture["numpy"]:
        raise ValueError("Frozen numerical library version changed")
    for name, checksum in architecture["source_hashes"].items():
        if name != "backend/app/processing/pipeline.py" and digest(DOCS.parents[1] / name) != checksum:
            raise ValueError(f"Frozen processing source changed: {name}")


def baseline():
    inventory = json.loads((DOCS / "channel-inventory.json").read_text())
    result, reference_rows, detection_rows, activity = [], [], [], []
    folder = OUTPUT / "baseline"
    folder.mkdir(parents=True, exist_ok=True)
    for item in inventory:
        if item["database"] != "mitdb":
            continue
        record, channel, fs, n = item["record"], item["channel"], item["fs"], item["samples"]
        data, refs, symbols, flutter = read_record("mitdb", record)
        raw = data.p_signal[:, channel]
        if not np.isfinite(raw).all():
            raise ValueError(f"Unexpected nonfinite official ECG {record}/{channel}")
        start = time.perf_counter()
        try:
            stages, peaks, debug = core(raw, fs)
        except Exception as exc:  # noqa: BLE001 -- record every detector exception as a benchmark result
            result.append({**item, "exception": repr(exc)})
            continue
        elapsed = time.perf_counter() - start
        values, matches, fp, eligible = score(refs, peaks, fs, [(0, n)], flutter)
        np.savez_compressed(folder / f"{record}-{channel}.npz", filtered=stages["filtered"], peaks=peaks)
        write_json(folder / f"{record}-{channel}-debug.json", debug)
        result.append(
            {
                **item,
                **values,
                "evaluable_references": len(eligible),
                "detections": len(peaks),
                "zero_detections": len(peaks) == 0,
                "exception": None,
                "runtime_seconds": elapsed,
            }
        )
        vf_mask = inside(refs, flutter)
        for i, sample in enumerate(refs):
            reference_rows.append(
                {
                    "record": record,
                    "parent_record": record,
                    "channel": channel,
                    "lead": item["lead"],
                    "symbol": str(symbols[i]),
                    "sample": int(sample),
                    "time_seconds": sample / fs,
                    "start_distance_samples": int(sample),
                    "end_distance_samples": int(n - 1 - sample),
                    "start_distance_seconds": sample / fs,
                    "end_distance_seconds": (n - 1 - sample) / fs,
                    "nearest_edge_seconds": min(sample, n - 1 - sample) / fs,
                    "flutter": bool(vf_mask[i]),
                    "evaluable": i in eligible,
                    "matched": i in matches,
                    "offset_samples": matches.get(i),
                    "offset_ms": matches[i] * 1000 / fs if i in matches else None,
                }
            )
        false = set(fp)
        peak_vf = inside(peaks, flutter)
        for i, sample in enumerate(peaks):
            detection_rows.append(
                {
                    "record": record,
                    "parent_record": record,
                    "channel": channel,
                    "sample": int(sample),
                    "time_seconds": sample / fs,
                    "start_distance_samples": int(sample),
                    "end_distance_samples": int(n - 1 - sample),
                    "start_distance_seconds": sample / fs,
                    "end_distance_seconds": (n - 1 - sample) / fs,
                    "nearest_edge_seconds": min(sample, n - 1 - sample) / fs,
                    "flutter": bool(peak_vf[i]),
                    "false_positive": i in false,
                }
            )
        for a, b in flutter:
            activity.append(
                {
                    "record": record,
                    "channel": channel,
                    "start": a,
                    "end": b,
                    "seconds": (b - a) / fs,
                    "detector_activity": int(((peaks >= a) & (peaks < b)).sum()),
                }
            )
        # These are observed waveforms, not distortion ground truth.
        ix = np.unique(np.r_[np.arange(min(n, round(30 * fs))), np.arange(max(0, n - round(30 * fs)), n)])
        np.savez_compressed(
            folder / f"{record}-{channel}-natural-edges.npz",
            sample=ix,
            raw=raw[ix],
            filtered=stages["filtered"][ix],
            start_seconds=ix / fs,
            end_seconds=(n - 1 - ix) / fs,
        )
        print(
            f"baseline {record}/{channel} TP={values['tp']} FP={values['fp']} FN={values['fn']} {elapsed:.2f}s",
            flush=True,
        )
    csv_rows(OUTPUT / "baseline-metrics.csv", result)
    csv_rows(OUTPUT / "baseline-references.csv.gz", reference_rows)
    csv_rows(OUTPUT / "baseline-detections.csv.gz", detection_rows)
    csv_rows(OUTPUT / "flutter-activity.csv", activity)


def filter_responses():
    architecture = json.loads((DOCS / "architecture.json").read_text())
    characteristics = []
    for name, item in architecture["engineering_configurations"].items():
        fs = item["sampling_rate"]
        frequencies = np.unique(np.r_[np.linspace(0, 2, 4001), np.linspace(2, fs / 2, 32001)])
        single = np.ones(len(frequencies), dtype=complex)
        for key, coefficients in item["coefficients"].items():
            if key.endswith("sos"):
                _, h = signal.sosfreqz(np.asarray(coefficients), worN=frequencies, fs=fs)
                single *= h
        if "notch_b" in item["coefficients"]:
            _, h = signal.freqz(
                item["coefficients"]["notch_b"], item["coefficients"]["notch_a"], worN=frequencies, fs=fs
            )
            single *= h
        effective = np.abs(single) ** 2
        db = 20 * np.log10(np.maximum(effective, 1e-15))
        crossings = []
        for i in np.flatnonzero(np.diff(db >= -3)):
            crossings.append(
                float(
                    frequencies[i]
                    + (-3 - db[i]) / (db[i + 1] - db[i]) * (frequencies[i + 1] - frequencies[i])
                )
            )
        pd.DataFrame(
            {
                "hz": frequencies,
                "single_pass_magnitude": np.abs(single),
                "forward_backward_magnitude": effective,
                "forward_backward_db": db,
            }
        ).to_csv(OUTPUT / f"filter-response-{name}.csv.gz", index=False)
        characteristics.append(
            {
                "configuration": name,
                "fs": fs,
                "minus_3_db_crossings_hz": crossings,
                "effective_order": 20 + (4 if item["configuration"]["notch_enabled"] else 0),
                "magnitude_definition": "cascade product of single-pass stages, squared magnitude for forward/backward",
                "dc_magnitude": float(effective[0]),
                "at_0_5_hz_db": float(np.interp(0.5, frequencies, db)),
                "at_40_hz_db": float(np.interp(40, frequencies, db)),
            }
        )
    write_json(DOCS / "filter-characteristics.json", characteristics)


def engineering_edges():
    """Supplemental deterministic linear-filter edge check, not clinical ECG validation."""
    from app.models import ProcessingConfig
    from app.processing.filters import filter_signal

    design = {
        "rates_hz": [250, 360, 500],
        "seconds": 60,
        "frequencies_hz": [0.2, 1, 5, 17, 35, 60],
        "amplitudes_arbitrary_units": [0.2, 0.4, 0.15, 0.08, 0.05, 0.03],
        "phase_offsets_radians": [0, float(np.pi / 6)],
        "per_component_phase": "shared offset plus component index*pi/7",
        "target": "Infinite-duration zero-phase cascade output: each sinusoid multiplied by actual |H(f)|^2",
        "scope": "Engineering signals in arbitrary units, not patient ECG or clinical rate validation",
        "declaration": "Supplemental design added after principal baseline outcomes to supply known mathematical edge target; parameters fixed here before its own evaluation. No tuning or acceptance threshold.",
    }
    freeze_json(DOCS / "engineering-edge-design.json", design)
    summaries = []
    for fs in design["rates_hz"]:
        for phase_index, offset in enumerate(design["phase_offsets_radians"]):
            times = np.arange(round(fs * design["seconds"])) / fs
            frequencies = np.asarray(design["frequencies_hz"])
            amplitudes = np.asarray(design["amplitudes_arbitrary_units"])
            phases = offset + np.arange(len(frequencies)) * np.pi / 7
            components = (
                np.sin(2 * np.pi * frequencies[:, None] * times[None, :] + phases[:, None])
                * amplitudes[:, None]
            )
            raw = components.sum(axis=0)
            stages, coefficients = filter_signal(raw, fs, ProcessingConfig())
            h = np.ones(len(frequencies), dtype=complex)
            for sos in coefficients.values():
                _, one = signal.sosfreqz(sos, worN=frequencies, fs=fs)
                h *= one
            target = (components * (np.abs(h) ** 2)[:, None]).sum(axis=0)
            delta = stages["filtered"] - target
            index = np.arange(len(raw))
            pd.DataFrame(
                {
                    "sample": index,
                    "time_seconds": times,
                    "raw": raw,
                    "filtered": stages["filtered"],
                    "infinite_response_target": target,
                    "signed_error": delta,
                    "absolute_error": np.abs(delta),
                    "start_distance_samples": index,
                    "end_distance_samples": len(raw) - 1 - index,
                    "start_distance_seconds": times,
                    "end_distance_seconds": (len(raw) - 1 - index) / fs,
                }
            ).to_csv(OUTPUT / f"engineering-edge-{fs}-{phase_index}.csv.gz", index=False)
            for side, distance in (("start", times), ("end", (len(raw) - 1 - index) / fs)):
                for lo, hi in pairwise(DISTANCE_BINS):
                    values = np.abs(delta[(distance >= lo) & (distance < hi)])
                    summaries.append(
                        {
                            "fs": fs,
                            "phase_index": phase_index,
                            "side": side,
                            "lower_seconds": lo,
                            "upper_seconds": hi if np.isfinite(hi) else None,
                            "samples": len(values),
                            "median_abs_error": float(np.median(values)) if len(values) else None,
                            "p95_abs_error": float(np.quantile(values, 0.95)) if len(values) else None,
                            "max_abs_error": float(values.max()) if len(values) else None,
                            "units": "arbitrary",
                        }
                    )
    csv_rows(DOCS / "engineering-edge-bins.csv", summaries)


def gap_group(cases):
    item = cases[0]
    record, channel, fs = item["record"], item["channel"], item["fs"]
    data, refs, symbols, flutter = read_record("mitdb", record)
    raw = data.p_signal[:, channel]
    n = len(raw)
    with np.load(OUTPUT / "baseline" / f"{record}-{channel}.npz") as cache:
        original, baseline_peaks = cache["filtered"], cache["peaks"]
    _, base_match, _, _ = score(refs, baseline_peaks, fs, [(0, n)], flutter)
    scale = robust_scale(raw)
    folder = OUTPUT / "gaps"
    folder.mkdir(parents=True, exist_ok=True)
    for case in cases:
        cid = case["case_id"]
        summary_path = folder / f"{cid}.json"
        if summary_path.exists():
            continue  # Resume only fully written cases; hashes checked by final verifier.
        started = time.perf_counter()
        changed, validity = perturb(
            raw,
            fs,
            case["gaps"],
            case["state"],
            case["source_state"],
            case["production_reachable"],
            str(channel),
        )
        unchanged = ~inside(np.arange(n), case["gaps"])
        if not np.array_equal(changed[unchanged], raw[unchanged]):
            raise AssertionError("Mutation outside synthetic gaps")
        q, values = qualified(changed, fs, validity)
        peaks = np.array([b.sample for b in q.beats], dtype=int)
        spans = [(s.start, s.end) for s in q.spans if s.status == "complete"]
        result, matched, fp, eligible = score(refs, peaks, fs, spans, flutter)
        observed = inside(refs, [(s.start, s.end) for s in q.spans])
        processable = inside(refs, spans)
        excluded = inside(refs, case["gaps"])
        vf = inside(refs, flutter)
        distances = boundary_distance(refs, case["gaps"])
        rows = []
        for i, sample in enumerate(refs):
            span = next((s for s in q.spans if s.start <= sample < s.end), None)
            rows.append(
                {
                    "case_id": cid,
                    "record": record,
                    "parent_record": record,
                    "channel": channel,
                    "family": case["family"],
                    "symbol": str(symbols[i]),
                    "sample": int(sample),
                    "time_seconds": sample / fs,
                    "new_boundary_distance_samples": int(distances[i]),
                    "new_boundary_distance_seconds": distances[i] / fs,
                    "span_boundary_distance_samples": min(sample - span.start, span.end - 1 - sample)
                    if span
                    else None,
                    "baseline_matched": i in base_match,
                    "perturbed_matched": i in matched,
                    "baseline_offset_samples": base_match.get(i),
                    "perturbed_offset_samples": matched.get(i),
                    "inside_gap": bool(excluded[i]),
                    "observed": bool(observed[i]),
                    "processable": bool(processable[i]),
                    "flutter": bool(vf[i]),
                    "evaluable": i in eligible,
                    "span_id": span.id if span else None,
                }
            )
        csv_rows(folder / f"{cid}-references.csv.gz", rows)
        false = set(fp)
        det_dist = boundary_distance(peaks, case["gaps"]) if len(peaks) else []
        det_vf = inside(peaks, flutter)
        csv_rows(
            folder / f"{cid}-detections.csv.gz",
            [
                {
                    "case_id": cid,
                    "record": record,
                    "channel": channel,
                    "sample": int(p),
                    "span_id": q.beats[i].span_id,
                    "new_boundary_distance_samples": int(det_dist[i]),
                    "new_boundary_distance_seconds": det_dist[i] / fs,
                    "false_positive": i in false,
                    "flutter": bool(det_vf[i]),
                }
                for i, p in enumerate(peaks)
            ],
        )
        ix = np.flatnonzero(np.isfinite(values) & np.isfinite(original) & unchanged)
        delta = values[ix] - original[ix]
        absolute = np.abs(delta)
        distance = boundary_distance(ix, case["gaps"])
        normalized = absolute / scale if scale is not None else np.full(len(ix), np.nan)
        np.savez_compressed(
            folder / f"{cid}-filter-errors.npz",
            sample=ix.astype(np.int32),
            distance_samples=distance.astype(np.int32),
            distance_seconds=distance / fs,
            signed_difference=delta,
            absolute_difference=absolute,
            normalized_absolute_difference=normalized,
        )
        error_bins = []
        for lo, hi in pairwise(DISTANCE_BINS):
            mask = (distance / fs >= lo) & (distance / fs < hi)
            v = absolute[mask]
            error_bins.append(
                {
                    "case_id": cid,
                    "record": record,
                    "channel": channel,
                    "family": case["family"],
                    "lower_seconds": lo,
                    "upper_seconds": hi if np.isfinite(hi) else None,
                    "samples": int(mask.sum()),
                    "median_abs": float(np.median(v)) if len(v) else None,
                    "p95_abs": float(np.quantile(v, 0.95)) if len(v) else None,
                    "max_abs": float(v.max()) if len(v) else None,
                    "mean_signed": float(np.mean(delta[mask])) if len(v) else None,
                    "p95_normalized": float(np.quantile(v / scale, 0.95)) if len(v) and scale else None,
                }
            )
        summary = {
            **case,
            **result,
            "runtime_seconds": time.perf_counter() - started,
            "units": data.units[channel],
            "normalization_iqr": scale,
            "normalization_unavailable_reason": None if scale else "zero_or_undefined_IQR",
            "excluded_references": int(excluded.sum()),
            "unavailable_observed_references": int((observed & ~processable).sum()),
            "flutter_references": int((vf & processable).sum()),
            "evaluable_references": len(eligible),
            "observed_samples": q.coverage.analysis_eligible_samples,
            "processable_samples": sum(b - a for a, b in spans),
            "unavailable_observed_samples": sum(s.end - s.start for s in q.spans if s.status != "complete"),
            "baseline_matched_on_eligible": sum(i in base_match for i in eligible),
            "lost_matches": sum(i in base_match and i not in matched for i in eligible),
            "gained_matches": sum(i not in base_match and i in matched for i in eligible),
            "shifted_matches": sum(
                i in matched and i in base_match and matched[i] != base_match[i] for i in eligible
            ),
            "spans": [s.model_dump() for s in q.spans],
            "error_bins": error_bins,
            "filtered_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
            "peaks_sha256": hashlib.sha256(peaks.tobytes()).hexdigest(),
        }
        write_json(summary_path, summary)
        print(
            f"{cid} {record}/{channel} {case['family']} lost={summary['lost_matches']} gained={summary['gained_matches']} {summary['runtime_seconds']:.2f}s",
            flush=True,
        )
    return f"{record}/{channel} completed {len(cases)} cases"


def gaps(workers):
    manifest = json.loads((DOCS / "gap-manifest.json").read_text())
    groups = {}
    for case in manifest:
        groups.setdefault((case["record"], case["channel"]), []).append(case)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(gap_group, group) for group in groups.values()]
        for future in as_completed(futures):
            print(future.result(), flush=True)
    summaries = [json.loads((OUTPUT / "gaps" / f"{c['case_id']}.json").read_text()) for c in manifest]
    csv_rows(
        OUTPUT / "gap-metrics.csv",
        [
            {k: v for k, v in s.items() if k not in {"spans", "error_bins", "gaps", "parent_span"}}
            for s in summaries
        ],
    )
    csv_rows(OUTPUT / "gap-filter-bins.csv", [row for s in summaries for row in s["error_bins"]])
    csv_rows(
        OUTPUT / "processing-availability.csv",
        [
            {
                "case_id": s["case_id"],
                "record": s["record"],
                "channel": s["channel"],
                "family": s["family"],
                **span,
            }
            for s in summaries
            for span in s["spans"]
        ],
    )
    equivalent = []
    for group in groups.values():
        control = next(
            c
            for c in group
            if c["family"] == "distance_sweep"
            and c["side"] == "before"
            and c["anchor_boundary_distance_samples"] == 90
        )
        original = next(s for s in summaries if s["case_id"] == control["case_id"])
        for case in group:
            if case["family"] != "state_equivalence":
                continue
            current = next(s for s in summaries if s["case_id"] == case["case_id"])
            ok = all(current[key] == original[key] for key in ("filtered_sha256", "peaks_sha256"))
            equivalent.append({"control": control["case_id"], "case": case["case_id"], "exactly_equal": ok})
            if not ok:
                raise AssertionError("Effective exclusion states changed scientific output")
    write_json(DOCS / "state-equivalence.json", equivalent)


def nstdb():
    inventory = json.loads((DOCS / "channel-inventory.json").read_text())
    intervals = json.loads((DOCS / "nstdb-intervals.json").read_text())
    rows, alignment = [], []
    folder = OUTPUT / "nstdb"
    folder.mkdir(parents=True, exist_ok=True)
    for item in inventory:
        if item["database"] != "nstdb":
            continue
        record, channel, fs = item["record"], item["channel"], item["fs"]
        data, refs, symbols, flutter = read_record("nstdb", record)
        _, parent_refs, parent_symbols, _ = read_record("mitdb", item["parent_record"])
        alignment.append(
            {
                "record": record,
                "channel": channel,
                "parent_record": item["parent_record"],
                "reference_samples_equal": np.array_equal(refs, parent_refs),
                "reference_symbols_equal": np.array_equal(symbols, parent_symbols),
                "derivative_reference_count": len(refs),
                "parent_reference_count": len(parent_refs),
            }
        )
        started = time.perf_counter()
        stages, peaks, _ = core(data.p_signal[:, channel], fs)
        elapsed = time.perf_counter() - started
        np.savez_compressed(folder / f"{record}-{channel}.npz", filtered=stages["filtered"], peaks=peaks)
        with np.load(OUTPUT / "baseline" / f"{item['parent_record']}-{channel}.npz") as cache:
            parent_peaks = cache["peaks"]
        for index, interval in enumerate(i for i in intervals if i["record"] == record):
            span = [(interval["start"], interval["end"])]
            values, _, _, _ = score(refs, peaks, fs, span, flutter)
            parent_values, _, _, _ = score(refs, parent_peaks, fs, span, flutter)
            rows.append(
                {
                    **item,
                    **interval,
                    "interval_index": index,
                    **values,
                    "full_record_runtime_seconds": elapsed,
                    **{"parent_" + k: v for k, v in parent_values.items()},
                }
            )
        print(f"nstdb {record}/{channel} processed {elapsed:.2f}s", flush=True)
    csv_rows(OUTPUT / "nstdb-metrics.csv", rows)
    write_json(DOCS / "nstdb-reference-alignment.json", alignment)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["baseline", "responses", "gaps", "nstdb", "engineering-edges"])
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    verify_seal()
    started = datetime.now(UTC).isoformat()
    if args.stage == "gaps":
        gaps(args.workers)
    else:
        {
            "baseline": baseline,
            "responses": filter_responses,
            "nstdb": nstdb,
            "engineering-edges": engineering_edges,
        }[args.stage]()
    write_json(
        OUTPUT / f"{args.stage}-run.json",
        {
            "started_utc": started,
            "completed_utc": datetime.now(UTC).isoformat(),
            "stage": args.stage,
            "design_sha256": digest(DOCS / "gap-manifest.json"),
            "evaluator_sha256": digest(__file__),
        },
    )


if __name__ == "__main__":
    main()
