# Prospective ECG reference qualification protocol

**Status:** prepared for independent clinical/statistical review. No clinical reviewer has approved this protocol. No dataset-specific annotation reader or accuracy evaluator is authorized here.

## Purpose and unit of reference

An evaluation reference is a provenance-backed annotation decision for one waveform group, from one dataset release, record, lead and explicitly identified coordinate grid. References are not inferred from the algorithm's detections. Raw annotation values and reviewer decisions must be retained in a custodian-controlled source record; the research adapter stores only the agreed reference contract and permitted derived indices.

### Wave semantics

| Wave | Supported landmarks | Semantics that must remain distinct |
|---|---|---|
| P | Onset, peak if explicitly annotated, offset | Explicit absence of P is distinct from a missing label, an ambiguous waveform and an uninterpretable signal. |
| QRS | Onset, offset; an explicitly supplied complex-peak marker | A generic QRS complex marker is not an anatomical R, Q or S peak. Anatomical Q/R/S labels are accepted only when the reference source explicitly labels them as such. |
| T | Onset, peak if explicitly annotated, offset | Explicit absence, missing annotation, ambiguous morphology, and not-assessable signal are separate outcomes. |

A dataset that annotates only segments/boundaries cannot be upgraded to peak annotations by taking the local extremum. Such a derived peak is a prediction/reference estimate, not an annotated reference. A QRS boundary pair may support QRS duration if its semantics, same-lead identity, coordinate grid and qualification status are established.

## Decisions and missingness

Use the adjudication status enum `SUPPORTED`, `ABSENT`, `AMBIGUOUS`, `NOT_ASSESSABLE`, or `UNSUPPORTED_PATTERN` for every expert-reviewed target. The machine contract also represents `MISSING_REFERENCE` when the source has no annotation for an expected reference. Preserve it separately from an expert decision that a wave is absent. Do not map missing to absent, zero, a guessed endpoint, or algorithm failure.

- `SUPPORTED`: reviewer-qualified endpoints or explicitly annotated peak are present, ordered and traceable to the stated lead and grid.
- `ABSENT`: reviewer explicitly finds the wave absent in the stated beat/context. No sample index is supplied.
- `AMBIGUOUS`: multiple plausible morphologies or cycle identities remain. No selected reference index is supplied.
- `NOT_ASSESSABLE`: signal/reference quality or context does not support a decision.
- `UNSUPPORTED_PATTERN`: pattern falls outside the protocol or source semantics.
- `missing_reference`: no annotation/decision is available; this is an evidence gap, not an absent waveform.

Every non-supported decision needs a reason code and free-text rationale stored in the authorized review system. Preserve both reviewers' initial decisions and any final adjudication.

## Same-record, same-lead and same-beat rules

1. Every P, QRS and T reference must carry exact dataset release, record, lead and coordinate-grid identity. Do not borrow a wave from another lead, record or disconnected signal segment.
2. P/T-to-QRS association is accepted only when explicitly supported by source annotation semantics or expert adjudication with sufficient preceding and following context. Record the related QRS annotation identifier and rationale. A P/T wave is not paired merely because it is nearest in time, lies between adjacent QRS labels, or passes an RR/midpoint heuristic.
3. Do not assign a P/T group to multiple beats unless an explicit reference protocol justifies that representation. If multiple assignments are plausible, use `AMBIGUOUS` and return `NOT_EVALUABLE` for interval error.
4. Preserve the original integer annotation indices, sample-rate metadata, lead and annotation-grid origin. If annotations were resampled, cropped or transformed, require a documented mapping with input/output grids, scale, offset, rounding convention, signal preprocessing and provenance. Unknown transformation or source-grid mapping makes timing comparison `NOT_EVALUABLE`.
5. Record the original wave type and annotation symbols exactly. A generic QRS marker must never be recoded as anatomical R/Q/S.
6. Independent expert review is blinded to candidate predictions, candidate labels, model identifiers and error direction. A reference adapter may use only final, approved reference decisions.

## Interval reference eligibility

Intervals are constructed only after the endpoints are qualified, ordered, same-lead, same-record, same-grid and same-beat where required. The formulas are frozen definitions, not claims that the underlying references are qualified:

| Interval | Required reference endpoints | Formula |
|---|---|---|
| PR | Explicitly associated P onset and QRS onset | `(QRS_onset - P_onset) / fs × 1000` |
| QRS duration | QRS onset and QRS offset for one QRS group | `(QRS_offset - QRS_onset) / fs × 1000` |
| QT | QRS onset and explicitly associated T offset | `(T_offset - QRS_onset) / fs × 1000` |
| P duration | P onset and offset from the same P group associated to the same QRS | `(P_offset - P_onset) / fs × 1000` |

No interval is imputed from another beat, lead or endpoint. Missing or invalid endpoints produce no numeric value. If association or coordinate mapping is unresolved, the endpoint-specific and interval-specific outcome is `NOT_EVALUABLE`.

## Expert reference qualification

Two independent qualified ECG clinicians should review a prespecified sample when feasible. Both first-pass decisions are retained. A third qualified reviewer or documented consensus process resolves disagreements under prewritten rules; unresolved cases remain ambiguous. Reviewers mark waveform existence, group boundaries, explicit peaks, same-beat association, uncertainty, signal assessability and rationale. See [expert adjudication package](expert-adjudication-package.md) and [review-form schema](expert-review-form.schema.json).

Review sample selection must be frozen before reviewers see predictions. Include ordinary and anticipated hard cases using metadata-only sampling where possible. If the intended independent test is sealed, only its custodian may expose approved review cases inside a controlled blinded review environment; expert review itself must not reveal candidate results to developers.

## Acceptable and unacceptable constructions

**Acceptable after qualification:** explicit same-lead source annotations; endpoints mapped by a documented transform; explicit absence or uncertainty states; qualified QRS boundaries; explicit adjudicated P/T-to-QRS links; all disagreements and exclusions retained.

**Unacceptable as reference truth:** nearest-neighbor P/T pairing; assuming annotation sequence means same-beat association; treating a generic QRS marker as anatomical R; deriving an absent P/T from empty annotation without confirming annotation completeness; replacing missing endpoints with zeros; deriving a “reference peak” from waveform extrema; rounding/resampling indices without a documented source-to-target mapping; selecting labels based on which interpretation agrees with a candidate.

## Reference eligibility classifications

Each endpoint/interval must have a separate classification: `ELIGIBLE`, `INELIGIBLE`, `NOT_EVALUABLE`, or `MISSING_REFERENCE`. The reason list must state which prerequisite failed: provenance, review status, lead identity, beat association, source grid, invalid support, unsupported morphology, absent wave, unmatched prediction/reference or incomplete context. For independent statistical inference, subject-group linkage is also required; missing subject keys prevent cluster-based inference even when a pointwise landmark can be described.

The research-only implementation at [`backend/research/priority6da/reference.py`](../../../backend/research/priority6da/reference.py) captures this metadata contract and refuses unknown coordinate transformations and unsupported associations. It preserves annotation-grid indices separately from mapped source-grid indices; the mapping is tied to dataset release, record and lead. The [JSON Schema](reference-contract.schema.json) describes serialized fields, while code enforces semantic cross-field rules. It has been tested with synthetic objects only; it is not an ISP parser or a clinical qualification system.
