# Draft inquiry to ISP dataset creators — not sent

**To:** ISP ECG delineation dataset creators (Zenodo v2 record contributors)

**Subject:** Clarification of ISP ECG delineation dataset v2 provenance and reference semantics

Dear ISP dataset creators,

We are preparing a controlled research qualification of ECG waveform-boundary references and are reviewing the public ISP ECG delineation dataset v2 (Zenodo DOI `10.5281/zenodo.14679837`). We have not downloaded the waveform archive or evaluated any records. Could you clarify the following points and, where possible, point us to versioned documentation or a provenance manifest?

1. The v2 record describes 475 records, the v1 record 499, and the 2024 paper reports 530 in the text and 499 in Table 1. What explains these counts, and can you provide a v1-to-v2 record crosswalk and explicit inclusion/exclusion reasons? Are any counts numbers of subjects rather than ECG records?
2. What are the native acquisition rate, stored archive rate, physical units/calibration, lead names/order and signal encoding? On which exact sample grid and origin are annotation indices expressed? Which records, if any, were resampled/cropped, and what mapping preserves source indices?
3. How many distinct participants are represented? Are repeat recordings linked by a subject key, and are there known overlaps with public ECG datasets? Is there a patient-level split manifest used in the paper's ISP training/test experiments that could be supplied without exposing identities?
4. Are P/QRS/T boundaries annotated independently per lead? Which labels represent onset/offset, and are peaks annotated? Is a generic QRS marker present, or are anatomical Q/R/S fiducials explicitly labeled?
5. How were annotations produced: did both cardiologists independently annotate every record, did they divide records, or did one review the other's work? Were automated suggestions used? How were disagreements adjudicated, and are reader-level decisions or uncertainty/missing/absent/ambiguous-wave labels retained?
6. Do the annotations explicitly identify which P and T groups belong to which QRS beat? How should ectopic beats, multiple P/T candidates, absent waves, boundary-limited cycles and ambiguous relationships be represented?
7. Does the current CC BY-ND 4.0 dataset license cover the waveforms and annotations in the archive? Does it permit controlled internal accuracy research, expert annotation/adjudication, storage of transformed working copies, and publication of aggregate timing metrics? What attribution is required, and may any derived label files be shared?
8. Have the ISP records or annotations been used to develop, tune or evaluate the NeuroKit2 DWT/CWT delineation paths, the ECG Insight selected pipeline, or code derived from those paths? We understand your ECG-CODE work trained and tested on ISP; could you identify the versioned records/splits used in that work and any subsequent public training/evaluation release that may reuse them?

We would keep source waveforms and patient-level annotations in independently controlled storage, would not redistribute them, and would publish only outputs approved under the applicable rights and disclosure rules. We do not request personal identifiers. At this stage, we are seeking documentation only; this email has not been sent and no dataset access or evaluation is requested by it.

Thank you for any clarification you can provide.

Sincerely,

ECG Insight research team
