# Step 8 — Obstacle Resolution and Review-Packet Preparation

## Outcome

Engineering corrections and research preparation are implemented. A first development annotation packet now contains **400 source-qualified windows from 20 new patients at enrollment**. The replacement Stage-A model is **not promoted**. Independent expert labels, adequate class support, calibration and final evaluation are still required. The existing research model's generalization failure remains unresolved.

The source baseline is commit `a35f2f7`. It captures the application before the Step 8 corrections; it is **not** the missing source snapshot from the historical Step 3 experiment.

## Deliverables

- [Obstacle register](obstacle-register.json) and [closure matrix](closure-matrix.md).
- [Protected artifacts](protected-artifacts.json): original models, datasets, predictions, reports and partition files, retained locally outside Git. Entries record size and SHA-256. This is an integrity inventory, not a declaration of untouched validation.
- [Exposure ledger](exposure-ledger.json): conservative patient and dataset restrictions. Qualification must additionally establish related records, leads, derivatives and cross-dataset identity.
- [Historical source gap](historical-source-gap.json): the old expected application hashes remain preserved. Current source is tested behaviorally; frozen model and historical result hashes still have strict tests.
- [Current annotation readiness](annotation-readiness-v2.json): 400 source-qualified development windows, 20 patients, and zero real reviewer responses. The [initial readiness snapshot](annotation-readiness.json) is preserved.
- [New-patient pilot handoff](pilot-qualification.md): separate [R1 packet](../../backend/research/step8-output/annotation-pilot-v1/packet/R1.zip) and [R2 packet](../../backend/research/step8-output/annotation-pilot-v1/packet/R2.zip), with raw-waveform zoom and blank independent responses. **Source URD enrichment was unavailable in all 20 selected leads.** These slots use the documented uniform fallback; severe-noise support remains unestablished. [Delivery verification](pilot-verification.json).
- [Reviewer R1](../../backend/research/step8-output/development-diagnostic-v1/R1/index.html) and [reviewer R2](../../backend/research/step8-output/development-diagnostic-v1/R2/index.html): eight diagnostic windows from development subjects 100, 114 and 124. Each reviewer has a separate ZIP in the packet directory. **Only send the respective R1.zip or R2.zip to a reviewer.** The `custodian` folder contains identifying provenance, source labels, saved predictions and new diagnostics; do not distribute it as a blinded packet.
- [Historical measurement extension](../../backend/research/step8-output/historical-measurement-extension.json): additional timing and heart-rate error calculations from existing cached detections. No new model evaluation or filtering experiment was performed.

Generated waveforms and reports remain local and are excluded from Git. The source, templates, manifests and operating instructions are version controlled.

## Application behavior

Schema 4 separates mathematical validity from model support. Exact constants and all-nonfinite input have no measured information; partial missingness is incomplete input; malformed input/timebase is invalid. Nonconstant low-amplitude input remains valid. Production checks have no research or sklearn dependency.

Per-window checks run on original samples. Invalid windows receive no QDB class/probability and no Challenge noise probability. A Challenge region containing an invalid or unsupported constituent cannot receive an unqualified clearance. Whole-recording mathematical validity does not override a bad constituent window. Coverage is reported separately from descriptive SQI coverage. Existing native QDB and Challenge outputs remain separate; `stage_a` stays null.

The application's existing minimum recording duration is three seconds. The existing research models retain their five-second minimum and explicitly labeled limited estimates for QDB windows below ten seconds and Challenge regions below thirty seconds. A shorter window is unsupported, not automatically unreadable ECG. A limited estimate is outside the primary training-duration domain and is not independent evidence of readability. No universal quality meter is enabled.

Historical reads use a presentation adapter: they display “Historical analysis — not reassessed,” with current assessment unavailable. They do not change archived bytes, revisions or conversation history. Explicit quality reanalysis creates a new revision. Legacy numeric quality scores are not reinterpreted as current results. Historical selected regions retain the historical state until reanalysis.

