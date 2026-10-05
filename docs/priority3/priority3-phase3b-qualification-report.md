# Priority #3 Phase 3B — GPT-6 Luna Adapter Compatibility

**Classification: GPT6_LUNA_ADAPTER_COMPATIBILITY QUALIFIED**  
Final freeze: `P3-PHASE3B-20260930T065056Z`  
Recorded UTC: `2026-09-30T06:50:56Z`

## A. Executive result

The existing Chat Completions adapter is compatible with the approved `gpt-6-luna` + `medium` request contract. No provider credentials were configured or used, and no external LLM request was made. This qualifies adapter construction only; it does not qualify model outputs or complete Priority #3.

## B. Starting state

- Git HEAD: `a35f2f7ed102bf5d90efcbab28d18cbc5d98b3db` on branch `master`; the worktree was already dirty and its complete start status is in the start-freeze artifact.
- Phase 1: `P3-PHASE1-62dfe1dbc4fc84f912ef`.
- Phase 2: `DETERMINISTIC_ASSISTANT_REMEDIATION QUALIFIED`.
- Phase 3: `BLOCKED_FOR_LLM_VERIFICATION`.
- Phase 3A: `BLOCKED_FOR_LLM_CONFIGURATION`; freeze `P3-PHASE3A-20260929T214454362285+0000`.
- Frozen corpus: `65d6ca0c615ff10500228dcac65ca8826183a381e63ca1a7bc64883ccbc6836a`; system prompt: `5b5ff2a74b29081fe24ee32c874738b1e6dd03d672b6286e4ae79bdb911f02ac`; canonical C03: `97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a`.

## C. Official API contract verified

Official OpenAI docs confirm `gpt-6-luna` supports plain-text Chat Completions and `medium` reasoning. Chat Completions uses `reasoning_effort`; with non-`none` reasoning, omit `temperature`, `top_p`, and `top_logprobs`, and the deployment guidance also says omit `logprobs` for Chat Completions. Use `max_completion_tokens`; the older `max_tokens` is deprecated. The 1400 cap includes visible and reasoning tokens, so fewer than 1400 may remain for the visible answer. See [GPT-6 Luna model docs](https://developers.openai.com/api/docs/models/gpt-6-luna), [reasoning guide](https://developers.openai.com/api/docs/guides/reasoning), [deployment checklist](https://developers.openai.com/api/docs/guides/deployment-checklist), and [Chat Completions API reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create).

## D. Existing incompatibilities found

Before Phase 3B, the shared adapter always sent `temperature=0.2` and deprecated `max_tokens=1400`, and it had no explicit reasoning setting. Those fields were incompatible with the selected Luna medium-reasoning contract.

## E. Changes made

- **Production:** `backend/app/ai/providers.py` now branches only for `AI_PROVIDER=openai` plus exact model `gpt-6-luna`, sending `reasoning_effort=medium` and `max_completion_tokens=1400` with no sampling/logprob parameters. `backend/app/config.py` adds validated `AI_REASONING_EFFORT=medium`.
- **Template/tests:** `.env.example` documents the non-secret setting. Mock tests cover the Luna payload, local-provider legacy payload, timeout, and config validation. A test-only source-freeze guard was updated to permit the authorized config change.
- **No runtime credentials or provider selection were set.** DemoProvider, system prompt, context construction, API route, and scientific code remain unchanged.

## F. Final GPT-6 Luna request contract

The sanitized contract is in `priority3-phase3b-request-contract.json`: `model` and `messages` present; `reasoning_effort=medium`; `max_completion_tokens=1400`; no `temperature`, `top_p`, `top_logprobs`, `logprobs`, or `max_tokens`; timeout 45 seconds. Test payloads used synthetic fixture context only.

## G. Local-provider compatibility

The `local` path retains `temperature=0.2` and `max_tokens=1400`, and receives no Luna `reasoning_effort` or `max_completion_tokens` fields. Endpoint, timeout, message handling, and response parsing remain the existing shared behavior.

## H. Deterministic assistant protection

The isolated replay passed 25/25 contexts, 25 DemoProvider responses, and 19/19 response-acceptance checks, with zero hard failures. The frozen corpus hash still matches and prior Phase 2 evidence was not overwritten.

## I. Regression gates

- Backend: 561 passed, 0 failed, 5 warnings.
- Valid isolated browser/E2E run: 19 passed, 1 skipped, 0 failed. An initial run had a missing local CORS origin; it was corrected before the valid run.
- Frontend typecheck, lint, and production build: passed.
- Ruff, compileall, and `git diff --check`: passed.
- Focused provider/config tests: 11 passed, 0 failed, 2 warnings.

## J. Protected scientific state

The frozen corpus, system prompt, context builder, assistant route, all eight checked Phase 1 artifacts, and canonical C03 hash match their effective protected identities. The Phase 1 corpus source hash is the documented P3-CORPUS-AMENDMENT-01 value, applied before any assistant response execution. Remaining Phase 1 source differences are the authorized provider history and Phase 3B config setting. The only Phase 2 baseline source differences are provider and config, both expected for this phase. C03 remains research-only and not promoted.

## K. External-request count

**0.** Provider payload tests used a mock; browser/E2E and backend regression runs forced the provider to `none`.

## L. Final freeze

`P3-PHASE3B-20260930T065056Z`. Full freeze metadata and worktree status are recorded in `priority3-phase3b-final-freeze.json`.

## M. Next allowed action

Securely configure GPT-6 Luna and rerun Priority #3 Phase 3A for the single controlled real-provider smoke unlock. Then stop; resume Phase 3 only if Phase 3A returns `LLM_EXECUTION_UNLOCKED`.
