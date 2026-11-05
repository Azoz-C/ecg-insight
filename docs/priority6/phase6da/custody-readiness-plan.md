# Independent dataset custody and access-isolation plan

**Current status: ABSENT.** No separate custodian identity, isolated sealed store, independently controlled backup, approved evaluation runner, protected audit log, or demonstrated developer denial has been established. This document is a setup and verification specification only. It changes no local users, credentials, ACLs, dataset permissions or infrastructure.

## Required roles

- **Dataset custodian:** independently authenticated, accountable for source acquisition, rights, subject/record crosswalk, partition, raw archive, annotations, backups, audit logs and incident response. The custodian is not a developer and does not share developer credentials.
- **Clinical reference lead:** approves reference semantics, adjudication scope, reviewer qualifications and clinical target population.
- **Independent reviewers:** perform blinded first-pass annotations/adjudication under the approved protocol.
- **Statistician:** approves primary endpoints, subject-cluster uncertainty, precision/power and multiplicity decisions.
- **Developer/evaluation operator:** can access development data and the frozen evaluator source, but cannot enumerate, read, copy, alter, restore or administer sealed data or backups.
- **Independent verifier:** validates permissions, access-denial evidence, hashes, runner inputs and output disclosure before any sealed execution.

One person may not serve as both developer and independent custodian for the same evaluation. Expert and custodian identities must be verifiable outside the developer-controlled account.

## Recommended Windows-compatible architecture

Use an institution-managed secure environment or a custodian-owned machine/storage service controlled by a different security principal. The developer must not be a local administrator, storage owner, backup operator or member of any group with privilege to bypass file ACLs, take ownership, restore or alter logs. A second local account on a workstation where the developer is administrator is not independent isolation.

1. Place the complete dataset archive, extracted waveforms, annotations, record-to-subject crosswalk and sealed split in custodian-controlled storage outside the developer's authority. Protect snapshots, replicas and offline backups under the same separation.
2. Use OS/infrastructure authorization tied to separate identities. Restrict listing, read, copy, archive creation, ACL/owner modification, backup restore, and deletion for the developer, including inherited directories and temporary locations. Document privilege groups and effective access, not just a GUI “read-only” flag.
3. Maintain development and sealed evaluation paths separately. The evaluator receives only an explicit custodian-approved manifest and permitted signal/reference inputs. It must not mount or enumerate the complete archive and must not expose per-record predictions or identifiers to the developer before release review.
4. Keep immutable hashes of source release, extracted-file manifest, subject-group allocation, evaluator, configuration and permitted input list under custodian control. Partition identity must be fixed before scoring; a reconstructed record-ID allowlist is not secrecy or custody.
5. Store access, failed access, administrative changes, evaluator starts, input hashes and output releases in append-only/immutable or separately administered centralized logs. The developer must not be able to edit or delete these logs.
6. Release only prespecified aggregate outputs after a custodian disclosure review. Suppress or combine small cells where permitted by the approved policy. Raw signal, annotation exports, case-level errors and patient linkage remain restricted.

## Mandatory access-control verification

An independent verifier records date, identity, host, policy hash, commands and outcomes for all steps below. Perform tests on a nonpatient sentinel before staging the actual cohort; then repeat the authorization check against the sealed paths without displaying file contents to the developer.

| Test | Required evidence |
|---|---|
| Custodian access succeeds | Custodian can list/read the approved source and verify its manifest and hash. |
| Developer cannot list sealed data | A developer identity's directory enumeration is denied; no filename or manifest leaks through a mapped drive, search index, shell history or Git checkout. |
| Developer cannot read files/archive | Direct open, copy, archive listing, hash, alternate path, backup/replica and temporary-file attempts are denied. A failed Python allowlist check is not sufficient evidence. |
| Developer cannot alter access | Developer cannot change ACLs, owner, group membership, backup policy, snapshots, encryption keys or storage administration. Verify the developer lacks applicable Windows backup/restore/ownership privileges and infrastructure roles. |
| Logs are tamper-resistant | Developer cannot modify or delete access/administrative logs; verify the independent logger and retention setting. |
| Runner receives only authorized inputs | Record the exact mounted/input paths, hash the allowed manifest, verify no parent/archive access, and test that unauthorized record paths fail before data are opened. |
| Output release is controlled | Custodian compares generated output fields with the prespecified schema, checks identifiers/small-cell disclosure, and signs the aggregate release hash. |

The current project's prior LUDB arrangement did not satisfy these conditions: developer and custodian shared a Windows identity; read-only file attributes and cooperative allowlists were reversible; the complete archive was available to the developer; and logs were not tamper-proof. No change to that arrangement is made here, and reserved LUDB data remain unopened.

## Incident response and test retirement

Before transfer, approve a written response for accidental developer access, unauthorized copy, public exposure, compromised credentials or evaluator escape: stop the run, isolate relevant identities/storage, preserve immutable logs and hashes, notify the data owner/ethics/security contact, assess rights/privacy duties, identify all derived files, and document whether the cohort is retired. After an independent evaluation is viewed, the cohort is exposed to the evaluated team and must not be used for later tuning or described as untouched. Any subsequent qualification needs a new independent cohort and freeze.

## Authorization boundary and next setup action

No Windows account creation, credential change, permission command, remote storage, or dataset movement was performed. Before Phase 6D-B can acquire restricted data, the user/institution must designate an independent custodian and provide a secure environment where the developer has no administrative bypass. The custodian and verifier must then complete the access-denial protocol and sign a custody readiness record. Until then, independent scoring remains blocked.
