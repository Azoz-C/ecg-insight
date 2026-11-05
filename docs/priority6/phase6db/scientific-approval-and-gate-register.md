# Scientific approval and G1/G2/G3 gate register

**All current acquisition/review/scoring gates are `BLOCKED`.** Candidate promotion remains `NOT_AUTHORIZED`. No human approvals are represented.

## Gate definitions and current state

| Gate | Scope | Evidence required | Current status |
|---|---|---|---|
| G1 — acquisition authorization | Exact release and rights; custodian identity and secure destination; integrity, data-protection and retention plan | Rights-holder/legal evidence; signed custodian assignment; controlled storage and approved acquisition runbook | `BLOCKED`: release metadata are identified, but rights/use, destination, custodian and institutional plan are not approved. |
| G2 — development-reference review | Source file/grid mapping; eligible development cohort; subject grouping; blinded expert review; uncertainty/disagreement; sealed cohort separation | Authorized G1 acquisition, verified nonsealed sample, clinical protocol approval, reviewer credentials and custodian controls | `BLOCKED`: no archive acquired, no file format/source mapping verified, no reviewers authorized, no cohort approved. |
| G3 — independent evaluation | Qualified dataset/subjects/references; demonstrated custody isolation; frozen method/configuration; approved endpoints and criteria; sample precision; incident/disclosure | Qualified independent dataset, expert/statistician approvals, separate custodian/security-verifier evidence, frozen evaluation identity | `BLOCKED`: independent eligibility and custody prerequisites remain unresolved. |

G1 does not imply G2; G2 does not imply G3. A machine checker cannot issue organizational authorization. `PASS` is only an evidence-completeness result after an independent authority has verified the referenced evidence. The utility always returns `authorization_granted: false`.

## Decision and responsibility register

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

## Quantitative acceptance decisions still open

No clinical error tolerance, minimum landmark/interval coverage, maximum abstention, false-valid risk ceiling, tail-error limit, subgroup minimum, runtime ceiling, primary-endpoint hierarchy, CI-bound rule, sample size or power target is approved. Normal physiological ECG ranges are not algorithm-error tolerances. Retain the Phase 6A bootstrap starting plan (10,000 subject-cluster replicates, seed `20261104`, 95% percentile intervals and frozen empirical p95 convention) only as a template pending statistician approval; it is not a sample-size justification.

## Machine gate check

The current non-sensitive evidence input is [`gate-evidence-register.json`](gate-evidence-register.json); its snapshot is [`gate-readiness-snapshot.json`](gate-readiness-snapshot.json). The checker is `backend/research/priority6db/gate_checker.py`. Missing, unverified, hash-mismatched, outside-root, synthetic, or unsupported human approval evidence blocks the relevant gate. It cannot validate whether a person is a qualified clinician/statistician; a separate verifier must validate identity and authority. The code never grants authorization.

From `backend/`, run `python -m research.priority6db.gate_checker ..\docs\priority6\phase6db\gate-evidence-register.json --evidence-root .. --output ..\docs\priority6\phase6db\gate-readiness-snapshot.json`. Exit code `2` is the expected result while any gate is blocked; the JSON result is authoritative for evidence presence only, not an access permit.
