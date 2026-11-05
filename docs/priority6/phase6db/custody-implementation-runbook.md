# Independent dataset custody implementation runbook

**Status: planned, not established.** No account, ACL, storage service, archive, backup, or custodian identity was created or modified in Phase 6D-B.

## Recommended architecture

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

## Setup sequence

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

## Recovery and incident response

For suspected unauthorized read/copy, lost credentials, developer access, backup exposure, runner escape, or publication: stop execution; preserve host and centralized logs/hashes; disable affected identity through the authorized administrator; notify the dataset owner, institution security/data-protection officer and rights holder as required; inventory derived files and recipients; assess containment/notification duties; decide with governance whether the cohort is retired; document the incident without altering the original audit trail. Do not self-delete artifacts or silently rebuild a partition.

## Current boundary

This runbook changes no Windows accounts, ACLs, encryption keys, remote infrastructure, local dataset permissions, or files outside the repository. The current custody state is `ABSENT`; future status may become `ESTABLISHED` only after the independent custodian and verifier execute and document the tests in [`custody-verification-checklist.md`](custody-verification-checklist.md).
