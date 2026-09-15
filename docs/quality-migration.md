# Quality v2 migration inventory

The retired score combined manually selected penalties for baseline/high-frequency power, repeated extrema, adjacent repeated samples, derivatives, absolute amplitude, and morphology. None of its weights or Excellent/Good/Moderate/Poor boundaries were calibrated. QRS slopes could trigger the motion penalty. Rhythm-dependent shape variation could reduce quality, and filtered versus input provenance was incomplete.

Consumers requiring migration:

- `processing/quality.py`: score formula and five-second local scores.
- `processing/pipeline.py`: input selection, summary, warning thresholds, and segment explanations.
- `processing/rhythm.py`: score-dependent confidence and generic noise events.
- `models.py`, `api_models.py`, `storage.py`, `main.py`: nullable compatibility fields, persisted old analyses/history, quality configuration, metadata and lazy migration.
- `ai/context.py`, `ai/providers.py`: worst-window selection, raw feature context, provider prompts, deterministic comparisons and uncertainty text.
- Frontend workspace, recordings/history, ECG viewer shading, quality panel, segment/comparison panels, report, assistant and Methods page.
- Backend processing/API tests and frontend quality/import/workspace regression tests.

Legacy values must never be used as calibrated probabilities. Compatibility `score` and `quality_score` become nullable; invalid derivative-motion and absolute-amplitude features are retired. Existing saved analyses are upgraded from preserved raw arrays without changing display filters, detected peaks, RR intervals or heart rate. Old quality events/warnings and assistant answers are retired on migration.

The current local RRest recording was inspected before migration: 104,999 samples, 500 Hz, 209.998 s, 105 peaks, mean HR 30.03796079533806 BPM. Its original source file is available locally. No PhysioNet quality-training dataset was present locally at inspection time; no classifier or numerical probability will be supplied without actual training, calibration and an explicit compatible-domain deployment decision.
