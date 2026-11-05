"""Frozen development-only v2 comparison, with isolated candidate failures.

No P/T reference association is inferred; output contains aggregate statistics
only. A candidate exception must never erase a successful baseline evaluation.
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

from app.models import ConfirmedImport, ProcessingConfig
from app.processing.delineation import HYBRID_METHOD, delineate_region
from app.processing.pipeline import analyze
from research.priority6b.acquisition import development_record_path, parse_checksums
from research.priority6b.ludb_reference import load_development_record, match_qrs_to_r, reference_beats
from research.priority6c.evaluation import _observed_mask, qrs_prediction, sha256_file
from research.priority6cr.association import diagnose_intervening_activity
from research.priority6cr.evaluation import _sample, _shift_summary, summarize
from research.priority6cr.pt import refine_pt
from research.priority6cr.pt_v2 import refine_pt_v2
from research.priority6cr2.qrs_fullbeat import refine_fullbeat

PROJECT = Path(__file__).resolve().parents[3]
CONFIG = {
    "version": 2, "scope": "exposed_development_only_no_reserved_or_independent_data",
    "baseline": "dwt_cwt_onset", "qrs_candidate": "fullbeat_qrs_v2",
    "pt_candidates": ["pt_detrended_extremum_v1", "pt_detrended_extremum_close_competition_v2"],
    "record_selection": "first_12_preserved_development_manifest_order", "record_count": 12,
    "leads": ["i", "ii", "v1"], "native_fs_hz": 500,
    "reference": "same_lead_complete_observed_qrs_groups_only_provisional_semantics",
    "matching": "one_to_one_degree_one_detected_R_inside_inclusive_qrs",
    "pt_reference": "NOT_EVALUABLE_unverified_wave_identity_and_same_beat_reference",
    "region": "0_to_(samples_minus_1)/fs", "statistics": "event_weighted_descriptive_linear_p95",
}
SOURCE_FILES = (
    "backend/app/models.py", "backend/app/processing/delineation.py", "backend/app/processing/filters.py",
    "backend/app/processing/preprocessing.py", "backend/app/processing/beats.py", "backend/app/processing/features.py",
    "backend/app/processing/quality.py", "backend/app/processing/rhythm.py", "backend/app/quality/validity.py",
    "backend/app/processing/pipeline.py", "backend/app/processing/peaks.py", "backend/app/processing/validity.py",
    "backend/app/processing/qualified.py", "backend/research/priority6b/acquisition.py",
    "backend/research/priority6b/ludb_reference.py", "backend/research/priority6c/evaluation.py",
    "backend/research/priority6c/guards.py", "backend/research/priority6cr/__init__.py",
    "backend/research/priority6cr/qrs.py", "backend/research/priority6cr/qrs_v2.py",
    "backend/research/priority6cr/pt.py", "backend/research/priority6cr/pt_v2.py",
    "backend/research/priority6cr/association.py", "backend/research/priority6cr/evaluation.py",
    "backend/research/priority6cr2/__init__.py",
    "backend/research/priority6cr2/qrs_fullbeat.py", "backend/research/priority6cr2/evaluation.py",
    "backend/tests/test_priority6cr2_qrs_fullbeat.py", "backend/tests/test_priority6cr2_evaluation.py",
    "backend/tests/test_priority6cr_pt_v2.py", "backend/tests/test_priority6cr_qrs_v2.py",
    "backend/pyproject.toml", "backend/uv.lock", "docs/priority6/phase6cr2/development-protocol.md",
)
VERSIONS = ("neurokit2", "wfdb", "numpy", "scipy", "pydantic", "pandas", "PyWavelets", "scikit-learn")
OUTCOMES = ("qrs_onset", "qrs_offset", "qrs_duration_ms")
OPTIONAL_MODELS = ("butqdb-sqi-v2-research.json", "challenge2017-noise-sqi-v1.json")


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
        "base_head": "0ac287d02fc9a405e9d909586fcdb6bca1dd1cad", "configuration": CONFIG,
        "selected_development_record_ids": selected,
        "development_manifest_sha256": sha256_file(root / "development/manifest.json"),
        "official_manifest_sha256": sha256_file(root / "custody/release-metadata/SHA256SUMS.txt"),
        "source_sha256": {path: sha256_file(PROJECT / path) for path in SOURCE_FILES},
        "versions": {name: importlib.metadata.version(name) for name in VERSIONS},
        "python_version": platform.python_version(), "processing_config": ProcessingConfig().model_dump(),
        "neurokit_delineate_sha256": sha256_file(Path(spec.origin)),
        "optional_quality_models": {
            name: sha256_file(PROJECT / "backend/research/models" / name)
            if (PROJECT / "backend/research/models" / name).is_file() else None
            for name in OPTIONAL_MODELS
        },
    }


def validate_freeze(root, frozen):
    if make_freeze(root) != frozen:
        raise ValueError("frozen_identity_or_selection_mismatch")


def _run_stage(name, callback, counts, times):
    """Execute an optional stage without invalidating independently completed ones."""
    started = time.perf_counter()
    try:
        return callback()
    except Exception as exc:  # noqa: BLE001 - optional candidate failure is explicit
        counts[name + "_failure_" + type(exc).__name__] += 1
        return None
    finally:
        times[name + "_s"] += time.perf_counter() - started


def _run_independent_candidates(stages, counts, times):
    """A failed optional stage cannot suppress any other optional stage."""
    return {name: _run_stage(name, callback, counts, times) for name, callback in stages}


def _baseline_events(refs, beats, fs):
    """Finalize baseline/reference events before executing any candidate."""
    detected = [int(beat["sample_index"]) for beat in beats]
    matching = match_qrs_to_r([(r["qrs"]["onset"], r["qrs"]["offset"]) for r in refs], detected)
    pairs = dict(matching["pairs"])
    events = []
    for index, ref in enumerate(refs):
        matched = pairs.get(index)
        qrs = ref["qrs"]
        events.append({
            "reference": {"qrs_onset": qrs["onset"], "qrs_offset": qrs["offset"],
                          "qrs_duration_ms": ref["qrs_duration_ms"]},
            "matched": matched is not None,
            "baseline": qrs_prediction(beats[matched]) if matched is not None else dict.fromkeys(OUTCOMES),
            "candidate": dict.fromkeys(OUTCOMES),
        })
    return events, matching, pairs


def _beat_key(beat):
    return beat["beat_index"], beat["sample_index"], beat["span_id"]


def _candidate_index(baseline, candidate):
    if candidate.get("channel") != baseline["channel"]:
        raise ValueError("candidate_channel_mismatch")
    original = [_beat_key(b) for b in baseline["beats"]]
    by_key = {_beat_key(b): b for b in candidate["beats"]}
    if len(by_key) != len(candidate["beats"]) or set(original) != set(by_key):
        raise ValueError("candidate_beat_identity_mismatch")
    return [by_key[key] for key in original]


def _attach_qrs_events(events, pairs, ordered):
    """Compute all candidate values before mutating events, including failures."""
    values = {i: qrs_prediction(ordered[index]) for i, index in pairs.items()}
    for index, value in values.items():
        events[index]["candidate"] = value


def _audit_counts(result, prefix, reasons):
    """Count every audit reason, including the inherited guard's reason-only entries."""
    for item in result.get("audit", []):
        field, reason, decision = item.get("field"), item.get("reason"), item.get("decision")
        if not isinstance(field, str) or not isinstance(reason, str):
            raise TypeError("invalid_audit_entry")
        if decision is None:
            reasons[f"{prefix}:guard:{field}:{reason}"] += 1
        elif isinstance(decision, str):
            reasons[f"{prefix}:decision:{field}:{decision}:{reason}"] += 1
        else:
            raise ValueError("invalid_audit_decision")


