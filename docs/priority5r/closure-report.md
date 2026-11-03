# Priority 5R engineering closure

**PRIORITY_5R_ENGINEERING_CLOSED** for the bounded, descriptive quality-evidence subsystem and the documented retrieval scope. This is an engineering conclusion, not clinical validation or approval of automated ECG usability classification. It does not assert that all interference is detected, that a low indicator is clean, or that the physical cause of an interference is known.

## Starting state and remediation

The task began on `feature/priority5-signal-quality`, HEAD `a33e2def5adc0c5b7613da24c32cbc473f92ce19`, with a pre-existing unstaged change to `frontend/components/ecg/ecg-viewer.tsx`: a conditional legend for unavailable evidence. That user change was preserved. See [remediation audit](remediation-audit.md) for the exact freeze and protected hashes. Before this work, baseline and selected-mains ratios were descriptive, transient variability was not localized, cross-window plateaus could be missed, the UI requested whole recordings, and the evidence route decompressed every stored array even for a small region.

## Delivered

- Backend `app/quality/evidence.py` supplies raw-input baseline, 50 Hz and 60 Hz ratios with explicit Nyquist, duration, and PSD limitations. It reports the maximum two-second peer-relative variability as a descriptive localized observation, without a threshold or motion diagnosis. Flatline and candidate-clipping analysis use same-observed-span context to detect plateaus across grid edges, merge compatible fragments, and never bridge excluded provenance. Undefined or numerically unsupported values remain unavailable. The versioned result stays separate from qualified measurements and learned classifiers.
- `app/quality/raw_view.py` and the existing quality route in `app/main.py` stream a bounded raw-member region from immutable saved NPZ archives, preserve source sample coordinates and report revision/channel/coverage; no waveform payload or write is performed. The 16 MiB and interval/window bounds remain in force. Existing history and legacy unknown-provenance semantics remain intact.
- The shared frontend hook retrieves viewport/selected-report regions automatically, bounds each request to 300 seconds and 500,000 samples, validates identity and method version, cancels stale work and caches at most eight responses. A wider viewport or report request loads its first bounded portion and explicitly marks the rest unloaded; pan or zoom requests the next region. The viewer uses a neutral strip, avoids artifact shading for descriptive variability, and preserves the pre-existing conditional legend. The panel and report show actual coverage, baseline and 50/60 indicators, evidence and limitations. No 0–100 score is introduced.
- New targeted tests are `backend/tests/test_priority5r_artifacts.py` and `backend/tests/test_priority5_raw_view.py`; existing quality, source guard, import and browser tests were extended. `backend/tests/test_priority2r_phase3.py` now checks explicitly enumerated, documented authorized frontend versions while retaining historical frozen hashes. See [source-guard audit](source-guard-audit.md).

## Verification and scientific status

The focused prior-priority suite passed **138 tests**; final new/existing quality tests passed **33**. The combined browser run passed 17 and timed out once on a slow large-input import. With a scoped timeout and unchanged assertions, the final targeted import and quality rerun passed **7 tests**, including actual channel and revision changes, long-record navigation, stale responses, cache reuse, report scope, and a simulated 10 kHz cap. Typecheck, frontend lint, targeted Ruff and source checks passed. See [verification report](verification-report.md) for commands, warnings, the timeout investigation and evidence limits.

Stage A and Stage B remain **research-only**; the prior weak BUT-QDB baseline remains unsuitable for a production gate. QRS and morphology usability remain unable to determine. The production detector, C03 status, Priority 1 provenance and eligibility rules, assistant/provider configuration, experimental PQRST methods and frozen research evidence are unchanged. No external paid API was called, no new dataset was downloaded and no research classifier was retrained.

## Remaining limitations

Baseline and mains ratios do not establish artifact presence, absence or cause; the variability maximum may reflect physiology. No classifier has independent clinical validation. Very wide views/report selections can be only partially loaded and say so; subsequent navigation retrieves other regions. Compressed-archive seeks remain linear in preceding compressed data, partial member reads cannot guarantee whole-member CRC, and the pre-existing waveform endpoint still loads its arrays. These limits are documented rather than hidden. Future clinical qualification or assistant integration requires separate evidence.

## Repository handoff

Implementation commit `cb1e9fc`; frontend and source-guard integration commit `66f0c57`. The final documentation-only commit follows. No remote push or merge was made. The existing user-owned conditional legend remains an unstaged change, adapted to the new neutral wording; it is intentionally not included in the feature commit. Local test services were stopped, and ignored local test databases/logs were left in place.
