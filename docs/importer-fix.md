# ECG importer correction

## Cause

The upload endpoint fell back to the first numeric column when suggesting ECG. The form accepted that suggestion, substituted 250 Hz for missing timing, and initialized amplitude units to mV. The backend request model also defaulted to 250 Hz and mV. Import configuration was not retained for correction. The downstream pipeline analyzed a single column, but that column and its metadata could be wrong.

## Corrected workflow

Inspection returns all columns' numeric counts, missing/nonnumeric counts, ranges, monotonicity, repeated-value counts, timestamp consistency, and bounded previews. Headerless columns are `Column 1`, `Column 2`, etc. Real headers are preserved, duplicate headers are rejected, and blank sample rows are retained.

No ECG channel is preselected, even for an `ECG` header. Users choose from numeric columns or click a preview. Previews initially use sample indices. With a valid rate, they show up to eight seconds, using extrema per bin to preserve narrow spikes while limiting points. Independent vertical scales are labeled. No detector runs during inspection.

Time is suggested only for a complete, strictly increasing, approximately uniform numeric column. Multiple ambiguous candidates require a choice. Only explicit unit-bearing names, such as `time_ms`, supply time units. Bare `time` or `timestamp` requires seconds/milliseconds/microseconds confirmation. The selected column and unit determine `fs = 1 / median(diff(time_seconds))`; changing either updates the estimate. Without usable timestamps, the rate starts empty. Using a different rate requires an explicit override.

Units default to **Unknown**. Unknown samples remain numerically unchanged and amplitude axes say **Amplitude**. Explicit µV or V selections retain the existing conversion to mV. ADC gain/offset are optional; uncalibrated values remain counts. The original uploaded bytes remain preserved.

The confirmation summary shows signal, sample count, rate and its source, duration, units, and time column/unit. API validation runs before filtering or detection. Timestamp-derived duration is last timestamp minus first timestamp. Otherwise, duration is sample count divided by confirmed rate. Explicit overrides use sample count divided by the override for consistent analysis/display timing; original timestamp span is separately stored and the difference disclosed.

## Persistence and reconfiguration

Each immutable analysis revision stores `import_configuration`: selected columns, canonical sampling rate, server-established rate source, source signal units, time units, ADC settings, duration, and original timestamp span. Recording responses expose the same metadata. Filter-only reprocessing preserves it.

**Recording Settings** reloads the original source. Confirmation recomputes filters, R-peaks, RR/HR, morphology, quality, flags, PSD, and assistant measurements from the selected column and canonical rate. Compatible filters are retained; Nyquist-related adjustments are disclosed. Old annotations, saved regions, and conversation are cleared with advance notice because their references may change. The UI resets plots, selection, comparison, and assistant state. Late assistant responses for old revisions are rejected. Failed configuration leaves the previous recording intact. Legacy uploads without saved metadata prompt verification rather than receiving invented configuration.

## Remaining limits and assumptions

- Delimiter/header presence still use table-format heuristics. No ECG type, rate, or amplitude unit is inferred from waveform shape. File-specific metadata blocks and date-string timestamps are not parsed.
- A uniform monotonic column is only a time suggestion; an index counter can resemble timestamps. The time selector and unit confirmation make this correctable.
- Existing processing limits remain: 50–10,000 Hz, at least three seconds, up to 2% missing samples, and internal missing gaps no longer than 100 ms. Permitted gaps are interpolated for processing while original samples are preserved.
- Maximum timestamp interval deviation above 1% is rejected. Manual override does not repair irregular or duplicate timestamps. Smaller accepted jitter is disclosed; the existing pipeline uses a uniform grid without resampling.
- Users identify which channel actually contains ECG. No classifier or diagnostic claim was added.

## Changed files

- Backend: `app/importing.py`, `app/main.py`, `app/models.py`, `app/api_models.py`, `app/storage.py`, `app/processing/preprocessing.py`.
- Frontend: `components/import-configuration.tsx`, `components/upload-wizard.tsx`, `components/ecg/workspace.tsx`, `components/ecg/ecg-viewer.tsx`, `components/ecg/analysis-tabs.tsx`, `components/report.tsx`, `types/ecg.ts`, and importer-scoped CSS in `app/globals.css`.
- Tests: `backend/tests/test_importing.py`, `backend/tests/test_api.py`, `frontend/tests/importing.spec.ts`, `frontend/tests/workspace.spec.ts`.
- Documentation: this report, `README.md`, and `docs/validation.md`.

## Regression coverage

The RRest-like fixture has 104,999 samples, a PPG-like first channel, an ECG-like second channel, and no timestamps. Tests verify no selected channel or default rate, both previews, required selection, exactly Column 2 passed to analysis at 500 Hz, 209.998-second duration, and unchanged Unknown values. Other cases cover named leads, all three time units, time-column changes, irregular/duplicate timestamps, invalid rates, mixed/nonnumeric data, missing samples, short recordings, unit reset, ownership, persistence, failed reconfiguration, and late assistant responses. Browser tests change channels/rates through Recording Settings and inspect actual returned samples and filter coefficients.
