# Step 7A.2 — VitalDB Arrhythmia pre-flight

**NO-GO — VitalDB is not sufficiently aligned with the Stage-A target**

This decision concerns operational qualification from the local package under the prohibition on undocumented interval semantics. The **label definitions align conceptually** with QRS unusable versus QRS visible. However, the package supplies sparse rhythm rows and generic poor-quality boundaries without a documented conversion to continuous Noise intervals. Consequently, six cases with a verified fully contained 10-second Noise window have not been established. This is not a finding that the dataset lacks Noise or that its source definitions are unsuitable.

No Stage-A inference, SQIs, training, recalibration, waveform decoding, network access, final-six selection or application changes occurred. Stop after this pre-flight.

## Archive and included sources

The archive was found automatically in **`backend/training6/`**, rather than the requested `backend/training4/`. The latter contains other datasets; they were not opened. The original ZIP was not moved or modified.

- Filename: `vitaldb-arrhythmia-database-an-anesthesiologist-validated-large-scale-intraoperative-arrhythmia-dataset-with-beat-and-rhythm-labels-1.0.0.zip`
- Size: **3,534,362 bytes**, 3.371 MiB.
- SHA-256: `26285a417922bedc30e40eb2a3efed5201d3cced242c7c50b082af9f0d4356f9`.
- One outer directory matching the archive stem; **486 files**: 482 annotation CSVs, `metadata.csv`, `README.md`, `LICENSE.txt`, and `SHA256SUMS.txt`.
- Total uncompressed size: 21,926,799 bytes. No files were extracted.
- **482 unique explicit case IDs**, matched exactly between metadata and `Annotation_Files/Annotation_file_[case_id].csv`.

All source statements below come from the included `README.md`; observed counts come from metadata and annotation CSVs. The README, metadata and all 482 annotation files passed the included SHA-256 manifest checks (484 verified members). No external documentation was substituted for missing local semantics.

## Exact source definitions and provisional mapping

Source: `README.md`, **Rhythm and Signal Quality Annotations → Signal Quality Labels**.

**Noise**

> This label was applied to segments where artifacts are so severe that QRS complexes themselves cannot be detected. Therefore, segments labeled as 'Noise' do not contain beat-level annotations.

This supports a **candidate external QRS-unreliable proxy**. QRS itself is not expected to be identifiable; it is not merely a P/T morphology label. The definition does not by itself resolve continuous interval boundaries in the delivered CSV.

**Bad Signal Quality**

> This flag was used for segments where QRS complexes are visible but noise obscures P-wave or T-wave morphology, making accurate interpretation difficult. This label can be used alongside other rhythm labels when the underlying rhythm remains interpretable.

This supports a **candidate QRS-usable / morphology-degraded proxy**, provided that the QRS-visible state is separately identified from Noise. It can coexist with rhythm annotations.

The raw `bad_signal_quality` column is broader: its own column definition covers excessive noise or poor quality. In the data it is True on many Noise rows. Therefore **`bad_signal_quality=True` must not be mapped directly to QRS usable**. This is a material distinction between the named clinical concept and its generic encoded flag.

Other observed labels include beat type `U` and rhythm `Unclassifiable`. The local documentation provides no rule equating either to signal unreliability; neither is a C3 substitute. Normal or arrhythmia labels alone are not unconditional quality guarantees. Other rhythms could supply future controls only when a usable quality state is unambiguous. All mappings remain provisional and were not implemented.

## Encoding, case counts and independence

The usual annotation fields are exactly:

| Field | Included definition / observed role |
| --- | --- |
| `time_second` | Seconds from recording beginning; documented as an R-peak timestamp for beat rows. Noise rows have no beat type and must not be treated as detected QRS events. |
| `beat_type` | Individual beat class; blank on all 10,098 Noise rows. |
| `rhythm_label` | Rhythm label for the segment containing the row; includes literal `Noise`, other rhythm values and blanks. |
| `bad_signal_quality` | True/False membership flag for excessive noise/poor-quality segments. |
| `bad_signal_quality_label` | Generic poor-quality boundary markers `StartN` / `EndN`; blank on other rows. |

There is **no dedicated Noise start time, end time, duration, segment ID, or documented hold/interpolation rule**. Metadata fields `analysis_start_time_sec`, `analysis_end_time_sec`, and `analyzed_duration_sec` describe the case's analyzed span, not per-quality intervals. `total_beats` and `rhythm_classes` are metadata summaries; durations must not be inferred from row counts.

