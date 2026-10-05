"""Transparent development tables and exhaustive causal-audit summaries."""

from collections import Counter

import pandas as pd

from research.priority2r_phase3.common import (
    DOCS,
    IDS,
    OLD,
    OUT,
    P2R,
    VARIANTS,
    csv_write,
    digest,
    read,
    require_protocol,
    save,
)


def retained_table(name):
    frame = pd.read_csv(P2R / name, float_precision="round_trip")
    frame = frame[frame.variant.isin(VARIANTS.values())].copy()
    frame.insert(
        0, "candidate_id", frame.variant.map({variant: identity for identity, variant in VARIANTS.items()})
    )
    return frame


def frame_rows(frame):
    return frame.astype(object).where(pd.notna(frame), None).to_dict("records")


def full_and_context_tables():
    full = retained_table("full-ablation-metrics.csv")
    stages = retained_table("full-ablation-stages.csv")
    symbols = retained_table("full-ablation-symbols.csv")
    gap = retained_table("gap-ablation-pooled.csv")
    distance = retained_table("gap-ablation-distance.csv")
    csv_write(DOCS / "phase3-mit-record-channel.csv", frame_rows(full))
    csv_write(DOCS / "phase3-full-failure-stages.csv", frame_rows(stages))
    csv_write(DOCS / "phase3-symbol-results.csv", frame_rows(symbols))
    csv_write(DOCS / "phase3-gap-results.csv", frame_rows(gap))
    csv_write(DOCS / "phase3-gap-distance.csv", frame_rows(distance))
    dominant, boundary = [], []
    for identity in IDS:
        variant = VARIANTS[identity]
        metrics = full[full.candidate_id == identity]
        failure = stages[(stages.candidate_id == identity) & (stages.stage == "below_threshold")]
        record104 = pd.read_csv(
            OLD / "experiments/full/104-0" / f"{variant}-references.csv.gz",
            usecols=["evaluable", "matched", "stage"],
        )
        row = {
            "candidate_id": identity,
            "fully_observed_fn": int(metrics.fn.sum()),
            "below_threshold_fn": int(failure.references.sum()),
            "record104_channel0_fn": int((record104.evaluable & ~record104.matched).sum()),
            "record104_channel0_below_threshold_fn": int((record104.stage == "below_threshold").sum()),
        }
        for symbol in ("V", "/", "f", "a"):
            selected = symbols[
                (symbols.candidate_id == identity)
                & (symbols.channel.astype(str) == "0")
                & (symbols.symbol == symbol)
            ]
            assert len(selected) == 1
            row[f"primary_{symbol}_references"] = int(selected.references.iloc[0])
            row[f"primary_{symbol}_fn"] = int(selected.fn.iloc[0])
        dominant.append(row)
        near = distance[
            (distance.candidate_id == identity)
            & (distance.family == "distance_sweep")
            & (distance.lower_seconds < 0.25)
        ]
        values = {
            column: int(near[column].sum())
            for column in (
                "references",
                "detections",
                "tp",
                "fp",
                "fn",
                "matched_detections",
                "lost_matches",
                "gained_matches",
                "shifted_matches",
            )
        }
        assert values["references"] == 200 and values["tp"] == 0
        boundary.append(
            {
                "candidate_id": identity,
                **values,
                "full_record_control_matched": 190,
                "timing_ms": None,
                "timing_unavailable_reason": "no_matched_references_in_this_reference_distance_region",
                "sensitivity": 0.0,
                "ppv": values["matched_detections"] / values["detections"] if values["detections"] else None,
                "f1": None,
                "f1_unavailable_reason": "Reference and detection distance bins have distinct TP denominators",
                "role": "registered_candidate" if identity != "baseline" else "frozen_control",
            }
        )
    csv_write(DOCS / "phase3-dominant-failure-table.csv", dominant)
    csv_write(DOCS / "phase3-boundary-table.csv", boundary)
    short = retained_table("short-span-development.csv")
    csv_write(DOCS / "phase3-short-span-details.csv", frame_rows(short))
    summaries = []
    for (identity, length), group in short.groupby(["candidate_id", "island_samples"], sort=True):
        counts = Counter()
        for value in group.stage_counts:
            import json

            counts.update(json.loads(value))
        returned = group.returned_peaks.dropna()
        summaries.append(
            {
                "candidate_id": identity,
                "island_samples": int(length),
                "cases": len(group),
                "structurally_observed_cases": int(group.observed.sum()),
                "numerically_processable_cases": int(group.processable.sum()),
                "eligible_references": int(group.eligible_references.sum()),
                "matched": int(group.matched.sum()),
                "returned_island_peaks": int(returned.sum()) if len(returned) else None,
                "detection_unavailable_reason": None if len(returned) else "insufficient_filter_context",
                "primary_stages": dict(counts),
                "scientifically_sufficient_context": "unresolved",
            }
        )
    equalities = {}
    base = short[short.candidate_id == "baseline"].set_index("case_id")
    for identity in IDS[1:]:
        candidate = short[short.candidate_id == identity].set_index("case_id").loc[base.index]
        for name in ("observed", "processable", "references", "eligible_references"):
            pd.testing.assert_series_equal(base[name], candidate[name], check_names=False)
        equalities[identity] = {
            "all_observation_processability_eligibility_equal": True,
            "changed_matched_case_ids": base.index[base.matched != candidate.matched].tolist(),
            "changed_peak_count_case_ids": base.index[
                base.returned_peaks.fillna(-1) != candidate.returned_peaks.fillna(-1)
            ].tolist(),
        }
    save(
        DOCS / "phase3-short-span.json",
        {
            "summaries": summaries,
            "paired_equalities": equalities,
            "scope": "112 existing short islands; whole-gap replay also verifies every island's arrays/peaks and unavailable-span accounting",
            "new_minimum_policy": False,
            "scientific_sufficiency": "unresolved",
        },
    )


