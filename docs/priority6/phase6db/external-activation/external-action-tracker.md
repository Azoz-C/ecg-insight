# External activation action tracker

**Snapshot date:** 2026-11-05. This is an operational queue, not a replacement evidence register. Response evidence belongs in the existing [`author-response-register.json`](../author-response-register.json); gate evidence belongs in [`gate-evidence-register.json`](../gate-evidence-register.json) and [`scientific-approval-register.json`](../scientific-approval-register.json).

## Ordered unblock sequence

| Step | Action | Responsible role | Dependency | Required evidence | Status now | External response awaited? | User action needed? |
|---|---|---|---|---|---|---:|---:|
| 1 | Review and, if desired, send the ISP author inquiry to Aram Avetisyan at the publicly listed address | User authorizes and sends; project lead records it | User review of [`isp-author-email-ready.md`](isp-author-email-ready.md) | Actual recipient, sent-message copy, send date/time, and message hash | `NOT_SENT` | No | Yes |
| 2 | Send the institutional request to an appropriate research office/lab coordinator or IT/security contact | User selects recipient and sends | User review of [`institutional-custodian-request.md`](institutional-custodian-request.md) | Actual institutional contact, response, feasibility decision, role and authority evidence | `NOT_SENT` | No | Yes |
| 3 | Obtain scope-specific rights clarification and independent rights/legal review | Rights holder + qualified reviewer | Author response and exact ISP v2 release | License/rights chain, permitted activities, storage/adjudication and publication scope, written approval or legal basis | `NOT_STARTED` | No; only after outreach | Yes, to authorize contacts and route evidence |
| 4 | Appoint an independent custodian and provision the institution-controlled environment | Institution appoints; custodian and IT/security implement | Institutional feasibility decision; no shared developer/admin control | Named accountable custodian held in authorized records, distinct identities, protected source/reference/backup stores, audit and incident plan | `NOT_ASSIGNED` | No; institution request not sent | Yes, to initiate request |
| 5 | Execute custody checks and seek G1 acquisition authorization | Custodian + independent IT/security verifier; authorized governance owner decides G1 | Rights review, custodian/environment, retention and integrity plans | Completed C01–C14 evidence, effective privilege/ACL review, approved release, G1 decision record | `BLOCKED` | No | Yes, for institutional authorization |
| 6 | Qualify source files, subject groups, and development references under G2 | Custodian + clinical lead + qualified reviewers | G1 pass and authorized acquisition; source/grid mapping | Verified file/coordinate manifest, subject grouping, approved blinded review procedure, reviewer decisions/adjudication, G2 decision | `BLOCKED` | No | Yes, for clinical/reviewer appointments |
| 7 | Freeze the independent evaluation and request G3 authorization | Custodian + clinical lead + independent statistician + verifier | G1 and G2; all reference, independence, custody and protocol requirements | Frozen algorithm/adapter/config, subject-disjoint manifest, developer-denial proof, clinical/statistical approvals, sample-size/precision plan, G3 decision | `BLOCKED` | No | Yes, for qualified approvals |

**Current gate state:** G1 `BLOCKED`; G2 `BLOCKED`; G3 `BLOCKED`. Independent scoring and research-candidate promotion remain `NOT_AUTHORIZED`.

## Minimal responsibility matrix

| Role | Responsibility | Assignment status |
|---|---|---|
| Project developer | Maintains algorithm and research code; cannot enumerate, read, or administer sealed data or backups | Role required; no named person assigned here |
| Independent custodian | Controls authorized acquisition, source archive, annotations, subject grouping, partitions, evaluation inputs and releases | `NOT_ASSIGNED` |
| Institutional IT/security verifier | Provisions and independently verifies identities, effective access denial, backups, audit logs and privilege separation | `NOT_ASSIGNED` |
| Qualified ECG clinical lead | Approves clinical reference semantics, annotation policy, target measurement endpoints and intended claim | `NOT_ASSIGNED` |
| Qualified ECG reviewers | Perform blinded first-pass review and adjudication only after authorization | `NOT_ASSIGNED` |
| Independent statistician | Approves sample-size/precision, subject-cluster analysis, subgroup/multiplicity and decision criteria | `NOT_ASSIGNED` |
| Rights/legal reviewer | Reviews rights chain and permitted acquisition, processing, expert review and publication scope | `NOT_ASSIGNED` |

No role assignment or qualification is inferred from this matrix.

## Response processing procedure

When the user authorizes and sends the inquiry, record the actual recipient, sent date/time, authorized final-message copy and hash in the project’s approved private record. Do not claim a response is awaited before a message is sent.

When a reply arrives:

1. Preserve the original message thread and attachments in an institution-approved private location. Keep private correspondence, signatures, direct identifiers and sensitive attachments out of Git.
2. Map each response to `Q01`–`Q08` in the existing `author-response-register.json`; record response date, respondent role, covered questions, attachment names/hashes, restrictions, and a protected evidence reference.
3. Separate the respondent’s statement from independently verified facts. A response alone is not automatically `VERIFIED`; compare it with official release metadata, permitted archive headers, source documentation, or an independent custodian/legal/clinical review as appropriate.
4. Assign the verification to the relevant independent role: custodian for file/subject/grid claims, clinical lead for label/association semantics, rights reviewer for permissions, and scientific evaluator for bounded method-exposure claims.
5. Keep unanswered or unsupported items `UNRESOLVED`, `PARTIALLY_VERIFIED`, or `REQUIRES_EXPERT_REVIEW`. Preserve earlier register snapshots and update the existing register only after verification; do not replace the original correspondence.
6. Update G1/G2/G3 evidence only when the required evidence document and authorized decision actually exist. A request, email response, draft protocol, or planned control is not a gate pass.

No communication was sent, no custodian was appointed, no custody control was tested, and no gate changed status during this preparation.
