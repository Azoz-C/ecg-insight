# Phase 6D-B final handoff

## Classification

**`PHASE_6DB_PREPARATION_COMPLETE`** — the authorized technical and documentary preparation is complete to the extent possible without author response, legal/clinical/statistical approval, or an independent custodian. This classification does not authorize data acquisition, reference review, or scoring.

## Current decisions

- **ISP v2 eligibility:** `PROVISIONAL`; exact release metadata and public cardiologist/manual annotation claims are verified, but record counts, source grid, subject links, annotation workflow/same-beat semantics, rights scope, and exposure split membership remain unresolved.
- **Custody:** `ABSENT` (the implementation plan is documented but no independent principal/storage or denial test exists).
- **Expert adjudication:** `WORKFLOW_READY_NO_REAL_REVIEW` (synthetic workflow and form; no real qualified reviewer or annotation decision).
- **G1 acquisition:** `BLOCKED`.
- **G2 development-reference review:** `BLOCKED`.
- **G3 independent scoring:** `BLOCKED`.
- **Research candidate promotion:** `NOT_AUTHORIZED`.

## Completed

- Creator inquiry refined to remove settled facts, cite public contact provenance, and remain explicitly `NOT_SENT`.
- Machine-readable unresolved evidence and response registers prepared.
- Enforceable custodian-controlled Windows/institutional architecture and verification checklist specified; no local ACL/account changes made.
- Reviewer workflow and privacy-safe synthetic implementation prepared.
- Dataset-neutral reference contract reused; no speculative ISP parser or patient-data fixture added.
- G1/G2/G3 evidence checker implemented with fail-closed missing/hash/approval/prerequisite handling.
- Acquisition, file-integrity, coordinate mapping, review and approval steps specified for the authorized custodian.

## Remaining external dependencies

The user/institution must appoint an independent custodian and security verifier, select recipients and authorize external contact, obtain creator responses and rights review, provide an institution-controlled secure environment, and obtain qualified ECG and statistical review. The creators must reconcile record/version counts, define source and annotation grids, clarify subject/repeat structure and splits, explain annotation and same-beat semantics, and confirm rights they control. Qualified reviewers must adjudicate P/T-to-QRS associations and unresolved reference semantics. A statistician and clinical lead must approve intended use, primary endpoints, acceptable errors/coverage, sample-size/precision and subgroup rules. No such approval is fabricated here.

## Next action

1. User reviews the unsent [`author-inquiry-package.md`](author-inquiry-package.md) and selects whether/whom to contact.
2. Institution assigns the independent custodian, IT/security verifier, clinical lead, statistician and rights reviewer.
3. Obtain scope-specific rights and author clarifications; only then decide whether to authorize G1 acquisition into the custodian-controlled environment.
4. After G1, the custodian qualifies source files and subject groups; experts approve and execute G2 development-reference review.
5. Only after separate G3 sign-off, frozen configuration and demonstrated developer denial may an independent scoring protocol be authorized.

**Independent scientific evaluation remains `BLOCKED`. No ISP acquisition, waveform inspection, external contact, clinical adjudication, or independent scoring occurred in this phase.**
