# Priority #3 — Final Offline Assistant Improvements

## A. Executive result

**OFFLINE_ASSISTANT_IMPROVEMENTS PARTIALLY QUALIFIED**

The deterministic wording corrections and offline provenance improvements passed their required checks. Exact historical evidence replay remains incomplete because the saved record contains a context fingerprint and bounded provenance, not the evidence snapshot.

Priority #3 remains **NOT FULLY AI VERIFIED — REAL LLM VERIFICATION DEFERRED**.

## B. Starting identity

- Git HEAD: 358fa4ab68b114854257618ef323c92530f268fc on master.
- Starting freeze: P3-OFFLINE-START-20261103T001129Z.
- Phase 1 baseline: P3-PHASE1-62dfe1dbc4fc84f912ef.
- Phase 2: DETERMINISTIC_ASSISTANT_REMEDIATION QUALIFIED.
- Phase 3B: P3-PHASE3B-20260930T065056Z — GPT6_LUNA_ADAPTER_COMPATIBILITY QUALIFIED.
- Latest stored Phase 3A freeze: P3-PHASE3A-AUTH-RETRY2-FINAL-20261102T232105Z — LLM_AUTHENTICATION_FAILED.
- Frozen corpus SHA-256: 65d6ca0c615ff10500228dcac65ca8826183a381e63ca1a7bc64883ccbc6836a.
- The starting freeze recorded 36 pre-existing untracked evidence entries; earlier evidence packages were preserved.

## C. Confirmed issues

1. The deterministic fallback returned general facts to diagnosis and evidence-override questions because no prompt-specific boundary branch ran before generic response construction.
2. A nullable qualified segment beat count was interpolated directly, resulting in wording such as “None detected beats”; formatting did not consult measurement status or validity provenance.
3. Conversation persistence removed the evidence context but did not attach a fingerprint/provenance record, and frontend history assumed every saved entry used the current shape.

## D. Changes made

Production changes are limited to deterministic response wording and optional provenance serialization in backend/app/ai/providers.py, backend/app/main.py, and backend/app/models.py. Frontend history surfaces now display provenance and label legacy entries unknown. No provider runtime, ECG science, detector, C03, database migration, or SYSTEM_PROMPT change occurred.

A narrow exemption was added to the older Priority 2R source guard for these explicitly authorized assistant/history paths. The new independent start-to-final source audit covers those paths; the scientific-source checks remain active and pass.

## E. Beat-count correction

Positive counts remain numeric and scoped. Qualified zero is described as no qualified beats detected in the analyzed data. Null/unavailable counts say unavailable and retain supplied reasons. Partial counts are labeled partial and limited to qualified analyzed data. Unknown legacy provenance does not produce a numeric claim.

## F. Fallback improvements

QT/QTc, ST elevation/depression, PR, and P/Q/S/T landmarks retain direct “not calculated by the current pipeline” responses. AFib, disease, normal/abnormal, and override prompts lead with a direct diagnostic boundary. The raw-value override preserves selected-region status and reason codes. Scope and diagnosis checks pass.

## G. Historical traceability

New responses persist revision/schema, scope, canonical context SHA-256, bounded coverage/status/reasons, provider/adapter/model and prompt hash where applicable, and timestamp. Full context, waveform arrays, and credentials are not stored. The fingerprint alone cannot replay the evidence; exact reconstruction needs the saved analysis revision and matching context-builder version. Legacy entries remain readable and are not assigned invented provenance.

## H. Deterministic replay

- 25/25 frozen contexts passed.
- 25 DemoProvider responses executed.
- 19/19 frozen response acceptance checks passed.
- 14 original Phase 1 hard findings remain resolved; there are zero response hard failures.
- C03 appears in demo responses: False.
- External LLM requests during this offline task: 0.

## I. Regression gates

Full backend: 581 passed, 5 warnings. Browser/E2E: 21 passed using local services and isolated temporary SQLite. Typecheck, lint, production build, Ruff, compileall, and git diff check passed.

## J. Protected scientific state

Corpus 65d6ca0c615ff10500228dcac65ca8826183a381e63ca1a7bc64883ccbc6836a; system prompt 5b5ff2a74b29081fe24ee32c874738b1e6dd03d672b6286e4ae79bdb911f02ac; C03 canonical configuration 97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a. C03 remains research-only and not promoted. Scientific sources and previous qualification artifacts match the starting freeze. The Phase 3B GPT-6 Luna adapter method and request contract remain unchanged.

## K. External request count

**0** for this offline task. The latest provider completion evidence captured before this task was HTTP 429 insufficient_quota / credit_balance_exhausted (request ID req_b689f4e2c6ba4649b2d7ea7375f6ad5d); it was not retried. The latest stored Phase 3A freeze remains historical evidence and is not reclassified here.

## L. Remaining limitations

- P3-SOFT-03 is partially resolved: provenance improves traceability, but full historical evidence replay remains unavailable from the persisted response alone.
- Real GPT-6 Luna Phase 3 stochastic verification remains pending. This work does not establish API-key validity, provider connectivity, or scientific model qualification.

## M. Final freeze

P3-OFFLINE-FINAL-20261103T004308Z

## N. Next allowed action

Continue an independent development priority such as separately validated waveform delineation, while keeping real GPT-6 Luna verification as a pending gate. Do not treat this offline result as Priority #3 completion.
