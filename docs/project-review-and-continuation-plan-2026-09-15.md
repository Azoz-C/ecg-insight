# ECG Insight: project assessment and continuation plan

**Review date: 15 September 2026.**

## Decision

The project has a substantial working research application and a useful, unusually well-documented set of negative and positive experiments. Its current bottleneck is reliable signal-quality assessment across patients and acquisition conditions. The most recent completed scientific step is **7A.3a: a mixed result from the controlled three-feature versus five-feature Stage-A comparison**. A deployable replacement has not been established.

**Recommended next milestone:** a reproducible research application that rejects technically invalid signal, clearly exposes uncertain quality, and measures whether its quality decisions improve the reliability of the actual R-peak/HR pipeline. Pursue new quality labels and a bounded Stage-A experiment while continuing independent application work. Progress to automatic morphology interpretation only after the upstream routing has adequate evidence.

Some proposed remedies can solve specific engineering failures directly. None of the present evidence establishes a complete solution to cross-patient quality classification. New ground truth, independent evaluation, and explicit acceptance criteria are the remaining requirements for that claim.

### Evidence examined

- Repository source, tests, README, scientific reports through Step 7A.3a, and saved prediction tables.
- Relevant project task history, especially **Implement Step 6 design study**, **Define ECG analysis platform goal**, and **Explain Current ECG Problem**.
- Primary dataset documentation and original research linked below.
- Fresh backend suite and frontend type check; count reconciliation and synthetic probes in [review-evidence.json](project-review-2026-09-15/review-evidence.json), reproducible with [verify_review.py](project-review-2026-09-15/verify_review.py).

This review created documentation and a small verification script. It did not change application code, fit a replacement model, download patient waveforms, create new patient predictions, or alter historical experiment results. The four frozen model hashes match the prior manifest.

## 1. Where we have reached

| Component | Current evidence and status | What remains |
|---|---|---|
| Upload and signal handling | CSV/TXT mapping, rate/unit confirmation, input checks, raw preservation, and versioned reprocessing exist | Product WFDB/EDF import, stronger long-record handling, complete propagation of validity and gap masks |
| Viewer and research workflow | Waveforms, filters, regions, beat exploration, comparisons, annotations, reports, and saved sessions exist | Refresh browser verification after subsequent changes; usability and performance work |
| Processing | Configurable offline filters, R detection, RR/HR statistics, and descriptive SQIs exist | Broad detector validation and independent measurement-error assessment; no validated P/Q/S/T delineation |
| Assistant | Structured measurement context, demo mode, optional provider adapter, and reference checks exist | Context-budget regression and evaluations of actual configured provider behavior |
| Current application quality | Frozen native QDB classes plus a separate Challenge 2017 noise warning are integrated | Current quality outputs have demonstrated errors; no universal 0–100 score is justified |
| Stage 0/A research | Validity gate and binary QRS-usability baseline implemented; several failure analyses completed | Stage 0 is not integrated into the application quality path; Stage A has not demonstrated transportability |
| Latest five-feature candidate | Development leave-one-subject-out comparison completed | No final all-development model was exported; no external evaluation of this candidate exists |
| Stage B, diagnosis, live hardware | Design or interface placeholders | Morphology model, diagnostic classifier, streaming acquisition and causal filtering remain future work |

The generic classifier registry is still unconfigured. Quality classifiers and a diagnostic/rhythm classifier are different capabilities. Similarly, the application's current two-model warning combination is different from the proposed Stage 0/A/B hierarchy.

Source: [README](../README.md), [runtime integration report](step1-runtime-correction.md), [Stage-A baseline](step7a-qrs-usability-baseline.md), [latest redesign](step7a3a-stagea-feature-redesign.md).

### The experimental sequence and what it established

Positive below means **QRS-unreliable** unless explicitly described as a proxy. This avoids confusing sensitivity to unreliability with sensitivity to usable ECG.

