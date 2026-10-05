"""Declare experiments before inspecting any Priority #2R variant outcomes."""

from datetime import UTC, datetime

from research.priority2r.phase1 import DOCS, PHASE, ROOT, digest, immutable

PHASE2 = ROOT / "docs/priority2r/phase2"


def declare():
    immutable(
        PHASE2 / "phase2-plan.json",
        {
            "declared_utc": datetime.now(UTC).isoformat(),
            "chronology": "Prepared while Phase 1 gates finish, before any trace/ablation/candidate outcome.",
            "execution_gate": "phase1/phase1-verification.json must report passed before experiments",
            "phase1_freeze_sha256": digest(PHASE / "phase1-freeze.json"),
            "frozen_gap_manifest_sha256": digest(DOCS / "gap-manifest.json"),
            "frozen_comparator": "research.priority2.evaluation.score; unchanged inclusion, flutter, matching, denominators and offsets",
            "data": {
                "baseline": "All 48 MIT-BIH records, both original channels, native 360 Hz; development only",
                "gaps": "All 592 existing frozen cases; preserve full original coordinates, availability and channel IDs",
                "nstdb": "Optional robustness check on existing exposed 24 channels only; parent identity 118/119 retained",
                "engineering": "Pure synthetic fixtures at 250/360/500 Hz; no external annotated data",
                "quarantine": "No other database will be searched, opened, downloaded, inspected or scored",
            },
            "hypotheses_and_ablations": [
                {
                    "id": "baseline",
                    "change": "none",
                    "purpose": "Trace exact frozen detector; prove peak/debug equality",
                },
                {
                    "id": "endpoint_off",
                    "change": "Bypass only the refined-extremum endpoint rejection",
                    "hypothesis": "Existing accepted internal candidates are discarded at new observed-span endpoints",
                    "candidate_status": "diagnostic first; not automatically a remediation",
                },
                {
                    "id": "global_threshold_origin",
                    "change": "Anchor the existing 8-second blocks to original sample zero",
                    "hypothesis": "Span-local block restart changes thresholds and distant detections",
                    "partial_blocks": "Intersect globally anchored assignment and extended support with this same observed span; no other span samples; no filling",
                    "constants": "unchanged 8-second block, half-block support, median/98th percentile/0.25 coefficient/epsilon",
                },
                {
                    "id": "oracle_display",
                    "label": "DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE",
                    "change": "Replace real span display-filtered input with the corresponding full-record filtered slice; subsequent operations remain span-local",
                    "comparison": "versus real span baseline isolates display-filter context conditional on unchanged downstream logic",
                },
                {
                    "id": "oracle_qrs",
                    "label": "DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE",
                    "change": "Additionally substitute the matching slice of full-record QRS-band output; gradient/integration and later logic remain span-local",
                    "comparison": "versus oracle_display isolates QRS-band context conditional on full display context",
                },
                {
                    "id": "oracle_features",
                    "label": "DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE",
                    "change": "Additionally substitute full-record gradient/squared-gradient/moving-mean slices; thresholds, separation and refinement remain span-local",
                    "comparison": "versus oracle_qrs isolates feature boundary construction; versus restricted full-record detections quantifies residual downstream differences",
                    "caution": "Sequential nonlinear counterfactuals; effects are conditional and cannot be summed as independent clinical causes",
                },
                {
                    "id": "candidate_distance_off",
                    "execution_condition": "Trace shows missed-reference opportunities suppressed by initial candidate distance",
                    "change": "Remove only initial find_peaks distance suppression; keep endpoint and post-refinement competition unchanged",
                    "hypothesis": "Higher energy neighboring candidates suppress eligible opportunities before thresholding",
                    "parameters": "No replacement duration and no refractory-window search",
                },
                {
                    "id": "refinement_off",
                    "execution_condition": "Trace shows pre-refinement candidates within tolerance moved outside it or into endpoint rejection",
                    "change": "Return candidate position at refinement stage; all remaining stages unchanged",
                    "hypothesis": "Absolute display-extremum refinement changes match eligibility/timing",
                    "candidate_status": "diagnostic, not an anatomical R-landmark claim; no width search",
                },
                {
                    "id": "consistent_competition_energy",
                    "execution_condition": "Trace shows post-refinement competition losses or decision differences",
                    "change": "Compare competing candidate energies at their candidate positions, instead of comparing current candidate energy with previous refined-position energy",
                    "hypothesis": "Inconsistent coordinates in the existing energy comparison alter which refined detection survives",
                    "constants": "Unchanged 250 ms competition and all other frozen parameters",
                },
            ],
            "attribution": {
                "unit": "Every eligible reference in baseline and analyzed gap cases, with mutually exclusive primary outcome and explicit trace evidence",
                "stages": [
                    "matched",
                    "no_nearby_candidate",
                    "candidate_distance_suppression",
                    "below_threshold",
                    "refinement_displacement",
                    "endpoint_rejection",
                    "refined_peak_competition",
                    "returned_outside_tolerance",
                    "one_to_one_conflict",
                    "other_traced_or_unresolved",
                ],
                "availability": "Excluded and observed-but-unprocessable references accounted separately, never ordinary false negatives",
                "causality": "Trace path attribution must be distinguished from actual recovery in a single-mechanism ablation; ambiguity is explicit",
                "false_positives": "Retain candidate/refinement/competition lineage and boundary context; no inferred morphology class",
                "normalized_energy": "Actual candidate energy / actual positive finite threshold; otherwise null with reason",
            },
            "required_measurements": [
                "TP/FP/FN, sensitivity, PPV, F1; null and reason when undefined",
                "signed and absolute timing; record/channel/symbol strata and exact sample distances",
                "paired lost/gained matches, changed FP/FN and shifts on identical eligible reference sets",
                "endpoint recovery candidate validity and full-versus-span filter error at recovered detections",
                "threshold values/support coordinates and changes >30 seconds from new boundary",
                "suppressed/winning candidate energies, local reference spacing, refinement search/median/displacement",
                "record 104/channel 0 and every previously weak record/channel remain visible",
                "numerical short-span processability separated from scientifically sufficient detection context",
            ],
            "example_selection": {
                "record104": "First missed reference in original-time order within each nonempty primary failure stage on channel 0; first matched reference as control",
                "gap": "First case in frozen manifest order with an attributable endpoint rejection; first with a >30-second threshold-origin change; otherwise explicit absent",
                "window": "One existing 8-second detector block centered on selected reference and clipped to the observed span",
            },
            "trace_storage": {
                "runtime": "Expose all full-span numerical arrays and actual decision events without modifying production files",
                "persistent": "All candidate/threshold/refinement events and per-reference evidence in ignored storage; array hashes and exact regeneration recipes for every span",
                "full_sample_arrays": "Persist full baseline arrays and selected deterministic gap trace windows; regenerate other full-span arrays on demand from frozen inputs",
                "reason": "Approximately 23.7 GB free at declaration; duplicating full arrays for every variant/case risks exhausting disk; no lossy arithmetic or sampling of reference outcomes",
            },
            "candidate_development": {
                "maximum": 3,
                "timing": "Only after isolated ablations have been measured",
                "permitted_mechanism_families": [
                    "global threshold anchoring",
                    "consistent competition energy coordinates",
                    "endpoint-rule remediation supported by measured tradeoffs",
                ],
                "combination": "Only if isolated experiments demonstrate independent contributions; total candidates still at most three",
                "parameter_policy": "Frozen constants or mathematical support only; unresolved alternatives remain unresolved; no search/optimization",
                "comparison": "All 96 baseline channels and all 592 gap cases for every developed candidate; no winner or weighted ranking",
                "registration": "Exact code/config/parameter provenance, risks and addressed/unaddressed causes before candidate evaluation",
            },
            "tests": [
                "exact traced/default equality",
                "synthetic known-stage attribution",
                "partial global blocks",
                "single-mechanism isolation",
                "candidate config serialization",
                "original coordinates",
                "span-only access",
                "minimum-separation lineage",
                "refinement lineage",
                "reproducibility",
                "frozen evaluator",
                "data quarantine",
                "unchanged product/Priority #1 regressions",
            ],
            "public_mechanics_sources": [
                "https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.find_peaks.html",
                "https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/signal/_peak_finding_utils.pyx",
            ],
            "stop": "After Phase 2 readiness classification; no candidate lock, other annotated dataset, production change or rollout",
        },
    )


if __name__ == "__main__":
    declare()
