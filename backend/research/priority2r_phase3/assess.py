"""Apply the predeclared categorical gates after all measurements and checks."""

import pandas as pd

from research.priority2r_phase3.common import DOCS, IDS, digest, read, require_protocol, save
from research.priority2r_phase3.decision import emit_decision


def run():
    protocol = require_protocol()
    required = (
        "phase3-input-verification",
        "phase3-candidate-replay",
        "nstdb-complete",
        "phase3-c01-mechanism",
        "phase3-c02-mechanism",
        "phase3-analysis-complete",
        "phase3-regression-gates",
        "phase3-protected-hashes",
    )
    assert all(read(DOCS / f"{name}.json")["status"] == "passed" for name in required)
    dominant = pd.read_csv(DOCS / "phase3-dominant-failure-table.csv").set_index("candidate_id")
    boundary = pd.read_csv(DOCS / "phase3-boundary-table.csv").set_index("candidate_id")
    assert all(dominant.loc[identity, "record104_channel0_fn"] == 999 for identity in IDS)
    assert all(dominant.loc[identity, "record104_channel0_below_threshold_fn"] == 998 for identity in IDS)
    assert all(
        boundary.loc[identity, "tp"] == 0 and boundary.loc[identity, "references"] == 200 for identity in IDS
    )
    gates = {}
    for identity in IDS[1:]:
        gates[identity] = {
            "A": {
                "status": "PASS",
                "explanation": "Registered Phase 2 source/config hashes unchanged; all 96 full and 592 gap raw replays exactly reproduce arrays, peaks, matching and timing. No new parameter, annotation input or variant.",
            },
            "B": {
                "status": "PASS",
                "explanation": "Observed spans filtered independently with gaps retained; original coordinates/span identities and unavailable accounting reproduced. All Priority #1 production sources and regressions remain frozen; no RR, selection, coverage, validity or quality policy change.",
            },
            "C": {
                "status": "PASS",
                "explanation": "Frozen evaluator source/inclusion hashes, 150 ms inclusive matching, flutter exclusions and denominators preserved. All candidate replays and NSTDB baseline interval results agree exactly.",
            },
            "D": {
                "status": "PASS",
                "explanation": "Every global threshold block and clipped support follows the declared original-coordinate formula, with unchanged upstream arrays and exact zero-origin invariance."
                if identity == "R2R-C01"
                else "Every refinement/competition step checked using actual energies and preceding survivors. All changed decisions and final samples trace to direct energy-coordinate divergences or their downstream survivor-state effects; no unexplained change.",
            },
            "E": {
                "status": "UNRESOLVED",
                "explanation": "All development strata and regressions are explicit and mechanistically interpretable. Gap anchoring loses 1,859 baseline matches and gains 1,707 while reducing FP by 112; uninterrupted MIT-BIH/NSTDB outputs stay unchanged. These tradeoffs have no established acceptability criterion, so no post-result tolerance is invented."
                if identity == "R2R-C01"
                else "Full-record losses (6) and gains (10), adverse record/channel cases, repeated gap outcomes, and every noisy/clean NSTDB stratum are retained with causal lineage. Some comparisons exchange missed references and false detections. An overall acceptable tradeoff is not established; no score or degradation tolerance is invented.",
            },
            "F": {
                "status": "FAIL",
                "explanation": "C01 fixes the threshold-block coordinate origin but leaves all fully observed outputs, record 104/channel 0, and the 0/200 immediate-boundary result unchanged. It establishes neither boundary-safe detection nor sufficient short-span context; it is too narrow to be THE Priority #2R remediation."
                if identity == "R2R-C01"
                else f"C02 corrects a real competition inconsistency, but fully observed FN remain {int(dominant.loc[identity, 'fully_observed_fn'])}, including {int(dominant.loc[identity, 'below_threshold_fn'])} below-threshold misses. Record 104/channel 0 retains 999 FN (998 threshold) and immediate-boundary matching remains 0/200. Its narrow effect does not remediate the dominant failure or establish boundary/short-span reliability.",
            },
        }
    save(
        DOCS / "phase3-candidate-gates.json",
        {
            "gate_values": ["PASS", "FAIL", "UNRESOLVED"],
            "candidates": gates,
            "numeric_score": None,
            "acceptance_thresholds_invented": False,
        },
    )
    evidence = {f"{name}.json": digest(DOCS / f"{name}.json") for name in required}
    for name in (
        "phase3-dominant-failure-table.csv",
        "phase3-boundary-table.csv",
        "phase3-nstdb-results.csv",
        "phase3-nstdb-parent-channel.csv",
        "phase3-nstdb-interval-results.csv",
        "phase3-short-span.json",
    ):
        evidence[name] = digest(DOCS / name)
    reasons = {
        "C01_not_locked": [gates["R2R-C01"]["E"]["explanation"], gates["R2R-C01"]["F"]["explanation"]],
        "C02_not_locked": [gates["R2R-C02"]["E"]["explanation"], gates["R2R-C02"]["F"]["explanation"]],
        "root_causes_requiring_development": [
            "Dominant threshold-generation/detection weakness",
            "Boundary-safe endpoint handling with genuine waveform context limitations",
            "Threshold support clipped by exclusions",
            "Scientifically sufficient short-span processing context",
        ],
        "useful_narrow_components": {
            "R2R-C01": "Deterministic original-coordinate threshold grid with span-only clipped statistics",
            "R2R-C02": "Comparing competition energies at consistent entering-candidate coordinates",
        },
        "future_hypothesis_categories_only": [
            "Explain and address threshold weakness across exposed morphologies/channels without label-dependent runtime logic",
            "Jointly characterize boundary decisions and available filter/feature context before proposing an endpoint policy",
            "Determine what processing support can be justified near gaps and on short spans",
        ],
        "no_numeric_replacement_proposed": True,
        "hypotheses_implemented": False,
        "additional_authorization_required": "Any new candidate, combination, threshold/endpoint/filter redesign or further remediation development",
        "independent_validation_dataset_accessed": False,
    }
    result = emit_decision(DOCS, gates, protocol, evidence, reasons)
    print(result, flush=True)


if __name__ == "__main__":
    run()
