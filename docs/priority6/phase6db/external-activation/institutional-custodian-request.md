# Request for an independent research custodian and protected environment

**Status: `NOT_SENT`**
**Recipient:** Appropriate university research laboratory coordinator, research office, or institutional IT/security department. No individual or institution is assumed.

**Subject:** Request for institutional contact on independent ECG research data custody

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

## User authorization boundary

This copy-ready request is `NOT_SENT`. The user must select an appropriate institutional recipient and authorize sending. Preparing the request does not assign a custodian, establish custody, or satisfy any access-denial test.
