# Step 7A.2c — LTSTDB local preflight

NO-GO — LTSTDB does not satisfy the required external replication criteria

Qualification is blocked by the absent official documentation, unverified subject independence and usable-control semantics, and two missing record files. This is a decision about the supplied local fileset; it does not establish that a complete, documented LTSTDB selection is unsuitable. No external evaluation was run.

## Local files

Present: **26/28 record files** (7 headers, 7 STA, 6 ATR, 6 DAT). Missing: **s20601.atr; s20621.dat; lt03.pdf**. Unexpected: two zero-byte files, `Unconfirmed 17576.crdownload` and `Unconfirmed 819499.crdownload`. None was changed.

## Official semantics and subject independence

`lt03.pdf` is absent. The exact official definition of unreadable, its causes, its relationship to severe noise/artifact and rejected or unusable QRS, and official readable/noisy/unreadable state semantics **cannot be verified locally**. No remembered or internet definition substitutes for the requested source.

Observed annotation strings are `(urd0`, `urd0)`, `(urd1`, `urd1)`, `(urd2`, `urd2)`; every observed suffix agrees with the WFDB `chan` field and is within the header channel range. This is strong structural evidence of channel association, but the official scope and endpoint semantics remain unverified. All these markers use WFDB symbol `s`.

No supplied header documents the record-name patient-grouping convention or provides an explicit subject key. Subject key and patient identity for **each of the seven records are unresolved**; independent selected subjects and independent positive subjects are **unknown**, not seven and not an observed zero. The >=6-subject requirement is unverified. Per-subject interval/window counts and min/median/max are consequently unavailable.

All selected record IDs are distinct. Same-person repeated recordings and derivative relationships between selected records cannot be ruled out authoritatively. The `s20291.hea` comment explicitly identifies European ST-T record `e0104` as an excerpt of that recording; e0104 is not among the seven selected IDs. No unrelated dataset was inspected.

Header comments acknowledge unreadable periods in s20561, s20571 and s20621; s20601 mentions severe noise and s30801 describes lead 0 as very noisy. These comments do not define annotation states. Even the broad “Clean record” comment in s20291 cannot establish time-resolved usable controls, since that record contains URD markers.

## Acquisition metadata

All seven headers parse with installed WFDB 4.3.1. All use **250 Hz**, **format 212**, **mV**, **gain 200 ADC units/mV**, **baseline 0**, and **12-bit ADC resolution** on every channel. No resampling or DAT payload reads occurred. Channel numbers below are zero-based.

| Record | Channels / ordered leads | Samples | Duration (seconds; hours) |
|---|---|---:|---:|
| s20291 | 2: MLIII, V4 | 20,712,999 | 82851.996; 23.014 |
| s20561 | 2: V4, MLIII | 21,255,000 | 85020.000; 23.617 |
| s20571 | 2: V5, MLIII | 19,020,000 | 76080.000; 21.133 |
| s20601 | 2: V4, MLIII | 21,300,000 | 85200.000; 23.667 |
| s20621 | 2: V4, MLIII | 21,075,000 | 84300.000; 23.417 |
| s30761 | 3: E-S, A-S, A-I | 20,467,250 | 81869.000; 22.741 |
| s30801 | 3: E-S, A-S, A-I | 21,455,246 | 85820.984; 23.839 |

## Annotation geometry — provisional, not qualified positives

All seven STA files parse. A syntactic scan pairs an observed `(urdN` with the next `urdN)` on the same channel, preserves all exact sample boundaries, and checks ordering and record bounds. **No malformed/unpaired URD markers, suffix/channel mismatches or invalid bounds were found.** No boundaries were invented and no intervals were merged. Exact pairs, elapsed seconds and raw URD events are retained in the companion JSON. This is structural validation, not an authoritative interpretation of the missing manual.

For descriptive geometry only, assume `[start,end)` and use 2,500-sample recording-origin windows `[2500k,2500(k+1))`. A full window must fit inside one pair on its channel. A boundary-straddling window has a marker strictly inside it; grid-coincident boundaries do not straddle. No partial recording-tail window is included. Counts are conditional on this convention, and do not authorize labels or an evaluation. Other conflicting/mixed quality-state counts remain unknown without the official state semantics.

