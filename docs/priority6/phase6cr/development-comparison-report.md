# Development comparison v1

This fixed analysis used the first 12 manifest-ordered allowlisted LUDB 1.0.1 development records, leads I, II and V1 (36 record-leads), 10 seconds each at 500 Hz. The [freeze](development-freeze-v1.json) was created before the run. All 36 inputs were processed, with **390 detected beats**, **330 structurally eligible QRS groups**, **327 matched**, three unmatched references, 63 unmatched detected beats, no ambiguous reference matches, no rejected parser groups and no source or processing failures recorded. QRS references are lead-specific structural interpretations, not independently expert-qualified for this pipeline. These recordings and subjects are exposed development data; the three leads of each record are correlated.

## QRS: all eligible reference groups

Errors are in milliseconds; p95 uses linear interpolation. Baseline and candidate columns are each method's available cases. Common-case values differ only for onset because one baseline onset was available without both endpoints needed by the candidate. The candidate did not gain an available case.

| Endpoint | Baseline coverage | Candidate coverage | Baseline median / p95 / signed mean | Candidate median / p95 / signed mean | Common worse / better |
|---|---:|---:|---:|---:|---:|
| Onset | 322/330 (97.58%) | 321/330 (97.27%) | 10 / 45.9 / +2.27 | 16 / 42 / +9.79 | 182 / 97 of 321 |
| Offset | 321/330 (97.27%) | 321/330 (97.27%) | 10 / 54 / −11.34 | 8 / 32 / −9.43 | 98 / 166 of 321 |
| QRS duration | 321/330 (97.27%) | 321/330 (97.27%) | 22 / 58 / −13.62 | 24 / 52 / −19.23 | 147 / 135 of 321 |

For onset on the common 321 cases the baseline median/p95/signed mean was 10/46/+2.28 ms versus 16/42/+9.79 ms for the candidate. The candidate is not uniformly better: lead I onset p95 worsened from 30 to 56.6 ms and duration median from 12 to 24 ms. Lead II onset median worsened from 8 to 18 ms on the common cases. Lead V1 offset median/p95 improved from 16/54 to 6/22 ms and duration median from 38 to 26 ms, while V1 onset still worsened on 53 of 107 common cases. These observations are descriptive and conditional, not statistical or clinical conclusions. Complete by-lead and own/common metrics are in [aggregate results](development-results-v1.json).

Across all 390 detected beats, 345 had both baseline QRS boundaries available for candidate processing. Of these, 313 pairs were accepted by the slope criterion; 32 fell back (30 search-limit, one ambiguous slope/noise, one order/span conflict). Forty-five lacked a required baseline endpoint and were unavailable as a QRS candidate. Onset shifts among 345 candidate pairs were negative/zero/positive **87/32/226**, median **+10 ms**, maximum absolute **40 ms**. Offset shifts were **115/52/178**, median **+2 ms**, maximum absolute **40 ms**. A shift is not itself an improvement; 40 ms is the predeclared search limit, not an error tolerance.

## P/T and association

Among all 390 detected beats, baseline P-peak availability was **336**, guarded candidate availability **311**; T-peak availability was **329** versus **299**. V1 relocated **265 P peaks** and **261 T peaks**, with median signed shifts **+2 ms** and **+4 ms**, maximum absolute shifts **44 ms** and **46 ms** respectively. It left 46 P and 34 T peaks unchanged; four T waves retained their guarded baseline due to competing extrema; 79 P and 91 T outputs were unavailable after guarding. These counts are decisions, not adjudicated correctness or reference coverage. Lead-specific available counts and shift distributions are in the JSON. P/T peak/boundary, PR, QT and P-duration errors remain **NOT_EVALUABLE** because wave identity and same-beat reference are unverified. A separately versioned v2 fixes the synthetic close-peak counterexample but was not included in this frozen development run.

The separate association diagnostic marked **13** contexts suspicious for relatively high slope, **316** without such activity, and **61** unavailable due to missing or invalid indices. These are 390 engineering decisions, not confirmed missed beats or false-valid rates. Synthetic tests show both detected and missed examples and potential false flags.

## Failure accounting and limitations

No source or outer processing exception was recorded in this run. A review found the v1 evaluator's broad outer exception could mask a successful baseline if a later diagnostic or aggregation exception occurred; although the recorded zero failures avoid that specific issue here, a later evaluator must isolate failures. The aggregate P/T output does not distinguish every underlying guard rejection reason. The quality subsystem logged nonfatal missing optional research-model warnings in this isolated checkout. No model was promoted. Outcomes do not establish generalization to other sampling rates, independent subjects, an independently sealed cohort, or clinical use.
