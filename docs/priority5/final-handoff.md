# Priority 5 final handoff

## Executive decision

The provenance-aware descriptive evidence feature is implemented and verified for its stated engineering scope. It is ready for review and integration on branch `feature/priority5-signal-quality`; **full Priority 5 engineering closure is not claimed** while the requested baseline/mains artifact warnings, motion-related localization and automatic long-recording UI chunking remain unsupported or incomplete. No learned classifier or clinical use is production-qualified. QRS and morphology usability remain unable to determine. No quality output changes measurement eligibility.

## Implementation and files

- `backend/app/quality/evidence.py` adds the versioned deterministic window and artifact representation, aligned to original observed samples, with explicit coverage, exclusions, qualification, reasons and request bounds. `backend/app/main.py` adds the read-only quality-family endpoint. `backend/tests/test_priority5_evidence.py` tests the new engine, API, provenance, saved revision and measurement isolation.
- `frontend/components/ecg/quality-evidence.tsx` and `frontend/hooks/use-quality-evidence.ts` provide revision/channel checked evidence, panel details and unavailable states; changes to the workspace, viewer, tabs, quality panel, types and report integrate it. `frontend/tests/quality-evidence.spec.ts` checks interval selection, uncertainty, stale data and failure behavior. The strip and artifact shading share the waveform time axis.
- `backend/research/priority5/stage_b_exploratory.py`, `backend/tests/test_priority5_research.py`, `stage-b-exploratory-protocol.md` and `stage-b-exploratory-results.json` add a reproducible post-hoc, research-only cascade. [Scientific evaluation](scientific-evaluation.md) records the dataset, split, metrics, calibration and interpretation. Existing frozen artifacts and labels remain untouched.
- [Architecture audit](architecture-audit.md), [implementation report](implementation-report.md), [scientific evaluation](scientific-evaluation.md), and [verification report](verification-report.md) provide details.

## Scientific status

The old BUT-QDB three-class model had 13/244 (5.33%) recall for native Class 3 and is rejected as a production gate. The post-hoc cascade's exposed test confusion matrix is `[[3348,14,7,0],[1423,2216,645,1],[1,22,220,1]]`, rows C1/C2/C3, columns C1/C2/C3/abstain. It classified 23 C3 as usable and 652 C1/C2 as unreliable; one C3 abstained. All C3 windows in that split came from one subject and the test had previously been observed. These facts preclude independent-population or clinical validation claims. Stage A and B remain research-only; no new model is used by the evidence endpoint.

Flatline and candidate clipping intervals are engineering observations. Baseline and mains are displayed as descriptive window ratios without a calibrated diagnostic threshold; motion causation is not inferred from a single lead. Unknown rails prevent definitive hardware-saturation claims. No absence-of-artifact claim is made for unassessed regions. Window-boundary plateaus may be missed. Legacy unknown provenance is excluded. These limitations must remain visible to users.

## Verification and repository state

The focused prior-priority regression passed 138 tests, the final new backend/research suite passed 12, the combined browser suite passed 13 and the revised targeted evidence browser suite passed two. Typecheck, frontend lint and targeted Ruff passed. Four warnings in the regression run and two dependency deprecations in the new suite were recorded; no failing regression was observed. All seven frozen protected-source hashes match the starting audit. Testing used local demo/synthetic fixtures and `AI_PROVIDER=none`; no paid LLM call was made. No data archives, private ECGs, credentials or dependency changes were included.

Implementation/tests commit: `f2350a8`; exploratory research/evidence commit: `291d244`. The documentation-only handoff follows those commits. No remote push was performed. Local ignored test databases and logs were left intact; local test services were stopped. See Git status for the exact final revision and worktree state.

## Remaining work

1. Develop and validate task-specific QRS and morphology usability methods with independent, appropriately diverse subjects and native compatible labels; freeze intended use, calibration, error tolerances and data provenance before any production gate.
2. Establish defensible baseline/mains detection criteria and validated localization, and separate possible nonstationary interference from unproven motion cause. Do not infer causes or mark clean regions from a weak indicator.
3. Add chunked/viewport evidence retrieval for recordings exceeding the endpoint limit and evaluate runtime on representative long data. Preserve revision and channel checks.
4. Independently review new evidence before adding it to assistant context or changing downstream measurement rules. Clinical qualification and external LLM testing are separate activities.
