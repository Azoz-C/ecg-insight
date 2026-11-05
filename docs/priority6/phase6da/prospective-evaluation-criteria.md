# Prospective scientific evaluation criteria for Phase 6D-B planning

**Status:** review draft. No clinical tolerance, minimum coverage, statistical power, sample size, target use or promotion limit has been approved. Phase 6A and 6B-R criteria remain unchanged; this report makes them dataset-ready but does not relax them.

## Claim boundary

The eventual report must distinguish five levels:

1. **Software correctness:** code obeys typed inputs, source-index handling, API contracts and deterministic behavior under tests.
2. **Structural measurement safety:** a value is sourced from the correct record/lead/beat, a qualified continuous observed span, ordered original-grid endpoints and allowed support. This does not prove physiological identity.
3. **Exploratory development performance:** candidate behavior on exposed or development data; it is not an untouched estimate and cannot authorize promotion.
4. **Independent experimental measurement accuracy:** a frozen method is compared to independently qualified and custodied references under a prospective plan. This remains blocked.
5. **Clinical validation:** a separate, use-specific clinical study and governance process. Independent algorithm accuracy alone is not clinical validation or regulatory certification.

Before evaluation, clinical leadership must specify the intended target population, age/rhythm/pathology mix, acquisition setting, lead configuration (single lead or multilead input), recording duration, native sampling rate range, units, signal quality, and whether outputs are beat-level, lead-specific, or global. These are currently unresolved decisions, not assumptions Codex can approve.

## Endpoints and denominators

| Endpoint family | Prespecified outcomes | Reference eligibility and denominator |
|---|---|---|
| P, QRS and T landmarks | P onset/peak/offset; QRS onset/offset; T onset/peak/offset where explicitly annotated. Coverage, abstention, median absolute error, p95 absolute error, mean signed error and errors by record/lead/subject. | Only source-backed, same-lead, grid-mapped, adjudicated endpoints. Peaks are evaluated only if explicitly annotated by the qualified reference. Generic QRS markers cannot stand for anatomical R/Q/S. Eligible reference events, including unmatched predictions, form the coverage denominator. |
| PR | P onset to associated QRS onset. | Both endpoints explicitly qualified, same record/lead/grid, and P-to-QRS association adjudicated. Otherwise `NOT_EVALUABLE`. |
| QRS duration | QRS offset minus QRS onset. | One qualified QRS group with ordered endpoints; structural annotation semantics confirmed. |
| QT | QRS onset to explicitly associated T offset. | Same-beat T-to-QRS association adjudicated; otherwise `NOT_EVALUABLE`. |
| P duration | Onset and offset of the same P group, associated to the relevant QRS where the interval claim requires it. | Both endpoints from one qualified P group and explicit beat relationship; otherwise `NOT_EVALUABLE`. |

For every endpoint and interval report eligible references, matched predictions, available outputs, missing predictions, abstentions, parser/reference missingness, ambiguous or unsupported references, boundary exclusions, signal-validity exclusions, exceptions and coverage separately. A missing reference is not an algorithm failure; an absent wave is not an annotation omission. No `0` or interpolated value fills an unavailable result.

## Error and safety outcomes

Freeze endpoint definitions, matching and failure categories before any independent predictions are viewed. For matched evaluable outcomes, define signed timing error as predicted minus reference. Report median absolute error, empirical p95 absolute error using the frozen linear interpolation convention, mean signed error, exact counts and coverage. For intervals, compare endpoints from the same beat and lead only.

Report separately:

