# ISP v2 reader interface and future acquisition specification

**No ISP waveform archive was downloaded, opened, extracted, or parsed in Phase 6D-B.** This is a requirements specification, not an implemented ISP reader.

## Publicly confirmed metadata

The [official Zenodo v2 record](https://zenodo.org/records/14679837) and metadata API identify DOI `10.5281/zenodo.14679837`, published 2025-01-17, one file `isp_delineation_dataset.zip`, 41,016,366 bytes, MD5 `a070d5f7d5ff88ce823dbedc7412ee28`, and CC BY-ND 4.0. The record description reports 475 records with manually segmented P/QRS/T. The [2024 paper](https://arxiv.org/html/2406.02711) describes 10-second 12-lead records, says experiments resampled all records to 1,000 Hz, and lists P/QRS/T onset and offset endpoints. These public statements do not establish the archive's native/stored source grid or complete file schema.

## Parser input contract (requirements, not assumptions)

A future reader must produce dataset-neutral `WaveReference` objects and a separate signal metadata manifest. For every source file it must record release DOI/version, archive and member hashes, record key, any custodian-held subject-group key (not public), lead identity/order, stored sample rate, native acquisition rate if supported, sample count, units/calibration, digital format, origin/crop, invalid-sample representation, annotation source/reader status, label code, coordinate grid, and explicit transform provenance.

Before endpoint creation, the reader must verify the archive against Zenodo's published MD5 and independently calculate SHA-256 for the archive and each extracted member. Extraction must reject absolute paths, `..` traversal, links escaping the destination, duplicate normalized names, unexpected file counts/types, and unbounded decompression. Preserve original archive, metadata JSON, version record, extraction log, and byte hashes under custodian control.

## Coordinate rules

Keep original annotation indices as integers on their stated grid. Require explicit source grid/origin and record/lead-specific transformation for any crop, resampling or rate change: input and output grid IDs, scale, integer offset, rounding convention and provenance. Do not infer a mapping from a figure or from the paper's experimental 1,000-Hz rate. If native/stored rate or annotation grid is unknown, keep the point timing `NOT_EVALUABLE`; do not resample or round as an implicit fallback.

## Reference identity rules

Only documented source labels can create a wave group. The paper describes six boundary classes; the reader must not fabricate P/T peaks or anatomical Q/R/S landmarks. A generic QRS complex symbol remains a complex marker, not R. Missing annotation, explicit absence, ambiguity, not-assessable signal and unsupported pattern remain different statuses. P/T same-beat association requires source semantics or independent expert adjudication, not event order or nearest-neighbor logic. Output only same-record/same-lead annotation identities and preserve unmatched groups.

## Future controlled acquisition sequence (custodian only)

1. Obtain G1 rights/use approval, an assigned independent custodian, secure destination, retention plan and acquisition authorization.
2. Resolve exact target release and record metadata; save Zenodo API response, web page, license ID, retrieval timestamp and DOI under custodian control.
3. Download only the authorized v2 archive from the official Zenodo file URL to encrypted custodian storage. Do not download v1 unless separately authorized for a documented reconciliation.
4. Verify byte count and published MD5; calculate SHA-256; stop on any mismatch. Preserve the archive unchanged.
5. Safely extract to a new, restricted path; inspect only technical file structure needed to qualify format; record every member name/size/hash. Do not expose record-level filenames to developers.
6. Reconcile actual files with the creator-provided count/crosswalk and identify subject groups using authorized non-outcome provenance. Do not partition by record count or guessed identity.
7. Verify stored signal rates, units, lead ordering, lengths, annotation grid/origin, missingness, and any mapping. Compare the parser on custodian-approved development material only after G2.
8. Complete clinical reference adjudication and resolve rights concerning private working copies/derivatives. Keep raw/derived reference material under custody.
9. Freeze source release, source manifest, parser commit, dependency lock, reference policy, subject grouping and allocation hashes before any prospective scoring.

The v1 and v2 record-count mismatch is still unresolved; the custodian must not infer that a local 475-row or 499-row file set is complete until the creators reconcile it. See the [author inquiry](author-inquiry-package.md) and [evidence register](external-evidence-register.md).
