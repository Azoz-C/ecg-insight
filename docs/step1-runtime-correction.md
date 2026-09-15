# Frozen two-model runtime integration — correction

Completed the requested runtime integration by patching the existing implementation. The feature remains **Research / Experimental**.

- QDB remains the primary native class/probability output. C3 yields `poor_quality`; C1/C2 plus a Challenge flag yields `requires_review`; C1/C2 without a flag yields `no_additional_warning`. Missing results remain unavailable. Challenge never changes the QDB class.
- Added separate `qdb_quality`, `severe_noise` and `review_status` response fields while preserving existing API fields. Multiple native windows do not produce an invented overall class or averaged probability. Region counts remain separate from probabilities.
- Reused sequential regions aligned to three frozen 10-second QDB windows: 0–30, 30–60 seconds, etc., plus the actual remaining tail. Fractional sampling rates retain sample-aligned, approximately 30-second boundaries. Boundaries never use quality labels or predictions. Each region uses the unchanged Challenge 5–10-second window partition and aggregation, saved feature order, missing indicators, preprocessing and calibration.
- Successful short estimates now use `limited_duration`; failed/unsupported estimates use `unavailable` with null probability/flag. Both models fail independently, including a QDB runtime exception. No Stage-0 or redesign logic was added.
- Updated the existing Signal Quality panel wording, native-probability label, separate warning and short-duration display. Existing region selection/navigation remains. No overall 0–100 score.
- Added assistant-context aliases `severe_noise_probability`, `severe_noise_threshold`, `severe_noise_flag`, `review_status`, `region_start` and `region_end`, alongside native QDB class/probabilities and SQIs. Region times include the selected-segment origin. The prompt explicitly preserves the models' separate meanings.

Changed files:

- `backend/app/models.py`
- `backend/app/quality/research_runtime.py`
- `backend/app/ai/context.py`
- `backend/app/ai/providers.py`
- `backend/tests/test_staged_quality.py`
- `frontend/types/ecg.ts`
- `frontend/components/ecg/quality-panel.tsx`
- `frontend/tests/workspace.spec.ts` (matching text expectations only; browser tests not run)
- `docs/step1-runtime-correction.md`

Validation: **26 targeted backend tests passed**, including all class/flag combinations, exact threshold boundary, independent failures, fixed regions, short recordings, frozen helper parity, JSON round-trip and assistant context. **Four focused panel-render cases passed**, with unrelated controls/API stubbed. Frontend TypeScript and changed-file lint checks passed; backend changed-file Ruff passed. No full suite, browser suite or dataset evaluation ran. Parity fixtures now use model medians rather than dataset rows.

All **265 protected files** matched their before SHA-256 values, including research code/results through Step 6, importer and processing algorithms. The three frozen models remain byte-for-byte unchanged:

| Model | SHA-256 |
| --- | --- |
| BUT-QDB | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| Challenge2017 | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| Challenge2011 | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

The Challenge threshold remains exactly **0.09927344557931661**. No retraining, recalibration, threshold changes, dataset inspection, scientific redesign or deployment occurred. Step-2–6 outputs were not modified. No Step 6 continuation or Step 7 execution occurred.