Assistant context is measured using the default JSON serialization, including escaping, and stays **strictly below 30,000 characters**. Duplicate aliases and duplicate SQI window representations were removed. Large whole-recording window lists and summaries are reduced before selected evidence. Selected evidence, validity, model identity and limitations are not silently clipped by the size reducer. If the retained context cannot fit, the API returns `provider: unavailable`, `context: null`, and makes no provider call. The existing explicit selection caps (100 peaks/RR intervals, 20 events/windows) remain documented in context.

## Scientific targets and source contracts

Stage A asks whether QRS complexes can be identified reliably **throughout the interval**. A partially unreadable interval is not clear. Stage B asks whether detailed morphology is interpretable, conditional on reference QRS usability. Detector performance measures the actual algorithm against beat references; it is a separate target.

The project targets are ≥95% warning/review on reference-unreadable intervals and ≥70% no-warning on reference-readable intervals. These are research requirements, not clinical standards. Unknown reference labels remain separate; reference uncertainty does not itself alter the model's routing decision.

| Source | Permitted use / unresolved requirement |
|---|---|
| BUT-QDB | Native development and historical evidence. Existing exposed patients cannot satisfy new-patient quotas. [Official quality definitions](https://physionet.org/content/butqdb/1.0.0/). |
| LTSTDB | Previously evaluated patients 029, 056, 057, 060, 062, 076, 080 remain proxy stress evidence. New patients require direct interval QRS labels and verified identity/lineage. |
| VitalDB | Candidate independent domain. Waveform/time alignment evidence and new direct QRS labels required; ambiguous severe-Noise CSV boundaries cannot establish interval truth. [Official documentation](https://physionet.org/content/vitaldb-arrhythmia/1.0.0/README.md). |
| SEU-AM-ECG | Exploratory until authoritative episode-to-patient linkage is documented. |
| ECGAssess | Disputed lead associations excluded. New direct labels must remain separate from original labels; source overlap with Challenge 2011 must be tracked. |
| Challenge 2011/2017 | Separate acceptability/noise tasks; recording labels do not become window QRS truth. |
| MIT-BIH/NSTDB | Detector and controlled-corruption evidence; not automatic interval quality labels. |

Contracts check recorded identity, linkage, alignment, source hashes, interval boundaries, lead, role, exposure and reviewer evidence. Documentation fields must refer to a real custodian-reviewed qualification record. Automated validation cannot establish the truth of a person's credentials or an unsupported source declaration. Missing fields fail with a specific reason; filling a field with a guess is not qualification.

## Reviewer workflow

The project lead confirmed that reviewers are not arranged. [Recruitment and onboarding materials](reviewer-onboarding.md) now include independent-review instructions, blank intake forms, qualification evidence records, packet-bound assignment and local release commands.

1. Recruit two qualified reviewers and a third adjudicator using the onboarding materials. Record verified qualifications, actual participation/independence agreement and blinding attestations, then run `assign-reviewers`. `R1` and `R2` are slots, not invented reviewers. The original minimal registry templates are preserved but no longer suffice for current imports.
2. Give each reviewer their own ZIP. Open its `index.html` locally; no server, account or network is required. Review raw ECG using the labeled amplitude axis and time zoom. The bundle contains no source label, model output, beat marker or source identity.
3. Record readable, unreadable or uncertain, contamination/uncertainty intervals in seconds, morphology when applicable, and notes. Download the response JSON. Local browser storage is only a convenience; the JSON export is the handoff artifact.
4. Import both responses. The importer checks packet/version identity, case completeness, duplicate responses, qualified person identity, independence attestation and intervals. Disagreement produces an adjudication template and remains incomplete until resolved by the third reviewer. An adjudicator may retain `uncertain`; binary labels are not forced.
5. Preserve original response files and the merged output. Original labels, independent reviewer responses, disagreements, response hashes and adjudication rationale remain distinct.

The diagnostic packet uses historical development errors and same-class, same-patient correct matches where available, selected from saved B predictions at threshold 0.5. It is difficulty-enriched, not prevalence representative. Missing strata are reported in the custodian diagnostics. It contributes **zero** new-patient windows.

The new LTSTDB pilot is separate from that diagnostic packet. [Patient reservations](cohort-reservations.json) fix 20 development patients, 20 calibration patients and 20 LTSTDB final patients; 13 remain unallocated and seven previously exposed patients remain excluded. Only development waveforms and annotations were acquired. Acquired development patients and their linked recordings cannot be reassigned to a later untouched role. No calibration/final waveforms were inspected in this preparation. Another 20 final patients in a second acquisition domain still need qualification.

The completed pilot has 80 uniform-time windows, 200 uniform fallback windows, 80 source non-normal-beat examples and 40 relatively low-amplitude examples. None was selected from a source URD interval. The target readability classes, genuine rhythm types and severe/partial corruption must be established by expert review; achieving the numerical window quota does not establish this scientific support. Only required source byte ranges were downloaded; complete header/annotation checksums, exact range boundaries, range hashes and WFDB decoding parity were verified. Published full-DAT hashes were retained but not independently recomputed.

New-patient targets remain 400 windows/20 patients for development, 400/20 additional patients for calibration, and 800/40 additional patients for final evaluation. The final collection covers the development acquisition domain and another domain withheld from both fitting and calibration. Initial review time is approximately 27–53 reviewer-hours for two reviews of all 1,600 windows, excluding setup and adjudication. Sample size alone does not establish precision or class support.

## Research commands

Run from `backend` using `.venv/Scripts/python.exe`. Every output is created exclusively; existing outputs are not replaced.

```powershell
.venv/Scripts/python.exe -m research.step8_integrity verify
.venv/Scripts/python.exe -m research.step8 audit --input research/step8-output/development-diagnostic-v1/R1
.venv/Scripts/python.exe -m research.step8 qualify --manifest qualified-cases.json
.venv/Scripts/python.exe -m research.step8 packet --manifest qualified-cases.json --waveforms raw-windows.npz --output research/step8-output/new-patient-v1
.venv/Scripts/python.exe -m research.step8 import --manifest packet/custodian/manifest.json --registry assigned-reviewers.json --r1 R1-responses.json --r2 R2-responses.json --output merged-reviews.json
```

For adjudication, rerun the import with `--adjudications adjudication.json` and a **new** output path. Packet manifests wrap cases in `cases`; qualification, feature and experiment inputs are a JSON list of case rows. The import result carries that list in `rows`; retain the whole import result and export its `rows` unchanged to the next stage. NPZ keys are anonymous case IDs and values are original, physical-mV arrays. See `contracts.py` and `review.py` for required fields and versions. Do not copy diagnostic rows into the new-patient manifest.

```powershell
.venv/Scripts/python.exe -m research.step8 features --manifest annotated-case-rows.json --waveforms raw-windows.npz --output extracted-features.json
.venv/Scripts/python.exe -m research.step8 experiment --manifest full-role-manifest-with-features.json --mechanisms qualified-mechanism-review.json --output experiment-v1.json
.venv/Scripts/python.exe -m research.step8 calibrate --candidate selected-candidate.json --manifest full-role-manifest-with-features.json --output calibration-v1.json
.venv/Scripts/python.exe -m research.step8 freeze --candidate selected-candidate.json --calibration calibration-v1.json --manifest full-role-manifest-with-features.json --output frozen-v1.json
.venv/Scripts/python.exe -m research.step8 evaluate --frozen frozen-v1.json --manifest full-role-manifest-with-features.json --output evaluation-v1.json
```

The feature command also wraps its unchanged case rows in `rows`. Keep one complete role manifest for cross-role identity/lineage checks; extract the `candidate` object from a successful experiment result to `selected-candidate.json`. A custodian should retain final-test waveforms/labels and perform its fixed feature extraction without providing case-level final results to model development. These workflows do not send data to external services.

### Prespecified experiment

B uses spectral SQI, detector agreement, mean template correlation, Clifford-style basSQI and kurtosis. C adds matched detector candidates per second, valid complete nonconstant XQRS templates divided by XQRS candidates, and the tenth percentile of finite retained-template correlations. Candidate accounting and original morphology-template construction are retained; no feature certifies readability. Zero candidates make the template fraction missing; missing detector execution makes matched rate missing. Explicit missingness flags accompany all model features.

Both families use identical leave-one-patient-group-out folds and the existing L2 C=1 logistic configuration (lbfgs, tolerance 1e-8, 1000 iterations, seed 20260914). Medians, means and population standard deviations use the training fold only. Each class has equal total weight, then patients within that class have equal weight. Effective weight support is reported. A feature needs finite support from at least three patients in each reference class. An all-missing row or unseen missingness pattern routes to review.

Selection is fixed before patient fitting: evaluate the 0.5 OOF warning policy, minimize summed shortfall from 95%/70%, then improve readable clearance if both meet targets. C must improve this objective and must not reduce either evaluable rate for any patient; ties retain B. This conservative operational definition of a new failure is explicit in the result. If the selected family's development policy misses either target, no candidate is exported. Qualified mechanism review must describe the observed cause addressed by each added feature. No hyperparameter search or repeated feature addition is automated.

### Calibration, final evaluation and measurement utility

Sigmoid calibration uses a separate cohort with documented sampling distribution and natural sample weighting (fixed L2 C=1). A nonpositive slope or inadequate support blocks continuation. Threshold selection requires both targets, maximizes readable clearance among passing thresholds, and reports explicit detections, abstentions, errors, coverage, Brier score and reliability bins. Calibration success is not independent confirmation.

The frozen artifact binds candidate, preprocessing, calibrator, threshold, source/annotation manifest, code hashes and dependency versions. Final patient/group/lineage claims are written before scoring in the central local `research/step8-output/final-patient-claims` journal, and the output cannot be reused. Qualification rejects those identities from later new-patient cohorts; changing the output filename does not create a fresh test. Preserve this journal with the study records. Domains are reported separately, with pooled and equal-patient results, classifier-only rates, policy outcomes and artifact/lead/rhythm/missingness/partial-contamination strata. Missing stratum metadata is explicitly `unspecified`.

Patient-cluster bootstrap uses 2,000 replicates with seed 20260916 and one-sided 95% lower bounds. Each rate needs at least ten supporting patients; sparse or degenerate estimates remain inconclusive. Point estimates meeting 95%/70% are preliminary. Both bounds must meet targets in every tested domain to pass the scientific gate. Final-test failure requires a documented new research cycle and fresh confirmatory data. The tooling cannot make an already exposed cohort independent by changing its filename.

`measurement` accepts reference/detected beat times in seconds, duration, accepted intervals, and independently readable intervals. It preserves original sensitivity/PPV/F1/timing/heart-rate metrics and adds restricted metrics, coverage and readable retention. Only originally adjacent beats wholly inside one accepted contiguous interval contribute restricted RR values. Excluded gaps are never bridged. `cached-measurement` applies this accounting to the historical Step 2 cache, with readable retention null because independent interval quality labels are absent.

## Promotion and remaining work

No new candidate is registered in production. Qualified labels and mechanism review precede fitting; separate calibration precedes frozen evaluation; independent measurement benefit precedes shadow integration. Shadow integration must verify numerical parity, latency, persistence, reports and assistant explanations, and preserve rollback to descriptive measurements/review-required status. These dependent experiments are pending, not simulated successes.

Stage B uses reference QRS-usable examples and must also be tested with actual upstream routing. Waveform delineation needs landmark-reference validation. Diagnosis and live acquisition remain separate milestones. Existing forward/backward filtering is offline; streaming requires a new causal-filter and timing design. Stronger filtering is not assumed to improve measurements or preserve morphology.

## Verification

See [initial verification](verification.json) and [pilot verification](pilot-verification.json) for executed checks and their scope. Scientific workflow tests use explicitly synthetic fixtures and temporary files, never fabricated expert annotations in the project collection. Application browser checks use an isolated database; pilot packet checks run offline. No external AI provider or reviewer was contacted. Protected historical artifacts are rechecked separately from source-code changes.
