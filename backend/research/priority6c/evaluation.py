"""Exploratory Phase 6C comparison on allowlisted LUDB development data only.

No P/T-to-QRS reference association is inferred. Results contain aggregates,
not patient IDs, waveform data, annotation positions, or per-beat exports.
The required freeze pins code, protocol, dependency versions and manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import platform
import time
import tracemalloc
from collections import Counter
from copy import deepcopy
from pathlib import Path

import numpy as np

from app.models import ConfirmedImport, ProcessingConfig
from app.processing.delineation import HYBRID_METHOD, METHOD, delineate_region
from app.processing.pipeline import analyze
from research.priority6b.acquisition import development_record_path, parse_checksums
from research.priority6b.ludb_reference import load_development_record, match_qrs_to_r, reference_beats

PROJECT = Path(__file__).resolve().parents[3]
METHODS = ("baseline", "rr_midpoint_guard_v1", "qrs_disagreement_guard_v1")
QRS_OUTCOMES = ("qrs_onset", "qrs_offset", "qrs_duration_ms")
NON_EVALUABLE = (
    "p_onset",
    "p_peak",
    "p_offset",
    "q_peak",
    "r_peak",
    "s_peak",
    "t_onset",
    "t_peak",
    "t_offset",
    "pr_ms",
    "qt_ms",
    "p_duration_ms",
)
CONFIG = {
    "schema_version": 1,
    "data_role": "exposed_ludb_development_only",
    "manifest_selection": "first_8_record_ids_in_preserved_development_manifest_order",
    "record_count": 8,
    "lead": "i",
    "sampling_rate_hz": 500,
    "baseline": "dwt_cwt_onset",
    "candidate_a": "rr_midpoint_guard_v1",
    "candidate_b": "qrs_disagreement_guard_v1",
    "candidate_b_comparator": "dwt",
    "region": "entire_original_recording_0_to_(samples_minus_1)/fs",
    "reference": "same_lead_explicit_qrs_triples_fully_observed_provisional_semantics",
    "matching": "same_lead_degree_one_R_within_inclusive_reference_QRS",
    "stats": "event_weighted_linear_p95_no_inference",
    "other_reference_metrics": "NOT_EVALUABLE",
}
REQUIRED_SOURCE_FILES = (
    "backend/app/models.py",
    "backend/app/processing/delineation.py",
    "backend/app/processing/filters.py",
    "backend/app/processing/preprocessing.py",
    "backend/app/processing/beats.py",
    "backend/app/processing/features.py",
    "backend/app/processing/quality.py",
    "backend/app/processing/rhythm.py",
    "backend/app/quality/validity.py",
    "backend/app/processing/pipeline.py",
    "backend/app/processing/peaks.py",
    "backend/app/processing/validity.py",
    "backend/app/processing/qualified.py",
    "backend/research/priority6b/acquisition.py",
    "backend/research/priority6b/ludb_reference.py",
    "backend/research/priority6c/__init__.py",
    "backend/research/priority6c/guards.py",
    "backend/research/priority6c/qrs_disagreement.py",
    "backend/research/priority6c/evaluation.py",
    "backend/tests/test_priority6c_guards.py",
    "backend/tests/test_priority6c_qrs_disagreement.py",
    "backend/tests/test_priority6c_evaluation.py",
    "backend/pyproject.toml",
    "backend/uv.lock",
    "docs/priority6/phase6c/development-evaluation-protocol.md",
)
REQUIRED_VERSIONS = (
    "neurokit2",
    "wfdb",
    "numpy",
    "scipy",
    "pydantic",
    "pandas",
    "PyWavelets",
    "scikit-learn",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metric_summary(errors: list[float]) -> dict:
    """Summarize finite signed errors; null when there are no qualified pairs."""
    values = np.asarray(errors, dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("nonfinite_error")
    if not len(values):
        return {
            "n": 0,
            "median_absolute_error_ms": None,
            "p95_absolute_error_ms": None,
            "mean_signed_error_ms": None,
        }
    absolute = np.abs(values)
    return {
        "n": len(values),
        "median_absolute_error_ms": float(np.median(absolute)),
        "p95_absolute_error_ms": float(np.percentile(absolute, 95, method="linear")),
        "mean_signed_error_ms": float(np.mean(values)),
    }


def _finite_number(value):
    return (
        isinstance(value, (int, float, np.integer, np.floating))
        and not isinstance(value, (bool, np.bool_))
        and math.isfinite(value)
    )


def qrs_prediction(beat: dict | None) -> dict:
    """Read only already-qualified output; never reconstruct suppressed intervals."""
    result = dict.fromkeys(QRS_OUTCOMES)
    if beat is None:
        return result
    landmarks = beat.get("landmarks", {})
    for name in ("qrs_onset", "qrs_offset"):
        point = landmarks.get(name, {})
        value = point.get("sample_index")
        if point.get("status") == "complete" and _finite_number(value) and int(value) == value:
            result[name] = int(value)
    measurement = beat.get("measurements", {}).get("qrs_duration_ms", {})
    value = measurement.get("value_ms")
    if (
        result["qrs_onset"] is not None
        and result["qrs_offset"] is not None
        and result["qrs_offset"] > result["qrs_onset"]
        and measurement.get("status") == "complete"
        and _finite_number(value)
        and value > 0
    ):
        result["qrs_duration_ms"] = float(value)
    return result


def summarize_qrs(events: list[dict], fs: float) -> dict:
    """Each event is one eligible reference QRS, including unmatched references."""
    if not _finite_number(fs) or fs <= 0:
        raise ValueError("invalid_fs")
    output = {}
    for outcome in QRS_OUTCOMES:
        counters = {method: [] for method in METHODS}
        common = {method: {"baseline": [], "candidate": []} for method in METHODS[1:]}
        qualified = Counter()
        loss = Counter()
        gain = Counter()
        for event in events:
            ref = event["reference"][outcome]
            preds = event["predictions"]
            errors = {}
            for method in METHODS:
                value = preds[method][outcome]
                if value is None:
                    continue
                if not _finite_number(value):
                    raise ValueError("nonfinite_prediction")
                error = float(value - ref)
                if outcome != "qrs_duration_ms":
                    error = error / fs * 1000
                errors[method] = error
                counters[method].append(error)
                qualified[method] += 1
            for method in METHODS[1:]:
                b, c = "baseline" in errors, method in errors
                if b and c:
                    common[method]["baseline"].append(errors["baseline"])
                    common[method]["candidate"].append(errors[method])
                elif b:
                    loss[method] += 1
                elif c:
                    gain[method] += 1
        eligible = len(events)
        matched = sum(bool(event["matched"]) for event in events)
        item = {
            "eligible_reference_count": eligible,
            "matched_reference_count": matched,
            "methods": {},
            "paired": {},
        }
        for method in METHODS:
            n = qualified[method]
            item["methods"][method] = {
                "qualified_count": n,
                "coverage": n / eligible if eligible else None,
                "unavailable_count": eligible - n,
                "unavailable_fraction": (eligible - n) / eligible if eligible else None,
                "matched_unavailable_count": matched - n,
                "matched_abstention_fraction": (matched - n) / matched if matched else None,
                **metric_summary(counters[method]),
            }
        for method in METHODS[1:]:
            item["paired"][method] = {
                "baseline_only_qualified": loss[method],
                "candidate_only_qualified": gain[method],
                "incremental_abstention_fraction_of_baseline_available": (
                    loss[method] / qualified["baseline"] if qualified["baseline"] else None
                ),
                "baseline_common": metric_summary(common[method]["baseline"]),
                "candidate_common": metric_summary(common[method]["candidate"]),
            }
        output[outcome] = item
    return output


def _distribution(values):
    if not values:
        return {"record_count": 0, "minimum": None, "median": None, "maximum": None}
    return {
        "record_count": len(values),
        "minimum": float(min(values)),
        "median": float(np.median(values)),
        "maximum": float(max(values)),
    }


def aggregate_record_outcomes(records):
    """Anonymous distribution of per-record results; no record mapping is serialized."""
    output = {}
    processed = [record for record in records if record.get("status") == "processed"]
    for outcome in QRS_OUTCOMES:
        summary = {"methods": {}, "paired_record_counts": {}}
        for method in METHODS:
            summary["methods"][method] = {}
            for metric in (
                "coverage",
                "matched_abstention_fraction",
                "median_absolute_error_ms",
                "p95_absolute_error_ms",
                "mean_signed_error_ms",
            ):
                values = [record["qrs_metrics"][outcome]["methods"][method][metric] for record in processed]
                summary["methods"][method][metric] = _distribution(
                    [value for value in values if value is not None]
                )
        for method in METHODS[1:]:
            counts = Counter()
            for record in processed:
                paired = record["qrs_metrics"][outcome]["paired"][method]
                base = paired["baseline_common"]["median_absolute_error_ms"]
                candidate = paired["candidate_common"]["median_absolute_error_ms"]
                if base is None or candidate is None:
                    counts["non_evaluable"] += 1
                elif candidate > base:
                    counts["candidate_worse"] += 1
                elif candidate < base:
                    counts["candidate_better"] += 1
                else:
                    counts["equal"] += 1
            summary["paired_record_counts"][method] = dict(sorted(counts.items()))
        output[outcome] = summary
    return output


def _observed_mask(validity, filtered) -> np.ndarray:
    """Original and prepared provenance must both be observed; exclude all gaps."""
    values = np.zeros(validity.samples, dtype=bool)
    if validity.provenance != "source":
        return values
    for interval in validity.intervals:
        if interval.state == "observed" and interval.source_state == "observed":
            values[interval.start : interval.end] = True
    values &= np.isfinite(filtered)
    return values


def _index_beats(result: dict) -> dict:
    indexed = {}
    for beat in result["beats"]:
        key = (beat["beat_index"], beat["sample_index"], beat["span_id"])
        if key in indexed:
            raise ValueError("duplicate_output_beat")
        indexed[key] = beat
    return indexed


def _same_beat_outputs(baseline: dict, candidates: dict) -> dict:
    indexed = {"baseline": _index_beats(baseline)}
    for name in METHODS[1:]:
        if candidates[name].get("channel", baseline["channel"]) != baseline["channel"]:
            raise ValueError("candidate_channel_mismatch")
        indexed[name] = _index_beats(candidates[name])
        if set(indexed[name]) != set(indexed["baseline"]):
            raise ValueError("candidate_beat_identity_changed")
    return indexed


def _failed_candidate(baseline, reason):
    """Represent a candidate failure without erasing comparator observations."""
    result = deepcopy(baseline)
    result["region_summary"] = None
    result["audit"] = [{"reason": reason}]
    for beat in result["beats"]:
        for name, point in beat.get("landmarks", {}).items():
            if name == "r_peak":
                continue
            point.update(status="unavailable", sample_index=None, time_s=None, reason=reason)
            point["amplitudes"] = {key: None for key in ("raw", "filtered", "baseline", "bandpass")}
        for metric in beat.get("measurements", {}).values():
            metric.update(status="unavailable", value_ms=None, reasons=[reason])
        beat["status"] = "unavailable"
    return result


def _checked_candidate(baseline, candidate):
    """Ensure an experimental output does not change comparator beat identity."""
    if candidate.get("channel", baseline["channel"]) != baseline["channel"]:
        raise ValueError("candidate_channel_mismatch")
    if set(_index_beats(candidate)) != set(_index_beats(baseline)):
        raise ValueError("candidate_beat_identity_changed")
    return candidate


def _reference_events(refs, pairing, detected, indexed, fs):
    output = []
    for ref_index, reference in enumerate(refs):
        qrs = reference["qrs"]
        expected = {
            "qrs_onset": qrs["onset"],
            "qrs_offset": qrs["offset"],
            "qrs_duration_ms": (qrs["offset"] - qrs["onset"]) / fs * 1000,
        }
        beat_index = pairing.get(ref_index)
        key = detected[beat_index] if beat_index is not None else None
        output.append(
            {
                "reference": expected,
                "matched": key is not None,
                "predictions": {method: qrs_prediction(indexed[method].get(key)) for method in METHODS},
            }
        )
    return output


def _reference_only_events(refs, fs):
    return _reference_events(refs, {}, [], {method: {} for method in METHODS}, fs)


def _availability(indexed, keys):
    """Prediction presence only; not reference coverage or physiological correctness."""
    landmarks = ("p_onset", "p_peak", "p_offset", "t_onset", "t_peak", "t_offset")
    measurements = ("pr_ms", "qt_ms", "p_duration_ms")
    data = {}
    for method in METHODS:
        counts = Counter({name: 0 for name in (*landmarks, *measurements)})
        for key in keys:
            beat = indexed[method][key]
            for name in landmarks:
                point = beat.get("landmarks", {}).get(name, {})
                if point.get("status") == "complete" and _finite_number(point.get("sample_index")):
                    counts[name] += 1
            for name in measurements:
                measure = beat.get("measurements", {}).get(name, {})
                if measure.get("status") == "complete" and _finite_number(measure.get("value_ms")):
                    counts[name] += 1
        data[method] = {"matched_detected_beats": len(keys), "available_counts": dict(sorted(counts.items()))}
    return data


def _validate_freeze(root: Path, freeze: dict):
    """Fail before opening development records if frozen identities do not match."""
    if freeze.get("configuration") != CONFIG:
        raise ValueError("frozen_configuration_mismatch")
    if set(freeze.get("source_sha256", {})) != set(REQUIRED_SOURCE_FILES):
        raise ValueError("frozen_source_inventory_mismatch")
    if set(freeze.get("versions", {})) != set(REQUIRED_VERSIONS):
        raise ValueError("frozen_dependency_inventory_mismatch")
    if freeze.get("python_version") != platform.python_version():
        raise ValueError("frozen_python_version_mismatch")
    for relative, expected in freeze["source_sha256"].items():
        if sha256_file(PROJECT / relative) != expected:
            raise ValueError("frozen_source_mismatch: " + relative)
    if sha256_file(root / "development/manifest.json") != freeze["development_manifest_sha256"]:
        raise ValueError("development_manifest_mismatch")
    if sha256_file(root / "custody/release-metadata/SHA256SUMS.txt") != freeze["official_manifest_sha256"]:
        raise ValueError("official_checksum_manifest_mismatch")
    for name, expected in freeze["versions"].items():
        if importlib.metadata.version(name) != expected:
            raise ValueError("frozen_dependency_mismatch: " + name)
    spec = importlib.util.find_spec("neurokit2.ecg.ecg_delineate")
    if (
        spec is None
        or spec.origin is None
        or sha256_file(Path(spec.origin)) != freeze["neurokit_delineate_sha256"]
    ):
        raise ValueError("frozen_neurokit_source_mismatch")


def run_development(root: Path, freeze: dict) -> dict:
    """Use fixed development subset; do not access or predict reserved records."""
    from research.priority6c.guards import apply_guard
    from research.priority6c.qrs_disagreement import qrs_disagreement_guard

    _validate_freeze(root, freeze)
    manifest = json.loads((root / "development/manifest.json").read_text(encoding="utf8"))
    record_ids = manifest["record_ids"][: CONFIG["record_count"]]
    if len(record_ids) != CONFIG["record_count"] or len(set(record_ids)) != len(record_ids):
        raise ValueError("invalid_development_selection")
    checksum_manifest = parse_checksums((root / "custody/release-metadata/SHA256SUMS.txt").read_bytes())
    config = ProcessingConfig()
    if config.model_dump() != freeze["processing_config"]:
        raise ValueError("processing_config_mismatch")
    output_events, by_record = [], []
    failures, reference_counts, availability = Counter(), Counter(), {method: Counter() for method in METHODS}
    timings = Counter()
    total_beats = 0
    for ordinal, record in enumerate(record_ids, 1):
        try:
            # Open only the allowlisted development path; never inspect reserved records.
            source_path = development_record_path(root, record)
            for suffix in ("hea", "dat", CONFIG["lead"]):
                path = source_path.with_suffix("." + suffix)
                expected = checksum_manifest.get("data/" + record + "." + suffix)
                if expected is None or sha256_file(path) != expected:
                    raise ValueError("development_source_checksum_mismatch")
            data = load_development_record(root, record, CONFIG["lead"])
            if data["fs"] != CONFIG["sampling_rate_hz"] or data["sample_count"] != 5000:
                raise ValueError("unexpected_sampling_rate_or_duration")
            source_valid = _observed_mask(data["validity"], data["signal_mv"])
            refs = reference_beats(data["annotations"]["waves"], source_valid, data["fs"])
            reference_counts["qrs_groups_total"] += len(refs)
            reference_counts["qrs_reference_excluded_invalid_support"] += sum(
                x["qrs_duration_ms"] is None for x in refs
            )
            reference_counts["parser_rejected_groups"] += len(data["annotations"]["rejected"])
            refs = [x for x in refs if x["qrs_duration_ms"] is not None]
        except Exception as exc:  # noqa: BLE001 - account for unavailable source/reference without exporting data
            failures["source_or_reference_" + type(exc).__name__] += 1
            by_record.append({"development_ordinal": ordinal, "status": "source_or_reference_failure"})
            continue
        try:
            fs = data["fs"]
            started = time.perf_counter()
            analysis, arrays = analyze(data["signal_mv"], fs, config, True, data_validity=data["validity"])
            timings["shared_processing_s"] += time.perf_counter() - started
            analysis.import_configuration = ConfirmedImport(
                source_validity=data["validity"],
                selected_signal_column=data["lead"],
                selected_time_column=None,
                sampling_rate=fs,
                sampling_rate_source="file_metadata",
                signal_units="mV",
                time_units=None,
                duration=analysis.summary.duration,
            )
            spans = [
                s.model_dump(mode="json")
                for s in analysis.qualified.spans
                if s.status == "complete" and s.channel == data["lead"]
            ]
            supported_span_ids = {span["id"] for span in spans}
            peaks = [
                {"sample_index": b.sample, "span_id": b.span_id, "channel": b.channel}
                for b in analysis.qualified.beats
                if b.span_id in supported_span_ids and b.channel == data["lead"]
            ]
            observed = _observed_mask(analysis.data_validity, arrays["qualified_filtered"]).tolist()
            region_end = (data["sample_count"] - 1) / fs
            started = time.perf_counter()
            baseline = delineate_region(
                f"phase6c:{record}:i",
                analysis,
                arrays,
                0.0,
                region_end,
                method="dwt_cwt_onset",
            )
            timings["baseline_delineation_s"] += time.perf_counter() - started
            if (
                baseline.get("method") != HYBRID_METHOD
                or baseline.get("method_version") != freeze["versions"]["neurokit2"]
            ):
                raise ValueError("unexpected_baseline_method_or_version")
            started = time.perf_counter()
            try:
                dwt = delineate_region(f"phase6c:{record}:i", analysis, arrays, 0.0, region_end, method="dwt")
                if (
                    dwt.get("method") != METHOD
                    or dwt.get("method_version") != freeze["versions"]["neurokit2"]
                ):
                    raise ValueError("unexpected_dwt_method_or_version")
            except Exception as exc:  # noqa: BLE001 - isolate the optional candidate comparator failure
                failures["dwt_comparator_" + type(exc).__name__] += 1
                dwt = None
            finally:
                timings["dwt_comparator_s"] += time.perf_counter() - started
            candidates = {}
            started = time.perf_counter()
            try:
                guarded = apply_guard(
                    baseline, qualified_peaks=peaks, qualified_spans=spans, observed=observed
                )
                candidates["rr_midpoint_guard_v1"] = _checked_candidate(baseline, guarded)
            except Exception as exc:  # noqa: BLE001 - preserve comparator even when this candidate fails
                failures["rr_guard_" + type(exc).__name__] += 1
                candidates["rr_midpoint_guard_v1"] = _failed_candidate(
                    baseline, "candidate_processing_failure"
                )
            finally:
                timings["rr_guard_postprocess_s"] += time.perf_counter() - started
            started = time.perf_counter()
            try:
                if dwt is None:
                    raise ValueError("dwt_comparator_unavailable")
                disagreement = qrs_disagreement_guard(
                    baseline, dwt, qualified_peaks=peaks, qualified_spans=spans, observed=observed
                )
                candidates["qrs_disagreement_guard_v1"] = _checked_candidate(baseline, disagreement)
            except Exception as exc:  # noqa: BLE001 - preserve comparator even when this candidate fails
                failures["qrs_guard_" + type(exc).__name__] += 1
                candidates["qrs_disagreement_guard_v1"] = _failed_candidate(
                    baseline, "candidate_processing_failure"
                )
            finally:
                timings["qrs_guard_postprocess_s"] += time.perf_counter() - started
            indexed = _same_beat_outputs(baseline, candidates)
            detected = list(indexed["baseline"])
            matching = match_qrs_to_r(
                [(b["qrs"]["onset"], b["qrs"]["offset"]) for b in refs], [key[1] for key in detected]
            )
            pairs = dict(matching["pairs"])
            events = _reference_events(refs, pairs, detected, indexed, fs)
            output_events.extend(events)
            total_beats += len(detected)
            reference_counts["matched_qrs_reference"] += len(pairs)
            reference_counts["unmatched_qrs_reference"] += len(matching["unmatched_reference"])
            reference_counts["ambiguous_qrs_reference"] += len(matching["ambiguous_reference"])
            reference_counts["unmatched_detected_r"] += len(matching["unmatched_detection"])
            reference_counts["ambiguous_detected_r"] += len(matching["ambiguous_detection"])
            matched_keys = [detected[index] for index in pairs.values()]
            for method, counts in _availability(indexed, matched_keys).items():
                availability[method]["matched_detected_beats"] += counts["matched_detected_beats"]
                availability[method].update(counts["available_counts"])
            for candidate, candidate_result in candidates.items():
                for rejected in candidate_result.get("audit", candidate_result.get("research_audit", [])):
                    reason = rejected.get("reason")
                    if isinstance(reason, str):
                        availability[candidate]["rejected_reason:" + reason] += 1
            by_record.append(
                {
                    "development_ordinal": ordinal,
                    "status": "processed",
                    "source_samples": data["sample_count"],
                    "qualified_r_beats": len(detected),
                    "qrs_reference_count": len(refs),
                    "matched": len(pairs),
                    "qrs_metrics": summarize_qrs(events, fs),
                }
            )
        except Exception as exc:  # noqa: BLE001 - count analysis failures without exposing record-level data
            failures["processing_" + type(exc).__name__] += 1
            reference_counts["failed_record_eligible_qrs"] += len(refs)
            output_events.extend(_reference_only_events(refs, data["fs"]))
            by_record.append(
                {
                    "development_ordinal": ordinal,
                    "status": "processing_failure",
                    "qrs_reference_count": len(refs),
                }
            )
    if (
        len(output_events)
        != reference_counts["qrs_groups_total"] - reference_counts["qrs_reference_excluded_invalid_support"]
    ):
        raise ValueError("reference_denominator_accounting_failure")
    return {
        "classification": "exploratory_development_only_not_independent_accuracy",
        "configuration": CONFIG,
        "cohort": {
            "records_requested": len(record_ids),
            "record_leads": len(record_ids),
            "source_duration_s_each": 10,
            "native_fs_hz": CONFIG["sampling_rate_hz"],
            "detected_beats_total": total_beats,
            "reference_counts": dict(sorted(reference_counts.items())),
            "failures": dict(sorted(failures.items())),
        },
        "qrs_outcomes": summarize_qrs(output_events, CONFIG["sampling_rate_hz"]),
        "not_evaluable_reference_outcomes": {
            name: "NOT_EVALUABLE_unverified_same_beat_reference" for name in NON_EVALUABLE
        },
        "prediction_availability_only": {
            method: dict(sorted(counts.items())) for method, counts in availability.items()
        },
        "qrs_disagreement_pt_landmark_note": "QRS-only candidate deliberately suppresses P/T and Q/S fields and interval predictions",
        "record_level_aggregate_distributions": aggregate_record_outcomes(by_record),
        "timing_seconds": {name: float(value) for name, value in sorted(timings.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, required=True, help="external LUDB staged root; development allowlist only"
    )
    parser.add_argument(
        "--freeze", type=Path, required=True, help="pre-comparison configuration and source hashes"
    )
    parser.add_argument("--output", type=Path, required=True, help="new aggregate output; never overwrite")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("refusing_to_overwrite_output")
    freeze = json.loads(args.freeze.read_text(encoding="utf8"))
    tracemalloc.start()
    started = time.perf_counter()
    data = run_development(args.root, freeze)
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    data["execution"] = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "tracemalloc_peak_bytes": peak,
        "wall_seconds": elapsed,
        "freeze_sha256": sha256_file(args.freeze),
    }
    encoded = json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with args.output.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(encoded)
    print(
        json.dumps(
            {
                "status": data["classification"],
                "aggregate_sha256": hashlib.sha256(encoded.encode()).hexdigest(),
                "records": data["cohort"]["records_requested"],
                "failures": data["cohort"]["failures"],
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
