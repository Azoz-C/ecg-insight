# Priority #2R — Remediation Development Cycle 2

**Classification: ROOT CAUSES IMPROVED, BUT NO DEFENSIBLE REMEDIATION CANDIDATE YET**

This was a research-only development cycle. It generated no new deployable candidate, did not reopen the Phase 3 lock gate, and did not perform Phase 4. All MIT-BIH, NSTDB, gap-derived, and engineering cases remained exposed development data. No new annotated database was accessed.

## Frozen input integrity

Cycle 2 began from HEAD `a35f2f7ed102bf5d90efcbab28d18cbc5d98b3db` and a 25,529-file input hash manifest. The frozen Phase 3 decision remains **LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT**. The Phase 3 report SHA-256 is `ebca93c4d98ad69a246ca69274910b33218af7b26a276d7495c435d74d1bfb0e`; its 780-artifact inventory SHA-256 is `dbcb97bd2e799c4ec96dc1887a1f2ed0ac8e5e3c0281188f15fd0ec298577aa5`. Both are checked again by the final verifier.

The start manifest carries forward the frozen evaluator hash (`dffac7203c696a9875e0b48753b9d37925b4136282e147b0b0cc2d77b5c21e49`), Priority #2R candidate source/configuration hashes, production/default detector and filter sources, Priority #1 validity and qualified-measurement sources, frontend sources, and dataset manifests. The run rehashes every entry and compares the Phase 3 inventory byte-for-byte by path and SHA-256. C01 and C02 source/configuration identities remain frozen. No production, API, frontend, validity, quality, evaluator, or dataset-role changes were made in this cycle.

The experiment plan was sealed before the threshold counterfactuals and candidate outcomes. The separate post-discovery oracle plan was sealed before its isolated admission diagnostic. The plans, seals, full manifest, and final verification are linked in the artifact inventory.

## Threshold failure decomposition

The frozen baseline contains 9,326 full-record false negatives; 8,920 were attributed to `below_threshold`. The decomposition used each saved baseline reference/candidate trace and exact energy/QRS arrays, retaining per-reference block identity, assignment/support coordinates, energy opportunity, local maximum, block median, p98, dynamic range, threshold, spacing, margin, and downstream fate. All 8,920 misses had a separated local detector-energy maximum in the existing neighborhood. Thus the baseline label describes threshold rejection of an existing measured opportunity; it does not imply that the opportunity is an anatomical QRS. No medical subclasses or arbitrary numeric bins were introduced.

The actual frozen rule remains `median + 0.25 × (p98 − median)`. Among the 8,920 missed opportunities, the candidate-energy/threshold ratio had p10 **0.117**, median **0.655**, p90 **0.937**, and maximum **0.99993**. The 209,662 matched-reference comparators had corresponding ratios **2.221**, **3.594**, and **4.285** at p10/median/p90. Missed candidate energy median was **0.0002911** versus **0.0035966** for matched references. Their threshold medians were **0.0007295** and **0.0010664**, respectively. These pooled quantities point to substantially weaker candidate energy as a broad correlate; they do not support a blanket claim that missed blocks have higher thresholds. The retained block-level table lets reviewers inspect median and p98 separately rather than attributing the result to the 0.25 coefficient.

An explicitly nondeployable, reference-informed oracle admitted each missed reference opportunity separately while holding all other detections fixed. Downstream outcomes were append 8,889, competition rejection 27, replacement of the previous candidate 1, and endpoint rejection 3. A local peak fell within the frozen 150 ms comparator for 8,669 isolated cases. This is not a candidate sensitivity or F1: it does not measure joint false positives or interactions among admissions, and no threshold coefficient was fitted.

Detailed evidence: [threshold decomposition](threshold-decomposition.json), [8,920 reference rows](../../../backend/research/results/priority2r/cycle2/below-threshold-reference-analysis.csv.gz), [matched and missed pooled summaries](threshold-pooled-comparator-summary.csv), [block analysis](threshold-block-analysis.csv), [stationarity measurements](threshold-stationarity.csv), and [threshold ratio figure](threshold-energy-ratios.png).

## Record 104 / channel 0

The sentinel has 2,229 eligible references, 1,230 matched beats, 2 false positives, and 999 false negatives; 998 misses were below threshold. Of those, 863 were `/`, 133 were `f`, and one each were `Q` and `V`.

For `/` misses, the candidate/threshold ratio median was **0.829** (p10 0.648, p90 0.957), with block p98 median **0.004139** and threshold median **0.001043**. Matched `/` references had candidate-energy median **0.000916**, threshold median **0.000762**, and ratio median **1.196**. For `f` misses, the ratio median was **0.760**; matched `f` candidate energy median was **0.004477** and ratio median **4.313**. Missed `/` and `f` groups had similar low block median terms (about 1.1e-5) but their p98 terms were about 0.00414–0.00415. This supports a mixed detector-mechanics account: weak local opportunity energy is clear, and the upper-tail/support composition contributes to the threshold in these strata. It does not establish an anatomical explanation or justify a record- or symbol-specific rule.

The one-at-a-time diagnostic admitted all 998 opportunities in isolation, but shares the same interaction and false-positive limitations described above. See [record 104 analysis](record104-threshold-analysis.json) and [component figure](record104-threshold-components.png).

