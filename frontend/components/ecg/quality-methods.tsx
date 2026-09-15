'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';

export function QualityMethods() {
  const [metadata, setMetadata] = useState<unknown>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    api('/quality/methods')
      .then(setMetadata)
      .catch(() => setFailed(true));
  }, []);
  return (
    <section className="method-card">
      <h2>Signal quality: equations and limits</h2>
      <h3>Staged quality assessment · Research / Experimental</h3>
      <p>
        The primary BUT QDB model reports native single-lead quality Classes
        1/2/3 and their probabilities for 10-second windows. A separate frozen
        Challenge 2017 model estimates severe-noise probability over sequential
        30-second regions. Its exact saved threshold is 0.09927344557931661.
        Short regions are labeled limited estimates outside the primary duration
        domain.
      </p>
      <p>
        The frozen external evaluation found complementary detections and a
        meaningful false-warning burden, with all severe QDB test examples from
        one subject. QDB Class 3 requests quality review; the secondary model
        adds a review warning without overriding any QDB class. Challenge “too
        noisy to classify” and QDB Class 3 are not equivalent labels. Neither
        output is a universal 0–100 score or a clinical-quality guarantee.
      </p>
      <p>
        Welch PSD uses 4-second periodic Hann windows, 50% overlap and constant
        detrending. Spectral SQI is P(5–20 Hz) / P(0–min(62.5 Hz, Nyquist));
        this is an adaptation of the relative QRS-band concept. Baseline ratio
        is P(0–0.5 Hz) / P(0–min(100 Hz, Nyquist)). Band powers use trapezoidal
        integration with interpolated boundaries. Four-second PSD segments limit
        low-frequency resolution to approximately 0.25 Hz.
      </p>
      <p>
        Mains frequency must be explicitly selected as 50 or 60 Hz. Power in ±1
        Hz around it is divided by the same baseline reference power. The value
        is unavailable when its band exceeds Nyquist. Neither baseline nor mains
        contamination is measured after the display filters.
      </p>
      <p>
        Flat segments have a bounded amplitude range for at least 1 second.
        Tolerance uses supplied acquisition resolution; without it, only
        numerical equality is detected. Longest duration also includes shorter
        repeated-sample runs. Candidate clipping requires a plateau lasting at
        least 200 ms near a supplied acquisition rail. Without rails, observed
        extrema provide an explicitly heuristic test. Single maxima and short
        quantized repeats do not qualify.
      </p>
      <p>
        Quality-only morphology processing uses a 1 Hz, order-2 zero-phase
        high-pass, refines XQRS peaks within ±80 ms, aligns −250/+450 ms beat
        excerpts, and correlates at least three complete beats against a
        pointwise median template. Low-correlation fraction is unavailable
        without a validated boundary. Arrhythmia can alter morphology without
        degrading technical quality. Skewness and Pearson kurtosis use
        scipy.stats with population moments.
      </p>
      <p>
        Offline logistic regression uses grouped train/validation/test
        partitions, training-only imputation and scaling, training-group
        cross-validation for model selection, and validation-only calibration
        (QDB temperature scaling; Challenge 2017 sigmoid calibration). Final
        test evaluation reports AUROC, AUPRC, sensitivity, specificity, balanced
        accuracy, confusion matrix, Brier score and calibration curves. Runtime
        uses frozen model parameters; uploaded ECGs never fit or recalibrate
        either quality model.
      </p>
      <p>
        Challenge 2011 labels describe short 12-lead records; inheriting these
        labels for individual leads is a proxy, not single-lead ground truth.
        All leads from each record, and known shared subjects, stay in one
        partition. A Challenge-only artifact cannot enable this application’s
        meter without application-domain validation. Multi-window recordings
        show window probabilities only, not an unvalidated average probability.
      </p>
      <p>
        Independent noise-stress and annotated-arrhythmia scripts are provided.
        Arrhythmia annotations are never quality labels. Published SQIs and
        software tests do not establish clinical validity.
      </p>
      <p>
        <a href="https://physionet.org/files/challenge-2011/1.0.0/papers/0285.pdf">
          Clifford et al. 2011 methods
        </a>{' '}
        ·{' '}
        <a href="https://physionet.org/files/challenge-2011/1.0.0/papers/0281.pdf">
          Langley et al. 2011 plateau concepts
        </a>{' '}
        ·{' '}
        <a href="https://wfdb.readthedocs.io/en/latest/processing.html">
          WFDB detectors
        </a>{' '}
        ·{' '}
        <a href="https://physionet.org/content/challenge-2011/1.0.0/">
          Challenge 2011
        </a>{' '}
        ·{' '}
        <a href="https://physionet.org/content/nstdb/1.0.0/">
          Noise Stress Test Database
        </a>
      </p>
      <h3>Current model metadata</h3>
      <p>
        {failed
          ? 'Model metadata service unavailable; calibration status cannot be verified.'
          : metadata
            ? 'Live runtime configuration and validation status:'
            : 'Loading model status…'}
      </p>
      {metadata !== null && (
        <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
          {JSON.stringify(metadata, null, 2)}
        </pre>
      )}
    </section>
  );
}
