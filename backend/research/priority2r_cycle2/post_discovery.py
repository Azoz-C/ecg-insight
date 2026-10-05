"""Chronology seal for one separately labeled, reference-informed diagnostic oracle."""

from datetime import UTC, datetime

from research.priority2r_cycle2.freeze import DOCS
from research.priority2r_phase3.common import digest, save


def seal():
    value = {
        "declared_utc": datetime.now(UTC).isoformat(),
        "status": "sealed_before_oracle_execution",
        "authorization": "Cycle 2 prompt section 12 explicitly permits reference-informed diagnostic threshold counterfactuals when marked nondeployable",
        "reason": "After continuous baseline measurements, assess the downstream consequence of admitting one measured reference-adjacent local maximum while freezing all existing detector rules.",
        "method": "For each already-attributed below-threshold miss, admit only its closest separated observed local-maximum opportunity in a local diagnostic replay. Retain frozen energy, refinement, endpoint and competition operations; no coefficients or thresholds are estimated.",
        "labels_used_only_for": "Selecting the miss/opportunity and scoring its local consequence; never passed to filtering, energy calculation, or candidate inference.",
        "parameters": "No new numerical parameters; existing 100 ms refinement, 250 ms refractory, 150 ms evaluator tolerance.",
        "outputs": "threshold-admission-oracle.csv.gz and threshold-admission-oracle.json",
        "prohibited_interpretation": "No candidate, full-record outcome, FP burden, threshold fit, medical class or deployment claim; isolated admissions do not model interactions among misses.",
    }
    save(DOCS / "cycle2-post-discovery-oracle-plan.json", value)
    save(
        DOCS / "cycle2-post-discovery-oracle-seal.json",
        {"sha256": digest(DOCS / "cycle2-post-discovery-oracle-plan.json"), "sealed_before_results": True},
    )
    print("Post-discovery diagnostic extension sealed", flush=True)


if __name__ == "__main__":
    seal()
