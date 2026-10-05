"""Mutually exclusive trace attribution for the frozen immediate-boundary set."""

import json

import pandas as pd

from research.priority2r_cycle2.freeze import DOCS
from research.priority2r_phase3.common import ROOT, csv_write, digest, save

MANIFEST = ROOT / "docs/priority2/gap-manifest.json"
CASES = ROOT / "backend/research/results/priority2r/phase2/experiments/gaps"


def case_rows(case_id, variant):
    return pd.read_csv(CASES / case_id / f"{variant}-references.csv.gz")


def run():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    boundary = {}
    for case in manifest:
        if case["family"] != "distance_sweep":
            continue
        path = CASES / case["case_id"] / "baseline-references.csv.gz"
        for row in pd.read_csv(
            path,
            usecols=[
                "reference_index",
                "sample",
                "symbol",
                "evaluable",
                "processable",
                "new_boundary_distance_samples",
                "new_boundary_distance_seconds",
                "matched",
                "stage",
            ],
        ).to_dict("records"):
            if not row["evaluable"] or not row["processable"] or row["new_boundary_distance_seconds"] >= 0.25:
                continue
            key = (case["case_id"], int(row["reference_index"]))
            boundary[key] = {
                "distance": float(row["new_boundary_distance_samples"]),
                "record": case["record"],
                "channel": int(case["channel"]),
                "sample": int(row["sample"]),
                "symbol": str(row["symbol"]),
            }
    assert len(boundary) == 200, (
        f"Expected frozen fixed set of 200 case/reference pairs; found {len(boundary)}"
    )
    result = []
    cache = {}
    for (case_id, index), info in sorted(boundary.items()):
        record, channel, sample, symbol, distance = (
            info["record"],
            info["channel"],
            info["sample"],
            info["symbol"],
            info["distance"],
        )
        if case_id not in cache:
            cache[case_id] = {
                v: case_rows(case_id, v)
                for v in ("baseline", "endpoint_off", "oracle_features", "oracle_qrs", "oracle_display")
            }
        frames = cache[case_id]
        values = {v: df.loc[df.reference_index == index].iloc[0].to_dict() for v, df in frames.items()}
        base = values["baseline"]
        stage = str(base["stage"])
        oracle = values["oracle_features"]
        oracle_stage = str(oracle["stage"])
        if stage == "endpoint_rejection":
            primary = "viable_refined_opportunity_rejected_at_endpoint"
        elif oracle_stage in {
            "matched",
            "endpoint_rejection",
            "refined_peak_competition",
            "refinement_displacement",
            "returned_outside_tolerance",
        } and stage in {"no_nearby_candidate", "below_threshold", "candidate_distance_suppression"}:
            primary = "detector_feature_opportunity_changes_under_hidden_full_context_oracle"
        elif stage == "below_threshold":
            primary = "observed_span_detector_opportunity_rejected_by_threshold"
        elif stage == "no_nearby_candidate":
            primary = "no_observed_span_candidate_opportunity"
        elif stage == "candidate_distance_suppression":
            primary = "candidate_separation_suppression"
        elif stage in {
            "refinement_displacement",
            "refined_peak_competition",
            "returned_outside_tolerance",
            "one_to_one_conflict",
        }:
            primary = f"downstream_{stage}"
        else:
            primary = "unresolvable_from_saved_trace"
        row = {
            "record": record,
            "channel": channel,
            "reference_index": index,
            "sample": sample,
            "symbol": symbol,
            "representative_case": case_id,
            "new_boundary_distance_samples": distance,
            "new_boundary_distance_ms": distance / 360 * 1000,
            "baseline_primary_trace_stage": stage,
            "primary_blocking_category": primary,
            "observed_opportunities": int(base["opportunities"]),
            "after_separation": int(base["after_separation"]),
            "after_threshold": int(base["after_threshold"]),
            "refined_within_tolerance": int(base["refined_within_tolerance"]),
            "after_endpoint": int(base["after_endpoint"]),
            "returned_within_tolerance": int(base["returned_within_tolerance"]),
            "baseline_actual_decision": base.get("actual_decision"),
            "baseline_candidate_energy": base.get("candidate_energy"),
            "baseline_candidate_threshold": base.get("candidate_threshold"),
            "baseline_energy_threshold_ratio": base.get("energy_threshold_ratio"),
            "endpoint_off_matched": bool(values["endpoint_off"]["matched"]),
            "oracle_features_stage": oracle_stage,
            "oracle_features_matched": bool(oracle["matched"]),
            "oracle_qrs_stage": str(values["oracle_qrs"]["stage"]),
            "oracle_display_stage": str(values["oracle_display"]["stage"]),
            "full_record_control_matched": bool(base["full_record_matched"]),
            "oracle_semantics": "Nondeployable full-record QRS/energy feature substitutions; no hidden samples entered baseline or candidate inference",
        }
        result.append(row)
    csv_write(DOCS / "boundary-failure-attribution.csv", result)
    counts = pd.Series([r["primary_blocking_category"] for r in result]).value_counts().to_dict()
    assert len(result) == 200
    summary = {
        "status": "passed",
        "fixed_boundary_reference_case_pairs": len(result),
        "category_counts": counts,
        "selection": "All 200 fixed eligible reference/case pairs in the frozen distance sweep with recorded new-boundary distance below 250 ms; selection uses only the pre-existing geometric criterion, not detection outcome",
        "repeated_reference_note": "A beat may recur across gap descendants; rows are paired engineering perturbations, not independent subjects",
        "total_matches_baseline": sum(r["baseline_primary_trace_stage"] == "matched" for r in result),
        "full_record_matches": sum(r["full_record_control_matched"] for r in result),
        "endpoint_off_matches": sum(r["endpoint_off_matched"] for r in result),
        "oracle_features_matches": sum(r["oracle_features_matched"] for r in result),
        "oracle_is_not_deployable": True,
        "source_manifest_sha256": digest(MANIFEST),
        "data_role": "Frozen exposed MIT-BIH development only",
    }
    save(DOCS / "boundary-failure-summary.json", summary)
    print(summary, flush=True)


if __name__ == "__main__":
    run()