- False-valid outputs: numerically plausible but wrong-cycle, wrong-lead, invalid-support, unknown/interpolated-support or otherwise unsupported values identified against adjudicated references.
- Abstention rate and reasons, including candidate ambiguity, missing endpoint, invalid signal, boundary truncation, incomplete context and exception.
- Per-subject, record and lead distributions; sampling-rate, morphology, quality and relevant clinical subgroups fixed before scoring.
- Runtime, failures and process peak memory with hardware/OS/Python/library versions, input duration, lead count, fs, cold/warm conditions and repeated runs. Python `tracemalloc` is not process RSS.
- Paired baseline/candidate comparisons on identical subjects, leads, signals, production R peaks and references; each method's own available cases plus common-qualified sensitivity results. Coverage losses and unfavorable subgroup/tail changes remain visible.

No normal physiological PR/QRS/QT reference range may be repurposed as an algorithm error tolerance. No numerical clinical threshold is supplied in this phase.

## Statistical plan

Retain the Phase 6A subject-cluster bootstrap as the default starting point: **10,000 replicates**, seed **`20261104`**, recorded pseudorandom generator/implementation, 95% percentile confidence intervals and the documented linear-interpolated empirical p95. Sample subjects with replacement, retaining all records, leads, beats, reference eligibility, missingness and paired outcomes within the sampled subject. Duplicate subject selections remain separate replicate clusters. Do not bootstrap beats or leads as independent observations.

For each CI report contributing subject and event counts, undefined replicate count/frequency, convergence/estimability limitations and record-level distributions. For method differences, use paired subject-level resampling. Report both method-specific available-case results and common-qualified results; the common subset does not remove informative abstention. Keep the historical bootstrap seed and method unless a prospective statistical amendment is justified, reviewed and frozen before outcomes. Do not treat the seed as a power calculation.

Before independent access, a statistician must specify target subject count, expected event counts, within-subject correlation, rare endpoint prevalence, reference disagreement, missingness and subgroup sizes; then justify sample size against prespecified CI precision or power for every primary endpoint, with simulation or a defensible analytic method. There is no approved sample size or precision target today. A fixed record allocation, including LUDB's former 160/40, is not evidence of adequate independent power.

Clinical/statistical reviewers must prospectively select primary endpoints and define all-pass versus hierarchical success rules, CI decision bounds, multiplicity handling, subgroup minimums, acceptable coverage/abstention, false-valid risk and permitted degradation. If these cannot be justified, report the study descriptively or `NOT_EVALUABLE`; do not invent a threshold or choose after seeing test errors. Preserve failures and outliers in the final report.

## Approval register

| Decision/evidence | Required independent role | Current state |
|---|---|---|
| Intended use, target population, endpoint meaning, clinical error/coverage thresholds, severe-failure handling | Qualified ECG clinical lead and relevant clinical governance | Not defined/approved. |
| Annotation semantics, reader qualifications, same-beat P/T rules and adjudication disagreements | Two independent ECG experts where feasible; third/consensus reviewer; clinical lead signs final protocol | Procedure prepared; no reviews performed. |
| Dataset record/subject counts, repeat recordings, cross-dataset overlap and original source mapping | Dataset creators/authorized source custodian | Unknown; author inquiry prepared. |
| Dataset rights, annotations, derivatives and aggregate publication | Rights holder and qualified legal/data-rights reviewer | Metadata identified; permission not approved. |
| Sealed storage, developer denial, immutable manifest, backups, logs and restricted runner | Independent custodian and security verifier | Custody absent. |
| Subject-cluster method, primary metrics, CI precision/power, multiplicity and subgroup analysis | Independent biostatistician | Framework prepared; sample-size and decision thresholds open. |
| Freeze identities, manifest, configuration and evaluator | Custodian plus independent verifier | Not frozen for ISP; no acquisition. |

## Failure and promotion rules

Classify each gate separately as pass, fail, blocked/not evaluable, or descriptive only. Software test success cannot convert a failed or not-evaluable scientific gate into a pass. If an algorithm/reference/custody/protocol change is made after sealed outcomes, preserve the original run and retire that test cohort from future untouched evaluation. Candidate promotion remains `NOT_AUTHORIZED`; an independent research comparison, even if successful, is not clinical validation.
