"""Record-cluster comparison of frozen Priority 4R QTDB evaluations."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
LANDMARKS = (
    "p_onset",
    "p_peak",
    "p_offset",
    "qrs_onset",
    "qrs_offset",
    "t_onset",
    "t_peak",
    "t_offset",
)
MEASUREMENTS = ("pr_ms", "qrs_duration_ms", "qt_ms", "p_duration_ms")
DETAIL_KEY = {name: "landmarks" for name in LANDMARKS} | {name: "measurements" for name in MEASUREMENTS}
ERROR_KEY = {name: "signed_error_ms" for name in LANDMARKS + MEASUREMENTS}
ELIGIBILITY_KEY = {name: "reference_sample" for name in LANDMARKS} | {
    name: "reference_ms" for name in MEASUREMENTS
}


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _rows(path: Path) -> dict[str, dict]:
    report = _read(path)
    rows = report.get("channel_results", [])
    keyed: dict[str, dict] = {}
    for row in rows:
        name = row["record"]
        if name in keyed:
            raise ValueError(f"Expected one selected channel per record; duplicate: {name}")
        keyed[name] = row
    return keyed


def _eligible(value: object, metric: str) -> bool:
    if value is None:
        return False
    return metric not in MEASUREMENTS or float(value) > 0


def _record_values(row: dict, metric: str) -> dict:
    eligible = qualified = 0
    errors: list[float] = []
    signed_errors: list[float] = []
    unavailable: Counter[str] = Counter()
    for beat in row.get("beat_details", []):
        values = beat.get(DETAIL_KEY[metric], {}).get(metric, {})
        reference = values.get(ELIGIBILITY_KEY[metric])
        if not _eligible(reference, metric):
            continue
        eligible += 1
        if metric in LANDMARKS:
            valid = values.get("prediction_status") == "complete" and values.get("prediction_sample") is not None
        else:
            valid = values.get("prediction_status") == "complete" and values.get("prediction_ms") is not None
        error = values.get(ERROR_KEY[metric])
        if valid and error is not None:
            qualified += 1
            signed_errors.append(float(error))
            errors.append(abs(float(error)))
        else:
            reasons = values.get("prediction_reasons") if metric in MEASUREMENTS else values.get("prediction_reason")
            if isinstance(reasons, list):
                unavailable.update(str(reason) for reason in reasons if reason)
            elif reasons:
                unavailable[str(reasons)] += 1
            else:
                unavailable["unavailable_reason_missing"] += 1
    metrics = row.get("metrics", {}).get(metric, {})
    # Keep the evaluator's counters as a cross-check against retained beat rows.
    if eligible != metrics.get("eligible_annotations", eligible):
        raise ValueError(f"Eligibility mismatch for {row.get('record')} {metric}")
    if qualified != metrics.get("qualified_predictions", qualified):
        raise ValueError(f"Qualification mismatch for {row.get('record')} {metric}")
    errors_array = np.asarray(errors, dtype=float)
    return {
        "eligible": eligible,
        "qualified": qualified,
        "coverage": qualified / eligible if eligible else None,
        "signed_errors": signed_errors,
        "mean_signed_error_ms": float(np.mean(signed_errors)) if signed_errors else None,
        "median_signed_error_ms": float(np.median(signed_errors)) if signed_errors else None,
        "errors": errors,
        "median_absolute_error_ms": float(np.median(errors_array)) if errors else None,
        "p95_absolute_error_ms": float(np.percentile(errors_array, 95)) if errors else None,
        "unavailable_reasons": dict(sorted(unavailable.items())),
        "invalid_reference_intervals": int(metrics.get("invalid_reference_intervals", 0)),
        "unmatched_reference_annotations": int(metrics.get("unmatched_reference_annotations", 0)),
    }


def _aggregate(record_values: dict[str, dict], selected_records: list[str]) -> dict:
    eligible = sum(record_values[name]["eligible"] for name in selected_records)
    qualified = sum(record_values[name]["qualified"] for name in selected_records)
    errors = [error for name in selected_records for error in record_values[name]["errors"]]
    signed_errors = [error for name in selected_records for error in record_values[name]["signed_errors"]]
    error_array = np.asarray(errors, dtype=float)
    signed_error_array = np.asarray(signed_errors, dtype=float)
    return {
        "eligible_annotations": eligible,
        "qualified_predictions": qualified,
        "coverage": qualified / eligible if eligible else None,
        "mean_signed_error_ms": float(np.mean(signed_error_array)) if signed_errors else None,
        "median_signed_error_ms": float(np.median(signed_error_array)) if signed_errors else None,
        "median_absolute_error_ms": float(np.median(error_array)) if errors else None,
        "p95_absolute_error_ms": float(np.percentile(error_array, 95)) if errors else None,
        "timing_error_count": len(errors),
        "invalid_reference_intervals": sum(
            record_values[name]["invalid_reference_intervals"] for name in selected_records
        ),
        "unmatched_reference_annotations": sum(
            record_values[name]["unmatched_reference_annotations"] for name in selected_records
        ),
        "unavailable_reasons": dict(
            sorted(
                sum_counters(record_values[name]["unavailable_reasons"] for name in selected_records).items()
            )
        ),
    }


def sum_counters(counters) -> Counter:
    total: Counter = Counter()
    for values in counters:
        total.update(values)
    return total


def _bootstrap_delta(
    baseline: dict[str, dict], candidate: dict[str, dict], records: list[str], seed: int, replicates: int
) -> dict:
    rng = np.random.default_rng(seed)
    values = {"coverage_difference_percentage_points": [], "median_absolute_error_difference_ms": [], "p95_absolute_error_difference_ms": []}
    for _ in range(replicates):
        sample = rng.choice(records, size=len(records), replace=True).tolist()
        b = _aggregate(baseline, sample)
        c = _aggregate(candidate, sample)
        if b["coverage"] is not None and c["coverage"] is not None:
            values["coverage_difference_percentage_points"].append((c["coverage"] - b["coverage"]) * 100)
        if b["median_absolute_error_ms"] is not None and c["median_absolute_error_ms"] is not None:
            values["median_absolute_error_difference_ms"].append(
                c["median_absolute_error_ms"] - b["median_absolute_error_ms"]
            )
        if b["p95_absolute_error_ms"] is not None and c["p95_absolute_error_ms"] is not None:
            values["p95_absolute_error_difference_ms"].append(
                c["p95_absolute_error_ms"] - b["p95_absolute_error_ms"]
            )
    result = {}
    for name, samples in values.items():
        arr = np.asarray(samples, dtype=float)
        result[name] = {
            "valid_replicates": len(samples),
            "ci_95_percentile": [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
            if len(arr)
            else None,
        }
    return result


def compare(baseline_path: Path, dwt_path: Path, final_path: Path, records: list[str], replicates=10_000, seed=20261103):
    method_paths = {"dwt_cwt_onset": baseline_path, "dwt": dwt_path, "dwt_prominence_guarded": final_path}
    method_rows = {name: _rows(path) for name, path in method_paths.items()}
    expected = set(records)
    for method, rows in method_rows.items():
        if set(rows) != expected:
            raise ValueError(f"{method} record set differs from frozen manifest")
        if any(row.get("status") != "evaluated" or "beat_details" not in row for row in rows.values()):
            raise ValueError(f"{method} contains unevaluated channels or lacks beat details")

    metrics = LANDMARKS + MEASUREMENTS
    record_values = {
        method: {metric: {record: _record_values(rows[record], metric) for record in records} for metric in metrics}
        for method, rows in method_rows.items()
    }
    summaries = {}
    comparisons = {}
    for metric in metrics:
        summaries[metric] = {
            method: _aggregate(record_values[method][metric], records) for method in method_paths
        }
        comparisons[metric] = {}
        baseline = record_values["dwt_cwt_onset"][metric]
        for candidate_name in ("dwt", "dwt_prominence_guarded"):
            candidate = record_values[candidate_name][metric]
            aggregate_b = summaries[metric]["dwt_cwt_onset"]
            aggregate_c = summaries[metric][candidate_name]
            delta = {
                "coverage_difference_percentage_points": None,
                "median_absolute_error_difference_ms": None,
                "p95_absolute_error_difference_ms": None,
            }
            if aggregate_b["coverage"] is not None and aggregate_c["coverage"] is not None:
                delta["coverage_difference_percentage_points"] = (aggregate_c["coverage"] - aggregate_b["coverage"]) * 100
            if aggregate_b["median_absolute_error_ms"] is not None and aggregate_c["median_absolute_error_ms"] is not None:
                delta["median_absolute_error_difference_ms"] = (
                    aggregate_c["median_absolute_error_ms"] - aggregate_b["median_absolute_error_ms"]
                )
            if aggregate_b["p95_absolute_error_ms"] is not None and aggregate_c["p95_absolute_error_ms"] is not None:
                delta["p95_absolute_error_difference_ms"] = (
                    aggregate_c["p95_absolute_error_ms"] - aggregate_b["p95_absolute_error_ms"]
                )
            comparisons[metric][candidate_name] = {
                "aggregate_delta_candidate_minus_hybrid": delta,
                "record_cluster_bootstrap": _bootstrap_delta(baseline, candidate, records, seed, replicates),
                "per_record_paired_deltas": {
                    record: {
                        "eligible_annotations_hybrid": baseline[record]["eligible"],
                        "eligible_annotations_candidate": candidate[record]["eligible"],
                        "coverage_difference_percentage_points": (
                            (candidate[record]["coverage"] - baseline[record]["coverage"]) * 100
                            if baseline[record]["coverage"] is not None and candidate[record]["coverage"] is not None
                            else None
                        ),
                        "mean_signed_error_ms_hybrid": baseline[record]["mean_signed_error_ms"],
                        "mean_signed_error_ms_candidate": candidate[record]["mean_signed_error_ms"],
                        "median_absolute_error_difference_ms": (
                            candidate[record]["median_absolute_error_ms"] - baseline[record]["median_absolute_error_ms"]
                            if baseline[record]["median_absolute_error_ms"] is not None
                            and candidate[record]["median_absolute_error_ms"] is not None
                            else None
                        ),
                        "p95_absolute_error_difference_ms": (
                            candidate[record]["p95_absolute_error_ms"] - baseline[record]["p95_absolute_error_ms"]
                            if baseline[record]["p95_absolute_error_ms"] is not None
                            and candidate[record]["p95_absolute_error_ms"] is not None
                            else None
                        ),
                    }
                    for record in records
                },
            }

    return {
        "task": "Priority 4R frozen independent QTDB comparison",
        "record_count": len(records),
        "records": records,
        "bootstrap": {"replicates": replicates, "seed": seed, "cluster": "record; all selected channel beats retained"},
        "methods": {name: str(path) for name, path in method_paths.items()},
        "aggregate_metrics": summaries,
        "comparisons_vs_existing_hybrid": comparisons,
        "r_peak_pairing_and_signal_validity": {
            method: {
                record: {
                    "r_peak_pairing": method_rows[method][record].get("r_peak_pairing"),
                    "qualified_span_count": method_rows[method][record].get("qualified_span_count"),
                    "excluded_samples": method_rows[method][record].get("excluded_samples"),
                    "excluded_sample_reasons": method_rows[method][record].get("excluded_sample_reasons"),
                }
                for record in records
            }
            for method in method_paths
        },
        "processing_errors": {
            method: _read(path).get("processing_errors", []) for method, path in method_paths.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hybrid", required=True, type=Path, help="Existing dwt_cwt_onset evaluation JSON")
    parser.add_argument("--dwt", required=True, type=Path, help="DWT comparison evaluation JSON")
    parser.add_argument("--final", required=True, type=Path, help="Frozen final-method evaluation JSON")
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--bootstrap-replicates", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=20261103)
    args = parser.parse_args()
    if args.bootstrap_replicates < 1:
        parser.error("--bootstrap-replicates must be positive")
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if output.exists():
        parser.error(f"Refusing to overwrite existing output: {output}")
    manifest_path = args.manifest if args.manifest.is_absolute() else ROOT / args.manifest
    records = _read(manifest_path)["independent_records"]
    report = compare(args.hybrid, args.dwt, args.final, records, args.bootstrap_replicates, args.seed)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"wrote {output} ({report['record_count']} records; {args.bootstrap_replicates} bootstrap replicates)")


if __name__ == "__main__":
    main()
