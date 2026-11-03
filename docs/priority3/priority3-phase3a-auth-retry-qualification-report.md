# Priority #3 API Smoke Retry

**Classification: LLM_AUTHENTICATION_FAILED**  
**Freeze:** `P3-PHASE3A-AUTH-RETRY-FINAL-20261102T231757Z`

After the prior authentication failure, the ignored root `.env` had a later write time and the backend again resolved a credential as present. One new smoke request was sent through the application's `OpenAICompatibleProvider` adapter using `gpt-6-luna` and `reasoning_effort=medium`. OpenAI returned HTTP **401**, error code **`invalid_api_key`**, request ID **`req_42f9b3b199974e9cbe15f6985a24f9c6`**. No usable completion was parsed. No retry followed.

## Runtime and contract

Provider `openai`; adapter `OpenAICompatibleProvider`; model `gpt-6-luna`; reasoning effort `medium`; credential-present `true`; endpoint `https://api.openai.com/v1`; `max_completion_tokens=1400`; timeout `45s`. The observed request retained the Phase 3B contract and omitted `temperature`, `top_p`, `top_logprobs`, `logprobs`, and `max_tokens`. Exactly one external request was dispatched. Latency was 445.832 ms. Finish reason and usage were unavailable.

## Integrity and next step

SQLite cleanup passed. System prompt, corpus, C03, Phase 3B, provider, config, context, and assistant route checks passed. No production or scientific source changed. Error evidence is sanitized and contains no credential. `git diff --check` passed.

The provider still rejects the configured secret as invalid. Confirm the value copied into `OPENAI_API_KEY` is the full **secret key**, not its key ID, and that it is active for the intended project. If the secret was shown only once or is uncertain, create a new secret key and update the ignored `.env`; do not paste it into chat. Priority #3 remains **NOT FULLY AI VERIFIED**, with Phase 3 blocked. Do not make another request until a valid secret is saved.