480 files use the five columns in the order above. Case 3828 has the same names in a different order. Case **2453** instead has `caseid,beat_type,time_second,rhythm_label,bad_signal_quality`, with **no boundary column**. Its nonblank `caseid` values are `2453.0`; 14 rows leave that field blank. The filename/metadata linkage remains available.

| Presence criterion, from observed rows | Cases |
| --- | --- |
| Any `rhythm_label=Noise` | **250** |
| Any `bad_signal_quality=True` | **392** |
| True flag with a nonblank, non-Noise rhythm on the same row | **379** |
| Both Noise and flagged non-Noise evidence | **232** |
| Neither Noise nor flagged non-Noise evidence | **85** |

The 379 count is an explicit **candidate QRS-visible-quality presence criterion**, not a claim that the boolean encodes the exclusive Bad Signal Quality concept. There is no literal standalone `Bad Signal Quality` rhythm value. If using the broad flag instead, 245 cases contain both Noise and that flag; five Noise cases have no True quality flag at all.

Metadata contains **473 distinct nonmissing `subjectid` values across 482 cases**. Eight IDs repeat, accounting for nine additional cases:

| Repeated subjectid | Case IDs |
| --- | --- |
| 264 | 1276, 2016 |
| 485 | 846, 4510 |
| 2242 | 2852, 3689, 4771 |
| 2369 | 1317, 6245 |
| 4833 | 634, 2305 |
| 5105 | 2947, 3492 |
| 5666 | 1377, 3189 |
| 5820 | 2762, 3535 |

The safest available grouping key is **`metadata.subjectid`**, keeping all cases with the same value together. The README calls the collection 482 surgical patients, which does not match the number of distinct supplied subject identifiers. The local package does not include a dictionary defining identifier construction or guaranteeing one patient per case. Thus recording/case linkage is available, and subject grouping is available, but **patient-level independence is not proven from the included identifier documentation**. Do not equate 482 cases with 482 independent patients.

## Interval evidence and potential 10-second windows

Matched positive-duration `StartN`/`EndN` markers bound **generic poor-quality spans**. The table groups those spans by all nonblank rhythm values observed between their boundaries, including endpoint rows. It does not assign a new label to every instant of a span, forward-fill blank rows, or apply majority labels.

| Observed generic-quality span group | Spans | Cases | Summed seconds | Median seconds | Range seconds |
| --- | --- | --- | --- | --- | --- |
| Only Noise among nonblank rhythm rows | 670 | 197 | 5863.192 | 4.911 | 0.950-85.792 |
| Only non-Noise rhythm rows | 2804 | 371 | 14150.117 | 3.339 | 0.542-93.000 |
| Noise and other rhythm rows mixed | 214 | 114 | 3040.289 | 9.811 | 1.125-73.983 |
| No nonblank rhythm evidence | 11 | 10 | 36.017 | 1.647 | 0.608-14.094 |

These are descriptive span subsets, **not exact whole-dataset Noise or exclusive Bad Signal Quality interval totals**. Summed durations are not unions and may include overlaps. The README reports **67,734 seconds of Noise**, but does not provide its interval construction rule or an explicit Noise interval table. That source-reported total cannot be independently reconstructed without adopting undocumented semantics. Exact total Noise interval count, exact reconstructed Noise duration, and exact exclusive Bad Signal Quality interval count/duration are therefore **unavailable from documented encoding**.

For geometry only, a fixed recording-origin window `[10k, 10k+10)` fits a paired span `[a,b)` when `10k >= a` and `10k+10 <= b`. The count is `max(0, floor(b/10)-ceil(a/10))`. This estimate uses full containment, never majority labels; it is not a sample-level waveform check.

| Observed span evidence | Potential distinct non-overlapping 10-s slots | Cases with a slot | Distinct supplied subjectid values |
| --- | --- | --- | --- |
| Only Noise among nonblank rhythm rows | **200** | **46** | **46** |
| Only non-Noise rhythm rows in generic poor-quality spans | **222** | **73** | **73** |

The second count was 223 when counted per span; one duplicate grid slot in overlapping spans of case 1063 was removed. Noise has 200 unique slots. Mixed spans contain another 139 per-span slots and untyped spans one; they are not included in either potential target count. This is an accounting distinction, not a permanent data exclusion or label implementation.

