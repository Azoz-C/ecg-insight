# Development comparison v2

The preregistered run used the first 12 manifest-ordered records from the existing LUDB development allowlist, each on leads I, II and V1: **36 record-leads, 5,000 samples each, 500 Hz**. The v2 freeze was created before record loading and pins the exact record selection, source/test/protocol hashes, dependencies, manifests, NeuroKit source, processing configuration and optional research-model absence. The existing v1 freeze and output were not changed. This is exposed exploratory development data; records are not independently held out and leads/beats within a record are correlated.

There were **390 detected beats**, **330 complete structurally interpretable QRS references**, **327 degree-one R matches**, three unmatched references, 63 unmatched detected beats, zero ambiguous references, zero parser rejections, and all 36 record-leads processed. No source, baseline or optional-candidate processing failure was recorded. QRS reference semantics remain provisional; the generic LUDB marker is not expert-adjudicated anatomical R. P/T same-beat references were not constructed.

## QRS comparison

Errors below are milliseconds. Coverage denominator is all 330 eligible references, including unmatched references. Median/p95 are absolute errors; signed mean is the mean prediction-minus-reference error. `Better/worse` compares absolute errors on the 321 common-qualified cases; equal cases are omitted from those counts. No inferential test or clinical threshold was applied.

| Endpoint | Baseline coverage | Full-beat v2 coverage | Baseline median / p95 / signed mean | Full-beat v2 median / p95 / signed mean | Common better / worse / equal |
|---|---:|---:|---:|---:|---:|
| QRS onset | 322/330 (97.58%) | 321/330 (97.27%) | 10 / 45.9 / +2.27 | 10 / 38 / +2.34 | 90 / 87 / 144 |
| QRS offset | 321/330 (97.27%) | 321/330 (97.27%) | 10 / 54 / −11.34 | 8 / 46 / −9.21 | 121 / 47 / 153 |
| QRS duration | 321/330 (97.27%) | 321/330 (97.27%) | 22 / 58 / −13.62 | 20 / 52 / −11.55 | 117 / 64 / 140 |

The candidate's onset median is unchanged while the p95 falls 7.9 ms; offset median falls 2 ms and p95 8 ms; duration median falls 2 ms and p95 6 ms. These aggregate changes hide subgroup differences. On lead I, duration median worsened from 12 to 16 ms and onset p95 from 30 to 32.8 ms. Lead II onset median worsened 8 to 10 ms, with p95 improving 54 to 48 ms. Lead V1 showed the largest change: onset median/p95 22/36 to 12/32 ms, offset 16/54 to 8/53.4 ms, and duration 38/61.4 to 26/49.4 ms. Full per-lead and common-subset statistics are in [development-results-v2.json](development-results-v2.json).

On the 390 detected beats, 345 had baseline QRS pairs available to evaluate; 45 were unavailable after the existing source/beat guard. The refined pair was accepted on **201** beats. Onset moved in 201 (81 earlier, 120 later), with maximum absolute shift 38 ms; offset moved in 187 (57 earlier, 130 later), maximum 38 ms. The remaining proposals were retained for ambiguous slope (1), search limit (30), order/span conflict (1), P-offset conflict (3), Q-peak conflict (95) or S-peak conflict (14). Conflicts retain the guarded baseline; they do not create candidate-only estimates. The guard's dependency on available P/Q/S/T coordinates and prior R detections cannot prove physiological identity.

By lead, QRS duration median/p95 absolute error was: I **12/58 → 16/58 ms**; II **12/57.4 → 12/47.4 ms**; V1 **38/61.4 → 26/49.4 ms**. This supports **RETAIN_FOR_FURTHER_RESEARCH**, not promotion: the bounded structural QRS comparison shows a modest aggregate reduction in conditional error and a clear lead-I duration regression. Broader, independently adjudicated development evidence and improved evaluation isolation remain needed.

## P/T candidates and association diagnostic

Baseline peak availability across 390 detected beats was **336 P / 329 T**. P/T v1 availability was **311 P / 299 T**; close-competition v2 availability was also **311 / 299**. Thus v2 did not recover coverage and does not improve accuracy claims. v1 relocated **265 P** and **261 T** peaks. v2 relocated **258 P** and **243 T**, retaining the baseline for seven close competing P extrema and 20 close competing T extrema, plus four T cases with the v1 wider competing-extrema rule. The change reduces relocations by **7 P / 18 T** while preserving availability. v1/v2 shift distributions and detailed guard reasons are machine-readable in the aggregate result.

Neither P/T candidate has a qualified same-wave reference in this sample. P/T onset, peak, offset, PR, QT and P-duration timing errors remain **NOT_EVALUABLE**. LUDB wave groups cannot be treated as the nearest beat's truth. The separate signal-slope diagnostic reported 13 suspicious, 316 without high-slope activity and 61 unavailable contexts (390 beats total); these are flags, not adjudicated missed or extra beats. Synthetic evidence documents both false flags and missed low-slope cases.

## Runtime and limitations

The run took **217.65 s wall time**: preprocessing 145.64 s, baseline delineation 36.78 s, full-beat QRS stage 2.74 s, P/T v1 3.14 s, P/T v2 3.34 s and association diagnostic 0.43 s. Python `tracemalloc` peak was **65,159,271 bytes**; it does not measure native memory or process RSS. Platform and exact source/result identities are recorded in the freeze and verification report. Missing optional research-only quality models generated repeated warnings and fallback; their absence was pinned in the freeze. This small run is not a production capacity benchmark.

The v2 evaluator preserved all baseline/reference denominators and no optional-stage failures occurred. Clinician-adjudicated P/T-to-beat identity is still unavailable. LUDB remains exposed by upstream algorithm development and cannot serve as an untouched test cohort. These descriptive data cannot establish a clinically accurate algorithm or satisfy independent evaluation gates.
