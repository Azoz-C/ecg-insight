# Priority 6D scientific-readiness handoff

## Purpose and authorization boundary

Phase 6D is a separate scientific-readiness and reference-qualification stage. It is not authorization to tune on a sealed cohort or promote a candidate. Phase 6C closure classifies independent scientific evaluation as **BLOCKED**. This is a handoff specification; no alternative dataset is acquired or qualified here.

## 1. Investigate ISP ECG delineation dataset v2

Phase 6B-R ranked ISP ECG delineation dataset v2 as the first conditional resource to investigate ([assessment](../phase6br/alternative-datasets-assessment.md)). It is not an established independent test. Before acquisition or scoring, resolve and retain evidence for:

- Exact v2 release identifier, DOI 10.5281/zenodo.14679837, file manifest and checksums. Reconcile the 475 records in v2 metadata with 499/530 counts in earlier release/paper material.
- Original acquisition sampling rate, native signal files, units and sample grid. A 1,000 Hz rate described for model experiments does not establish native acquisition rate. Verify annotations map to original waveform samples.
- Number of distinct subjects, subject linkage, repeat/overlapping recordings, source cohort and overlap with QTDB, LUDB or other exposed development resources. Do not re-identify participants.
- Whether P/QRS/T boundaries are lead-specific, complete and native-grid; whether peaks are present; representation of absent/ambiguous waves; and encoding of beat-to-wave relationships.
- Annotation provenance: creators claim delineations by two cardiologists, but reviewer roles, independence, tooling, adjudication, uncertainty, completeness and automated assistance require verification.
- NeuroKit2, ECG Insight and other algorithm-development exposure. A missing citation is not evidence of non-exposure.
- Rights: v2 metadata lists CC BY-ND 4.0. Obtain rights review for waveforms, annotations and derived results; a paper license is not a substitute for the dataset license.

If provenance, rights, subject grouping, label semantics or overlap cannot be bounded, classify ISP v2 as development/descriptive only or reject it for independent testing.

## 2. Qualify reference semantics

A qualified ECG expert must establish which annotation endpoints represent same-lead P, QRS and T waves and which P/T groups belong to each QRS. The process must:

- Use a prespecified allowed cohort with adjacent-cycle context.
- Preserve original labels and source indices; distinguish annotated boundaries from derived estimates.
- Record supported association, absent wave, ambiguous, not assessable and unsupported pattern separately.
- Preserve uncertainty, reviewer disagreement and missing labels in denominators.
- Use independent qualified reviewers where feasible, blinded to algorithm identity and predictions, with prospective disagreement rules and documented qualifications.
- Never infer an anatomical R/Q/S from a generic QRS marker, pair nearest P/T annotations as truth, invent endpoints or choose algorithm-favorable interpretations.

Until same-beat P/T identity is qualified, PR, QT and P-duration reference errors remain NOT_EVALUABLE.

## 3. Establish independent test custody

Before sealed evaluation:

- Use an independently authenticated custodian with no shared developer account or credentials.
- Store the complete archive and sealed partition where developer identities have no direct read access, enforced by OS/infrastructure authorization.
- Test and record a developer identity's denied read attempt. An allowlist, path name, read-only bit or checksum is not isolation.
- Keep immutable partition identity, source manifest, access policy and tamper-evident logs under custodian control.
- Restrict execution to the frozen evaluator; release only prespecified aggregates.
- Define accidental exposure response, partition retirement after scoring and restrictions on later tuning.
- Do not use the provisional LUDB reserve: upstream exposure and shared-account custody disqualify it as an untouched test.

This custodian identity and denied access have not been established.

## 4. Freeze dataset-specific mapping and matching

Before candidate results are visible, specify sampling frequency, timestamp origin, integer indexing, units, lead order/polarity, filtering lineage, and the mapping of every expert label to original source samples. Define rounding, region endpoint conventions, resampling offsets and annotation uncertainty. Freeze same-lead one-to-one matching, endpoint definitions, duplicate/unmatched handling, absent/partial waves, invalid spans, boundary-limited beats and unmatched R detections. Never select a nearby landmark based on candidate error.

## 5. Obtain prospective scientific acceptance requirements

Independent clinical and statistical experts must approve the criteria before independent accuracy scoring. Resolve rather than invent:

- Intended claim and separation of software correctness, engineering qualification, experimental accuracy and clinical validation.
- Coverage/abstention, median/tail error, signed bias, false-valid outputs and failure limits by lead, rate and morphology.
- Subject-cluster uncertainty, subgroup and multiplicity handling, and reporting of unfavorable results.
- Number of independent subjects and eligible beats required for approved precision or power under clustering and missingness.
- Fixed paired-comparison and bootstrap methods, denominator/missingness rules and non-evaluable endpoints.
- Runtime, memory and source-validity safety requirements appropriate to intended use.

Clinical reference intervals are not algorithm measurement-error thresholds. This closure approves no numerical acceptance limit or sample size.

## 6. Freeze before custodian execution

Before a custodian opens a sealed cohort, hash and freeze candidate/baseline source, commit, configuration and dependencies; R anchors and processing settings; dataset version and subject grouping; partition identity; reference mapping and eligibility; matching; endpoints; statistical plan; acceptance rules; evaluation executable; allowed outputs; and custody/incident/retirement procedure.

The custodian executes the frozen protocol once. Any post-result change requires a new eligible cohort or retirement of the test set and must not be called independent confirmation.

## Carried-forward candidate limitations

The full-beat QRS candidate remains research-only after modest pooled QRS changes and lead-I regression. P/T close-competition v2 has no qualified P/T accuracy evidence and did not increase availability. Midpoint ownership still passes a synthetic missed-R wrong-cycle counterexample; the intervening-slope diagnostic has false flags and missed low-slope cases. Phase 6D must qualify exposure and references before measuring these candidates; this handoff neither selects nor promotes one.
