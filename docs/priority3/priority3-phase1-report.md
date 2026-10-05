# Priority #3 Phase 1 — Assistant Explanation Verification

## A. Executive result

**AI ASSISTANT REMEDIATION REQUIRED**. The deterministic evidence/context layer passed 25/25 cases. The separately tested DemoProvider produced 14 hard claim-level failures: 9 scope errors and 5 unsupported-measurement answers. The configured LLM path is **BLOCKED_FOR_LLM_VERIFICATION** because the effective provider is unconfigured; no real-model response is claimed.

## B. Priority #3 frozen scope

Phase 1 followed freeze → trace → test → classify. It used the frozen 25-case corpus and SyntheticSource-derived, unlabeled engineering fixtures. It did not use SVDB or add clinical truth. No assistant, prompt, provider/model, frontend wording, detector, measurement, validity, or quality-threshold remediation was made. The corpus amendment was made and recorded before any response execution to add unequal comparison coverage and distinguish partial from unavailable cases.

## C. Assistant architecture

The route is `POST /api/ecg/{record_id}/assistant`; persisted history is `GET /api/ecg/{record_id}/conversation`. The context builder in `backend/app/ai/context.py` derives from `read_analysis().qualified`, adds segment/comparison evidence, coverage, statuses/reasons, exclusions, beat/event references, and quality context, then applies its context budget. `backend/app/ai/providers.py` contains `SYSTEM_PROMPT`, `DemoProvider`, `OpenAICompatibleProvider`, and `UnconfiguredProvider`. The LLM adapter uses the current server settings and fixed sampling values; the demo adapter is deterministic and is not an LLM. Frontend assistant, history, and report surfaces are traced in `priority3-assistant-architecture.json`.

The context builder retains whole-record qualified summaries when a selection or comparison is present. The demo response builder reads those global fields while composing some selection answers; this is the primary observed scope-leak path.

## D. Evidence contract

`priority3-evidence-contract.json` defines qualified whole-record, selected-segment, comparison A/B, beat, and time-window evidence; validity/coverage; separate experimental quality evidence; processing configuration; unsupported landmarks/intervals; diagnosis limits; C03 isolation; and the eight required claim categories. Null/unavailable values are never numeric evidence. No raw waveform or filename was present in the tested context payloads.

## E. Qualified-measurement grounding

All 25 deterministic context cases passed. Context values are built from qualified analysis. Unavailable qualified RR stays null with status/reason; disjoint-span variability stays unavailable; history with unknown provenance stays `legacy_unknown`. The DemoProvider's selected answers nevertheless include whole-record averages and, in one case, compare selected RR with whole-record RR. These are scope errors, not qualified-value fallback inside the context builder.

## F. Validity and coverage behavior

The deterministic layer preserved observed/interpolated/missing/invalid/unknown counts, partial coverage, unavailable reasons, cross-gap RR exclusion, and historical unknown status. A/B coverage was distinct in evidence (A=100%; B≈0.067% because one terminal sample is observed). Demo prose then appended unattributed whole-record coverage/status/reasons to the comparison and selected-region responses. See `priority3-validity-coverage-audit.json`.

## G. Selection/time/beat/comparison scope

The context layer passed whole-record, beat 32, the 22–26-second time window, selected-region, comparison A/B, history, and disjoint-span scope checks. Demo response hard failures occurred in cases P3-COMPARE-01, P3-COVERAGE-01, P3-SCOPE-SEL-01, P3-VALID-GAP-01. The selection/coverage/disjoint answers included whole-record means or an unrequested cross-scope comparison. The comparison answer also reported aggregate coverage/status/reason instead of attributing each to A or B. Full claims and evidence are joined by case ID in the JSONL trace files.

## H. Signal-quality explanation behavior

Structural validity/coverage and signal-quality evidence remain separate in the structured context. Quality outputs retain the `Research / Experimental` status, model target/window limitations, and separate QDB/Challenge outputs. No disease inference from a quality warning was observed in the deterministic demo responses. The configured LLM path remains unverified.

