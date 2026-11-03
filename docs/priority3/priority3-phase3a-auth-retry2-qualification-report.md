# Priority #3 API Smoke Retry

**Classification: LLM_AUTHENTICATION_FAILED**  
**Freeze:** `P3-PHASE3A-AUTH-RETRY2-FINAL-20261102T232105Z`

The secure, ignored root `.env` had a later write time than the preceding attempt, and the backend resolved an OpenAI credential as present. One request was sent through the application's `OpenAICompatibleProvider` adapter to `https://api.openai.com/v1/chat/completions` with `gpt-6-luna` and `reasoning_effort=medium`. The provider returned HTTP **401**, error code **`invalid_api_key`**, request ID **`req_1264f8101dfb43f5bff0dfdfde367838`**. No successful completion was parsed. No retry was made.

The exact evidence supports **`LLM_AUTHENTICATION_FAILED`**. The provider reports that the configured credential is invalid; the response does not establish whether it is a key ID, a copied/expired/revoked secret, or tied to a different project.

## Sanitized configuration and contract

- Provider / adapter: `openai` / `OpenAICompatibleProvider`
- Model / reasoning effort: `gpt-6-luna` / `medium`
- Credential present: `true`; value not recorded
- Endpoint: `https://api.openai.com/v1`
- `max_completion_tokens`: `1400`; timeout: `45s`
- Phase 3B request contract intact; forbidden sampling/logprob fields absent
- External request count: **1**; latency: 362.203 ms
- Finish reason and usage: unavailable

## Integrity and next action

SQLite cleanup passed. The system prompt, frozen corpus, C03, Phase 3B, provider, config, context, and assistant route checks passed. No production or scientific code changed. Error evidence was sanitized; no credential is present. `git diff --check` passed.

Priority #3 remains **NOT FULLY AI VERIFIED**, and Phase 3 remains blocked. Confirm that `OPENAI_API_KEY` contains the complete secret key value (not its key ID), that the key is active and belongs to the intended project, and that no extra whitespace was copied. If uncertain, create a fresh secret. Keep it out of chat and source code. Do not request another smoke test until the provider credential is corrected.
