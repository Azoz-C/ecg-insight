# Priority 5 implementation report

## Result and boundaries

`localized-input-evidence-v1.0` is a read-only descriptive engineering assessment, not a clinical quality classifier. The current recording and revision, channel, raw input, sampling rate and its provenance, and quality configuration accompany the versioned response. QRS and morphology usability are explicitly `unable_to_determine`. The system does not select or change measurements, peaks, filters, the assistant context, or experimental delineation. Existing model results remain separately labeled research outputs.

`GET /api/ecg/{id}/quality/evidence` accepts optional zero-based `start_sample` and exclusive `end_sample`. It retrieves the current immutable revision, reuses its structural validity partition, returns no waveform payload, and reports requested/observed/excluded/assessed sample counts. Unknown legacy provenance is excluded, not assumed clean. Observed intervals intersect a 10-second recording-origin grid, without joining gaps. Regions under five seconds lack spectral assessment; five-to-ten-second fragments are descriptive, not equivalent to a 10-second model. Region queries compute on the complete intersecting observed/grid span and identify that span separately from clipped output coordinates. At most 1,000 grid windows and 10,000 generated intervals are returned per request; larger requests return 422. The current UI requests the full recording and shows unavailable rather than silently truncating if that limit is exceeded; API clients can request smaller sample regions.

Stage 0 applies the existing signal-validity checks to each observed span. Exact constant samples have no varying information; nonfinite inputs are invalid; rates outside 50–10,000 Hz and extreme unsupported numerical ranges do not receive feature estimates. Passing this check does not establish ECG identity or usability. Structural exclusions remain the source of truth for measurement qualification.

## Definitions and limitations

All features operate on the original, unfiltered observed samples and are dimensionless fractions unless stated otherwise. Missing or inapplicable feature values are `null` with reasons rather than zero. The existing SQI code and its descriptions remain authoritative:

- Welch PSD: constant detrending, periodic Hann, four-second segments and 50% overlap. `spectral_sqi` is integrated P(5–20 Hz)/P(0–min(62.5 Hz, Nyquist)). Its denominator differs from some published methods and QRS-band energy is not QRS truth.
- `baseline_wander_ratio` is P(0–0.5 Hz)/P(0–min(100 Hz, Nyquist)); low-frequency resolution and physiological content limit interpretation. `powerline_ratio` is P(selected mains ±1 Hz)/P(0–min(100 Hz, Nyquist)); it is unavailable unless 50 or 60 Hz is selected and the full band fits below Nyquist. Neither ratio has a validated universal warning threshold here; both are localized measurements, not a diagnosis of baseline wander or mains interference.
- Flat fraction is the fraction of samples in contiguous bounded-range plateaus lasting at least one second. A known acquisition resolution supplies the range tolerance; otherwise numerical equality is used. Plateau coordinates are evidence of low variation, not an established cause. Constant observed windows are flagged as no-information evidence.
- Clipping fraction is the fraction at supplied acquisition rails, or at observed extrema if rails are unknown, in plateaus of at least 200 ms. This is a candidate, not definitive ADC saturation. The duration is an engineering adaptation of existing research, not a validated universal artifact threshold. Plateaus spanning fixed-grid boundaries can be missed.

No single-lead method here establishes motion as the cause of a disturbance; no motion-specific interval is inferred. Detector agreement and template correlation remain available in the earlier research SQI system, where their detector/beat-selection limitations are documented; they are not used to manufacture usable-region judgments. There is no unsupported 0–100 score.

## Presentation and compatibility

The waveform strip shares Plotly's original x axis, distinguishes descriptive assessment, excluded/invalid and unassessed states, and uses subtle shading for supported plateau evidence. Text labels, accessible interval controls, selection, panel details and method explanations accompany color. The viewer and report fetch evidence keyed to recording/revision; the workspace also checks the selected channel and ignores stale responses. Quality configuration or channel changes create a revision and trigger a fresh request. Reports include coverage, issues, limitations and method. The assistant is intentionally unchanged: safe integration of these additional findings has not been separately validated.

The feature is implemented and tested as a descriptive engineering tool. No region is labeled clean, usable, or clinically qualified merely because its SQIs were calculated. Baseline/mains causal warnings, motion-specific localization, a validated usable/degraded classifier, automatic UI chunking for oversized requests, and prospective independent clinical qualification remain open.
