# Priority #4 QTDB evaluation protocol

**Protocol frozen:** 2026-11-03, before any evaluation against QTDB annotations.

## Reference data and scope

- Dataset: PhysioNet QT Database, release 1.0.0.
- Primary expert labels: `.q1c` (annotator 1, second-pass waveform annotations), when present. Do not substitute the automatic `.pu*` labels. Record files without `.q1c` are reported as unavailable and excluded from timing-error calculations.
- Evaluate only annotated selected beats. The database does not claim annotations for every beat.
- Pair each detected R peak one-to-one to a `.q1c` beat whose annotated QRS onset-to-offset interval contains that R sample, on the same record and lead. If overlapping intervals make more than one match possible, use the interval with the closest midpoint; an exact tie remains unmatched. A detected R peak outside all annotated QRS intervals is unmatched. This uses no invented timing tolerance. Report all unmatched counts. No unmatched or missing landmark is assigned a numerical error.
- Report per-landmark detection coverage, median absolute timing error, and 95th-percentile absolute timing error in milliseconds. Also report per-record and overall counts, lead, and source sampling rate. Do not infer clinical acceptance from these statistics.

## Record-separated split

For every canonical record name in the published `RECORDS` file, compute
`SHA256("qtdb-1.0.0:" + record_name)`. Records whose first digest byte is below 179 are development records; all others are held-out evaluation records. This is a deterministic, record-separated split (about 70/30); all leads and beats from a record stay together. Preserve the generated membership list with the results.

The delineator is fixed to NeuroKit2's documented DWT method and package version before the held-out pass. No parameter search or threshold selection is planned. If an implementation correction is informed by held-out outcomes, those outcomes become exploratory and no untouched QTDB evaluation may be claimed.

## Signal and matching rules

- Use the repository's selected lead and source sample rate. Do not combine leads or resample the repository signal for a second processing pipeline.
- Supply only the repository's existing qualified R peaks to the delineator. Do not run another R-peak detector.
- Reference and predicted indices must be mapped to the original record sample grid before comparing times. Compare like-for-like waveform markers only; derive reference and predicted durations from the paired beat's matching annotated endpoints.
- Exclude missing, invalid, unknown, and interpolated samples, and any beat whose required support touches an excluded interval. Do not join separate observed spans.
- Evaluate available P onset/peak/offset, QRS onset/offset, Q/S peaks, and T onset/peak/offset independently. For PR, QRS, QT, and P duration, compare only when both endpoints are annotated and qualified.
- Report eligible annotations, qualified predictions, unavailable predictions, unmatched beats, and excluded spans. Timing summaries are conditional on a valid one-to-one match and an available predicted landmark.

## Analysis boundary

Synthetic signals are implementation correctness fixtures only. They do not count as independent validation and are not used to tune against the QTDB held-out partition. This pass will inspect the held-out split once after implementation is frozen and report observed outcomes without adding pass/fail thresholds.
