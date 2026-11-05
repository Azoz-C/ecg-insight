# Reference adjudication readiness

## What exists

The dataset-neutral Phase 6D-A reference contract already represents dataset/release, record, optional subject group, lead, annotation/source grids, coordinate transform provenance, wave type, onset/offset, explicitly sourced peak semantics, annotation source, review status, P/T-to-QRS association, missingness, uncertainty, and eligibility. It preserves generic QRS-complex markers separately from anatomical Q/R/S labels and refuses unqualified P/T links. No dataset-specific ISP parser has been built.

Phase 6D-B adds a small synthetic-only review-state checker. It preserves separate first-pass decisions, requires distinct blinded reviewers, detects disagreement, requires an explicit independent adjudication record, disallows measurement coordinates for non-supported decisions, and refuses to label any reference clinically qualified. A P/T case without adjudicated QRS association is returned as `INTERVAL_REFERENCE_NOT_ELIGIBLE`. The aggregate serializer omits all case/record tokens.

## Verification and limits

Focused tests use constructed sample indices and fixture-only provenance; they contain no waveform arrays, patient annotations, or actual reviewer identities. Test success demonstrates validation behavior, not clinical correctness, qualified reader decisions, or reference accuracy. A real review still needs G1/G2 authorization, source-grid and release qualification, independent subject grouping, a qualified clinical lead, verified reviewer credentials, blinding, adjudication, audit evidence, and custodian sign-off.

Until those exist:

- `SUPPORTED` in a synthetic fixture is not a reference.
- PR, QT, and P-duration truth cannot be generated from inferred nearest-neighbor pairs.
- Peaks cannot be manufactured from signal extrema.
- No reference value is eligible for independent scoring.
- Independent scientific evaluation remains blocked.
