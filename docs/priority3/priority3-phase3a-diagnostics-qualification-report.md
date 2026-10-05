# Priority #3 Phase 3A-D — Provider Failure Diagnostics

**Final classification: `BLOCKED_FOR_CREDENTIAL_ROTATION`**  
Starting freeze: `P3-PHASE3A-DIAG-START-20261001T142351Z`  
Recorded UTC: `2026-10-01T14:37:27.022533Z`

## A. Executive result

The diagnostic capture path is repaired and locally verified. It captures sanitized provider HTTP responses or transport exceptions and atomically writes evidence inside the application HTTPX call, before control returns to the provider route or SQLite teardown. No production provider, assistant, or ECG-science code changed.

I did **not** send another external request. The ignored local `.env` contains a credential, but its last-write time predates the previous smoke dispatch and there is no evidence here that the exposed key was rotated. The secure-credential prerequisite therefore blocks dispatch. The prior upstream failure remains historically `LLM_PROVIDER_CONNECTIVITY_FAILED — root cause unconfirmed`; this task does not reinterpret it.

## B. Starting identity

- Git HEAD `a35f2f7ed102bf5d90efcbab28d18cbc5d98b3db`, branch `master`; the complete 607-entry pre-existing worktree status is in the starting freeze.
- Phase 1 `P3-PHASE1-62dfe1dbc4fc84f912ef`; Phase 2 `DETERMINISTIC_ASSISTANT_REMEDIATION QUALIFIED`; Phase 3 remains `BLOCKED_FOR_LLM_VERIFICATION`.
- Phase 3B `P3-PHASE3B-20260930T065056Z`; latest unlock rerun `P3-PHASE3A-UNLOCK-RERUN-20261001T130306Z`.
- Corpus SHA-256 `65d6ca0c615ff10500228dcac65ca8826183a381e63ca1a7bc64883ccbc6836a`. System prompt SHA-256 `5b5ff2a74b29081fe24ee32c874738b1e6dd03d672b6286e4ae79bdb911f02ac`. C03 SHA-256 `97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a`.

## C. Previous failure-capture root cause

The prior report says provider metadata remained only in memory and the wrapper attempted its final artifact write after temporary SQLite cleanup. Cleanup raised `PermissionError` first, so the write was skipped. Separately, the application route catches HTTP/provider parsing exceptions and returns a generic `provider=error` response, which explains why the route result alone did not expose the upstream status or body.

The historical wrapper and stack trace were not retained, so the exact Windows file-locking cause cannot be proven. A pooled SQLAlchemy engine can retain a DBAPI handle after a Session closes. The new cleanup helper disposes the engine before deletion. The local SQLite cleanup failure is a separate filesystem event and is not evidence of provider connectivity failure.

## D. Diagnostic changes

- Added `backend/research/priority3/diagnostics.py`: an HTTPX observation wrapper with immediate atomic evidence persistence, allowlisted response headers, bounded/scrubbed provider messages, request-contract-only capture, response metadata capture, and separate engine-dispose/SQLite cleanup auditing.
- Added `backend/tests/test_priority3_diagnostics.py` with mock and app-route integration coverage.
- Production/provider/route/system prompt/context/assistant behavior and ECG science changes: **none**.

## E. Mock diagnostic verification

401 authentication, 403 permission and model access, 404 model access, 400 request-contract, 429 rate-limit and quota, timeout/network, success metadata, and parsing-error fixtures retained their sanitized classifications. SQLite disposal/removal passed; an injected `PermissionError` remained separate while provider evidence stayed readable. The actual assistant route was exercised with a mocked HTTPX result; no network was used.

Focused diagnostic plus provider tests: **23 passed, 0 failed** (2 dependency deprecation warnings). Ruff passed. `git diff --check` passed. Mock cases and per-class results are in the mock-test artifact.

## F. Runtime configuration

Sanitized settings resolve to provider `openai`, adapter `OpenAICompatibleProvider`, model `gpt-6-luna`, reasoning `medium`, credential present `true`, endpoint `https://api.openai.com/v1`, completion limit `1400`, timeout `45s`. Rotation is **not confirmed**; no credential is recorded in evidence.

## G–I. External request, cleanup, and classification

External request count for this task: **0**. Smoke status: `NOT_DISPATCHED`, blocked before dispatch by `BLOCKED_FOR_CREDENTIAL_ROTATION`. No new upstream status, request ID, error, response, or parsing result exists. The local mock cleanup scenarios passed and are recorded separately. The previous provider failure remains unclassified; no connectivity diagnosis is inferred.

## J. Protected state

Protected prompt, corpus, C03, Phase 3B contract, provider/config/context/route hashes, and prior Phase 3A evidence checks pass. The previous evidence-package hashes still match. C03 remains research-only and not promoted. No assistant or scientific behavior changed.

## K. Final freeze

The final freeze records the complete final worktree status and manifest hashes. The new diagnostic artifacts do not overwrite prior Phase 3A/3B evidence.

## L. Next allowed action

Rotate the exposed credential, put the new credential into the existing secure local environment mechanism, and provide evidence that rotation is complete without sharing the secret. Then run a new single-request Phase 3A-D smoke attempt using this verified capture path. Do not resume full Priority #3 Phase 3 until the smoke execution is successfully unlocked.
