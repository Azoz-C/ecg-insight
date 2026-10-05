# Priority #2R — Second Candidate-Lock Gate

Research-only gate for the immediately preceding XQRS product-integration cycle. No independent validation data was accessed or scored, Phase 4 was not executed, and production code was not changed.

## A. Entry authorization

The preceding cycle’s exact classification is **READY FOR SECOND CANDIDATE-LOCK GATE**. Its registry contains one unlocked candidate, **R2R-C03**; there is no C04. The gate was authorized. The report, plan seal, candidate registry and verification record were read before replay.

## B. Frozen integrity

The input freeze is `second-lock-input-freeze.json`. It records HEAD `a35f2f7ed102bf5d90efcbab28d18cbc5d98b3db`, the gate-open working-tree snapshot and its two expected XQRS-cycle additions, environment, candidate/configuration/source hashes, evaluator, dataset manifests and the 58-file previous-cycle result inventory. The inventory SHA-256 is `e49bee9c386e5a9b90d2930d48309d42a408fafab68f2eaa6cdcb8bd8cb55614`. All rechecked protected detector, filter, Priority #1 validity/qualified-processing and evaluator hashes match. The installed WFDB 4.3.1 `qrs.py` hash is `ea01fb189275a636a39d139d3c3dbe6e21a36d606f84987b7a2f5c5fd035284a`; the frozen evaluator hash is `dffac7203c696a9875e0b48753b9d37925b4136282e147b0b0cc2d77b5c21e49`.

## C. Candidate identity

R2R-C03 is WFDB XQRS 4.3.1 with its exact default configuration and `learn=True`, plus one declared first-QRS state correction. The correction omits the artificial initial refractory comparison while no same-span QRS has been accepted; the unchanged threshold and upstream refractory rule apply after that first accepted QRS. No parameter changed. The canonical registered candidate configuration SHA-256 is `97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a`. The precise source hashes and complete input/status/fiducial contracts are in the `locked-*` artifacts.

## D. Candidate replay

The previous per-row outputs were copied byte-for-byte from the frozen result inventory, then totals, counts, status fields and fixed-design dimensions were recomputed. No detector rerun or outcome search occurred. The replay artifact retains the complete per-channel, per-record and per-symbol matrices, including timing quantiles.

On all 96 MIT-BIH channel runs, C03 scored **214,055 TP, 3,680 FP and 4,933 FN** (sensitivity 0.977474, PPV 0.983099, F1 0.980278). Per-record and per-symbol outcomes and per-channel timing are retained in the replay CSVs.

The exact 200-reference boundary replay used the frozen one-to-one matcher and reproduced all 167 recorded matches with zero mismatches. Its signed timing median was 0 ms; absolute timing median 2.78 ms and p95 35.28 ms. The corresponding uninterrupted control matched 198/200, with absolute timing median 0 ms and p95 38.89 ms. The boundary timing CSV contains all 200 cases and offsets.

## E. Dominant failure

Of the exact frozen set of 8,920 below-threshold misses, C03 recovered **6,497**, left **2,423** missed, and had **0 unavailable**. This is the behavior of the complete XQRS candidate; faithful default XQRS also recovered 6,497. The C03-specific initial-state correction is separately attributed in Section J and did not tune or alter the threshold.

## F. Record 104

Record 104/channel 0 scored **2,223 TP, 17 FP and 6 FN**, versus frozen current 1,230/2/999 and faithful-default XQRS 2,223/16/6. Paced `/` references were 1,376/1,380 matched (4 FN); fusion `f` references were 665/666 matched (1 FN). Initialization learned from eight calibration beats; its first accepted QRS was 17 samples from span start. Signed timing median was −2.78 ms; absolute timing median 2.78 ms and p95 5.56 ms. The record remained a sentinel, not a tuning target.

## G. Boundary

The fixed sentinel scored **167/200 TP** (33 FN), versus 98/200 for faithful default. Every remaining miss is an adaptive-threshold rejection. The 194 learned and 6 fallback boundary-span initializations are retained. Across the same 188 unique boundary-case windows, false detections were 4,421 for C03 versus 4,408 for faithful default. These are repeated context windows, not independent subjects. Candidate and uninterrupted-control timing, plus exact failure reasons, are in the boundary artifacts.

## H. Gap and context

All **592** frozen gap descendants scored; totals were 1,474,625 TP, 13,659 FP and 14,181 FN. The rows record 143 lost and 58 gained matches relative to each uninterrupted full-record result. Every row uses fresh state per span and reports no cross-gap samples or adaptive state. The context surface is exactly **330 × 36 = 11,880** rows, with 10,964 target matches and 330 unavailable numerical-filter cases; those unavailable cases are the predeclared 28/28-sample contexts. No universal duration cutoff was inferred.

## I. False positives