**At least six potential Noise case IDs exist, but at least six verified unambiguous Noise cases are not established.** A generic poor-quality span with only observed Noise rows has no locally documented guarantee that every instant shares the severe Noise state. The CSV also contains mixed spans, blanks and Noise outside those markers. Treating the potential slots as certified Noise windows would require the missing conversion rule. Eligibility is therefore **unverified, not zero**. The JSON retains all 46 potential case IDs in numeric order, with subject IDs and potential slot counts; no final six were chosen.

## Overlap, gaps and ambiguity

The annotation-only scan found:

- **214** generic-quality spans containing both Noise and other rhythm labels, across 114 cases. In 26 spans, the extra rhythm value occurs only at a boundary, whose inclusion rule is undocumented.
- **11** positive-duration spans with no nonblank rhythm evidence.
- **17** unpaired/duplicate marker IDs and **70** nonpositive marker pairs; these were not silently repaired.
- **7** overlapping positive-duration marker-pair combinations, across six cases. Some are same-type duplicates; others are mixed. They require explicit handling before an evaluation.
- **991** Noise rows with the quality flag False; **986** Noise rows outside valid paired generic-quality spans. This makes the generic markers insufficient as a complete Noise interval representation.
- **250** equal-time adjacent row pairs, zero descending time steps, and zero rows outside their metadata analysis ranges. Equal-time entries are not automatically contradictory, but row order alone must not invent boundary precedence.

The source explicitly describes selected arrhythmia-candidate segments rather than an exhaustive annotation of each surgery. Unannotated time must not become a usable control by default. Noise has no beat annotations, so gaps between Noise timestamps cannot be treated as ordinary R-R intervals. Future evaluation should use only authoritatively bounded, unambiguous quality states and record the disposition of mixed, overlapping, malformed and unknown spans.

## ECG availability and minimal access test

The README's intended lead is **`SNUADC/ECG_II`**. Its example calls:

```python
vitaldb.load_case(case_id, ['SNUADC/ECG_II'], 1/500)
```

It describes the example ECG as sampled at **500 Hz**. This is documented example sampling; the native track rate was not independently checked. **Units are not documented in the local ZIP. Raw ECG is not included.** Waveforms are accessed separately through VitalDB using the matching case ID.

Documentation links annotation seconds to the beginning of that recording. Thus case/time linkage is specified, but actual sample alignment, channel presence, sampling rate and finite values were **not verified against downloaded data**.

**No raw-access test was performed.** Pre-flight stopped at the annotation qualification gap. The included example loads a case lead and supplies no start/end retrieval parameters; its later time filtering applies to annotations, not to a bounded waveform download. The VitalDB Python package is not already installed, and no package was installed for this step.

> Raw access method requires larger download; not executed during minimal-credit preflight.

This refers to the included case-lead loading method; no claim is made that every external API lacks partial access. Network requests: **0**. Waveform samples read: **0**. No case was selected for a raw test, and no large case or full archive was downloaded.

## Decision and integrity

The semantic distinction is promising, and there are enough potential independent case IDs. However, the minimum requirement of one **verified fully contained, unambiguous Noise window** in each of six cases is unmet under the local-only, no-undocumented-semantics constraint. Usable comparison candidates also require the generic flag to be resolved from severe Noise. Therefore the decision is **NO-GO** at this pre-flight, rather than permission to run frozen external evaluation.

Requalification requires official continuous Noise boundaries or a documented conversion from these rows to quality intervals, including explicit handling of mixed and malformed annotations. Preserve `subjectid` grouping. This clarification was not pursued through new datasets, network searches or waveform inspection in this step.

The ZIP's size, modification time and SHA-256 remained unchanged. **328 protected-file hashes** were checked unchanged, covering the prior protected baseline plus Step-7A.1 report/results. This preserves Step-1 runtime, Step-2 label-blind validation, Step-6, Step-7A, Step-7A.1, importer, filtering, R-peak code and frontend.

| Frozen model | Unchanged SHA-256 |
| --- | --- |
| butqdb-sqi-v2-research.json | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| challenge2017-noise-sqi-v1.json | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| challenge2011-sqi-v2-research.json | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |
| stage7a-qrs-usability-logistic-research.json | `959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb` |

Created only this report and [the compact JSON](../backend/research/results/step7a2-vitaldb-preflight.json). Models fitted: **0**; Stage-A predictions: **0**; SQIs computed: **0**; waveform decoding: **0**; threshold/calibration/feature changes: **0**; runtime/UI changes: **0**. No Stage B or deployment. **Stopped after pre-flight.**
