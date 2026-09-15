"""Step-5-only report, small raw-waveform packet and final integrity verification."""

import argparse
import json
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd

from research import step5_ecgassess_validation as v


def fmt(value):
    if value is None or pd.isna(value):
        return "unavailable"
    if isinstance(value, str):
        return value
    return f"{value:.5g}"


def table(frame):
    headers = frame.columns.tolist()
    rows = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for values in frame.itertuples(index=False, name=None):
        rows.append("| " + " | ".join(fmt(x) for x in values) + " |")
    return "\n".join(rows)


def distribution(s):
    return f"{fmt(s['median'])} [{fmt(s['q25'])}, {fmt(s['q75'])}]"


def supplement():
    f = v.csv("predictions.csv").query("split == 'evaluation'")
    model = v.read(v.MODEL)
    _, z, contributions, logits = v.feature_space(f, model)
    c1 = (f.human_unacceptable == 1) & (f.qdb_class == 1)
    flat = f.flat_fraction == 1
    names = model["feature_list"] + [n + "__missing" for n in model["feature_list"]]
    rows = []
    for group_name, mask in [
        ("unacceptable_C1", c1),
        ("unacceptable_C1_fully_flat", c1 & flat),
        ("unacceptable_C1_not_fully_flat", c1 & ~flat),
    ]:
        for j, name in enumerate(names):
            values = contributions[mask, 0, j] - contributions[mask, 2, j]
            rows.append(dict(group=group_name, feature=name, **v.stats(values), mean=np.mean(values)))
    v.write_csv("class1-contribution-ranking.csv", pd.DataFrame(rows))
    source = pd.read_csv(v.REPORTS / "step3-qdb-source-ranges.csv")
    j = names.index("longest_flat_duration_seconds")
    limits = source[(source.feature == names[j]) & (source.reference_partition == "train")].iloc[0]
    missing = []
    for label, g in f.groupby("human_label"):
        for feature in model["feature_list"]:
            missing.append(
                {
                    "human_label": label,
                    "feature": feature,
                    "total": len(g),
                    "finite": int(g[feature].notna().sum()),
                    "missing": int(g[feature].isna().sum()),
                    "missing_fraction": g[feature].isna().mean(),
                }
            )
    v.write_csv("missingness.csv", pd.DataFrame(missing))
    nonflat = f[~flat]
    numerical = {
        "full_flat_leads": int(flat.sum()),
        "full_flat_records": f.loc[flat, "record_id"].nunique(),
        "full_flat_human_labels": f.loc[flat, "human_label"].value_counts().to_dict(),
        "full_flat_qdb_classes": f.loc[flat, "qdb_class"].value_counts().to_dict(),
        "fully_flat_fraction_of_unacceptable": float(flat.sum() / f.human_unacceptable.sum()),
        "p3_exact_zero_by_label": f.assign(zero=f.p3 == 0).groupby("human_label").zero.sum().to_dict(),
        "flat_c1_c3_margin": v.stats(logits[flat, 0] - logits[flat, 2]),
        "flat_longest_run_standardized": v.stats(z[flat, j]),
        "native_training_longest_run_max_standardized": limits.z_max,
        "native_training_longest_run_max_seconds": limits.z_max * model["scales"][j] + model["means"][j],
        "posthoc_nonflat_description": v.metrics(nonflat.human_unacceptable, nonflat.qdb_class, nonflat.p3),
        "posthoc_nonflat_unacceptable_count": int(nonflat.human_unacceptable.sum()),
        "interpretation": "Fully flat signals remain in primary metrics. Nonflat subset is post hoc descriptive error investigation only. Native softmax zeros are retained exactly; no score transformation or alternate classifier.",
    }
    v.write_json("supplemental-errors.json", numerical)
    return numerical


