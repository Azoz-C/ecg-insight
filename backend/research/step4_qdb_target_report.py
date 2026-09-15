"""Evidence-focused narrative for the frozen Step-4 target audit."""

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from research.step4_qdb_target_audit import REPORTS, clean, stats, write_csv


def fmt(value):
    if value is None or pd.isna(value):
        return "unavailable"
    if isinstance(value, (int, np.integer)):
        return str(value)
    return f"{value:.5g}" if isinstance(value, (float, np.floating)) else str(value)


def md_table(frame):
    return (
        "| "
        + " | ".join(map(str, frame.columns))
        + " |\n| "
        + " | ".join(["---"] * len(frame.columns))
        + " |\n"
        + "\n".join(
            "| " + " | ".join(fmt(v).replace("|", "/").replace("\n", " ") for v in row) + " |"
            for row in frame.itertuples(index=False, name=None)
        )
        + "\n"
    )


def build_report(
    source,
    selected,
    selected_stress,
    severe,
    summary,
    within,
    direction,
    reference,
    phenotypes,
    distances,
    coverage,
    acquisition,
    documentation,
    model,
    split,
    packet,
):
    c3 = source[source.quality_class == 3]
    subjects = sorted(c3.subject_id.unique())
    counts = c3.groupby("subject_id").size()
    subjects_table = summary[(summary.native_class == 3) & (summary.feature == "baseline_wander_ratio")][
        ["subject_id", "partition", "windows", "annotated_seconds", "retained_seconds"]
    ].copy()
    subjects_table["selected_c3"] = subjects_table.subject_id.map(
        selected[selected.quality_class == 3].groupby("subject_id").size()
    )
    subjects_table["balanced_weight"] = 1 / len(subjects)
    ref3 = reference[(reference.native_class == 3) & ~reference.exclude105]
    major = [
        "baseline_wander_ratio",
        "detector_agreement_sqi",
        "spectral_sqi",
        "template_correlation_mean",
        "template_correlation_median",
        "skewness_sqi",
        "kurtosis_sqi",
        "powerline_ratio",
        "longest_flat_duration_seconds",
    ]
    feature_subjects = summary[(summary.native_class == 3) & summary.feature.isin(major)].pivot(
        index="subject_id", columns="feature", values="median"
    )
    baseline = summary[(summary.native_class == 3) & (summary.feature == "baseline_wander_ratio")][
        ["subject_id", "median", "q25", "q75"]
    ]
    all_direction = direction[direction.scope == "all_retained"].set_index("feature")
    matched_direction = direction[direction.scope == "matched_audit"].set_index("feature")
    direction_table = pd.DataFrame(
        [
            {
                "feature": f,
                "all subjects decreasing": all_direction.loc[f, "subjects_decreasing"],
                "matched subjects decreasing": matched_direction.loc[f, "subjects_decreasing"],
                "all subjects increasing": all_direction.loc[f, "subjects_increasing"],
                "median C3-C2": all_direction.loc[f, "median_within_subject_difference"],
            }
            for f in model["feature_list"]
        ]
    )
    coefficient_table = direction[direction.scope == "all_retained"][
        [
            "feature",
            "model_c2_minus_c3_coefficient",
            "expected_toward_c3",
            "subjects_supporting",
            "subjects_opposing",
        ]
    ]
    train_counts = split["partitions"]["train"]["class_distribution"]
    total_train = sum(train_counts.values())
    weights = {c: total_train / (3 * n) for c, n in train_counts.items()}
    intercept = model["intercepts"][1] - model["intercepts"][2]
    prior_log_ratio = np.log(train_counts["2"] / train_counts["3"])
    template_gap = summary[(summary.native_class == 3) & (summary.feature == "template_median_minus_mean")][
        ["subject_id", "median", "q25", "q75"]
    ]
    flat_rows = []
    for (subject, cls), group in source[source.subject_id.isin(subjects)].groupby(
        ["subject_id", "quality_class"]
    ):
        mask = (group.flat_fraction > 0) | (group.clipping_fraction > 0) | (group.longest_clipped_run > 0)
        flat_rows.append(
            {
                "subject_id": subject,
                "native_class": cls,
                "windows": len(group),
                "flat_positive": int((group.flat_fraction > 0).sum()),
                "clipping_positive": int((group.clipping_fraction > 0).sum()),
                "longest_clipped_positive": int((group.longest_clipped_run > 0).sum()),
                "any_positive": int(mask.sum()),
                "any_positive_fraction": mask.mean(),
                "sum_window_flat_seconds": 10 * group.flat_fraction.sum(),
                "sum_window_clipping_seconds": 10 * group.clipping_fraction.sum(),
            }
        )
    flat = pd.DataFrame(flat_rows)
    write_csv("step4-qdb-flat-clipping-audit.csv", flat)
    # Correlations describe disagreement between distinct detector-based proxies; no p-values.
    detector_rows = []
    for (noise, subject), group in severe.groupby(["noise_type", "subject_id"]):
        x, y = group.detector_agreement_sqi, group.f1
        corr = spearmanr(x, y).statistic if x.nunique() > 1 and y.nunique() > 1 else np.nan
        detector_rows.append(
            {
                "noise_type": noise,
                "subject_id": subject,
                "windows": len(group),
                "agreement_vs_reference_f1_spearman": corr,
            }
        )
    detector_correlations = pd.DataFrame(detector_rows)
    write_csv("step4-qdb-detector-within-subject-correlations.csv", detector_correlations)
    mismatch = severe[
        ((severe.detector_agreement_sqi >= 0.8) & (severe.f1 <= 0.7))
        | ((severe.detector_agreement_sqi <= 0.6) & (severe.f1 >= 0.9))
    ].copy()
    mismatch["screen"] = np.where(
        mismatch.detector_agreement_sqi >= 0.8,
        "high_agreement_low_application_f1",
        "low_agreement_successful_application_f1",
    )
    write_csv("step4-qdb-detector-discordant-cases.csv", mismatch)
    selected_summary = (
        selected_stress.groupby(["noise_type", "subset"])
        .agg(
            windows=("stress_id", "size"),
            subjects=("subject_id", "nunique"),
            median_f1=("f1", "median"),
            median_sensitivity=("sensitivity", "median"),
            median_ppv=("ppv", "median"),
            median_original_f1=("f1_original", "median"),
            median_agreement=("detector_agreement_sqi", "median"),
            predicted_c3_fraction=("qdb_class", lambda x: (x == 3).mean()),
            median_p3=("p3", "median"),
        )
        .reset_index()
    )
    write_csv("step4-qdb-selected-stress-summary.csv", selected_summary)
    distance_pivot = distances.pivot(
        index="stress_id", columns="reference", values="rms_frozen_standardized_distance"
    )
    distance_scope = selected_stress[["stress_id", "noise_type", "subset"]].set_index("stress_id")
    distance_scope["closer_to_c3_than_c2_all_balanced"] = (
        distance_pivot.C3_all_subjects_balanced_centroid < distance_pivot.C2_all_subjects_balanced_centroid
    )
    distance_scope["closer_to_c3_than_c2_non105_balanced"] = (
        distance_pivot.C3_non105_balanced_centroid < distance_pivot.C2_non105_balanced_centroid
    )
    distance_summary = distance_scope.groupby(["noise_type", "subset"]).mean().reset_index()
    write_csv("step4-qdb-distance-summary.csv", distance_summary)
    spectral_stress = selected_stress.groupby(["noise_type", "subset"])[major].median().reset_index()
    native_prob = (
        summary[(summary.native_class == 3) & summary.feature.isin(["p1", "p2", "p3"])]
        .pivot(index="subject_id", columns="feature", values="median")
        .reset_index()
    )
    native_prob = native_prob.merge(
        summary[(summary.native_class == 3) & (summary.feature == "p3")][
            ["subject_id", "predicted_class3_fraction"]
        ],
        on="subject_id",
    )
    native_c3_dist = (
        phenotypes.groupby("subject_id")
        .wasserstein_frozen_training_sd.mean()
        .rename("mean_marginal_W1_in_frozen_SD")
        .reset_index()
    )
    acquisition_behaviors = []
    cached = pd.read_csv(
        REPORTS / "step4-qdb-step2-native-beat-metrics.csv",
        dtype={"subject_id": str},
        float_precision="round_trip",
    )
    for label, frame in (
        ("QDB_all", source),
        ("QDB_C3", c3),
        ("MIT_original", cached[cached.noise_type == "original"]),
        ("MIT_ma_minus6", cached[cached.noise_type == "ma"]),
        ("MIT_em_minus6", cached[cached.noise_type == "em"]),
    ):
        for f in (
            "longest_flat_duration_seconds",
            "flat_fraction",
            "clipping_fraction",
            "powerline_ratio",
            "baseline_wander_ratio",
        ):
            acquisition_behaviors.append({"population": label, "feature": f, **stats(frame[f])})
    acquisition_behavior = pd.DataFrame(acquisition_behaviors)
    write_csv("step4-qdb-acquisition-feature-behavior.csv", acquisition_behavior)
    qdb_flat = source.longest_flat_duration_seconds.quantile([0.01, 0.99]).to_numpy()
    mit_original = cached[cached.noise_type == "original"]
    outside = (
        (mit_original.longest_flat_duration_seconds < qdb_flat[0])
        | (mit_original.longest_flat_duration_seconds > qdb_flat[1])
    ).mean()
    # These categories grade descriptive evidence in this cache, not statistical confidence.
    evidence = [
        {
            "category": "A",
            "question": "Is subject 105 representative of native Class 3?",
            "strength": "not supported",
            "finding": "Its extremely low baseline ratio, relatively preserved median template correlation, and high kurtosis do not span the other subjects. Some features reproduce in 114; the phenotype is neither unique nor general.",
        },
        {
            "category": "B",
            "question": "Which C2-to-C3 changes reproduce?",
            "strength": "strong evidence",
            "finding": "Both template correlations decrease in all seven subjects in full and matched analyses. Spectral SQI decreases 7/7 full and 6/7 matched. Directional evidence is descriptive; 113 has two C3 windows.",
        },
        {
            "category": "C",
            "question": "Are apparent C3 properties dominated by subject 105?",
            "strength": "strong evidence",
            "finding": "Window weighting greatly lowers the apparent baseline center and raises median-template correlation, spectral SQI and kurtosis. 114 shares several characteristics; not exclusive to 105.",
        },
        {
            "category": "D",
            "question": "Is baseline ratio a robust C2/C3 discriminator?",
            "strength": "moderate evidence",
            "finding": "A decrease reproduces 6/7 full and 7/7 matched, but absolute C3 levels vary greatly and 111 reverses in the full analysis. Direction supported; universal near-zero target and coefficient magnitude are not established.",
        },
        {
            "category": "E",
            "question": "Does detector agreement reliably track native C2-to-C3?",
            "strength": "moderate evidence",
            "finding": "Decreases 6/7 in both analyses, with different exceptions (122 full, 113 matched). High agreement can coexist with degraded application detection; insufficient as a stand-alone usability proxy.",
        },
        {
            "category": "F",
            "question": "Are template correlations consistent?",
            "strength": "strong evidence",
            "finding": "Both decrease across all subjects. Mean and median have different distributional behavior; their opposing conditional coefficients cannot be read as two separate quality truths.",
        },
        {
            "category": "G",
            "question": "Do severe ma/em resemble balanced native C3?",
            "strength": "moderate evidence",
            "finding": "Partial feature-space resemblance and morphology degradation coexist with markedly larger baseline ratios and heterogeneous objective detection. Distance is not an expert target label.",
        },
        {
            "category": "H",
            "question": "Do acquisition differences affect features?",
            "strength": "moderate evidence",
            "finding": "Sampling/gain and exact-equality run behavior differ materially. A hardware cause of subject 105's spectral phenotype cannot be isolated without controlled acquisition evidence.",
        },
        {
            "category": "I",
            "question": "Enough evidence to define improved C3 training labels now?",
            "strength": "insufficient data",
            "finding": "The intended human QRS-detectability construct is clear; new stress quality labels and a reproducible cross-subject adjudication mapping are absent.",
        },
    ]
    concept = pd.DataFrame(
        [
            [
                "Native consensus class",
                "direct expert quality target",
                "direct expert quality target",
                "can reflect artifacts",
                "annotation coverage and selection",
                "Use the supplied label; do not overwrite",
            ],
            [
                "Reference-based application F1 / sensitivity / PPV",
                "not measured directly",
                "one algorithm's outcome",
                "affected by artifacts",
                "annotated beat types and detector",
                "Not expert QDB quality truth",
            ],
            [
                "XQRS/GQRS agreement",
                "indirect",
                "agreement proxy",
                "normalization/filter/detection effects",
                "sampling and rhythms",
                "Shared errors remain possible",
            ],
            [
                "Template mean / median correlation",
                "beat consistency proxy",
                "depends on chosen peaks",
                "alignment/filter sensitivity",
                "morphology and rhythm distribution",
                "Not detailed P-QRS-T adjudication",
            ],
            [
                "Spectral SQI",
                "relative QRS-band energy",
                "indirect",
                "frequency-dependent noise",
                "acquisition and source spectrum",
                "Low value is not a label",
            ],
            [
                "Baseline / powerline ratios",
                "spectral artifact measures",
                "indirect",
                "low-frequency/mains content",
                "device response and selected mains band",
                "Not human QRS visibility",
            ],
            [
                "Skewness / kurtosis",
                "amplitude distribution proxies",
                "indirect",
                "polarity/outliers/noise",
                "rhythms and acquisition",
                "No universal quality direction",
            ],
            [
                "Flat/clipping fractions",
                "sustained plateau flags",
                "possible loss of information",
                "proxy; rails unknown",
                "encoded quantization/threshold duration",
                "Rare here; do not infer hardware clipping",
            ],
            [
                "Longest exact flat duration",
                "no direct morphology test",
                "weak proxy",
                "equal-value runs",
                "sampling/encoded precision",
                "Short runs are not sustained flatline",
            ],
            [
                "Frozen P1/P2/P3 and logits",
                "learned model output",
                "learned model output",
                "reflect fitted SQIs",
                "training subject concentration",
                "Separate from labels and detection outcomes",
            ],
        ],
        columns=[
            "measure",
            "morphology",
            "QRS detectability",
            "acquisition artifact",
            "dataset-specific behavior",
            "limit",
        ],
    )
    write_csv("step4-qdb-target-concept-matrix.csv", concept)
    result = {
        "step": 4,
        "purpose": "Target-definition and data audit only",
        "source_documentation": documentation,
        "evidence_separation": {
            "A": "Native expert/consensus quality labels",
            "B": "Reference-based algorithmic detection",
            "C": "Frozen model predictions",
            "D": "Descriptive waveforms/SQIs",
        },
        "native_population_windows": len(source),
        "class3_windows": len(c3),
        "class3_subjects": subjects,
        "class3_subject_counts": counts.to_dict(),
        "subject105_window_weight": counts["105"] / len(c3),
        "subject105_balanced_weight": 1 / len(subjects),
        "native_selected_windows": len(selected),
        "native_selected_class_counts": selected.quality_class.value_counts().to_dict(),
        "sampling": "15 temporal-grid C3 windows per subject where available, 2 for 113; nearest unused same-record C2 favored, then same-subject; up to 3 C1 controls. No model probability criterion.",
        "balanced_reference": "Within each class, equal mass per subject and equal mass per finite window within subject. Quantiles are inverse weighted ECDF; window reference uses the same convention. Feature-specific missing subjects are reported. Descriptive only, no runtime use.",
        "subject_class3_summary": subjects_table.to_dict("records"),
        "direction_consistency": direction.to_dict("records"),
        "reference_comparison": ref3.to_dict("records"),
        "class3_subject_median_features": feature_subjects.reset_index().to_dict("records"),
        "subject105_distances": native_c3_dist.to_dict("records"),
        "intercept": {
            "c2_minus_c3": intercept,
            "raw_z0_pairwise_odds": np.exp(intercept),
            "calibrated_z0_pairwise_odds": np.exp(intercept / model["temperature"]),
            "training_counts": train_counts,
            "balanced_class_weights": weights,
            "unweighted_empirical_log_c2_c3_ratio": prior_log_ratio,
            "interpretation": "Fitted offset at standardized z=0; not a literal population prior. Subject concentration survives balanced class weights. Attribution to prevalence versus correlated feature geometry cannot be causally resolved without a refit, which is forbidden here.",
        },
        "stress_selection_strata": {
            "objective_failure": "sensitivity <=0.70 OR PPV <=0.70, AND matched 10s F1 decline >=0.15",
            "successful_control": "sensitivity >=0.90 AND PPV >=0.90, AND F1 decline <=0.05",
            "rule": "Predeclared descriptive sampling strata, NOT QDB class thresholds. Stable SHA256 ordering, one per subject within noise/subset, cap 10; no lowest-F1 ranking.",
        },
        "stress_coverage": coverage,
        "stress_selected_subjects": selected_stress.subject_id.nunique(),
        "stress_selected_summary": selected_summary.to_dict("records"),
        "stress_distance_summary": distance_summary.to_dict("records"),
        "detector_discordance_counts": mismatch.groupby(["noise_type", "screen"])
        .size()
        .rename("windows")
        .reset_index()
        .to_dict("records"),
        "detector_discordance_screen": "Illustrative high agreement >=0.8 with F1 <=0.7; low agreement <=0.6 with F1 >=0.9. No native label mapping.",
        "detector_limit": "Only XQRS/GQRS counts/matches, not their full timestamps, are cached. Application detector timestamps are cached from 30s runs. Cannot prove both internal detectors are wrong against reference or attribute errors to either.",
        "flat_clipping": flat.to_dict("records"),
        "template_gap": template_gap.to_dict("records"),
        "acquisition": {
            "records": acquisition.to_dict("records"),
            "behavior": acquisition_behavior.to_dict("records"),
            "original_mit_fraction_outside_qdb_flat_1_99_percentiles": outside,
            "qdb_flat_1_99_seconds": qdb_flat.tolist(),
            "primary_resampling": False,
            "powerline_band": "Native and stress native-window features both use 50 Hz; a 50 Hz ratio in MIT-BIH is not a US 60 Hz mains measurement.",
            "causal_limit": "Same observed fs/encoded gain does not establish identical effective device filters or electrode behavior; no controlled acquisition intervention performed.",
        },
        "target_concept_matrix": concept.to_dict("records"),
        "evidence_categories": evidence,
        "step5_gate": {
            "option": "D",
            "recommendation": "More independently labeled Class-3 data required first",
            "reason": "Expert QRS usability across independent subjects and acquisition types must be established before choosing reweighting, binary target or feature redesign. Use blinded packet as a pilot, then obtain more independent subjects; 24 panels cannot define a new validated target.",
            "implemented": False,
        },
        "human_review_packet": packet,
        "limitations": [
            "Only seven native C3 subjects; 113 contributes two windows. Equal weight does not create information.",
            "All-source descriptive comparisons reuse train/validation/test labels; no new held-out evaluation claim.",
            "Same-subject matching reduces between-subject confounding. Nearest C2 controls are often hours away for 105 and 122, so temporal conditions remain uncontrolled there.",
            "Cached native SQIs lack full templates, beatwise correlations and internal detector timestamps; mechanisms remain hypotheses.",
            "No expert review of stress signals was performed. One application's F1 is not the QDB label.",
            "24-case packet is a selected pilot, not a prevalence sample or sufficient independent labeling dataset.",
        ],
    }
    sections = []
    sections.append(
        "# Step 4: Subject-diverse QDB Class-3 target / phenotype audit\n\n"
        "**Decision gate: D — obtain more independently labeled Class-3 data first. Step 5 was not started.** "
        "The source target is human QRS detectability. This audit does not create expert labels, train, recalibrate, change thresholds or alter features/runtime.\n\n"
        "Subject 105 does not represent the full observed Class-3 phenotype. However, lower baseline ratio is **not merely a subject-105 association**: it reproduces within most subjects and all seven matched subsets. Its near-zero pooled level is heavily concentration-driven. "
        "Both template correlations decline across all subjects despite opposing frozen conditional coefficients. Severe stress has partial C3 resemblance, but includes both algorithmic failures and successful detection; it has no expert QDB label.\n"
    )
    sections.append(
        "## Evidence identity and source definitions\n\n"
        "Keep four axes separate: **A native QDB consensus label; B reference-based application detector outcome; C frozen prediction; D descriptive waveform/SQI**. No F1 cutoff is a QDB class definition.\n\n"
        "Local evidence: `docs/BUT_QDB_RESEARCH.md`, all retained feature/split/label metadata, archive headers, the fourth CSV triplet and `ann_reader.m`. "
        "The archive has no full clinical labeling manual or class-definition prose. The local reader establishes four inclusive sample triplets but does not itself establish annotator roles. "
        "The [official BUT-QDB source](https://physionet.org/content/butqdb/1.0.0/) was checked as a clearly separated supplement: it explicitly describes three experts and consensus. "
        "Class 1 permits reliable waveform-boundary interpretation; Class 2 retains reliable QRS detection despite unreliable detailed fiducial measurements. Its exact Class-3 wording is: "
        "“QRS complexes cannot be detected reliably and the signal is unsuitable for any analysis.” "
        "This supplies the intended concept, not a validated algorithmic-F1 mapping or our future review protocol. All 31,557 cached window labels were checked against the retained consensus intervals.\n"
    )
    sections.append(
        "## Subject coverage and deterministic selection\n\n" + md_table(subjects_table) + "\n"
        f"All {len(source):,} native features are reused for descriptive statistics. The compact set contains {len(selected)} windows: 92 C3, 92 matched C2, 20 C1. "
        "C3 windows span deterministic evenly spaced temporal ranks. Each C2 is the nearest unused same-record window where possible; same subject takes priority. Matching gaps and identities are exported. All matches use the same recording, but C2 median/max start gaps are 24,470/47,410 seconds for 105 and 29,040/29,380 seconds for 122. Other subjects have C2 median gaps of 40–410 seconds. Thus these are nearest-available controls, often hours away, not uniformly neighboring regions. "
        "C1 is a smaller matched control set. Selection never sees model probabilities. Input-order permutation checks give identical selections.\n\n"
        f"Subject 105 contributes {counts['105'] / len(c3):.2%} of retained C3 and 97.39% of training C3. Its reference weight is now **1/7 = {1 / 7:.2%}**. "
        "Raw selected counts are 15/92 = 16.30%, because subject 113 has only two; the explicit audit weights still assign each subject 1/7. "
        "Subject 113's 20 retained seconds are weak evidence about its phenotype. Subjects/samples are not independent replicates within recordings. IDs are dataset-local: QDB 100 and MIT-BIH 100 are not the same person.\n"
    )
    sections.append(
        "## Subject-specific Class-3 phenotype\n\n"
        "The summary CSV gives median, IQR, extrema, missingness, annotated duration, retained duration and frozen P1/P2/P3 for every SQI and subject. These are medians of window-level features, not beat-level adjudication.\n\n"
        + md_table(feature_subjects[major[:5]].reset_index())
        + "\n"
        + md_table(native_prob)
        + "\n"
        "Probabilities are summarized separately and their medians need not sum to one. The native labels remain unchanged regardless of frozen argmax. "
        "Pairwise marginal Wasserstein distances use the frozen training SD for scale; averaging across the 12 modeled SQIs gives the following simple distribution distance from 105. "
        "Missingness differences are separately exported; this distance does not represent expert similarity or independence.\n\n"
        + md_table(native_c3_dist)
    )
    sections.append(
        "## Baseline-ratio investigation\n\n" + md_table(baseline) + "\n"
        "105 and 114 have especially small C3 baseline ratios; 111 is very different. The full C2→C3 median differences are negative in 6/7 subjects, with 111 positive. "
        "Nearest-region matching makes the differences negative in 7/7, including 111. Thus lower baseline ratio has cross-subject directional support, while a universal near-zero Class-3 signature does not. "
        "This observational audit supports the sign of the +10.00093 standardized C2−C3 coefficient in most subjects, but cannot validate its magnitude or dominance.\n\n"
        "The unchanged feature is Welch power in 0–0.5 Hz divided by 0–100 Hz power, with 4-second Hann segments, 50% overlap and constant detrending. "
        "Both 1000 Hz and 360 Hz acquisitions exceed the 200 Hz needed for the same upper integration bound, and both use nominal 0.25 Hz bins. "
        "The primary ratio is evaluated on input ECG, before application filtering; template-only high-pass filtering does not feed it. "
        "A constant voltage scale multiplies numerator and denominator equally and cancels; mean removal removes DC. Low ratio can reflect weak low-frequency energy or abundant denominator energy, including nonphysiological content. "
        "It cannot be interpreted as a physiological marker of invisible QRS.\n\n"
        "The public source identifies one device family, Faros 180; native headers establish sampling/gain but not device transfer functions, per-session settings or effective ADC resolution. "
        "The native tables cannot separate hardware, electrode contact, recording context, physiology and annotation selection as causes of 105's spectral phenotype. "
        "A source/acquisition phenotype is plausible; its precise mechanism is **insufficient data**, not demonstrated hardware causation.\n"
        "\nThe 24 saved review arrays received a small descriptive Welch PSD check; the three spectral ratios reproduce their cached values within 1e-12, with no primary features replaced. In the selected 105 C3 panel, the strongest 0.5–100 Hz bins are 16, 48 and 80 Hz. The selected 114 panel peaks at 50 Hz and has a 49–51 Hz fraction of 0.9502. These cases illustrate different spectral phenotypes despite similarly tiny baseline ratios. This is one C3 panel per subject: it does not establish how prevalent those precise frequencies are or identify their cause. The full 105/114 C3 powerline and spectral distributions are in the subject summary; 114's mean marginal distance is particularly affected by its powerline ratio.\n"
    )
    sections.append(
        "## Within-subject directions and coefficients\n\n" + md_table(direction_table) + "\n"
        "Whole-subject comparisons use all retained C2/C3; matched comparisons use the compact nearest-available pairs. Their differences expose sensitivity to recording portion; proximity remains poor for 105 and 122. "
        "The full CSV contains each subject's C2 and C3 median/IQR and C3−C2 difference, plus median paired differences for the matched set. "
        "Both template summaries decline in 7/7 under both scopes; spectral SQI declines 7/7 full and 6/7 matched. Baseline falls 6/7 full and 7/7 matched. "
        "Agreement falls 6/7 in each scope, with 122 the full-data exception and 113 the matched exception. Kurtosis falls 6/7 although its coefficient prefers increases; skewness is less universal.\n\n"
        + md_table(coefficient_table)
        + "\n"
        "Coefficients act jointly on standardized SQIs. A positive C2−C3 coefficient expects a decrease toward C3; a negative coefficient expects an increase. "
        "Correlated inputs can produce conditional signs opposing marginal changes. This is especially clear for median template correlation (0 supporting, 7 opposing) and kurtosis (1 supporting, 6 opposing). "
        "Missing-indicator coefficients are preserved: only the two template indicators are nonzero (each approximately −0.45993 in C2−C3); source missing rates are reported. "
        "The always-unavailable low-template-correlation fraction is explicitly excluded from directional claims.\n"
    )
    sections.append(
        "## Template mean versus median\n\n"
        "Both SQIs summarize Pearson correlations against an internally detected, aligned median beat template. Mean is influenced more by a minority of low/negative correlations; median describes the middle detected beat. "
        "This mathematical distinction can yield high median with much lower mean. The C3 median of each window's (median−mean) gap is:\n\n"
        + md_table(template_gap)
        + "\n"
        "105 shows a large gap, but 114 also shows it; it is not exclusive to 105. Equal-subject balancing shifts the median-template center strongly while the mean-template center barely changes. "
        "This is consistent with distinct beat-correlation distributions and multicollinearity influencing the opposing coefficients. The cached tables do not retain individual beat correlations, templates or peaks for native QDB. "
        "No new templates were computed, so a specific beat-level mechanism or detector alignment failure cannot be established from this audit.\n"
    )
    sections.append(
        "## Window-weighted versus equal-subject reference\n\n"
        + md_table(
            ref3[
                [
                    "feature",
                    "window_median",
                    "balanced_median",
                    "window_q25",
                    "window_q75",
                    "balanced_q25",
                    "balanced_q75",
                    "median_shift",
                ]
            ]
        )
        + "\n"
        "Each subject contributes equal probability mass, distributed uniformly across its finite feature observations. Weighted inverse-ECDF quantiles are used for both references; these are not medians/IQRs of seven subject medians. "
        "Subject weighting is feature-specific when data are missing, and the finite subject count is exported. Class 1/2 and non-105 references are also exported. "
        "Balancing substantially raises baseline ratio, lowers spectral SQI, kurtosis and median-template correlation, but has little effect on mean-template correlation and detector agreement centers. "
        "None of these references enters runtime classification.\n"
    )
    sections.append(
        "## Intercept, weights and geometry\n\n"
        f"The fitted raw C2−C3 intercept is **{intercept:.8f}**. At standardized z=0 it adds an offset toward C2 before feature contributions: raw P2/P3={np.exp(intercept):.3g}; "
        f"after the existing temperature, P2/P3={np.exp(intercept / model['temperature']):.3g}. This is a coordinate-specific fitted offset, not a clinical population prior. "
        "A z=0 vector need not be a realizable ECG with binary missingness indicators.\n\n"
        f"Training C1/C2/C3 counts are {train_counts['1']}/{train_counts['2']}/{train_counts['3']}; balanced weights are "
        f"{weights['1']:.5f}/{weights['2']:.5f}/{weights['3']:.5f}. Each class therefore contributes equal total fitting weight, while 105 still provides 97.39% of C3 training weight. "
        f"The unweighted empirical log(C2/C3 count) is only {prior_log_ratio:.5f}, and the balanced total-class-weight log ratio is zero. "
        "Neither equals +8.30. The offset is consistent with a fitted separating geometry under correlated, concentrated features; this audit cannot causally apportion it among geometry, regularization and data selection without refitting. "
        "No fit or intercept modification was performed.\n"
    )
    sections.append(
        "## Severe ma/em and matched objective beat metrics\n\n"
        "Full cached reference and application-detected timestamps permitted inexpensive scoring of 432 original and 864 severe 10-second windows. "
        "The 432 relevant 30-second cached result rows were independently reproduced first. Native 10-second scoring uses the existing one-to-one maximum-cardinality ±150 ms match. "
        "Both reference and detected lists are cropped to [window start+0.25, window end−0.25); peaks in the outer margins cannot match across the boundary. "
        "The 10-second scores need not sum to the 30-second score because the internal edge exclusions differ. Detection itself retains its original 30-second context. No detector inference was run.\n\n"
        "Two predeclared **sampling strata only**: objective failures have sensitivity≤0.70 or PPV≤0.70 and a matched original-window F1 decline≥0.15; successful controls have both sensitivity and PPV≥0.90 and F1 decline≤0.05. "
        "These thresholds do not define Class 3. Stable hash ordering chooses one eligible case per subject/noise/subset, capped at 10, without ranking by lowest F1 or model probability.\n\n"
        + md_table(pd.DataFrame(coverage))
        + "\n"
        + md_table(selected_summary)
        + "\n"
        f"The selected 40 severe cases cover {selected_stress.subject_id.nunique()} subjects. Both severely degraded and successful algorithmic outcomes occur at −6 dB. "
        "The complete detector/reference CSV retains all 864 severe cases to expose selection effects. No expert quality label is assigned to any stress case.\n\n"
        + md_table(
            spectral_stress[
                [
                    "noise_type",
                    "subset",
                    "baseline_wander_ratio",
                    "spectral_sqi",
                    "template_correlation_mean",
                    "template_correlation_median",
                    "detector_agreement_sqi",
                ]
            ]
        )
        + "\n"
        "Per-feature subject-balanced midrank percentiles are provided against native C1/C2/C3, including a separate non-105 reference. "
        "Raw frozen Class-1/2/3 and C2−C3 contributions for all 40 selected cases were sliced directly from Step 3. "
        "Distances use the 12 base SQIs with frozen imputation/scaling, then RMS distance to equal-subject centroids and each subject's C3 median; no new distance classifier is fitted. "
        "The fraction closer to the C3 than the C2 centroid is:\n\n" + md_table(distance_summary) + "\n"
        "These geometric comparisons show partial resemblance, not equivalence. Baseline ratios are generally much higher than the balanced C3 center; some non-105 phenotypes (especially 111) accommodate more baseline energy. "
        "Template behavior overlaps but varies, and severe examples can retain high F1. Frozen C2 preference can therefore coexist with C3 geometric similarity and poor application performance without establishing a mislabeled expert target.\n"
    )
    sections.append(
        "## Detector agreement is not reference correctness\n\n"
        + md_table(mismatch.groupby(["noise_type", "screen"]).size().rename("windows").reset_index())
        + "\n"
        "Illustrative screens are agreement≥0.8 with application F1≤0.7, and agreement≤0.6 with application F1≥0.9; all case IDs/metrics are exported. "
        "High internal agreement can coexist with poor application detection, and disagreement can coexist with successful application detection. "
        "XQRS/GQRS counts and their mutual matches are cached, but their timestamps are not. Thus the data do not prove both internal detectors are wrong against the reference. "
        "They establish divergence between proxies; shared internal errors remain a possibility. Within-subject Spearman correlations are reported descriptively, omitting constant groups. "
        "Agreement has useful native directional evidence but is insufficient as the sole QRS-usability measure.\n"
    )
    sections.append(
        "## Acquisition, exact flat runs and clipping\n\n"
        "The acquisition CSV inspects all native and selected MIT-BIH recording headers: QDB 1000 Hz, format 16, µV with encoded gain; MIT-BIH 360 Hz, format 212, 11-bit header resolution and mV. "
        "Format storage width is not effective ADC resolution: QDB's resolution field is zero/unspecified. Header gains imply encoded voltage steps but do not establish effective bit depth. "
        "MIT-BIH resolution/sampling are also corroborated by the [official source](https://physionet.org/content/mitdb/1.0.0/). "
        "No primary signals were resampled, quantized or modified; µV→mV conversion is only for waveform display.\n\n"
        + md_table(
            acquisition_behavior[acquisition_behavior.feature == "longest_flat_duration_seconds"][
                ["population", "median", "q25", "q75", "min", "max"]
            ]
        )
        + "\n"
        f"{outside:.2%} of cached original MIT-BIH windows lie outside QDB's pooled 1st–99th percentile longest-flat interval [{qdb_flat[0]:.4g}, {qdb_flat[1]:.4g}] seconds. "
        "The feature counts ≥2 identical samples, including runs far shorter than the ≥1 s sustained-flat criterion. Sampling intervals, quantization and true signal slopes all change exact-equality runs. "
        "Additive floating-point mixtures disrupt plateaus without creating a new validated quality interpretation. Constant gain alone preserves equality mathematically; quantization and acquisition response do not. "
        "These effects materially limit cross-dataset interpretation, but their individual causal contributions are not measured here.\n\n"
        + md_table(
            flat[flat.native_class == 3][
                [
                    "subject_id",
                    "windows",
                    "flat_positive",
                    "clipping_positive",
                    "any_positive",
                    "any_positive_fraction",
                ]
            ]
        )
        + "\n"
        "Only 3 of 5,224 C3 windows have any sustained flat/clipping proxy activity (one each in 105, 111 and 114); only one has sustained flat activity. C2 has none. "
        "These features explain very little retained C2/C3 discrimination. Unknown acquisition rails make observed-extrema clipping a heuristic; additive stress rarely activates it. Features were retained unchanged. "
        "Powerline features use the same 50 Hz band in native stress windows, so the MIT-BIH ratio must not be read as a 60 Hz mains measure. "
        "Skewness can respond to lead polarity and morphology; kurtosis to tails/outliers. They do not isolate QRS visibility.\n"
    )
    sections.append("## Target concept matrix\n\n" + md_table(concept))
    sections.append(
        "## Optional human review packet\n\n"
        "[Open blinded packet](step4-review-packet/index.html). It contains **24 raw 10-second PNGs**: seven native C3 subjects, their seven matched C2 cases, two C1 controls, and eight severe ma/em cases (two failures and two successful controls per artifact). "
        "Only Audit Case IDs, waveform scales and blank responses appear in the primary manifest. Native labels, source/SNR, QDB/Challenge predictions and available reference/application peaks are in the separate answer-key CSV and [annotated answer-key page](step4-review-packet/answer-key.html). "
        "The key overlays beats on the same PNGs, avoiding a second image suite. Native detector timestamps are unavailable and were not recreated. "
        "Signal appearance may still suggest source, so the packet is metadata-blinded rather than proof of perfect blinding.\n\n"
        "QRS question: **Are QRS complexes reliably identifiable throughout this 10-second ECG segment?**\n\n"
        "A. Yes, reliably identifiable; B. Partially / uncertain; C. No, not reliably identifiable.\n\n"
        "Separate morphology question: **Is detailed P-QRS-T morphology adequately interpretable?**\n\n"
        "A. Yes; B. Degraded; C. Not interpretable.\n\n"
        "These are proposed audit categories, not the established BUT-QDB protocol. No human review has been performed or fabricated, and responses must not automatically become training labels. "
        "Only 160 seconds of native ECG are retained for plots; DEFLATE requires reading intervening compressed-record bytes. The eight review mixtures are reconstructed from original/noise caches and match the original Step-2 waveform hashes exactly. "
        "All primary feature and detector analyses use caches; no full dataset extraction or stress rerun occurred.\n"
    )
    sections.append(
        "## Evidence categories and Step-5 gate\n\n" + md_table(pd.DataFrame(evidence)) + "\n"
        "**Choose D: more independently labeled Class-3 data first.** The intended human QRS-detectability concept is clear, but its reliable cross-subject operationalization is not established by these SQIs or one detector's outcomes. "
        "Missing evidence includes independent expert review of the stress cases, more native C3 subjects beyond the current concentrated source, temporal/acquisition coverage, and adjudication reliability with a documented protocol. "
        "The packet is a pilot for that work, not enough independent data itself. Only after that evidence exists should a future authorization choose subject-balanced retraining, a dedicated usability target, or feature redesign. No Step-5 action was implemented.\n\n"
        "Verification artifacts record deterministic selection, equal subject weights, original label/source identity, native-window beat rescoring, cached waveform equality, frozen probability parity and before/after protected hashes. "
        "No retraining, recalibration, threshold changes, SQI changes, runtime/frontend changes, or Step-1/2/3 changes. All frozen artifacts must pass the unchanged-hash gate before completion. "
        "Targeted checks only; no browser tests or frontend build.\n"
    )
    with (REPORTS / "step4-qdb-target-audit.md").open("x", encoding="utf-8") as f:
        f.write("\n".join(sections))
    return clean(result)
