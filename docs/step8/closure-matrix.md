# Step 8 obstacle-closure matrix

Engineering closure does not establish clinical or scientific generalization. Each entry links to the full evidence/remedy/dependency/verification record in [obstacle-register.json](obstacle-register.json).

| ID | Obstacle | State | Remaining limitation |
|---|---|---|---|
| O01 | No source-control baseline | **verified fixed** | No historical Step 3 source is implied. |
| O02 | Historical model/report integrity | **verified fixed** | Artifacts remain local; reproduce from corresponding data versions. |
| O03 | Previously inspected holdouts | **contained** | New patient roles are reserved; final waveforms and labels remain uncollected. |
| O04 | Assistant context exceeded 30,000 characters | **verified fixed** | Existing documented per-selection caps remain. |
| O05 | Historical application checksum compared to current source | **contained** | Corresponding old source snapshot not recovered; provenance gap unresolved. |
| O06 | Flat signal classified as Class 1 with no warning | **verified fixed** | Engineering fix only; variable corrupted signals can pass validity. |
| O07 | Incomplete/invalid/unsupported window handling | **verified fixed** | Legacy research limited-duration estimates remain explicitly labeled. |
| O08 | Automatic reanalysis on schema reads | **verified fixed** | Historical quality is not reassessed or presented as current evidence. |
| O09 | QRS/morphology/detector label conflation | **contained** | Separate task validity does not establish transportability. |
| O10 | VitalDB severe-Noise boundary ambiguity | **unresolved** | Raw qualified waveform cohort not yet available. |
| O11 | SEU episode-to-patient mapping missing | **contained** | Mapping is still unresolved. |
| O12 | ECGAssess disputed lead-label association | **contained** | No silent lead/label swaps. |
| O13 | Insufficient independently labeled severe-noise diversity | **unresolved** | 400 new-patient windows prepared; zero expert labels and no source URD enrichment. Severe-noise support remains unestablished. |
| O14 | Detector agreement and retained templates can mislead | **unresolved** | No expert cause assignments exist yet; C features remain hypotheses. |
| O15 | Acquisition, gain, sampling and preprocessing differences | **unresolved** | Cross-device validity still requires new independent labels. |
| O16 | Stage-A generalization failure | **unresolved** | No new patient fit or replacement clinical claim performed. |
| O17 | Uncalibrated confidence and warning thresholds | **unresolved** | Real calibration cohort and operating point are absent. |
| O18 | Insufficient independent evaluation precision | **unresolved** | 95%/70% point estimates alone are preliminary. |
| O19 | Quality improvement may not improve measurements | **unresolved** | Independent utility and arrhythmia-stratified review pending; readable retention unknown on old cache. |
| O20 | Research/application divergence and downstream propagation | **contained** | Shadow parity/latency evaluation awaits a qualifying candidate. |
| O21 | Stage B, delineation, diagnosis and streaming unsupported | **contained** | These later milestones remain unimplemented research work. |
| O22 | Stronger filtering may distort morphology | **contained** | No stronger filter is claimed to recover unreadable ECG. |
| O23 | Actual external assistant-provider behavior unvalidated | **contained** | No external provider was contacted; provider-specific prospective evaluation remains required. |

## Next executable milestone

Use the prepared [recruitment and onboarding materials](reviewer-onboarding.md) to assign two qualified independent reviewers and an adjudicator to the [400-window pilot](pilot-qualification.md). The project lead confirmed that reviewers are not arranged. Keep pilot responses separate from the eight historical diagnostic cases. Verify difficult-class support after review; the selected new leads supplied no source URD intervals. Patient fitting remains blocked until annotation, qualification, class support and mechanism-review gates pass. Calibration/final acquisition and a second domain remain subsequent collection work.
