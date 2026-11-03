# Priority #4R Final Independent Evaluation Protocol

**Frozen before any prediction-error run on the selected records:** 2026-11-03. This protocol supplements, and does not alter, the original Priority #4 and Priority #4R records.

## Independent records and provenance

Use every QTDB 1.0.0 record that has a `.q1c` file and is not listed as evaluated in any pre-existing Priority #4 or #4R result manifest. This rule yields 77 records disjoint from the 28 previously evaluated records. The manifest, per-file official SHA-256 values, headers, lead names, sample rates, and available q1c boundary counts are frozen in `independent-record-manifest-2026-11-03.json`. All `.hea`, `.dat`, and `.q1c` files for these records were verified against the dataset's published checksum list before evaluation.

`.q1c` denotes annotator 1's audited second-pass manually determined waveform boundaries for selected beats. The database does not annotate every beat. This set has 77 records, 77 annotation channels with selected QRS annotations, 23,249 q1c annotations, nine lead labels, and is 250 Hz throughout. It cannot establish performance at other sampling rates. QTDB documentation describes the manual-boundary file types and the annotation audit process: [dataset and file descriptions](https://physionet.org/content/qtdb/1.0.0/) and [manual annotation procedure](https://physionet.org/files/qtdb/1.0.0/doc/node5.html).

## Frozen comparisons and processing

On exactly the frozen records, same annotated channels, and same q1c beats, compare:

1. NeuroKit2 DWT (the original Priority #4 implementation).
2. Existing Priority #4R DWT/CWT QRS-onset hybrid.
3. Final remediated method, after its code hash is frozen.

Use the existing preprocessing, signal-validity qualification, qualified filtered samples, source sample grid, selected lead, and production R peaks. Do not redetect R peaks, change preprocessing, concatenate spans, resample outside the existing delineator, or score unannotated beats. Keep the original Priority #4 parser/matching rules: same-lead inclusive R-in-QRS pairing; closest QRS midpoint resolves overlaps; ties remain unmatched; explicit markers only; missing, ambiguous, invalid, or unsupported endpoints remain unavailable. Compute durations only from the matching annotated endpoints. Retain all record- and lead-level results.

## Outcomes

For P onset/peak/offset, QRS onset/offset, T onset/peak/offset, PR, QRS duration, QT, and P duration, report eligible and qualified counts, coverage, signed error, median and 95th-percentile absolute error, unavailable reasons, invalid-reference counts, beat mismatches/ties, and per-record and per-lead summaries. Report measurement errors only when both annotated endpoints are present and the algorithm qualifies both endpoints. Do not treat beats within one record as independent in uncertainty calculations.

Use 10,000 record-cluster bootstrap replicates with seed `20261103`. Resample records as clusters, retaining all beats/channels within a selected record, and compute 95% percentile intervals for differences in coverage, median absolute error, and p95 absolute error. Report the aggregate and bootstrap interval for each output. Also show raw per-record paired deltas and any regressions; no regression is hidden by pooling.

## Predefined research-use criteria

There are no clinical pass thresholds in this project. The QTDB q1c subset contains audited single-annotator boundaries for selected beats; it does not provide a universal timing tolerance or an every-beat reference. Accordingly, do not invent an absolute millisecond accuracy threshold. Before evaluation, define the acceptance target as **non-inferiority to the current experimental hybrid with a zero degradation margin**, which is the narrow intended scope of this remediation.

For `QUALIFIED FOR EXPERIMENTAL USE`, all of these gates must pass:

- **Safety:** no output crosses or bridges excluded/unknown/interpolated/disjoint signal regions; no out-of-span or misaligned endpoint; no invalid or nonpositive interval is emitted; no invalid/missing endpoint is represented as zero; existing R peaks/RR and assistant behavior remain unchanged; C03 remains research-only and NOT PROMOTED.
- **Measurement coverage:** for each PR, QRS duration, QT, and P duration output, final coverage is not lower than the existing hybrid, and the record-cluster 95% interval for the coverage difference has a lower bound at or above 0 percentage points.
- **Timing:** for those four intervals and every scored landmark, final median and p95 absolute error are not greater than the existing hybrid; the record-cluster 95% interval for each error difference has an upper bound at or below 0 ms. Errors remain conditional on qualified predictions, with coverage reported beside them.
- **Record behavior:** publish every record-level delta. A criterion above that fails on the aggregate or cluster interval is a failure; an aggregate cannot conceal a degradation pattern that contradicts its reported uncertainty.
- **Performance:** on paired realistic region runs, the remediated method's median and p95 latency and peak process memory do not exceed the existing hybrid. Report DWT, existing hybrid, and final method measurements under the same fixed environment and signal inputs.
- **Integration:** targeted backend/frontend tests, relevant Priority #1/#2 contracts, assistant isolation, history compatibility, lint/typecheck/lock checks, and source-integrity checks pass. No paid external API calls.

The zero-margin comparison is a conservative engineering non-inferiority rule, not a clinical standard. If any gate fails or an estimate is too sparse to calculate, classification is `PARTIALLY QUALIFIED` (unless a critical verification prerequisite is blocked). No threshold may be relaxed after the independent result is observed. A failed evaluation ends this dataset's role as an untouched test set; do not tune on it or report a retuned result as independent.

## Sampling-rate and dataset limitations

The independent dataset provides only 250 Hz records, so rate transfer claims require separate appropriately annotated data. Synthetic coordinate/rate fixtures verify sample mapping only; they do not count as independent accuracy evidence. Missing or sparse q1c labels are not algorithm failures, but they remain outside accuracy denominators and must be reported.

## Freeze identities

The independent selection and metadata are in `independent-record-manifest-2026-11-03.json`. Before opening error results, freeze the final algorithm SHA-256, previous method identities, evaluator SHA-256, environment/dependencies, and this protocol's SHA-256 in a separate final-code freeze file. Write outputs only to new, non-overwriting files under `docs/priority4r/final-qualification/`.