def _pt_counts(baseline_beats, candidate_beats, lead, prefix, counts, shifts, fs):
    for baseline, candidate in zip(baseline_beats, candidate_beats, strict=True):
        for name in ("p_peak", "t_peak"):
            old, new = _sample(baseline, name), _sample(candidate, name)
            counts[f"{prefix}:baseline_available:{lead}:{name}"] += old is not None
            counts[f"{prefix}:candidate_available:{lead}:{name}"] += new is not None
            if old is not None and new is not None:
                counts[f"{prefix}:common_available:{lead}:{name}"] += 1
                if old != new:
                    shifts[f"{prefix}:{lead}:{name}"].append((new - old) / fs * 1000)
            elif old is not None:
                counts[f"{prefix}:baseline_only:{lead}:{name}"] += 1
            elif new is not None:
                counts[f"{prefix}:candidate_only:{lead}:{name}"] += 1


def _empty_events(refs):
    return [{"reference": {"qrs_onset": ref["qrs"]["onset"], "qrs_offset": ref["qrs"]["offset"],
                           "qrs_duration_ms": ref["qrs_duration_ms"]},
             "matched": False, "baseline": dict.fromkeys(OUTCOMES), "candidate": dict.fromkeys(OUTCOMES)}
            for ref in refs]


def run(root, frozen):
    validate_freeze(root, frozen)  # Must happen before opening any waveform.
    checksums = parse_checksums((root / "custody/release-metadata/SHA256SUMS.txt").read_bytes())
    events, by_lead = [], defaultdict(list)
    counts, reasons, times, shifts = Counter(), Counter(), Counter(), defaultdict(list)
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
            except Exception as exc:  # noqa: BLE001 - unknown reference denominator is disclosed
                counts["source_failure_" + type(exc).__name__] += 1
                continue
            try:
                started = time.perf_counter()
                analysis, arrays = analyze(data["signal_mv"], fs, config, True, data_validity=data["validity"])
                times["preprocessing_s"] += time.perf_counter() - started
                analysis.import_configuration = ConfirmedImport(
                    source_validity=data["validity"], selected_signal_column=lead, selected_time_column=None,
                    sampling_rate=fs, sampling_rate_source="file_metadata", signal_units="mV",
                    time_units=None, duration=analysis.summary.duration,
                )
                spans = [s.model_dump(mode="json") for s in analysis.qualified.spans
                         if s.status == "complete" and s.channel == lead]
                span_ids = {s["id"] for s in spans}
                peaks = [{"sample_index": b.sample, "span_id": b.span_id, "channel": b.channel}
                         for b in analysis.qualified.beats if b.span_id in span_ids and b.channel == lead]
                signal = arrays["qualified_filtered"]
                observed = _observed_mask(analysis.data_validity, signal)
                started = time.perf_counter()
                baseline = delineate_region(f"6cr2:{record}:{lead}", analysis, arrays, 0.0, 4999 / fs,
                                            method="dwt_cwt_onset")
                times["baseline_s"] += time.perf_counter() - started
                if baseline["method"] != HYBRID_METHOD or baseline["method_version"] != frozen["versions"]["neurokit2"]:
                    raise ValueError("baseline_identity_mismatch")
                if (baseline.get("coverage", {}).get("provenance") != "source"
                        or baseline.get("coverage", {}).get("channel") != lead):
                    raise ValueError("source_provenance_or_channel_mismatch")
                beats = baseline["beats"]
                record_events, matching, pairs = _baseline_events(refs, beats, fs)
            except Exception as exc:  # noqa: BLE001 - references retained when baseline unavailable
                counts["baseline_failure_" + type(exc).__name__] += 1
                missing = _empty_events(refs)
                events.extend(missing)
                by_lead[lead].extend(missing)
                continue
            # Baseline events are finalized and appended before optional stages.
            events.extend(record_events)
            by_lead[lead].extend(record_events)
            counts["processed_record_leads"] += 1
            counts["detected_beats"] += len(beats)
            counts["matched_qrs"] += len(pairs)
            counts["unmatched_reference"] += len(matching["unmatched_reference"])
            counts["ambiguous_reference"] += len(matching["ambiguous_reference"])
            counts["unmatched_detection"] += len(matching["unmatched_detection"])
            for beat in beats:
                for field in ("p_peak", "t_peak"):
                    counts[f"baseline:available:{lead}:{field}"] += _sample(beat, field) is not None

            def qrs_stage(baseline=baseline, peaks=peaks, spans=spans, observed=observed, signal=signal,
                          beats=beats, pairs=pairs, fs=fs):
                result = refine_fullbeat(baseline, qualified_peaks=peaks, qualified_spans=spans,
                                         observed=observed, signal=signal)
                ordered = _candidate_index(baseline, result)
                # Audit and predictions are locally collected, then committed atomically.
                local_reasons, local_shifts = Counter(), defaultdict(list)
                _audit_counts(result, "qrs", local_reasons)
                predictions = {i: qrs_prediction(ordered[j]) for i, j in pairs.items()}
                for original, candidate in zip(beats, ordered, strict=True):
                    for field in ("qrs_onset", "qrs_offset"):
                        old, new = _sample(original, field), _sample(candidate, field)
                        if old is not None and new is not None:
                            local_shifts[field].append((new - old) / fs * 1000)
                return predictions, local_reasons, local_shifts

            def make_pt_stage(prefix, candidate_func, baseline=baseline, peaks=peaks, spans=spans,
                              observed=observed, signal=signal, beats=beats, lead=lead, fs=fs):
                def pt_stage():
                    result = candidate_func(baseline, qualified_peaks=peaks, qualified_spans=spans,
                                            observed=observed, signal=signal)
                    ordered = _candidate_index(baseline, result)
                    local_reasons, local_counts, local_shifts = Counter(), Counter(), defaultdict(list)
                    _audit_counts(result, prefix, local_reasons)
                    _pt_counts(beats, ordered, lead, prefix, local_counts, local_shifts, fs)
                    return local_reasons, local_counts, local_shifts
                return pt_stage

            def diagnostic_stage(beats=beats, spans=spans, signal=signal, observed=observed,
                                 peaks=peaks, fs=fs):
                local_reasons = Counter()
                span_map = {span["id"]: span for span in spans}
                for beat in beats:
                    sid = beat["span_id"]
                    if sid not in span_map:
                        local_reasons["association:unavailable:missing_span"] += 1
                        continue
                    span = span_map[sid]
                    result = diagnose_intervening_activity(
                        signal, fs=fs, span_start=int(span["start"]), span_end=int(span["end"]), observed=observed,
                        r_sample=int(beat["sample_index"]), qrs_onset=_sample(beat, "qrs_onset"),
                        qrs_offset=_sample(beat, "qrs_offset"), t_offset=_sample(beat, "t_offset"),
                        detected_r=[int(p["sample_index"]) for p in peaks if p["span_id"] == sid],
                    )
                    local_reasons["association:" + result["state"] + ":" + result["reason"]] += 1
                return local_reasons

            optional = _run_independent_candidates(
                (("qrs_candidate", qrs_stage), ("pt_v1", make_pt_stage("pt_v1", refine_pt)),
                 ("pt_v2", make_pt_stage("pt_v2", refine_pt_v2)), ("diagnostic", diagnostic_stage)),
                counts, times,
            )
            qrs = optional["qrs_candidate"]
            if qrs is not None:
                predictions, local_reasons, local_shifts = qrs
                for index, prediction in predictions.items():
                    record_events[index]["candidate"] = prediction
                reasons.update(local_reasons)
                for key, values in local_shifts.items():
                    shifts[key].extend(values)
            for prefix in ("pt_v1", "pt_v2"):
                pt = optional[prefix]
                counts[f"{prefix}:attempted_beats:{lead}"] += len(beats)
                if pt is not None:
                    local_reasons, local_counts, local_shifts = pt
                    reasons.update(local_reasons)
                    counts.update(local_counts)
                    for key, values in local_shifts.items():
                        shifts[key].extend(values)
                else:
                    counts[f"{prefix}:failed_stage_beats:{lead}"] += len(beats)
            if optional["diagnostic"] is not None:
                reasons.update(optional["diagnostic"])
    if len(events) != counts["qrs_groups"] - counts["qrs_ineligible_support"]:
        raise ValueError("reference_denominator_mismatch")
    return {"classification": "exploratory_exposed_development_not_independent", "configuration": CONFIG,
            "counts": dict(sorted(counts.items())), "reasons": dict(sorted(reasons.items())),
            "qrs": summarize(events, 500), "qrs_by_lead": {k: summarize(v, 500) for k, v in by_lead.items()},
            "shifts_ms": {k: _shift_summary(v) for k, v in shifts.items()},
            "pt_and_intervals_accuracy": CONFIG["pt_reference"], "times_seconds": dict(sorted(times.items()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--create-freeze", action="store_true")
    args = parser.parse_args()
    if args.create_freeze:
        with args.freeze.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(make_freeze(args.root), f, sort_keys=True, indent=2, allow_nan=False)
            f.write("\n")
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