## Clipped support near gaps

The audit recomputed exact energy statistics for all 1,810 affected global blocks from the frozen MIT-BIH baseline arrays and the saved Phase 3 C01 same-span traces. Of these, 154,286 of 156,096 blocks were un-clipped; the 1,810 rows quantify the clipped cases. Retained support fraction had p10 **0.305**, median **0.627**, and p90 **0.927** (range 0.00486–0.99809); samples removed had median 2,151. Absolute threshold difference versus a hidden full-record support oracle had median **2.68e-5**, p90 **2.48e-4**, and maximum **0.00446**. The corresponding p98 difference median was 0.000105 and maximum 0.01283.

The hidden full-record values are explanatory diagnostics only. They cannot be used across real gaps, and this audit changed no span policy, support rule, or cutoff. These quantities establish that clipping can alter the distributional support, not that borrowing the missing context is valid or that a numeric minimum support is justified. See [clipped support rows](clipped-support-statistics.csv), [summary](clipped-support-statistics-summary.json), and [figure](clipped-support-changes.png).

## Immediate boundary failure

The same fixed set of 200 reference/case pairs within 250 ms of a newly created observed-span endpoint was attributed by its first blocking detector stage. Baseline detection matched **0/200**; uninterrupted full-record processing matched **190/200**. The mutually exclusive stage counts were:

- 163 refined opportunities rejected by the endpoint rule;
- 19 cases where the detector opportunity path changed under a hidden full-context feature oracle (the oracle matched **0** final references);
- 17 observed-span opportunities blocked at threshold;
- 1 candidate-separation suppression.

Historical Phase 2 `endpoint_off` matched 163/200 and added 5 false positives. It remains a noncandidate control: removing the endpoint rule does not repair feature context and does not support promoting endpoint-off behavior. These are paired engineering perturbations; references may recur across gap descendants, so counts are not independent subjects. See [failure attribution](boundary-failure-attribution.csv), [summary](boundary-failure-summary.json), [boundary stage figure](immediate-boundary-stages.png), and [context figure](boundary-context-response.png).

## Same-side context response

The predeclared context experiment selected one outcome-blind reference in each of 330 eligible record/channel/symbol strata and ran all 36 ordered pairs from pre/post context lengths of 28, 90, 180, 360, 720, and 2,880 samples. It retained original coordinates, processed only same-side raw samples from the original window, passed no labels to filtering/detection, and did not resample, bridge gaps, or borrow opposite-side context. All 330 strata were numerically filter-processable at every context pair; that is not a claim of sufficient detector context.

Symmetric contexts matched 0/330 at 28/28, 143/330 at 90/90, 315/330 at 180/180, 300/330 at 360/360, 298/330 at 720/720, and 296/330 at 2,880/2,880. Window false-positive counts also rose at the larger symmetric contexts (2, 11, 20, and 69 for 180, 360, 720, and 2,880, respectively); these are repeated-window counts, not independent false-positive rates. The response is not monotonic, and the short-context outcomes reflect detector endpoint behavior as well as feature/threshold changes. This grid supports neither a universal minimum context nor a production cutoff.

## Ablations and candidate decision

The isolated threshold admission, clipped-support comparison, historical endpoint-off control, and same-side context surface are all retained in [Cycle 2 ablation results](cycle2-ablation-results.csv). Their changes and limits are described above. No threshold coefficient, percentile, block length, support cutoff, or context threshold has justified parameter provenance. Candidate construction was therefore not scientifically warranted. The registry contains **zero new candidates**, and the full-record, gap, record, symbol, and NSTDB candidate result tables intentionally contain headers only. C01 and C02 remain possible frozen components for later, properly motivated research; neither was modified or combined here.

Known adverse or limiting outcomes are explicit: isolated admission can create interactions not measured here; endpoint-off added five false positives in its historical control; hidden full-context oracles are unavailable across real gaps; and increasing same-side context did not improve target matches monotonically while window false-positive counts rose. No favorable diagnostic is being presented as a remediation score.

## Regression and protected systems

Regression verification passed the full backend suite (**441/441**), the frozen evaluator suite (**38/38**), the prior Priority #2R/Phase 3 suite (**83/83**), and Cycle 2 tests (**17/17**). Ruff and `git diff --check` also passed. Commands, logs, and JUnit XML are retained under the ignored research-results namespace and summarized in [cycle2-regression-gates.json](cycle2-regression-gates.json).

The final verifier rehashes all 25,529 starting-manifest entries and confirms the Phase 3 780-file inventory still matches exactly. C01/C02 source/configuration hashes, frozen evaluator, dataset manifests, production detector/filter, Priority #1 validity/qualified systems, and frontend inputs are covered by the starting manifest. No tests or tolerances were weakened. No independent validation data was accessed; no candidate lock, Phase 4, production change, or Priority #3 work occurred.

Reproduction sources and their hashes are listed in [cycle2-reproducibility.json](cycle2-reproducibility.json). The complete retained file inventory and final integrity state are [cycle2-artifact-inventory.json](cycle2-artifact-inventory.json) and [cycle2-verification.json](cycle2-verification.json).

## Final classification

**ROOT CAUSES IMPROVED, BUT NO DEFENSIBLE REMEDIATION CANDIDATE YET**
