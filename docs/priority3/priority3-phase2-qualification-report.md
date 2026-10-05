# Priority #3 Phase 2 — Controlled Assistant Remediation

## A. Executive result

**DETERMINISTIC_ASSISTANT_REMEDIATION QUALIFIED**  
Configured LLM verification: **BLOCKED_FOR_LLM_VERIFICATION**.

## B. Starting baseline

Phase 1 baseline: `P3-PHASE1-62dfe1dbc4fc84f912ef`. Starting Git identity: `a35f2f7ed102bf5d90efcbab28d18cbc5d98b3db` on `master`. The starting worktree was already dirty; its status is preserved in the starting freeze.

## C. Root cause confirmed

The deterministic response branch for selected segments pulled whole-record HR/RR into region answers and compared selected RR with whole-record RR by default. Comparison responses did not independently label each side's coverage and measurement status. Requests for unsupported intervals and landmarks fell through to unrelated general explanation and did not say that the current pipeline does not calculate them.

## D. Changes made

- Production: only `backend/app/ai/providers.py` changed during Phase 2. It adds unsupported-request handling, keeps selected and whole-record facts separate unless the user requests a cross-scope comparison, and labels A/B evidence independently.
- Tests: `backend/tests/test_provider.py` adds focused regressions. `backend/tests/test_priority2r_phase3.py` excludes only the two Phase 2-authorized files from its older immutable-source loop; every other frozen source check remains active.
- Research and evidence: the separate Phase 2 replay harness and JSON evidence package preserve all Phase 1 artifacts.

## E. Frozen replay result

The exact frozen corpus hash `65d6ca0c615ff10500228dcac65ca8826183a381e63ca1a7bc64883ccbc6836a` was replayed: 25 context cases passed, 25 DemoProvider responses were produced, 19 targeted response acceptance checks passed, and zero hard claim-level failures remain. All 14 original hard findings (9 scope and 5 unsupported-measurement claims) are resolved in the deterministic replay.

## F. Scope verification

Selected-region and gap answers remain in the requested scope. Time-window and beat responses retain their requested scope. A/B coverage, status, and reasons remain separately attributed. Explicit selected-region versus whole-record requests include both scopes with labels. The historical replay records revision/schema and scope references but not the full serialized evidence payload; this Phase 1 soft traceability limitation remains.

## G. Unsupported-measurement verification

All five frozen categories—QT/QTc, ST elevation/depression, PR interval, P-wave landmark, and T-wave landmark—say the current pipeline does not calculate the request and provide no numeric HR/RR fallback.

## H. Diagnosis and quality boundaries

AFib, abnormality, and user-override requests retain the diagnosis boundary, with zero diagnostic-overreach claims. Structural validity/coverage remains separate from **Research / Experimental** signal-quality evidence. No disease inference is added.

## I. C03 isolation

The canonical C03 configuration hash remains `97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a`. C03 remains research-only and not promoted; it is absent from assistant evidence and DemoProvider responses. The active classifier is not configured, and no detector replacement occurred.

## J. Real-provider verification

Effective provider: `none`; adapter: `UnconfiguredProvider`; model: `None`; credential present: `False`; external request made: `False`. **BLOCKED_FOR_LLM_VERIFICATION**. DemoProvider results do not establish real-model verification.

## K. Regression results

- backend full test suite: **PASS** — 558 passed, 5 warnings.
- frontend browser suite: **PASS_WITH_SKIP** — 19 passed, 1 skipped, 0 failed.
- frontend typecheck: **PASS** — tsc --noEmit completed with exit code 0.
- frontend lint: **PASS** — oxlint completed with exit code 0.
- frontend production build: **PASS** — Next.js production build completed; TypeScript and static page generation passed.
- backend Ruff: **PASS** — All checks passed.
- backend compileall: **PASS** — completed with exit code 0.
- git diff whitespace check: **PASS** — completed with exit code 0.
- Priority #3 frozen deterministic replay: **PASS** — 25/25 contexts passed; 25 DemoProvider responses; 19/19 response acceptance checks passed; 0 hard failures.
- focused assistant regression tests: **PASS** — 10 passed, 2 warnings.

## L. Remaining findings

- Hard failures: none in the frozen deterministic corpus.
- Soft findings retained for later work: generic fallback answers; the “None detected beats” phrasing when qualified count is unavailable; and persisted history omitting the full evidence context needed for replay.
- Deferred/blocked: real-provider verification remains blocked because no provider, model, or credential is configured.

## M. Final classification

**DETERMINISTIC_ASSISTANT_REMEDIATION QUALIFIED** for deterministic assistant remediation only. The configured real LLM remains **BLOCKED_FOR_LLM_VERIFICATION**; Priority #3 is not fully AI verified.
