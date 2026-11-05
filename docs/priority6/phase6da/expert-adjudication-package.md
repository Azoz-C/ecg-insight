# Expert ECG reference adjudication package

**Status:** ready for qualified reviewer and custodian planning. No clinician has reviewed a record, signed this protocol, or adjudicated a reference under this package.

## Reviewer requirements

- Two independent physicians with documented ECG interpretation experience, including waveform delineation experience appropriate to P/QRS/T boundaries. The clinical lead must define the qualification threshold and document each reviewer's role and conflict disclosures.
- A third qualified ECG reviewer or an agreed consensus panel for disagreements.
- Reviewers must not be involved in tuning the candidate method and must be blinded to candidate predictions, names, methods and errors. If one reviewer cannot be blinded to an already public dataset/source, record the limitation and do not describe that review as fully blinded.
- A separate custodian controls case selection, source files, reviewer identities, crosswalks and the final record. Developers receive only authorized de-identified aggregate outputs.

## Review workflow

1. **Prepare source identity.** Custodian pins dataset release/archive checksum, record and patient-group key, lead, original and annotation sampling grids, units/calibration, source-coordinate mapping and display transform. Any unresolved field is shown as unknown; it is not inferred.
2. **Select and freeze cases.** Use a prospectively defined sample that represents routine and difficult morphology/quality patterns. Keep all selected records for a subject together. Do not choose cases based on algorithm errors. Place record/subject crosswalks outside the developer workspace.
3. **Display context.** Each reviewer independently sees the unmodified waveform for the target lead plus enough preceding/following beats to understand cycle association. Display sampling rate, units, lead name, sample-index axis, and any invalid/disconnected regions. Mark filtering/resampling if an approved viewing transform is used; preserve original-grid cursor indices. Do not show candidate outputs or candidate-specific overlays.
4. **First-pass decisions.** Each reviewer records P/QRS/T wave existence, onset/offset and explicitly visible peak markers, same-beat association, confidence/uncertainty category, signal assessability and rationale using the form schema. A generic complex marker remains `generic_qrs_complex_marker`; it is not called R/Q/S.
5. **Compare disagreements.** After both first passes are locked, the custodian identifies disagreement classes without revealing candidate behavior. Preserve each original judgment. A consensus meeting or third review addresses only predefined disagreements; no silent overwrite is allowed.
6. **Resolve or abstain.** Final result is `SUPPORTED`, `ABSENT`, `AMBIGUOUS`, `NOT_ASSESSABLE`, or `UNSUPPORTED_PATTERN`. If two plausible cycle assignments remain, no association is emitted and dependent PR/QT/P-duration references are `NOT_EVALUABLE`.
7. **Audit and release.** Clinical lead signs endpoint semantics, qualification rule and adjudicated counts. Custodian signs source identity, selection, access logs and release manifest. Only the prespecified aggregate/reference fields needed by the frozen evaluator are released to the evaluation environment.

## Decisions and uncertainty

Use categorical uncertainty plus rationale; do not create an uncalibrated probability. Preserve absence separately from missing annotation. Record disagreement rather than selecting the interpretation that yields better candidate performance. A sample not assessable due to artifact, boundary truncation, lead dropout or unknown mapping is not an algorithm failure and is not a known physiological absence.

## Form schema and synthetic example

[`expert-review-form.schema.json`](expert-review-form.schema.json) defines a synthetic-safe JSON shape. It contains no patient waveform, actual record identity or reviewer identity. At execution time, the custodian stores the real case token and reviewer key in restricted storage, not Git. The form intentionally has no prediction field and requires reviewers to affirm that candidate outputs were concealed.

For example, a synthetic T-wave group with two plausible QRS associations would be entered as `AMBIGUOUS`, with null onset/offset/peak and a rationale. It would not be paired to the nearest QRS. This example tests form behavior only and is not a clinician decision.

## Required sign-off evidence before any independent evaluation

- Clinical lead approval of endpoint definitions, reviewer qualifications, absence/ambiguity rules and acceptable adjudication process.
- Independent reviewers' documented qualifications, blinded first-pass logs, disagreements and final decisions.
- Dataset author/custodian confirmation of source grid, lead semantics, subject grouping and licensing/consent constraints.
- Independent custodian verification of access controls and separation from developers.
- Statistician approval of subject-cluster inference, sample-size/precision plan and primary endpoints.
- Immutable hashes for source release, reference adapter, evaluation configuration and allowed input manifest.

No sign-off or actual adjudication is represented by this preparation.
