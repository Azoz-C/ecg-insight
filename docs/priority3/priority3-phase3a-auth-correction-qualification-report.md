# Priority #3 API Smoke Retest After Credential Update

**Classification: LLM_AUTHENTICATION_FAILED**  
**Freeze:** `P3-PHASE3A-AUTH-CORRECTION-FINAL-20261102T231201Z`

One controlled smoke request was sent through the application's `OpenAICompatibleProvider` adapter using `gpt-6-luna` and `reasoning_effort=medium`. The effective runtime reported a credential present, and the ignored root `.env` was updated after the prior attempt. The provider nevertheless returned **HTTP 401** with **`invalid_api_key`**. Request ID: `req_cfcce14580874104bdfd4dd7a553a509`.

The adapter did not parse a successful model completion. This attempt is classified **`LLM_AUTHENTICATION_FAILED`**. The response confirms the provider rejected the configured credential; it does not identify whether the value was copied incorrectly, revoked, or belongs to a different project. No second attempt was made.

## Sanitized runtime and request

- Provider: `openai`
- Adapter: `OpenAICompatibleProvider`
- Model: `gpt-6-luna`
- Reasoning effort: `medium`
- Credential present: `true` (secret value not recorded)
- Endpoint: `https://api.openai.com/v1`
- `max_completion_tokens`: `1400`; timeout: `45s`
- Contract preserved; no `temperature`, `top_p`, `top_logprobs`, `logprobs`, or `max_tokens`
- External request count: **1**; latency: 520.224 ms
- Finish reason and usage: unavailable on the authentication error

## Integrity and next step

SQLite engine disposal and temporary directory cleanup passed. The system prompt hash was recomputed and matches; corpus, C03, provider, config, context, assistant route, and Phase 3B identities remain intact. No production or scientific source changed. Provider error text was sanitized before writing evidence; no credential value or echoed key fragment is retained. `git diff --check` passed.

Priority #3 remains **NOT FULLY AI VERIFIED** and Phase 3 remains blocked. Revoke any key exposed in chat. Create a fresh secret key and copy the secret value (not its key ID) into `OPENAI_API_KEY` in the ignored local `.env`, with no extra spaces. Do not paste the secret into chat. A further request requires another explicit test after that correction.
