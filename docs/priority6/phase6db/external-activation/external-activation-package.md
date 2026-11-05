# Priority #6 — Phase 6D-B External Activation Package

**Prepared:** 2026-11-05
**Classification:** `EXTERNAL_ACTIVATION_PACKAGE_READY`
**Status:** Communications are drafts for user review. No external action has been taken.

## 1. Current status and authorization boundary

- ISP v2 eligibility: `PROVISIONAL`.
- Author inquiry: `NOT_SENT`.
- Independent custodian: `NOT_ASSIGNED`.
- G1 dataset acquisition: `BLOCKED`.
- G2 development-reference review: `BLOCKED`.
- G3 independent scientific scoring: `BLOCKED`.
- Independent scoring: `NOT_AUTHORIZED`.
- Research-candidate promotion: `NOT_AUTHORIZED`.

This package prepares communications and an operational sequence only. It does not send messages, acquire ISP, access reserved LUDB data, establish custody controls, alter accounts or permissions, perform accuracy scoring, or change production algorithms.

The Phase 6D-B implementation baseline is commit `6f1f8d13108b531d49aa3ee9baf71f808fc8dc91`; no later consolidation commit was present at preparation. The package was prepared on a separate feature branch. A pre-existing untracked consolidated report in the original worktree was left untouched, as was the user's frontend modification.

## 2. ISP v2 author inquiry — copy-ready draft

