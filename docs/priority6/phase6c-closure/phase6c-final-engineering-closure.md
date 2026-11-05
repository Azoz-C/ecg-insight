# Priority 6C final engineering closure

## Executive conclusion

**PHASE_6C_ENGINEERING_CLOSED_WITH_LIMITATIONS**

**Independent scientific evaluation: BLOCKED**
**Research candidate promotion: NOT_AUTHORIZED**

The original Phase 6C, Phase 6C-R and follow-up engineering objectives are complete: research-only QRS/P/T relocation candidates exist, structural safety and missed-R counterexamples are documented, multi-lead exposed-development comparisons are frozen, evaluator isolation is implemented, and the source/result history is reproducible against its recorded freezes. Material localization, association, reference, independence and custody limitations remain. They prevent scientific promotion but do not block engineering-stage closure.

## Completed objectives

- Reconciled the actual follow-up HEAD and based this branch on c6a49f93e266f566db6f9bba52e898226f4730af.
- Reconciled pooled and lead-stratified QRS metrics against the v2 machine-readable aggregate.
- Preserved original Phase 6C, Phase 6C-R v1 and follow-up v2 freezes, results and reports separately.
- Audited full-beat QRS safety and evaluator failure isolation.
- Consolidated historical and current candidate decisions without rewriting prior reports.
- Verified all 88 recorded source/configuration hashes across the three freezes.
- Ran 224 focused tests, Ruff, and the offline dependency-lock check.
- Prepared a Phase 6D scientific-readiness handoff. Phase 6D implementation has not started.

## Candidate dispositions

| Candidate | Closure disposition |
|---|---|
| rr_midpoint_guard_v1 | RETAIN_FOR_FURTHER_RESEARCH as a structural guard; missed-R counterexample remains. |
| qrs_disagreement_guard_v1 | REVISE; abstains without relocating and reduces coverage. |
| Selective abstention/audit | RETAIN_FOR_FURTHER_RESEARCH as an uncalibrated engineering mechanism. |
| QRS slope-envelope v1 and input wrapper v2 | REVISE; preserve mixed v1 errors and incomplete historical contracts. |
| qrs_fullbeat_slope_v1 | RETAIN_FOR_FURTHER_RESEARCH; pooled changes with lead-I regression and provisional references. |
| pt_detrended_extremum_v1 | REVISE; known close-competitor counterexample. |
| pt_detrended_extremum_close_competition_v2 | RETAIN_FOR_FURTHER_RESEARCH; fixes a defined synthetic case but does not improve availability or establish accuracy. |
| intervening_slope_diagnostic_v1 | REVISE; detects some constructed cases but false flags and missed low-slope cases remain. |
| T-latency expression probe | NOT_EVALUABLE as an ECG accuracy candidate. |

No candidate is promoted or connected to the production API.

## Confirmed development findings

The latest 12-record × 3-lead comparison had 330 eligible structural QRS groups and 327 one-to-one R matches. Against these provisional references, pooled onset median/p95 was 10/45.9→10/38 ms, offset 10/54→8/46 ms, and QRS duration 22/58→20/52 ms. Baseline onset coverage was 322/330 and candidate coverage 321/330. Lead-I duration median error regressed 12→16 ms; lead-I onset p95 increased 30→32.8 ms. These are descriptive event-level results with no inferential or clinical qualification.

P/T candidates actively relocate peaks, but no clinician-adjudicated same-beat P/T references exist. P/T landmark accuracy and PR/QT/P-duration error remain NOT_EVALUABLE. P/T v2 availability matches v1 (311 P/299 T) and it relocates fewer peaks (258 P/243 T versus 265/261); this is not an accuracy improvement.

Midpoint, span, observed-support and full-beat order checks detect some structural conflicts, preserve detected R anchors, and retain guarded baseline or abstain with reasons. They cannot prove physiological identity. A missed R can shift cycle ownership; the synthetic wrong-cycle case still passes a midpoint guard. A high-slope event is a diagnostic suspicion, not an R peak.

## Remaining scientific limitations

- LUDB is DEVELOPMENT_OR_DESCRIPTIVE_ONLY for this NeuroKit2 pipeline due to upstream use; its provisional reserved partition is not an untouched test.
- All 105 QTDB records used in Priority 4R are exposed.
- P/T-to-QRS same-beat references lack qualified expert adjudication; PR, QT and P-duration error remain not evaluable.
- Real-world subject linkage and independence for a future dataset have not been established.
- Independent custodian identity, OS-enforced developer denial, auditable sealed execution and test retirement remain unresolved.
- No clinical/statistical acceptance thresholds, sample-size justification or precision requirements have been approved.
- No independent measurement evaluation or clinical validation is claimed.

## Phase 6D handoff

Begin with scientific reference qualification, not another algorithm iteration. Investigate the conditional ISP ECG delineation dataset v2 recommendation, qualify its release, provenance, rights, subjects, sampling and annotations, obtain expert review of same-beat P/T relationships, establish separately authenticated custody with tested developer denial, and approve prospective clinical/statistical criteria before any sealed scoring. See [Phase 6D handoff](phase6d-handoff.md).

## Git delivery

Branch: **codex/priority6-phase6c-closure**. Starting commit: **c6a49f93e266f566db6f9bba52e898226f4730af**. The exact closure commit is the branch HEAD recorded by Git and in the final execution handoff. The branch is local; no push or merge is authorized.