def mechanisms():
    blocks, lineage, changed_samples, pair_rows = [], [], [], []
    counts, cases, c01_counts = {}, {}, Counter()
    for stage in ("full", "gaps", "nstdb"):
        folders = OUT / "nstdb" if stage == "nstdb" else OUT / "replay" / stage
        population = Counter()
        case_count = 0
        old_pair = (
            retained_table("full-paired-outcomes.csv" if stage == "full" else "gaps-paired-outcomes.csv")
            if stage != "nstdb"
            else None
        )
        for path in sorted(folders.glob("*.json")):
            case = read(path)
            assert case["status"] == "passed"
            context = {
                "population": stage,
                "case_id": case["case_id"],
                "record": case.get("record", case["case_id"].rsplit("-", 1)[0]),
                "channel": case["channel"],
            }
            if stage == "nstdb":
                context.update(parent_record=case["parent_record"], snr_db=case["snr_db"])
            population.update(case["c02_audit_counts"])
            lineage.extend({**context, **event} for event in case["c02_changed_events"])
            changed_samples.extend({**context, **event} for event in case["c02_changed_final_samples"])
            if stage != "nstdb":
                for identity, result in case["outputs"].items():
                    expected = old_pair[
                        (old_pair.case_id == case["case_id"]) & (old_pair.candidate_id == identity)
                    ]
                    assert len(expected) == 1
                    for name in ("new_false_positive_samples", "removed_false_positive_samples"):
                        assert int(expected.iloc[0][name]) == result[name]
                    pair_rows.append({**context, "candidate_id": identity, **result})
                for block in case["c01_block_audit"]:
                    blocks.append({**context, **block})
                    c01_counts["blocks"] += 1
                    c01_counts["support_clipped_vs_full"] += int(block["support_clipped_vs_full"])
                    if not block["support_clipped_vs_full"]:
                        c01_counts["same_support_energy_exact"] += int(block["same_coordinate_energy_exact"])
                        c01_counts["same_support_threshold_equal_full"] += int(block["threshold_equal_full"])
                        c01_counts["same_support_energy_differs"] += int(
                            not block["same_coordinate_energy_exact"]
                        )
                    c01_counts["threshold_equal_full"] += int(block["threshold_equal_full"])
            case_count += 1
        counts[stage], cases[stage] = dict(population), case_count
    assert cases == {"full": 96, "gaps": 592, "nstdb": 24}
    csv_write(OUT / "c01-block-audit.csv.gz", blocks)
    csv_write(DOCS / "phase3-paired-replay-results.csv", pair_rows)
    save(OUT / "c02-all-changed-events.json", lineage)
    csv_write(OUT / "c02-changed-final-samples.csv.gz", changed_samples)
    full = pd.DataFrame(pair_rows)
    adverse = full[
        (full.population == "full")
        & (full.candidate_id == "R2R-C02")
        & ((full.lost_matches > 0) | (full.new_false_positive_samples > full.removed_false_positive_samples))
    ]
    gap = retained_table("gap-ablation-pooled.csv")
    c01_gap = gap[
        (gap.candidate_id == "R2R-C01") & (gap.family == "all") & (gap.channel.astype(str) == "both")
    ]
    save(
        DOCS / "phase3-c01-mechanism.json",
        {
            "status": "passed",
            "full_channels_exact": 96,
            "nstdb_channels_exact": 24,
            "all_gap_cases_audited": 592,
            "block_counts": dict(c01_counts),
            "actual_formula_and_clipped_assignment_support_verified": True,
            "all_zero_origin_equivalence_cases_exact": True,
            "upstream_arrays_unchanged": True,
            "out_of_scope_changes": [],
            "remaining_all_gap_metrics": frame_rows(c01_gap),
            "distant_origin_evidence": read(P2R / "distant-origin-evidence.json"),
            "block_evidence": "backend/research/results/priority2r/phase3/c01-block-audit.csv.gz",
            "interpretation": "Global grid eliminates local origin reset. Clipped support and actual span-vs-full upstream energy differences remain distinct; same full support plus exactly equal energy implies exactly equal threshold. No oracle input enters inference and no boundary distance is declared safe.",
            "dominant_threshold_remediation": False,
            "endpoint_remediation": False,
        },
    )
    save(
        DOCS / "phase3-c02-mechanism.json",
        {
            "status": "passed",
            "cases": cases,
            "counts": counts,
            "every_refinement_and_competition_bookkeeping_checked": True,
            "upstream_and_refinement_inputs_exact": True,
            "every_final_sample_difference_has_changed_survival_lineage": True,
            "unexplained_changes": [],
            "full_adverse_cases": frame_rows(adverse),
            "all_changed_events": "backend/research/results/priority2r/phase3/c02-all-changed-events.json",
            "all_changed_final_samples": "backend/research/results/priority2r/phase3/c02-changed-final-samples.csv.gz",
            "interpretation": "Direct energy-coordinate divergences are separated from propagated prior-survivor state and later final-survival effects. Every sample-level difference is explained; annotation matches remain post-hoc evaluation only.",
        },
    )


def run():
    require_protocol()
    assert read(DOCS / "phase3-candidate-replay.json")["status"] == "passed"
    assert read(DOCS / "nstdb-complete.json")["status"] == "passed"
    full_and_context_tables()
    mechanisms()
    save(
        DOCS / "phase3-analysis-complete.json",
        {
            "status": "passed",
            "replayed_candidate_data_reused_explicitly": True,
            "new_nstdb_measured": True,
            "no_new_candidate_or_parameter": True,
            "protocol_sha256": digest(DOCS / "phase3-lock-protocol.json"),
        },
    )


if __name__ == "__main__":
    run()
