# Priority #4R — Failure Analysis and Engineering Closure

Date: 2026-11-03  
Scientific classification: **PARTIALLY QUALIFIED**  
Engineering decision: **PRIORITY_4R_ENGINEERING_CLOSED**

## A. Executive summary

I reconstructed the frozen QT Database comparison and its failed record-cluster gates, inspected the three frozen delineation methods and record-level errors, selected an experimental default, made a narrow processing-work optimization that preserves the selected method's output, and verified the API, UI, validity tests, and repository integrity.

The selected UI/API method is Method B, `dwt_cwt_onset`: NeuroKit2 DWT landmarks with the guarded CWT QRS-onset candidate and DWT fallback. Method A (DWT-only) and Method C (DWT plus bounded prominence candidates) remain available for offline research comparisons. Method C is not the default because its higher coverage came with confirmed extreme cross-beat landmark errors and unresolved record-cluster non-degradation gates. Method B is a conservative experimental selection, not a claim of clinical validity or proof that it meets a non-degradation gate.

The final qualification remains partial. Three interval p95 gates and nine landmark gates failed the frozen non-degradation criterion. The existing frozen results remain the sole independent accuracy evidence; I did not re-run the 77 observed records for accuracy, retune against them, alter thresholds, or change the statistical method. A same-region runtime benchmark and bounded regression checks were performed.

Primary evidence: [frozen protocol](../final-qualification/pre-evaluation-protocol-2026-11-03.md), [frozen comparison](../final-qualification/independent-comparison-2026-11-03.json), [frozen gate results](../final-qualification/independent-gate-evaluation-2026-11-03.json), [record-level diagnostics](comparison-diagnostics-2026-11-03.json), and [comparable closure benchmark](all-methods-closure-benchmark-2026-11-03.json).

## B. Failed qualification gate analysis

The comparison direction below is final Method C minus reference Method B. Negative timing-error differences favor C; positive differences disfavor C. Every confidence interval is a 95% record-cluster interval from the frozen 10,000-replicate procedure (seed `20261103`). The timing gate required the interval's upper bound to be at or below zero. An interval extending above zero fails to establish non-degradation; a point estimate alone does not establish the gate. The gate results are conditional on each method producing the relevant endpoint. `Eligible` gives the annotation denominator and all eligible record clusters; the following column gives qualified beats for B and C, respectively.

| Failed metric / endpoint | C−B point difference; 95% CI (ms) | Eligible records / beats; B → C qualified beats | Point direction and failure interpretation | Records with largest positive conditional error deltas |
|---|---:|---:|---|---|
| PR interval p95 | −24 [−48, +28] | 72 / 2,393; 1,908 → 2,350 | Favors C; uncertainty about non-degradation, not observed aggregate p95 degradation | `sele0107` +128.6, `sel873` +85.2, `sel104` +74.6 |
| QRS duration p95 | −4 [−44, +24] | 77 / 2,759; 2,387 → 2,728 | Favors C; uncertainty | `sele0704` +114.2, `sel39` +60.4, `sele0112` +54.2 |
| P-wave duration p95 | +4 [−12, +48] | 72 / 2,393; 1,954 → 2,350 | Disfavors C; point-estimate regression and uncertainty | `sel231` +395.6, `sele0112` +211.2, `sele0114` +131.8 |
| QRS offset median | 0 [0, +4] | 77 / 2,759; 2,447 → 2,728 | Equal point estimate; uncertainty | `sele0704` +72.0, `sel104` +8.0, `sele0112` +8.0 |
| T onset median | −12 [−24, +4] | 33 / 987; 856 → 981 | Favors C; uncertainty | `sel14172` +198, `sel104` +62, `sel301` +62 |
| T peak median | 0 [0, +4] | 75 / 2,678; 2,218 → 2,609 | Equal point estimate; uncertainty | `sel14172` +260, `sel301` +78, `sel104` +38 |
| P onset p95 | −8 [−16, +4] | 72 / 2,393; 1,954 → 2,350 | Favors C; uncertainty | `sele0107` +83.0, `sel104` +70.4, `sel39` +18.0 |
| P peak p95 | −8 [−28, +7.205] | 72 / 2,393; 1,954 → 2,350 | Favors C; uncertainty | `sele0107` +86.4, `sel104` +39.2, `sel873` +19.2 |
| P offset p95 | −36 [−84, +4] | 72 / 2,393; 1,954 → 2,350 | Favors C; uncertainty | `sel114` +73.4, `sele0107` +73.2, `sele0203` +44.6 |
| QRS offset p95 | +4 [−4, +24] | 77 / 2,759; 2,447 → 2,728 | Disfavors C; point-estimate regression and uncertainty | `sele0704` +70.2, `sele0112` +17.2, `sel45` +9.6 |
| T onset p95 | +12 [−44.215, +128.805] | 33 / 987; 856 → 981 | Disfavors C; point-estimate regression and substantial uncertainty | `sel104` +1,999.2, `sel14172` +150.2, `sel41` +122.6 |
| T peak p95 | −32 [−68.01, +24] | 75 / 2,678; 2,218 → 2,609 | Favors C; uncertainty | `sel104` +1,021.2, `sel14172` +212, `sel41` +130 |

