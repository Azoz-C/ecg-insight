# Scientific implementation notes

The in-app Methods page describes all implemented stages. This file records the quality architecture and existing rhythm flagging rules.

## Input SQIs (version 2)

The unvalidated penalty score has been retired. See [the full SQI implementation and validation report](quality-report.md) for exact equations, independent detectors, windowing, offline training, dataset limitations, and current validation status. The website exposes individual input SQIs and “Quality model not calibrated”; no trained model or calibrated meter is shipped.

## RR and region boundaries

Statistics use detected peaks in ascending time order. A selected region includes R timestamps at both boundaries. Only pairs with both endpoints inside the selection generate RR intervals. RR in [250, 2500] ms is included in rate summaries. Rejected intervals remain in plots and in the exclusion count. RMSSD is calculated only over adjacent accepted interval pairs; no pair is formed across an excluded interval. SDRR uses `ddof=1`; fewer than two accepted intervals yields no standard deviation. SDNN is never substituted for SDRR.

## Review flags

- RR <0.75 or >1.25 times the accepted median, and physiologically suspicious intervals: short/long RR review events.
- RR coefficient of variation >0.12: irregular RR pattern.
- Beat-template correlation <0.8: unusual morphology.
- Mean instantaneous rate <60 or >100 BPM: adult-resting-rate observation.
- Technical-quality review events require a compatible calibrated model; no arbitrary SQI event threshold remains.

Reliability is qualitative, not a probability. These thresholds cannot establish atrial fibrillation, PVC/PAC, ischemia, or any medical diagnosis. Unusual timing can be physiological, artifactual, or due to detector error.

## Primary references

- [SciPy Butterworth design](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.butter.html)
- [SciPy zero-phase SOS filtering](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html)
- [SciPy notch design](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.iirnotch.html)
- [SciPy Welch PSD](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html)
- [Pan and Tompkins, 1985](https://pubmed.ncbi.nlm.nih.gov/3997178/) — conceptual inspiration; the implementation here differs.
- [PhysioNet RR and HRV tutorial](https://archive.physionet.org/tutorials/hrv/)

No claim of clinical validation or equivalence to a validated device is made.