| Experiment | Main observation | Defensible interpretation |
|---|---|---|
| Original QDB three-class model | Correct C3 predictions: **13/244 = 5.33%** on its test partition | Aggregate accuracy concealed a major failure on unreadable ECG |
| Independent inference reconstruction | Saved logits/probabilities reproduced to numerical precision | A serialization or feature-order bug does not explain that learned failure |
| MIT-BIH + NSTDB stress study | Main detector mean F1: **0.987** on originals, **0.916** with severe muscle artifact, **0.868** with severe electrode motion; baseline-wander F1 about **0.986** | Corruption effects are task- and artifact-dependent; baseline wander need not destroy QRS detection |
| ECGAssess transfer | Of 1,141 unacceptable leads, 128 predicted C3; **614 entirely flat leads predicted C1** | Serious external failure plus target/provenance limitations; no clean equivalence to native C3 |
| Original Stage-A binary baseline | Test C3: 220 flagged, 23 called usable, one abstained; scored sensitivity **90.53%**, PPV **25.23%** | Important native improvement; one positive test subject and weak probability interpretation remain |
| Frozen Stage A on LTSTDB | **960/1,306 proxy positives missed**; pooled sensitivity **26.49%**, equal-patient sensitivity **20.12%** | Adverse transfer evidence on a different annotation target; not exact C3 accuracy |
| Latest standardized five-feature Model B | Pooled sensitivity **99.75%**; equal-subject sensitivity **90.75%**; subject 100 sensitivity **55%**, subject 124 specificity **67.01%** | Useful development improvement, but inconsistent across subjects and not an externally validated solution |

The original Stage-A baseline was unstandardized. The latest experiment compares **standardized A against standardized B**, so its A is not identical to the original frozen baseline. The LTSTDB result belongs to the original baseline, not Model B. The new audit reconciled the latest A/B and LTSTDB confusion counts directly from saved rows, without rescoring waveforms.

Sources: [QDB summary](../backend/research/reports/butqdb-sqi-v2-summary.md), [noise stress](../backend/research/reports/step2-noise-stress-report.md), [ECGAssess](../backend/research/reports/step5-ecgassess-report.md), [Stage A](step7a-qrs-usability-baseline.md), [LTSTDB](step7a2d-ltstdb-external-evaluation.md), [Model B](step7a3a-stagea-feature-redesign.md).

## 2. Challenges, causes, and feasible remedies

### A. There are many windows but few independent examples of severe unreadability

Development contains 4,860 C3 windows, but **4,733 (97.39%) come from subject 105**. Only five development subjects contribute C3; subject 113 contributes two windows. All native validation C3 comes from subject 122, and all native test C3 from subject 111. Adjacent windows also share noise episodes.

Subject-and-class weighting already addresses domination in the fitting objective. It does not create new patients, and it gives the two C3 windows of subject 113 substantial influence. Recommending the same weighting again would not solve the diversity problem.

**Remedy:** add independently labeled severe-noise phenotypes from new patients and, where possible, a second acquisition domain. Keep patient, recording, contiguous noise episode, lead, and source lineage in the manifest. Cap repetitive episodes for annotation efficiency, and report patient-level results. Additional annotation of existing QDB recordings can enrich development phenotypes but cannot create independent test patients.

**Feasibility:** existing WFDB readers and feature caches support the software. The limiting resource is qualified annotation and independent subjects, not the small logistic model's compute. This is a necessary evidence improvement, not a guarantee of classifier success.

### B. The available labels answer different questions

