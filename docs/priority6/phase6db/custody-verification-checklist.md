# Custody verification checklist and evidence form

**Current checklist status: NOT EXECUTED.** No independent custodian or sealed store exists in the checked-out environment. A local cooperative allowlist is not an access-control test.

## Execution rules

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

## Results form

The [machine-readable form](custody-verification-form.json) uses placeholders only. For each test, the custodian records: `PASS`/`FAIL`/`NOT_RUN`, date/time/timezone, custodian and verifier references, host/OS identity, policy/configuration hash, evidence reference and hash, result code, deviation, and corrective action. Store raw paths and identities in the protected system; commit only a sanitized status summary. Any failed or unrun required denial test keeps custody `PLANNED_NOT_VERIFIED` or `ABSENT` and blocks G3.

Microsoft's file-system auditing requires a matching SACL and configured audit policy; logging is evidence only if the developer cannot edit the logs or the policy ([Microsoft Audit File System](https://learn.microsoft.com/windows/security/threat-protection/auditing/audit-file-system), [Microsoft Access Control overview](https://learn.microsoft.com/windows/security/identity-protection/access-control/access-control)).
