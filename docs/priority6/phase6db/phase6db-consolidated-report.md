# Priority 6 — Phase 6D-B Consolidated Qualification Package

**Consolidated at the user’s request.** This document combines all 10 Phase 6D-B narrative deliverables and all 8 machine-readable JSON artifacts from the committed Phase 6D-B package. The original files remain intact. Heading levels are adjusted only to make the combined document navigable; narrative text, tables, and JSON payloads are preserved. The included integrity manifest inventories the original package and does not hash this consolidation file. Research implementation and synthetic tests remain at their existing code paths.

## Package status

- Phase status: `PHASE_6DB_PREPARATION_COMPLETE`.
- Dataset eligibility: `PROVISIONAL` for ISP v2; not qualified for scoring.
- Custody: `ABSENT`.
- Expert adjudication: `WORKFLOW_READY_NO_REAL_REVIEW`.
- G1 acquisition, G2 development-reference review, and G3 independent scoring: `BLOCKED`.
- Research-candidate promotion: `NOT_AUTHORIZED`.
- Git baseline: `d8cc0160e13ae74a5da99fc1b66f597b96f9fce8`; Phase 6D-B implementation commit: `6f1f8d13108b531d49aa3ee9baf71f808fc8dc91`.

## Contents

1. [author-inquiry-package.md](#deliverable-author-inquiry-package)
2. [external-evidence-register.md](#deliverable-external-evidence-register)
3. [custody-implementation-runbook.md](#deliverable-custody-implementation-runbook)
4. [custody-verification-checklist.md](#deliverable-custody-verification-checklist)
5. [expert-review-workflow.md](#deliverable-expert-review-workflow)
6. [reference-adjudication-readiness.md](#deliverable-reference-adjudication-readiness)
7. [isp-reader-and-acquisition-specification.md](#deliverable-isp-reader-and-acquisition-specification)
8. [scientific-approval-and-gate-register.md](#deliverable-scientific-approval-and-gate-register)
9. [phase6db-verification-report.md](#deliverable-phase6db-verification-report)
10. [phase6db-final-handoff.md](#deliverable-phase6db-final-handoff)
11. Machine-readable JSON appendices
12. Implementation source and tests

## Consolidated narrative deliverables

<a id="deliverable-author-inquiry-package"></a>

## Deliverable 1: `author-inquiry-package.md`

### ISP v2 author inquiry package

**Status: `NOT_SENT`.** No author, Zenodo contact, or institution was contacted during Phase 6D-B. No dataset archive was downloaded.

#### Contact route and provenance

The v2 Zenodo record lists five creators but no designated contact person in its public page. The arXiv paper's author footnote publishes these email addresses in author order: Aram Avetisyan — `a.a.avetisyan@ispras.ru`; Nikolas Khachaturov — `nickhach23@gmail.com`; Ariana Asatryan — `arianasatryan@gmail.com`; Shahane Tigranyan — `shahane.tigranyan99@gmail.com`; Yury Markin — `ustas@ispras.ru`. The article does not identify a corresponding author. The user should select whom to address; the repository does not send messages. Sources: [Zenodo v2 creator list](https://zenodo.org/records/14679837) and [arXiv paper author/contact footnote](https://arxiv.org/html/2406.02711).

Zenodo's own FAQ says research-specific questions should be directed to record authors, for example through their affiliation or record contact information; Zenodo support is not the scientific content authority ([Zenodo FAQ](https://support.zenodo.org/help/en-gb/2-content/211-can-i-get-more-information-about-zenodo-records)). The paper footnote is the only verified public author email route found in this bounded review.

#### Settled public facts and remaining questions

The latest record is v2, DOI `10.5281/zenodo.14679837`, published 2025-01-17, with a 41,016,366-byte ZIP whose published checksum is MD5 `a070d5f7d5ff88ce823dbedc7412ee28`; Zenodo's current API reports `cc-by-nd-4.0` and open access. The v2 page says 475 records. The v1 page says 499, while the paper says 530 in its narrative and 499 in Table 1. The paper explicitly says its experiments resampled records to 1,000 Hz and describes six onset/offset classes; this is not evidence of the archive's native/stored grid or explicit peak labels. The exact creator annotation split, source grid, subject linkage, explicit same-beat P/T mapping, rights-holder authority, and paper split membership remain unresolved. See the [Phase 6D-A provenance audit](../phase6da/isp-v2-provenance-audit.md).

#### Intended use description for review

ECG Insight is preparing a future, controlled research comparison of its frozen existing delineation method and research-only candidates against qualified ECG waveform references. The intended study would preserve record/subject grouping, use blinded expert reference review, report coverage and timing errors with subject-cluster uncertainty, and release only rights-approved aggregate results. It is not a diagnostic deployment, clinical-care tool, regulatory submission, model-training plan, or request to redistribute waveforms or individual labels. No archive has been obtained and no evaluation is authorized. The eventual use and exact endpoints require clinical, statistical, custodian, and rights review before data access.

#### Unsent email draft

**To:** Select from the publicly listed creator addresses above; no corresponding author is designated.
**Subject:** Clarification request: ISP ECG delineation v2 provenance and evaluation use

Dear ISP dataset creators,

We are preparing a controlled research qualification of ECG waveform-boundary references for the ISP ECG delineation dataset v2 (Zenodo DOI `10.5281/zenodo.14679837`). We have not downloaded or inspected the waveform archive and have not evaluated any records. Could you provide or point us to versioned documentation addressing the following?

1. How do the v2 count of 475, the v1 count of 499, and the paper's narrative count of 530/Table 1 count of 499 reconcile? Are these record counts, and is there a non-identifying v1-to-v2 inclusion/exclusion crosswalk?
2. What are the acquisition sampling rate and the sample grid stored in each v2 signal file? On what grid and origin are annotation coordinates stored? If signals or labels were cropped/resampled, what exact transform maps labels to stored source samples? The paper's 1,000-Hz experimental resampling statement does not resolve these source details.
3. How many distinct participants and repeat recordings are represented? Is there a custodian-held record-to-subject key and a subject-grouped split manifest for the paper's ISP training/test work? Are known duplicate/repeat relationships or cross-dataset overlaps documented? We do not request identities.
4. Are P/QRS/T boundary annotations lead-specific? What are the exact boundary-label semantics, coordinate inclusivity, and record/lead identity rules? Does the release contain explicit peaks or only the six onset/offset classes described in the paper?
5. Did both cardiologists independently annotate every record, or did they divide/review records? Were any automated suggestions used? What disagreement, consensus, or third-review procedure was used, and are absent, missing, ambiguous, or not-assessable annotations separately represented?
6. Do labels explicitly link each P/T group to a QRS beat? If not, can you clarify the intended beat interpretation for ectopy, multiple candidates, boundary-limited beats, and ambiguous cycles? We will not infer links from nearest-neighbor timing.
7. The v2 Zenodo metadata identifies CC BY-ND 4.0. Are you the rights holder or authorized contact for the waveform and annotation files, and can you clarify whether controlled internal evaluation, privately stored coordinate-preserving working copies and expert adjudication, and publication of aggregate timing metrics are compatible with the rights you control? We will obtain independent legal review and will not redistribute derived labels without authorization.
8. The paper reports ISP training and test use. Can you identify the versioned records or subject groups in those splits and whether later publicly released models or labels reuse them? Has the ISP dataset or a derivative influenced development of the NeuroKit2 DWT/CWT delineation path or another selected ECG Insight dependency? We seek a bounded provenance statement, not identities.

This request is for documentation only. We would keep any future authorized source data under an independent custodian and would not publish waveforms or patient-level labels. No dataset access, acquisition, or evaluation is requested by this draft.

Thank you for your time.

Regards,
ECG Insight research team

#### Response capture

Do not paste personal identifiers, patient information, or raw data into Git. A recipient's response should be captured in the protected project record, with date, source identity, exact question IDs addressed, attached-document hashes, reviewer/verifier, and any restrictions. Only a privacy-safe status and non-sensitive evidence citation should later be copied into the repository. The blank machine register is [`author-response-register.json`](author-response-register.json).

<a id="deliverable-external-evidence-register"></a>

## Deliverable 2: `external-evidence-register.md`

### External evidence and response register

**Captured:** 2026-11-05. This register distinguishes publicly verified facts from unresolved creator, expert, legal, and custodian evidence. No external inquiry was sent.

| ID | Requirement / question | Current evidence and source | Status | Required clarification / evidence | Before acquisition | Before G2 review | Before G3 scoring | Owner / next action |
|---|---|---|---|---|---:|---:|---:|---|
| E01 | Exact v2 identity and published file metadata | Official Zenodo v2 record/API: DOI, date, file name, size, MD5, license. | `VERIFIED` (release metadata only) | Custodian later verifies downloaded bytes and release manifest. | Yes, identify exact release | Yes | Yes | Custodian obtains official metadata after authorization. |
| E02 | 475 / 499 / 530 count discrepancy | v2 page 475; v1 page 499; paper narrative 530 and Table 1 499. No crosswalk found. | `UNRESOLVED` | Creator explanation; record-level version crosswalk and exclusion rationale, without identities. | No, if exact v2 release remains the target | Yes, before selecting cohort | Yes, before independence claim | Dataset creator/custodian. |
| E03 | Native acquisition, stored signal grid and units | Paper says 1,000-Hz resampling for experiments; archive not inspected. | `UNRESOLVED` | Source/file schema, native and stored rates, units/calibration, lead names/order, origins, transform history. | No | Yes, before parsing/review | Yes | Creator + custodian. |
| E04 | Annotation coordinate mapping | No public source-grid/origin mapping established. | `UNRESOLVED` | Exact label grid, coordinate inclusivity, crop/resample mapping and provenance. | No | Yes | Yes | Creator + reference-adapter reviewer. |
| E05 | Annotation coverage and label semantics | Public source says manual P/QRS/T segments; paper describes six onset/offset classes. | `PARTIALLY_VERIFIED` | Per-lead semantics; boundary definitions; whether peaks exist; missing/absent/ambiguous states. | No | Yes | Yes | Creator + clinical lead. |
| E06 | Cardiologist annotation workflow | Two cardiologists/manual segmentation is stated; per-record independence/consensus is not. | `PARTIALLY_VERIFIED` | Coverage by reader, assistance, independent first pass, disagreement/consensus, uncertainty and retained raw decisions. | No | Yes | Yes | Creator + clinical lead. |
| E07 | Explicit P/T-to-QRS association | No explicit same-beat semantics found. | `UNRESOLVED` | Annotation-group links or approved method for blinded expert adjudication with adjacent context. | No | Yes, before interval references | Yes | Creator + two independent ECG reviewers + clinical lead. |
| E08 | Subject grouping and repeat recordings | Distinct subject count, subject key and repeat structure not public in inspected materials. | `UNRESOLVED` | Custodian-held non-identifying subject-group mapping, repeat recording information, patient-disjoint split. | No | Yes, before sample selection | Yes | Creator + custodian. |
| E09 | Creator paper split membership | Paper confirms ISP training/test use; record/subject membership is not provided. | `UNRESOLVED` | Versioned split membership and later model/label reuse statement. | No | Helpful before development selection | Yes, before independence decision | Creator. |
| E10 | Current pipeline exposure | Defined repository audit found no ISP mention in app/research/tests/history; broad upstream exposure unknown. | `PARTIALLY_VERIFIED` | Bounded algorithm/dependency provenance statement; do not treat silence as non-exposure. | No | No | Yes, for independent-test classification | Project reviewer + creators where they can answer. |
| E11 | Rights and permitted use | Zenodo v2 API reports CC BY-ND 4.0/open; exact archive-component rights and intended-use application not legally approved. | `PARTIALLY_VERIFIED` | Rights-holder authority; controlled research, private working copies/adjudication, aggregate publication, attribution, no derivative redistribution. | Yes | Yes | Yes | Rights holder + qualified legal/data-rights reviewer. |
| E12 | Separate authenticated custodian and destination | None established. | `UNRESOLVED` | Named accountable custodian, distinct identity, institution-controlled secure destination and retention plan. | Yes | Yes | Yes | User/institution assigns custodian. |
| E13 | Developer access denial and protected backups | No independent storage or OS-enforced denial tested. | `UNRESOLVED` | Custodian and verifier execute checklist with access-denial evidence and tamper-resistant logs. | Before data placement | Yes | Yes | Custodian + security verifier. |
| E14 | Clinical endpoint and target-use approval | Prior framework only; no intended use, target population or acceptable error/coverage criteria signed. | `REQUIRES_EXPERT_REVIEW` | Approved primary/secondary endpoints, thresholds, subgroups, false-valid handling and use statement. | No | Review protocol approval required | Yes | Qualified ECG clinical lead/governance. |
| E15 | Statistical precision/sample-size plan | Phase 6A cluster-bootstrap specification exists; sample size, precision and power not approved. | `REQUIRES_EXPERT_REVIEW` | Subject count, event rates, within-subject correlation, precision/power, multiplicity, estimability decisions. | No | Not for annotation workflow itself | Yes | Independent statistician. |
| E16 | Reviewer qualifications and blinding | Workflow prepared; no real reviewers designated or assessed. | `UNRESOLVED` | Verifiable qualifications, distinct identities, blinded review environment, sign-off and secure records. | No | Yes | Yes | Clinical lead + custodian. |

The machine-readable inquiry register is [`author-response-register.json`](author-response-register.json). The actual G1/G2/G3 evidence input is [`gate-evidence-register.json`](gate-evidence-register.json). `UNRESOLVED` and `REQUIRES_EXPERT_REVIEW` are blocking states, never implicit passes.

#### Source set

- [Zenodo ISP v2 record](https://zenodo.org/records/14679837) and public metadata API `https://zenodo.org/api/records/14679837` (retrieved 2026-11-05; metadata only).
- [Zenodo ISP v1 record](https://zenodo.org/records/11472366).
- Avetisyan et al., [arXiv:2406.02711](https://arxiv.org/html/2406.02711), including dataset description and experiment rate statement.
- [CC BY-ND 4.0 deed](https://creativecommons.org/licenses/by-nd/4.0/) and [legal code](https://creativecommons.org/licenses/by-nd/4.0/legalcode).
- Phase 6D-A [ISP provenance audit](../phase6da/isp-v2-provenance-audit.md) and [prospective evaluation criteria](../phase6da/prospective-evaluation-criteria.md).

<a id="deliverable-custody-implementation-runbook"></a>

## Deliverable 3: `custody-implementation-runbook.md`

### Independent dataset custody implementation runbook

**Status: planned, not established.** No account, ACL, storage service, archive, backup, or custodian identity was created or modified in Phase 6D-B.

#### Recommended architecture

Use one institution-managed Windows secure environment (or equivalent institution-managed enclave) administered by IT and operated by a designated custodian. The developer uses a separate ordinary identity on a separate development workstation. The developer must not be local administrator, storage owner, backup/restore operator, encryption-key holder, or member of any group that can take ownership or bypass file ACLs. A second local account on the developer's own administrator-controlled PC is not an independent boundary.

Keep dataset, review, and evaluation material under a root such as `<CUSTODIAN_ROOT>` with separated directories:

```text
<CUSTODIAN_ROOT>/source/       # archive, release metadata, file manifest
<CUSTODIAN_ROOT>/development/  # only custodian-approved development material
<CUSTODIAN_ROOT>/reference/    # source annotations and expert review decisions
<CUSTODIAN_ROOT>/linkage/      # record-to-subject map; custodian only
<CUSTODIAN_ROOT>/sealed/       # frozen independent cohort, custodian only
<CUSTODIAN_ROOT>/runner/       # signed/frozen evaluator environment and inputs
<CUSTODIAN_ROOT>/release/      # aggregate outputs queued for disclosure review
<CUSTODIAN_ROOT>/audit/        # separately administered log export
```

Actual paths and identities belong in a private custody record, not in Git. Protect the whole volume with institution-approved encryption and keep recovery keys with a distinct administrator/custodian role. Backups, snapshots, replicas, temporary extraction, indexing, endpoint protection quarantine, and disaster recovery must inherit the same access policy; the sealed data are not protected if a backup operator or developer can restore them.

#### Setup sequence

1. **Authorize and assign.** The institution/user assigns a named custodian, clinical lead, independent security verifier, and data-rights reviewer. Verify identities and role authority out of band. Sign G1 acquisition authorization only after rights, retention, and destination are approved.
2. **Provision independent environment.** Institutional IT provisions the custodian-controlled host/storage and distinct accounts/groups. Developers receive no administrative or backup bypass. Record OS edition/build, domain or identity provider, group membership, privilege assignments, encryption configuration, and administrators.
3. **Create access groups and storage.** Grant least-privilege read/write only to the custodian and specifically approved reviewers/evaluator service identity. Do not use broad `Users`, `Administrators` with developer membership, shared credentials, or developer-owned synchronized folders. Use restrictive inherited permissions and audit explicit ACEs/owners.
4. **Lock the archive and mapping.** After G1 approval, the custodian alone obtains the exact official archive, hashes original bytes, preserves record/version metadata, and extracts safely to a fresh destination. Keep the complete archive and subject crosswalk separate from the developer. No acquisition is authorized by this runbook.
5. **Separate partitions.** Custodian creates a subject-grouped development cohort and a sealed cohort from verified subject links before opening labels to the development team. Freeze partition IDs and hashes privately. Keep all leads/records from each subject together. Do not expose record lists or allowlists as a substitute for access control.
6. **Protect references.** Raw annotation exports, reviewer identities, independent decisions, same-beat adjudications, and subject linkage stay in the custodian store. Reviewers see only approved blinded cases through a controlled interface; no candidate output is displayed.
7. **Protect backups and logs.** IT configures encrypted backups under a separate backup identity; developers cannot browse, restore, or change retention. Enable object access auditing only with appropriate SACLs, forwarding events to a separately administered log service, and verify log retention and write/delete denial for the developer. Microsoft documents that Windows file-system audit events require matching SACLs, so absence of events is not proof without policy evidence ([Microsoft Audit File System](https://learn.microsoft.com/windows/security/threat-protection/auditing/audit-file-system)).
8. **Freeze runner.** Custodian stages an approved source commit, lockfile, evaluator, reference adapter, configuration, and exact input manifest. Use a restricted service identity with only allowed input paths. No access to the full archive, subject map, sealed directory parent, network shares, caches, or unrelated datasets. Capture process identity, host, input/config/source hashes, start/end, exit status, and output hash.
9. **Review export.** Custodian produces a schema-limited aggregate report. A separate disclosure reviewer checks small cells, identifiers, residual per-record results, and rights restrictions. Developer receives only the approved aggregate output and its release hash.
10. **Retire after viewing.** Once independent outcomes are revealed to developers, label that cohort exposed. It cannot be reused for tuning or described as untouched. Retain/retire material according to approved legal, institutional, and dataset terms.

#### Recovery and incident response

For suspected unauthorized read/copy, lost credentials, developer access, backup exposure, runner escape, or publication: stop execution; preserve host and centralized logs/hashes; disable affected identity through the authorized administrator; notify the dataset owner, institution security/data-protection officer and rights holder as required; inventory derived files and recipients; assess containment/notification duties; decide with governance whether the cohort is retired; document the incident without altering the original audit trail. Do not self-delete artifacts or silently rebuild a partition.

#### Current boundary

This runbook changes no Windows accounts, ACLs, encryption keys, remote infrastructure, local dataset permissions, or files outside the repository. The current custody state is `ABSENT`; future status may become `ESTABLISHED` only after the independent custodian and verifier execute and document the tests in [`custody-verification-checklist.md`](custody-verification-checklist.md).

<a id="deliverable-custody-verification-checklist"></a>

## Deliverable 4: `custody-verification-checklist.md`

### Custody verification checklist and evidence form

**Current checklist status: NOT EXECUTED.** No independent custodian or sealed store exists in the checked-out environment. A local cooperative allowlist is not an access-control test.

#### Execution rules

An institutionally authorized custodian and a distinct security verifier complete this form on the actual approved environment. Test with a non-patient sentinel first. For sealed locations, the developer may not be shown filenames or content; the verifier records the denial result. Do not execute these tests against current user files or the existing LUDB directory without separate authorization.

| ID | Identity / action | Expected result | Evidence to retain | Current state |
|---|---|---|---|---|
| C01 | Custodian lists/reads authorized source and verifies manifest hashes | Allowed | Custodian identity, host, release/hash manifest, timestamp | `NOT_EXECUTED` |
| C02 | Developer attempts directory listing of sealed root | Denied without names | Developer identity, command/tool, denial code, verifier witness/log reference | `NOT_EXECUTED` |
| C03 | Developer opens a sealed waveform path | Denied | Access-denied event, path token redacted from developer-facing record | `NOT_EXECUTED` |
| C04 | Developer opens annotation and subject mapping | Denied | Separate denial results for each protected class | `NOT_EXECUTED` |
| C05 | Developer searches/copies complete archive through alternate paths | Denied; archive inaccessible | Effective access review; mapped drives, search/index and temp locations checked | `NOT_EXECUTED` |
| C06 | Developer accesses protected backup/snapshot | Denied | Backup-role review and witnessed denial | `NOT_EXECUTED` |
| C07 | Developer changes ACL/owner/group/backup/keys | Denied | Privilege/group inventory plus denied change attempt on sentinel | `NOT_EXECUTED` |
| C08 | Developer edits/deletes custody audit logs | Denied | Central log service ACL/retention evidence and witnessed denial | `NOT_EXECUTED` |
| C09 | Custodian exercises allowed reviewer access | Allowed only to approved development cases | Reviewer access log and approved case manifest hash | `NOT_EXECUTED` |
| C10 | Frozen evaluator receives authorized inputs | Only exact mounted/readable paths | Source commit, lock/config/input hashes, process identity and access trace | `NOT_EXECUTED` |
| C11 | Evaluator attempts unrelated or sealed path | Blocked before read | Test log from a non-patient sentinel and infrastructure policy | `NOT_EXECUTED` |
| C12 | Output-release review | Only approved aggregate schema released | Signed output hash, disclosure checklist, recipient/release record | `NOT_EXECUTED` |
| C13 | Log events for allowed and denied operations | Events captured and retained independently | Policy/SACL hash, event IDs, forwarding/retention evidence | `NOT_EXECUTED` |
| C14 | Recovery/retirement drill | Incident stops execution and preserves evidence; viewed cohort marked exposed | Exercise record, incident owner and retirement decision | `NOT_EXECUTED` |

#### Results form

The [machine-readable form](custody-verification-form.json) uses placeholders only. For each test, the custodian records: `PASS`/`FAIL`/`NOT_RUN`, date/time/timezone, custodian and verifier references, host/OS identity, policy/configuration hash, evidence reference and hash, result code, deviation, and corrective action. Store raw paths and identities in the protected system; commit only a sanitized status summary. Any failed or unrun required denial test keeps custody `PLANNED_NOT_VERIFIED` or `ABSENT` and blocks G3.

Microsoft's file-system auditing requires a matching SACL and configured audit policy; logging is evidence only if the developer cannot edit the logs or the policy ([Microsoft Audit File System](https://learn.microsoft.com/windows/security/threat-protection/auditing/audit-file-system), [Microsoft Access Control overview](https://learn.microsoft.com/windows/security/identity-protection/access-control/access-control)).

<a id="deliverable-expert-review-workflow"></a>

## Deliverable 5: `expert-review-workflow.md`

### Expert reference-review workflow

**Status: workflow package prepared; no real reviewer is appointed and no annotation has been reviewed.** The workflow builds on [Phase 6D-A reference semantics](../phase6da/reference-qualification-protocol.md), the dataset-neutral [reference contract](../../../backend/research/priority6da/reference.py), and [review form schema](../phase6da/expert-review-form.schema.json).

#### Roles and preparation

- Clinical lead defines intended use, target population, wave definitions, endpoint eligibility, reviewer qualifications, ambiguous/absent rules, and escalation policy.
- Two ECG-qualified reviewers independently annotate a prespecified set when feasible. Their credentials/experience and scope are verified by a custodian/clinical lead, not by this software.
- A third qualified adjudicator or documented consensus process resolves disagreements. The adjudicator cannot see candidate predictions or error direction.
- Custodian controls source waveforms, record/subject linkage, reviewer keys, decisions, audit log, and release. Developer cannot view case-level labels or sealed waveforms.

#### Review sequence

1. Freeze the review protocol, eligible record/lead sample, annotation release, coordinate grid, UI/display rules, and nonpatient synthetic workflow version before review.
2. Custodian maps an opaque case token to the real record/lead in protected storage. The reviewer interface displays the original signal grid, native/stored sampling metadata, calibrated units if documented, lead name, sufficient preceding/following beats, signal-validity/exclusion context, and original annotation overlay. No model prediction, model name, error, or candidate-selected window appears.
3. Each reviewer separately marks P/QRS/T existence and boundaries, explicit peak only where source labels provide one, same-beat association, confidence category/rationale, and `SUPPORTED`, `ABSENT`, `AMBIGUOUS`, `NOT_ASSESSABLE`, or `UNSUPPORTED_PATTERN`. Missing source annotation remains a separate `MISSING_REFERENCE` evidence state. They cannot see one another's decisions.
4. Store original first-pass decisions immutably before comparison. Keep exact integer annotation indices, lead, grid ID/origin, release, and source provenance. No nearest-neighbor pairing; no peaks inferred from local extrema; generic QRS markers are not anatomical R/Q/S labels.
5. Compare decisions after both are locked. Agreement is a review outcome, not a self-executing clinical sign-off. Any disagreement in presence, endpoint, wave identity, beat association, or assessability is sent to adjudication. Preserve both initial decisions and the adjudication with rationale; do not overwrite either.
6. Adjudicator reviews the same signal context while blinded to algorithm results, selects a permitted decision, records endpoints only for `SUPPORTED`, records an explicit QRS annotation token and rationale for P/T beat association when supported, and signs the outcome. Unresolved conflict remains `AMBIGUOUS`/`NOT_ASSESSABLE` and is `NOT_EVALUABLE` for dependent intervals.
7. Clinical lead signs the qualification scope and policy version. Custodian verifies reviewer authority, source/coordinate mapping, decision provenance, and secure retention. Only then can a sanitized, permission-approved reference export be made for a separately approved evaluation.

#### Wave and interval decisions

P/T same-beat relation requires same record, same lead, source grid, adjacent-cycle context, and explicit reviewer/adjudicator reasoning. It cannot be inferred from timing order alone. PR, QT, and P-duration references remain unavailable until their necessary association is adjudicated. QRS duration can be eligible only with qualified QRS onset/offset in the same QRS group and confirmed coordinates. Missing reference, absent wave, invalid signal, ambiguous morphology, and out-of-scope pattern remain distinct.

#### Structured form and synthetic workflow

The Phase 6D-A schema is the source annotation/reference form. Phase 6D-B adds an offline workflow checker in `backend/research/priority6db/review_workflow.py`; tests use only `fixture_only: true` records and fake tokens. It checks two distinct blinded first-pass references, explicit disagreement states, separate adjudication, required rationale, explicit P/T association, and privacy-safe aggregate status. Its output always sets `qualified_reference: false` and `READY_FOR_EXTERNAL_SIGNOFF` means workflow completeness only. It does not validate reviewer credentials, decide truth, parse waveforms, or qualify clinical references.

Preserve the actual qualified reviewer identity, source waveform, and detailed annotations in the authorized protected review environment. Never put patient waveforms, reviewer identity, private record tokens, or signed approvals into the repository.

<a id="deliverable-reference-adjudication-readiness"></a>

## Deliverable 6: `reference-adjudication-readiness.md`

### Reference adjudication readiness

#### What exists

The dataset-neutral Phase 6D-A reference contract already represents dataset/release, record, optional subject group, lead, annotation/source grids, coordinate transform provenance, wave type, onset/offset, explicitly sourced peak semantics, annotation source, review status, P/T-to-QRS association, missingness, uncertainty, and eligibility. It preserves generic QRS-complex markers separately from anatomical Q/R/S labels and refuses unqualified P/T links. No dataset-specific ISP parser has been built.

Phase 6D-B adds a small synthetic-only review-state checker. It preserves separate first-pass decisions, requires distinct blinded reviewers, detects disagreement, requires an explicit independent adjudication record, disallows measurement coordinates for non-supported decisions, and refuses to label any reference clinically qualified. A P/T case without adjudicated QRS association is returned as `INTERVAL_REFERENCE_NOT_ELIGIBLE`. The aggregate serializer omits all case/record tokens.

#### Verification and limits

Focused tests use constructed sample indices and fixture-only provenance; they contain no waveform arrays, patient annotations, or actual reviewer identities. Test success demonstrates validation behavior, not clinical correctness, qualified reader decisions, or reference accuracy. A real review still needs G1/G2 authorization, source-grid and release qualification, independent subject grouping, a qualified clinical lead, verified reviewer credentials, blinding, adjudication, audit evidence, and custodian sign-off.

Until those exist:

- `SUPPORTED` in a synthetic fixture is not a reference.
- PR, QT, and P-duration truth cannot be generated from inferred nearest-neighbor pairs.
- Peaks cannot be manufactured from signal extrema.
- No reference value is eligible for independent scoring.
- Independent scientific evaluation remains blocked.

<a id="deliverable-isp-reader-and-acquisition-specification"></a>

## Deliverable 7: `isp-reader-and-acquisition-specification.md`

### ISP v2 reader interface and future acquisition specification

**No ISP waveform archive was downloaded, opened, extracted, or parsed in Phase 6D-B.** This is a requirements specification, not an implemented ISP reader.

#### Publicly confirmed metadata

The [official Zenodo v2 record](https://zenodo.org/records/14679837) and metadata API identify DOI `10.5281/zenodo.14679837`, published 2025-01-17, one file `isp_delineation_dataset.zip`, 41,016,366 bytes, MD5 `a070d5f7d5ff88ce823dbedc7412ee28`, and CC BY-ND 4.0. The record description reports 475 records with manually segmented P/QRS/T. The [2024 paper](https://arxiv.org/html/2406.02711) describes 10-second 12-lead records, says experiments resampled all records to 1,000 Hz, and lists P/QRS/T onset and offset endpoints. These public statements do not establish the archive's native/stored source grid or complete file schema.

#### Parser input contract (requirements, not assumptions)

A future reader must produce dataset-neutral `WaveReference` objects and a separate signal metadata manifest. For every source file it must record release DOI/version, archive and member hashes, record key, any custodian-held subject-group key (not public), lead identity/order, stored sample rate, native acquisition rate if supported, sample count, units/calibration, digital format, origin/crop, invalid-sample representation, annotation source/reader status, label code, coordinate grid, and explicit transform provenance.

Before endpoint creation, the reader must verify the archive against Zenodo's published MD5 and independently calculate SHA-256 for the archive and each extracted member. Extraction must reject absolute paths, `..` traversal, links escaping the destination, duplicate normalized names, unexpected file counts/types, and unbounded decompression. Preserve original archive, metadata JSON, version record, extraction log, and byte hashes under custodian control.

#### Coordinate rules

Keep original annotation indices as integers on their stated grid. Require explicit source grid/origin and record/lead-specific transformation for any crop, resampling or rate change: input and output grid IDs, scale, integer offset, rounding convention and provenance. Do not infer a mapping from a figure or from the paper's experimental 1,000-Hz rate. If native/stored rate or annotation grid is unknown, keep the point timing `NOT_EVALUABLE`; do not resample or round as an implicit fallback.

#### Reference identity rules

Only documented source labels can create a wave group. The paper describes six boundary classes; the reader must not fabricate P/T peaks or anatomical Q/R/S landmarks. A generic QRS complex symbol remains a complex marker, not R. Missing annotation, explicit absence, ambiguity, not-assessable signal and unsupported pattern remain different statuses. P/T same-beat association requires source semantics or independent expert adjudication, not event order or nearest-neighbor logic. Output only same-record/same-lead annotation identities and preserve unmatched groups.

#### Future controlled acquisition sequence (custodian only)

1. Obtain G1 rights/use approval, an assigned independent custodian, secure destination, retention plan and acquisition authorization.
2. Resolve exact target release and record metadata; save Zenodo API response, web page, license ID, retrieval timestamp and DOI under custodian control.
3. Download only the authorized v2 archive from the official Zenodo file URL to encrypted custodian storage. Do not download v1 unless separately authorized for a documented reconciliation.
4. Verify byte count and published MD5; calculate SHA-256; stop on any mismatch. Preserve the archive unchanged.
5. Safely extract to a new, restricted path; inspect only technical file structure needed to qualify format; record every member name/size/hash. Do not expose record-level filenames to developers.
6. Reconcile actual files with the creator-provided count/crosswalk and identify subject groups using authorized non-outcome provenance. Do not partition by record count or guessed identity.
7. Verify stored signal rates, units, lead ordering, lengths, annotation grid/origin, missingness, and any mapping. Compare the parser on custodian-approved development material only after G2.
8. Complete clinical reference adjudication and resolve rights concerning private working copies/derivatives. Keep raw/derived reference material under custody.
9. Freeze source release, source manifest, parser commit, dependency lock, reference policy, subject grouping and allocation hashes before any prospective scoring.

The v1 and v2 record-count mismatch is still unresolved; the custodian must not infer that a local 475-row or 499-row file set is complete until the creators reconcile it. See the [author inquiry](author-inquiry-package.md) and [evidence register](external-evidence-register.md).

<a id="deliverable-scientific-approval-and-gate-register"></a>

## Deliverable 8: `scientific-approval-and-gate-register.md`

### Scientific approval and G1/G2/G3 gate register

**All current acquisition/review/scoring gates are `BLOCKED`.** Candidate promotion remains `NOT_AUTHORIZED`. No human approvals are represented.

#### Gate definitions and current state

| Gate | Scope | Evidence required | Current status |
|---|---|---|---|
| G1 — acquisition authorization | Exact release and rights; custodian identity and secure destination; integrity, data-protection and retention plan | Rights-holder/legal evidence; signed custodian assignment; controlled storage and approved acquisition runbook | `BLOCKED`: release metadata are identified, but rights/use, destination, custodian and institutional plan are not approved. |
| G2 — development-reference review | Source file/grid mapping; eligible development cohort; subject grouping; blinded expert review; uncertainty/disagreement; sealed cohort separation | Authorized G1 acquisition, verified nonsealed sample, clinical protocol approval, reviewer credentials and custodian controls | `BLOCKED`: no archive acquired, no file format/source mapping verified, no reviewers authorized, no cohort approved. |
| G3 — independent evaluation | Qualified dataset/subjects/references; demonstrated custody isolation; frozen method/configuration; approved endpoints and criteria; sample precision; incident/disclosure | Qualified independent dataset, expert/statistician approvals, separate custodian/security-verifier evidence, frozen evaluation identity | `BLOCKED`: independent eligibility and custody prerequisites remain unresolved. |

G1 does not imply G2; G2 does not imply G3. A machine checker cannot issue organizational authorization. `PASS` is only an evidence-completeness result after an independent authority has verified the referenced evidence. The utility always returns `authorization_granted: false`.

#### Decision and responsibility register

| Decision | Proposed options for the authorized owner | Required owner and sign-off | Evidence | Current state / blocker / next action |
|---|---|---|---|---|
| Rights and permitted use of archive, annotations, working copies and aggregate publication | Approve the defined internal research scope; require a rights-holder addendum; or decline ISP and select another cohort | Rights holder + qualified legal/data-rights reviewer; written scope-specific approval | License and rights chain; explicit permitted activity, storage, attribution and publication scope | Unassigned/blocked; user selects whether to send inquiry; do not acquire until scope is clear. |
| Custody host, account separation, archive/backup isolation and access denial | Institution-managed Windows enclave; custodian-controlled separate service; or no acquisition until one exists | Independent custodian + institutional IT/security verifier; witnessed, hashed denial record | Effective ACL/group/privilege evidence; backup/log separation; completed C01–C14 | Unassigned/absent; institution must provision environment and verifier. |
| Source grid, parser and record/subject linkage | Accept an exact testable schema; request a clarified crosswalk; or mark the dataset unsuitable if evidence is not recoverable | Dataset creators + authorized custodian + ECG engineering reviewer; signed mapping record | Versioned schemas, count reconciliation, file/header hashes, subject grouping, coordinate map | Awaiting evidence; creators/custodian provide records after G1. |
| Intended target population, label semantics, same-beat rules and primary endpoints | Define a measurement-research claim; narrow endpoints to qualified boundaries; or defer until use is defined | Qualified ECG clinical lead and relevant governance body; signed protocol | Approved target population, leads, sample rates, endpoints, ambiguity/absence rules and same-beat policy | Unassigned/not approved; clinical lead must define before G2/G3. |
| Reviewer qualifications, blinding, disagreement and adjudication | Two independent first-pass reviewers plus third/consensus; preserve non-evaluable cases; defer if qualified reviewers are unavailable | Clinical lead + custodian; reviewer authority checked privately and protocol signed | Private qualifications, blinded workflow, retained first-pass decisions, adjudication audit | No review; appoint and verify reviewers before G2. |
| Statistical analysis, sample-size/precision, power if proposed, multiplicity and subgroups | Descriptive-only if precision cannot be justified; otherwise approve a prospective precision or power design and decision rule | Independent biostatistician; signed analysis plan | Subject count, event rates, cluster assumptions, precision simulation/analysis, bootstrap/CI and multiplicity rules | Unassigned/not approved; this phase invents no sample size or tolerance. |
| Dataset partition identity, freeze and authorized execution | Freeze a subject-disjoint cohort before predictions; cancel if grouping or denial cannot be proven | Independent custodian + verifier; signed pre-run authorization | Private subject-group manifest and source/evaluator/config/dependency hashes; allowed input list | Not prepared for ISP; only after G1/G2 evidence. |
| Aggregate release and incident response | Release only approved aggregates; suppress cells or withhold output when disclosure/rights limits require | Custodian + disclosure/privacy/legal reviewer; signed release and incident policy | Output schema/hash, small-cell review, incident drill and retirement procedure | Unassigned; must be approved before G3. |

#### Quantitative acceptance decisions still open

No clinical error tolerance, minimum landmark/interval coverage, maximum abstention, false-valid risk ceiling, tail-error limit, subgroup minimum, runtime ceiling, primary-endpoint hierarchy, CI-bound rule, sample size or power target is approved. Normal physiological ECG ranges are not algorithm-error tolerances. Retain the Phase 6A bootstrap starting plan (10,000 subject-cluster replicates, seed `20261104`, 95% percentile intervals and frozen empirical p95 convention) only as a template pending statistician approval; it is not a sample-size justification.

#### Machine gate check

The current non-sensitive evidence input is [`gate-evidence-register.json`](gate-evidence-register.json); its snapshot is [`gate-readiness-snapshot.json`](gate-readiness-snapshot.json). The checker is `backend/research/priority6db/gate_checker.py`. Missing, unverified, hash-mismatched, outside-root, synthetic, or unsupported human approval evidence blocks the relevant gate. It cannot validate whether a person is a qualified clinician/statistician; a separate verifier must validate identity and authority. The code never grants authorization.

From `backend/`, run `python -m research.priority6db.gate_checker ..\docs\priority6\phase6db\gate-evidence-register.json --evidence-root .. --output ..\docs\priority6\phase6db\gate-readiness-snapshot.json`. Exit code `2` is the expected result while any gate is blocked; the JSON result is authoritative for evidence presence only, not an access permit.

<a id="deliverable-phase6db-verification-report"></a>

## Deliverable 9: `phase6db-verification-report.md`

### Phase 6D-B verification report

**Verification date:** 2026-11-05.
**Baseline:** `d8cc0160e13ae74a5da99fc1b66f597b96f9fce8` on `codex/priority6-phase6da`.
**Branch:** `codex/priority6-phase6db`.
**Scope:** synthetic workflow/gate utilities and preparation documents only.

#### Completed work

- Finalized an ISP v2 author inquiry from public documentation; recorded public author email provenance. The draft is `NOT_SENT`.
- Added machine-readable author-response, evidence, custody verification, review-form, and scientific approval registers.
- Added `backend/research/priority6db/gate_checker.py`, which checks required evidence status, file containment, SHA-256, approval role/decision/date, separate authority-verifier evidence, and G1→G2→G3 prerequisites. The checker never grants authorization.
- Added `backend/research/priority6db/review_workflow.py`, a synthetic-safe completeness checker for blinded distinct reviewers, disagreement, explicit adjudication, and same-beat P/T requirements. It always returns `qualified_reference: false`.
- Added focused synthetic tests and prepared the custody, expert review, source-grid/acquisition, and scientific approval runbooks.
- No dependency, production, frontend, assistant, dataset partition, or historical report was changed.

#### Tests and tools

With `AI_PROVIDER=none`, existing backend `.venv` (Python 3.14.4), and no dependency installation:

| Check | Result |
|---|---|
| `pytest tests/test_priority6db_gate_checker.py tests/test_priority6db_review_workflow.py tests/test_priority6da_reference_contract.py tests/test_priority6b_reference.py tests/test_measurement_validity.py` | **64 passed, 0 failed** |
| Ruff on new research modules and tests | **Passed** |
| `uv lock --check --offline` | **Passed**; 74 packages resolved, lock unchanged |
| JSON parsing | **8 JSON files valid** (includes generated gate snapshot and schemas) |
| New-document local Markdown links | **All resolved** |
| Gate-checker current evidence register | **G1 BLOCKED, G2 BLOCKED, G3 BLOCKED**; exit code 2 is expected fail-closed behavior |
| `git diff --check` | **Passed** before commit |

Four warnings occurred in the focused tests: two existing Starlette/httpx deprecations and two NumPy runtime warnings from the existing nonfinite-measurement fixtures. They did not fail tests. Synthetic workflow checks do not establish clinical accuracy or reviewer qualification.

Installed environment observed: NeuroKit2 0.3.0, WFDB 4.3.1, NumPy 2.5.3, SciPy 1.18.1, pytest 9.1.1. `backend/pyproject.toml` and `backend/uv.lock` retain their Phase 6D-A SHA-256 values.

#### Hash and preservation results

The Phase 6D-A [`source-integrity.json`](../phase6da/source-integrity.json) was rechecked. All 12 listed protected production files, Phase 6C frozen artifacts/results, and dependency files matched their recorded SHA-256 hashes, including:

- `backend/app/main.py`: `2113a523228d72dd66ededc412f312ee11e7a3cc93f5f5e0108ba9eaad463357`
- `backend/app/processing/delineation.py`: `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f`
- `backend/app/processing/peaks.py`: `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987`
- `backend/app/processing/validity.py`: `7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db`
- `backend/app/processing/qualified.py`: `f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc`
- Phase 6C-R2 freeze: `ab0c002ec59e7305b7f1ebe2e217791207a3e40198eaa06a466f7dd8705ef66e`; aggregate results: `935dde5f0cb4ad92c215c9b2906b1de2e3c7fcfc2ed2d78f93a736bc481ef4f7`

The complete hash inventory is [`phase6db-integrity.json`](phase6db-integrity.json). Git diff from the Phase 6D-A baseline showed no changes in Phase 6A–6D-A reports, production code, dependencies, or frontend. The separate user-owned viewer file still hashes to `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9` in its original worktree and was not staged or modified.

#### Dataset, contact, and custody boundary

Public metadata only was inspected from the [official ISP v2 Zenodo record](https://zenodo.org/records/14679837), its API, the [v1 record](https://zenodo.org/records/11472366), and the [arXiv article](https://arxiv.org/html/2406.02711). The Zenodo API identified the published release metadata and CC BY-ND 4.0; the paper lists author emails but no corresponding author. Microsoft documentation was used for SACL-based file auditing, and Creative Commons legal materials were reviewed for the ND restriction and rights caveats.

No ISP archive was downloaded or opened, no patient-level data were inspected, no reserved LUDB record was accessed, no new scoring was run, and no email was sent. The new gate snapshot blocks all three gates. It does not establish OS-level isolation. Dataset custody remains absent; expert review and independent scoring remain unauthorized.

<a id="deliverable-phase6db-final-handoff"></a>

## Deliverable 10: `phase6db-final-handoff.md`

### Phase 6D-B final handoff

#### Classification

**`PHASE_6DB_PREPARATION_COMPLETE`** — the authorized technical and documentary preparation is complete to the extent possible without author response, legal/clinical/statistical approval, or an independent custodian. This classification does not authorize data acquisition, reference review, or scoring.

#### Current decisions

- **ISP v2 eligibility:** `PROVISIONAL`; exact release metadata and public cardiologist/manual annotation claims are verified, but record counts, source grid, subject links, annotation workflow/same-beat semantics, rights scope, and exposure split membership remain unresolved.
- **Custody:** `ABSENT` (the implementation plan is documented but no independent principal/storage or denial test exists).
- **Expert adjudication:** `WORKFLOW_READY_NO_REAL_REVIEW` (synthetic workflow and form; no real qualified reviewer or annotation decision).
- **G1 acquisition:** `BLOCKED`.
- **G2 development-reference review:** `BLOCKED`.
- **G3 independent scoring:** `BLOCKED`.
- **Research candidate promotion:** `NOT_AUTHORIZED`.

#### Completed

- Creator inquiry refined to remove settled facts, cite public contact provenance, and remain explicitly `NOT_SENT`.
- Machine-readable unresolved evidence and response registers prepared.
- Enforceable custodian-controlled Windows/institutional architecture and verification checklist specified; no local ACL/account changes made.
- Reviewer workflow and privacy-safe synthetic implementation prepared.
- Dataset-neutral reference contract reused; no speculative ISP parser or patient-data fixture added.
- G1/G2/G3 evidence checker implemented with fail-closed missing/hash/approval/prerequisite handling.
- Acquisition, file-integrity, coordinate mapping, review and approval steps specified for the authorized custodian.

#### Remaining external dependencies

The user/institution must appoint an independent custodian and security verifier, select recipients and authorize external contact, obtain creator responses and rights review, provide an institution-controlled secure environment, and obtain qualified ECG and statistical review. The creators must reconcile record/version counts, define source and annotation grids, clarify subject/repeat structure and splits, explain annotation and same-beat semantics, and confirm rights they control. Qualified reviewers must adjudicate P/T-to-QRS associations and unresolved reference semantics. A statistician and clinical lead must approve intended use, primary endpoints, acceptable errors/coverage, sample-size/precision and subgroup rules. No such approval is fabricated here.

#### Next action

1. User reviews the unsent [`author-inquiry-package.md`](author-inquiry-package.md) and selects whether/whom to contact.
2. Institution assigns the independent custodian, IT/security verifier, clinical lead, statistician and rights reviewer.
3. Obtain scope-specific rights and author clarifications; only then decide whether to authorize G1 acquisition into the custodian-controlled environment.
4. After G1, the custodian qualifies source files and subject groups; experts approve and execute G2 development-reference review.
5. Only after separate G3 sign-off, frozen configuration and demonstrated developer denial may an independent scoring protocol be authorized.

**Independent scientific evaluation remains `BLOCKED`. No ISP acquisition, waveform inspection, external contact, clinical adjudication, or independent scoring occurred in this phase.**

## Machine-readable JSON appendices

Each payload below is copied from the corresponding committed Phase 6D-B JSON artifact. The gate snapshot records the actual fail-closed state at package creation; synthetic schemas and registers do not constitute real approvals.

### Appendix 1: `author-response-register.json`

```json
{
  "schema_version": "priority6db.author-response-register.v2",
  "captured_on": "2026-11-05",
  "inquiry_status": "NOT_SENT",
  "contact_source": "https://arxiv.org/html/2406.02711",
  "corresponding_author_designated": false,
  "items": [
    {
      "question_id": "Q01",
      "requirement": "Version-specific release and cohort identity",
      "topic": "v1-v2-paper-record-count-reconciliation",
      "existing_evidence": "Zenodo v2 says 475 records; v1 says 499; paper narrative says 530 and Table 1 says 499.",
      "required_clarification": "Explain the counts and provide a non-identifying v1-v2 record crosswalk and inclusion/exclusion reasons.",
      "expected_respondent": "Dataset creators or authorized custodian",
      "responsible_party": "Project data custodian",
      "mandatory_before_acquisition": false,
      "mandatory_before_development_reference_use": true,
      "mandatory_before_independent_scoring": true,
      "current_status": "UNRESOLVED",
      "evidence_location": null,
      "verification_method": "Compare a versioned creator response/crosswalk to official release metadata and custodian manifest without exposing identities.",
      "next_action": "Send only after user authorizes the unsent inquiry; resolve before any cohort selection.",
      "answer": null,
      "evidence": []
    },
    {
      "question_id": "Q02",
      "requirement": "Signal and annotation source-grid identity",
      "topic": "native-stored-signal-and-annotation-coordinate-grids",
      "existing_evidence": "Paper reports 1,000-Hz experiment resampling; native rate, stored grid, annotation grid, origin and mapping remain unknown.",
      "required_clarification": "Provide native and stored rates, file format, units/calibration, lead metadata, annotation grid/origin, crop/resample transform and per-file schema.",
      "expected_respondent": "Dataset creators; custodian later verifies file headers",
      "responsible_party": "Dataset custodian and reference-adapter reviewer",
      "mandatory_before_acquisition": false,
      "mandatory_before_development_reference_use": true,
      "mandatory_before_independent_scoring": true,
      "current_status": "UNRESOLVED",
      "evidence_location": null,
      "verification_method": "Match written schema to authorized archive metadata and technical headers; preserve original integer coordinates and explicit transformation hashes.",
      "next_action": "Obtain creator specification, then validate on authorized nonsealed files after G1.",
      "answer": null,
      "evidence": []
    },
    {
      "question_id": "Q03",
      "requirement": "Subject-disjoint grouping and repeat-recording provenance",
      "topic": "distinct-subjects-repeat-recordings-and-paper-split",
      "existing_evidence": "No subject count, record-to-subject grouping, repeat relationship or split manifest was found publicly.",
      "required_clarification": "Provide distinct-subject count, a protected grouping key/crosswalk, repeat-recording links, and paper split membership without patient identifiers.",
      "expected_respondent": "Dataset creators and authorized custodian",
      "responsible_party": "Independent dataset custodian",
      "mandatory_before_acquisition": false,
      "mandatory_before_development_reference_use": true,
      "mandatory_before_independent_scoring": true,
      "current_status": "UNRESOLVED",
      "evidence_location": null,
      "verification_method": "Custodian verifies all records/leads from one subject remain grouped and documents non-identifying cross-dataset overlap assessment.",
      "next_action": "Acquire grouping evidence in protected custody; no re-identification.",
      "answer": null,
      "evidence": []
    },
    {
      "question_id": "Q04",
      "requirement": "Reference endpoint semantics and lead identity",
      "topic": "lead-specific-boundary-and-peak-semantics",
      "existing_evidence": "Release says manual P/QRS/T segments; paper lists six onset/offset endpoints. Peak labels and per-lead meaning are not established.",
      "required_clarification": "Define lead-specific labels, boundary inclusivity, explicit peaks, generic QRS marker semantics, absent/missing/ambiguous states.",
      "expected_respondent": "Dataset creators and qualified ECG clinical lead",
      "responsible_party": "Clinical reference lead",
      "mandatory_before_acquisition": false,
      "mandatory_before_development_reference_use": true,
      "mandatory_before_independent_scoring": true,
      "current_status": "UNRESOLVED",
      "evidence_location": null,
      "verification_method": "Approved label dictionary plus blinded expert inspection of authorized examples; no label reinterpretation.",
      "next_action": "Resolve with creators, then clinical lead signs the label mapping.",
      "answer": null,
      "evidence": []
    },
    {
      "question_id": "Q05",
      "requirement": "Annotation provenance and uncertainty",
      "topic": "annotator-workflow-and-uncertainty-missingness",
      "existing_evidence": "Public page says two cardiologists and manually segmented; independent review coverage and consensus process are unspecified.",
      "required_clarification": "Explain who reviewed each record, machine assistance, disagreement resolution, retained reader-level decisions and uncertainty/missingness categories.",
      "expected_respondent": "Dataset creators and qualified ECG clinical lead",
      "responsible_party": "Clinical reference lead",
      "mandatory_before_acquisition": false,
      "mandatory_before_development_reference_use": true,
      "mandatory_before_independent_scoring": true,
      "current_status": "UNRESOLVED",
      "evidence_location": null,
      "verification_method": "Versioned documentation and a blinded provenance review; distinguish two named clinicians from dual independent annotation of every endpoint.",
      "next_action": "Resolve creator statement and require independent adjudication where source evidence is incomplete.",
      "answer": null,
      "evidence": []
    },
    {
      "question_id": "Q06",
      "requirement": "Qualified P/T-to-QRS same-beat association",
      "topic": "explicit-p-t-to-qrs-beat-association",
      "existing_evidence": "No explicit source link or association rule found.",
      "required_clarification": "State whether per-wave association identifiers exist and how ectopy, multiple candidates and incomplete cycles are represented.",
      "expected_respondent": "Dataset creators and independent ECG adjudicators",
      "responsible_party": "Clinical reference lead plus two independent reviewers/third adjudicator as needed",
      "mandatory_before_acquisition": false,
      "mandatory_before_development_reference_use": true,
      "mandatory_before_independent_scoring": true,
      "current_status": "UNRESOLVED",
      "evidence_location": null,
      "verification_method": "Require explicit source semantics or blinded clinician adjudication with neighboring cycle context; never infer nearest-neighbor pairing.",
      "next_action": "Keep PR/QT/P-duration `NOT_EVALUABLE` until links are adjudicated.",
      "answer": null,
      "evidence": []
    },
    {
      "question_id": "Q07",
      "requirement": "Rights-holder authority and scope-specific permitted use",
      "topic": "rights-holder-authority-and-proposed-research-use",
      "existing_evidence": "Zenodo API reports CC BY-ND 4.0/open. This does not settle rights over all components, consent, or proposed private transformations/adjudication and aggregate publication.",
      "required_clarification": "Confirm the responding creators' authority over waveforms/labels and intended controlled analysis, private working copies, expert review, attribution and aggregate publication; separately obtain legal review.",
      "expected_respondent": "Rights holder and qualified legal/data-rights reviewer",
      "responsible_party": "Institutional legal/data-rights reviewer",
      "mandatory_before_acquisition": true,
      "mandatory_before_development_reference_use": true,
      "mandatory_before_independent_scoring": true,
      "current_status": "UNRESOLVED",
      "evidence_location": null,
      "verification_method": "Written, scope-specific rights-holder evidence plus independent legal review; record exact release/license and permitted activities.",
      "next_action": "Do not acquire until G1 rights authorization is documented.",
      "answer": null,
      "evidence": []
    },
    {
      "question_id": "Q08",
      "requirement": "Bounded contamination and published split membership",
      "topic": "creator-model-split-membership-and-subsequent-reuse",
      "existing_evidence": "Paper confirms ISP training and test evaluation but gives no record/subject manifest; broader dependency use remains unknown.",
      "required_clarification": "Identify versioned training/test membership and later public model/label reuse; describe dataset use in relevant selected-pipeline methods if known.",
      "expected_respondent": "Dataset creators; project source-history audit remains bounded",
      "responsible_party": "Independent scientific evaluator",
      "mandatory_before_acquisition": false,
      "mandatory_before_development_reference_use": false,
      "mandatory_before_independent_scoring": true,
      "current_status": "UNRESOLVED",
      "evidence_location": null,
      "verification_method": "Compare versioned split statement with custodian's subject-grouped allocation and defined algorithm exposure audit; non-response remains unknown.",
      "next_action": "Use no untouched-test designation until bounded exposure is documented.",
      "answer": null,
      "evidence": []
    }
  ]
}
```

### Appendix 2: `custody-verification-form.json`

```json
{
  "schema_version": "priority6db.custody-verification-form.v1",
  "execution_status": "NOT_EXECUTED",
  "custodian_ref": null,
  "independent_verifier_ref": null,
  "host_or_service_ref": null,
  "os_or_platform_build": null,
  "policy_bundle_sha256": null,
  "executed_at": null,
  "tests": [
    {"id": "C01", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C02", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C03", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C04", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C05", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C06", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C07", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C08", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C09", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C10", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C11", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C12", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C13", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null},
    {"id": "C14", "status": "NOT_RUN", "evidence_ref": null, "evidence_sha256": null, "deviation": null}
  ],
  "note": "Use placeholders for sensitive paths and people in repository copies. Store full custody evidence outside Git under custodian control."
}
```

### Appendix 3: `gate-evidence-register.json`

```json
{
  "schema_version": "priority6db.gate-evidence.v1",
  "captured_on": "2026-11-05",
  "evidence_root_note": "Paths are repository-relative when supplied. Private approvals, identities, and dataset artifacts must remain in custodian-controlled storage.",
  "gates": {
    "G1": {
      "requirements": {
        "official_release_identity": {"status": "VERIFIED", "evidence_class": "official_source", "evidence_path": "docs/priority6/phase6da/isp-v2-provenance-audit.md", "sha256": "13ea211336a2d030ffdf93edeb51eefb88619e3350df247c55bd7a590f3da721", "note": "Release identity verified from official public metadata; archive bytes not acquired."},
        "rights_and_use_authorization": {"status": "PARTIALLY_VERIFIED", "evidence_class": "official_source", "note": "CC BY-ND 4.0 metadata found; scope-specific rights/legal approval absent."},
        "custodian_controlled_destination": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "Runbook is a plan; no destination exists or was tested."},
        "assigned_independent_custodian": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "No independent custodian assigned."},
        "integrity_and_extraction_plan": {"status": "PARTIALLY_VERIFIED", "evidence_class": "source_document", "note": "Procedure prepared; no authorized acquisition or byte-level validation performed."},
        "data_protection_and_retention_plan": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "Institutional plan and approval absent."}
      }
    },
    "G2": {
      "requirements": {
        "source_format_and_grid_mapping": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "No archive inspection; native/stored/annotation grids unresolved."},
        "development_cohort_and_subject_grouping": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "No subject linkage key or approved cohort."},
        "approved_reference_review_protocol": {"status": "REQUIRES_EXPERT_REVIEW", "evidence_class": "source_document", "note": "Workflow is a draft; no clinical approval."},
        "authorized_reviewers": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "No reviewers appointed or qualified."},
        "uncertainty_and_disagreement_policy": {"status": "REQUIRES_EXPERT_REVIEW", "evidence_class": "source_document", "note": "Draft policy requires clinical approval."},
        "sealed_cohort_separation": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "No data acquired or custodian isolation demonstrated."}
      }
    },
    "G3": {
      "requirements": {
        "dataset_and_subject_independence": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "Creator split and subject-linkage evidence absent."},
        "annotation_provenance_qualification": {"status": "PARTIALLY_VERIFIED", "evidence_class": "source_document", "note": "Public claim of cardiologist/manual segmentation only; per-record review process unverified."},
        "same_beat_reference_qualification": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "No expert adjudication performed."},
        "custody_access_denial_verification": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "No custodian or security verifier; checklist not executed."},
        "frozen_algorithm_adapter_and_configuration": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "No independent evaluation configuration frozen for ISP."},
        "approved_primary_endpoints": {"status": "REQUIRES_EXPERT_REVIEW", "evidence_class": "source_document", "note": "Clinical/statistical approval absent."},
        "approved_accuracy_and_coverage_criteria": {"status": "REQUIRES_EXPERT_REVIEW", "evidence_class": "source_document", "note": "No numerical clinical tolerance or coverage threshold approved."},
        "statistical_sample_size_and_precision_plan": {"status": "REQUIRES_EXPERT_REVIEW", "evidence_class": "source_document", "note": "No independent statistician approval or sample-size justification."},
        "clinical_and_statistical_signoffs": {"status": "UNRESOLVED", "evidence_class": "source_document", "note": "Approvers unassigned."},
        "incident_and_disclosure_policy": {"status": "REQUIRES_EXPERT_REVIEW", "evidence_class": "source_document", "note": "Draft handling rules require institutional approval."}
      }
    }
  }
}
```

### Appendix 4: `gate-evidence.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/priority6db/gate-evidence.schema.json",
  "title": "G1/G2/G3 evidence register; not an authorization instrument",
  "type": "object",
  "required": ["schema_version", "gates"],
  "properties": {
    "schema_version": {"const": "priority6db.gate-evidence.v1"},
    "captured_on": {"type": "string", "format": "date"},
    "gates": {
      "type": "object",
      "required": ["G1", "G2", "G3"],
      "properties": {
        "G1": {"$ref": "#/$defs/gate"},
        "G2": {"$ref": "#/$defs/gate"},
        "G3": {"$ref": "#/$defs/gate"}
      },
      "additionalProperties": false
    }
  },
  "$defs": {
    "evidence": {
      "type": "object",
      "required": ["status", "evidence_class"],
      "properties": {
        "status": {"enum": ["VERIFIED", "PARTIALLY_VERIFIED", "AWAITING_EXTERNAL_RESPONSE", "REQUIRES_EXPERT_REVIEW", "UNRESOLVED", "FAILED"]},
        "evidence_class": {"enum": ["official_source", "human_approval", "verified_process", "source_document", "synthetic_fixture"]},
        "evidence_path": {"type": ["string", "null"]},
        "sha256": {"type": ["string", "null"], "pattern": "^[a-f0-9]{64}$"},
        "approval": {"$ref": "#/$defs/approval"},
        "note": {"type": "string"}
      }
    },
    "approval": {
      "type": "object",
      "required": ["approver_ref", "role", "decision", "decision_date", "evidence_path", "sha256", "authority_verifier_ref", "authority_evidence_path", "authority_evidence_sha256"],
      "properties": {
        "approver_ref": {"type": "string", "minLength": 1},
        "role": {"type": "string", "minLength": 1},
        "decision": {"const": "APPROVED"},
        "decision_date": {"type": "string", "format": "date"},
        "evidence_path": {"type": "string", "minLength": 1},
        "sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"},
        "authority_verifier_ref": {"type": "string", "minLength": 1},
        "authority_evidence_path": {"type": "string", "minLength": 1},
        "authority_evidence_sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"}
      },
      "additionalProperties": false
    },
    "gate": {
      "type": "object",
      "required": ["requirements"],
      "properties": {
        "requirements": {"type": "object", "additionalProperties": {"$ref": "#/$defs/evidence"}}
      },
      "additionalProperties": false
    }
  }
}
```

### Appendix 5: `gate-readiness-snapshot.json`

```json
{
  "authorization_granted": false,
  "gates": {
    "G1": {
      "blockers": [
        {
          "reason": "status_partially_verified",
          "requirement": "rights_and_use_authorization"
        },
        {
          "reason": "approval_missing",
          "requirement": "rights_and_use_authorization"
        },
        {
          "reason": "status_unresolved",
          "requirement": "custodian_controlled_destination"
        },
        {
          "reason": "approval_missing",
          "requirement": "custodian_controlled_destination"
        },
        {
          "reason": "status_unresolved",
          "requirement": "assigned_independent_custodian"
        },
        {
          "reason": "approval_missing",
          "requirement": "assigned_independent_custodian"
        },
        {
          "reason": "status_partially_verified",
          "requirement": "integrity_and_extraction_plan"
        },
        {
          "reason": "status_unresolved",
          "requirement": "data_protection_and_retention_plan"
        },
        {
          "reason": "approval_missing",
          "requirement": "data_protection_and_retention_plan"
        }
      ],
      "requirements": {
        "assigned_independent_custodian": "BLOCKED",
        "custodian_controlled_destination": "BLOCKED",
        "data_protection_and_retention_plan": "BLOCKED",
        "integrity_and_extraction_plan": "BLOCKED",
        "official_release_identity": "PASS",
        "rights_and_use_authorization": "BLOCKED"
      },
      "status": "BLOCKED"
    },
    "G2": {
      "blockers": [
        {
          "reason": "status_unresolved",
          "requirement": "source_format_and_grid_mapping"
        },
        {
          "reason": "status_unresolved",
          "requirement": "development_cohort_and_subject_grouping"
        },
        {
          "reason": "status_requires_expert_review",
          "requirement": "approved_reference_review_protocol"
        },
        {
          "reason": "approval_missing",
          "requirement": "approved_reference_review_protocol"
        },
        {
          "reason": "status_unresolved",
          "requirement": "authorized_reviewers"
        },
        {
          "reason": "approval_missing",
          "requirement": "authorized_reviewers"
        },
        {
          "reason": "status_requires_expert_review",
          "requirement": "uncertainty_and_disagreement_policy"
        },
        {
          "reason": "approval_missing",
          "requirement": "uncertainty_and_disagreement_policy"
        },
        {
          "reason": "status_unresolved",
          "requirement": "sealed_cohort_separation"
        },
        {
          "reason": "approval_missing",
          "requirement": "sealed_cohort_separation"
        },
        {
          "reason": "prerequisite_G1_blocked",
          "requirement": "G2"
        }
      ],
      "requirements": {
        "approved_reference_review_protocol": "BLOCKED",
        "authorized_reviewers": "BLOCKED",
        "development_cohort_and_subject_grouping": "BLOCKED",
        "sealed_cohort_separation": "BLOCKED",
        "source_format_and_grid_mapping": "BLOCKED",
        "uncertainty_and_disagreement_policy": "BLOCKED"
      },
      "status": "BLOCKED"
    },
    "G3": {
      "blockers": [
        {
          "reason": "status_unresolved",
          "requirement": "dataset_and_subject_independence"
        },
        {
          "reason": "status_partially_verified",
          "requirement": "annotation_provenance_qualification"
        },
        {
          "reason": "status_unresolved",
          "requirement": "same_beat_reference_qualification"
        },
        {
          "reason": "approval_missing",
          "requirement": "same_beat_reference_qualification"
        },
        {
          "reason": "status_unresolved",
          "requirement": "custody_access_denial_verification"
        },
        {
          "reason": "approval_missing",
          "requirement": "custody_access_denial_verification"
        },
        {
          "reason": "status_unresolved",
          "requirement": "frozen_algorithm_adapter_and_configuration"
        },
        {
          "reason": "approval_missing",
          "requirement": "frozen_algorithm_adapter_and_configuration"
        },
        {
          "reason": "status_requires_expert_review",
          "requirement": "approved_primary_endpoints"
        },
        {
          "reason": "approval_missing",
          "requirement": "approved_primary_endpoints"
        },
        {
          "reason": "status_requires_expert_review",
          "requirement": "approved_accuracy_and_coverage_criteria"
        },
        {
          "reason": "approval_missing",
          "requirement": "approved_accuracy_and_coverage_criteria"
        },
        {
          "reason": "status_requires_expert_review",
          "requirement": "statistical_sample_size_and_precision_plan"
        },
        {
          "reason": "approval_missing",
          "requirement": "statistical_sample_size_and_precision_plan"
        },
        {
          "reason": "status_unresolved",
          "requirement": "clinical_and_statistical_signoffs"
        },
        {
          "reason": "approval_missing",
          "requirement": "clinical_and_statistical_signoffs"
        },
        {
          "reason": "status_requires_expert_review",
          "requirement": "incident_and_disclosure_policy"
        },
        {
          "reason": "approval_missing",
          "requirement": "incident_and_disclosure_policy"
        },
        {
          "reason": "prerequisite_G1_blocked",
          "requirement": "G3"
        },
        {
          "reason": "prerequisite_G2_blocked",
          "requirement": "G3"
        }
      ],
      "requirements": {
        "annotation_provenance_qualification": "BLOCKED",
        "approved_accuracy_and_coverage_criteria": "BLOCKED",
        "approved_primary_endpoints": "BLOCKED",
        "clinical_and_statistical_signoffs": "BLOCKED",
        "custody_access_denial_verification": "BLOCKED",
        "dataset_and_subject_independence": "BLOCKED",
        "frozen_algorithm_adapter_and_configuration": "BLOCKED",
        "incident_and_disclosure_policy": "BLOCKED",
        "same_beat_reference_qualification": "BLOCKED",
        "statistical_sample_size_and_precision_plan": "BLOCKED"
      },
      "status": "BLOCKED"
    }
  },
  "note": "Evidence completeness only; external authorized decision-makers retain all authorization authority.",
  "schema_version": "priority6db.gate-result.v1",
  "status": "BLOCKED",
  "synthetic_validation_only": false
}
```

### Appendix 6: `phase6db-integrity.json`

```json
{
  "all_protected_hashes_match": true,
  "base_commit": "d8cc0160e13ae74a5da99fc1b66f597b96f9fce8",
  "branch": "codex/priority6-phase6db",
  "captured_on": "2026-11-05",
  "data_boundary": {
    "custody_established": false,
    "external_author_contact_sent": false,
    "g1_g2_g3_authorized": false,
    "independent_accuracy_scoring_performed": false,
    "isp_archive_downloaded": false,
    "isp_waveforms_or_annotations_inspected": false,
    "patient_level_data_committed": false,
    "reserved_ludb_records_accessed": false
  },
  "environment": {
    "dependency_lock_changed": false,
    "neurokit2": "0.3.0",
    "numpy": "2.5.3",
    "pytest": "9.1.1",
    "python": "3.14.4",
    "scipy": "1.18.1",
    "wfdb": "4.3.1"
  },
  "git_core_autocrlf": "true",
  "hash_algorithm": "SHA-256",
  "head_at_capture": "d8cc0160e13ae74a5da99fc1b66f597b96f9fce8",
  "head_note": "The final local commit SHA is reported separately after commit.",
  "line_ending_note": "The working tree was LF-normalized at capture. Git may materialize CRLF on a later checkout because core.autocrlf=true; both working-file and canonical staged-blob SHA-256 values are recorded for new files.",
  "new_phase6db_files": {
    "backend/research/priority6db/__init__.py": {
      "git_blob_oid": "2c0206a4fc6117e512f6ffd5cca0914e57bfc362",
      "index_blob_sha256": "5890915e25ba4230c648553efe78f417d9d12f4ebf6ae3c63b56bae69c370e89",
      "working_file_sha256": "5890915e25ba4230c648553efe78f417d9d12f4ebf6ae3c63b56bae69c370e89"
    },
    "backend/research/priority6db/gate_checker.py": {
      "git_blob_oid": "90d4d742a6a825623072d43da2f781bdbcb698b0",
      "index_blob_sha256": "bf9d3fb29de53412ba3c5a5d308bca65e2e2f127cf05bc6ccbe56e9588102f29",
      "working_file_sha256": "bf9d3fb29de53412ba3c5a5d308bca65e2e2f127cf05bc6ccbe56e9588102f29"
    },
    "backend/research/priority6db/review_workflow.py": {
      "git_blob_oid": "f1554df50e9e7532ae94dae363db898ab1cef727",
      "index_blob_sha256": "2c393cc07dfae43086c9d7735115be6c45e9a63e02496d975d5a5b452432b199",
      "working_file_sha256": "2c393cc07dfae43086c9d7735115be6c45e9a63e02496d975d5a5b452432b199"
    },
    "backend/tests/test_priority6db_gate_checker.py": {
      "git_blob_oid": "11926a686e6abb0c32a7d349f11c91ef59e56413",
      "index_blob_sha256": "64a67479137d8b1f5d8905615a66a0e9f3babefa8da73dba1f1c485691fa6544",
      "working_file_sha256": "64a67479137d8b1f5d8905615a66a0e9f3babefa8da73dba1f1c485691fa6544"
    },
    "backend/tests/test_priority6db_review_workflow.py": {
      "git_blob_oid": "8ce5f8d4ad81f00422ce39f30a2cba341f25f042",
      "index_blob_sha256": "9e6dbdd82954f6883632f67a3c49ed2067e82065b532818c4cedcdf9c0c5349b",
      "working_file_sha256": "9e6dbdd82954f6883632f67a3c49ed2067e82065b532818c4cedcdf9c0c5349b"
    },
    "docs/priority6/phase6db/author-inquiry-package.md": {
      "git_blob_oid": "a25f09910660a6f747dc05d8d23d1b50e6b40a99",
      "index_blob_sha256": "c41a7da5143e0be520aa87dc525fb3f7323fab459b5a7e4f52c2ff11eadf9960",
      "working_file_sha256": "c41a7da5143e0be520aa87dc525fb3f7323fab459b5a7e4f52c2ff11eadf9960"
    },
    "docs/priority6/phase6db/author-response-register.json": {
      "git_blob_oid": "21ee3089a9da5a1142fe4a6fbdecce6b373a9e57",
      "index_blob_sha256": "9ce5003f9cea72cb281717dfba46a2185cd2e743c51abaa40085a687765c28cc",
      "working_file_sha256": "9ce5003f9cea72cb281717dfba46a2185cd2e743c51abaa40085a687765c28cc"
    },
    "docs/priority6/phase6db/custody-implementation-runbook.md": {
      "git_blob_oid": "7add389dd8b5f915b323bfccea260d59c89a31f0",
      "index_blob_sha256": "64d6863de631484f09363326ef8cfa097226925ab78c4d3ccdf312989e7a1eb2",
      "working_file_sha256": "64d6863de631484f09363326ef8cfa097226925ab78c4d3ccdf312989e7a1eb2"
    },
    "docs/priority6/phase6db/custody-verification-checklist.md": {
      "git_blob_oid": "dcf6d179cc3afab05ffb29ab0161f8fe0dfb82e5",
      "index_blob_sha256": "5bb4bdb807b851a082fa2587a80ea75510478c5e564dba83595d3d27e482cfa6",
      "working_file_sha256": "5bb4bdb807b851a082fa2587a80ea75510478c5e564dba83595d3d27e482cfa6"
    },
    "docs/priority6/phase6db/custody-verification-form.json": {
      "git_blob_oid": "0a0f7ac2c25a84274c040aee7e6d903698a6e1fd",
      "index_blob_sha256": "cda1e8b4b3f162f93a662669284fa15c28263a91fe92be2e597c850c69448363",
      "working_file_sha256": "cda1e8b4b3f162f93a662669284fa15c28263a91fe92be2e597c850c69448363"
    },
    "docs/priority6/phase6db/expert-review-workflow.md": {
      "git_blob_oid": "33f701ad60972faf5c931eeb9d7ff640a8d932ae",
      "index_blob_sha256": "2a340a55e6528e92709bf59933767f70f94ba4fa93a6b51ff40dd80a75287b5a",
      "working_file_sha256": "2a340a55e6528e92709bf59933767f70f94ba4fa93a6b51ff40dd80a75287b5a"
    },
    "docs/priority6/phase6db/external-evidence-register.md": {
      "git_blob_oid": "4dda876fa5d5793ed6544fa2fd7afcf3a7e573ed",
      "index_blob_sha256": "87f6b51fd8279c964c42abeded8aa814f11edb13f50250a3ed53d80e84c78eb7",
      "working_file_sha256": "87f6b51fd8279c964c42abeded8aa814f11edb13f50250a3ed53d80e84c78eb7"
    },
    "docs/priority6/phase6db/gate-evidence-register.json": {
      "git_blob_oid": "be9ffd89d7cbeb9592b262c7c137581f9ee4f2f0",
      "index_blob_sha256": "88ce07f129829dd1ad67ac9c4251281d93b69ed850ed36185f9a3d53262bf550",
      "working_file_sha256": "88ce07f129829dd1ad67ac9c4251281d93b69ed850ed36185f9a3d53262bf550"
    },
    "docs/priority6/phase6db/gate-evidence.schema.json": {
      "git_blob_oid": "de7e8b1fba126b1719733a14fc4e2d3b1789aeaa",
      "index_blob_sha256": "d342087782783458635b5ed16bcf6866530990a7389e8e9f31f2f2feeeb84f24",
      "working_file_sha256": "d342087782783458635b5ed16bcf6866530990a7389e8e9f31f2f2feeeb84f24"
    },
    "docs/priority6/phase6db/gate-readiness-snapshot.json": {
      "git_blob_oid": "1d7a2ebdc583fc6c93723505e77b71aa5556582a",
      "index_blob_sha256": "ffba8d4be0dff5417660fb81f4b4e3653196e8b6fb8026b4b974e18bd4d5c2e7",
      "working_file_sha256": "ffba8d4be0dff5417660fb81f4b4e3653196e8b6fb8026b4b974e18bd4d5c2e7"
    },
    "docs/priority6/phase6db/isp-reader-and-acquisition-specification.md": {
      "git_blob_oid": "4777e446ceb7b731c42b40333907e2b10d509c00",
      "index_blob_sha256": "f2c542f860c457b1a756aff9b65280f1adc7a1da97ae5be6d32b7286cc9627b1",
      "working_file_sha256": "f2c542f860c457b1a756aff9b65280f1adc7a1da97ae5be6d32b7286cc9627b1"
    },
    "docs/priority6/phase6db/phase6db-final-handoff.md": {
      "git_blob_oid": "c19f7454c37dee5106bcc10b84c163a4062fa43d",
      "index_blob_sha256": "3c8cbbf0c9c8f5fbd868ee630ea2458261ff33839ba994c98d91f87f2f5c6c3d",
      "working_file_sha256": "3c8cbbf0c9c8f5fbd868ee630ea2458261ff33839ba994c98d91f87f2f5c6c3d"
    },
    "docs/priority6/phase6db/phase6db-verification-report.md": {
      "git_blob_oid": "6c8d25b078f452f96ae6f97d63b25a72f0986d22",
      "index_blob_sha256": "5a6d67e9837887d7c679d3853a6dc8a957aa713220b0328f369867e73060e62d",
      "working_file_sha256": "5a6d67e9837887d7c679d3853a6dc8a957aa713220b0328f369867e73060e62d"
    },
    "docs/priority6/phase6db/reference-adjudication-readiness.md": {
      "git_blob_oid": "1ac68e5c666916058e3d966ae0de2c8e4b2e2701",
      "index_blob_sha256": "3b773ebc8fbd8874ee5b6582c57957997583aefe292d9cae416eb616fb07ba5a",
      "working_file_sha256": "3b773ebc8fbd8874ee5b6582c57957997583aefe292d9cae416eb616fb07ba5a"
    },
    "docs/priority6/phase6db/review-case.schema.json": {
      "git_blob_oid": "59d454869f7e885b8b8b3493ff921e284007978c",
      "index_blob_sha256": "321d31690e6cbdf5974230c467d1d15863b0e25d99612a24259178f3f9bcd049",
      "working_file_sha256": "321d31690e6cbdf5974230c467d1d15863b0e25d99612a24259178f3f9bcd049"
    },
    "docs/priority6/phase6db/scientific-approval-and-gate-register.md": {
      "git_blob_oid": "b7976dfa002de6fad258a6a43d1423b9bcb9f27f",
      "index_blob_sha256": "e45992d89233433a9bd8edccf1c4715a7f3b86c3a4a291e0217c03c664a16336",
      "working_file_sha256": "e45992d89233433a9bd8edccf1c4715a7f3b86c3a4a291e0217c03c664a16336"
    },
    "docs/priority6/phase6db/scientific-approval-register.json": {
      "git_blob_oid": "d1f573864ec059f532e1a9ad8f17936ff9823362",
      "index_blob_sha256": "dacf8b2024f91b3c2694c8cb3f7b33f5a42056f0c3b4408c265c9e50e9f32922",
      "working_file_sha256": "dacf8b2024f91b3c2694c8cb3f7b33f5a42056f0c3b4408c265c9e50e9f32922"
    }
  },
  "protected_files": {
    "backend/app/main.py": {
      "actual_sha256": "2113a523228d72dd66ededc412f312ee11e7a3cc93f5f5e0108ba9eaad463357",
      "expected_sha256": "2113a523228d72dd66ededc412f312ee11e7a3cc93f5f5e0108ba9eaad463357",
      "match": true
    },
    "backend/app/processing/delineation.py": {
      "actual_sha256": "0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f",
      "expected_sha256": "0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f",
      "match": true
    },
    "backend/app/processing/peaks.py": {
      "actual_sha256": "85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987",
      "expected_sha256": "85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987",
      "match": true
    },
    "backend/app/processing/qualified.py": {
      "actual_sha256": "f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc",
      "expected_sha256": "f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc",
      "match": true
    },
    "backend/app/processing/validity.py": {
      "actual_sha256": "7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db",
      "expected_sha256": "7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db",
      "match": true
    },
    "backend/pyproject.toml": {
      "actual_sha256": "e1ab7793aae689421c62326da7829e5c44ef9f3bf760d3f2ddcd5431e3af6df3",
      "expected_sha256": "e1ab7793aae689421c62326da7829e5c44ef9f3bf760d3f2ddcd5431e3af6df3",
      "match": true
    },
    "backend/research/priority6cr2/evaluation.py": {
      "actual_sha256": "9649358aa2e28cf47b00db649ebcc8ebedc323308881aa0786c029380a5f2088",
      "expected_sha256": "9649358aa2e28cf47b00db649ebcc8ebedc323308881aa0786c029380a5f2088",
      "match": true
    },
    "backend/research/priority6cr2/qrs_fullbeat.py": {
      "actual_sha256": "81a1319f0a604fdbaef9419a0d9cb4ef1bbf35ae32542deb9677997403e4a90e",
      "expected_sha256": "81a1319f0a604fdbaef9419a0d9cb4ef1bbf35ae32542deb9677997403e4a90e",
      "match": true
    },
    "backend/uv.lock": {
      "actual_sha256": "c16366a4446ca580d9b601c8e6efebb031d9f6d777df7f0353ba876d08d6e5da",
      "expected_sha256": "c16366a4446ca580d9b601c8e6efebb031d9f6d777df7f0353ba876d08d6e5da",
      "match": true
    },
    "docs/priority6/phase6c-closure/phase6c-closure-report.md": {
      "actual_sha256": "7d7efac194102bac965c3ba2093f558c34d5bec6fca975af4d96e2edbaeeb293",
      "expected_sha256": "7d7efac194102bac965c3ba2093f558c34d5bec6fca975af4d96e2edbaeeb293",
      "match": true
    },
    "docs/priority6/phase6cr2/development-freeze-v2.json": {
      "actual_sha256": "ab0c002ec59e7305b7f1ebe2e217791207a3e40198eaa06a466f7dd8705ef66e",
      "expected_sha256": "ab0c002ec59e7305b7f1ebe2e217791207a3e40198eaa06a466f7dd8705ef66e",
      "match": true
    },
    "docs/priority6/phase6cr2/development-results-v2.json": {
      "actual_sha256": "935dde5f0cb4ad92c215c9b2906b1de2e3c7fcfc2ed2d78f93a736bc481ef4f7",
      "expected_sha256": "935dde5f0cb4ad92c215c9b2906b1de2e3c7fcfc2ed2d78f93a736bc481ef4f7",
      "match": true
    }
  },
  "schema_version": "priority6db.integrity.v1",
  "user_owned_viewer": {
    "path": "frontend/components/ecg/ecg-viewer.tsx",
    "preserved": true,
    "sha256": "c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9",
    "worktree": "C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration"
  },
  "verification": {
    "credential_pattern_scan": "no matches",
    "focused_tests": "64 passed, 0 failed; 4 warnings",
    "gate_checker_result": "G1 BLOCKED; G2 BLOCKED; G3 BLOCKED",
    "json_files_valid": 8,
    "local_markdown_links": "resolved",
    "production_and_history_diff": "none",
    "ruff": "passed",
    "uv_lock_check_offline": "passed"
  }
}
```

### Appendix 7: `review-case.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/priority6db/review-case.schema.json",
  "title": "Synthetic or custodian-controlled ECG reference review case",
  "type": "object",
  "additionalProperties": false,
  "required": ["case_token", "dataset_release", "record_token", "lead_id", "wave_type", "coordinate_grid_id", "source_provenance_ref", "fixture_only", "reviewer_decisions", "adjudication"],
  "properties": {
    "case_token": {"type": "string", "minLength": 1},
    "dataset_release": {"type": "string", "minLength": 1},
    "record_token": {"type": "string", "minLength": 1},
    "lead_id": {"type": "string", "minLength": 1},
    "wave_type": {"enum": ["p", "qrs", "t"]},
    "coordinate_grid_id": {"type": "string", "minLength": 1},
    "source_provenance_ref": {"type": "string", "minLength": 1},
    "fixture_only": {"type": "boolean"},
    "reviewer_decisions": {"type": "array", "items": {"$ref": "#/$defs/review"}, "maxItems": 2},
    "adjudication": {"oneOf": [{"type": "null"}, {"$ref": "#/$defs/adjudication"}]}
  },
  "$defs": {
    "review": {
      "type": "object",
      "required": ["reviewer_ref", "decision_date", "predictions_hidden", "decision", "onset_index", "peak_index", "offset_index", "rationale"],
      "additionalProperties": false,
      "properties": {
        "reviewer_ref": {"type": "string", "minLength": 1},
        "decision_date": {"type": "string", "format": "date"},
        "predictions_hidden": {"const": true},
        "decision": {"enum": ["SUPPORTED", "ABSENT", "AMBIGUOUS", "NOT_ASSESSABLE", "UNSUPPORTED_PATTERN"]},
        "onset_index": {"type": ["integer", "null"], "minimum": 0},
        "peak_index": {"type": ["integer", "null"], "minimum": 0},
        "offset_index": {"type": ["integer", "null"], "minimum": 0},
        "association_status": {"type": ["string", "null"]},
        "associated_qrs_token": {"type": ["string", "null"]},
        "rationale": {"type": "string", "minLength": 1}
      }
    },
    "adjudication": {
      "type": "object",
      "required": ["adjudicator_ref", "decision_date", "authority_evidence_ref", "decision", "rationale"],
      "additionalProperties": false,
      "properties": {
        "adjudicator_ref": {"type": "string", "minLength": 1},
        "decision_date": {"type": "string", "format": "date"},
        "authority_evidence_ref": {"type": "string", "minLength": 1},
        "decision": {"enum": ["SUPPORTED", "ABSENT", "AMBIGUOUS", "NOT_ASSESSABLE", "UNSUPPORTED_PATTERN"]},
        "onset_index": {"type": ["integer", "null"], "minimum": 0},
        "peak_index": {"type": ["integer", "null"], "minimum": 0},
        "offset_index": {"type": ["integer", "null"], "minimum": 0},
        "association_status": {"type": ["string", "null"]},
        "associated_qrs_token": {"type": ["string", "null"]},
        "association_rationale": {"type": ["string", "null"]},
        "rationale": {"type": "string", "minLength": 1}
      }
    }
  }
}
```

### Appendix 8: `scientific-approval-register.json`

```json
{
  "schema_version": "priority6db.scientific-approval-register.v1",
  "captured_on": "2026-11-05",
  "research_candidate_promotion": "NOT_AUTHORIZED",
  "gates": {
    "G1": "BLOCKED",
    "G2": "BLOCKED",
    "G3": "BLOCKED"
  },
  "decisions": [
    {
      "id": "A01",
      "decision": "dataset_rights_and_proposed_use",
      "owner_role": ["dataset_rights_holder", "qualified_legal_data_rights_reviewer"],
      "options": ["approve_defined_scope", "request_addendum_or_restrictions", "decline_dataset"],
      "required_signoff": "written scope-specific authorization and independent rights review",
      "evidence": ["license identity", "rights chain", "permitted storage/review/publication activities"],
      "status": "UNASSIGNED",
      "blocking_dependency": "G1 acquisition authorization",
      "next_action": "User decides whether to send the unsent inquiry; no acquisition until resolved."
    },
    {
      "id": "A02",
      "decision": "independent_custody_environment",
      "owner_role": ["independent_custodian", "institutional_it_security_verifier"],
      "options": ["institution_managed_windows_enclave", "separate_custodian_controlled_service", "defer_acquisition"],
      "required_signoff": "custodian assignment plus witnessed access-denial and log verification",
      "evidence": ["identity/group inventory", "effective ACL/privilege evidence", "backup isolation", "C01-C14 results"],
      "status": "UNASSIGNED",
      "blocking_dependency": "G1 acquisition and G3 sealed evaluation",
      "next_action": "Institution provisions environment and assigns distinct verifier."
    },
    {
      "id": "A03",
      "decision": "source_grid_subject_linkage_and_parser",
      "owner_role": ["dataset_creator", "independent_custodian", "ecg_engineering_reviewer"],
      "options": ["accept_verified_schema", "request_clarification", "reject_if_unrecoverable"],
      "required_signoff": "versioned mapping and qualification record",
      "evidence": ["count crosswalk", "file/header metadata", "subject groups", "coordinate transform provenance"],
      "status": "AWAITING_EXTERNAL_EVIDENCE",
      "blocking_dependency": "G2 reference review and G3 subject-disjoint evaluation",
      "next_action": "Obtain creator documentation and validate only after G1."
    },
    {
      "id": "A04",
      "decision": "clinical_claim_reference_semantics_and_endpoints",
      "owner_role": ["qualified_ecg_clinical_lead", "clinical_governance"],
      "options": ["approve_measurement_research_claim", "narrow_to_supported_boundaries", "defer_until_use_defined"],
      "required_signoff": "signed target-population/endpoints/adjudication protocol",
      "evidence": ["lead/sample-rate scope", "wave labels", "same-beat rules", "acceptance thresholds", "false-valid policy"],
      "status": "UNASSIGNED",
      "blocking_dependency": "G2 reviewer authorization and G3 scoring",
      "next_action": "Clinical lead defines intended claim and approves reference policy."
    },
    {
      "id": "A05",
      "decision": "reviewer_qualification_blinding_and_adjudication",
      "owner_role": ["clinical_lead", "independent_custodian", "ecg_reviewers"],
      "options": ["two_independent_plus_third_if_disagreement", "documented_consensus", "defer_if_reviewers_unavailable"],
      "required_signoff": "verified reviewer authority and locked blinded workflow",
      "evidence": ["private qualification records", "separate first-pass decisions", "adjudication/audit records"],
      "status": "UNASSIGNED",
      "blocking_dependency": "G2 reference review and G3 P/T interval qualification",
      "next_action": "Appoint and independently verify reviewers before real review."
    },
    {
      "id": "A06",
      "decision": "sample_size_precision_power_and_multiplicity",
      "owner_role": ["independent_statistician"],
      "options": ["approve_precision_based_design", "approve_power_based_design_if_hypothesis_tested", "descriptive_only_if_not_estimable"],
      "required_signoff": "prospective statistical analysis and sample-size justification",
      "evidence": ["subject/event counts", "within-subject assumptions", "subgroup plan", "CI precision/power", "bootstrap implementation"],
      "status": "UNASSIGNED",
      "blocking_dependency": "G3 independent scoring",
      "next_action": "Statistician approves design without access to sealed outcomes."
    },
    {
      "id": "A07",
      "decision": "partition_freeze_execution_and_output_release",
      "owner_role": ["independent_custodian", "independent_verifier", "disclosure_reviewer"],
      "options": ["freeze_subject_disjoint_cohort_and_run", "defer_if_any_isolation_or_provenance_test_fails"],
      "required_signoff": "pre-run authorization and controlled aggregate-release approval",
      "evidence": ["private manifest hash", "source/config/evaluator hashes", "execution identity", "disclosure review"],
      "status": "NOT_PREPARED",
      "blocking_dependency": "G3 independent scoring",
      "next_action": "Do not create a sealed partition until G1/G2 and custody prerequisites pass."
    }
  ]
}
```

## Implementation source and tests

- Gate evidence checker: [`backend/research/priority6db/gate_checker.py`](../../../backend/research/priority6db/gate_checker.py).
- Synthetic review workflow: [`backend/research/priority6db/review_workflow.py`](../../../backend/research/priority6db/review_workflow.py).
- Gate checker tests: [`backend/tests/test_priority6db_gate_checker.py`](../../../backend/tests/test_priority6db_gate_checker.py).
- Review workflow tests: [`backend/tests/test_priority6db_review_workflow.py`](../../../backend/tests/test_priority6db_review_workflow.py).

The focused verification recorded 64 passing tests, Ruff success, offline dependency-lock verification, and no production-source changes. No ISP archive was downloaded, no reserved LUDB data was accessed, no external inquiry was sent, and no independent accuracy scoring was performed.
