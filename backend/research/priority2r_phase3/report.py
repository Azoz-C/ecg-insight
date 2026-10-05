"""Build the detailed Phase 3 completion report from sealed-protocol evidence."""

import re

import pandas as pd

from research.priority2r_phase3.common import DOCS, IDS, OUT, ROOT, digest, read, require_protocol
from research.priority2r_phase3.summarize import retained_table

LABELS = {
    "candidate_id": "candidate",
    "parent_record": "parent",
    "channel": "ch",
    "snr_db": "SNR dB",
    "tp": "TP",
    "fp": "FP",
    "fn": "FN",
    "sensitivity": "Se",
    "ppv": "PPV",
    "f1": "F1",
    "lost_matches": "lost",
    "gained_matches": "gained",
    "shifted_matches": "shifted",
    "new_false_positive_samples": "new FP",
    "removed_false_positive_samples": "removed FP",
    "signed_offset_ms_p50": "signed median ms",
    "absolute_offset_ms_p95": "absolute p95 ms",
}


def table(frame, columns):
    def cell(value):
        if pd.isna(value):
            return "unavailable"
        if isinstance(value, float):
            if value.is_integer():
                return str(int(value))
            return f"{value:.6g}"
        return str(value).replace("|", "\\|").replace("\n", " ")

    lines = [
        "| " + " | ".join(LABELS.get(c, c) for c in columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    lines.extend("| " + " | ".join(cell(row[c]) for c in columns) + " |" for _, row in frame.iterrows())
    return "\n".join(lines)


def run():
    protocol = require_protocol()
    decision = read(DOCS / "phase3-decision.json")
    gates = read(DOCS / "phase3-candidate-gates.json")["candidates"]
    regression = read(DOCS / "phase3-regression-gates.json")
    inputs = read(DOCS / "phase3-protected-hashes.json")
    c01, c02 = read(DOCS / "phase3-c01-mechanism.json"), read(DOCS / "phase3-c02-mechanism.json")
    dominant = pd.read_csv(DOCS / "phase3-dominant-failure-table.csv")
    boundary = pd.read_csv(DOCS / "phase3-boundary-table.csv")
    short = read(DOCS / "phase3-short-span.json")
    assert read(DOCS / "phase3-short-span-peak-equality.json")["status"] == "passed"
    support = pd.DataFrame(read(DOCS / "phase3-c01-support-differences.json")["rows"])
    full = retained_table("full-ablation-pooled.csv")
    full = full[full.channel.astype(str) != "both"]
    gap = pd.read_csv(DOCS / "phase3-gap-results.csv")
    gap = gap[(gap.family == "all") & (gap.channel.astype(str) == "both")]
    noise = pd.read_csv(DOCS / "phase3-nstdb-results.csv")
    parents = pd.read_csv(DOCS / "phase3-nstdb-parent-channel.csv")
    columns = [
        "tp",
        "fp",
        "fn",
        "lost_matches",
        "gained_matches",
        "shifted_matches",
        "new_false_positive_samples",
        "removed_false_positive_samples",
    ]
    overall_noise = noise.groupby(["candidate_id", "condition"], sort=False)[columns].sum().reset_index()
    adverse_noise = parents[
        (parents.candidate_id == "R2R-C02")
        & (
            parents[
                [
                    "lost_matches",
                    "gained_matches",
                    "shifted_matches",
                    "new_false_positive_samples",
                    "removed_false_positive_samples",
                ]
            ].sum(axis=1)
            > 0
        )
    ]
    gate_rows = pd.DataFrame(
        [
            {"candidate_id": identity, "gate": gate, **value}
            for identity in IDS[1:]
            for gate, value in gates[identity].items()
        ]
    )
    sources = pd.DataFrame(
        [{"source": name, "SHA-256": value} for name, value in protocol["candidate_source_sha256"].items()]
    )
    config_hashes = pd.DataFrame(
        [
            {"candidate_id": identity, "configuration SHA-256": value}
            for identity, value in protocol["candidate_config_sha256"].items()
        ]
    )
    audits = pd.DataFrame([{"population": name, **values} for name, values in c02["counts"].items()])
    short_table = pd.DataFrame(short["summaries"])
    backend_log = (OUT / "verification/backend.log").read_text(encoding="utf-8")
    warnings = re.findall(r"(\d+) warnings?", backend_log)
    warning_text = warnings[-1] if warnings else "See command log"
    parent_columns = [
        "candidate_id",
        "parent_record",
        "channel",
        "snr_db",
        "tp",
        "fp",
        "fn",
        "sensitivity",
        "ppv",
        "f1",
        "lost_matches",
        "gained_matches",
        "new_false_positive_samples",
        "removed_false_positive_samples",
        "shifted_matches",
        "signed_offset_ms_p50",
        "absolute_offset_ms_p95",
    ]
    appendix = "\n\n".join(
        f"### {condition.replace('_', ' ').title()} intervals\n\n"
        + table(
            parents[parents.condition == condition].sort_values(
                ["parent_record", "channel", "snr_db", "candidate_id"]
            ),
            parent_columns,
        )
        for condition in ("noisy", "initial_clean", "interleaved_clean")
    )
    files = sorted(path.name for path in (ROOT / "backend/research/priority2r_phase3").glob("*.py"))
    body = f"""# Priority #2R — Phase 3 controlled candidate-lock gate

Both registered candidates retain scientifically useful narrow mechanisms, but neither addresses enough of the failure that opened Priority #2R to become its single independent-validation candidate. All mandated replay, NSTDB development, causal-audit and regression checks are complete. Production remains frozen.

This report covers **Phase 3 only**. MIT-BIH, NSTDB and gap descendants remain **development/exposed**. No new annotated ECG database, Phase 4 evaluation, production promotion, new candidate or combination was used.

## 1. Input integrity and protocol

The input package passed exact verification twice before new candidate results (initial capture and resumed pre-protocol recheck), and again after analyses: **{inputs["distinct_files"]:,} distinct files**, including 2,772 Priority #2 artifacts, 21,534 Phase 2 artifacts, 191 protected source/configuration files, seven model/metadata files, Phase 1 evidence, all candidate sources and frozen datasets. There were zero mismatches. Old evidence was neither regenerated nor overwritten. The documented pre-existing Priority #2 import reorder remains the sole historical exception; current production bytes match the Phase 1 freeze exactly.

HEAD remains `{inputs["head"]}`. The worktree was already dirty with earlier Priority #1/#2/Step 8 work; its status is captured in [input verification](phase3-input-verification.json) and [final protected hashes](phase3-protected-hashes.json). Those changes were preserved. Environment/dependency versions match the freeze: Python 3.13.14, NumPy 2.5.3, SciPy 1.18.1, WFDB 4.3.1 and pandas 3.0.5 on Windows; complete runtime information is retained in the input artifact.

[phase3-lock-protocol.json](phase3-lock-protocol.json) was sealed before Phase 3 candidate analyses. Protocol SHA-256: `{digest(DOCS / "phase3-lock-protocol.json")}`. Its eligible identities are exactly R2R-C01 and R2R-C02, with baseline as control. It forbids combinations, other ablations, tuning, new numeric acceptance thresholds and ranking by aggregate metrics. A candidate must pass all six gates; a lack of a defensible single candidate produces the return-to-development decision.

Evaluator SHA-256: `{protocol["evaluator_sha256"]}`. Inclusion remains `N L R B A a J S V r F e j n E / f Q ?`, with unchanged flutter handling, inclusive 150 ms matching and detected-minus-reference timing. The two stored channels and repeated gap/noise derivatives are never independent patients. The allowlist rejects external record/database identities before reading data.

Candidate source hashes (unchanged from Phase 2):

{table(sources, list(sources.columns))}

{table(config_hashes, list(config_hashes.columns))}

Data and interval hashes, exact constants, source configuration and allowed decisions are retained in the sealed protocol. [Raw replay verification from Phase 2](../phase2/raw-replay-verification.json), both complete prior reports and their machine-readable candidate/failure manifests were inspected before this gate.

## 2. Candidate replay

Raw-input replay passed for **all 96 MIT-BIH channels and all 592 gap cases**, for baseline/C01/C02: 1,376 candidate runs plus 688 controls. Each replay compared every saved intermediate-array hash, threshold block/support, final peak coordinate, score, eligible reference and one-to-one match/offset against Phase 2. Separate reconciliation also reproduced saved FP turnover. There were no discrepancies.

Each observed span was filtered independently. The same display-filtered span array was reused across frozen detector configurations; no opposite-gap value or oracle array entered candidate inference. Unprocessable observed spans were regenerated and checked separately. Execution manifests pin the Phase 3 replay/audit code; candidate sources were never changed. See [candidate replay](phase3-candidate-replay.json), [paired replay results](phase3-paired-replay-results.csv), and ignored `replay/full` / `replay/gaps` case evidence.

Full-record metrics by stored channel:

{table(full, ["candidate_id", "channel", "tp", "fp", "fn", "sensitivity", "ppv", "f1", "lost_matches", "gained_matches", "shifted_matches"])}

C01 is exactly identical on all full-record arrays, peaks, matching and timing. C02 reproduces 6 lost and 10 gained full-record matches, one timing shift, 10 newly false-positive samples and 13 removed false-positive samples. The net change alone conceals adverse cases, which are listed below.

![Paired full-record metrics](phase3-record-pairs.png)

## 3. NSTDB development robustness

All **24 frozen derivative channels** were evaluated: parents 118/119, channels 0/1, SNR +24/+18/+12/+6/0/−6 dB. Baseline waveform/peak arrays and every interval result reproduce Priority #2 exactly. C01 is exactly invariant on all 24 uninterrupted records; no change is expected when the original offset is zero, and none occurred.

Processing occurs over the uninterrupted derivative, once per frozen detector configuration. Scoring follows the original manifest: initial 300 seconds clean, then alternating 120-second noisy/interleaved-clean intervals clipped to the recording end. These intervals are reporting partitions, not new filtering boundaries. Pooled counts and timing offsets combine the **existing interval matches**, without rematching across interval boundaries. A deterministic tooling test explicitly rejects the optimistic result that cross-interval rematching could create.

There are **1,008 interval result rows**. Tables retain parent, channel, SNR, condition, support, TP/FP/FN, Se/PPV/F1, paired gains/losses, FP turnover and signed/absolute timing. Full machine-precision data: [interval results](phase3-nstdb-interval-results.csv), [parent/channel/SNR/condition results](phase3-nstdb-parent-channel.csv), [two-parent pooled results](phase3-nstdb-results.csv). Individual reference matches, eligible sets and FP samples remain in ignored `nstdb/*.json` evidence. Only two original parent records support these repeated conditions; no population-generalization inference or confidence interval is made. SNR is not a clinical quality label.

The following counts sum the repeated SNR/channel observations; they are descriptive, not independent patient totals:

{table(overall_noise, ["candidate_id", "condition", *columns])}

C02 changes only noisy-interval results: **13 lost / 11 gained matches**, one jointly matched timing shift, **15 new / 13 removed FP samples**. Thus noisy TP changes 19,538→19,536, FP 4,344→4,346 and FN 2,734→2,736. Initial-clean and interleaved-clean results remain identical. This is a measured regression/tradeoff, not a newly invented acceptance threshold.

Every parent/channel/SNR stratum with a nonzero C02 paired change (all are noisy):

{table(adverse_noise, ["parent_record", "channel", "snr_db", "tp", "fp", "fn", "lost_matches", "gained_matches", "shifted_matches", "new_false_positive_samples", "removed_false_positive_samples"])}

![NSTDB noisy metrics](phase3-nstdb-noisy.png)

![NSTDB initial-clean metrics](phase3-nstdb-initial_clean.png)

![NSTDB interleaved-clean metrics](phase3-nstdb-interleaved_clean.png)

![NSTDB gains and losses by parent/channel](phase3-nstdb-paired.png)

All 216 parent/channel/SNR/condition/candidate rows, including clean conditions, are provided in the appendix; all 1,008 interval rows remain in the linked CSV. Timing quantiles condition on matched references and do not summarize misses.

## 4. C01 mechanism and lockability

**What it fixes.** C01 removes local restart of the existing 8-second threshold grid. All nominal anchors lie on the original sample grid. Assignments and half-block statistical support are clipped to the same observed span, with the frozen median/98th-percentile/0.25 formula and epsilon floor. No excluded sample, fill value, other span or reference label enters the threshold.

The audit checked **{c01["block_counts"]["blocks"]:,} blocks**, including **{c01["block_counts"]["support_clipped_vs_full"]:,}** whose support differs from the original full-record support. When both original support coordinates and energy values are exactly equal to full-record processing, thresholds are exactly equal. All cases whose local and original grids should coincide are verified exactly; there are no unexplained out-of-scope changes.

Numerical support comparisons against the already exposed full-record energy are diagnostic audit data only:

{table(support, list(support.columns))}

Unclipped support can still contain small span-versus-full filter/feature differences. Exact equality is not assumed from distance, and no magnitude is declared scientifically negligible. Clipping and upstream context differences remain distinct from the coordinate-origin artifact. Detailed original/local support, thresholds and exact-equality flags are retained in `c01-block-audit.csv.gz`; [C01 mechanism](phase3-c01-mechanism.json) records the checks.

**Gap behavior.** All-gap comparisons below are repeated descendants, not independent observations:

{table(gap, ["candidate_id", "references", "tp", "fp", "fn", "lost_matches", "gained_matches", "shifted_matches", "delta_fp", "lost_vs_full_record", "gained_vs_full_record"])}

C01 loses 1,859 and gains 1,707 baseline matches: net TP −152, FP −112. Against the frozen uninterrupted-record reference-match control, 434 losses and 50 gains remain across all gap descendants. That control is labelled as full-record matching; it is not an independent validation population. The fixed >30-second distance-sweep stratum reproduces the earlier removal of all 1,250 origin-dependent reference-match disagreements (588 losses and 662 gains against full-record processing), with zero remaining matched timing shifts there. This reduces span-baseline TP by 74 in that stratum rather than optimizing sensitivity. It does **not** imply a safe 30-second guard or equivalence near clipped support.

**Explicit C01 answers.** (1) The grid-origin artifact is removed as claimed. (2) All uninterrupted MIT-BIH outputs remain exactly identical. (3) Clipped support, feature context and other detector stages leave gap disagreements. (4) Immediate-boundary matching remains 0/200. (5–6) Uninterrupted NSTDB is exactly unchanged, as expected. (7–8) Dominant full-record misses and record 104/channel 0 remain unchanged. (9) C01 is a narrow coordinate-invariance component, insufficient as the sole Priority #2R remediation.

## 5. C02 mechanism and lockability

**What it fixes.** The original comparison uses current entering-candidate energy against energy at the previous **refined** position. C02 instead compares both entering-candidate energies while keeping the existing 250 ms condition. The inconsistency is real and reproduced with the frozen Phase 2 synthetic decision fixture and every relevant actual trace. Energy, thresholds, candidate selection, refinement inputs/median/extrema and endpoint logic remain unchanged.

Every observed refinement/competition step was checked against its actual preceding survivor state. Direct coordinate-comparison changes are separated from propagated survivor-state changes and later survival effects:

{table(audits, ["population", "audited_refinements", "direct_energy_coordinate_comparison", "changed_decisions", "propagated_previous_survivor", "removed_final_samples", "added_final_samples"])}

These are event counts, not reference-beat recoveries. Every changed final sample is accounted for by changed candidate survival. All changed events retain current/previous candidate coordinates, previous refined location, all relevant energies, spacing, both winners, final survival and reference-match consequences. NSTDB records both uninterrupted and interval-restricted consequences explicitly. There were **zero unexplained changes**. Complete evidence: [C02 mechanism](phase3-c02-mechanism.json), ignored `c02-all-changed-events.json` and `c02-changed-final-samples.csv.gz`.

Full-record adverse cases, including losses concealed by compensating gains:

{table(pd.DataFrame(c02["full_adverse_cases"]), ["record", "channel", "tp", "fp", "fn", "lost_matches", "gained_matches", "shifted_matches", "new_false_positive_samples", "removed_false_positive_samples"])}

Record 105/channel 1 loses three and gains one match, with four new and one removed FP sample (net +3 FP). Record 209/channel 1 loses one match, adds one FP and shifts one jointly matched detection. Records 103/channel 1 and 200/channel 1 also lose matches despite compensating gains. These changes follow the same competition mechanism; anatomical superiority of one chosen extremum is not established by beat annotations.

**Explicit C02 answers.** (1–3) The inconsistency is real; C02 corrects exactly that coordinate comparison, and every effect has lineage. (4) Full records lose 6/gain 10 matches. (5) Adverse cases are shown above. (6) Gap cases gain 37 matches with FP −37, repeating one parent/channel improvement rather than 37 independent successes. (7) NSTDB noisy intervals lose 13/gain 11 with FP +2, while clean intervals are unchanged. (8) All 8,920 below-threshold misses remain. (9) Immediate-boundary matching remains 0/200. (10) This narrow consistency change is insufficient as the single Priority #2R validation candidate.

## 6. Dominant unresolved failure

This table prevents small aggregate movements from obscuring the detector problem. It is not a candidate ranking.

{table(dominant, ["candidate_id", "fully_observed_fn", "below_threshold_fn", "record104_channel0_fn", "record104_channel0_below_threshold_fn", "primary_V_fn", "primary_/_fn", "primary_f_fn", "primary_a_fn"])}

Primary-channel supports are V=7,130, `/`=7,028, `f`=982 and `a`=150. Their miss counts remain 924/866/134/84 under both candidates. Record 104/channel 0 still has 2,229 eligible references, TP=1,230, FP=2, FN=999, including 998 threshold misses. Both candidates leave **all 8,920** fully observed below-threshold misses untouched. Annotation symbols are evaluation strata, not diagnoses or runtime inputs.

![Remaining failure composition](phase3-dominant-failure.png)

## 7. Immediate boundary failure

{table(boundary, ["candidate_id", "references", "tp", "fp", "fn", "lost_matches", "gained_matches", "shifted_matches", "timing_ms"])}

All three rows retain **0/200 matched references**, compared with 190/200 in the original full-record control. Timing is unavailable because no reference in this region is matched. FP=0 is not evidence of successful detection. The prediction-distance bins contain two detections matched to references outside the reference-distance region; the full table therefore keeps reference and detection denominators separate and leaves binwise F1 unavailable.

Historical context only: **NON-CANDIDATE PHASE-2 ABLATION** `endpoint_off` recovered 163/200 and added five FP in the immediate prediction-distance region. It was not evaluated as a lock option or rerun here. Filter/context differences remain; there is no inferred safe guard band, reliable endpoint policy or validated anatomical R landmark.

![Boundary behavior](phase3-gap-boundary.png)

## 8. Short spans

{table(short_table, ["candidate_id", "island_samples", "cases", "structurally_observed_cases", "numerically_processable_cases", "eligible_references", "matched", "returned_island_peaks"])}

All 112 island cases reproduce structural observation and processability. Exact original peak arrays inside every island are equal for baseline/C01/C02, as checked in [short-span peak equality](phase3-short-span-peak-equality.json); equality is stronger than unchanged counts. Lengths 1/9/15/27 remain observed but numerically unavailable. At 28/90 samples, filtering is possible but no peaks survive; at 180 samples, six of 16 references are matched. The existing endpoint inequalities allow no integer peak below 180 samples at 360 Hz and only local sample 90 at exactly 180. This is algorithmic feasibility, not scientific sufficiency. **28 samples is not a reliable minimum.** Sufficient context remains **unresolved**; no minimum-span policy was added.

## 9. Candidate gates

{table(gate_rows, ["candidate_id", "gate", "status", "explanation"])}

PASS/FAIL/UNRESOLVED are categorical conclusions, not a score. Integrity and causal coherence pass. Tradeoff acceptability remains unresolved without inventing post-result tolerances. Scope sufficiency fails for both candidates under the already declared purpose of Priority #2R. The small NSTDB aggregate regression is documented; the decision is not selected by whichever aggregate metric is largest.

## 10. Regression and testing

Full backend: **{regression["backend"]["passed"]} passed**, zero failures/errors/skips; {warning_text} warnings retained in the log. Explicit frozen evaluator suite: **{regression["evaluator"]["passed"]} passed**. Explicit Priority #2R/Phase 3 suite: **{regression["priority2r"]["passed"]} passed**. The latter two suites are subsets of the full backend total, not additional independent tests. Phase 3 adds 26 deterministic tests covering identity/config/source restrictions, quarantine, unchanged inclusion/schedule/input files, adapter equality, C01 invariance, C02 lineage and corruption detection, frozen replay completion, interval-preserving pooling, no arbitrary tiebreak, deterministic lock payloads and the no-lock artifact path.

Backend Ruff and `git diff --check` pass. All 24,732 protected/input hashes pass at completion. Frontend source/configuration bytes remain unchanged, so the frozen Phase 1 typecheck/lint/build and 20 passing Playwright tests are carried forward as permitted; frontend tests were not redundantly rerun. No test or numerical tolerance was weakened. Exact commands, logs, JUnit counts and hashes are in [regression gates](phase3-regression-gates.json), `commands/`, and ignored verification storage.

The initial tooling-only smoke test passed 22 tests with one result-dependent test deselected before replay. The completed full suite includes all 26 Phase 3 tests, without skips/deselection. Assertions additionally verified every case's actual traces and all 1,008 NSTDB interval results. All seven figures were reviewed with their underlying CSV data retained in [figure data manifest](phase3-figure-data.json).

## 11. Files added and changed

Research additions are confined to `backend/research/priority2r_phase3/`: {", ".join("`" + name + "`" for name in files)}. Tests: `backend/tests/test_priority2r_phase3.py`. Documents, tables, plots and manifests: `docs/priority2r/phase3/`. Larger replay traces and command logs: ignored `backend/research/results/priority2r/phase3/`.

There are **no shared production/API/UI/report/persistence/assistant/validity/quality/evaluator edits**, and no edits to the Phase 1/2 research files or prior reports. Prior working-tree changes are preserved. The new Phase 3 report is a research artifact, not a product-report change. [Reproducibility](phase3-reproducibility.json) records final tooling hashes; [artifact inventory](artifact-inventory.json) seals the output package.

## 12. Protected systems and data roles

Production detector/filter, Priority #1 original grid/validity/provenance/selection/RR rules, quality models, coefficients, labels, SQIs, quality gating, dataset splits and assistant configuration remain unchanged. No missed reference was relabelled as an invalid sample. No span was concatenated or bridged. Candidate inference has no annotation or record-identity argument. Future independent annotated datasets remain quarantined and untouched. See [protected hash verification](phase3-protected-hashes.json) and [final phase verification](phase3-verification.json).

## 13. Final decision

**{decision["decision"]}**

C01 is a coherent original-coordinate grid improvement and C02 corrects a real energy-coordinate inconsistency. Neither resolves the dominant threshold failure, record 104/channel 0, the immediate endpoint blind region, or scientifically sufficient boundary/short-span context. Selecting either as THE remediation would advance to validation without addressing enough of the problem. Their regressions are visible and traced, but no arbitrary acceptability threshold is introduced to force a lock.

[phase3-return-to-development.json](phase3-return-to-development.json) preserves both narrow mechanisms as possible future components and identifies hypothesis categories: dominant threshold-generation weakness, boundary-safe decisions with real filter/feature context, clipped threshold support, and scientifically sufficient short-span context. These are categories for separately authorized development, not implemented changes or numeric prescriptions.

No locked-candidate artifacts were created. No new candidate, C01+C02 combination, threshold/filter/endpoint redesign, ML work, independent validation, production rollout or Priority #3 work was performed. Phase 3 stops here.

## Reproduction and retained evidence

Use the recorded backend environment. Module order is `integrity`, resumed `integrity --recheck`, `protocol`, `replay full --workers 2`, `replay gaps --workers 2`, `nstdb`, `summarize`, `context_checks`, `figures`, `verify gates`, `integrity --final`, `assess`, `report`, then `verify finalize`. Invoke modules as `python -m research.priority2r_phase3.<module>`. Candidate sources/configurations and the evaluator are the Phase 2 frozen versions; no reconstructed detector copy is substituted.

All prior evidence and raw analysis outputs remain immutable; reporting outputs are sealed with the final inventory. Replay can resume completed cases only under the same source/protocol seal. A fresh repetition requires a separate archived output/workspace copy; do not overwrite these results or reinterpret development data as unseen validation. The protocol/start manifests preserve chronology, and every scientific figure names hashed underlying data. Full raw replay/audit evidence is local and ignored by Git, not an external dataset upload.

## Appendix — NSTDB parent/channel/SNR/condition results

Sensitivity/PPV/F1 are displayed to six significant digits; CSVs retain machine precision and explicit unavailable reasons. Rows repeat two source parents and their references across SNR conditions/channels. Clean conditions are reported separately, with no cross-interval rematching. Signed timing is detected minus reference; absolute p95 conditions on matched references.

{appendix}
"""
    path = DOCS / "phase3-report.md"
    path.write_text(body, encoding="utf-8", newline="\n")
    print(f"Wrote detailed Phase 3 report: {len(body):,} characters", flush=True)


if __name__ == "__main__":
    run()
