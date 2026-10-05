# Priority #3 Phase 3A-D Smoke Rerun

**Classification: `BLOCKED_FOR_CREDENTIAL_ROTATION`**  
Starting freeze: `P3-PHASE3A-DIAG-SMOKE-RERUN-START-20261001T152723Z`

The application resolves provider `openai`, adapter `OpenAICompatibleProvider`, model `gpt-6-luna`, reasoning effort `medium`, and detects a credential. The configured request contract remains the Phase 3B-qualified Luna contract (`max_completion_tokens=1400`, timeout 45 seconds, no unsupported fields).

I did **not** dispatch a request. The effective credential comes from the ignored root `.env`, whose last-write time is `2026-10-01T12:47:17.699544Z`, earlier than the previous smoke request (`2026-10-01T12:55:35Z`). There is no process environment credential or other evidence here that the exposed key was rotated. Credential value was not read into artifacts, printed, compared, or changed.

The existing diagnostic wrapper was locally verified in the preceding diagnostics run. The prior smoke failure remains `LLM_PROVIDER_CONNECTIVITY_FAILED — root cause unconfirmed`; this blocked rerun does not reclassify it. No production, assistant, or ECG-science code changed.

**External request count: 0.** Priority #3 remains **NOT FULLY AI VERIFIED** and Phase 3 remains blocked.

Next: rotate the exposed key and load the replacement through the existing secure local environment mechanism; then perform one controlled smoke request through the verified wrapper.