Full MIT-BIH has 3,680 FPs: 2,550 normal-path and 1,130 backsearch outputs; all occurred under learned initialization. Channel totals are 390 on channel 0 and 3,290 on channel 1; the complete 48-record breakdown is in `second-lock-false-positive-breakdown.json`. Gap descendants contain 13,659 repeated FPs. Boundary windows contain 4,421 versus 4,408 for faithful default.

NSTDB has 6,626 FPs in all: 6,624 in noisy intervals and 2 in interleaved-clean intervals. The noisy partition has 21,181 TP, 6,624 FP and 1,091 FN (PPV 0.761769); versus frozen current it adds 1,643 TP and 2,280 FP. These FPs are concentrated at −6, 0 and +6 dB and are attributed as 5,517 normal detections and 1,109 backsearch detections across the exposed two-parent data. The full parent/channel/SNR/condition table is retained. Unmatched outputs are not assigned beat classes. These two NSTDB parents do not support population claims.

## J. Initialization and changed-decision audit

Across 13,296 span rows, initialization was learned in 2,303, used WFDB default fallback in 10,567, was not attempted on 16 flat spans, and was unavailable before detector initialization in 410 spans for insufficient numerical context. The default-fallback state is explicit and must remain visible.

All 81 predeclared refractory traces had no accepted same-span QRS before the rejected candidate; the stored initial `last_qrs_ind` was 0 in 80 traces and −1 in one. Candidate peaks were 4–58 samples from span start (median 18) at 360 Hz, against the unchanged 72-sample refractory interval. Sixty-six had energy above the unchanged threshold and were recovered; 15 were still below threshold. C03 adds no guard band, parameter, annotation input or altered refractory duration. Full-matrix changes versus faithful default were +14 TP/+7 FP/−14 FN on MIT-BIH; all further changes follow ordinary detector-state propagation.

## K. Unit contract

The detector accepts calibrated mV, µV converted by 0.001, V converted by 1,000, and ADC counts only with explicit offset and mV/count calibration. The 75 frozen engineering rows show that the convertible physical-unit cases match the mV reference. Three Unknown-unit cases return `xqrs_units_unknown` before native invocation; there is no inferred gain or normalization. The application rate contract is 50–10,000 Hz with actual numerical-filter success; the XQRS 5–20 Hz filter requires fs > 40 Hz. Engineering fixtures cover 250, 360 and 500 Hz.

## L. Fiducial and downstream semantics

Native XQRS fiducials define event identity, timing, RR and HR. Optional same-span extrema provide descriptive amplitude anchors and do not claim validated anatomical R peaks. Localization cannot shift RR or remove a native detection. The development status table records native detection complete/unavailable 12,886/410, localization 12,870/426, and morphology complete/partial/unavailable 1,677/8,208/3,411; native detections remain present in all 16 successful rows with unavailable localization. RR and morphology do not cross gaps. Quality labels and quality-model outputs are not detector gates.

## M. NSTDB

The frozen 336 intervals cover parents 118 and 119, both channels, −6, 0, +6, +12, +18 and +24 dB, and clean/noisy partitions. Clean totals are 28,528/2/380 (TP/FP/FN); noisy totals are 21,181/6,624/1,091. The per-parent, per-channel, per-SNR metrics and timing are preserved in `second-lock-nstdb-results.csv`. These repeated derivatives of two source records are development evidence only.

## N. Candidate gate table

| Gate | Status | Finding |
|---|---|---|
| A — Identity / reproducibility | PASS | Exact source, config, environment and byte-identical replay sealed. |
| B — Priority #1 integrity | PASS | Provenance, spans, gap resets, RR and availability semantics preserved. |
| C — Comparator integrity | PASS | Frozen evaluator hash unchanged. |
| D — Causal coherence | PASS | Single initial-state correction matches the trace and changed-decision audit. |
| E — Development robustness | PASS | Every fixed matrix is complete; adverse FP behavior is quantified by mechanism and condition and is sufficient to justify independent validation. |
| F — Remediation scope sufficiency | PASS | Dominant misses, record 104 and boundary failure materially improve under the complete candidate; residual risks remain explicit. |
| G — Product-contract coherence | PASS | Units, rates, resets, statuses, fiducials, localization and failure handling are deterministic. |

The adverse NSTDB result is a material validation risk, not a hidden pass claim. The lock freezes this exact candidate so that independent validation can test that risk under criteria sealed before outcomes are inspected.

## O. Tests and protected systems

Final full backend suite: **492 passed, 5 existing warnings**. Targeted frozen evaluator, XQRS integration and second-lock suites: **73 passed, 2 warnings**; the 18 new gate tests pass. Ruff and `git diff --check` pass. All protected production, Priority #1, evaluator and installed-XQRS hashes match. Frontend source/config hashes: 113 checked, all unchanged, so prior frontend checks are carried forward. No production or frontend source changed in this gate.

## P. Final decision

**LOCK C03**

C03 is frozen as a research candidate for later independent validation only. No validation dataset was selected, accessed or scored; Phase 4 was not executed; production promotion was not authorized.
