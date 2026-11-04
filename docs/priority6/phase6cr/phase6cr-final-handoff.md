# Phase 6C-R final handoff

**PHASE_6CR_COMPLETE_WITH_LIMITATIONS**

**Independent scientific evaluation: BLOCKED**

Research-only source-grid QRS and P/T peak relocation candidates, a missed-R uncertainty diagnostic, synthetic safety tests and a pre-frozen 12-record × three-lead exploratory comparison are complete. The selected production `dwt_cwt_onset` method, production detector, validity, formulas, frontend, assistant and prior evidence remain unchanged. No independent or clinical measurement qualification is claimed.

| Candidate | Decision | Evidence and limitation |
|---|---|---|
| QRS slope-envelope v1 | **REVISE** | In 330 structurally eligible development references, offset median/p95 improved 10/54 to 8/32 ms at 321/330 coverage; onset median worsened 10 to 16 ms and lead-I onset p95 30 to 56.6 ms. The candidate requires strict real-input handling and full-beat ordering checks before integration. |
| QRS real-input wrapper v2 | **REVISE** | Separate synthetic-only revision rejects complex and other unsupported inputs. It preserves v1's localization and full-beat ordering limitations and has not received a development comparison. |
| P/T detrended extremum v1 | **REVISE** | Relocated 265 P and 261 T peaks in the development run, with reduced availability. P/T accuracy is not evaluable; a synthetic close competing-peak counterexample was discovered after the freeze. |
| P/T close-competition v2 | **RETAIN_FOR_FURTHER_RESEARCH** | Separate synthetic revision addresses the discovered counterexample without rewriting v1. It has not been run on development records and may retain a baseline for valid ripple; no accuracy or coverage claim is supported. |
| Intervening-slope diagnostic v1 | **REVISE** | Detects the constructed steep missed-R scenario and an extra detected R, but valid steep T waves may flag and low-slope missed beats may escape. It produces uncertainty, not a beat or diagnosis. |

See [comparison](development-comparison-report.md) for denominators, paired results and lead-specific regressions, [P/T](pt-refinement-report.md) for the v1 counterexample and v2 revision, and [verification](phase6cr-verification-report.md) for test counts, identities and environment limitations. LUDB remains `DEVELOPMENT_OR_DESCRIPTIVE_ONLY`; its reserved partition was not accessed. P/T-to-QRS same-beat references, subject independence, dataset exposure, independent custody and prospectively approved clinical/statistical criteria remain unresolved.

Next, extend the separately versioned QRS wrapper with full-beat safety contracts, isolate evaluator failures and preserve detailed guard reasons. Prospectively freeze a new development-only comparison of P/T v2 and revised QRS on allowlisted records, including clinician-adjudicated wave identity and the close-peak/missed-R counterexamples. Before any sealed accuracy evaluation, establish an independently eligible reference cohort with subject linkage and rights verified, separate authenticated custodian and denied developer access, qualified annotation semantics, and independent clinical/statistical approval of prospective acceptance criteria. No promotion, reserved-LUDB scoring, clinical interpretation or QTc is authorized by this handoff.
