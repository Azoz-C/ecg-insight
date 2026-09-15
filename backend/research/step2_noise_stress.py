"""Local, frozen Step-2 robustness evaluation. No fitting, downloads or deployment.

From backend, run each stage once:
  .venv/Scripts/python -m research.step2_noise_stress prepare
  .venv/Scripts/python -m research.step2_noise_stress evaluate
  .venv/Scripts/python -m research.step2_noise_stress summarize
  .venv/Scripts/python -m research.step2_noise_stress verify

Only step2-* reports/cache files are created; existing artifacts are protected.
"""

import argparse
import hashlib
import json
import re
import shutil
import tempfile
import time
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import numpy as np
import pandas as pd
import wfdb
from scipy.stats import spearmanr

from app.models import ProcessingConfig, QualityConfig
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from app.processing.preprocessing import prepare_signal
from app.quality.bsqi import match_beats
from app.quality.features import FEATURE_NAMES, recording_quality
from app.quality.inference import RESEARCH_MODEL_DIR, research_model_state
from research.prepare_butqdb import safe_members, sha256_file, write_json_new

BASE = Path(__file__).resolve().parent
REPORTS = BASE / "reports"
DATA = BASE.parent / "training4"
SNRS = (24, 18, 12, 6, 0, -6)
NOISE_TYPES = {"bw": "baseline wander", "ma": "muscle/EMG artifact", "em": "electrode-motion artifact"}
STARTS_SECONDS = (300, 900, 1500)
SEED = "step2-frozen-noise-stress-v1"
THRESHOLD = 0.09927344557931661
# True beat labels in the bundled MIT-BIH directory; extended WFDB beat labels
# B/n/r are retained if present. Flutter waves, blocked P waves and artifacts
# (!, x, |) are not individual reference QRS beats.
BEAT_SYMBOLS = frozenset("NLRBAaJSVFrejnE/fQ")
EDGE_SECONDS = 0.25
TOLERANCE_SECONDS = 0.15
METHOD = "controlled RMS-noise mixture adaptation"


def path(name):
    return REPORTS / f"step2-{name}"


