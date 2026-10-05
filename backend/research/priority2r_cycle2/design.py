"""Seal diagnostic experiments before any Cycle 2 counterfactual execution."""

from datetime import UTC, datetime

from research.priority2r_cycle2.freeze import DOCS
from research.priority2r_phase3.common import digest, save

CONTEXTS = (28, 90, 180, 360, 720, 2880)


def seal():
    decomposition = DOCS / "threshold-decomposition.json"
    assert decomposition.is_file(), "Complete baseline diagnostics before sealing experiments"
    plan = {
        "status": "sealed_before_counterfactuals_or_candidate_results",
        "sealed_utc": datetime.now(UTC).isoformat(),
        "baseline_diagnostic_sha256": {
            name: digest(DOCS / name)
            for name in (
                "threshold-decomposition.json",
                "threshold-block-analysis.csv",
                "below-threshold-reference-summary.csv",
                "threshold-matched-reference-summary.csv",
                "threshold-pooled-comparator-summary.csv",
            )
        },
        "data_role": "Exposed MIT-BIH/NSTDB and existing gap records are development; no other annotated ECG accessed",
        "evaluator": "Frozen Priority #2 scoring source, unchanged inclusive 150 ms, one-to-one matching, inclusion and flutter rules",
        "diagnostic_hypotheses": [
            {
                "id": "D1_threshold_margin_oracle",
                "hypothesis": "The saved actual local-maximum energy and frozen block statistics distinguish weak local detector energy from a block threshold that dominates the candidate opportunity.",
                "change": "No runtime change; calculate continuous candidate/threshold, median, p98 and margin measures from frozen arrays and actual local maxima.",
                "parameters": "None; diagnostic values are observed or algebraically derived from the frozen formula.",
                "expected_affected_stage": "Threshold acceptance attribution only.",
                "prohibited_interpretation": "A reference-informed margin is a nondeployable counterfactual, not a fitted threshold, candidate, medical class or promised beat recovery.",
            },
            {
                "id": "D2_clipped_support_oracle",
                "hypothesis": "Same-span support clipping changes block statistics for some gap-adjacent assignments.",
                "change": "Compare exact saved Phase 3 C01 same-span clipped supports with the corresponding full-record block as an explicitly hidden-context oracle.",
                "parameters": "Existing 8 second assignment and 4 second support extension only.",
                "expected_affected_stage": "Threshold estimation support.",
                "prohibited_interpretation": "Full-record support is unavailable across a real gap and is not a deployable fill, policy, tolerance or candidate.",
            },
            {
                "id": "D3_boundary_same_side_context",
                "hypothesis": "Truncating valid signal on either side of reference-centered windows changes filtering, detector features or decisions, with potentially different effects for pre- and post-beat context.",
                "change": "Independent spans using exact original samples only; no resampling, opposite-side use, interpolation, gap closure or detector tuning.",
                "parameters": "Context lengths 28, 90, 180, 360, 720 and 2880 samples, mapped to existing frozen numerical-support, matching/refinement, endpoint/refractory and 8-second block constants; the grid is exploratory and never a cutoff.",
                "cases": "One beat per existing record/channel/included-symbol stratum selected by lowest SHA-256 of identity and original sample, independent of detector outcomes; all 36 ordered pre/post pairs.",
                "expected_affected_stage": "Display filter, QRS/energy features, threshold support, candidate/refinement/endpoint and final frozen-comparator match.",
                "prohibited_interpretation": "These exposed development windows do not establish a universal reliable minimum context or independent validation.",
            },
        ],
        "remediation_candidate_variants": [],
        "candidate_construction_decision": "No new deployable threshold/context variant is justified by the evidence available before this plan; an arbitrary coefficient, percentile, context cutoff or rule would violate parameter provenance. Diagnostic counterfactuals only.",
        "single_mechanism_first": True,
        "candidate_combination_performed": False,
        "max_new_candidates": 3,
        "candidate_lock_or_phase4": False,
    }
    save(DOCS / "cycle2-experiment-plan.json", plan)
    seal = {"sha256": digest(DOCS / "cycle2-experiment-plan.json"), "sealed_before_results": True}
    save(DOCS / "cycle2-experiment-seal.json", seal)
    print(f"Experiment plan sealed: {seal['sha256']}", flush=True)


if __name__ == "__main__":
    seal()
