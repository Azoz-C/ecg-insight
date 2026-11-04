"""Frozen, bounded LUDB development comparison; no inferred P/T references.

The only exported results are aggregate statistics, not samples or annotations.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import platform
import time
import tracemalloc
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from app.models import ConfirmedImport, ProcessingConfig
from app.processing.delineation import HYBRID_METHOD, delineate_region
from app.processing.pipeline import analyze
from research.priority6b.acquisition import development_record_path, parse_checksums
from research.priority6b.ludb_reference import load_development_record, match_qrs_to_r, reference_beats
from research.priority6c.evaluation import _observed_mask, metric_summary, qrs_prediction, sha256_file
from research.priority6cr.association import diagnose_intervening_activity
from research.priority6cr.pt import refine_pt
from research.priority6cr.qrs import refine_qrs

PROJECT = Path(__file__).resolve().parents[3]
CONFIG = {
    "baseline": "dwt_cwt_onset", "qrs_candidate": "slope_envelope_v1",
    "pt_candidate": "pt_detrended_extremum_v1", "association": "intervening_slope_diagnostic_v1",
    "record_selection": "first_12_preserved_development_manifest_order", "record_count": 12,
    "leads": ["i", "ii", "v1"], "native_fs_hz": 500,
    "reference": "same_lead_complete_observed_qrs_groups_only_provisional_semantics",
    "matching": "one_to_one_degree_one_detected_R_inside_inclusive_qrs", "p_t_reference": "NOT_EVALUABLE",
    "region": "0_to_(samples_minus_1)/fs", "statistics": "event_weighted_descriptive_linear_p95",
    "scope": "exposed_development_only_no_reserved_or_independent_data", "version": 1,
}
SOURCE_FILES = (
    "backend/app/models.py", "backend/app/processing/delineation.py", "backend/app/processing/filters.py",
    "backend/app/processing/preprocessing.py", "backend/app/processing/beats.py", "backend/app/processing/features.py",
    "backend/app/processing/quality.py", "backend/app/processing/rhythm.py", "backend/app/quality/validity.py",
    "backend/app/processing/pipeline.py", "backend/app/processing/peaks.py", "backend/app/processing/validity.py",
    "backend/app/processing/qualified.py", "backend/research/priority6b/acquisition.py",
    "backend/research/priority6b/ludb_reference.py", "backend/research/priority6c/evaluation.py",
    "backend/research/priority6c/guards.py", "backend/research/priority6cr/__init__.py",
    "backend/research/priority6cr/qrs.py", "backend/research/priority6cr/pt.py",
    "backend/research/priority6cr/association.py", "backend/research/priority6cr/evaluation.py",
    "backend/tests/test_priority6cr_qrs.py", "backend/tests/test_priority6cr_pt.py",
    "backend/tests/test_priority6cr_association.py", "backend/tests/test_priority6cr_evaluation.py",
    "backend/pyproject.toml", "backend/uv.lock", "docs/priority6/phase6cr/development-protocol.md",
)
VERSIONS = ("neurokit2", "wfdb", "numpy", "scipy", "pydantic", "pandas", "PyWavelets", "scikit-learn")
OUTCOMES = ("qrs_onset", "qrs_offset", "qrs_duration_ms")


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def make_freeze(root):
    manifest = _json(root / "development/manifest.json")
    selected = manifest["record_ids"][: CONFIG["record_count"]]
    if len(selected) != CONFIG["record_count"] or len(set(selected)) != len(selected):
        raise ValueError("invalid_development_selection")
    spec = importlib.util.find_spec("neurokit2.ecg.ecg_delineate")
    if spec is None or spec.origin is None:
        raise ValueError("neurokit_source_unavailable")
    return {
        "base_head": "09aeb76f8445cb5a84121667bc4941442dcb7f31", "configuration": CONFIG,
        "selected_development_record_ids": selected,
        "development_manifest_sha256": sha256_file(root / "development/manifest.json"),
        "official_manifest_sha256": sha256_file(root / "custody/release-metadata/SHA256SUMS.txt"),
        "source_sha256": {path: sha256_file(PROJECT / path) for path in SOURCE_FILES},
        "versions": {name: importlib.metadata.version(name) for name in VERSIONS},
        "python_version": platform.python_version(), "processing_config": ProcessingConfig().model_dump(),
        "neurokit_delineate_sha256": sha256_file(Path(spec.origin)),
    }


def validate_freeze(root, frozen):
    if make_freeze(root) != frozen:
        raise ValueError("frozen_identity_or_selection_mismatch")


def summarize(events, fs):
    """Each event is an eligible reference, matched or not; paired uses common cases."""
    result = {}
    for outcome in OUTCOMES:
        b, c, common_b, common_c = [], [], [], []
        baseline_only = candidate_only = 0
        for event in events:
            ref = event["reference"][outcome]
            values = [event[method][outcome] for method in ("baseline", "candidate")]
            scale = 1 if outcome == "qrs_duration_ms" else 1000 / fs
            errors = [None if value is None else (value - ref) * scale for value in values]
            if errors[0] is not None:
                b.append(errors[0])
            if errors[1] is not None:
                c.append(errors[1])
            if all(error is not None for error in errors):
                common_b.append(errors[0]); common_c.append(errors[1])
            elif errors[0] is not None:
                baseline_only += 1
            elif errors[1] is not None:
                candidate_only += 1
        eligible = len(events)
        result[outcome] = {
            "eligible": eligible, "matched": sum(event["matched"] for event in events),
            "baseline": {"coverage": len(b) / eligible if eligible else None, **metric_summary(b)},
            "candidate": {"coverage": len(c) / eligible if eligible else None, **metric_summary(c)},
            "baseline_only": baseline_only, "candidate_only": candidate_only,
            "baseline_common": metric_summary(common_b), "candidate_common": metric_summary(common_c),
            "common_worse_count": sum(abs(y) > abs(x) for x, y in zip(common_b, common_c, strict=True)),
            "common_better_count": sum(abs(y) < abs(x) for x, y in zip(common_b, common_c, strict=True)),
        }
    return result


def _sample(beat, name):
    point = beat.get("landmarks", {}).get(name, {})
    value = point.get("sample_index")
    return int(value) if point.get("status") == "complete" and isinstance(value, int) else None


def _shift_summary(values):
    return {"count": len(values), "negative": sum(x < 0 for x in values),
            "positive": sum(x > 0 for x in values), "zero": sum(x == 0 for x in values),
            "median_signed_ms": float(np.median(values)) if values else None,
            "maximum_absolute_ms": float(np.max(np.abs(values))) if values else None}


def run(root, frozen):
    validate_freeze(root, frozen)  # before any development waveform is opened
    checksums = parse_checksums((root / "custody/release-metadata/SHA256SUMS.txt").read_bytes())
    events, by_lead = [], defaultdict(list)
    counts, reasons, times = Counter(), Counter(), Counter()
    shifts = defaultdict(list)
    config = ProcessingConfig()
    for record in frozen["selected_development_record_ids"]:
        for lead in CONFIG["leads"]:
            counts["requested_record_leads"] += 1
            try:
                path = development_record_path(root, record)
                for suffix in ("hea", "dat", lead):
                    if checksums.get("data/" + record + "." + suffix) != sha256_file(path.with_suffix("." + suffix)):
                        raise ValueError("source_checksum_mismatch")
                data = load_development_record(root, record, lead)
                if data["fs"] != 500 or data["sample_count"] != 5000:
                    raise ValueError("unexpected_record_format")
                fs = data["fs"]
                source_mask = _observed_mask(data["validity"], data["signal_mv"])
                all_refs = reference_beats(data["annotations"]["waves"], source_mask, fs)
                refs = [ref for ref in all_refs if ref["qrs_duration_ms"] is not None]
                counts["qrs_groups"] += len(all_refs)
                counts["qrs_ineligible_support"] += len(all_refs) - len(refs)
                counts["parser_rejected_groups"] += len(data["annotations"]["rejected"])
            except Exception as exc:  # noqa: BLE001 - keep failure denominator visible
                counts["source_failure_" + type(exc).__name__] += 1
                continue
            try:
                t = time.perf_counter()
                analysis, arrays = analyze(data["signal_mv"], fs, config, True, data_validity=data["validity"])
                times["preprocessing_s"] += time.perf_counter() - t
                analysis.import_configuration = ConfirmedImport(
                    source_validity=data["validity"], selected_signal_column=lead, selected_time_column=None,
                    sampling_rate=fs, sampling_rate_source="file_metadata", signal_units="mV",
                    time_units=None, duration=analysis.summary.duration,
                )
                spans = [s.model_dump(mode="json") for s in analysis.qualified.spans
                         if s.status == "complete" and s.channel == lead]
                span_map = {s["id"]: s for s in spans}
                peaks = [{"sample_index": b.sample, "span_id": b.span_id, "channel": b.channel}
                         for b in analysis.qualified.beats if b.span_id in span_map and b.channel == lead]
                signal = arrays["qualified_filtered"]
                observed = _observed_mask(analysis.data_validity, signal)
                t = time.perf_counter()
                baseline = delineate_region(f"6cr:{record}:{lead}", analysis, arrays, 0.0, 4999 / fs,
                                            method="dwt_cwt_onset")
                times["baseline_s"] += time.perf_counter() - t
                if baseline["method"] != HYBRID_METHOD or baseline["method_version"] != frozen["versions"]["neurokit2"]:
                    raise ValueError("baseline_identity_mismatch")
                if (baseline.get("coverage", {}).get("provenance") != "source"
                        or baseline.get("coverage", {}).get("channel") != lead):
                    raise ValueError("source_provenance_or_channel_mismatch")
                beats = baseline["beats"]
                detected = [int(beat["sample_index"]) for beat in beats]
                matching = match_qrs_to_r([(ref["qrs"]["onset"], ref["qrs"]["offset"]) for ref in refs], detected)
                pairs = dict(matching["pairs"])
                counts["processed_record_leads"] += 1
                counts["detected_beats"] += len(beats)
                counts["matched_qrs"] += len(pairs)
                counts["unmatched_reference"] += len(matching["unmatched_reference"])
                counts["ambiguous_reference"] += len(matching["ambiguous_reference"])
                counts["unmatched_detection"] += len(matching["unmatched_detection"])
                candidate_by_index = {}
                t = time.perf_counter()
                for index, beat in enumerate(beats):
                    pred = qrs_prediction(beat)
                    refined = dict(pred)
                    sid = beat["span_id"]
                    try:
                        if pred["qrs_onset"] is None or pred["qrs_offset"] is None:
                            raise ValueError("baseline_endpoint_unavailable")
                        sp = span_map[sid]
                        neighbors = [int(p["sample_index"]) for p in peaks if p["span_id"] == sid
                                     and p["sample_index"] != beat["sample_index"]]
                        res = refine_qrs(signal, fs, int(beat["sample_index"]), pred["qrs_onset"],
                                         pred["qrs_offset"], span=(int(sp["start"]), int(sp["end"])),
                                         observed=observed, neighboring_rs=neighbors)
                        refined["qrs_onset"], refined["qrs_offset"] = res["onset"], res["offset"]
                        if pred["qrs_duration_ms"] is not None:
                            refined["qrs_duration_ms"] = (res["offset"] - res["onset"]) / fs * 1000
                        reasons["qrs:" + res["audit"]["decision"]] += 1
                        for field in ("qrs_onset", "qrs_offset"):
                            shifts[field].append((refined[field] - pred[field]) / fs * 1000)
                    except Exception as exc:  # noqa: BLE001 - candidate failures are not silent fallback
                        reasons["qrs_failure:" + type(exc).__name__ + ":" + str(exc)] += 1
                        refined = dict.fromkeys(OUTCOMES)
                    candidate_by_index[index] = refined
                times["qrs_candidate_s"] += time.perf_counter() - t
                t = time.perf_counter()
                try:
                    pt = refine_pt(baseline, qualified_peaks=peaks, qualified_spans=spans,
                                   observed=observed, signal=signal)
                    for item in pt["audit"]:
                        if "decision" in item:
                            reasons["pt:" + item["field"] + ":" + item["decision"] + ":" + str(item["reason"])] += 1
                            if item["decision"] == "relocated":
                                shifts[item["field"]].append(item["shift_ms"])
                                shifts[lead + ":" + item["field"]].append(item["shift_ms"])
                    for original, revised in zip(beats, pt["beats"], strict=True):
                        for name in ("p_peak", "t_peak"):
                            counts["pt_baseline_available:" + name] += _sample(original, name) is not None
                            counts["pt_candidate_available:" + name] += _sample(revised, name) is not None
                            counts["pt_baseline_available:" + lead + ":" + name] += _sample(original, name) is not None
                            counts["pt_candidate_available:" + lead + ":" + name] += _sample(revised, name) is not None
                except Exception as exc:  # noqa: BLE001
                    counts["pt_failure_" + type(exc).__name__] += 1
                times["pt_candidate_s"] += time.perf_counter() - t
                t = time.perf_counter()
                for beat in beats:
                    sid = beat["span_id"]
                    if sid not in span_map:
                        reasons["association:unavailable:missing_span"] += 1
                        continue
                    sp = span_map[sid]
                    result = diagnose_intervening_activity(
                        signal, fs=fs, span_start=int(sp["start"]), span_end=int(sp["end"]), observed=observed,
                        r_sample=int(beat["sample_index"]), qrs_onset=_sample(beat, "qrs_onset"),
                        qrs_offset=_sample(beat, "qrs_offset"), t_offset=_sample(beat, "t_offset"),
                        detected_r=[int(p["sample_index"]) for p in peaks if p["span_id"] == sid],
                    )
                    reasons["association:" + result["state"] + ":" + result["reason"]] += 1
                times["association_diagnostic_s"] += time.perf_counter() - t
                for index, ref in enumerate(refs):
                    match = pairs.get(index)
                    qrs = ref["qrs"]
                    event = {"reference": {"qrs_onset": qrs["onset"], "qrs_offset": qrs["offset"],
                                            "qrs_duration_ms": ref["qrs_duration_ms"]},
                             "matched": match is not None,
                             "baseline": qrs_prediction(beats[match]) if match is not None else dict.fromkeys(OUTCOMES),
                             "candidate": candidate_by_index[match] if match is not None else dict.fromkeys(OUTCOMES)}
                    events.append(event); by_lead[lead].append(event)
            except Exception as exc:  # noqa: BLE001 - keep eligible references in denominator
                counts["processing_failure_" + type(exc).__name__] += 1
                for ref in refs:
                    qrs = ref["qrs"]
                    event = {"reference": {"qrs_onset": qrs["onset"], "qrs_offset": qrs["offset"],
                                            "qrs_duration_ms": ref["qrs_duration_ms"]}, "matched": False,
                             "baseline": dict.fromkeys(OUTCOMES), "candidate": dict.fromkeys(OUTCOMES)}
                    events.append(event); by_lead[lead].append(event)
    if len(events) != counts["qrs_groups"] - counts["qrs_ineligible_support"]:
        raise ValueError("reference_denominator_mismatch")
    return {"classification": "exploratory_exposed_development_not_independent", "configuration": CONFIG,
            "counts": dict(sorted(counts.items())), "reasons": dict(sorted(reasons.items())),
            "qrs": summarize(events, 500), "qrs_by_lead": {k: summarize(v, 500) for k, v in by_lead.items()},
            "shifts_ms": {k: _shift_summary(v) for k, v in shifts.items()},
            "pt_and_intervals_accuracy": "NOT_EVALUABLE_unverified_wave_identity_and_same_beat_reference",
            "times_seconds": dict(sorted(times.items()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--create-freeze", action="store_true")
    args = parser.parse_args()
    if args.create_freeze:
        with args.freeze.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(make_freeze(args.root), f, sort_keys=True, indent=2, allow_nan=False); f.write("\n")
        print("Prospective freeze written before development waveform access.")
        return
    if args.output is None or args.output.exists():
        raise ValueError("new_output_required")
    frozen = _json(args.freeze)
    tracemalloc.start()
    start = time.perf_counter()
    result = run(args.root, frozen)
    _, peak = tracemalloc.get_traced_memory()
    result["execution"] = {"python": platform.python_version(), "platform": platform.platform(),
                           "processor": platform.processor(), "wall_s": time.perf_counter() - start,
                           "tracemalloc_peak_bytes": peak, "freeze_sha256": sha256_file(args.freeze)}
    encoded = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(encoded)
    print(json.dumps({"status": result["classification"], "sha256": hashlib.sha256(encoded.encode()).hexdigest(),
                      "counts": result["counts"]}, sort_keys=True))


if __name__ == "__main__":
    main()