def read(name):
    return json.loads(path(name).read_text(encoding="utf-8"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def clean_json(value):
    if isinstance(value, dict):
        return {str(k): clean_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean_json(v) for v in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    return value


def save(name, value):
    write_json_new(path(name), clean_json(value))


def save_csv(name, frame):
    frame.to_csv(path(name), index=False, mode="x")


def array_hash(array):
    return hashlib.sha256(np.asarray(array, dtype="<f8").tobytes()).hexdigest()


def protected_hashes():
    files = list((BASE.parent / "app").rglob("*.py"))
    files += list((BASE.parent / "tests").glob("*.py"))
    files += list(BASE.glob("*.py"))
    files += [p for folder in (REPORTS, RESEARCH_MODEL_DIR) for p in folder.iterdir() if p.is_file()]
    files += [BASE.parent / "pyproject.toml", BASE.parent / "uv.lock"]
    return {
        p.relative_to(BASE.parent).as_posix(): sha256_file(p)
        for p in sorted(set(files))
        if not p.name.startswith(("step2", "test_step2"))
    }


def verify_frozen(manifest):
    after = {name: sha256_file(BASE.parent / name) for name in manifest}
    require(after == manifest, "A protected pre-existing file changed.")
    require(
        research_model_state("challenge2017")["decision_threshold"] == THRESHOLD,
        "Frozen Challenge threshold differs.",
    )
    require(research_model_state("qdb") is not None, "Frozen QDB unavailable.")
    return after


def discover_archives(root):
    """Classify by archive contents, never by outcomes or merely ZIP filename."""
    found = {}
    for candidate in sorted(Path(root).glob("*.zip")):
        require(zipfile.is_zipfile(candidate), f"Unreadable ZIP: {candidate}")
        with zipfile.ZipFile(candidate) as archive:
            names = {PurePosixPath(n).name for n in archive.namelist()}
            kind = "nstdb" if {"bw.hea", "ma.hea", "em.hea", "nstdbgen"} <= names else None
            if kind is None and {"100.hea", "201.hea", "202.hea", "intro.htm"} <= names:
                kind = "mitdb"
            require(kind is not None, f"Unrecognized local dataset ZIP: {candidate}")
            require(kind not in found, f"Ambiguous duplicate {kind} ZIP.")
            found[kind] = candidate
    require(set(found) == {"mitdb", "nstdb"}, "Both dataset ZIPs are required.")
    return found


def archive_integrity(archive, archive_path):
    members = safe_members(archive)
    digest_name = next(n.filename for n in members if n.filename.endswith("/SHA256SUMS.txt"))
    prefix = digest_name.rsplit("/", 1)[0] + "/"
    expected = {}
    for line in archive.read(digest_name).decode().splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            expected[prefix + name.lstrip("*")] = digest
    actual = {}
    for member in members:
        if member.is_dir():
            continue
        h = hashlib.sha256()
        with archive.open(member) as source:
            while chunk := source.read(1024 * 1024):
                h.update(chunk)  # Reading to EOF also checks ZIP CRC.
        actual[member.filename] = h.hexdigest()
    missing = sorted(set(expected) - set(actual))
    mismatch = sorted(n for n in expected.keys() & actual.keys() if expected[n] != actual[n])
    require(not missing and not mismatch, f"Archive integrity failed: {missing}, {mismatch}")
    return {
        "path": str(archive_path),
        "sha256": sha256_file(archive_path),
        "entries": len(members),
        "expanded_bytes": sum(m.file_size for m in members),
        "crc_all_members_passed": True,
        "manifest_entries_verified": len(expected),
        "missing_manifest_members": missing,
        "sha256_mismatches": mismatch,
        "unlisted_members": sorted(set(actual) - set(expected)),
    }


def root_members(archive):
    records = next(n for n in archive.namelist() if n.endswith("/RECORDS"))
    prefix = records.rsplit("/", 1)[0] + "/"
    return prefix, archive.read(records).decode().split()


def local_record(archive, prefix, record_id, folder):
    """Temporary single-record extraction for existing WFDB; no permanent dataset copy."""
    target = Path(folder) / record_id
    for suffix in ("hea", "dat", "atr"):
        member = f"{prefix}{record_id}.{suffix}"
        if member in archive.namelist():
            target.with_suffix(f".{suffix}").write_bytes(archive.read(member))
    return str(target)


def select_lead(header):
    valid = [
        i
        for i in range(header.n_sig)
        if header.sig_name[i] and header.adc_gain[i] > 0 and header.units[i] in ("mV", "uV", "µV", "V")
    ]
    require(bool(valid), "No ECG channel with convertible physical units.")
    return next((i for i in valid if header.sig_name[i].upper() == "MLII"), valid[0])


def segment_ranges(sample_count, fs):
    width = round(30 * fs)
    require(sample_count >= 3 * width, "Recording cannot provide three distinct 30-second segments.")
    # If a requested segment is unavailable, use the latest unused disjoint slot.
    selected = []
    for requested in STARTS_SECONDS:
        start = round(requested * fs)
        fallback = start + width > sample_count
        if fallback:
            start = sample_count - width
            while any(start < b and start + width > a for a, b, _ in selected):
                start -= width
            require(start >= 0, "No deterministic nonoverlapping replacement available.")
        selected.append((start, start + width, fallback))
    return selected


def noise_excerpt(record_id, segment_index, noise_type, noise_length, width):
    require(noise_type in NOISE_TYPES and noise_length >= width, "Invalid noise excerpt request.")
    key = f"{SEED}|{record_id}|{segment_index}|{noise_type}"
    digest = hashlib.sha256(key.encode()).hexdigest()
    start = int(digest[:16], 16) % (noise_length - width + 1)
    return {
        "seed": SEED,
        "hash_key": key,
        "hash_sha256": digest,
        "noise_channel_index": 0,
        "noise_start_sample": start,
        "noise_end_sample": start + width,
    }


def physical_mv(digital, header, channel):
    unit = header.units[channel]
    factor = {"mV": 1.0, "uV": 0.001, "µV": 0.001, "V": 1000.0}[unit]
    return (digital[:, channel].astype(float) - header.baseline[channel]) / header.adc_gain[channel] * factor


def mix_noise(original_mv, noise_counts, snr_db):
    """x stays intact. n is only a recorded, dimensionless, centered noise shape.

    sx = RMS(x - mean(x)) [mV]; u = (n - mean(n))/RMS(n - mean(n));
    a = sx * 10**(-SNR/20) [mV]; y = x + a*u [mV].
    Achieved SNR = 20*log10(sx/RMS(y-x)); no output clipping/quantization.
    This is not the reference NST signal-power definition or switching schedule.
    """
    require(snr_db in SNRS, "Only the six fixed SNR levels are permitted.")
    x, n = np.asarray(original_mv, float), np.asarray(noise_counts, float)
    require(x.shape == n.shape and np.isfinite(x).all() and np.isfinite(n).all(), "Invalid mixture input.")
    sx, sn = float(np.std(x)), float(np.std(n))
    require(sx > 0 and sn > 0, "Constant input cannot support the requested RMS mixture.")
    amplitude = sx * 10 ** (-snr_db / 20)
    y = x + amplitude * ((n - n.mean()) / sn)
    actual = float(20 * np.log10(sx / np.sqrt(np.mean((y - x) ** 2))))
    require(abs(actual - snr_db) < 1e-10, "Achieved SNR outside numerical tolerance.")
    return y, {
        "method": METHOD,
        "target_snr_db": snr_db,
        "achieved_snr_db": actual,
        "snr_error_db": actual - snr_db,
        "signal_centered_rms_mv": sx,
        "noise_centered_rms_counts": sn,
        "added_noise_rms_mv": amplitude,
        "signal_mean_mv": float(x.mean()),
        "noise_mean_counts": float(n.mean()),
        "output_units": "mV",
    }


def beat_samples(samples, symbols, start, end):
    return np.unique(
        [
            int(s) - start
            for s, symbol in zip(samples, symbols, strict=True)
            if start <= s < end and symbol in BEAT_SYMBOLS
        ]
    ).astype(int)


def beat_metrics(reference, detected, fs, sample_count):
    def interior(a):
        a = np.unique(a)
        return a[(a >= EDGE_SECONDS * fs) & (a < sample_count - EDGE_SECONDS * fs)]

    ref, det = interior(reference), interior(detected)
    _, tp = match_beats(ref, det, fs, TOLERANCE_SECONDS)
    fp, fn = len(det) - tp, len(ref) - tp
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "sensitivity": tp / (tp + fn) if tp + fn else None,
        "ppv": tp / (tp + fp) if tp + fp else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        "reference_scored": ref.tolist(),
        "detected_scored": det.tolist(),
        "reference_full_segment": np.asarray(reference).tolist(),
        "detected_full_segment": np.asarray(detected).tolist(),
    }


def header_audit(archive, prefix, rid, header, digital):
    text = archive.read(f"{prefix}{rid}.hea").decode()
    observed = [(int(v) + 32768) % 65536 - 32768 for v in digital.sum(axis=0, dtype=np.int64)]
    expected = [(int(v) + 32768) % 65536 - 32768 for v in header.checksum]
    require(observed == expected, f"WFDB sample checksum mismatch: {rid}")
    require(digital.shape == (header.sig_len, header.n_sig), f"Truncated record: {rid}")
    return {
        "record_id": rid,
        "channels": header.n_sig,
        "channel_names": header.sig_name,
        "sampling_rate": header.fs,
        "samples": header.sig_len,
        "duration_seconds": header.sig_len / header.fs,
        "wfdb_units": header.units,
        "wfdb_adc_gain": header.adc_gain,
        "baseline": header.baseline,
        "format": header.fmt,
        "raw_header": text,
        "wfdb_sample_checksum_passed": True,
        "annotation_available": f"{prefix}{rid}.atr" in archive.namelist(),
        "unit_note": "MIT-BIH omitted /units uses WFDB default mV, corroborated by bundled intro.htm; "
        "noise gain 0 means unspecified calibration, so WFDB default gain/units must not be treated as measured noise calibration.",
    }


def prepare():
    require(not list(REPORTS.glob("step2-*")), "Step-2 artifacts already exist; refusing to overwrite.")
    frozen = protected_hashes()
    verify_frozen(frozen)
    save(
        "noise-stress-protocol.json",
        {
            "created_utc": datetime.now(UTC).isoformat(),
            "study": "controlled noise-stress robustness study",
            "protected_sha256_before": frozen,
            "snr_db": SNRS,
            "noise_types": NOISE_TYPES,
            "segment_seconds": 30,
            "requested_starts_seconds": STARTS_SECONDS,
            "seed": SEED,
            "threshold": THRESHOLD,
            "method": METHOD,
            "exact_official_reproduction": False,
            "mixing_equation": "sx=RMS(x-mean(x)) mV; u=(n-mean(n))/RMS(n-mean(n)); a=sx*10^(-SNR/20) mV; y=x+a*u mV; achieved=20log10(sx/RMS(y-x))",
            "centering": "Original x is never centered or changed; only signal power is centered. Noise shape is mean-centered and normalized. No clipping, quantization, filtering or resampling during mixing.",
            "noise_units": "Native noise gain is unspecified (0). Read digital counts as a dimensionless recorded shape; assign added amplitude in ECG mV. No claim of calibrated original noise mV.",
            "lead_rule": "Prefer MLII, otherwise first header-valid ECG channel; never inspect outputs or cleanliness.",
            "noise_channel_rule": "Use noise1/channel 0 for all three sources; hash-selected offsets fixed across SNRs.",
            "qdb_unit": "Unchanged native 10-second classes/probabilities (three per segment); do not invent a 30-second class. Report window fractions and descriptive mean/median probability only.",
            "combined_unit": "Runtime's existing 30-second combined_review_status (any Class 3 window gives poor_quality). Native window statuses also retained.",
            "detector": "Existing prepare_signal -> filter_signal(default ProcessingConfig) -> detect_r_peaks; quality receives raw mV as in the application.",
            "processing_config": ProcessingConfig().model_dump(),
            "beat_symbols": sorted(BEAT_SYMBOLS),
            "matching_tolerance_seconds": TOLERANCE_SECONDS,
            "edge_exclusion_seconds": EDGE_SECONDS,
            "edge_rule": "Both reference and detected peaks scored in [0.25,29.75) seconds, same as existing SQI convention; full segment peaks also retained.",
            "statistics": "Equal subject weight: mean of segment metrics within subject/condition, then mean across subjects. Records 201/202 pooled as one subject. Native QDB rates use window fractions. Spearman trends use six ordered noisy levels, baseline excluded; constants undefined and counted separately. No independent-patient inference from generated copies, no p-values or arbitrary pass/fail cutoff.",
            "sampling_fallback": "If unavailable, choose latest unused disjoint 30-second slot working backward; fail if fewer than three disjoint slots exist.",
            "scope": "No training, split, recalibration, threshold change, SQI change, rhythm exclusion, website change or deployment.",
        },
    )
    archives = discover_archives(DATA)
    audit = {
        "archives": {},
        "mitdb": [],
        "nstdb": [],
        "segments": [],
        "noise_excerpts": [],
        "missing_or_corrupt_records": [],
    }
    cache = {}
    for kind, archive_path in archives.items():
        with zipfile.ZipFile(archive_path) as archive:
            audit["archives"][kind] = archive_integrity(archive, archive_path)
            prefix, declared = root_members(archive)
            actual = sorted(
                PurePosixPath(n).stem
                for n in archive.namelist()
                if n.startswith(prefix) and "/" not in n[len(prefix) :] and n.endswith(".hea")
            )
            require(len(declared) == len(set(declared)), "Duplicate record IDs in RECORDS.")
            require(set(declared) == set(actual), f"RECORDS/header discrepancy for {kind}.")
            if kind == "mitdb":
                intro = archive.read(prefix + "mitdbdir/intro.htm").decode()
                require(
                    re.search(r"Records 201 and 202 came from the same male subject", intro),
                    "Cannot confirm shared-subject relationship from local documentation.",
                )
                audit["subject_identity_evidence"] = {
                    "source": prefix + "mitdbdir/intro.htm",
                    "statement": "Records 201 and 202 came from the same male subject.",
                    "mapping": "subject_id = record_id except 201 and 202 -> 201_202",
                }
            else:
                audit["reference_method_inspection"] = {
                    "nst_executable": shutil.which("nst"),
                    "wfdb_version": wfdb.__version__,
                    "wfdb_nst_api_available": any("nst" == name.lower() for name in dir(wfdb.processing)),
                    "local_nst_source_members": [
                        n for n in archive.namelist() if n.endswith(("/nst.c", "/nst.1"))
                    ],
                    "nstdbgen": archive.read(prefix + "nstdbgen").decode(),
                    "nstdb_documentation": archive.read(prefix + "nstdb.txt").decode(),
                    "decision": "Exact reference scaling cannot be established locally: nst absent; only invocation script present. Use explicitly labeled RMS adaptation; no downloads.",
                }
            for rid in actual:
                with tempfile.TemporaryDirectory(prefix="step2-wfdb-") as folder:
                    record_path = local_record(archive, prefix, rid, folder)
                    header = wfdb.rdheader(record_path)
                    record = wfdb.rdrecord(record_path, physical=False)
                    item = header_audit(archive, prefix, rid, header, record.d_signal)
                    if item["annotation_available"]:
                        annotation = wfdb.rdann(record_path, "atr")
                        require(
                            np.all((annotation.sample >= 0) & (annotation.sample < header.sig_len)),
                            f"Out-of-bounds annotations: {rid}",
                        )
                        item["annotation_symbol_counts"] = dict(Counter(annotation.symbol))
                    if kind == "mitdb":
                        require(item["annotation_available"], f"Missing reference beats: {rid}")
                        channel = select_lead(header)
                        item.update(
                            subject_id="201_202" if rid in ("201", "202") else rid,
                            channel_index=channel,
                            channel_name=header.sig_name[channel],
                            sampling_rate=header.fs,
                            units=header.units[channel],
                        )
                        for index, (start, end, fallback) in enumerate(
                            segment_ranges(header.sig_len, header.fs)
                        ):
                            key = f"{rid}_{index}"
                            raw = physical_mv(record.d_signal[start:end], header, channel)
                            require(np.isfinite(raw).all(), f"Nonfinite selected waveform: {key}")
                            refs = beat_samples(annotation.sample, annotation.symbol, start, end)
                            cache[key] = raw
                            cache[key + "_refs"] = refs
                            mask = (annotation.sample >= start) & (annotation.sample < end)
                            segment = {
                                "segment_id": key,
                                "subject_id": item["subject_id"],
                                "record_id": rid,
                                "segment_index": index,
                                "start_sample": start,
                                "end_sample": end,
                                "start_seconds": start / header.fs,
                                "fallback": fallback,
                                "requested_start_seconds": STARTS_SECONDS[index],
                                "sampling_rate": header.fs,
                                "channel_index": channel,
                                "channel_name": header.sig_name[channel],
                                "units": "mV",
                                "original_waveform_sha256": array_hash(raw),
                                "beat_count_full_segment": len(refs),
                                "all_annotations": [
                                    {"sample_relative": int(s) - start, "symbol": symbol, "aux_note": note}
                                    for s, symbol, note in zip(
                                        annotation.sample[mask],
                                        np.array(annotation.symbol)[mask],
                                        np.array(annotation.aux_note)[mask],
                                        strict=True,
                                    )
                                ],
                            }
                            audit["segments"].append(segment)
                    elif rid in NOISE_TYPES:
                        require(header.fs == 360, "Noise resampling is not specified by this protocol.")
                        cache["noise_" + rid] = record.d_signal[:, 0].copy()
                        item["selected_noise_channel"] = 0
                        item["noise_type"] = NOISE_TYPES[rid]
                    else:
                        item["role"] = "official 118/119 sanity-only; not independent primary subjects"
                    audit[kind].append(item)
        print(f"Audited {kind}: {len(audit[kind])} records", flush=True)
    for segment in audit["segments"]:
        require(segment["sampling_rate"] == 360, "Unexpected ECG/noise sampling-rate mismatch.")
        for noise_type in NOISE_TYPES:
            audit["noise_excerpts"].append(
                {
                    "segment_id": segment["segment_id"],
                    "noise_type": noise_type,
                    **noise_excerpt(
                        segment["record_id"],
                        segment["segment_index"],
                        noise_type,
                        len(cache["noise_" + noise_type]),
                        len(cache[segment["segment_id"]]),
                    ),
                }
            )
    audit["record_count"] = len(audit["mitdb"])
    audit["subject_count"] = len({r["subject_id"] for r in audit["mitdb"]})
    audit["original_segment_count"] = len(audit["segments"])
    audit["primary_noisy_segment_count"] = len(audit["segments"]) * len(NOISE_TYPES) * len(SNRS)
    audit["selected_lead_counts"] = dict(Counter(r["channel_name"] for r in audit["mitdb"]))
    audit["noise_offset_unique_counts"] = {
        n: len({r["noise_start_sample"] for r in audit["noise_excerpts"] if r["noise_type"] == n})
        for n in NOISE_TYPES
    }
    save("noise-stress-dataset-audit.json", audit)
    with path("noise-stress-input-cache.npz").open("xb") as output:
        np.savez_compressed(output, **cache)
    save(
        "noise-stress-input-cache-manifest.json",
        {
            "sha256": sha256_file(path("noise-stress-input-cache.npz")),
            "contents": "Only the selected original segments/references plus the three reusable single-channel noise arrays; no noisy waveform copies.",
            "audit_sha256": sha256_file(path("noise-stress-dataset-audit.json")),
            "protocol_sha256": sha256_file(path("noise-stress-protocol.json")),
        },
    )
    verify_frozen(frozen)


def infer_segment(raw, fs, refs):
    # Exactly the public runtime, with default display SQIs; its internal cache
    # reuses native SQIs between QDB and the Challenge region aggregation.
    quality = recording_quality(raw, fs, config=QualityConfig())
    require(quality.challenge2017_noise_threshold == THRESHOLD, "Threshold changed.")
    require(
        len(quality.qdb_windows) == 3 and len(quality.severe_noise_regions) == 1,
        "Unexpected frozen runtime partition.",
    )
    require(
        all(w.qdb_quality_class is not None for w in quality.qdb_windows)
        and quality.challenge2017_noise_probability is not None,
        "Missing frozen inference.",
    )
    require(quality.qdb_quality_class is None and quality.score is None, "Invented recording score/class.")
    prepared, warnings = prepare_signal(raw, fs)
    stages, _ = filter_signal(prepared, fs, ProcessingConfig())
    peaks, detector = detect_r_peaks(stages["filtered"], fs)
    rpeak = beat_metrics(refs, peaks, fs, len(raw))
    windows = [w.model_dump(mode="json") for w in quality.qdb_windows]
    metrics = {
        "challenge_probability": quality.challenge2017_noise_probability,
        "challenge_warning": int(quality.challenge2017_noise_flag),
        **{
            f"qdb_class_{c}_rate": float(np.mean([w.qdb_quality_class == c for w in quality.qdb_windows]))
            for c in (1, 2, 3)
        },
        **{
            f"qdb_p{c}": float(
                np.mean([w.qdb_class_probabilities[f"class_{c}"] for w in quality.qdb_windows])
            )
            for c in (1, 2, 3)
        },
        "qdb_p3_median": float(
            np.median([w.qdb_class_probabilities["class_3"] for w in quality.qdb_windows])
        ),
        "requires_review": int(quality.combined_review_status == "requires_review"),
        "poor_quality": int(quality.combined_review_status == "poor_quality"),
        "no_additional_warning": int(quality.combined_review_status == "no_additional_warning"),
        **{k: rpeak[k] for k in ("tp", "fp", "fn", "sensitivity", "ppv", "f1")},
        **{
            name: quality.features[name].value if quality.features[name].available else None
            for name in FEATURE_NAMES
        },
    }
    return {
        "metrics": metrics,
        "qdb_native_windows": windows,
        "review_status": quality.combined_review_status,
        "severe_noise_region": quality.severe_noise_regions[0].model_dump(mode="json"),
        "sqi_summary": {k: v.model_dump(mode="json") for k, v in quality.features.items()},
        "rpeak": rpeak,
        "detector": detector,
        "preparation_warnings": warnings,
    }


def emit(output, value):
    output.write(json.dumps(clean_json(value), allow_nan=False, separators=(",", ":")) + "\n")
    output.flush()


def evaluate():
    protocol, audit = read("noise-stress-protocol.json"), read("noise-stress-dataset-audit.json")
    verify_frozen(protocol["protected_sha256_before"])
    manifest = read("noise-stress-input-cache-manifest.json")
    for name, key in (
        ("noise-stress-input-cache.npz", "sha256"),
        ("noise-stress-dataset-audit.json", "audit_sha256"),
        ("noise-stress-protocol.json", "protocol_sha256"),
    ):
        require(sha256_file(path(name)) == manifest[key], f"Input artifact changed: {name}")
    require(
        not path("noise-stress-predictions.jsonl").exists(), "Predictions already exist; do not repeat run."
    )
    inputs = np.load(path("noise-stress-input-cache.npz"))
    noise = {n: inputs["noise_" + n] for n in NOISE_TYPES}
    excerpts = {(x["segment_id"], x["noise_type"]): x for x in audit["noise_excerpts"]}
    started = time.perf_counter()
    with path("noise-stress-predictions.jsonl").open("x", encoding="utf-8") as output:
        # Every unmodified baseline is evaluated before any artificial-noise inference.
        for i, segment in enumerate(audit["segments"]):
            sid = segment["segment_id"]
            raw = inputs[sid]
            require(array_hash(raw) == segment["original_waveform_sha256"], "Baseline cache changed.")
            emit(
                output,
                {
                    "segment_id": sid,
                    "subject_id": segment["subject_id"],
                    "record_id": segment["record_id"],
                    "noise_type": "original",
                    "snr_db": None,
                    "input_waveform_sha256": array_hash(raw),
                    **infer_segment(raw, segment["sampling_rate"], inputs[sid + "_refs"]),
                },
            )
            if (i + 1) % 24 == 0:
                print(
                    f"Original baselines {i + 1}/{len(audit['segments'])}; elapsed {time.perf_counter() - started:.1f}s",
                    flush=True,
                )
        for i, segment in enumerate(audit["segments"]):
            sid, fs = segment["segment_id"], segment["sampling_rate"]
            raw, refs = inputs[sid], inputs[sid + "_refs"]
            for n in NOISE_TYPES:
                excerpt = excerpts[sid, n]
                fragment = noise[n][excerpt["noise_start_sample"] : excerpt["noise_end_sample"]]
                for snr in SNRS:
                    mixed, mixing = mix_noise(raw, fragment, snr)
                    emit(
                        output,
                        {
                            "segment_id": sid,
                            "subject_id": segment["subject_id"],
                            "record_id": segment["record_id"],
                            "noise_type": n,
                            "snr_db": snr,
                            "input_waveform_sha256": array_hash(mixed),
                            "mixing": mixing,
                            **infer_segment(mixed, fs, refs),
                        },
                    )
            require(array_hash(raw) == segment["original_waveform_sha256"], "Mixing changed original.")
            if (i + 1) % 6 == 0:
                print(
                    f"Stress originals {i + 1}/{len(audit['segments'])}; {18 * (i + 1)} noisy segments; elapsed {time.perf_counter() - started:.1f}s",
                    flush=True,
                )
    inputs.close()
    verify_frozen(protocol["protected_sha256_before"])
    save(
        "noise-stress-run.json",
        {
            "duration_seconds": time.perf_counter() - started,
            "predictions_sha256": sha256_file(path("noise-stress-predictions.jsonl")),
            "baseline_evaluated_once_before_noise": True,
            "workers": 1,
            "original_waveforms_unchanged": True,
        },
    )


def rho(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3 or len(np.unique(x[ok])) < 2 or len(np.unique(y[ok])) < 2:
        return None
    return float(spearmanr(x[ok], y[ok]).statistic)


def prediction_frame():
    rows = []
    with path("noise-stress-predictions.jsonl").open(encoding="utf-8") as source:
        for line in source:
            p = json.loads(line)
            rows.append(
                {k: p[k] for k in ("segment_id", "subject_id", "record_id", "noise_type", "snr_db")}
                | p["metrics"]
                | {
                    "snr_error_db": p.get("mixing", {}).get("snr_error_db"),
                    **{
                        f"qdb_p3_window_{i}": w["qdb_class_probabilities"]["class_3"]
                        for i, w in enumerate(p["qdb_native_windows"])
                    },
                }
            )
    return pd.DataFrame(rows)


METRICS = [
    "challenge_probability",
    "challenge_warning",
    *[f"qdb_class_{c}_rate" for c in (1, 2, 3)],
    "qdb_p1",
    "qdb_p2",
    "qdb_p3",
    "qdb_p3_median",
    "requires_review",
    "poor_quality",
    "no_additional_warning",
    "sensitivity",
    "ppv",
    "f1",
    *FEATURE_NAMES,
]


def subject_conditions(frame):
    # Repeated records/segments have equal weight within subject; every subject
    # has equal weight in the resulting population summaries.
    group = frame.groupby(["subject_id", "noise_type", "snr_db"], dropna=False, sort=False)
    result = group[METRICS].mean().reset_index()
    counts = group.agg(
        segments=("segment_id", "size"),
        unique_original_segments=("segment_id", "nunique"),
        records=("record_id", "nunique"),
        tp=("tp", "sum"),
        fp=("fp", "sum"),
        fn=("fn", "sum"),
    ).reset_index()
    return result.merge(counts, on=["subject_id", "noise_type", "snr_db"], validate="one_to_one")


def condition_summary(frame):
    subject = subject_conditions(frame)
    rows = []
    groups = list(frame.groupby(["noise_type", "snr_db"], dropna=False, sort=False))
    groups += [(("overall", snr), frame.loc[frame.snr_db == snr]) for snr in SNRS]
    for (noise_type, snr), data in groups:
        if data.empty:
            continue
        per_subject = data.groupby("subject_id")[METRICS].mean()
        row = {
            "noise_type": noise_type,
            "snr_db": None if pd.isna(snr) else snr,
            "subjects": data.subject_id.nunique(),
            "records": data.record_id.nunique(),
            "segments": len(data),
            "unique_original_segments": data.segment_id.nunique(),
            "native_qdb_windows": 3 * len(data),
            **{m: per_subject[m].mean() for m in METRICS},
            "challenge_probability_subject_median": per_subject.challenge_probability.median(),
            "challenge_probability_segment_median": data.challenge_probability.median(),
            "qdb_p3_subject_median": per_subject.qdb_p3.median(),
            "qdb_p3_median_of_segment_medians": data.qdb_p3_median.median(),
            "qdb_p3_native_window_median": float(
                np.median(data[[f"qdb_p3_window_{i}" for i in range(3)]].to_numpy())
            ),
            "raw_challenge_warning_rate": data.challenge_warning.mean(),
            "tp": int(data.tp.sum()),
            "fp": int(data.fp.sum()),
            "fn": int(data.fn.sum()),
        }
        tp, fp, fn = (row[k] for k in ("tp", "fp", "fn"))
        row.update(
            pooled_beat_sensitivity=tp / (tp + fn) if tp + fn else None,
            pooled_beat_ppv=tp / (tp + fp) if tp + fp else None,
            pooled_beat_f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        )
        row.update({m + "_subjects_available": int(per_subject[m].notna().sum()) for m in METRICS})
        rows.append(row)
    return subject, pd.DataFrame(rows)


def trend_and_relationships(subject):
    records = []
    for (sid, noise_type), g in subject.loc[subject.noise_type != "original"].groupby(
        ["subject_id", "noise_type"]
    ):
        require(set(g.snr_db) == set(SNRS), "Subject lacks one or more fixed noise levels.")
        row = {"subject_id": sid, "noise_type": noise_type}
        for m in (
            "challenge_probability",
            "challenge_warning",
            "qdb_p3",
            "qdb_class_3_rate",
            "f1",
            "sensitivity",
            "ppv",
            "detector_agreement_sqi",
            "spectral_sqi",
            "baseline_wander_ratio",
        ):
            row["worsening_vs_" + m] = rho(-g.snr_db, g[m])
        for probability in ("challenge_probability", "qdb_p3"):
            for outcome in ("f1", "sensitivity", "ppv"):
                row[probability + "_vs_" + outcome] = rho(g[probability], g[outcome])
        low, high = g.loc[g.snr_db == -6].iloc[0], g.loc[g.snr_db == 24].iloc[0]
        row.update(
            delta_f1_minus6_vs24=low.f1 - high.f1,
            delta_probability_minus6_vs24=low.challenge_probability - high.challenge_probability,
        )
        records.append(row)
    trends = pd.DataFrame(records)
    summary = []
    for noise_type, g in trends.groupby("noise_type", sort=False):
        for metric in [c for c in trends if "_vs_" in c and not c.startswith("delta_")]:
            expected_positive = metric.startswith("worsening_vs_") and metric not in {
                "worsening_vs_f1",
                "worsening_vs_sensitivity",
                "worsening_vs_ppv",
                "worsening_vs_detector_agreement_sqi",
                "worsening_vs_spectral_sqi",
            }
            values = g[metric].astype(float)
            expected = (values > 0) if expected_positive else (values < 0)
            summary.append(
                {
                    "noise_type": noise_type,
                    "metric": metric,
                    "subjects": len(g),
                    "defined_subjects": int(values.notna().sum()),
                    "undefined_subjects": int(values.isna().sum()),
                    "zero_subjects": int((values == 0).sum()),
                    "expected_direction_subjects": int(expected.sum()),
                    "expected_direction_percent_all_subjects": 100 * expected.mean(),
                    "expected_direction_percent_defined": 100 * expected.sum() / values.notna().sum()
                    if values.notna().any()
                    else None,
                    "median_spearman": values.median(),
                    "q25_spearman": values.quantile(0.25),
                    "q75_spearman": values.quantile(0.75),
                    "min_spearman": values.min(),
                    "max_spearman": values.max(),
                }
            )
    return trends, pd.DataFrame(summary)


def paired_summary(subject):
    original = subject.loc[subject.noise_type == "original"].set_index("subject_id")
    rng = np.random.default_rng(20260913)
    rows = []
    for (noise_type, snr), g in subject.loc[subject.noise_type != "original"].groupby(
        ["noise_type", "snr_db"]
    ):
        g = g.set_index("subject_id").sort_index()
        for metric in ("challenge_probability", "challenge_warning", "qdb_p3", "f1", "sensitivity", "ppv"):
            delta = (g[metric] - original.loc[g.index, metric]).dropna().to_numpy()
            boot = delta[rng.integers(0, len(delta), size=(2000, len(delta)))].mean(axis=1)
            rows.append(
                {
                    "noise_type": noise_type,
                    "snr_db": snr,
                    "metric": metric,
                    "subjects": len(delta),
                    "mean_paired_difference": delta.mean(),
                    "median_paired_difference": np.median(delta),
                    "subject_bootstrap_95_low": np.quantile(boot, 0.025),
                    "subject_bootstrap_95_high": np.quantile(boot, 0.975),
                }
            )
    return pd.DataFrame(rows)


def sanity_check():
    """One fixed 05:00-05:30 segment in each of the 12 official records."""
    audit = read("noise-stress-dataset-audit.json")
    archive_path = Path(audit["archives"]["nstdb"]["path"])
    inputs = np.load(path("noise-stress-input-cache.npz"))
    rows = []
    with zipfile.ZipFile(archive_path) as archive:
        prefix, _ = root_members(archive)
        for item in audit["nstdb"]:
            if item["record_id"] in NOISE_TYPES:
                continue
            rid = item["record_id"]
            match = re.fullmatch(r"(118|119)e(24|18|12|06|00|_6)", rid)
            require(match is not None, "Unexpected official sanity record.")
            source, suffix = match.groups()
            snr = -6 if suffix == "_6" else int(suffix)
            with tempfile.TemporaryDirectory(prefix="step2-sanity-") as folder:
                local = local_record(archive, prefix, rid, folder)
                h = wfdb.rdheader(local)
                ch = select_lead(h)
                start, end = round(300 * h.fs), round(330 * h.fs)
                x = wfdb.rdrecord(local, sampfrom=start, sampto=end, channels=[ch]).p_signal[:, 0]
                reference = wfdb.rdann(local, "atr")
                refs = beat_samples(reference.sample, reference.symbol, start, end)
                p = infer_segment(x, h.fs, refs)
                original = inputs[source + "_0"]
                difference = x - original
                delta_rms = float(np.sqrt(np.mean(difference**2)))
                centered_delta_rms = float(np.std(difference))
                rows.append(
                    {
                        "official_record_id": rid,
                        "source_record": source,
                        "official_nominal_snr_db": snr,
                        "start_seconds": 300,
                        "duration_seconds": 30,
                        "channel_index": ch,
                        "difference_rms_mv_from_original": delta_rms,
                        "difference_mean_mv_from_original": float(difference.mean()),
                        "centered_difference_rms_mv_from_original": centered_delta_rms,
                        "local_centered_rms_snr_db": float(
                            20 * np.log10(np.std(original) / centered_delta_rms)
                        ),
                        "note": "Official SNR is not our excerpt RMS SNR. Local header interpretation includes a substantial DC offset; report it separately and center the difference for noise ordering. Detector/quality receive the unaltered WFDB physical waveform. Sanity only, never calibration or primary-population augmentation.",
                        **p["metrics"],
                    }
                )
    inputs.close()
    result = pd.DataFrame(rows)
    ordering = {
        source: bool(
            np.all(
                np.diff(
                    g.sort_values(
                        "official_nominal_snr_db", ascending=False
                    ).centered_difference_rms_mv_from_original
                )
                > 0
            )
        )
        for source, g in result.groupby("source_record")
    }
    save_csv("noise-stress-official-sanity.csv", result)
    return {
        "segments": len(rows),
        "additional_primary_subjects": 0,
        "added_noise_rms_increases_with_worsening_nominal_snr": ordering,
        "rows": rows,
    }


def summarize():
    frame = prediction_frame()
    audit = read("noise-stress-dataset-audit.json")
    expected = audit["original_segment_count"] + audit["primary_noisy_segment_count"]
    require(len(frame) == expected, "Primary run is incomplete.")
    subject, condition = condition_summary(frame)
    trends, trend_summary = trend_and_relationships(subject)
    paired = paired_summary(subject)
    population = []
    for noise_type, g in condition.loc[condition.noise_type != "original"].groupby("noise_type"):
        g = g.sort_values("snr_db", ascending=False)
        for metric in (
            "challenge_probability",
            "challenge_warning",
            "qdb_p3",
            "qdb_class_3_rate",
            "f1",
            "detector_agreement_sqi",
            "spectral_sqi",
            "baseline_wander_ratio",
        ):
            differences = np.diff(g[metric])
            population.append(
                {
                    "noise_type": noise_type,
                    "metric": metric,
                    "spearman_worsening_snr": rho(-g.snr_db, g[metric]),
                    "increasing_adjacent_steps": int((differences > 0).sum()),
                    "decreasing_adjacent_steps": int((differences < 0).sum()),
                    "tied_adjacent_steps": int((differences == 0).sum()),
                }
            )
    save_csv("noise-stress-segment-results.csv", frame)
    save_csv("noise-stress-subject-results.csv", subject)
    save_csv("noise-stress-condition-results.csv", condition)
    save_csv("noise-stress-subject-trends.csv", trends)
    save_csv("noise-stress-trend-summary.csv", trend_summary)
    save_csv("noise-stress-paired-differences.csv", paired)
    save_csv(
        "rpeak-noise-results.csv",
        frame[
            [
                "segment_id",
                "subject_id",
                "record_id",
                "noise_type",
                "snr_db",
                "tp",
                "fp",
                "fn",
                "sensitivity",
                "ppv",
                "f1",
            ]
        ],
    )
    # Rank failures descriptively; do not define a new usability cutoff.
    original = subject.loc[subject.noise_type == "original"].set_index("subject_id")
    severe = subject.loc[subject.snr_db == -6].copy()
    severe["f1_difference_from_original"] = [
        r.f1 - original.loc[r.subject_id, "f1"] for r in severe.itertuples()
    ]
    failure_tables = {}
    for noise_type in NOISE_TYPES:
        g = severe.loc[severe.noise_type == noise_type]
        columns = [
            "subject_id",
            "noise_type",
            "f1",
            "f1_difference_from_original",
            "challenge_probability",
            "challenge_warning",
            "qdb_class_3_rate",
            "poor_quality",
            "requires_review",
        ]
        failure_tables[noise_type] = {
            "largest_f1_drops": g.nsmallest(8, "f1_difference_from_original")[columns].to_dict("records"),
            "lowest_f1_among_subjects_with_no_challenge_warnings_at_minus6": g.loc[g.challenge_warning == 0]
            .nsmallest(8, "f1")[columns]
            .to_dict("records"),
        }
    sanity = sanity_check()
    result = {
        "study": "controlled noise-stress robustness study",
        "exact_official_reproduction": False,
        "method": METHOD,
        "record_count": audit["record_count"],
        "subject_count": audit["subject_count"],
        "original_segments": audit["original_segment_count"],
        "noisy_segments": audit["primary_noisy_segment_count"],
        "total_primary_segments": len(frame),
        "native_qdb_windows": 3 * len(frame),
        "max_abs_snr_error_db": frame.snr_error_db.abs().max(),
        "condition_results": condition.to_dict("records"),
        "subject_trend_summary": trend_summary.to_dict("records"),
        "paired_differences": paired.to_dict("records"),
        "subject_specific_failures": failure_tables,
        "population_trends": population,
        "baseline_flagged_segments": frame.loc[
            (frame.noise_type == "original") & ((frame.challenge_warning == 1) | (frame.poor_quality == 1)),
            [
                "segment_id",
                "subject_id",
                "challenge_probability",
                "challenge_warning",
                "qdb_class_3_rate",
                "requires_review",
                "poor_quality",
                "sensitivity",
                "ppv",
                "f1",
            ],
        ].to_dict("records"),
        "official_sanity": sanity,
        "definitions": read("noise-stress-protocol.json"),
        "limitations": [
            "Synthetic addition to already imperfect original ECG; SNR is corruption level, not a quality label.",
            "RMS adaptation differs from official NST scaling; native noise amplitude calibration is unspecified.",
            "Fixed three segments per record cannot represent every rhythm or artifact episode; no outcome-based exclusions.",
            "47 documented subjects, two records from one subject; repeated noise copies and shared noise sources are dependent.",
            "Baseline warning rate is not an adjudicated false-positive rate: originals lack independent quality labels.",
            "Single deterministic ECG lead and noise channel; finite shared noise sources, possible overlapping excerpts.",
            "Reference beat matching excludes ventricular flutter waves and a fixed 250 ms edge; no quality/rhythm labels changed.",
            "QDB window and Challenge region targets/durations differ; descriptive QDB summaries are not a new native class.",
            "Bootstrap intervals resample subjects only and do not capture new-noise-source uncertainty; exploratory correlations have no p-values.",
            "Robustness evidence is neither clinical validation nor independent real-world or universal ECG quality validation.",
        ],
    }
    from research.step2_noise_stress_report import measured_findings, plot_results, render_report

    result["measured_findings"] = measured_findings(result)
    save("noise-stress-results.json", result)
    plot_results(result)
    with path("noise-stress-report.md").open("x", encoding="utf-8") as output:
        output.write(render_report(result))
    verify_frozen(result["definitions"]["protected_sha256_before"])


def verify():
    from research.butqdb_model import probabilities as original_qdb_probabilities
    from research.challenge2017_data import aggregate_windows
    from research.challenge2017_model import probability as original_challenge_probability

    protocol, audit = read("noise-stress-protocol.json"), read("noise-stress-dataset-audit.json")
    after = verify_frozen(protocol["protected_sha256_before"])
    rows = []
    errors, preserved, expected_refs, seen = [], [], {}, set()
    qdb_features, qdb_saved, challenge_features, challenge_saved = [], [], [], []
    manifest = read("noise-stress-input-cache-manifest.json")
    require(sha256_file(path("noise-stress-input-cache.npz")) == manifest["sha256"], "Input cache changed.")
    require(
        sha256_file(path("noise-stress-predictions.jsonl"))
        == read("noise-stress-run.json")["predictions_sha256"],
        "Predictions changed after evaluation.",
    )
    segments = {s["segment_id"]: s for s in audit["segments"]}
    with path("noise-stress-predictions.jsonl").open(encoding="utf-8") as source:
        for index, line in enumerate(source):
            p = json.loads(line)
            key = (p["segment_id"], p["noise_type"], p["snr_db"])
            require(key not in seen, "Duplicate evaluation condition.")
            seen.add(key)
            require(p["severe_noise_region"]["threshold"] == THRESHOLD, "Threshold changed in output.")
            if p["noise_type"] == "original":
                require(index < len(segments), "Baselines were not all evaluated first.")
                preserved.append(
                    p["input_waveform_sha256"] == segments[p["segment_id"]]["original_waveform_sha256"]
                )
                expected_refs[p["segment_id"]] = p["rpeak"]["reference_full_segment"]
            else:
                errors.append(abs(p["mixing"]["snr_error_db"]))
                require(
                    p["rpeak"]["reference_full_segment"] == expected_refs[p["segment_id"]],
                    "Beat references changed.",
                )
            region = p["severe_noise_region"]
            require(region["flagged"] == (region["probability"] >= THRESHOLD), "Flag/threshold mismatch.")
            from app.quality.research_runtime import staged_review

            window_values = []
            for w in p["qdb_native_windows"]:
                values = {k: v["value"] if v["available"] else None for k, v in w["features"].items()}
                window_values.append(values)
                qdb_features.append(values)
                qdb_saved.append([w["qdb_class_probabilities"][f"class_{c}"] for c in (1, 2, 3)])
                require(
                    w["combined_review_status"] == staged_review(w["qdb_quality_class"], region["flagged"]),
                    "Native staged status mismatch.",
                )
            challenge_features.append(aggregate_windows(window_values))
            challenge_saved.append(region["probability"])
            rows.append(p["metrics"])
    expected_keys = {(sid, "original", None) for sid in segments}
    expected_keys |= {(sid, noise, snr) for sid in segments for noise in NOISE_TYPES for snr in SNRS}
    require(seen == expected_keys and all(preserved), "Coverage or baseline preservation failed.")
    require(max(errors) < 1e-10, "SNR accuracy failed.")
    qdb_model, challenge_model = research_model_state("qdb"), research_model_state("challenge2017")
    require(
        not any(k.startswith("powerline_ratio_") for k in challenge_model["feature_list"]),
        "Cannot replay Challenge from native QDB features with a different mains setting.",
    )
    qdb_error = float(
        np.max(np.abs(original_qdb_probabilities(pd.DataFrame(qdb_features), qdb_model) - qdb_saved))
    )
    challenge_error = float(
        np.max(
            np.abs(
                original_challenge_probability(pd.DataFrame(challenge_features), challenge_model)
                - challenge_saved
            )
        )
    )
    require(
        qdb_error < 1e-13 and challenge_error < 1e-13,
        "Saved predictions differ from original frozen helpers.",
    )
    frame = prediction_frame()
    _, condition = condition_summary(frame)
    saved = pd.read_csv(path("noise-stress-condition-results.csv"))
    pd.testing.assert_frame_equal(
        condition.reset_index(drop=True), saved, check_dtype=False, atol=1e-14, rtol=1e-13
    )
    model_names = (
        "butqdb-sqi-v2-research.json",
        "challenge2017-noise-sqi-v1.json",
        "challenge2011-sqi-v2-research.json",
    )
    save(
        "noise-stress-verification.json",
        {
            "technical_verification_passed": True,
            "scientific_pass_fail": "Not defined; see measured outcomes and limitations.",
            "primary_rows": len(rows),
            "original_rows": len(preserved),
            "noisy_rows": len(errors),
            "max_abs_snr_error_db": max(errors),
            "median_abs_snr_error_db": float(np.median(errors)),
            "baseline_preserved": all(preserved),
            "complete_fixed_coverage": True,
            "unchanged_reference_beats": True,
            "unchanged_staged_status_rules": True,
            "max_frozen_qdb_replay_error": qdb_error,
            "max_frozen_challenge_replay_error": challenge_error,
            "subject_aware_summary_recomputed_from_cached_predictions": True,
            "frozen_threshold": THRESHOLD,
            "protected_sha256_before": protocol["protected_sha256_before"],
            "protected_sha256_after": after,
            "model_sha256_before": {
                n: protocol["protected_sha256_before"]["research/models/" + n] for n in model_names
            },
            "model_sha256_after": {n: after["research/models/" + n] for n in model_names},
            "artifact_sha256": {
                p.name: sha256_file(p) for p in sorted(REPORTS.glob("step2-*")) if p.is_file()
            },
            "no_retraining_recalibration_or_threshold_change": True,
            "step1_frozen": True,
            "step2_implementation_sha256": {
                p.name: sha256_file(p)
                for p in [
                    BASE / "step2_noise_stress.py",
                    BASE / "step2_noise_stress_report.py",
                    BASE.parent / "tests/test_step2_noise_stress.py",
                ]
            },
        },
    )
    print(
        f"Verified {len(rows)} primary rows; maximum SNR error {max(errors):.3g} dB; all protected files unchanged."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "evaluate", "summarize", "verify"])
    args = parser.parse_args()
    globals()[args.stage]()


if __name__ == "__main__":
    main()
