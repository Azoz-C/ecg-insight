# Phase 6C-R follow-up handoff

**Status: engineering follow-up complete with remaining scientific limitations.**

**Independent scientific evaluation: BLOCKED.**

This follow-up strengthens the full-beat contracts around the existing QRS boundary proposal, repairs evaluator failure isolation and audit accounting, preserves the frozen Phase 6C-R v1 results, and runs a new prospectively frozen development comparison. All 36 planned record-leads completed with no baseline or candidate-stage failure. The production application remains on `dwt_cwt_onset`; no production, frontend, assistant or historical evidence was edited.

| Research method | Disposition | Evidence |
|---|---|---|
| Full-beat QRS slope candidate | **RETAIN_FOR_FURTHER_RESEARCH** | In 330 eligible references, pooled onset median stayed 10 ms and p95 improved 45.9→38 ms; offset median/p95 improved 10/54→8/46 ms; QRS duration 22/58→20/52 ms. Lead-I duration median regressed 12→16 ms. It also retains baseline when current/adjacent morphology conflicts. It is not qualified for production or clinical use. |
| P/T close-competition v2 | **RETAIN_FOR_FURTHER_RESEARCH** | Corrected the demonstrated close-peak suppression behavior, retaining baseline on 7 P and 20 T close competitors (plus 4 wider T ambiguities). Availability matched v1, but there is no P/T reference accuracy evidence. |
| P/T extremum v1 | **REVISE** | Development relocations are frequent, and post-freeze testing found a close-peak ambiguity. Preserve its historical result; do not treat its relocations as accurate. |
| Intervening-slope association diagnostic | **REVISE** | Flags 13 of 390 contexts; 316 had no high-slope event and 61 were unavailable. It remains uncalibrated; valid steep T activity can flag and low-slope missed beats can escape. |

The repository contains no clinician-adjudicated P/T-to-beat examples. The [adjudication plan](adjudication-plan.md) records what is needed, but it is a plan, not an expert review. P/T accuracy and PR, QT and P-duration errors therefore remain `NOT_EVALUABLE`. LUDB remains `DEVELOPMENT_OR_DESCRIPTIVE_ONLY`; only the existing allowlisted development subset is used, and the reserved cohort is not opened.

See [QRS safety](qrs-fullbeat-safety.md), [evaluator repair](evaluator-repair.md), [protocol](development-protocol.md), [comparison](development-comparison-report.md), and [verification](verification-report.md). The v2 freeze and aggregate result are separate machine-readable files and are not replacements for Phase 6C-R v1.

The next scientific step requiring an outside participant is qualified clinician adjudication of prespecified allowlisted development P/T-to-beat relationships under the documented blinding, provenance and disagreement procedures; this material is not presently available. Next, revise the QRS candidate for the observed lead-specific regressions and use a new versioned freeze for any further comparisons. Independent evaluation still requires a separate eligible cohort, verified subject grouping, independently enforced custody, qualified references, and prospectively approved acceptance criteria. No accuracy promotion or production change is implied.
