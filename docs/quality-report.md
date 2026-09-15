# ECG input quality v2 — implementation and validation report

Date: 2026-09-10. Feature version: `ecg-sqi-v2.0`. Research/educational use. **No quality classifier has been trained or clinically validated for this application. The 0–100 meter is disabled.** Software regression checks are not clinical validation.

## 1. Scientific problems in the retired system

The old formula subtracted manually selected penalties from 100. Neither its weights nor Excellent/Good/Moderate/Poor boundaries were calibrated against human technical-acceptability labels. Physiological QRS slopes could trigger a derivative “motion” penalty. Short quantized repeats could accumulate a flatness penalty, and shape variation could penalize genuine rhythm differences. A scalar result obscured missing measurements and local contamination. The migration inventory is in [quality-migration.md](quality-migration.md).

## 2. Removed metrics and behavior

Removed the weighted sum, derivative-motion heuristic, adjacent-difference flat fraction, isolated-extrema clipping penalty, absolute-amplitude threshold, morphology penalty, arbitrary grade boundaries and score-based noise events. Compatibility fields `score` and `summary.quality_score` are nullable. Invalid legacy feature fields remain deprecated/null for API compatibility and are excluded from SQI assistant context. No signal scale or unusual heart rate imposes a quality penalty.

## 3. Published concepts and explicit adaptations

