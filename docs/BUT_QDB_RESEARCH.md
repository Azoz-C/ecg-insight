# Standalone BUT QDB ECG SQI v2 research protocol

This pipeline trains a separate native three-class research model from the local
BUT QDB ZIP. It makes no network requests and does not configure website inference.
Challenge 2011 models and reports are protected by SHA-256 comparisons.

## Reproduce offline

Run from `backend` with the existing environment and installed research dependencies:

```powershell
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
& '.venv/Scripts/python.exe' -m research.run_butqdb_pipeline --stage all --workers 4
```

The default search root is `backend/training2`. The pipeline automatically selects
the unique readable ZIP. It refuses to overwrite completed preparation, splits,
test reports, or models. The `features` and `train` stages can be run separately:
after successful feature preparation, `--stage train` verifies the feature/audit
hashes and resumes without reading ECG payloads again. An incomplete `.partial`
CSV is diagnostic output, never an accepted training input.

## Annotation provenance

The local archive's `ann_reader.m` specifies independent triplets starting in
one-based columns 1, 4, 7, and 10. Each triplet contains inclusive one-based start
sample, end sample, and quality class. CSV files have **no header**; their first
row is data. Blank trailing triplets pad shorter annotation streams and are not
labels.

The supplied fourth triplet (columns 10, 11, 12) is used as consensus. The reader
does not explicitly name each annotator's role. Consequently, the audit also
compares the fourth stream against the ordinal median of the first three streams
across every annotated sample, using interval boundaries without constructing
full-length label arrays. In the supplied dataset, these agree almost exactly.
Small stored discrepancies are retained, never repaired or replaced with votes.
The detailed evidence, including exact reader text/hash and per-record discrepancy
counts, is saved in `butqdb-label-audit.json`. This distinction between structural
verification and role corroboration is retained as a scientific limitation.

Native targets are:

| Class | Meaning |
|---|---|
| 1 | P, QRS, and T morphology can be analyzed reliably. |
| 2 | Detailed morphology is unreliable; QRS remains reliably detectable. |
| 3 | QRS is not reliably detectable; unsuitable for further ECG analysis. |
| 0 | Unannotated; always excluded from supervision. |

Samples are converted to zero-based, end-exclusive intervals. Ten-second windows
use a fixed grid anchored at recording sample 0. A retained window must fit wholly
inside one supplied class 1/2/3 interval. Adjacent intervals with identical labels
are merged first. All class boundaries and class-0 portions are excluded. No
dominance threshold, overlap augmentation, or oversampling is used.

## Integrity and bounded processing

All ECG headers and annotations must pass ZIP CRC and bundled SHA-256 checks.
Headers must specify one ECG channel, 1000 Hz, ordinary WFDB format 16, and a
payload length consistent with their sample count. Every annotation stream must
cover the recording contiguously without gaps, overlaps, or invalid classes.
The `RECORDS` manifest must match the actual ECG headers.

DEFLATE compression cannot provide independent random access to arbitrary source
samples. Each ECG member is therefore streamed once in 1 MiB chunks to validate
its CRC and SHA-256. Only bytes belonging to accepted windows are retained in a
temporary compact WFDB record; all other decompressed bytes are discarded.
The compact record preserves the original gain, baseline, and units. Its initial
value and whole-record checksum fields are reset because they no longer describe
the subset. Provenance always records original sample/time coordinates.

Four workers use WFDB partial reads of at most 32 windows (320 seconds) each;
SQI computation is independent for each 10-second window. Only one compact record
is stored at a time, then deleted from its verified temporary directory. ECG is
never decoded as a full 24-hour array. ACC payloads are never read. Their integrity
is not claimed. Total process peak RSS is distinct from these explicit buffer
bounds; the audit does not fabricate an unmeasured RSS value.

WFDB missing sample values are not replaced with zeros. Windows with nonfinite
samples are preserved in the feature CSV with missing features and excluded from
supervised modeling, with class counts reported explicitly. Other unavailable SQIs
remain missing, with explicit indicator features in the model.

## Features and selection

The existing `app.quality.features.extract_features` implementation is reused
without changes. Feature version is `ecg-sqi-v2.0`; powerline frequency is configured
to 50 Hz. Acquisition rails and amplitude resolution remain unspecified, so the
existing observed-extrema clipping proxy is used. The existing low-template-
correlation fraction is unavailable because no validated threshold is configured;
it is not assigned a fake value. No derivative motion features, arbitrary
amplitude penalties, weighted quality score, or ACC feature is added.

Subject ID is the first three digits of the recording ID. A deterministic seeded
group shuffle assigns exactly three test and three validation subjects, leaving
nine training subjects. The first split with all native classes present in each
partition is accepted. Only class presence is used to choose a feasible split,
never feature values or model results. Audits print every subject ID and verify
all pairwise subject intersections are empty.

Three-fold subject-grouped CV inside training chooses multinomial logistic
regression regularization from C = 0.01, 0.1, 1, 10, using mean fold macro F1.
Every fit independently selects non-all-missing features, fits median imputation,
adds missingness indicators, and fits scaling using its training rows only.
Balanced class weights are calculated separately from each fit's training labels.
Validation and test examples are neither duplicated nor used to fit preprocessing.

A single positive temperature minimizes multiclass log loss on validation subjects
only, with log-temperature constrained to [-5, 5]. It preserves multiclass argmax.
Validation calibration-fit metrics are explicitly optimistic; the test report
compares independent test calibration before and after calibration. No tuning is
performed after final test results become available.

## Evaluation and output interpretation

The report contains confusion matrices, class support, precision, sensitivity,
one-versus-rest specificity, F1, macro/weighted F1, balanced accuracy, valid OVR
AUROC and average-precision AUPRC, multiclass log loss, Brier scores, and calibration
bins/ECE. Class 3 predicted as class 1 is counted explicitly, alongside the reverse
error. Subject-specific results and a subject-cluster bootstrap illustrate the
small number of independent observations; three test subjects cannot provide
stable population-level confidence intervals.

The optional QRS-usability classifier is derived from P(class 1)+P(class 2), with
threshold 0.5 and class 3 as not usable. No second binary model is trained.
Challenge 2011 cross-domain analysis reports only its probability distributions
within native QDB classes. No incompatible-label accuracy is calculated.

The JSON model is published **last**, only after evaluation and an exported-JSON
prediction-equivalence check succeed. It contains a separate multiclass schema
and is not compatible with the website's binary deployment artifact. Final files:

- `backend/research/models/butqdb-sqi-v2-research.json`
- `backend/research/models/butqdb-sqi-v2-research.features.csv`
- `backend/research/models/butqdb-sqi-v2-research.features.metadata.json`
- `backend/research/reports/butqdb-label-audit.json`
- `backend/research/reports/butqdb-split-audit.json`
- `backend/research/reports/butqdb-sqi-v2-test.json`
- `backend/research/reports/butqdb-sqi-v2-test-predictions.csv`

The final report must determine suitability conservatively. An internally tested
BUT-QDB-like single-lead baseline does not establish validation for generic
uploads, other wearable patches, 12-lead ECG, or universal quality assessment.
