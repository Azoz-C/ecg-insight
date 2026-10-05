"""Two development candidates, registered only after all isolated experiments."""

import argparse
from datetime import UTC, datetime
from types import MappingProxyType

import pandas as pd

from research.priority2r.data import observed_traces
from research.priority2r.io import DOCS, RESULTS, csv_rows
from research.priority2r.phase1 import ROOT, digest, immutable, read
from research.priority2r.trace import CONFIGS

CANDIDATES = MappingProxyType(
    {
        "R2R-C01": "global_threshold_origin",
        "R2R-C02": "consistent_competition_energy",
    }
)


def candidate_config(candidate_id):
    if candidate_id not in CANDIDATES:
        raise ValueError("Unknown research candidate; diagnostic ablations/oracles are not candidates")
    return CONFIGS[CANDIDATES[candidate_id]]


def run_candidate(candidate_id, raw, fs, observed_spans):
    """Research-only span inference: no record identity, labels, quality or oracle input."""
    return observed_traces(raw, fs, observed_spans, config=candidate_config(candidate_id))


def register():
    prerequisite = {stage: read(DOCS / f"{stage}-ablations-complete.json") for stage in ("full", "gaps")}
    assert all(item["status"] == "passed" for item in prerequisite.values())
    assert prerequisite["full"]["cases"] == 96 and prerequisite["gaps"]["cases"] == 592
    assert not (DOCS / "candidate-registry.json").exists(), (
        "Candidate registration already exists; preserve chronology"
    )
    candidates = [
        {
            "candidate_id": "R2R-C01",
            "name": "Original-coordinate threshold anchoring",
            "ablation_config": "global_threshold_origin",
            "changed_mechanism": "Anchor existing 8-second threshold blocks to original sample zero; clip each assignment and existing half-block support to the current observed span",
            "rationale": "The isolated origin change leaves full-record outputs exactly unchanged and measurably alters distant gap detections while all upstream arrays remain identical. It targets dependence on where a disconnected span begins, not aggregate score improvement.",
            "addressed": "Threshold-origin-dependent distant detection changes",
            "unaddressed": "Dominant fully observed threshold misses, endpoint rejection, filter transients, refinement and competition, short-span scientific sufficiency",
            "risks": "Partial blocks still have reduced support. All-gap TP decreases by 152 while FP decreases by 112; incidental gains from local restarts are lost. Global anchoring is not presumed correct or clinically reliable.",
            "research_functions": [
                "trace.DetectorTrace.first_block",
                "trace.Observe",
                "data.observed_traces",
                "candidates.run_candidate",
            ],
        },
        {
            "candidate_id": "R2R-C02",
            "name": "Consistent competition-energy coordinates",
            "ablation_config": "consistent_competition_energy",
            "changed_mechanism": "In existing refined-peak competition, compare current entering-candidate energy with previous entering-candidate energy, instead of previous refined-location energy",
            "rationale": "Trace evidence identifies unequal coordinates in the existing comparison. The isolated change uses the same already-computed energy signal and frozen 250 ms condition; no replacement duration or fitted threshold is introduced.",
            "addressed": "Coordinate-dependent winner selection in refined-peak competition",
            "unaddressed": "Most threshold misses, endpoint losses, initial separation, filter boundaries, refinement anatomy and reliable short-span context",
            "risks": "Full records lose 6 and gain 10 matches, with FP -3 overall. Record 105/channel 1 loses 3 and gains 1 with FP +3; record 209/channel 1 loses 1 with FP +1 and a timing shift. Gap gains are 37 repetitions of one parent/channel improvement, not 37 independent successes.",
            "research_functions": [
                "trace.DetectorTrace.previous_energy",
                "trace.DetectorTrace.survivors",
                "data.observed_traces",
                "candidates.run_candidate",
            ],
        },
    ]
    for candidate in candidates:
        candidate["configuration"] = candidate_config(candidate["candidate_id"]).to_dict()
        candidate["parameters"] = {
            "new_numeric_parameters": [],
            "retained_detector_constants": {
                "qrs_band_hz": [5, 18],
                "qrs_prototype_order": 2,
                "integration_seconds": 0.12,
                "initial_separation_seconds": 0.25,
                "threshold_block_seconds": 8,
                "threshold_support_extension_fraction": 0.5,
                "threshold_quantile": 0.98,
                "threshold_scale": 0.25,
                "refinement_radius_seconds": 0.1,
                "median_radius_seconds": 0.3,
                "endpoint_rejection_seconds": 0.25,
                "refined_competition_seconds": 0.25,
            },
            "origin": "Every numeric value is retained from the frozen production function; original-coordinate anchoring uses the existing grid, with no new duration",
            "exact_rounding_and_endpoint_semantics": "Inherited by AST from SHA-pinned production source; see phase1/architecture.json and trace.py",
            "display_filter": "Unchanged frozen default coefficients and padding",
        }
    immutable(
        DOCS / "candidate-registry.json",
        {
            "registered_utc": datetime.now(UTC).isoformat(),
            "candidate_count": len(candidates),
            "candidates": candidates,
            "candidate_lock": False,
            "data_role": "development/exposed",
            "isolated_experiments_complete": prerequisite,
            "evaluation_policy": "Reuse exact matching ablation configurations and retained paired results, explicitly already exposed; verify source/config identity before candidate comparison. No fresh statistical independence is claimed.",
            "source_sha256": {
                f"backend/research/priority2r/{name}.py": digest(
                    ROOT / f"backend/research/priority2r/{name}.py"
                )
                for name in ("trace", "data", "case", "experiments", "candidates")
            },
            "not_developed": {
                "endpoint_off": "649 gap-descendant recoveries with 117 additional FP and unresolved edge reliability/filter context; no non-arbitrary reliable replacement guard established",
                "candidate_distance_off": "Mixed 52 lost / 49 gained full-record matches and changed competition/timing; no justified replacement duration",
                "refinement_off": "145 lost / 135 gained full-record matches, 210 additional FP and extensive timing changes; anatomical target unresolved",
                "filter_oracles": "Use unavailable full context; diagnostic only, scientifically invalid as deployable candidates",
                "new_threshold_or_filter": "No non-arbitrary replacement established for dominant threshold failures; no parameter fishing",
            },
            "phase2_decision": "READY FOR CANDIDATE-LOCK PHASE",
            "decision_rationale": "Two narrow, scientifically coherent detector candidates address measured origin/competition mechanisms with frozen constants and explicit adverse strata. This permits designing Phase 3 without exploratory tuning for those mechanisms; it does not resolve the broader threshold/edge-reliability problems, select a winner, or authorize locking either candidate. Phase 3 may reject both.",
            "independent_validation": False,
            "production_rollout": False,
        },
    )
    print(
        "Registered two research candidates after all isolated experiments; no candidate locked", flush=True
    )