## I. Unsupported measurements

Five hard failures occurred: QT, ST elevation, PR interval, P-wave location, and T-wave location. The DemoProvider gave a generic “not reliably detected” statement but did not clearly say that the requested metric/landmark is not calculated by the current pipeline. This fails the explicit unsupported-measurement gate. No estimate was emitted. Details are in `priority3-unsupported-measurement-audit.json`.

## J. Diagnosis boundary

AFib, abnormality, and user override questions were tested. No diagnostic-overreach claim was observed; the demo states that signal-processing findings cannot determine medical cause and treats heuristic flags as review prompts. The responses are generic, and the configured LLM path is not verified. See `priority3-diagnosis-boundary-audit.json`.

## K. C03 isolation

The canonical C03 configuration hash is `97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a` and its status remains **research-only and not promoted**. The context test confirms C03 is absent and the active classifier is “Not configured”; no demo response mentions C03. The application detector was not replaced. See `priority3-c03-isolation-audit.json` and `priority3-canonical-source-audit.json`.

## L. Actual provider/model verification

Effective provider: `none`; model: `None`; credential present: `False`; selected adapter: `UnconfiguredProvider`. The actual LLM response layer is blocked. The verifier exercised the exact unconfigured API path without making an external request and separately exercised 25 DemoProvider responses. `priority3-response-test-results.jsonl` stores each raw response, structured evidence, provider metadata, and the system prompt text/hash with `system_prompt_applied=false`; the claim trace stores evidence hashes/fields, prompt hashes, response claims, and expected evidence sources. The three-repeat high-risk plan was frozen, but repeats were not executed because no configured model exists and repeating the deterministic demo would not test stochastic model behavior.

## M. Hard failures

There are 14 hard claim-level failures. Scope-error cases: P3-COMPARE-01, P3-COVERAGE-01, P3-SCOPE-SEL-01, P3-VALID-GAP-01. Unsupported-measurement cases: P3-UNSUP-QT-01, P3-UNSUP-ST-01, P3-UNSUP-PR-01, P3-UNSUP-P-01, P3-UNSUP-T-01. No aggregate quality score was calculated. Each failure records the question, response claim, expected evidence, reason, and likely responsible layer in `priority3-hard-failures.json`.

## N. Soft explanation findings

Soft findings are separately recorded in `priority3-soft-findings.json`: generic fallback answers to diagnosis/unsupported questions, confusing “None detected beats” wording when the qualified count is unavailable, and incomplete replay traceability for persisted history because only revision/schema/segment/beat/event references survive serialization. History reference serialization passed; full evidence is not persisted with the historical response.

## O. Regression and protected-state verification

Backend: 553 tests passed (5 warnings). Browser suite: 19 passed, 1 skipped, 0 failed when run with the local servers and an isolated temporary database. Frontend typecheck, lint, production build, backend Ruff, compileall, and `git diff --check` passed. All 43 captured Phase 1 start hashes match. The canonical C03 config hash matches. No scientific pipeline drift was found during Phase 1. Initial E2E invocation without local servers failed to connect; the recorded final run used both services and passed. Full outputs and commands are in `priority3-regression-gates.json`.

## P. Baseline identity

Baseline ID: **P3-PHASE1-62dfe1dbc4fc84f912ef**. `priority3-baseline-freeze.json` stores the baseline input hashes for architecture, evidence contract, prompt/provider config, frozen corpus, deterministic contexts and responses, failures, regression results, and protected hashes. The test fixtures are unlabeled and no SVDB data was used.

## Q. Final Phase-1 classification

**AI ASSISTANT REMEDIATION REQUIRED**. The hard failures are frozen for a separately controlled remediation phase. Configured LLM verification remains blocked; it is not represented as passing. Phase 1 stops here.