For PR/QRS/P-wave duration, the method-specific qualified beat counts differ, so the full-set timing-error summaries have different denominators. The record contributions above are record-conditional error differences in the frozen evaluation, not evidence that every beat in those records regressed. Full values, eligible annotation counts, and all records are preserved in the diagnostics JSON. No confidence interval crossing zero is described as equivalence.

## C. Algorithm comparison

### Frozen accuracy and coverage

All entries are coverage percentage; median / p95 absolute timing error in milliseconds. Counts and record coverage are in the diagnostics JSON. Different waveforms have different eligible annotation denominators.

| Output | A: DWT only | B: guarded DWT/CWT onset | C: DWT/prominence final |
|---|---:|---:|---:|
| P onset | 79.19%; 28 / 104 | 81.65%; 24 / 100 | 98.20%; 20 / 92 |
| P peak | 79.19%; 8 / 104 | 81.65%; 8 / 104 | 98.20%; 8 / 96 |
| P offset | 79.19%; 24 / 125.2 | 81.65%; 24 / 124 | 98.20%; 12 / 88 |
| QRS onset | 94.35%; 24 / 120 | 96.59%; 32 / 112 | 98.88%; 12 / 64 |
| QRS offset | 88.69%; 12 / 88 | 88.69%; 12 / 88 | 98.88%; 12 / 92 |
| T onset | 86.73%; 64 / 176 | 86.73%; 64 / 176 | 99.39%; 52 / 188 |
| T peak | 82.82%; 8 / 160 | 82.82%; 8 / 160 | 97.42%; 8 / 128 |
| T offset | 82.82%; 24 / 236.6 | 82.82%; 24 / 236.6 | 97.42%; 20 / 112 |
| PR interval | 75.55%; 40 / 132 | 79.73%; 48 / 132 | 98.20%; 28 / 108 |
| QRS duration | 84.89%; 32 / 140 | 86.52%; 40 / 124 | 98.88%; 20 / 120 |
| QT interval | 79.57%; 40 / 216 | 80.92%; 44 / 212 | 97.42%; 28 / 130.4 |
| P-wave duration | 79.19%; 48 / 104 | 81.65%; 48 / 104 | 98.20%; 32 / 108 |

The final method's coverage gates passed, but its non-degradation gates did not. On the B/C common-qualified subset, C has lower median errors for PR (32 vs 48 ms), QRS duration (20 vs 40 ms), and QT (24 vs 44 ms). For P duration C's common-subset median improves (36 vs 48 ms) while its common-subset p95 is 116 vs 104 ms. Newly qualified C-only PR measurements have median/p95 error 20/72 ms (476 beats); QRS duration 32/136 (341); QT 44/187.6 (442); P duration 18/76 (430). B-only measurements include 34 PR beats (28/99.2 ms) and 34 P-duration beats (58/115 ms); there are no B-only QRS-duration or QT measurements. These conditional, descriptive subsets do not replace the frozen gates or make coverage synonymous with accuracy.

Against A, B's coverage rises by 4.18 percentage points for PR, 1.63 for QRS duration, 1.34 for QT, and 2.47 for P duration. The frozen record-cluster results do not establish broad timing superiority: QRS-duration p95 difference A−B is +16 ms, CI [+4,+20]; PR p95 is 0 [−8,+12]; QT p95 +4 [−8,+24]; P-duration p95 0 [0,+4]. A remains a useful simpler baseline; B was selected because it is the already-implemented, narrowly guarded QRS-onset refinement and has modest interval coverage gains over A. Neither is clinically or non-degradation qualified.