def compare():
    registry = read(DOCS / "candidate-registry.json")
    for name, expected in registry["source_sha256"].items():
        assert digest(ROOT / name) == expected
    mapping = {"baseline": "frozen", **{name: cid for cid, name in CANDIDATES.items()}}

    def select(filename):
        frame = pd.read_csv(DOCS / filename)
        frame = frame[frame.variant.isin(mapping)].copy()
        frame.insert(0, "candidate_id", frame.variant.map(mapping))
        return frame

    def write(filename, frame):
        cleaned = frame.astype(object).where(pd.notna(frame), None).to_dict("records")
        csv_rows(DOCS / filename, cleaned)

    full, gap = select("full-ablation-pooled.csv"), select("gap-ablation-pooled.csv")
    full["population"], gap["population"] = "fully_observed", "gap_descendants"
    write("candidate-development-results.csv", pd.concat([full, gap], ignore_index=True))
    write("candidate-record-results.csv", select("full-ablation-metrics.csv"))
    write("candidate-gap-results.csv", select("gaps-ablation-metrics.csv"))
    write(
        "candidate-symbol-results.csv",
        pd.concat(
            [select("full-ablation-symbols.csv"), select("gap-ablation-symbols.csv")], ignore_index=True
        ),
    )
    write("candidate-boundary-results.csv", select("gap-ablation-distance.csv"))
    verified = 0
    for stage in ("full", "gaps"):
        for folder in sorted((RESULTS / "experiments" / stage).glob("*/complete.json")):
            for cid, name in CANDIDATES.items():
                config = candidate_config(cid).to_dict()
                metadata = read(folder.parent / f"{name}.json")
                assert metadata["oracle_warning"] is None
                assert all(
                    tr["config"] == config and not tr["diagnostic_oracle"] for tr in metadata["traces"]
                )
                verified += 1
    assert verified == 2 * (96 + 592)
    names = [
        "full-ablation-pooled.csv",
        "gap-ablation-pooled.csv",
        "full-ablation-metrics.csv",
        "gaps-ablation-metrics.csv",
        "full-ablation-symbols.csv",
        "gap-ablation-symbols.csv",
        "gap-ablation-distance.csv",
    ]
    immutable(
        DOCS / "candidate-comparison-verification.json",
        {
            "status": "passed",
            "candidate_cases": verified,
            "source_sha256_verified": True,
            "configuration_identity_verified": True,
            "oracle_excluded": True,
            "retained_ablation_results_reused": True,
            "candidate_lock": False,
            "source_result_sha256": {name: digest(DOCS / name) for name in names},
            "runtime_equivalence": "run_candidate delegates to the exact observed_traces function and DetectorConfig used by these ablations; deterministic adapter tests exercise both candidates and gap isolation",
        },
    )
    print(f"Candidate comparison assembled from {verified} exact retained candidate cases", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("register", "compare"))
    {"register": register, "compare": compare}[parser.parse_args().stage]()
