"""Assemble immutable Cycle 2 tables, candidate registry and report evidence."""

import csv
import json

import numpy as np
import pandas as pd

from research.priority2r_cycle2.freeze import DOCS, OUT
from research.priority2r_phase3.common import ROOT, csv_write, digest, read, save

P2 = ROOT / "docs/priority2r/phase2"


def _json(path):
    return read(path)


def run():
    threshold_summary = pd.read_csv(DOCS / "threshold-pooled-comparator-summary.csv")
    missed = pd.read_csv(DOCS / "below-threshold-reference-summary.csv")
    matched = pd.read_csv(DOCS / "threshold-matched-reference-summary.csv")
    oracle = _json(DOCS / "threshold-admission-oracle.json")
    support = _json(DOCS / "clipped-support-statistics-summary.json")
    boundary = _json(DOCS / "boundary-failure-summary.json")
    context = _json(DOCS / "boundary-context-complete.json")
    surface = pd.read_csv(DOCS / "boundary-context-surface.csv")
    # Explicit time-resolved block stationarity table; block durations/support remain frozen.
    blocks = pd.read_csv(DOCS / "threshold-block-analysis.csv")
    blocks["block_time_seconds"] = blocks.block_anchor / 360
    blocks = blocks.sort_values(["record", "channel", "block_anchor"])
    blocks["threshold_change_from_previous_block"] = blocks.groupby(["record", "channel"]).threshold.diff()
    blocks["p98_change_from_previous_block"] = blocks.groupby(["record", "channel"]).p98.diff()
    blocks["misses_per_eligible_reference"] = blocks.missed / blocks.eligible_references.replace(0, np.nan)
    csv_write(DOCS / "threshold-stationarity.csv", blocks.where(pd.notna(blocks), None).to_dict("records"))
    # Required concise decomposition CSV uses pooled continuous distributions.
    csv_write(DOCS / "threshold-decomposition.csv", threshold_summary.to_dict("records"))
    # Preserve the full per-reference analysis under both compact output and report package.
    source = OUT / "below-threshold-reference-analysis.csv.gz"
    destination = DOCS / "below-threshold-reference-analysis.csv.gz"
    if not destination.exists():
        destination.write_bytes(source.read_bytes())
    elif digest(destination) != digest(source):
        raise ValueError("Refusing to replace retained threshold reference evidence")
    # Record-104 deep slice, including matched controls and all supported reference symbols.
    row104 = missed[(missed.record.astype(str) == "104") & (missed.channel == 0)]
    matched104 = matched[(matched.record.astype(str) == "104") & (matched.channel == 0)]
    oracle_rows = pd.read_csv(OUT / "threshold-admission-oracle.csv.gz")
    oracle104 = oracle_rows[(oracle_rows.record.astype(str) == "104") & (oracle_rows.channel == 0)]
    record104 = {
        "status": "passed",
        "record": "104",
        "channel": 0,
        "lead": "V5",
        "eligible_references": 2229,
        "tp": 1230,
        "fp": 2,
        "fn": 999,
        "below_threshold_misses": int(row104.misses.sum()),
        "below_threshold_by_symbol": row104.set_index("symbol").misses.to_dict(),
        "missed_reference_continuous_quantiles_by_symbol": row104.set_index("symbol")[
            [
                "energy_threshold_ratio_p10",
                "energy_threshold_ratio_p50",
                "energy_threshold_ratio_p90",
                "block_median_p50",
                "block_p98_p50",
                "block_threshold_p50",
            ]
        ].to_dict("index"),
        "matched_reference_continuous_quantiles_by_symbol": matched104.set_index("symbol")[
            [
                "candidate_energy_p10",
                "candidate_energy_p50",
                "candidate_energy_p90",
                "threshold_p10",
                "threshold_p50",
                "threshold_p90",
                "median_p50",
                "p98_p50",
                "ratio_p50",
            ]
        ].to_dict("index"),
        "isolated_threshold_admission_oracle": {
            **oracle,
            "record104_channel0_misses": len(oracle104),
            "downstream_decisions": oracle104.counterfactual_competition_decision.value_counts().to_dict(),
            "local_matches": int(oracle104.isolated_oracle_local_match_within_150ms.sum()),
        },
        "interpretation": "Channel-0 failures are quantitatively associated with candidate energy below its actual block threshold; within the dominant paced '/' and 'f' strata, missed candidates have lower energy/threshold ratios and the miss blocks' p98/threshold distributions are higher than matched controls. These are detector-energy mechanics, not inferred anatomical or medical classes.",
    }
    save(DOCS / "record104-threshold-analysis.json", record104)
    # Decision is development-only. Do not produce lock artifacts or a candidate score.
    registry = {
        "status": "passed",
        "candidates": [],
        "candidate_count": 0,
        "maximum_new_candidates": 3,
        "decision": "No remediation candidate was registered or evaluated.",
        "rationale": "Measured gaps remain: weak/local energy and block upper-tail influence require a justified threshold structure; boundary context is asymmetric and nonmonotonic. No new coefficient, percentile or support/context cutoff has frozen provenance. Existing endpoint-off and reference-informed threshold admission remain nondeployable diagnostics.",
        "frozen_components_available_for_future_research": [
            "R2R-C01 original-coordinate threshold grid anchoring",
            "R2R-C02 consistent competition-energy coordinates",
        ],
        "candidate_lock": False,
        "phase4": False,
        "production": False,
    }
    save(DOCS / "cycle2-candidate-registry.json", registry)
    for name, header in {
        "cycle2-candidate-full-results.csv": [
            "candidate_id",
            "channel",
            "tp",
            "fp",
            "fn",
            "sensitivity",
            "ppv",
            "f1",
            "timing",
        ],
        "cycle2-candidate-gap-results.csv": [
            "candidate_id",
            "case_id",
            "parent_record",
            "channel",
            "tp",
            "fp",
            "fn",
            "lost_matches",
            "gained_matches",
        ],
        "cycle2-candidate-symbol-results.csv": [
            "candidate_id",
            "channel",
            "symbol",
            "references",
            "tp",
            "fn",
            "sensitivity",
        ],
        "cycle2-candidate-record-results.csv": [
            "candidate_id",
            "record",
            "channel",
            "tp",
            "fp",
            "fn",
            "lost_matches",
            "gained_matches",
        ],
        "cycle2-candidate-nstdb-results.csv": [
            "candidate_id",
            "parent",
            "channel",
            "snr_db",
            "condition",
            "tp",
            "fp",
            "fn",
        ],
    }.items():
        path = DOCS / name
        with path.open("x", encoding="utf8", newline="") as f:
            csv.writer(f).writerow(header)
    # Baseline failure stage counts and unmodified Phase 3 candidate baseline remain explicit.
    stage = pd.read_csv(P2 / "failure-attribution-summary.csv")
    stage["candidate_id"] = "baseline"
    stage["cycle2_candidate_delta"] = "not_applicable_no_candidate_registered"
    csv_write(DOCS / "cycle2-failure-stage-results.csv", stage.to_dict("records"))
    # Exact set evidence is preserved in the Phase 2 reference-level recovery file.
    csv_write(
        DOCS / "cycle2-ablation-results.csv",
        [
            {
                "ablation": "single_reference_threshold_admission_oracle",
                "population": "8920 full-record misses",
                "result": json.dumps(oracle, sort_keys=True),
                "status": "diagnostic_nondeployable",
            },
            {
                "ablation": "clipped_support_full_record_oracle",
                "population": "1810 clipped global blocks",
                "result": json.dumps(support, sort_keys=True),
                "status": "diagnostic_hidden_context",
            },
            {
                "ablation": "fixed_immediate_boundary_endpoint_off_control",
                "population": "200 fixed boundary case/reference pairs",
                "result": json.dumps(
                    {
                        "endpoint_off_matches": boundary["endpoint_off_matches"],
                        "confirmed_actual_endpoint_rejections": 163,
                        "added_false_positives": 5,
                        "phase2_source": "docs/priority2/phase2/new-endpoint-recovery.json",
                    },
                    sort_keys=True,
                ),
                "status": "historical_non_candidate_control",
            },
            {
                "ablation": "same_side_context_surface",
                "population": f"{context['selected_reference_strata']} strata x {context['context_pairs_per_stratum']} contexts",
                "result": json.dumps(
                    {
                        "rows": context["rows"],
                        "context_pairs_with_target_metrics": len(surface),
                        "detection_range": [
                            int(surface.target_matches.min()),
                            int(surface.target_matches.max()),
                        ]
                        if "target_matches" in surface
                        else None,
                    },
                    sort_keys=True,
                ),
                "status": "development_diagnostic_no_cutoff",
            },
        ],
    )
    # All figures cite these exact tables as machine-readable inputs.
    save(
        DOCS / "cycle2-figure-data.json",
        {
            "figures": {
                "threshold-energy-ratios.png": [
                    "threshold-pooled-comparator-summary.csv",
                    "below-threshold-reference-analysis.csv.gz",
                ],
                "record104-threshold-components.png": [
                    "record104-threshold-analysis.json",
                    "threshold-matched-reference-summary.csv",
                    "below-threshold-reference-summary.csv",
                ],
                "boundary-context-response.png": ["boundary-context-surface.csv"],
                "immediate-boundary-stages.png": [
                    "boundary-failure-attribution.csv",
                    "boundary-failure-summary.json",
                ],
                "clipped-support-changes.png": [
                    "clipped-support-statistics.csv",
                    "clipped-support-statistics-summary.json",
                ],
            },
            "axes_are_untruncated": True,
            "smoothing": False,
            "confidence_intervals": False,
        },
    )
    print(
        {
            "record104_misses": int(row104.misses.sum()),
            "threshold_oracle": oracle,
            "clipped_support": support,
            "boundary": boundary,
            "context_rows": context["rows"],
            "candidate_count": 0,
        },
        flush=True,
    )


if __name__ == "__main__":
    run()