def packet():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    selected = v.csv("error-cohorts.csv").groupby("cohort", sort=True).head(6)
    folder = v.output("review-packet")
    folder.mkdir(exist_ok=False)
    cards, provenance = [], []
    for number, row in enumerate(selected.itertuples(), 1):
        raw, fs, names = v.read_android_record(v.ROOT / row.source_raw, v.ROOT / row.source_xml)
        signal = raw[:, row.channel_index]
        v.require(names[row.channel_index] == row.lead_name, "Packet lead mismatch")
        fig, ax = plt.subplots(figsize=(13.5, 3.2))
        ax.plot(np.arange(len(signal)) / fs, signal, color="#153b66", linewidth=0.7)
        ax.set_xlim(0, 10)
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Original ECG (uV)")
        ax.grid(alpha=0.18)
        fig.suptitle(
            f"{row.cohort}-{number:02d}   Record {row.record_id}, {row.lead_name}   "
            f"ECGAssess: {row.human_label}   QDB: C{row.qdb_class}   P3={row.p3:.5g}",
            fontsize=11,
            x=0.07,
            ha="left",
        )
        ax.set_title(
            f"Baseline ratio {fmt(row.baseline_wander_ratio)}   "
            f"Detector agreement {fmt(row.detector_agreement_sqi)}   "
            f"Template mean/median {fmt(row.template_correlation_mean)}/{fmt(row.template_correlation_median)}",
            fontsize=9,
            loc="left",
        )
        fig.tight_layout()
        name = f"{row.cohort}-{number:02d}.png"
        fig.savefig(folder / name, dpi=120)
        plt.close(fig)
        cards.append(
            f'<figure><img src="{name}" alt="Raw ECG record {row.record_id} lead {row.lead_name}"></figure>'
        )
        provenance.append(
            {
                "file": name,
                "record_id": row.record_id,
                "lead_name": row.lead_name,
                "cohort": row.cohort,
                "waveform_numeric_sha256": row.waveform_numeric_sha256,
                "source_raw": row.source_raw,
            }
        )
    (folder / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Step 5 ECGAssess waveform packet</title>'
        "<style>body{font:16px system-ui;margin:24px;background:#f4f6f8;color:#14263a}"
        "figure{margin:20px 0}img{max-width:100%;background:white}p{max-width:1000px}</style>"
        "<h1>Step 5: Human-labeled ECGAssess examples</h1>"
        "<p>First six deterministic hash-ranked cases from each predefined evaluation cohort. "
        "Original complete 10-second signals, independent vertical scales, no filtering. "
        "Published final labels are shown; consensus/adjudication is undocumented. "
        "These panels are illustrative selections, not prevalence estimates or new annotations. "
        "Interpretation and the dominant Class-1 error analysis are in the separate report.</p>"
        + "".join(cards),
        encoding="utf-8",
    )
    (folder / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    return len(selected)


def report():
    primary = v.read(v.output("primary-metrics.json"))
    audit = v.read(v.output("audit.json"))
    inference = v.read(v.output("inference-audit.json"))
    extra = supplement()
    n_panels = packet()
    leads = v.csv("per-lead.csv")
    summary = v.csv("feature-summary.csv").query("lead_name == 'all'")
    discrimination = v.csv("feature-discrimination.csv")
    paired = v.csv("paired-feature-differences.csv")
    ranking = v.csv("contribution-ranking.csv")
    source = v.csv("source-comparison.csv")
    metric_rows = []
    for key in ["sensitivity", "specificity", "ppv", "npv", "balanced_accuracy", "f1", "auroc", "auprc"]:
        ci = primary["clustered_95ci"].get(key)
        metric_rows.append(
            {
                "metric": key,
                "estimate": primary[key],
                "record_clustered_95ci": f"{ci['low']:.5f}–{ci['high']:.5f}" if ci else "not bootstrapped",
            }
        )
    breakdown = pd.DataFrame(
        [
            {
                k: r[k]
                for k in [
                    "split",
                    "human_label",
                    "n",
                    "c1_n",
                    "c2_n",
                    "c3_n",
                    "c1_fraction",
                    "c2_fraction",
                    "c3_fraction",
                ]
            }
            for r in primary["three_class_breakdown"]
        ]
    )
    summaries = []
    for feature, g in summary.groupby("feature", sort=False):
        r = {"feature": feature}
        for x in g.itertuples():
            r[x.human_label] = f"{x.median:.5g} [{x.q25:.5g}, {x.q75:.5g}], n={x.n}"
        summaries.append(r)
    source_table = []
    focus = [
        "baseline_wander_ratio",
        "detector_agreement_sqi",
        "spectral_sqi",
        "template_correlation_mean",
        "template_correlation_median",
        "skewness_sqi",
        "kurtosis_sqi",
        "longest_flat_duration_seconds",
    ]
    for feature in focus:
        g = source[source.feature == feature]
        r = {"feature": feature}
        for label, weighting, column in [
            ("ECGAssess unacceptable", "lead", "ECGAssess"),
            ("QDB Class 1", "window", "QDB C1"),
            ("QDB Class 2", "window", "QDB C2"),
            ("QDB Class 3", "window", "C3 window"),
            ("QDB Class 3", "balanced", "C3 balanced"),
            ("QDB Class 3 non-105", "balanced", "C3 balanced non-105"),
        ]:
            x = g[(g.group == label) & (g.weighting == weighting)].iloc[0]
            r[column] = x["median"]
        source_table.append(r)
    base_groups = pd.DataFrame(
        [
            {
                "group": g["group"],
                "n": g["n"],
                "finite_baseline_n": g["baseline_summary"]["n"],
                "baseline": distribution(g["baseline_summary"]),
                "baseline_C2_minus_C3": distribution(g["contribution23_summary"]),
            }
            for g in primary["baseline_groups"]
        ]
    )
    c1_ranks = v.csv("class1-contribution-ranking.csv").query("group == 'unacceptable_C1_fully_flat'")
    c1_ranks = c1_ranks.loc[c1_ranks["mean"].abs().sort_values(ascending=False).index].head(6)
    text = f"""# Step 5: ECGAssess validation of frozen BUT-QDB Class 3

**Decision gate: D + E.** Strong acquisition/lead and flatline/missingness shift, together with incomplete local label-protocol provenance, prevents clean target equivalence. The observed frozen outputs nevertheless establish serious external failures. A and B are unsupported: native sensitivity is low and P3 ranking is reversed in this evaluation sample. C is **not** the predominant result: unacceptable leads mostly receive Class 1. Class-2 attraction and the baseline-ratio mechanism recur in a smaller error subset.

ECGAssess unacceptable is discussed only as a **Class-3-like / QRS-unusable proxy**. It is not established BUT-QDB Class 3. This is an external frozen-model study using independent published lead annotations; actual patient independence across the datasets is unverified. No patient identifiers are available, so uncertainty is a **record-level clustered analysis**.

## Primary result

All 450 annotated recordings and all 5,400 lead sample arrays were found and numerically matched. Because aVR/aVF naming conflicts remain unresolved, 900 annotated leads were excluded. The unambiguous mapping includes **4,500 leads**: 1,000 development and **3,500 evaluation**, across 100 and 350 records respectively. The evaluation reference comprises **2,359 acceptable and 1,141 unacceptable leads**.

| ECGAssess reference | QDB C3 | QDB C1/C2 |
| --- | --- | --- |
| Unacceptable | 128 | 1,013 |
| Acceptable | 426 | 1,933 |

{table(pd.DataFrame(metric_rows))}

All primary decisions use the unchanged three-class argmax, with C3 positive only for evaluation. P3 is scored separately without optimizing a threshold, reversing the score, or changing probabilities. AUPRC means non-interpolated average precision. Evaluation unacceptable prevalence is 0.326, the descriptive random-ranking precision baseline. The published set deliberately draws equally from original recording-quality Groups I and II, so PPV/NPV and AUPRC describe this sample, not population prevalence.

Uncertainty uses 2,000 ordinary percentile bootstrap samples of 350 record IDs, with replacement, seed {
        v.SEED
    }. Every lead of a sampled record retains the same multiplicity; repeated records count repeatedly. All 2,000 draws had both labels for each reported interval. Lead rows are descriptive observations, never independent patients. These intervals do not include annotation uncertainty or resolve dataset shift.

## Exact local audit and label provenance

`backend/training5` contains one file, `ECGAssess-main.zip`. It has {
        len(audit["archive_entries"])
    } ZIP entries, including 1,000 `set-a/*.txt` waveforms, two XLSX workbooks, five PPTX annotation decks, two READMEs, two Python source files, a compiled cache, an executable and one GUI screenshot. Nothing was downloaded, cloned, or extracted as waveform files. An existing illustration from the annotation deck is retained as `step5-ecgassess-annotation-display.png` to document the displayed lead-name conflict.

The audit JSON records **every exact ZIP member, size, CRC, all annotation slide titles, the two README texts, all mapped source headers and their hashes**. The observed hierarchy is:

```text
ECGAssess-main/
  Annotation/
    Annotation Training Set.xlsx
    Annotation Testing Set.xlsx
    Training 50 Group I.pptx
    Training 50 Group II.pptx
    Testing 175 Group I (1).pptx
    Testing 175 Group I (2).pptx
    Testing 175 Group II.pptx
  Lists/
    RECORDS-Group I.txt
    RECORDS-Group II.txt
    Training Data Set/  [two names files, two annotation matrices]
    Testing Data Set/   [two names files, two annotation matrices]
    readme.md
  set-a/               [1,000 numeric text waveforms]
  Code/AlgorithmsV5.py, GUI V5.py, __pycache__/
  README.md, ECG Assess.exe, GUI_ECG_Assess.PNG
```

The main README claims 998 recordings, but **1,000 waveform files are locally present**. The original Challenge record-label metadata identifies 998 labeled recordings and two unlabeled records, 1054357 and 1262439. The actual ECGAssess analysis lists contain 450 different recordings, with no training/testing overlap. “Training” is retained as the published split name and called “development” here; no fitting uses it.

{
        table(
            pd.DataFrame(audit["annotation_checks"])[
                ["split", "source_group", "records", "leads", "acceptable", "unacceptable"]
            ]
        )
    }

`Lists/readme.md` defines **0 = acceptable, 1 = unacceptable**, one recording per row and one lead per column, with recording order supplied by the corresponding names file. Each workbook has sheets `Acceptable`, `Usable Acceptable`, `Unacceptable`, `Usable Unacceptable`. The two labeled sheets use the explicitly opposite convention: “Classification of Leads; 1 = accepted, 0 = not accepted”. Their inverted values match the `Usable` sheets and published text matrices in **all 5,400 cells**. Group I/II and the sheet names refer to the original Challenge recording groups; they are not per-lead truth. Group I contains some unacceptable leads and Group II contains acceptable leads.

The primary truth is the **published final matrix**, with provenance retained per cell. There are no separately identified annotator A/B sheets or consensus/adjudication documentation. The inverted copies are **not different raters**. Inter-annotator agreement, disagreements, Cohen kappa and agreement/disagreement subgroup performance are therefore unavailable, not zero. No majority vote was constructed. No unknown codes or blank selected labels were found.

The main README says classifications used the PowerPoint plots, with results in the Excel files. **Neither README, workbook text nor slide text states the expected heartbeat/QRS-identifiability wording.** An exact QRS-use criterion cannot be established locally. The annotation decks contain plot images and record/figure titles, not a labeling manual. Testing titles were checked against all 350 listed record IDs in order. No explicit 8–20 Hz annotation-display specification is present. `AlgorithmsV5.py` contains filters for its toolbox processing, which does not establish the annotation display protocol. The distributed text waveforms exactly match original source samples, so they are not a numerically filtered alternative. No annotation filter was applied to QDB.

## Mapping and signal identity

Existing source waveforms under `backend/research/datasets/challenge2011-local/nested/00-Android-set-a/Android_set-a_p0` through `p19` are reused with the existing `read_android_record` utility. They came from the existing archive under `backend/training`, whose hash is protected. Another previously extracted directory, `challenge2011-local-a5bbc12c`, and existing `Set_allset` copies also predate this study. Step 5 creates no new signal copies and performs no extraction.

For every labeled record: the names-file ID, raw/XML filename, XML lead labels and sampling frequency, decoded sample count, and the ECGAssess text index column are checked. Each text column matches its **same-position original waveform with maximum absolute difference exactly 0**. The exact float64 numerical waveform hash and correlation are exported per lead. Correlation is undefined for constant signals; exact sample equality still verifies identity. Original short-array and CSV bytes differ, so no byte-identity requirement is imposed across formats.

Annotation sheet/plot order: `I, II, III, aVF, aVR, aVL, V1, V2, V3, V4, V5, V6`.
Source XML order: `I, II, III, aVR, aVF, aVL, V1, V2, V3, V4, V5, V6`.
The fourth/fifth signals numerically match in place, while their names disagree. Swapping labels by name would silently assume which source is correct. Both columns are excluded for every record. All other columns have consistent names and exact samples. Channel indices in outputs are zero-based; annotation columns are one-based.

Development exclusions: 139 acceptable and 61 unacceptable leads. Evaluation exclusions: 485 acceptable and 215 unacceptable leads. No missing records, unsupported durations, unknown labels or other identity exclusions remain. Total published evaluation labels before these exclusions are 2,844 acceptable and 1,356 unacceptable.

## Frozen input, reuse and parity

Every included lead uses its complete **5,000 samples at 500 Hz = 10.000 seconds**, start 0, end 10, from the original Android loader. The ECGAssess README and plot axes identify microvolts. Source XML does not independently specify physical gain/unit; original integer-valued amplitudes are preserved, without an assumed gain correction. There is no resampling, normalization, cropping, amplitude change, externally added filtering or artificial 30-second construction.

The frozen QDB runtime uses the same SQI-v2 extractor and configuration: {
        json.dumps(inference["frozen_quality_config"])
    }. The Challenge2011 **feature CSV only** was reused after deterministic development checks spanning all ten included lead types (110 non-powerline feature comparisons, maximum difference {
        fmt(max(x["abs_error"] for x in inference["cache_checks"]))
    }). These are spot parity checks, not a claim of re-extracting every cached SQI. Its cached mains setting was null; the 50-Hz powerline SQI alone was recalculated for all 4,500 original leads. Other configuration fields match. All other modeled values were reused. Cache SHA-256 and each original source waveform identity are recorded.

All 4,500 predictions also pass an independent Step-3 scalar multinomial reconstruction, maximum raw-logit/probability error {
        inference[
            "maximum_manual_logit_or_probability_error"
        ]:.3g}. Runtime parity tests include original variable signals and a completely flat signal, using the actual native QDB window path. Optional Challenge2017 inference is disabled only in the test dependency injection. Its model was omitted from the study. The Challenge2011 model is never used for inference; its recording-level labels are never used as lead truth.

## Three-class breakdown and dominant Class-1 failure

{table(breakdown)}

Among evaluation unacceptable leads, **C1 = 867/1,141 (75.986%), C2 = 146/1,141 (12.796%), C3 = 128/1,141 (11.218%)**. Thus predominantly Class-2 attraction is not reproduced. Both development and evaluation show dominant Class 1; development remains descriptive only.

The unexpected major mechanism is **614 completely flat leads from 98 records**, all human-unacceptable and all predicted C1. They form {
        extra[
            "fully_flat_fraction_of_unacceptable"
        ]:.2%} of unacceptable leads. They remain in primary metrics. Zero signal power makes spectral/baseline ratios unavailable; template/detector features also often become unavailable. The frozen model imputes these exactly as designed and retains missing indicators, while the observed `longest_flat_duration_seconds = 10` extrapolates far outside the native training range (maximum {
        extra["native_training_longest_run_max_seconds"]:.5g} seconds). No flatline override was added.

Exact C1-minus-C3 contributions for these fully flat leads are:

{table(c1_ranks[["feature", "median", "mean"]])}

The longest-flat term contributes about **+4,683 raw logit units toward C1 versus C3**, dominating opposing terms. This is a failure of the frozen boundary in this domain, not evidence that the human labels are wrong. All C1 error subsets have exact contribution summaries in `step5-ecgassess-class1-contribution-ranking.csv`. There are also **253 non-fully-flat unacceptable C1 leads**, so flatlines do not explain every error. A post hoc descriptive nonflat subset still has only {
        extra["posthoc_nonflat_description"]["sensitivity"]:.2%} sensitivity and P3 AUROC {
        extra["posthoc_nonflat_description"]["auroc"]:.4f}; it does not replace the primary set.

Native softmax returns exact P3 zero in {
        extra["p3_exact_zero_by_label"]["unacceptable"]
    } unacceptable leads. Extreme logits cause numerical underflow, and these ties are retained in the requested P3 metrics. They are not rounded CSV losses. P3 median [IQR] is {
        distribution(primary["three_class_breakdown"][2]["p3_summary"])
    } in acceptable and {
        distribution(primary["three_class_breakdown"][3]["p3_summary"])
    } in unacceptable. No log-score substitute or alternate classifier is presented.

## Class-2 attraction and Step-3 baseline hypothesis

For the 146 unacceptable→C2 cases, contributions use the frozen standardized value and indicator order: `(beta2-beta3)*z`; the raw C2–C3 margin is their sum plus the intercept difference. Temperature is used only in the unchanged softmax. These are exact model terms, not SHAP values or causal feature effects. A term is relative to the frozen training mean; median terms need not sum to the median margin. Means do reconstruct the mean margin including the intercept.

{
        table(
            ranking.loc[
                ~ranking.feature.str.endswith("__missing"),
                ["feature", "median", "mean", "fraction_toward_c2"],
            ]
        )
    }

**Baseline ratio is the largest positive term**, median +15.577 and mean +17.374 raw C2–C3 logit units. Lower template median also pushes toward C2 (+4.037 median), while lower template mean pushes toward C3 (−7.122), reflecting opposing frozen conditional coefficients. Longest-flat duration (−4.764), skewness (−2.942), spectral SQI (−2.759), and detector agreement (−0.488) push toward C3 at their median contributions in this error subset. Kurtosis has a smaller positive median term (+0.494).

{table(base_groups)}

Baseline median for **all finite unacceptable** leads is 0.25578 versus 0.007175 for acceptable. It is higher in **all ten included lead types**, rather than the lower native C2→C3 direction seen in Step 4. Within records with finite values for both labels, 84/91 have a positive median baseline difference; paired median unacceptable–acceptable is +0.11497, 95% record-bootstrap interval +0.06450 to +0.17878. Baseline-ratio suppression of C3 therefore recurs in the C2 errors, but the native directional relationship does not transfer to these human labels.

The C1-group baseline median excludes 614 undefined values: finite n=253 out of 867. Its contribution median includes the frozen imputation/standardization for all 867, so these two medians describe different denominators. All missingness is exported explicitly.

## Per-lead results and within-record consistency

{
        table(
            leads[
                [
                    "lead_name",
                    "n_acceptable",
                    "n_unacceptable",
                    "sensitivity",
                    "specificity",
                    "auroc",
                    "unacceptable_c1_rate",
                    "unacceptable_c2_rate",
                    "unacceptable_c3_rate",
                    "median_unacceptable_p3",
                ]
            ]
        )
    }

aVR/aVF rows have zero analyzed counts because they are excluded, not because their labels are absent. Their annotation-column exclusion counts are 247/103 acceptable/unacceptable for aVF and 238/112 for aVR. The CSV also exports C1/C2/C3 rates for acceptable and all leads, and all excluded counts. Every included lead has both labels with at least 93 unacceptable and 213 acceptable observations; each per-lead AUROC is reported descriptively. Sensitivity ranges from **6.45% (I)** to **16.67% (III)**. Lead III has particularly low specificity, **60.17%**, while V6 is **94.12%**. AUROC is below 0.224 in every included lead. No single included lead rescues aggregate discrimination.

{
        table(
            leads.loc[
                leads.analysis_status == "included",
                ["lead_name", "acceptable_baseline_median", "unacceptable_baseline_median"],
            ]
        )
    }

In **122 records** containing both labels among the included leads, unacceptable median P3 is higher in only **44/122 (36.07%)**, with zero exact median ties. The paired difference (unacceptable minus acceptable median P3) is **−7.1953e−7 [−0.0095080, +0.0342689]**. All per-record values and counts are in `step5-ecgassess-within-record.csv`. This within-record control partially holds person/acquisition/rhythm constant but cannot control lead morphology and does not establish patient independence.

## All modeled SQIs, missingness and individual discrimination

Entries below are median [25th, 75th percentile], with finite n. Acceptable total n=2,359; unacceptable total n=1,141. Undefined values are omitted only from descriptive feature summaries, never from the primary inference population. No missing value is interpreted as good quality. AUPRCs on finite subsets have their own prevalence and cannot be compared directly with the full-sample P3 AUPRC.

{table(pd.DataFrame(summaries))}

{
        table(
            discrimination[
                [
                    "feature",
                    "finite_n",
                    "missing_n",
                    "high_value_auroc",
                    "low_value_auroc",
                    "low_value_auprc",
                    "high_value_auprc",
                ]
            ]
        )
    }

Both fixed directions are exported for transparent description; no feature selection, cutoffs or fitted combinations are used. The directed questions use lower detector/template values as evidence for unacceptable. **Template mean and median both align strongly with human labels among available values**: low-value AUROCs 0.9523 and 0.9384, AUPRCs 0.7655 and 0.7519. They are unavailable in **787/1,141 unacceptable leads** and no acceptable leads, so these AUROCs cannot describe all unacceptable ECG. Within 75 records with both finite label-group medians, mean falls in 73/75 and median in 72/75.

**Detector agreement also aligns**, with acceptable median 0.8889 versus 0.5314 among 506 finite unacceptable leads. Low-agreement AUROC is 0.7597, AUPRC 0.5044; **635 unacceptable leads have no available detector-agreement value**. Within 88 finite paired records, the unacceptable median is lower in 70/88. Thus it is useful descriptive evidence, with weaker separation and incomplete coverage, rather than a validated QRS-usability classifier.

Spectral SQI is much lower in unacceptable finite signals (low-value AUROC 0.9498), while higher baseline ratio separates them in the opposite direction to the native C3 tendency (high-value AUROC 0.9299). Higher flat fraction/longest-flat duration describe many errors. Skewness and kurtosis are much weaker individual acceptability separators and vary with lead polarity/morphology. These comparisons assess existing features only.

Record-paired feature differences use each eligible record's median unacceptable minus median acceptable, giving one difference per record. The 2,000 fixed-seed bootstrap resamples these record differences for the median interval. Availability changes eligibility feature by feature:

{table(paired[["feature", "n", "median", "fraction_lower", "bootstrap_median_low", "bootstrap_median_high"]])}

## Comparison with the frozen Step-4 native reference

The source-comparison CSV directly reuses `step4-qdb-subject-balanced-reference.csv`, including its weighted empirical quantiles, finite-window counts and subject counts. It exports median/IQR for QDB C1/C2, window-weighted C3, equal-subject C3, and both window/equal-subject non-105 C3. Nothing is re-extracted or reweighted. Native source summaries span the original training/validation/test source partitions for descriptive comparison; they are not a new held-out test.

The following table shows medians. ECGAssess uses ordinary finite-lead quantiles; native references retain Step 4's inverse empirical-CDF quantile convention. Small convention differences are immaterial to the large shifts and are not silently harmonized.

{table(pd.DataFrame(source_table))}

Human-unacceptable finite template mean/median and near-zero skewness resemble **subject-balanced native C3 more than C2**. Detector agreement is lower than either C2 or balanced C3. The baseline ratio is much higher than C1/C2 or balanced C3, and spectral SQI is substantially lower. Kurtosis is intermediate and heterogeneous. Fully flat duration is dramatically shifted. This is a **mixed phenotype with major domain shift**, not clean native C3, clean C2, or evidence for a new classifier. Missingness further limits distribution equivalence: native finite-feature references cannot represent the many undefined external features.

## Acquisition/lead differences and what can be inferred

| Property | BUT-QDB frozen source | Challenge2011 / local ECGAssess |
| --- | --- | --- |
| Native rate | 1,000 Hz | 500 Hz |
| Leads | One channel named ECG in audited headers | 12 named standard limb/precordial leads, 10 unambiguous here |
| Duration | Long native recordings, analyzed as 10-second windows | Exactly 10 seconds for all 450 mapped records |
| Units | Headers specify uV and gain; original QDB loader converts to mV | Existing Android short-array values preserved; ECGAssess README/plot uV; XML has no gain |
| Encoding | WFDB format 16, gain/baseline in headers | Java-serialized signed 16-bit integers; text copies exactly integer-identical |
| Quantization knowledge | Header ADC-resolution field 0 leaves effective bits unknown | Container width is 16 bits; physical gain/effective ADC precision undocumented |
| Context | Step-4 source describes long-term wearable acquisition | Existing source is the mobile-phone Challenge 2011 distribution with simultaneous 12-lead ECG; XML says disposable electrodes |

No unsupported manufacturer, hardware transfer function or effective precision is inferred. The analysis cannot separate hardware, electrode contact, rhythm, lead morphology and labeling protocol as causes of distribution shift. The Step-4 report supplies the prior QDB context; this run makes no external requests.

`longest_flat_duration_seconds` detects exact equal-valued runs with unknown amplitude resolution, making quantization, flatline prevalence and sampling intervals influential. The 10-second flatline extrapolation directly explains a large frozen error mode. Even acceptable ECGAssess has median longest-flat duration 0.026 s versus about 0.004–0.005 s for native QDB C1/C2.

Both native rates support the same spectral integration bounds (5–20/0–62.5 Hz for spectral SQI, 0–0.5/0–100 Hz for baseline), and the same 4-second Welch segments give nominal 0.25-Hz bins. Therefore denominator truncation is not the explanation here. Acquisition bandwidth, low-frequency content, interference and physiology can still shift ratios. A constant unit scale cancels in these ratios; no amplitude conversion was used to force source resemblance. Signed skewness is especially sensitive to polarity, while kurtosis depends on morphology/outliers. Template correlations depend on lead shape, detected beats and template availability; the frozen mean/median coefficient opposition should not be mistaken for contradictory human-label evidence.

## Error cohorts and review packet

Four outcome definitions were fixed before waveform inspection: A unacceptable→C2, B unacceptable→C3, C acceptable→C3, D acceptable→C1. Within each, SHA-256 of `step5-v1|record_id|lead_name` gives a stable order, tie-broken by ID/name. Each cohort contains 20 cases and is invariant to row permutation. `error-cohorts.csv` retains reference label, record, lead, P1/P2/P3, class, all SQIs, margin, every exact contribution and top five signed contributors. `logit-errors.csv` contains **all 146** unacceptable→C2 errors, not only the small cohort.

The optional [raw waveform packet](step5-ecgassess-review-packet/index.html) contains {
        n_panels
    } panels, the first six cases from each saved cohort. It shows the full raw interval with automatic per-panel vertical scale, published human label, class, P3 and key SQIs. Labels were never changed. These cohorts do not include the dominant unacceptable→C1 class; that newly observed mechanism is separately quantified above and in the supplemental contribution output. No appearance-based selection or new human rating was made.

## Answers and next research step

1. **Mapping:** 5,400 sample-array matches; 4,500 unambiguous labeled leads analyzed, 900 excluded for aVR/aVF identity conflict.
2. **Evaluation:** 3,500 leads from 350 records, 2,359 acceptable / 1,141 unacceptable.
3. **Sensitivity:** 11.218% (record-clustered 95% CI 7.732–15.006%).
4. **Specificity:** 81.942% (79.262–84.357%).
5. **P3:** AUROC 0.19036, AUPRC 0.29888. Ranking in the specified direction is poor, not evidence for selecting an inverse score.
6. **Unacceptable C1/C2/C3:** 75.986% / 12.796% / 11.218%.
7. **Class-2 attraction:** present in 146 errors but not predominant; the Step-3 population-level expectation is not confirmed.
8. **C2 error drivers:** baseline ratio is the leading positive C2–C3 term, followed by template median; opposing terms include template mean, longest-flat duration, skewness and spectral SQI.
9. **Baseline suppression:** confirmed in C2 errors; higher baseline in human-unacceptable leads opposes the Step-4 native C2→C3 direction. The much larger C1 flatline failure has a different mechanism.
10. **Templates:** both lower in human-unacceptable leads, supporting Step-4 directional findings among finite values, with major unavailable-value coverage limits.
11. **Detector agreement:** lower in human-unacceptable finite values and usually lower within records; unavailable in 635 unacceptable leads.
12. **Lead variation:** no included lead shows useful P3 ranking in the specified direction. III has the highest sensitivity but the lowest specificity; I has the lowest sensitivity. aVR/aVF remain uninterpretable.
13. **Within recording:** higher unacceptable median P3 in only 44/122 records (36.07%).
14. **Native comparison:** template/skewness features partially resemble subject-balanced C3; baseline, spectral and flatline distributions show large shifts. No clean class equivalence.
15. **Main issue:** a combination of frozen boundary/coefficient extrapolation, feature availability/flatline representation, lead/acquisition shift and unresolved label-target/protocol mismatch. Evidence cannot assign a single causal explanation.
16. **Enough evidence:** enough independent published lead-label evidence to justify a future redesign investigation and explicit flatline/missingness requirements. **Not enough to freeze a new BUT-QDB Class-3 target, choose new features/thresholds, train on ECGAssess, or claim a deployable human-QRS-usability model.** Human annotation independence and exact target protocol need clarification, with additional acquisition-diverse labeled records.
17. **Step 6 recommendation:** a separately authorized target/annotation and failure-mode study: resolve the aVR/aVF provenance conflict and exact ECGAssess annotation criterion/display; obtain record-diverse expert QRS-usability adjudication on original signals across both domains; predefine flatline and unavailable-feature behavior and a held-out validation protocol; investigate coefficient extrapolation and the opposing template terms before proposing any model redesign. This report does not implement Step 6.

## Verification and reproducibility

The evaluator is `backend/research/step5_ecgassess_validation.py` with separate `--phase audit`, `infer`, `analyze` stages. Each stage refuses to replace an existing completed output. The report/packet stage is `backend/research/step5_ecgassess_report.py --phase report`; `--phase verify` checks the final saved artifacts and hashes. Run from backend using the existing `.venv/Scripts/python.exe`. Existing outputs are the reproducible frozen evaluation record; do not rerun previous experiments or remove protected files.

Targeted tests cover workbook/list inversion, split preservation, complete source-shard inventory, exact mapping and exclusion, binary decision mapping, record-bootstrap multiplicities (including explicit-replication parity and tied scores), deterministic cohorts, native runtime parity including flatlines, exact contribution reconstruction, within-record grouping, metrics/CI reconciliation, direct Step-4 reference reuse, missing provenance and evaluation slide-title IDs. No browser tests or frontend builds were run. Final results and SHA-256 manifests are in `step5-ecgassess-verification.json` and the before/after preservation manifests.

**No retraining, recalibration, threshold changes, model changes, runtime changes, frontend changes, or changes to Steps 1, 2, 3 or 4. No downloads or waveform duplication. Step 6 was not started.**
"""
    with v.output("report.md").open("x", encoding="utf-8") as stream:
        stream.write(text)
    print(f"Report and {n_panels} raw panels created", flush=True)


def verify():
    after = v.protect()
    v.write_json("preservation-after.json", after)
    suites = list(ET.parse(v.output("targeted-tests.xml")).getroot().iter("testsuite"))
    v.require(
        all(int(s.attrib.get("failures", 0)) == int(s.attrib.get("errors", 0)) == 0 for s in suites),
        "Targeted tests failed",
    )
    frame = v.csv("predictions.csv")
    model = v.read(v.MODEL)
    p = v.frozen_probabilities(model, frame.to_dict("records"))
    _, _, _, logits = v.feature_space(frame, model)
    max_p_error = np.max(np.abs(p - frame[["p1", "p2", "p3"]].to_numpy()))
    max_logit_error = np.max(np.abs(logits - frame[["logit1", "logit2", "logit3"]].to_numpy()))
    v.require(max_p_error <= 1e-12 and max_logit_error < 1e-10, "Final parity failure")
    packet_dir = v.output("review-packet")
    from PIL import Image

    panels = sorted(packet_dir.glob("*.png"))
    for path in panels:
        with Image.open(path) as im:
            im.verify()
    v.require(len(panels) == 24, "Wrong packet size")
    outputs = {
        p.relative_to(v.REPORTS).as_posix(): v.digest(p)
        for p in v.REPORTS.rglob("*")
        if p.is_file()
        and (p.name.startswith(v.PREFIX) or v.PREFIX + "review-packet" in p.parts)
        and p != v.output("verification.json")
    }
    models = {
        p.name: v.digest(p)
        for p in [
            v.MODEL,
            v.MODEL.parent / "challenge2011-sqi-v2-research.json",
            v.MODEL.parent / "challenge2017-noise-sqi-v1.json",
        ]
    }
    v.write_json(
        "verification.json",
        {
            "passed": True,
            "protected_file_count": len(after),
            "all_frozen_hashes_unchanged": True,
            "model_sha256": models,
            "targeted_tests": {"passed": sum(int(s.attrib["tests"]) for s in suites), "failed": 0},
            "saved_prediction_rows": len(frame),
            "all_probability_parity_max_error": max_p_error,
            "all_logit_reconstruction_max_error": max_logit_error,
            "packet_pngs_verified": len(panels),
            "output_sha256": outputs,
            "implementation_sha256": {
                p.relative_to(v.ROOT).as_posix(): v.digest(p)
                for folder, pattern in [
                    (v.ROOT / "backend/research", "step5_*.py"),
                    (v.ROOT / "backend/tests", "test_step5*.py"),
                ]
                for p in folder.glob(pattern)
            },
            "no_retraining": True,
            "no_recalibration": True,
            "no_threshold_changes": True,
            "no_model_changes": True,
            "no_runtime_changes": True,
            "no_frontend_changes": True,
            "no_step1_changes": True,
            "no_step2_changes": True,
            "no_step3_changes": True,
            "no_step4_changes": True,
            "no_downloads": True,
            "no_waveform_duplication": True,
            "no_step6_implementation": True,
            "limitations": [
                "aVR/aVF annotation/source names conflict; 900 leads excluded",
                "Exact QRS criterion, annotation filter and consensus/adjudication undocumented locally",
                "No individual rater or patient IDs",
                "Cache parity is sampled, inference parity is exhaustive",
                "Finite-feature discrimination excludes unavailable observations; primary metrics include them",
            ],
        },
    )
    print(
        f"Verified: {len(after)} protected hashes unchanged, {len(frame)} predictions, {len(panels)} PNGs",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=["report", "verify"])
    args = parser.parse_args()
    {"report": report, "verify": verify}[args.phase]()