| Record | Channel: lead | Marker pairs | Paired seconds | Provisional full 10-s windows | Boundary-straddling windows |
|---|---|---:|---:|---:|---:|
| s20291 | 0: MLIII | 1 | 118.000 | 11 | 2 |
| s20291 | 1: V4 | 1 | 118.000 | 11 | 2 |
| s20561 | 0: V4 | 2 | 13760.000 | 1374 | 4 |
| s20561 | 1: MLIII | 2 | 13760.000 | 1374 | 4 |
| s20571 | 0: V5 | 2 | 25258.000 | 2524 | 4 |
| s20571 | 1: MLIII | 2 | 25258.000 | 2524 | 4 |
| s20601 | 0: V4 | 1 | 600.000 | 59 | 2 |
| s20601 | 1: MLIII | 2 | 862.000 | 85 | 3 |
| s20621 | 0: V4 | 7 | 2408.000 | 236 | 10 |
| s20621 | 1: MLIII | 7 | 2656.000 | 260 | 11 |
| s30761 | 0: E-S | 4 | 2658.000 | 261 | 7 |
| s30761 | 1: A-S | 4 | 2658.000 | 261 | 7 |
| s30761 | 2: A-I | 4 | 2658.000 | 261 | 7 |
| s30801 | 0: E-S | 17 | 21208.000 | 2102 | 34 |
| s30801 | 1: A-S | 2 | 1634.000 | 162 | 4 |
| s30801 | 2: A-I | 2 | 1646.000 | 162 | 4 |

Bookkeeping totals: **60 channel-specific pairs**, **11,667 provisional channel-windows**, **109 boundary-straddling channel-windows**. Simultaneous channels count separately; they are not independent subjects or pooled model inputs. All seven record IDs have provisional windows, including s20621 whose waveform file is missing. This does not establish seven evaluable positive subjects.

| Record (not verified subject) | Sum of provisional windows across channels | Defensible usable controls |
|---|---:|---|
| s20291 | 22 | Not established; count unknown |
| s20561 | 2748 | Not established; count unknown |
| s20571 | 5048 | Not established; count unknown |
| s20601 | 144 | Not established; count unknown |
| s20621 | 496 | Not established; count unknown |
| s30761 | 783 | Not established; count unknown |
| s30801 | 2426 | Not established; count unknown |

Record-level descriptive min/median/max: **22 / 783 / 5048**. These are not subject statistics. Authoritative unreadable intervals, positive windows, positive-subject counts and usable-control-subject counts remain unqualified/unknown.

## Usable comparisons and provisional mapping

No readable/usable state can be certified from the available source. Unannotated or non-URD time was not treated as clean; no controls were selected, and no approximate eligible-control count is defensible for any record or subject. Boundary-straddling windows remain separate and receive no binary label.

Only if documentation later supports it: authoritative unreadable intervals may supply the primary **external severe-unreadability proxy**; authoritatively readable/usable intervals may supply same-subject, same-channel controls; transition/mixed intervals would be excluded. This is not literal BUT-QDB C3 or direct C3 validation. The mapping is not approved by this preflight.

## ATR reference availability

Six available ATR files parse. Their observed symbols are beat-type WFDB symbols; counts below describe encoded annotations, not verified human adjudication. WFDB reports 250 Hz, sample indices are monotonic and all fall within their matching header bounds. This supports structural timebase compatibility; human/reference provenance cannot be confirmed without the documentation. s20601.atr is absent. ATR annotations were not used to define URD intervals or to require absence of beats inside them.

| Record | Encoded beat-symbol annotations | Sample range |
|---|---:|---|
| s20291 | 76,587 | 254–20712894 |
| s20561 | 100,816 | 112–21254696 |
| s20571 | 88,968 | 162–19019870 |
| s20601 | Missing | Unavailable |
| s20621 | 112,369 | 63–21074863 |
| s30761 | 117,044 | 154–20467140 |
| s30801 | 94,373 | 210–21455132 |

## Decision gates and frozen protection

Failed/unverified gates: official unreadability definition; authoritative endpoint/channel interpretation; authoritative subject grouping; >=6 independent positive subjects; usable comparisons for most positive subjects. Structural STA pairing and header timebases pass; model-independent inspection passes. Missing DAT/ATR files additionally prevent a complete supplied fileset. Obtaining the missing local documentation and files, then resolving those gates, is required before qualification can be reconsidered.

Confirmed: **0 inference, 0 SQIs, 0 training, 0 recalibration, 0 threshold changes (0.5 untouched), 0 Stage-0/Stage-B/runtime/UI/importer/filter/R-peak changes, 0 waveform decoding and 0 downloads**. No model-dependent selection occurred. Only these two preflight artifacts were created; older research artifacts and downloaded files were not modified.

All four model files were read only as bytes for SHA-256 integrity checks and match their frozen hashes:

| Frozen model | Unchanged SHA-256 |
|---|---|
| stage7a-qrs-usability-logistic-research.json | `959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb` |
| butqdb-sqi-v2-research.json | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| challenge2017-noise-sqi-v1.json | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| challenge2011-sqi-v2-research.json | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

Stop after preflight. The Step-7A external evaluation was not run.
