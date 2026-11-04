# Priority 6C final handoff

**Classification: PHASE_6C_COMPLETE_WITH_LIMITATIONS**

**Independent scientific evaluation: BLOCKED**

Phase 6C implemented two research-only abstention candidates and a frozen, bounded development comparison. It did not establish independent accuracy, physiological beat association or clinical validation. The application remains on `dwt_cwt_onset`; production R detection, source-validity rules, processing, interval formulas and assistant behavior are unchanged.

## Candidate decisions

| Candidate | Status | Evidence and caveat |
|---|---|---|
| A: `rr_midpoint_guard_v1` | **RETAIN_FOR_FURTHER_RESEARCH** | Checks available same-span neighboring R context, midpoint ownership, reused landmarks, source validity and endpoint consistency; retains originals and reasons in an in-memory audit and abstains rather than shifting points. In synthetic cases it rejects defined structural conflicts, but a missed-R counterexample still produces a wrong-cycle result that passes. On 72 matched development references, P prediction availability fell from 67 to 63 and T availability from 71 to 62; their accuracy and correctness of rejected or retained waves are **NOT_EVALUABLE**. |
| B: `qrs_disagreement_guard_v1` | **REVISE** | Keeps the existing hybrid onset only when the same-beat DWT onset meets the reused 8 ms engineering agreement condition and support checks. It is QRS-only and withholds P/Q/S/T and associated intervals. On this exploratory sample, onset and QRS-duration coverage fell from 71/72 to 57/72; onset p95 rose from 29 to 36.8 ms. Its common-case values equal baseline because it does not relocate boundaries. No accuracy benefit is established. |
| C: morphology-specific P/T relocation or T-latency modification | **NOT_EVALUABLE** | The upstream signed T-latency term remains a hypothesis, not a demonstrated application defect. No third-party source was patched and no new P/T localizer was selected without defensible same-wave reference. |
| D: selective abstention | **RETAIN_FOR_FURTHER_RESEARCH** as an engineering mechanism | A/B provide explicit unavailability and audit reasons, not a statistically calibrated confidence score. P/T physiological identity remains unresolved. |

The eight allowlisted LUDB development records were 10 seconds each, lead I at 500 Hz. All 72 structurally interpretable same-lead QRS reference groups matched one-to-one to a detected R; 13 other detected R peaks were unmatched. QRS onset/offset/duration errors, own/common subsets and missingness are reported in [development comparison](development-comparison-report.md) and [aggregate results](development-results.json). These provisional structural references are not independently expert-qualified for this application, and LUDB is exposed in NeuroKit2 development. No numerical PR, QT or P-duration reference errors were computed from guessed associations. There were no recorded processing failures; the isolated quality subsystem did log missing research-model warnings, documented in [verification](phase6c-verification-report.md).

The pre-comparison [protocol](development-evaluation-protocol.md) and 25-source/dependency [freeze](development-freeze.json) were created before the reported run and verified after it. New synthetic tests passed 57 cases. A targeted existing regression in the isolated worktree had 103 passes and four failures due to absent ignored historical manifest/NSTDB files; those same four tests and the separate protected-source guard passed unchanged in the original workspace. Prior scientific results and failure gates were not altered. All 997 starting tracked files in the integrated worktree and the original workspace's 989 previously inventoried tracked/Phase 6B files remained byte-identical; the user-owned viewer edit was preserved.

## Next action and restrictions

Retain A as research code and review whether its coverage loss is warranted using independently adjudicated development-only same-wave examples, including missed-R, inverted/biphasic morphology and edge conditions. Revise B only under a new versioned development protocol; preserve this run and never describe its subset as independent. Do not use the 40 provisional LUDB reserved records, choose thresholds based on their outcomes, or promote either candidate to the API.

Before any independent evaluation, obtain a different eligible reference cohort whose annotation provenance and subject linkage are verified against upstream exposure; establish a separately authenticated custodian and auditable denied developer access; qualify P/T-to-QRS association and same-lead endpoint semantics with expert review; and prospectively freeze processing, matching, source identities, subject grouping, statistical plan and clinically/statistically justified coverage, error, precision and subgroup criteria. If those criteria are not approved, subsequent findings remain descriptive research. Clinical validation is a separate requirement.
