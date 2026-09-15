# Step 7A.3 — Stage-A feature-redesign definition gate

**Stopped before training: the existing baseline feature fails the requested definition gate. Kurtosis passes.** No Model A or Model B was fitted; no empirical candidate verdict is available.

## Reason for stopping

Part 1 of the supplied Step-7A.3 instructions explicitly says: “If the existing project implementation is materially different from this concept: STOP BEFORE TRAINING.” It also prohibits silently creating a new baseline feature. The mismatch below triggers that condition; this stop is required by the user instructions, not an inferred approval requirement.

The current `baseline_wander_ratio` is **P(0–0.5 Hz) / P(0–min(100 Hz, Nyquist))**. At the requested BUT-QDB sampling rate of 1,000 Hz, its denominator is **P(0–100 Hz)**. The requested basSQI concept is approximately **1 − P(0–1 Hz) / P(0–40 Hz)**, or an equivalent existing implementation.

The discrepancy is material: the current numerator excludes the 0.5–1 Hz portion of the intended contamination band, and its denominator includes 40–100 Hz power outside the intended ECG reference band. Thus changes in those bands affect the two metrics differently. Reversing the score direction alone would not resolve the different spectral information. No formula was replaced, complemented, renamed as basSQI, or recomputed.

## Existing baseline definition and preprocessing

- **Code:** [spectral.py](../backend/app/quality/spectral.py), `spectral_features`, lines 18–64; PSD integration in `band_power`, lines 9–15. Called directly on the supplied input by [features.py](../backend/app/quality/features.py), `extract_features`, lines 45–53.
- **Definition:** integrated low-frequency power from 0 through 0.5 Hz divided by integrated power from 0 through min(100 Hz, fs/2). Band endpoints are interpolated before trapezoidal integration of the Welch density estimate.
- **Preprocessing:** Welch constant detrending per segment, periodic Hann window, up to four-second segments rounded down to an even sample count, 50% overlap, density scaling. The input is not high-pass or notch filtered before this computation. Detector normalization and morphology filtering are separate feature paths.
- **Availability:** the extractor returns unavailable values for empty/nonfinite input; spectral calculation requires at least five seconds of finite input. A zero denominator returns unavailable. Exact constant input has zero detrended power mathematically and would already be excluded by Stage 0. Sampling-rate validity is an upstream Stage-0 responsibility. Nonfinite numerical outputs become unavailable through `common.feature`.
- **Direction:** larger values mean a larger share of power in the selected low-frequency band, generally more baseline contamination. This is a descriptive contamination ratio, not a validated quality threshold.

The preprocessing portion passes: no prior high-pass filter removes the target low-frequency band. Constant detrending does remove DC, and the implementation explicitly notes limited sub-0.25 Hz resolution. The frequency-band definition fails equivalence. Its own source note calls it a “Descriptive baseline feature, not a reproduced named SQI.”

## Existing kurtosis definition and preprocessing

- **Code:** [features.py](../backend/app/quality/features.py), `extract_features`, lines 55–66: `scipy.stats.kurtosis(raw, fisher=False, bias=True)`.
- **Definition:** ordinary Pearson kurtosis **m4 / m2²**, where **mr = mean((x − mean(x))^r)**. It uses population-moment estimates without bias correction; it does not subtract three and is not excess kurtosis.
- **Input:** the supplied ECG samples, cast to floating point. This function does not calibrate them; any physical-unit conversion occurs upstream. It performs no prior detrending or high-pass filtering for kurtosis. Centering about the mean is part of the moment formula itself. No frequency bands apply.
- **Availability:** empty/nonfinite input is rejected by the extractor guard. Constant input or duration below five seconds produces unavailable kurtosis. Nonfinite calculated values also become unavailable. Valid sampling-rate metadata is expected from Stage 0.
- **Direction:** larger kurtosis denotes greater standardized fourth moment, associated with peakedness/tail weight. It does not universally mean better or worse ECG quality, and no quality threshold is encoded.

This is an existing, explicit implementation and **passes the kurtosis gate**. It was inspected, not executed on data.

## Experiment status and scientific interpretation

The requested development set remains 100, 103, 105, 113, 114, 118, 123, 124 and 125, with C1+C2 mapped to 0 and C3 to 1. No dataset examples or feature caches were loaded after the definition gate failed. Development-window and subject/class support were therefore not recounted; they are unmeasured here, not zero support.

Model A/B pooled and macro metrics, per-subject sensitivities/specificities, results for 100/105/114/124, baseline/kurtosis distributions, missingness behavior, and coefficient stability are **not assessed**. Broad versus single-subject improvement is also not assessed. No before-fit model specification was declared locked for an experiment that could not satisfy its feature gate.

**Verdict: not evaluated — baseline definition gate failed.** Assigning PROMISING, MIXED or NOT SUPPORTED to the five-feature candidate would imply a model comparison that did not occur. This result rejects using the existing baseline ratio as an equivalent feature under this request; it does not show that the proposed redesign is ineffective.

## Integrity and outputs

Confirmed zero dataset-example loads, SQI extractions, waveform regeneration, logistic fits, LOSO runs, model inference, hyperparameter tuning, feature search, threshold changes, calibration, LTSTDB-result reads or inference, and validation/test-example reads or inference. No Stage B, deployment, deployable model, or runtime/UI/importer/filter/R-peak changes. No previous research artifact was overwritten.

Only this report and `backend/research/results/step7a3-stagea-feature-redesign.json` were created. No fold CSV was created because no folds ran. The JSON records the exact definitions, gate decision, inspected-code hashes, zero-operation accounting and the following unchanged frozen hashes.

| Frozen model | Unchanged SHA-256 |
|---|---|
| stage7a-qrs-usability-logistic-research.json | `959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb` |
| butqdb-sqi-v2-research.json | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| challenge2017-noise-sqi-v1.json | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| challenge2011-sqi-v2-research.json | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

Stopped after the Step-7A.3 definition gate, before any training.
