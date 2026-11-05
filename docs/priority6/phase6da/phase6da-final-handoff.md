# Priority 6D-A final handoff

## Decision

**Phase status: `PHASE_6DA_COMPLETE_READY_FOR_6DB_PREPARATION`.** The authorized public-evidence audit, bounded dataset shortlist, source-neutral reference contract, synthetic verification, adjudication package, custody plan, prospective criteria and unsent creator inquiry are prepared. This status permits qualification preparation only. It does not qualify a dataset, authorize acquisition, authorize independent scoring, or establish clinical measurement accuracy.

| Independent readiness dimension | Status |
|---|---|
| Dataset eligibility | **Provisional** — ISP v2 is `PROVISIONAL_CANDIDATE_FOR_INDEPENDENT_EVALUATION`. |
| Reference qualification | **Ready for expert review** — the protocol and form schema are prepared; no real annotations were reviewed. |
| Independent custody | **Absent** — no separate custodian/security boundary or access denial has been established. |
| Independent scientific evaluation | **BLOCKED**. |
| Candidate promotion | **NOT_AUTHORIZED**. |

## Dataset finding and recommendation

ISP v2 is the primary candidate to qualify because its official release claims cardiologist-delineated P/QRS/T segments and the paper describes 10-second, 12-lead signals. Its official release reports 475 records; v1 reports 499; the paper says 530 in prose and 499 in a table. No source explains the counts. Native sample rate, stored coordinate grid, subject count/linkage, reader workflow, same-beat association, uncertainty and overlap remain unverified. Its CC BY-ND 4.0 metadata requires a rights-holder/legal review of the proposed research and publication outputs.

The ISP authors' ECG-CODE was trained and evaluated on ISP. This confirms public prior use for that separate model but does not establish contamination of ECG Insight's selected DWT/CWT pipeline. The bounded repository/source-history audit found no ISP use in the defined application/research/test paths; broader upstream or private exposure remains unknown. Accordingly, ISP is a provisional candidate and not a sealed test set.

If creator/rights/subject/reference questions cannot be resolved, the scientifically strongest fallback is a newly curated subject-disjoint cohort with blinded expert labels and independent custody. Zhejiang/Ningbo annotations are a narrower, highly selected, incompletely qualified backup. A third-party PTB-XL delineation extension is not presently eligible; PTB-XL's official diagnosis labels are not complete PQRST references.

## What is ready

- A dataset-neutral research contract retains source grid, original integer indices, exact record/lead identities, annotation source, reviewer status, explicit association, uncertainty and unavailable states.
- The contract rejects unsupported wave types, invalid/duplicate coordinates, cross-identity P/T-to-QRS links and undocumented/ambiguous coordinate transforms.
- The reviewer protocol requires blinded independent first-pass decisions, adequate neighboring-cycle context, preserved disagreements and a consensus/third-reviewer path.
- The custodian plan defines OS/infrastructure-level denial, backup separation, tamper-resistant logs, frozen execution, controlled aggregate release, incident response and post-test retirement. None has been implemented.
- Prospective metrics retain Phase 6A's subject-cluster bootstrap and explicitly leave clinical tolerances, sample size, precision/power, minimum coverage and subgroup gates unestablished.

## Outstanding prerequisites and exact next action

**Next action: Phase 6D-B qualification preparation, beginning with the unsent author inquiry and independent custodian appointment.** After the user/institution authorizes contact and identifies a custodian, the custodian should obtain authoritative version/count/subject/source-grid/annotation documentation and written rights clarification, create a controlled archive, and verify developer access denial before any file acquisition. Clinical experts then qualify the P/QRS/T semantics and same-beat references on an approved development review sample; a statistician prospectively approves primary endpoints, sample size/precision, multiplicity and decision criteria. The dataset-specific parser and input manifest may be built only after release format, rights and source-grid mapping are documented. Freeze all identities before any sealed predictions are exposed.

No independent scoring is authorized until all of the following are documented and independently verified: data-use permission; exact release and integrity; subject-grouping and overlap audit; reference adjudication; original-grid mapping; separate custodian and demonstrated developer denial (including archives/backups/admin routes); frozen evaluator/configuration/input manifest; clinical and statistical acceptance decisions; sample-size/precision adequacy; incident and disclosure policy. If these cannot be satisfied, keep the resource descriptive/development-only or choose a new independently governed cohort.

## Preserved project state

The production application remains on `dwt_cwt_onset`. No production algorithms, R detector, validity rules, measurement formulas, frontend or assistant code were changed. Phase 6A through Phase 6C evidence and freezes remain historical and unchanged. LUDB remains `DEVELOPMENT_OR_DESCRIPTIVE_ONLY`; all previously exposed QTDB records remain exposed. No raw ECG, ISP archive, individual annotation, private manifest, credentials or custody material was added.

See [ISP provenance audit](isp-v2-provenance-audit.md), [dataset comparison](alternative-dataset-decision.md), [reference protocol](reference-qualification-protocol.md), [adjudication package](expert-adjudication-package.md), [custody plan](custody-readiness-plan.md), [criteria](prospective-evaluation-criteria.md), [unsent author inquiry](dataset-author-inquiry-draft.md), and [verification report](phase6da-verification-report.md).

**Git handoff:** local branch `codex/priority6-phase6da`, based on closure commit `9490a7ee7a177d0668d69c878776b01f104c10ba`. The final handoff commit is the resulting Git `HEAD` recorded in the execution response. The branch was not pushed or merged.
