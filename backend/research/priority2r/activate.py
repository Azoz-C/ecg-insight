"""Use baseline traces to activate only the predeclared conditional ablations."""

from datetime import UTC, datetime

import numpy as np
import pandas as pd

from research.priority2r.io import DOCS, RESULTS, csv_rows
from research.priority2r.phase1 import immutable, read


def run():
    assert read(DOCS / "baseline-trace-complete.json")["channels"] == 96
    separation, refinement = [], []
    for path in sorted((RESULTS / "baseline").glob("*-references.csv.gz")):
        refs = pd.read_csv(path)
        events = pd.read_csv(str(path).replace("-references.csv.gz", "-candidates.csv.gz"))
        samples = events.candidate_local.to_numpy()
        by_candidate = events.set_index("candidate_local")
        # Activation concerns actual misses. Matched-reference refinement/timing
        # distributions remain available in the complete baseline reference tables.
        for row in refs[refs.evaluable & ~refs.matched.fillna(False).astype(bool)].itertuples():
            tolerance = row.fs * 0.15
            lo, hi = (
                np.searchsorted(samples, row.sample - tolerance),
                np.searchsorted(samples, row.sample + tolerance, side="right"),
            )
            for event in events.iloc[lo:hi].itertuples():
                common = {
                    "record": row.record,
                    "channel": row.channel,
                    "lead": row.lead,
                    "reference_sample": row.sample,
                    "symbol": row.symbol,
                    "reference_matched": row.matched,
                    "primary_stage": row.stage,
                    "candidate_sample": event.candidate_local,
                    "candidate_energy": event.energy,
                    "threshold_at_candidate": event.threshold,
                    "candidate_minus_reference_samples": event.candidate_local - row.sample,
                    "previous_reference_samples": None
                    if pd.isna(row.previous_reference_samples)
                    else row.previous_reference_samples,
                    "next_reference_samples": None
                    if pd.isna(row.next_reference_samples)
                    else row.next_reference_samples,
                }
                if not event.distance_kept and not row.matched:
                    winner = by_candidate.loc[int(event.suppressed_by_local)]
                    separation.append(
                        {
                            **common,
                            "suppressor_sample": int(event.suppressed_by_local),
                            "suppressor_energy": float(winner.energy),
                            "suppressed_candidate_above_diagnostic_threshold": event.above_threshold,
                            "threshold_actually_evaluated_for_suppressed_candidate": False,
                        }
                    )
                if event.distance_kept and event.above_threshold:
                    refinement.append(
                        {
                            **common,
                            "refined_sample": int(event.peak_local),
                            "refined_minus_reference_samples": event.peak_local - row.sample,
                            "moved_outside_tolerance": abs(event.peak_local - row.sample) > tolerance,
                            "median": event.local_median,
                            "peak_minus_median": event.peak_minus_median,
                            "displacement_samples": int(event.displacement_samples),
                            "actual_decision": event.decision,
                            "endpoint_condition": event.endpoint_condition,
                            "final_survivor": event.final_survivor,
                        }
                    )
    csv_rows(RESULTS / "mechanisms/separation-events.csv.gz", separation)
    csv_rows(RESULTS / "mechanisms/refinement-events.csv.gz", refinement)
    separation_summary, refinement_summary = [], []
    for kind, rows, output in (
        ("separation", separation, separation_summary),
        ("refinement", refinement, refinement_summary),
    ):
        frame = pd.DataFrame(rows)
        for (record, channel, symbol), group in frame.groupby(["record", "channel", "symbol"]):
            row = {
                "record": record,
                "channel": channel,
                "symbol": symbol,
                "scope": "candidate opportunities at missed eligible references",
                "references": int(group.reference_sample.nunique()),
                "candidate_events": len(group),
            }
            if kind == "separation":
                row["above_diagnostic_threshold_events"] = int(
                    group.suppressed_candidate_above_diagnostic_threshold.sum()
                )
                row["median_candidate_energy"] = float(group.candidate_energy.median())
                row["median_suppressor_energy"] = float(group.suppressor_energy.median())
            else:
                row["moved_outside_tolerance_events"] = int(group.moved_outside_tolerance.sum())
                row["endpoint_condition_events"] = int(group.endpoint_condition.sum())
                row["median_abs_displacement_samples"] = float(group.displacement_samples.abs().median())
                row["p95_abs_displacement_samples"] = float(group.displacement_samples.abs().quantile(0.95))
            output.append(row)
    csv_rows(DOCS / "separation-analysis.csv", separation_summary)
    csv_rows(DOCS / "refinement-analysis.csv", refinement_summary)
    plausible_suppressed = [r for r in separation if r["suppressed_candidate_above_diagnostic_threshold"]]
    refinement_misses = [r for r in refinement if r["moved_outside_tolerance"] and not r["reference_matched"]]
    stages = pd.read_csv(DOCS / "baseline-stage-counts.csv").groupby("stage").references.sum().to_dict()
    active = ["baseline", "endpoint_off", "global_threshold_origin"]
    if plausible_suppressed:
        active.append("candidate_distance_off")
    if refinement_misses:
        active.append("refinement_off")
    if stages.get("refined_peak_competition", 0):
        active.append("consistent_competition_energy")
    immutable(
        DOCS / "ablation-activation.json",
        {
            "activated_utc": datetime.now(UTC).isoformat(),
            "active_configs": active,
            "oracle_gap_controls": ["oracle_display", "oracle_qrs", "oracle_features"],
            "baseline_primary_stages": {key: int(value) for key, value in stages.items()},
            "suppressed_nearby_candidate_opportunities_at_missed_references": len(separation),
            "suppressed_above_diagnostic_threshold_opportunities": len(plausible_suppressed),
            "missed_references_with_suppressed_above_diagnostic_threshold_opportunity": len(
                {(r["record"], r["channel"], r["reference_sample"]) for r in plausible_suppressed}
            ),
            "within_tolerance_chosen_candidates_refined_outside_at_missed_references": len(refinement_misses),
            "interpretation": "These trace observations justify the predeclared single-mechanism tests; they do not establish that suppressed/refined opportunities would recover matches. That is measured by the ablations.",
            "primary_label_clarification": "returned_outside_tolerance is a legacy trace category ID for a selected refinement extremum outside tolerance, not necessarily a final returned detection. Use display label refinement outside tolerance; actual_decision/final_survivor retain the real later fate. No counts, comparator or detector operation changed.",
            "parameter_search": False,
            "candidate_selection": "none; candidates may be registered only after isolated results",
        },
    )


if __name__ == "__main__":
    run()
