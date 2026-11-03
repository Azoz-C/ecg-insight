# Priority #3 Phase 3A Smoke Retest

**Classification: LLM_AUTHENTICATION_FAILED**  
**Freeze:** `P3-PHASE3A-SMOKE-RETEST-FINAL-20261102T230203Z`

## Result

One controlled request was sent through the application's `OpenAICompatibleProvider` adapter to `https://api.openai.com/v1/chat/completions` using model `gpt-6-luna` and `reasoning_effort=medium`. The provider returned HTTP **401** with error code **`invalid_api_key`** and request ID **`req_21f6e546970041f297c1c2c467cf849d`**. The provider error message was sanitized before evidence persistence because the response echoed part of the credential.

The HTTP error response was received, but no valid model completion was returned and the adapter did not parse a successful response. The captured evidence supports **`LLM_AUTHENTICATION_FAILED`**. It does not establish whether the local value was stale, mistyped, revoked, or otherwise rejected.

## Request and runtime

- Provider: `openai`
- Adapter: `OpenAICompatibleProvider`
- Credential present: `true` (value never recorded)
- Model: `gpt-6-luna`
- Reasoning effort: `medium`
- Endpoint: `https://api.openai.com/v1`
- `max_completion_tokens`: `1400`
- Timeout: `45s`
- Contract: preserved; no `temperature`, `top_p`, `top_logprobs`, `logprobs`, or `max_tokens`
- External request count: **1**; no retry
- Latency: 1007.799 ms
- Finish reason and usage: unavailable on the authentication error

## Cleanup and protected state

SQLite engine disposal and temporary directory cleanup both passed. Provider diagnostics were persisted before cleanup. The system prompt, frozen corpus, C03 configuration, provider, config, context, assistant route, and diagnostic wrapper hashes match the starting freeze. C03 remains research-only and not promoted. No production or scientific source changed. Historical evidence was preserved.

`git diff --check` passed. The request test did not run ECG corpus or scientific verification. Priority #3 remains **NOT FULLY AI VERIFIED**, and Phase 3 remains blocked pending a valid provider credential.

## Next action

Replace the rejected credential in the ignored local `.env` through the secure environment mechanism. Do not paste it into chat or source. After confirming the replacement is loaded, run a new, separately frozen one-request smoke test. Do not retry this rejected value.