For clarity on A/B uncertainty, the preserved paired record-cluster comparison reports DWT minus hybrid below. For coverage, negative favors B; for absolute error, negative favors A. These are the existing comparisons, not new runs.

| Interval | Coverage difference, pp [95% CI] | Median error difference, ms [95% CI] | p95 error difference, ms [95% CI] |
|---|---:|---:|---:|
| PR | −4.18 [−9.80, +0.62] | −8 [−12, 0] | 0 [−8, +12] |
| QRS duration | −1.63 [−3.07, −0.54] | −8 [−20, +4] | +16 [+4, +20] |
| QT | −1.34 [−2.65, −0.40] | −4 [−12, +4] | +4 [−8, +24] |
| P-wave duration | −2.47 [−7.66, +1.78] | 0 [−4, +4] | 0 [0, +4] |

Thus B improves qualified coverage for QRS duration and QT with these paired intervals, while its QRS-duration p95 timing error is 16 ms better than A at the point estimate and the interval excludes zero; the PR and P-duration differences remain uncertain. This is evidence for a limited experimental refinement, not a blanket method ranking. The frozen final C/B gates remain separate and do not qualify B merely by using it as comparator.

### Evidence identity, validity, and resource use

- **A** is the original Priority #4 NeuroKit2 0.3.0 DWT method. Frozen source SHA-256: `f466fb93e7a8ff72b296a606c18abc9108ce1acf6452aaa649f792d4c28cd83c`.
- **B** is the frozen Priority #4R DWT/CWT QRS-onset hybrid. Frozen source SHA-256: `cfce6958829e7100f6b28c23152707f123754c2f6ebecca4c920b2d6167148d2`.
- **C** is the frozen DWT plus bounded prominence replacement method. It uses production R-peak inputs and the same validity/order guards. Its pre-evaluation delineation module SHA-256 is `294b3e36f8b236f2df4914989d6380ff7e0f2f704baf59befe210cb9293cdafb`, recorded in the final-code freeze. Method B and C are selectable variants in the same delineation module; candidate-specific code is pinned in that freeze. The current module SHA after this closure's helper optimization and route documentation is `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f`.

The frozen 77-record reference has one sampling rate, 250 Hz, nine labels, 77 channels and 23,249 selected q1c annotations. C has higher aggregate coverage and generally lower aggregate medians; it also produced the most extreme record-tail errors. For example, on `sel104` beat 59, B produced T landmarks near the reference, while C returned T onset/peak/offset 170662/170687/170712 against 170121/170154/170192, yielding a QT interval of 2,608 ms against 528 ms. The production R detector had missed an intervening beat in this region, leaving C's broad candidate search able to select a later cycle. An example QRS regression on `sele0704` beat 5 has reference duration 172 ms, B 144 ms, and C 20 ms: C selected onset 151254 and offset 151259, with offset 92 ms early and onset 60 ms late. This pattern is consistent with candidate selection/boundary behavior, not a sample-grid conversion change.

The same-record cold-cache benchmark used `sel308`, ECG1, 250 Hz, a 196.68-second region, seven runs per method and rotated fixed ordering. Current medians / nearest-rank p95 latency: A 4.187 / 7.125 s; B 4.264 / 4.554 s; C 4.573 / 4.938 s. Peak working-set medians / p95: A 321.8 / 349.0 MB; B 322.7 / 332.0 MB; C 319.7 / 330.8 MB. This is a single-region benchmark, not a service-wide performance claim. The prior B 12.42-second result called full `ecg_delineate(method="cwt")`; that ran unused CWT P/T work. Current B calls the same pinned NeuroKit2 CWT boundary helper for QRS onset only, and regression tests compare it exactly to public CWT QRS onset at 250 and 500 Hz. This keeps B's QRS-onset/fallback behavior while removing unrelated CWT output computation. No accuracy result was re-estimated on the 77 records after this processing-only change.

## D. Regression root causes and disposition

Confirmed by frozen method outputs and record examples:

1. **Candidate selection and ambiguous morphology:** prominence candidates can land on a later beat or a distant same-record cycle and still satisfy basic in-span and ordering checks. The `sel104` T/QT case demonstrates a severe example. This is specific to C's broad replacement candidates; B keeps DWT P/T boundaries.
2. **Local endpoint interaction:** interval error can worsen even when one endpoint moves closer. On `sel231` beat 12, both methods have an early P onset; C's offset is nearer the reference, but the resulting P duration error is 696 ms versus B's 276 ms. This is not repaired by ordering alone.
3. **Morphology-driven C QRS boundary regression:** `sele0704` shows onset and offset candidates selected too close together, shrinking QRS duration from B's 144 ms to C's 20 ms against 172 ms annotated. Record-level p95 contributors also include `sel39`, `sele0112`, and `sel15814`.
4. **Shared limitations:** both B and C can have large errors from unstable/ambiguous boundaries. For instance `sele0107` beat 6 PR is 132 ms reference, B 140 ms, and C 444 ms. P onset was already early in B; C's moved P onset and later QRS onset compound the interval error. This is not wholly a new C limitation.
5. **Existing R detector limitations:** all comparisons reuse the same production R peaks and pairing. Missed beats can leave broader context for candidate search, as in `sel104`. No R detector was replaced or tuned.

The 77-record dataset had no excluded signal samples in the evaluation regions, so the independent accuracy evidence cannot test gap-crossing rejection. No regression points to timestamp mapping, selected-lead mapping, or sampling-rate conversion as the observed cause. Synthetic validity and coordinate tests cover these contracts. References/record labels were used only in offline evaluation and diagnostics, never as runtime inputs.

Disposition: retain C offline only; do not add record-specific filters, change candidate limits, or tune against the observed 77. No confirmed production-coordinate or validity defect was found. The only source correction was the processing-neutral CWT helper reuse described above; its same-rate output equivalence test is the regression safeguard.

## E. Implementation changes

| File | Change |
|---|---|
| `backend/app/main.py` | Route experimental API output to `dwt_cwt_onset` so the production-facing experimental selection is explicit. |
| `backend/app/processing/delineation.py` | Reuse the pinned CWT QRS-onset helper; skip unconsumed CWT P/T results; clarify that the route selects B and other variants remain offline comparisons. Landmark method behavior is otherwise unchanged. |
| `backend/tests/test_delineation.py` | Test helper/public CWT onset equality at 250 and 500 Hz and preserve method comparison coverage. |
| `backend/tests/test_delineation_api.py` | Assert the selected API method is B. |
| `backend/tests/test_priority2r_phase3.py` | Update the expected viewer source identity for the intentional experimental overlay label change. Production R-peak source and behavior are untouched. |
| `frontend/components/ecg/ecg-viewer.tsx` | Label the method “Experimental DWT/CWT”; describe DWT landmarks with guarded CWT QRS-onset refinement. |
| `frontend/tests/delineation.spec.ts` | Match the selected method label and assert it is visible. |
| `docs/priority4r/closure/` | Add this report, full posthoc comparison diagnostics, and two closure benchmark JSON files. Earlier evidence packages were not edited. |

The previously implemented `frontend/components/ecg/delineation-panel.tsx` and `frontend/types/delineation.ts` provide the experimental measurement panel and schema; they were present in the starting worktree and are retained. The viewer already had an experimental overlay switch, landmark positions, qualified interval panel, and explanations for unavailable results. This closure updates the displayed method identity/help text; it does not add waveform arrays or a second processing path. The additive analysis response and saved-analysis compatibility are covered by API/fixture checks. No assistant prompt, provider, or response path consumes these measurements.

## F. Performance and safety

The selected method uses the same selected lead, region, sample grid/rate provenance, existing R peaks, filtering output, validity qualification, and excluded-sample/gap guards as the established delineation path. Unavailable endpoints remain unavailable, and derived intervals require qualified endpoints in the same valid region. Priority #1 validity sources were hash-checked against the starting freeze. Existing waveform/RR outputs were not changed.

The processing-only optimization lowers B's measured latency relative to the old full-CWT call, from the preserved historical median 12.42 s to about 4.26 s in the current seven-run same-region benchmark. Because runtime conditions and memory baselines vary, this is a local benchmark observation only. Current B memory is close to A/C; no material memory reduction is claimed.

## G. Verification and source integrity

Results:

- Backend focused suite: **76 passed, 4 warnings** across `test_delineation.py`, `test_delineation_api.py`, `test_measurement_validity.py`, and `test_priority2r_phase3.py`.
- Frontend typecheck: **passed**.
- Frontend lint: **passed**.
- Delineation UI Playwright test: **1 passed**.
- `uv lock --check`: **passed**; frontend npm lockfile SHA-256 remained `C7B83EC34044A9688E8C9177B33579CB42F2194802CED879DA02566262858102`.
- `git diff --check`: **passed** (Git emitted line-ending conversion notices for pre-existing modified Windows worktree files only).
- Helper/public CWT QRS-onset equivalence: regression test passed at 250 and 500 Hz. Synthetic fixtures also cover landmarks, alignment/order, missing endpoints, interval calculations and invalid-region handling.
- Source integrity: P1 `validity.py`, `qualified.py`, and `pipeline.py`, plus production R candidate source `priority2r/candidates.py`, match the hashes in the Priority #4R start freeze. The 34-source pre-evaluation freeze and all 18 earlier P4/P4R evidence hashes remain preserved. All 315 `.hea`, `.dat`, and `.q1c` files for the 105-record QTDB research copy matched the published dataset manifest; no frozen output or threshold was modified.
- C03 remains **RESEARCH-ONLY, NOT PROMOTED**. No assistant delineation reference exists in the source; provider/assistant output remains isolated and grounded in established outputs. No paid external API calls were made.

No new 77-record accuracy run was performed. Synthetic tests verify engineering behavior, not independent accuracy.

## H. Git and evidence state

- Starting and final HEAD for this closure: `358fa4ab68b114854257618ef323c92530f268fc`; branch `master`.
- Starting worktree: 112 status entries, no staged files. Final worktree: 116 entries with `--untracked-files=all`, 15 modified tracked files and 101 untracked files, no staged files. No commit was made, and no history/worktree cleanup was performed.
- The 112 starting entries comprise 15 modified tracked files and 97 untracked files. The untracked files divide into 49 Priority #3 artifacts and 48 Priority #4/#4R code/evidence. The tracked edits include P3 provider/assistant files, P4/P4R shared `main.py` and viewer, P4R tests and lock/config/model updates, plus the pre-existing `backend/research/priority2r_phase3/common.py` change. The full starting inventory is preserved in `final-repository-audit-2026-11-03.json`.
- No `.env`, credential, or token files appeared in the dirty inventory; nothing is staged. The original frozen reports, outputs, source hashes, and QTDB copy remain intact. The comparison diagnostics and current benchmark are new, separately named closure artifacts.
- Commit was intentionally deferred because the worktree mixes Priority #3, #4, #4R, Priority #2 research, shared files, and a prior unrelated change. The exact selective staging plan is: (1) Priority #4R route/method hunks in `backend/app/main.py`, `backend/app/processing/delineation.py`, `backend/tests/test_delineation.py`, `backend/tests/test_delineation_api.py`, and `frontend/tests/delineation.spec.ts`; (2) the viewer experimental method label/help hunk in `frontend/components/ecg/ecg-viewer.tsx`; (3) only the authorized expected viewer-hash hunk in `backend/tests/test_priority2r_phase3.py`; (4) this report and the three closure JSON artifacts. The delineation and tests are untracked files containing earlier work as well as this closure's changes, so their content needs review as a whole before staging. Do not stage the repository wholesale. This leaves the existing unrelated/shared edits untouched.

## I. Final decision and limitations

**Scientific classification: PARTIALLY QUALIFIED**

**Engineering closure: PRIORITY_4R_ENGINEERING_CLOSED**

Engineering is closed because the failed gates are reconstructed from preserved frozen results, Method B is an explicit and conservative experimental default, the discovered C candidate-selection risks are dispositioned without tuning on the observed set, the only processing change has direct equivalence coverage, focused regressions pass, protections and prior evidence remain intact, and the mixed repository state is documented without unsafe staging. Engineering completion does not satisfy the frozen scientific non-degradation gates and does not upgrade scientific qualification.

Remaining limitations: Method B has nonzero missing landmarks and substantial tail timing errors; its non-degradation versus DWT and clinical accuracy are unestablished. Independent accuracy evidence is limited to 250 Hz and selected q1c beats in 77 QTDB records; the set is now observed and is not a future untouched validation set. The 77 accuracy regions did not exercise excluded-gap cases. No independent multi-rate or multi-lead-count benchmark has been run. Method C remains offline research code because of unresolved candidate/boundary errors. Existing R-peak limitations remain. The UI labels delineation experimental and does not expose it as clinically validated. The assistant remains unconnected to PR/QRS/QT/PQRST measurements. No QTc, ST interpretation, diagnosis, or arrhythmia classification was added.
