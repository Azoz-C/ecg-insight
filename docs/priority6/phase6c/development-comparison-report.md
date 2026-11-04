# Phase 6C exploratory development comparison

**Scope: exposed LUDB development only; not independent validation or clinical accuracy.** The frozen [protocol](development-evaluation-protocol.md) and [configuration/source freeze](development-freeze.json) were created before the run. The machine-readable [aggregate result](development-results.json) is new and non-overwriting; its SHA-256 is `fdfd1ad09fbbbdd245cf45bb8a30be9de51ed872930093bf2c44d6e3727703cb`. The freeze SHA-256 is `2fdd80e05d9c36a976afaa9fcd278186eb184423fc3a1719f648caa70d463823`. No reserved record, QTDB record or replacement dataset was used. The 8-record sample is not representative, and no bootstrap interval, significance test, clinical threshold or promotion is inferred.

## Cohort and reference limits

The first eight allowlisted LUDB 1.0.1 development records in the preserved manifest were processed on lead I, each 10 seconds at 500 Hz. The unchanged production pipeline returned 85 qualified detected R beats. The Phase 6B parser yielded 72 explicit same-lead, observed-support QRS triples; all 72 had an unambiguous one-to-one inclusive R-in-QRS match. Thirteen detected R peaks were unmatched; zero parser rejections, ambiguous matches or recorded processing failures occurred. The 13 unmatched detections are not automatically false positives. The QRS labels are **structurally interpretable but not independently expert-qualified for this association/evaluation**; the generic `N` marker is not treated as an anatomical R/Q/S peak. These numbers must not be presented as untouched or independent accuracy evidence.

The comparator was `dwt_cwt_onset`, and both candidates consumed the same qualified R input and original-grid filtered signal. `rr_midpoint_guard_v1` is A; `qrs_disagreement_guard_v1` is B. No P/T same-beat reference was inferred. P/Q/S/T landmark and PR/QT/P-wave duration reference-error comparisons are **NOT_EVALUABLE**. P/T prediction presence below is not a reference accuracy or proof of physiological identity.

## QRS outcomes

All 72 eligible references were matched. Each cell is `qualified/72 (coverage); median / p95 absolute error; mean signed error`, in milliseconds. Errors are conditional on qualified predictions and use the specified linear p95 interpolation; negative signed error is early/short. Method-specific unavailable fractions are the complement of coverage here because every reference was matched.

| Outcome | Baseline | A: midpoint guard | B: onset disagreement guard |
|---|---|---|---|
| QRS onset | 71/72 (98.61%); 4 / 29; −9.63 | 71/72 (98.61%); 4 / 29; −9.63 | 57/72 (79.17%); 4 / 36.8; −8.56 |
| QRS offset | 71/72 (98.61%); 8 / 59; −8.48 | 71/72 (98.61%); 8 / 59; −8.48 | 71/72 (98.61%); 8 / 59; −8.48 |
| QRS duration | 71/72 (98.61%); 14 / 58; +1.15 | 71/72 (98.61%); 14 / 58; +1.15 | 57/72 (79.17%); 12 / 58.8; −0.18 |

For QRS onset and duration, B removed **14** of the baseline's 71 qualified cases, gained none, and had **20.83%** matched-beat abstention versus baseline's **1.39%**. Its incremental abstention was **14/71 = 19.72%** of baseline-available cases. On the **57 common cases**, baseline and B are identical because B never relocates a point: onset 4 / 36.8 ms median/p95; duration 12 / 58.8 ms. B's lower own-case duration median therefore reflects selection, not a measured localization improvement; its own-case onset p95 is worse than baseline's 29 ms. A's QRS outcomes were identical to baseline on all 71 common cases and gained or lost none. All methods had identical offset outputs in the sample. Per-record summary distributions and common-subset counts are in the aggregate JSON; they do not expose record identities or annotation positions.

## P/T availability, abstention and safety

