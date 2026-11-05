# Expert reference-review workflow

**Status: workflow package prepared; no real reviewer is appointed and no annotation has been reviewed.** The workflow builds on [Phase 6D-A reference semantics](../phase6da/reference-qualification-protocol.md), the dataset-neutral [reference contract](../../../backend/research/priority6da/reference.py), and [review form schema](../phase6da/expert-review-form.schema.json).

## Roles and preparation

- Clinical lead defines intended use, target population, wave definitions, endpoint eligibility, reviewer qualifications, ambiguous/absent rules, and escalation policy.
- Two ECG-qualified reviewers independently annotate a prespecified set when feasible. Their credentials/experience and scope are verified by a custodian/clinical lead, not by this software.
- A third qualified adjudicator or documented consensus process resolves disagreements. The adjudicator cannot see candidate predictions or error direction.
- Custodian controls source waveforms, record/subject linkage, reviewer keys, decisions, audit log, and release. Developer cannot view case-level labels or sealed waveforms.

## Review sequence

1. Freeze the review protocol, eligible record/lead sample, annotation release, coordinate grid, UI/display rules, and nonpatient synthetic workflow version before review.
2. Custodian maps an opaque case token to the real record/lead in protected storage. The reviewer interface displays the original signal grid, native/stored sampling metadata, calibrated units if documented, lead name, sufficient preceding/following beats, signal-validity/exclusion context, and original annotation overlay. No model prediction, model name, error, or candidate-selected window appears.
3. Each reviewer separately marks P/QRS/T existence and boundaries, explicit peak only where source labels provide one, same-beat association, confidence category/rationale, and `SUPPORTED`, `ABSENT`, `AMBIGUOUS`, `NOT_ASSESSABLE`, or `UNSUPPORTED_PATTERN`. Missing source annotation remains a separate `MISSING_REFERENCE` evidence state. They cannot see one another's decisions.
4. Store original first-pass decisions immutably before comparison. Keep exact integer annotation indices, lead, grid ID/origin, release, and source provenance. No nearest-neighbor pairing; no peaks inferred from local extrema; generic QRS markers are not anatomical R/Q/S labels.
5. Compare decisions after both are locked. Agreement is a review outcome, not a self-executing clinical sign-off. Any disagreement in presence, endpoint, wave identity, beat association, or assessability is sent to adjudication. Preserve both initial decisions and the adjudication with rationale; do not overwrite either.
6. Adjudicator reviews the same signal context while blinded to algorithm results, selects a permitted decision, records endpoints only for `SUPPORTED`, records an explicit QRS annotation token and rationale for P/T beat association when supported, and signs the outcome. Unresolved conflict remains `AMBIGUOUS`/`NOT_ASSESSABLE` and is `NOT_EVALUABLE` for dependent intervals.
7. Clinical lead signs the qualification scope and policy version. Custodian verifies reviewer authority, source/coordinate mapping, decision provenance, and secure retention. Only then can a sanitized, permission-approved reference export be made for a separately approved evaluation.

## Wave and interval decisions

P/T same-beat relation requires same record, same lead, source grid, adjacent-cycle context, and explicit reviewer/adjudicator reasoning. It cannot be inferred from timing order alone. PR, QT, and P-duration references remain unavailable until their necessary association is adjudicated. QRS duration can be eligible only with qualified QRS onset/offset in the same QRS group and confirmed coordinates. Missing reference, absent wave, invalid signal, ambiguous morphology, and out-of-scope pattern remain distinct.

## Structured form and synthetic workflow

The Phase 6D-A schema is the source annotation/reference form. Phase 6D-B adds an offline workflow checker in `backend/research/priority6db/review_workflow.py`; tests use only `fixture_only: true` records and fake tokens. It checks two distinct blinded first-pass references, explicit disagreement states, separate adjudication, required rationale, explicit P/T association, and privacy-safe aggregate status. Its output always sets `qualified_reference: false` and `READY_FOR_EXTERNAL_SIGNOFF` means workflow completeness only. It does not validate reviewer credentials, decide truth, parse waveforms, or qualify clinical references.

Preserve the actual qualified reviewer identity, source waveform, and detailed annotations in the authorized protected review environment. Never put patient waveforms, reviewer identity, private record tokens, or signed approvals into the repository.