BUT-QDB separates morphology visibility, preserved QRS readability, and unreliable QRS. This supports the hierarchy conceptually. It does not establish that any specific hierarchy will outperform other models. [Official BUT-QDB definitions](https://physionet.org/content/butqdb/1.0.0/)

The **LTSTDB caveat is material**: its original methods include unreadable intervals arising from noisy ST analysis, as well as intervals where beats are rejected as noisy. Consequently, URD does not certify that every included 10-second interval meets our exact QRS target. Absence of URD plus a reference beat likewise does not certify complete readability. The previous external result should remain adverse proxy evidence, without interpreting every mismatch as a proven QRS-model mistake. [Original LTSTDB methods](https://www.physionet.org/physiobank/database/ltstdb/lt00/node2.html)

**Remedy:** maintain separate native labels, proxy labels, and new direct QRS annotations. Use independent, model-blinded review of a small balanced sample of existing disagreements and correctly classified cases to establish which failure mechanisms are real. Preserve original source labels and add a separate adjudication field. Do not relabel cases just because the model disagrees.

For new ground truth, specify the lead, exact interval, display processing, and question. Have two qualified reviewers label independently, retain uncertainty and artifact subintervals, and adjudicate disagreements. Genuine arrhythmia, a physiological absence of discrete QRS, and artifact must not be collapsed automatically into one noise label. Arrhythmia-sensitive evaluation is supported by original studies showing that SQI discrimination depends on rhythm. [Behar et al., 2013](https://pubmed.ncbi.nlm.nih.gov/23335659/), [Daluwatte et al., 2016](https://pubmed.ncbi.nlm.nih.gov/27454007/)

### C. Similarity and agreement are incomplete evidence of readability

The template feature is calculated from XQRS-selected, successfully aligned, complete beat windows. It describes those retained candidates, not everything that happened in the full interval. Both detectors can share an error. True morphology changes can lower similarity, while repeated artifact candidates can be mutually similar.

The saved external results include high template similarity in URD-positive intervals. That is consistent with the concern, but cannot identify the physical artifact without inspecting and adjudicating waveforms. The new synthetic probe produced template correlation **0.99916** for a pure sine wave when periodic candidates were supplied. The automatic detectors found **no beats** in that sine example. Thus the probe demonstrates the limitation of conditional similarity, not a newly observed full-system artifact misclassification.

**Remedy:** first expose the evidence behind the scalar features: both detector counts, matched count, candidates excluded at edges or for invalid templates, retained-template fraction, and within-window temporal support. Existing agreement components already hold several counts. A research wrapper can collect the rest while keeping frozen feature definitions intact.

After examining development-only evidence, preregister one small coverage-feature block and compare **B versus B + that block** under identical grouped folds. Candidate quantities include retained-candidate fraction and a lower quantile of template correlation. Candidate-free gaps require special care: bradycardia, pauses, and other rhythms can cause them. No gap or low correlation should become a universal noise cutoff.

Five-second auxiliary windows are possible under the current extractor's duration contract, but template estimation may become unavailable at low rates. Do not simply run the existing extractor on two-second windows or pretend those outputs are equivalent to trained ten-second features. If coverage measurements do not improve independently assessed errors, stop that branch.

Source code: [bsqi.py](../backend/app/quality/bsqi.py), [morphology.py](../backend/app/quality/morphology.py). Spectral, moment, and agreement features have research precedent; their names do not confer universal validity. [Clifford et al., 2012](https://pubmed.ncbi.nlm.nih.gov/22902749/)

### D. Deterministic validity handling has not reached the application

**Fresh reproduction:** the full processing `analyze()` function received 2,500 zero samples at 250 Hz. It detected zero beats, but returned QDB Class 1 with probability 1.0, no severe-noise flag, and `no_additional_warning`. On the same input, research Stage 0 returned `signal_invalid / constant_no_information`.

**Remedy:** implement a shared, lightweight signal-validity contract before learned quality inference. Apply it to individual windows as well as whole recordings. Preserve original data, missing-sample masks, and reasons. Expose invalid, unsupported, and uncertain states through the API, report, and assistant. Route invalid input away from learned probabilities.

Do not import the research module wholesale into production: it currently depends on scikit-learn and enforces exactly ten seconds. Separate mathematical validity from model-specific duration support, and decide how partial tails and selected regions are represented. The current importer admits recordings from three seconds, whereas several SQIs need five and Stage A was trained on ten.

**What this solves:** the exact-constant/imputation failure is directly preventable. It will not fix the variable noisy ECG failures: all 2,612 selected LTSTDB windows passed Stage 0. Do not use a new arbitrary low-amplitude cutoff; retain valid low-amplitude ECG and distinguish acquisition failure from physiology.

### E. Probability values and a threshold of 0.5 do not establish trustworthy decisions

In the original Stage-A test's 0.9–1.0 score bin, mean predicted unreliability was 0.9474 while observed C3 frequency was 0.2850. Class/subject-weighted fitting changes the effective distribution. A displayed probability is therefore not automatically the user's probability of unreadability.

The latest Model B has excellent ranking in some difficult subjects but poor decisions at 0.5. This means operating-point selection deserves study; it does not prove that one threshold works everywhere. Earlier LTSTDB misses were often far from 0.5, and false alarms also had high scores.

**Remedy:** once the target, features, and population are fixed, reserve patient-disjoint calibration data. Evaluate calibration and decision thresholds separately from fitting. Support a review/abstain state, and measure the error-versus-coverage tradeoff. Preserve all abstentions in reported denominators. A confidence-band abstention rule alone can retain confidently wrong examples, and range-based out-of-distribution checks cannot detect all shifts.

Selective prediction is an established framework, but its published guarantees do not automatically transfer to this ECG setting or to distribution shift. [Selective-classification foundations](https://www.jmlr.org/papers/v11/el-yaniv10a.html)

### F. Software verification and research preservation are conflated

Fresh verification:

| Check | Result |
|---|---|
| Backend `.venv/Scripts/python.exe -m pytest -q` | **239 passed, 2 failed**, three warnings, 71.37 seconds |
| Frontend `npm.cmd run typecheck` | Passed |
| Four frozen model hashes | All match previous manifest |
| Latest A/B and external saved confusion counts | Independently reconciled |
| New browser/build/deployment checks | Not run in this review |

The failures are:

1. `test_regions_context_followup_and_no_ai_fallback`: serialized context is **30,078 characters**, exceeding the test's 30,000-character limit. The code duplicates several quality fields/aliases and contains both ordinary and native quality-window summaries. Compact the assistant-specific representation and implement a budget that preserves selected evidence and limitations. Do not merely raise the limit or truncate JSON arbitrarily. The test outcome alone does not prove an external provider rejected the request.
2. `test_frozen_models_and_runtime_match_before_manifest`: it compares the current application to a Step-3 historical snapshot. Four app files differ: `models.py`, `ai/context.py`, `ai/providers.py`, and `quality/research_runtime.py`; these are documented later runtime-integration changes. Keep historical manifests immutable, and scope historical reproduction to its original code snapshot. Test current runtime contracts separately. All four model artifacts themselves still match their frozen hashes.

The Git repository has **no commits**, and the working project is untracked. Establish a reviewed source baseline and separate manifests for large data/model artifacts before another implementation series. The current ignore file excludes extracted datasets and models but not all training archives. Review exclusions before committing; retain artifact hashes and retrieval/provenance records. Do not overwrite historical hashes just to make a regression check pass.

## 3. Dataset strategy with a practical fallback

| Source | Appropriate next role | Evidence still needed / fallback |
|---|---|---|
| BUT-QDB | Native development and historical benchmark | More severe-noise subjects are required; new labels within existing subjects enrich development only |
| Existing seven LTSTDB patients | Exposed proxy stress benchmark; blinded disagreement adjudication | Preserve original results and proxy labels; do not advertise reuse as untouched validation |
| Additional LTSTDB patients | Candidate for new direct-QRS annotation and patient-disjoint development/evaluation | Audit prior exposure and source lineage, lock patient roles, then annotate exact windows. New patients from this source test patient transfer within a known domain, not an entirely unseen domain |
| VitalDB | Strong semantic candidate for a distinct acquisition domain | Obtain authoritative severe-Noise interval boundaries and corresponding waveforms, or independently annotate selected raw windows under our protocol |
| SEU-AM-ECG | Ambiguous-artifact stress examples | Need episode-to-patient/source mapping for independent-patient claims. Without it, retain exploratory status |
| ECGAssess | Published lead-label stress evidence; technical/provenance audit | aVR/aVF mapping conflict and exact annotation protocol remain unresolved; it shares original waveforms with Challenge 2011 |
| Challenge 2011/2017 | Separate research tasks, weak/proxy evidence, historical comparators | Recording acceptability or rhythm-classification noise is not automatically a ten-second per-lead QRS label |
| MIT-BIH + NSTDB | Detector-performance and controlled corruption evaluation | SNR is not a human quality class. Related source windows and noise excerpts must remain grouped |

LTSTDB contains 80 subjects in 86 records and documented subject grouping, so additional patients are a concrete candidate pool, although their exact eligible QRS labels have not been established here. It also contains recordings overlapping the European ST-T source, which matters when choosing later evaluation datasets. [Official LTSTDB](https://physionet.org/content/ltstdb/1.0.0/)

VitalDB's official documentation explicitly distinguishes severe Noise from poor morphology with visible QRS and states that raw ECG is distributed separately. The previous audit's unresolved interval serialization remains a real obstacle; a plotting convention is insufficient. A narrowly specified author request would ask for continuous severe-Noise start/end intervals, channel/time origin, endpoint conventions, missing sections, and case-to-patient grouping. No message was sent during this review. If that evidence is unavailable, use a new independent annotation protocol instead of inferring labels from blank rows. [VitalDB README](https://physionet.org/content/vitaldb-arrhythmia/1.0.0/README.md), [local semantics audit](step7a2a-vitaldb-noise-semantics.md)

SEU includes genuine ambiguity, and its documentation explicitly describes that concern. The released mapping deficiency remains separate from its scientific usefulness. [Official SEU repository](https://github.com/mato00/SEU-AM-ECG), [local preflight](step7a2b-seu-preflight.md)

### Annotation pilot

Start with approximately **200–400 ten-second windows across 15–25 new patients**, aiming for several distinct artifact episodes per patient and both readable and unreadable examples where available. These are workload planning numbers, not a power calculation or a validated minimum. Include morphology variation, low amplitude, ectopy, missing templates, saturation, periodic artifacts, and partial-window contamination.

- Separate a difficulty-enriched development sample from a representative evaluation stream. Model disagreement may select development cases, but must not determine final test selection or be shown to annotators.
- Reserve final-evaluation patients before looking at their waveforms or predictions. Keep every lead, session, overlapping window and derived corruption with its patient/parent record.
- Record native sampling rate, physical gain/baseline, raw hash, lead, start/end samples, annotation version, reviewer, final adjudication, uncertainty, and source label in separate columns.
- Show a standardized raw view and only prespecified auxiliary views; record exactly what was visible. Do not let the evaluated model choose the display filter or peaks. Other leads may support a separately identified secondary review, but cannot silently define a single-lead primary target.
- Store reviewer disagreement rather than forcing every example into a binary class. Report agreement, class-specific disagreement, and whether target wording requires revision.
- After the pilot, estimate annotation yield and patient/episode clustering, then size further collection around the chosen error and precision requirements.

At an assumed **30–60 seconds per window per reviewer**, 400 windows require roughly **7–13 reviewer-hours** for two reviewers, before adjudication and setup. This is a planning estimate to measure during the pilot. Access to appropriately qualified reviewers has not been confirmed.

Do not claim a narrow confidence interval by counting adjacent windows as independent. For illustration only, zero errors in 59 independent Bernoulli observations gives a one-sided exact 95% upper bound just under 5%; 59 windows from one noise episode do not meet that independence assumption. More complex patient-clustered sampling needs a corresponding uncertainty design.

## 4. Implementation sequence and decision gates

Estimates below are focused engineering effort for one developer, assuming the current environment; they exclude waiting for annotations, author responses, and clinical validation. They are not delivery guarantees.

| Order / work package | Concrete deliverable and likely implementation location | Verification / exit condition | Effort estimate |
|---|---|---|---|
| **P0: establish reproducibility** | Reviewed source baseline; experiment/data exposure ledger; immutable artifact manifests; repair context-budget and historical-snapshot tests | Full suite passes for the intended current-runtime contract; historical reproduction remains separately auditable | 1–2 days |
| **P0: integrate technical validity** | Shared lightweight validity module; routing in `app/quality/research_runtime.py`; statuses in models, quality panel, report, assistant | Exact constants, all-missing and unsupported inputs never receive usable probabilities; valid low-amplitude inputs preserved; partial tails, gaps, selected regions, and mixed-validity recordings tested | 1–2 days |
| **P1: adjudication pilot and target lock** | Annotation protocol, patient-role manifest, reviewer worksheet, per-window reasons and masks | Labels are reproducible enough for the intended task; unresolved cases explicit; no forced proxy equivalence or subject leakage | 1–2 days tooling + reviewer time |
| **P1: diagnose coverage failures** | Research-only detector/template component export; development error packet plus matched correct cases; raw/native-rate provenance checks | Determine whether failures are target mismatch, skipped contamination, repeated artifacts, rhythm variation, or acquisition shift; unknown causes stay unknown | 2–3 days + review |
| **P2: bounded model experiment** | Standardized A/B references; B versus one preregistered coverage block if diagnosis supports it; grouped preprocessing and evaluation | Report all patient/episode errors and abstentions; candidate must address the prespecified failure without unacceptable loss elsewhere. If unchanged, stop that feature branch | 2–4 days after labels |
| **P2: calibration and final evaluation** | Patient-disjoint calibration; frozen model/preprocessing/thresholds; independently selected direct-QRS test; error/coverage report | Meet prespecified research-use error, coverage, and uncertainty requirements on new patients; failures remain failures, and the test is not retuned against | 2–3 days after sufficient data |
| **P3: connect quality to actual measurements** | Parallel raw/filter measurements and reference R-peak benchmark; quality-aware HR/RR outputs with original data retained | Accepted intervals improve or preserve detector reliability at useful coverage; gaps/abstentions do not silently bridge RR intervals; report arrhythmia subgroups | 2–4 days |
| **P4: morphology and later functions** | Conditional Stage B, then delineation, optional classifier, later streaming | Each new scientific output has its own ground truth and external evaluation; upstream errors evaluated end to end | Separate milestones |

The next scientific step should therefore be **Step 7A.4: target adjudication and failure-coverage pilot**, alongside P0 engineering. It should not be another unrestricted feature search or immediate promotion of Model B.

### How to judge candidate success

Before evaluation, choose the intended action: advisory review flag, automatic measurement exclusion, or a research-only descriptive result. They have different costs of false reassurance and excessive rejection. The repository does not contain an agreed acceptable error rate for the new model. Inventing a clinical threshold from these results would be unjustified; the protocol must fix numerical error/coverage objectives before tuning.

At minimum report:

1. **False-usable fraction among all reference-unreadable windows:** unreadable windows accepted / all unreadable windows, with invalid and abstained outcomes listed separately.
2. **Contamination among accepted windows:** unreadable accepted / all accepted. This measures what a user sees after acceptance and depends on prevalence.
3. Sensitivity, specificity, precision, and calibration among scored cases, plus all-input coverage and abstentions by reference class.
4. Equal-patient metrics, every patient's counts, artifact/lead/rhythm strata, and patient-clustered uncertainty. Small subgroups must be reported as imprecise, not silently averaged away.
5. On suitable beat references: main detector sensitivity, PPV, F1, timing error and HR error, before and after quality routing. The quality label and detector outcome remain distinct targets.

Select features and hyperparameters within patient-grouped development; any search requires an inner grouped selection loop. Preserve all augmentations with their source patient and reserve independent noise sources/episodes where possible. Keep the final model, calibration, and thresholds fixed for the final test. A test used to redesign the model remains historical evidence; future results on it are development-informed, even if its rows never entered fitting.

## 5. Continuing the rest of the project

### Filtering and R peaks

Filtering can improve a downstream task, but cannot reliably reconstruct all information lost to corruption. Electrode-motion artifact can resemble ectopic beats and is specifically difficult to remove with simple filters. [Official NSTDB description](https://physionet.org/content/nstdb/1.0.0/)

Retain the immutable raw branch, then compare a small prespecified set of processing choices using actual detector errors and waveform preservation. Do not optimize the filter solely to increase the quality model's score: its SQIs may reward smoothing or repeated structures while clinically meaningful details disappear. Current defaults include both a 0.5 Hz baseline high-pass and a band-pass with a 0.5 Hz lower cutoff; test the combined response and edges explicitly before adding further stages. Sampling-rate harmonization requires anti-aliasing and consistent evaluation; resampling alone cannot undo device filtering, lead changes, or label differences.

Existing stress evaluation is reusable. Its ±150 ms beat-match tolerance and F1 summaries should be accompanied by timing-error statistics for uses sensitive to precise R location. Reference matching must be one-to-one, and non-beat annotations must stay excluded according to their meaning. Do not label every low-SNR sample as C3 or every high-F1 window as morphology-usable.

### Stage B and waveform delineation

Prepare Stage-B labels and tools while Stage A is being evaluated. Train B on **reference QRS-usable** examples, not only on examples the current Stage A accepts. First report B with true upstream labels, then the full cascade with predicted routing. Otherwise an apparently good B can hide upstream selection failures.

P/Q/S/T timing and QT/QRS-duration claims require landmark truth and task-specific timing evaluation. The QT Database is a concrete later candidate, with selected annotated beats and source overlap that must be checked against existing datasets. It is not a whole-record quality-label dataset. [Official QT Database](https://www.physionet.org/content/qtdb/1.0.0/)

### Assistant, imports, and hardware

Continue work on context compaction, accurate explanation of invalid/uncertain states, test fixtures, metadata handling, and reports independently of model retraining. Retain structured numerical evidence as the assistant's source of measurements. A different language model will not correct a signal-classification target or restore missing ECG information.

Product WFDB support can reuse research readers but needs careful lead/unit/timebase and annotation isolation. The current default two-million-sample upload limit is about 33 minutes at 1,000 Hz or 133 minutes at 250 Hz; it is not a complete 24-hour wearable workflow. A later long-record design should use chunks, cached features and asynchronous jobs with overlap/edge handling, rather than loading all records into the current request path.

Treat live acquisition as a separate phase. Existing forward/backward filters use future samples, so a streaming implementation requires causal/stateful filters, packet-loss and timing handling, and a new latency/accuracy benchmark. Multi-lead or accelerometer evidence may help an explicitly supported hardware configuration; it cannot be a hidden dependency of arbitrary single-lead uploads.

## 6. Second-pass scientific and implementation review

This section deliberately challenges the proposed remedies rather than assuming that plausibility equals success.

| Proposed remedy | Why it is scientifically reasonable | How it could fail | Final assessment |
|---|---|---|---|
| Technical validity before quality inference | Exact constant/all-missing inputs lack measured time-varying information; current failure reproduced | Overbroad near-flat rules could remove genuine low-amplitude physiology; importing research duration policy blindly could reject valid short views | **Implementable now; resolves the demonstrated constant-input failure only** |
| More independent direct-QRS labels | Addresses missing patient/artifact support and proxy ambiguity | Reviewer disagreement, biased difficult-case selection, or another device-specific cohort could reproduce the problem | **Highest-priority scientific investment; requires qualified reviewers and adequate holdout design** |
| Detector/template coverage measurements | Tests a mechanism omitted by current scalar summaries | Periodic artifacts may still pass; genuine pauses or varied beats may appear unsupported | **Implementable hypothesis; adopt only after controlled improvement** |
| basSQI and kurtosis (Model B) | Actual internal improvements exist, including template-missing cases | Subject 100 worsens; basSQI's fitted direction is not a universal quality rule; no external candidate test | **Retain as a comparator/candidate, not a solved model** |
| Threshold selection and calibration | Addresses operating point and probability interpretation after fitting | Cannot create missing discrimination; pooled calibration can hide patient shift | **Necessary later; insufficient as the sole remedy** |
| Abstention/review routing | Allows unsupported evidence to remain explicit | Can reject nearly everything or retain confidently wrong cases | **Useful only with measured coverage, errors, and calibrated expectations** |
| Synthetic corruption | Controlled inputs expose artifact-specific detector behavior | Noise diversity is limited; additive mixtures do not replicate all real contact failures | **Secondary robustness tool; not a substitute for real quality truth** |
| Larger neural model or nonlinear classifier | Could learn interactions/waveform patterns missed by linear SQIs | Tiny independent support encourages source shortcuts; can worsen confidence under shift | **Defer until data and target problems are addressed; not the next default step** |
| Separate Stage A and B | Matches different analysis tasks and supports explicit routing | Upstream false acceptance propagates; hierarchy itself does not improve features or labels | **Sound design hypothesis; evaluate the cascade, not just each stage** |
| Stronger filtering / automatic denoising | Some artifacts are suppressible and detector utility is measurable | Can erase morphology or create misleading regularity without recovering truth | **Only adopt task-validated changes; no automatic information-recovery claim** |

### Prioritized conclusion

1. **Fix the known technical-validity and test/provenance problems first.** These have concrete implementation paths and clear checks.
2. **Resolve target ambiguity and independent-patient support next.** This is the central scientific dependency.
3. **Test one mechanism-based feature improvement, then calibrate and evaluate on reserved patients.** Preserve negative results and stop unproductive branches.
4. **Continue useful application and detector-validation work throughout.** Reserve automatic morphology interpretation, a universal quality meter, and clinical claims until their own evidence exists.

The realistic objective is progressive, measured reliability with explicit limitations. The current work has identified several reasons the model fails and one directly reproducible runtime defect. It has not yet demonstrated that a new classifier solves the remaining generalization problem.