Among the **72 matched detected beats**, baseline versus A prediction availability was: P onset/peak/offset and P duration **67 versus 63**, PR **67 versus 63**, T onset/peak/offset and QT **71 versus 62**. These are presence counts only; they do not establish P/T association correctness or reference coverage. B is deliberately QRS-only and withholds all those P/T and interval predictions: **0/72** available. It also masks Q/S points. This is an explicit coverage cost, not a benefit claim.

Across all 85 detected beats, A's audit emitted 12 `candidate_reused_across_waves`, 18 `neighboring_qualified_r_unavailable`, three `p_outside_rr_midpoint_ownership`, 18 `t_outside_rr_midpoint_ownership`, and 23 `guarded_endpoint_unavailable` entries. These are **audit-entry counts**, often multiple fields for one beat; they are not confirmed wrong-cycle beats. B emitted 15 `dwt_hybrid_onset_disagreement`, 10 `onset_candidate_unavailable` and 85 QRS-only P/T-suppression audit entries across all 85 beats. The matched-reference coverage accounting above is a different denominator. No invalid-signal or cross-span event was found in this small observed-support cohort; absence of recorded events is not proof of zero risk.

Synthetic tests exercise invalid provenance, excluded/interpolated spans, duplicate waveform samples, boundary conditions, extra R peaks, missing endpoints, sample-time mapping, inconsistent and nonfinite measurements, and 250/360/500 Hz grids. The midpoint-guard suite also contains a **counterexample** in which a missed R leaves a wrong-cycle T/QT inside the retained midpoint window. Thus A prevents only the detectable conflicts it checks; it cannot certify a cardiac-cycle association. The guards do not replace peaks, resample signals, cross excluded spans or change production routing.

## Runtime and environment

On the single instrumented run, shared preprocessing totaled **31.65 s**, baseline delineation **8.64 s**, the extra DWT comparator for B **8.86 s**, A postprocessing **0.38 s** and B postprocessing **0.43 s** over eight 5,000-sample recordings and 85 detected beats. Total wall time was **66.22 s**, and Python `tracemalloc` peak was **62,354,345 bytes** (about 59.5 MiB); this excludes native allocations and process peak RSS. Timing was instrumented, includes other overhead, and is not a production-scale latency benchmark. B requires the additional DWT run; no throughput or statistical performance claim is justified.

The isolated worktree lacks the two ignored research-only quality-model JSON artifacts, and the unchanged quality subsystem logged missing-model warnings during the run. The model-state fallback did not produce a recorded processing exception; no model was promoted or copied. Their absence was observed during execution rather than asserted by the pre-run freeze, so exact quality-subsystem environment state is an additional reproducibility limitation. The compared delineation methods shared the same analysis and qualified R/filtered signal within each record. No external AI request occurred.

## Candidate dispositions

- **A — RETAIN_FOR_FURTHER_RESEARCH:** synthetic tests demonstrate conservative, auditable rejection of specified structural conflicts. P/T correctness and any net clinical or scientific benefit are unmeasured; it also reduces available predictions and cannot detect every missed-R wrong-cycle case.
- **B — REVISE:** it shows no localization gain on common cases, lowers QRS onset/duration coverage by 14/72 absolute eligible references and has a worse observed onset p95 in this tiny exposed sample. Research review may investigate alternative evidence or abstention policies using development data only; no tuning against this run is represented as a qualified result.
- **C — NOT_EVALUABLE:** a morphology-aware P/T localizer or T-latency sign change was not implemented or independently reference-qualified. The upstream sign question remains a hypothesis, not a Phase 6C measured finding.
- **D — RETAIN_FOR_FURTHER_RESEARCH** as the interpretable abstention and audit mechanism embedded in A/B; this is an engineering contract, not a calibrated confidence score.

Neither candidate replaces `dwt_cwt_onset`. Any subsequent modified candidate needs its own preserved development configuration and evaluation; an independent assessment remains blocked until suitable references, provenance, independent custody and prospective expert-approved criteria are in place.