The architecture follows the multiple-SQI/data-fusion approach in [Clifford, Behar, Li and Rezek (2012), DOI 10.1088/0967-3334/33/9/1419](https://doi.org/10.1088/0967-3334/33/9/1419). The accessible [Clifford et al. 2011 methods paper](https://physionet.org/files/challenge-2011/1.0.0/papers/0285.pdf) supplies relative QRS-band and distribution-moment concepts. This is **not an exact reproduction** of either published classifier, preprocessing chain, detector pair or reported performance. The full 2012 text was not accessible during this implementation; specific implementation details are attributed to the accessible primary methods and documented as adaptations.

Added independent detector agreement, relative QRS-band energy, baseline and selected-mains ratios, skewness, Pearson kurtosis, sustained flat/rail plateaus, and median-template correlations. Individual values do not establish acceptability. Missing values carry `value: null, available: false`, not a synthetic zero.

## 4. Exact equations and windowing

Input samples are partitioned into consecutive nonoverlapping windows, default 10 seconds; API accepts 5–10 seconds. UI offers 5 and 10 seconds. A terminal partial window is retained. Spectral, detector, distribution and morphology features require at least 5 seconds; sustained-run observations remain possible in shorter windows. Nonfinite input windows have unavailable features; interpolation used elsewhere in the processing pipeline does not silently repair quality input.

Let `P(a,b)` be the trapezoidal integral of the Welch PSD between a and b, interpolating PSD values at band boundaries. Welch uses periodic Hann segments of up to 4 seconds, 50% overlap, constant detrending and density scaling. At normal supported window lengths its frequency spacing is approximately 0.25 Hz. Let `fN = fs/2`.

| Feature | Definition |
|---|---|
| detector_agreement_sqi | `M / (NA + NB − M)`; empty union is unavailable |
| spectral_sqi | `P(5,20) / P(0,min(62.5,fN))`; numerator must fit Nyquist |
| baseline_wander_ratio | `P(0,0.5) / P(0,min(100,fN))` |
| powerline_ratio | `P(fm−1,fm+1) / P(0,min(100,fN))`; fm explicitly 50 or 60 |
| skewness_sqi | population third standardized moment; `scipy.stats.skew(bias=True)` |
| kurtosis_sqi | population fourth standardized moment; `scipy.stats.kurtosis(fisher=False,bias=True)` |
| template_correlation_median/mean | median/mean Pearson correlation of aligned complete beats with the pointwise median beat |
| low_template_correlation_fraction | unavailable: no validated “low” boundary has been selected |

Zero denominator/nonvariable or insufficient inputs yield unavailable moments/ratios. Spectral metrics contain component powers and methods. Recording-level descriptive features are medians over available windows, with availability counts; sustained-run totals are recomputed across the complete raw input to capture runs crossing window boundaries. These recording medians are not passed to a window-trained classifier. Spectral coverage is explicitly spectral-feature availability, not a fraction certified as clean.

Quality-only morphology uses a 1 Hz order-2 Butterworth high-pass with forward/backward SOS filtering, XQRS peaks refined to maximum absolute deflection within ±80 ms, and −250/+450 ms complete beat windows. At least three variable beats are needed. Template self-inclusion and within-window estimation may inflate agreement; no independent template-validation claim is made. The pre-existing main beat explorer/detector and its mean template remain unchanged.

## 5. Exact independent QRS detector pair

**WFDB Python 4.3.1 XQRS and GQRS**, from [WFDB processing](https://wfdb.readthedocs.io/en/latest/processing.html) and its [primary implementation](https://github.com/MIT-LCP/wfdb-python/blob/main/wfdb/processing/qrs.py). XQRS uses Ricker-wavelet moving-window integration; GQRS is a separate matched-filter detector implementation. GQRS is an older, not actively supported implementation and requires domain testing.

Each input window is median-centered and divided by its standard deviation for these detectors only. Each detector then applies its own internal filters. Detections in the first/last 250 ms are excluded. Sorted unique detections are matched one-to-one using an inclusive ±150 ms tolerance and a chronological maximum-cardinality matcher. The original paper's eplimited/wqrs pair is not reproduced; the metric is therefore named `detector_agreement_sqi`. Two detectors can share errors; agreement is not ground truth.

## 6. Flatline definition

Sequential segments maintain `max − min <= tolerance`. A segment contributes to `flat_fraction` only when it lasts at least 1 second. Duration is occupied samples divided by fs; segment endpoints are exclusive. Counts and segment durations are stored in components; the longest run also includes repeated runs shorter than 1 second. Tolerance is a supplied acquisition resolution, otherwise machine epsilon times maximum absolute signal magnitude. Unknown units never imply an mV threshold. Without acquisition resolution, small noisy near-flat regions may be missed. The sustained 1-second concept comes from [Langley et al. 2011](https://physionet.org/files/challenge-2011/1.0.0/papers/0281.pdf); this bounded-range implementation is an adaptation, not a clinical flatline/asystole detector.

## 7. Clipping definition

Candidate plateaus remain near actual supplied acquisition rails, or near observed minimum/maximum when rails are unknown, for at least 200 ms. Tolerance is half the supplied acquisition resolution, otherwise floating-point numerical equality. The affected-sample union gives `clipping_fraction`; longest run, segment intervals, rail provenance and detection flag are retained. Unknown-rail output is explicitly heuristic. A single physiological extremum is insufficient. The 200 ms duration concept is adapted from Langley; its physical-amplitude saturation rule is not applied. Entirely constant input is handled by the flatline metric when no distinct observed rails exist.

## 8. Baseline and mains provenance

Both ratios use the original input, before display high-pass/notch filtering. Welch constant detrending removes DC offsets but does not establish precise measurement of arbitrarily slow drift; 4-second spectral resolution limits must be considered. Mains defaults to **not specified**, returning unavailable. A selected band must fit below Nyquist in full, so a 50 Hz setting at 100 Hz sampling is unavailable. No numerical contamination ratio is automatically called “high” or “low.” Raw, quality-analysis and filtered arrays remain separate; no raw-to-filtered acceptability improvement is claimed.

## 9–10. Training data and model status

The refreshed local PhysioNet ZIP and two external reference lists were read on 2026-09-10 without internet access. The ZIP SHA-256 is `e694f0ccc8295ca0007834a65b7b3857ae96e4e355f40cb4077a6da2082378b5`. Auto-discovery found nested Android Set A data with 1,000 records, 12 leads per record and 500 Hz metadata. `RECORDS-acceptable.txt` contains 773 unique IDs and `RECORDS-unacceptable.txt` contains 225. The lists have no duplicates or overlap. All 998 labeled IDs match dataset records; no label ID is unmatched. Records `1054357` and `1262439` are unlabeled and were excluded without inference.

Java-serialized `short[]` signals were decoded using their accompanying XML lead/rate metadata. ECG SQI v2 features were created for all 11,976 labeled lead samples. The atomic pipeline completed grouped model selection, validation-only sigmoid calibration and held-out evaluation before publishing the model and companion feature/provenance files. Runtime still rejects this artifact for general application deployment because Challenge record labels inherited by individual leads are proxy labels, not arbitrary wearable single-lead validation.

An actual NSTDB download was attempted with certificate verification enabled. Both Python HTTPX and Windows curl failed with an expired TLS certificate error. No independent NSTDB or MIT-BIH arrhythmia evaluation was completed; no robustness dataset results are claimed. Download/evaluation commands below remain available for use when verified dataset access is restored.

## 11. Offline train/validation/test methodology

[Challenge 2011 set-a](https://physionet.org/content/challenge-2011/1.0.0/) supplies acceptable/unacceptable record lists. The preparation tool reads all leads, retains record IDs, optional subject-group mapping, label scope, feature version and extraction configuration. Record labels inherited by individual leads are weak proxy labels: an unacceptable record does not prove every lead is unacceptable.

Seeded stratified group splitting reserves approximately 20% test groups, then 20% validation groups, leaving 60% training groups. All leads and known shared subjects stay in one partition. Three-fold group cross-validation inside training chooses logistic-regression C from 0.01, 0.1, 1 and 10 by log loss. Feature eligibility, medians, missingness indicators, means and scales are fitted only inside the applicable training folds. Final base-model fitting uses training only; unregularized sigmoid calibration uses validation logits only. Calibration-fit loss is labeled as such, not independent validation/test performance. Final test evaluation is a separate command with dataset hash and group checks. Output refuses overwrite; researchers must still avoid repeatedly tuning against the final test set.

For an eligible window: missing values use training medians, with explicit missingness indicators; `z=(expanded−training_mean)/training_scale`, `d=w·z+b`, `p=logistic(a*d+c)`. All-missing input returns no prediction. `100*p` is the only possible score. The 0.5 equal-cost binary decision rule is documented, not an Excellent/Good grade boundary or optimized clinical threshold. Class prevalence and intended review costs would require application-specific evaluation. Multi-window records expose local probabilities only; their mean is not asserted to be a calibrated recording-level probability.

## 12. Validation and calibration metrics

| Requested metric | Held-out lead-sample result |
|---|---|
| Test samples | 2,400 leads from 200 records: 1,860 acceptable / 540 unacceptable |
| AUROC / AUPRC | 0.871054 / 0.937044 |
| Sensitivity / specificity | 0.979570 / 0.574074 at threshold 0.5 |
| Balanced accuracy | 0.776822 |
| Confusion matrix `[[TN,FP],[FN,TP]]` | `[[310,230],[38,1822]]` |
| Brier score | 0.089925 |
| Calibration | Validation-fit sigmoid log loss 0.381816; ten-bin test calibration curve stored in the evaluation report |
| Training split | 7,176 leads / 598 records: 5,556 acceptable / 1,620 unacceptable |
| Validation split | 2,400 leads / 200 records: 1,860 acceptable / 540 unacceptable |
| Test split | 2,400 leads / 200 records: 1,860 acceptable / 540 unacceptable |
| Real RRest regression | 104,999 samples; 500 Hz; 209.996 s; 105 beats; mean HR 30.03796 BPM |

These are lead-level proxy-label results, with correlated leads grouped by source record before splitting. They are not clinical-performance estimates. Specificity at the predeclared 0.5 equal-cost threshold is materially lower than sensitivity. The complete calibration curve, split group IDs, class counts, selected features and training cross-validation losses are stored in `backend/research/reports/challenge2011-sqi-v2-test.json`. The trained artifact is `backend/research/models/challenge2011-sqi-v2-research.json`.

The RRest regression uses the actual local original file's Column 2. Main beat objects are unchanged against the saved baseline. Input SQI recording summaries: detector agreement 0.80; median template correlation 0.997184; flat fraction 0; longest repeated run 0.064 s; clipping fraction 0. Mains is unavailable until configured. All applicable features are finite. These are descriptive measurements, not quality targets or validation scores. The original private waveform remains local; a portable test skips explicitly if that fixture is absent. See `backend/research/reports/rrest-regression.json` for measured output.

Automated checks cover perfect/disagreeing detector lists, inclusive tolerance and one-to-one matching, short quantization vs sustained flatness, sustained rails, 50 Hz and baseline injections, Nyquist/missing feature handling, localized windows, raw-input independence from filtering, sharp 30 BPM beats, grouped splitting/train-only statistics, persisted legacy migration and importer/analysis regression. Final verification: **85 backend tests passed**, including the actual local RRest regression and local-ZIP traversal/wrapper/dataset-discovery checks; **13 Playwright browser tests passed**, covering imports, SQI configuration/timeline, filtering, beat exploration, assistant fallback, report, persistence and responsive layouts. Backend Ruff, frontend lint, TypeScript and production build passed. Two upstream FastAPI/Starlette test-client deprecation warnings remain.

## 13. Meter, UI and migration

**Disabled: “Quality model not calibrated.”** Quality Details exposes feature values, availability, methods and provenance. The clickable Quality Timeline selects/zooms local ECG regions. Only evidence-backed sustained plateau/disagreement observations are displayed; no unvalidated baseline/mains/morphology severity labels are invented. Methods exposes live model status/metadata.

Legacy saved analyses are migrated into a new immutable revision from preserved input arrays; existing filters, peaks and RR calculations are retained. Old quality-only events/warnings and assistant history are retired. Assistant context includes probabilities (null now), model status, window SQIs and limitations rather than old score semantics. History, workspace, report, segment, comparison and plot consumers handle unavailable quality. No numeric empty meter implies zero quality.

## 14. Remaining scientific limitations

No clinical, device, wearable, acquisition-domain or diagnostic validation exists. The implementation contains documented adaptations. Detector normalization, short-window initialization/edges, low-rate recordings, shared detector errors and noisy morphology all require annotated assessment. Ratio values are method- and bandwidth-dependent. Missingness and class prevalence can shift between devices. Single-lead proxy labels from 12-lead records are inadequate for universal wearable claims. Unknown rails/resolution limit saturation and near-flat inference. Abnormal morphology can change SQIs without indicating noise. No standalone motion-artifact likelihood is asserted.

The NSTDB tool reports official electrode-motion mixtures separately from centered whole-interval RMS mixtures of baseline, muscle and electrode-motion noise. Its controlled scaling differs from original NST calibration. It reports paired-window Spearman trends descriptively, permitting individual exceptions; clean is the top ordinal SNR rank, not a measured finite SNR. No universal monotonic ordering is imposed on every feature. The arrhythmia script inspects annotated 118/119 examples without treating beat annotations as quality labels. Broader PVC, irregular, bradycardic, tachycardic and morphology-specific review with independent technical-quality labels remains necessary.

## Reproduction commands

Run from `backend` (downloaded corpora and models are ignored by Git):

```powershell
uv sync --group research
uv run --group research pytest -q
uv run --group research ruff check app research tests
uv run --group research python -m research.run_quality_pipeline --zip "training/improving-the-quality-of-ecgs-collected-using-mobile-phones-the-physionetcomputing-in-cardiology-challenge-2011-1.0.0.zip" --labels training --workspace research/datasets --model research/models/challenge2011-sqi-v2-research.json --report research/reports/challenge2011-sqi-v2-test.json
uv run --group research python -m research.prepare_datasets download --dataset challenge2011 --root research/datasets
uv run --group research python -m research.prepare_datasets features --root research/datasets --output research/datasets/challenge_features.csv
uv run --group research python -m research.train_quality_model --features research/datasets/challenge_features.csv --output research/models/quality-research.json
uv run --group research python -m research.evaluate_quality_model --features research/datasets/challenge_features.csv --model research/models/quality-research.json --output research/reports/quality-test.json
uv run --group research python -m research.prepare_datasets download --dataset stress --root research/datasets
uv run --group research python -m research.evaluate_robustness --root research/datasets --output research/reports/noise-stress.json --seconds 120
```

The local atomic command completed using `--labels training`; no dataset download command was used. The internet-download commands are retained as optional research documentation. Use `--subject-map` during preparation when shared-subject information exists. Preserve original dataset attribution/licenses and manifest hashes. Offline model training is never performed by the website.