**Recommended initial recipient:** Aram Avetisyan — `a.a.avetisyan@ispras.ru`
**Contact source:** first-listed author email in the [arXiv paper](https://arxiv.org/html/2406.02711). The paper does not designate a corresponding author. This recommendation does not establish that Mr. Avetisyan is the rights holder or authorized respondent for every topic. Do not add other authors unless the user chooses to do so or the recipient refers the inquiry.
**Status:** `NOT_SENT`
**Subject:** Clarification request: ISP ECG delineation v2 provenance, annotations, and research-use scope

```text
Dear Aram Avetisyan,

I’m writing on behalf of ECG Insight, a biomedical engineering research project studying the engineering reliability of ECG waveform delineation. We are assessing whether the ISP ECG delineation dataset v2 (Zenodo DOI 10.5281/zenodo.14679837) could be suitable for a future, controlled research evaluation.

We have not acquired or inspected the ISP waveform archive, and no independent accuracy scoring has been performed. We are seeking documentation before any acquisition decision. We do not request patient names, identifiers, or other identifiable clinical information. If you are not the appropriate person to answer a question, would you please refer it to the relevant dataset creator or rights holder?

Could you clarify the following, or point us to versioned documentation?

1. Record counts and version history. How do the v2 count of 475, the v1 count of 499, and the paper’s narrative count of 530/Table 1 count of 499 reconcile? Are these all record counts? Is there a non-identifying v1-to-v2 inclusion/exclusion crosswalk?
2. Signal and annotation grids. What are the native acquisition rate and the sampling rate/grid stored in each v2 signal file? On what grid and origin are annotation coordinates stored? If records or labels were cropped or resampled, what documented transform maps annotation indices to stored source samples? The paper’s 1,000 Hz experimental resampling statement does not answer these source-grid questions.
3. Subjects, repeats, and published splits. How many distinct participants and repeat recordings are represented? Is there a custodian-held record-to-subject grouping key? Can the paper’s ISP training/test split be identified by versioned record or subject groups without revealing identities? Are known repeat-recording or cross-dataset overlaps documented?
4. P/QRS/T labels and leads. Are boundaries annotated independently for each lead? What are the exact onset/offset semantics, coordinate inclusivity, and lead/record identity rules? Does the release contain explicit wave peaks, or only the six onset/offset classes described in the paper? Are generic QRS-complex markers distinct from anatomical Q/R/S labels?
5. Annotation workflow. Did both cardiologists independently annotate every record, or were records divided or reviewed in another way? Were automated suggestions used? How were disagreements handled, and are reviewer-level decisions or separate absent, missing, ambiguous, and not-assessable labels retained?
6. Same-beat association. Do the source annotations explicitly link each P and T group to a QRS beat? How should ectopy, multiple plausible waves, incomplete first/last cycles, and ambiguous associations be represented? We will not infer same-beat links from nearest-neighbor timing.
7. Rights and proposed use. Zenodo v2 metadata lists CC BY-ND 4.0. Are you or the creators authorized to clarify rights for the archive and annotations? Would controlled internal research, privately stored coordinate-preserving working copies and expert review, and publication of approved aggregate timing results be within the rights you control? We would obtain separate legal/data-rights review and would not redistribute waveforms or individual labels without authorization.
8. Prior exposure. The paper reports ISP training and test use. Can you identify the versioned records/subject groups used and whether later public models or labels reuse them? To your knowledge, has ISP or a derivative been used to develop or tune the NeuroKit2 DWT/CWT delineation path or another component of the selected ECG Insight pipeline? A bounded provenance statement is sufficient; no identities are requested.

ECG Insight’s possible future use would compare a frozen delineation pipeline and research-only candidates with independently qualified references under controlled custody. It is not a clinical deployment, diagnostic service, or request to train a model on ISP. Any future work would require separate rights, clinical, statistical, and custody approvals before data access.

Thank you for your time. If another creator or rights contact is better placed to respond, a referral would be very helpful.

Regards,
ECG Insight research team
```

The user must review the message, confirm the recipient, and authorize sending. The public email address does not establish rights-holder authority. A prepared draft is not evidence of contact.

## 3. Institutional independent-custodian request — copy-ready draft

**Recipient:** Appropriate university research laboratory coordinator, research office, or institutional IT/security department. No individual or institution is assumed.
**Status:** `NOT_SENT`
**Subject:** Request for institutional contact on independent ECG research data custody

```text
Dear Research Office / Research Laboratory Coordinator / IT-Security Team,

ECG Insight is a biomedical engineering research project preparing a future evaluation of ECG waveform delineation. We are considering a controlled evaluation using expert-qualified ECG references. No ISP dataset archive has been acquired, and no independent accuracy evaluation is currently authorized.

We are seeking an institutional contact who can determine whether the institution can appoint an accountable, independent data custodian and provide a suitable protected environment. The developer who maintains the algorithm cannot also control or access a future sealed reference cohort: that separation is needed to prevent accidental test access, preserve subject-level independence, and make any later evaluation auditable.

The required arrangement would include:

- A separately authenticated custodian identity and a developer identity with no administrative bypass over the protected store.
- Custodian-controlled storage for any authorized source archive, annotations, subject-to-record mapping, backups, and sealed evaluation material.
- Operating-system or infrastructure-enforced denial of developer listing, reading, copying, backup restoration, permission changes, and log editing.
- Limited, approved access for qualified reviewers to blinded cases, with the custodian retaining source records and reviewer decisions.
- An evaluation runner limited to prespecified inputs and frozen code/configuration identities; no developer access to the full archive or sealed references.
- Independently retained access and execution logs, followed by custodian review before any aggregate results are released.
- A written incident-response and test-set-retirement procedure.

The intended roles are separate: the custodian controls acquisition and reference material; institutional IT/security provisions and independently verifies access controls; qualified ECG reviewers handle blinded reference review; and the developer maintains the algorithm without access to sealed data. No one has been appointed to these roles yet.

Would you please identify a person or department who can assess whether the institution can support this arrangement, advise on its approval process, and determine who could serve as the independent custodian? At this initial stage we are requesting a contact and feasibility discussion only. We are not asking for credentials, private infrastructure details, dataset files, or permission to acquire or process data by email.

The project has a role-based custody runbook and an access-verification checklist that can be shared through an institution-approved channel if useful. Any actual acquisition would occur only after applicable rights, institutional, and scientific approvals, and only under the authorized custodian’s control.

Thank you for considering the request.

Regards,
ECG Insight research team
```

The user must select an institutional recipient and authorize sending. The request does not appoint a custodian, establish custody, or satisfy any access-denial test. No credentials or private infrastructure details should be sent through ordinary email.

## 4. Ordered external-action tracker

| Step | Action | Responsible role | Dependency | Required evidence | Status now | User action needed? |
|---|---|---|---|---|---|---|
| 1 | Review and, if desired, send the ISP author inquiry to Aram Avetisyan at the publicly listed address | User authorizes and sends; project lead records it | User review of Section 2 | Actual recipient, sent-message copy, send date/time, and message hash | `NOT_SENT` | Yes |
| 2 | Send the institutional request to an appropriate research office/lab coordinator or IT/security contact | User selects recipient and sends | User review of Section 3 | Actual institutional contact, response, feasibility decision, role and authority evidence | `NOT_SENT` | Yes |
| 3 | Obtain scope-specific rights clarification and independent rights/legal review | Rights holder and qualified reviewer | Author response and exact ISP v2 release | License/rights chain, permitted activities, storage/adjudication and publication scope, written approval or legal basis | `NOT_STARTED` | Yes, to authorize contacts and route evidence |
| 4 | Appoint an independent custodian and provision the institution-controlled environment | Institution appoints; custodian and IT/security implement | Institutional feasibility decision; no shared developer/admin control | Named accountable custodian held in authorized records, distinct identities, protected source/reference/backup stores, audit and incident plan | `NOT_ASSIGNED` | Yes, to initiate request |
| 5 | Execute custody checks and seek G1 acquisition authorization | Custodian and independent IT/security verifier; authorized governance owner decides G1 | Rights review, custodian/environment, retention and integrity plans | Completed C01–C14 evidence, effective privilege/ACL review, approved release, G1 decision record | `BLOCKED` | Yes, for institutional authorization |
| 6 | Qualify source files, subject groups, and development references under G2 | Custodian, clinical lead, and qualified reviewers | G1 pass and authorized acquisition; source/grid mapping | Verified file/coordinate manifest, subject grouping, approved blinded review procedure, reviewer decisions/adjudication, G2 decision | `BLOCKED` | Yes, for clinical/reviewer appointments |
| 7 | Freeze the independent evaluation and request G3 authorization | Custodian, clinical lead, independent statistician, and verifier | G1 and G2; all reference, independence, custody and protocol requirements | Frozen algorithm/adapter/config, subject-disjoint manifest, developer-denial proof, clinical/statistical approvals, sample-size/precision plan, G3 decision | `BLOCKED` | Yes, for qualified approvals |

### Role responsibilities

| Role | Responsibility | Assignment status |
|---|---|---|
| Project developer | Maintains algorithm and research code; cannot enumerate, read, or administer sealed data or backups | Role required; no named person assigned here |
| Independent custodian | Controls authorized acquisition, source archive, annotations, subject grouping, partitions, evaluation inputs, and releases | `NOT_ASSIGNED` |
| Institutional IT/security verifier | Provisions and independently verifies identities, effective access denial, backups, audit logs, and privilege separation | `NOT_ASSIGNED` |
| Qualified ECG clinical lead | Approves clinical reference semantics, annotation policy, target measurement endpoints, and intended claim | `NOT_ASSIGNED` |
| Qualified ECG reviewers | Perform blinded first-pass review and adjudication only after authorization | `NOT_ASSIGNED` |
| Independent statistician | Approves sample-size/precision, subject-cluster analysis, subgroup/multiplicity, and decision criteria | `NOT_ASSIGNED` |
| Rights/legal reviewer | Reviews rights chain and permitted acquisition, processing, expert review, and publication scope | `NOT_ASSIGNED` |

No role assignment or qualification is inferred from this matrix.

## 5. Response-processing procedure

When the user authorizes and sends the inquiry, record the actual recipient, sent date/time, authorized final-message copy, and hash in the approved private record. Do not claim a response is awaited before sending.

When a reply arrives:

1. Preserve the original message thread and attachments in an institution-approved private location. Keep private correspondence, signatures, direct identifiers, and sensitive attachments out of Git.
2. Map each response to `Q01`–`Q08` in the existing [`author-response-register.json`](../author-response-register.json). Record response date, respondent role, covered questions, attachment names/hashes, restrictions, and a protected evidence reference.
3. Separate the respondent’s statement from independently verified facts. A response alone is not automatically `VERIFIED`; compare it with official release metadata, permitted archive headers, source documentation, or independent custodian/legal/clinical review as appropriate.
4. Assign verification to the relevant independent role: custodian for file/subject/grid claims, clinical lead for label/association semantics, rights reviewer for permissions, and scientific evaluator for bounded method-exposure claims.
5. Keep unanswered or unsupported items `UNRESOLVED`, `PARTIALLY_VERIFIED`, or `REQUIRES_EXPERT_REVIEW`. Preserve earlier register snapshots and update the existing register only after verification; do not replace the original correspondence.
6. Update G1/G2/G3 evidence only when the required evidence document and authorized decision actually exist. A request, email response, draft protocol, or planned control is not a gate pass.

Existing registers remain authoritative: [`gate-evidence-register.json`](../gate-evidence-register.json), [`scientific-approval-register.json`](../scientific-approval-register.json), [`author-response-register.json`](../author-response-register.json), and [`custody-verification-form.json`](../custody-verification-form.json). This document is an action queue, not a competing evidence-management system. Historical snapshots must not be overwritten.

## 6. Exact next user action and gate boundaries

Review the author inquiry and institutional request above. If proceeding, select/confirm the author recipient and an appropriate institutional contact, then authorize sending each communication. Neither draft has been sent.

After genuine replies or appointments are provided, their claims can be recorded against `Q01`–`Q08`, checked against evidence, and added to existing registers without replacing earlier snapshots. A proposed custodian remains unassigned until the institution confirms appointment and authority. Custody remains absent until authorized parties provision the environment and complete the existing C01–C14 verification checklist.

Only proceed in sequence: outreach; institutional feasibility and rights review; custodian appointment and verified custody implementation; authorized G1 acquisition; separate G2 reference qualification; then, only if all prerequisites pass, G3 evaluation authorization. No independent scoring is authorized by this package.

Current gates remain G1 `BLOCKED`, G2 `BLOCKED`, and G3 `BLOCKED`. Independent scoring and research-candidate promotion remain `NOT_AUTHORIZED`.
