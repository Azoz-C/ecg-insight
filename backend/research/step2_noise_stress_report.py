"""Report the measured Step-2 results without inventing acceptance thresholds."""

import pandas as pd


def fmt(value, places=3):
    return "undefined" if value is None or pd.isna(value) else f"{value:.{places}f}"


def pct(value):
    return fmt(100 * value, 1) + "%"


def measured_findings(result):
    """Interpret this completed experiment; no criteria are fed back to inference."""
    c = pd.DataFrame(result["condition_results"])
    t = pd.DataFrame(result["subject_trend_summary"])

    def condition(noise, snr):
        return c.loc[(c.noise_type == noise) & (c.snr_db == snr)].iloc[0]

    def trend(noise, metric):
        return t.loc[(t.noise_type == noise) & (t.metric == metric)].iloc[0]

    ma, em, bw = (condition(n, -6) for n in ("ma", "em", "bw"))
    original = c.loc[c.noise_type == "original"].iloc[0]
    return [
        (
            "Step 2 provides meaningful, artifact-specific evidence beyond the previous one-subject severe-noise result: "
            "the secondary Challenge warning responds across many subjects to muscle and electrode-motion corruption "
            "and tracks objective detector degradation. It does not establish uniform robustness of the full staged system "
            "across artifacts; native QDB Class-3 behavior is a major limitation."
        ),
        (
            f"A/B — Severe-noise probability and warning frequency rise at the population level for ma and em, with "
            f"some adjacent ties/reversals. From +24 to −6 dB, ma warning rate rises from {pct(condition('ma', 24).challenge_warning)} "
            f"to {pct(ma.challenge_warning)}, and em from {pct(condition('em', 24).challenge_warning)} to {pct(em.challenge_warning)}. "
            f"The bw response does not show that direction: warnings change from {pct(condition('bw', 24).challenge_warning)} "
            f"to {pct(bw.challenge_warning)}, while mean probability generally decreases across noisy levels."
        ),
        (
            f"C/D — Positive within-subject Challenge-probability trends occur in "
            f"{int(trend('ma', 'worsening_vs_challenge_probability').expected_direction_subjects)}/47 subjects for ma, "
            f"{int(trend('em', 'worsening_vs_challenge_probability').expected_direction_subjects)}/47 for em, and "
            f"{int(trend('bw', 'worsening_vs_challenge_probability').expected_direction_subjects)}/47 for bw. "
            "The result therefore holds broadly for ma/em, not uniformly for all three artifact types."
        ),
        (
            f"E — Challenge probability versus F1 has median within-subject Spearman rho "
            f"{fmt(trend('ma', 'challenge_probability_vs_f1').median_spearman)} for ma and "
            f"{fmt(trend('em', 'challenge_probability_vs_f1').median_spearman)} for em. "
            f"Mean F1 falls from {fmt(original.f1)} originally to {fmt(ma.f1)} (ma) and {fmt(em.f1)} (em) at −6 dB. "
            f"For bw, F1 remains {fmt(bw.f1)}, and {int(trend('bw', 'worsening_vs_f1').undefined_subjects)}/47 subjects have "
            "constant F1 across the six noise levels. Thus weak bw warnings are not accompanied by substantial mean QRS "
            "degradation in this filtered-detector experiment; raw spectral/baseline SQIs still register the added artifact. "
            "This does not establish preserved morphology or absence of baseline wander."
        ),
        (
            f"Native QDB Class-3 rates fail to track noise severity reliably: original {pct(original.qdb_class_3_rate)}, "
            f"then −6 dB bw/ma/em {pct(bw.qdb_class_3_rate)}/{pct(ma.qdb_class_3_rate)}/{pct(em.qdb_class_3_rate)}. "
            f"For ma, QDB P3 versus F1 has a median within-subject rho of "
            f"{fmt(trend('ma', 'qdb_p3_vs_f1').median_spearman)}, the opposite of the intended relationship. "
            "The staged system's additional warnings under ma/em are mainly supplied by Challenge `requires_review`, "
            "not a consistent increase in QDB `poor_quality`."
        ),
        (
            f"F — The secondary model is quiet on most originals ({pct(original.challenge_warning)} equal-subject "
            f"warning rate), but combined `poor_quality` is {pct(original.poor_quality)}. Several original segments in "
            "records 117, 200 and 214 have F1 1.000 while marked poor_quality. This is a QDB/QRS-outcome discrepancy, "
            "not proof of false labeling: original recordings lack independent quality labels and morphology is a separate target."
        ),
        (
            "G — Electrode motion causes the largest mean F1 loss. Subjects 217 and 228 reach F1 0.628 and 0.609 "
            "at −6 dB em, respectively, with no QDB Class-3 windows but Challenge warnings on every selected segment. "
            "These are secondary-model rescues of native QDB under-response. Residual unflagged deterioration remains: "
            "subject 115 loses 0.058 F1 and subject 234 loses 0.032 under −6 dB em, with no Challenge or QDB poor-quality "
            "warnings on their three segments. Full ranked cases and all-subject distributions accompany this report."
        ),
    ]


def table(headers, rows):
    return (
        "\n".join(
            [
                "| " + " | ".join(headers) + " |",
                "| " + " | ".join(["---"] * len(headers)) + " |",
                *["| " + " | ".join(map(str, row)) + " |" for row in rows],
            ]
        )
        + "\n"
    )


def plot_results(result):
    """A descriptive static figure; statistics come only from cached summaries."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    from research.step2_noise_stress import NOISE_TYPES, SNRS, path, require

    frame = pd.DataFrame(result["condition_results"])
    original = frame.loc[frame.noise_type == "original"].iloc[0]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharex=True, layout="constrained")
    panels = [
        ("challenge_probability", "Challenge severe-noise probability"),
        ("challenge_warning", "Challenge warning rate"),
        ("qdb_class_3_rate", "QDB Class-3 native-window rate"),
        ("f1", "Main R-peak detector F1"),
    ]
    colors = {"bw": "#1b9e77", "ma": "#d95f02", "em": "#7570b3"}
    for ax, (metric, title) in zip(axes.flat, panels, strict=True):
        for noise in NOISE_TYPES:
            g = frame.loc[frame.noise_type == noise].set_index("snr_db").loc[list(SNRS)]
            ax.plot(range(6), g[metric], marker="o", lw=2, ms=5, color=colors[noise], label=noise)
        ax.axhline(original[metric], color="#6c757d", linestyle="--", lw=1.5, label="original baseline")
        ax.set(title=title, ylim=(-0.02, 1.02), xticks=range(6), xticklabels=[f"{s:+d}" for s in SNRS])
        ax.grid(axis="y", color="#dddddd", linewidth=0.7)
        ax.spines[["top", "right"]].set_visible(False)
        if metric in ("challenge_warning", "qdb_class_3_rate"):
            ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xlabel("SNR (dB), worsening →")
    axes[0, 0].legend(frameon=False, fontsize=9, loc="upper left")
    fig.suptitle(
        "Frozen Step 2 · 47 subjects · controlled RMS-noise mixture adaptation\n"
        "Equal subject weight; original baseline shown as a dashed reference",
        fontsize=13,
    )
    for extension in ("png", "svg"):
        target = path("noise-stress-curves." + extension)
        require(not target.exists(), f"Refusing to overwrite {target}")
        fig.savefig(target, dpi=180, facecolor="white")
    plt.close(fig)


def render_report(result):
    from research.step2_noise_stress import NOISE_TYPES, SNRS, read

    audit = read("noise-stress-dataset-audit.json")
    conditions = pd.DataFrame(result["condition_results"])
    trends = pd.DataFrame(result["subject_trend_summary"])
    baseline = conditions.loc[conditions.noise_type == "original"].iloc[0]
    lines = [
        "# Step 2: controlled multi-subject noise-stress validation",
        "",
        (
            "Frozen robustness evaluation of synthetic mixtures of real ECG and recorded artifact noise. "
            "This is not clinical validation, independent real-world quality validation, or universal ECG validation."
        ),
        "",
        "## Measured answers to the study questions",
        "",
        *[paragraph + "\n" for paragraph in result["measured_findings"]],
        "## Population, integrity and fixed protocol",
        "",
        (
            f"Both local ZIPs were found by their contents and read successfully. Every ZIP member passed CRC; "
            f"the bundled SHA-256 manifests were verified. MIT-BIH has **{audit['record_count']} recordings / "
            f"{audit['subject_count']} documented subjects**, each with two channels, 360 Hz, 650,000 samples "
            "(1,805.556 seconds, approximately 30:05.6). All primary records have readable beat annotations and "
            "passed WFDB sample checksums; no missing or corrupt primary record was found."
        ),
        "",
        (
            "Subject identity comes from the bundled MIT-BIH directory: 201 and 202 are the same subject, "
            "represented by `201_202`. All other records represent distinct subjects under that documentation. "
            "The audit retains individual record IDs, raw headers, checksums, annotation symbols, units and channel mappings."
        ),
        "",
        (
            "MLII was selected when present: 46 records (channel 1 for record 114; otherwise channel 0). "
            "The fallback is V5/channel 0 in records 102 and 104. This is header-based selection only. "
            "WFDB's default mV for ECG headers without explicit `/units` is corroborated by the bundled digitization description."
        ),
        "",
        (
            f"Exactly **{result['original_segments']} original 30-second segments** were evaluated at "
            "05:00, 15:00 and 25:00. No fallback was needed. No segment was removed for quality, rhythm, paced beats, "
            "morphology or model output. Every original was evaluated before the noise conditions, once only."
        ),
        "",
        (
            f"The primary evaluation contains **{result['noisy_segments']} noisy mixtures + "
            f"{result['original_segments']} originals = {result['total_primary_segments']} segments**, with "
            f"{result['native_qdb_windows']} native QDB windows. This does not mean {result['total_primary_segments']} independent people."
        ),
        "",
        "## Noise generation and SNR",
        "",
        (
            "Method: **controlled RMS-noise mixture adaptation; not exact official NSTDB reproduction**. "
            "The local `nstdbgen` invokes `nst`; the executable, source and detailed SNR implementation are not present locally. "
            "Installed WFDB-Python 4.3.1 provides loading and detector utilities but no `nst` API. No downloads were made."
        ),
        "",
        (
            "The actual `bw`, `ma` and `em` recordings supply noise1/channel 0. Their raw headers specify gain 0 "
            "(unspecified), so the loader's substituted gain/units are not claimed as measured physical noise calibration. "
            "Instead, digital counts supply a dimensionless recorded noise shape, which is assigned an added amplitude in ECG mV."
        ),
        "",
        "For original ECG x in mV and noise counts n:",
        "",
        "```text\nsx = RMS(x - mean(x))                        [mV]\nu  = (n - mean(n)) / RMS(n - mean(n))         [dimensionless]\na  = sx × 10^(-target_SNR_dB / 20)            [mV]\ny  = x + a × u                              [mV]\nachieved_SNR_dB = 20 log10(sx / RMS(y - x))\n```",
        "",
        (
            "The original x retains its DC level; only the power reference is centered. Noise is mean-centered. "
            "No clipping, ADC requantization, filtering or resampling is applied in mixing. This defines SNR relative "
            "to centered power of the original recording, including any original artifact—not an ideal clean ECG. "
            "The exact six SNR levels are +24, +18, +12, +6, 0 and −6 dB."
        ),
        "",
        (
            f"Maximum achieved absolute SNR error: **{result['max_abs_snr_error_db']:.3g} dB**. "
            "This confirms the stated RMS equation numerically, not equivalence to the reference NST SNR definition."
        ),
        "",
        (
            "Noise offsets are selected from SHA-256 of the fixed seed, record ID, segment index and noise type; "
            "the same excerpt is used across the six SNRs for that original/noise pair. Excerpts stay within record boundaries. "
            f"Distinct starting offsets: {audit['noise_offset_unique_counts']}. Offsets and hash keys are in the audit. "
            "Different excerpts can overlap; noise sources do not constitute new independent subjects."
        ),
        "",
        "## Frozen outputs, detector and statistical units",
        "",
        (
            "The unchanged staged runtime supplies Challenge probability/flag per 30-second region and native QDB "
            "class/probabilities per 10-second window. No 30-second QDB class is invented. QDB class rates below "
            "are native-window fractions; P3 for correlations is the descriptive mean of three window probabilities. "
            "Median P3 in the tables is the median of all native-window P3 values in that condition (descriptive, without a CI). "
            "Combined status follows the existing runtime: any Class-3 window gives `poor_quality`; otherwise a "
            "Challenge flag gives `requires_review`. Full window SQIs and status/probability outputs are retained in the JSONL."
        ),
        "",
        (
            "The Challenge threshold remains **0.09927344557931661**. The existing main detector uses "
            "`prepare_signal → filter_signal` with default ProcessingConfig, then `detect_r_peaks`. This includes "
            "0.5 Hz baseline removal, a 0.5–40 Hz fourth-order bandpass and no notch. Quality SQIs see raw mV, as in the application. "
            "No detector or quality parameter is changed."
        ),
        "",
        (
            "True beat annotations include normal, ectopic, escape, fusion, paced and unclassifiable beats. "
            "Rhythm markers, blocked P waves, isolated artifacts and ventricular flutter waves are not counted as QRS beats. "
            "One-to-one matching uses ±150 ms and scores both reference/detected peaks in [0.25, 29.75) seconds, "
            "consistent with the project's detector-agreement convention and detector edge behavior. "
            "Full and scored peak locations, reference symbols, TP/FP/FN and detector thresholds are retained. "
            "Undefined sensitivity/PPV/F1 are left unavailable, not imputed. There is no usable/unusable cutoff."
        ),
        "",
        (
            "Unless explicitly labeled raw or pooled, table rates and R-peak metrics are means across 47 subjects "
            "after averaging the three segments per record within each subject/condition (six for subject 201_202). "
            "Overall noisy summaries give equal weight to the three noise types within each subject. All noisy conditions "
            "have 47 subjects, 48 records and 144 distinct originals; each noise/SNR has 144 generated segments, "
            "and each overall SNR has 432. The original condition appears once in stored predictions and is shown "
            "as the same reference row in each table. Pooled TP/FP/FN and pooled beat metrics are available separately in CSV."
        ),
        "",
        (
            "Spearman trends use each subject's six condition means, ordered by worsening SNR, without assigning an "
            "artificial SNR to originals. A constant series has undefined correlation and is counted separately. "
            "Expected-direction percentages use all 47 subjects as denominator; undefined trends are not counted as successes. "
            "No p-values or arbitrary scientific pass/fail threshold are used. Paired changes against original are "
            "bootstrapped over subjects (2,000 resamples, fixed seed), with percentile 95% intervals; these intervals "
            "do not describe uncertainty across independently sampled noise-source recordings."
        ),
        "",
        "## Original / unmodified baseline behavior",
        "",
        (
            f"Challenge warnings: **{pct(baseline.challenge_warning)}** with equal subject weighting; raw segment "
            f"rate **{pct(baseline.raw_challenge_warning_rate)}**. QDB Class-3 window rate: "
            f"**{pct(baseline.qdb_class_3_rate)}**. `requires_review`: **{pct(baseline.requires_review)}**; "
            f"`poor_quality`: **{pct(baseline.poor_quality)}**. Main R-peak sensitivity/PPV/F1: "
            f"**{fmt(baseline.sensitivity)}/{fmt(baseline.ppv)}/{fmt(baseline.f1)}**."
        ),
        "",
        (
            "These are baseline/possible false-warning observations, not adjudicated false-positive rates: "
            "MIT-BIH originals are not ground-truth clean and include arrhythmias and native artifacts. "
            "Whether this is sufficiently quiet depends on the intended use; this experiment defines no acceptance cutoff."
        ),
        "",
    ]
    population = pd.DataFrame(result["population_trends"])
    lines += [
        "## Population-level direction across the six SNRs",
        "",
        table(
            [
                "Noise",
                "Challenge P rho",
                "Warning rho",
                "QDB P3 rho",
                "QDB C3 rate rho",
                "F1 rho",
                "Agreement rho",
            ],
            [
                [
                    noise,
                    *[
                        fmt(
                            population.loc[
                                (population.noise_type == noise) & (population.metric == metric),
                                "spearman_worsening_snr",
                            ].iloc[0]
                        )
                        for metric in (
                            "challenge_probability",
                            "challenge_warning",
                            "qdb_p3",
                            "qdb_class_3_rate",
                            "f1",
                            "detector_agreement_sqi",
                        )
                    ],
                ]
                for noise in ("bw", "ma", "em", "overall")
            ],
        ),
        "",
        (
            "These are descriptive correlations of six population means, without independent-sample confidence intervals. "
            "Exact adjacent increases, decreases and ties are retained in results.json; a positive overall slope is not perfect monotonicity."
        ),
        "",
        "![Population curves](step2-noise-stress-curves.png)",
        "",
    ]
    for noise in ("overall", *NOISE_TYPES):
        title = "Overall (equal noise-type weight)" if noise == "overall" else NOISE_TYPES[noise]
        data = [baseline] + [
            conditions.loc[(conditions.noise_type == noise) & (conditions.snr_db == snr)].iloc[0]
            for snr in SNRS
        ]
        labels = ["Original", *[f"{s:+d}" for s in SNRS]]
        lines += [
            f"## Results: {title}",
            "",
            table(
                [
                    "SNR dB",
                    "N subjects / segments",
                    "Challenge mean / subject median P",
                    "Warning",
                    "QDB C1 / C2 / C3",
                    "Native median P3",
                    "Review / poor",
                ],
                [
                    [
                        label,
                        f"{int(r.subjects)} / {int(r.segments)}",
                        f"{fmt(r.challenge_probability)} / {fmt(r.challenge_probability_subject_median)}",
                        pct(r.challenge_warning),
                        " / ".join(pct(r[f"qdb_class_{c}_rate"]) for c in (1, 2, 3)),
                        fmt(r.qdb_p3_native_window_median),
                        f"{pct(r.requires_review)} / {pct(r.poor_quality)}",
                    ]
                    for label, r in zip(labels, data, strict=True)
                ],
            ),
            "",
            table(
                [
                    "SNR dB",
                    "Sensitivity",
                    "PPV",
                    "F1",
                    "Detector agreement SQI",
                    "Baseline wander ratio",
                    "Spectral SQI",
                ],
                [
                    [
                        label,
                        *[
                            fmt(r[m])
                            for m in (
                                "sensitivity",
                                "ppv",
                                "f1",
                                "detector_agreement_sqi",
                                "baseline_wander_ratio",
                                "spectral_sqi",
                            )
                        ],
                    ]
                    for label, r in zip(labels, data, strict=True)
                ],
            ),
            "",
        ]
    lines += [
        "## Subject-level consistency and objective-outcome relationships",
        "",
        (
            "Positive worsening-SNR/probability correlations and negative worsening-SNR/F1 correlations are expected. "
            "Probability versus detector sensitivity/PPV/F1 should be negative if warnings track worse detection. "
            "The following summaries use within-subject correlations, not thousands of independent samples."
        ),
        "",
    ]
    for metric, label in (
        ("worsening_vs_challenge_probability", "Worsening SNR vs Challenge probability"),
        ("worsening_vs_challenge_warning", "Worsening SNR vs warning rate"),
        ("worsening_vs_qdb_p3", "Worsening SNR vs mean QDB P3"),
        ("worsening_vs_f1", "Worsening SNR vs R-peak F1"),
        ("worsening_vs_detector_agreement_sqi", "Worsening SNR vs detector agreement"),
        *[
            (p + "_vs_" + o, p + " vs " + o)
            for p in ("challenge_probability", "qdb_p3")
            for o in ("f1", "sensitivity", "ppv")
        ],
    ):
        g = trends.loc[trends.metric == metric]
        lines += [
            f"### {label}",
            "",
            table(
                ["Noise", "Median Spearman [IQR]", "Expected direction / 47", "Undefined"],
                [
                    [
                        r.noise_type,
                        f"{fmt(r.median_spearman)} [{fmt(r.q25_spearman)}, {fmt(r.q75_spearman)}]",
                        f"{int(r.expected_direction_subjects)}/47 ({fmt(r.expected_direction_percent_all_subjects, 1)}%)",
                        int(r.undefined_subjects),
                    ]
                    for r in g.itertuples()
                ],
            ),
            "",
        ]
    paired = pd.DataFrame(result["paired_differences"])
    g = paired.loc[(paired.snr_db == -6) & paired.metric.isin(["challenge_probability", "f1"])]
    lines += [
        "### Paired change: −6 dB versus original",
        "",
        table(
            ["Noise", "Metric", "Mean paired change", "Subject bootstrap 95% interval"],
            [
                [
                    r.noise_type,
                    r.metric,
                    fmt(r.mean_paired_difference),
                    f"[{fmt(r.subject_bootstrap_95_low)}, {fmt(r.subject_bootstrap_95_high)}]",
                ]
                for r in g.itertuples()
            ],
        ),
        "",
        (
            "The subject-results CSV contains every subject/condition summary; subject-trends contains the full "
            "47-subject distribution for each noise type; paired-differences contains all six SNR comparisons."
        ),
        "",
        "## Artifact differences and failure cases",
        "",
    ]
    worst_f1 = (
        conditions.loc[(conditions.snr_db == -6) & conditions.noise_type.isin(NOISE_TYPES)]
        .sort_values("f1")
        .iloc[0]
    )
    least_warn = (
        conditions.loc[(conditions.snr_db == -6) & conditions.noise_type.isin(NOISE_TYPES)]
        .sort_values("challenge_warning")
        .iloc[0]
    )
    lines += [
        (
            f"The lowest mean R-peak F1 at −6 dB occurs with **{NOISE_TYPES[worst_f1.noise_type]}** "
            f"(F1 {fmt(worst_f1.f1)}). The lowest −6 dB Challenge warning rate occurs with "
            f"**{NOISE_TYPES[least_warn.noise_type]}** ({pct(least_warn.challenge_warning)}). "
            "A low warning rate alone does not establish failure if the detector remains effective; artifact response "
            "must be interpreted alongside objective degradation and native SQIs."
        ),
        "",
    ]
    for noise, failures in result["subject_specific_failures"].items():
        lines += [
            f"### {NOISE_TYPES[noise]}: subjects with the largest F1 declines at −6 dB",
            "",
            table(
                ["Subject", "F1", "ΔF1 vs original", "Challenge P / warning", "QDB C3", "Review / poor"],
                [
                    [
                        r["subject_id"],
                        fmt(r["f1"]),
                        fmt(r["f1_difference_from_original"]),
                        f"{fmt(r['challenge_probability'])} / {pct(r['challenge_warning'])}",
                        pct(r["qdb_class_3_rate"]),
                        f"{pct(r['requires_review'])} / {pct(r['poor_quality'])}",
                    ]
                    for r in failures["largest_f1_drops"]
                ],
            ),
            "",
        ]
        quiet = failures["lowest_f1_among_subjects_with_no_challenge_warnings_at_minus6"]
        lines += [
            "Lowest-F1 subjects with no Challenge warnings at −6 dB: "
            + (
                "; ".join(
                    f"{r['subject_id']} (F1 {fmt(r['f1'])}, ΔF1 {fmt(r['f1_difference_from_original'])}, "
                    f"poor-quality rate {pct(r['poor_quality'])})"
                    for r in quiet
                )
                if quiet
                else "none"
            )
            + ".",
            "",
        ]
    lines += [
        "## Official NSTDB 118/119 sanity check",
        "",
        (
            "One fixed 05:00–05:30 segment from each of the 12 official pre-generated records was evaluated "
            "(12 extra sanity segments, zero additional primary subjects). Measured centered difference RMS from the "
            "matching original increases with worsening nominal SNR for both 118 and 119: "
            f"{result['official_sanity']['added_noise_rms_increases_with_worsening_nominal_snr']}. "
            "The CSV retains official nominal SNR, local excerpt RMS SNR, model behavior and beat metrics. "
            "Under the local headers, official records have substantial DC offsets relative to the originals; "
            "the difference mean and uncentered RMS are recorded separately, and difference centering isolates "
            "fluctuating noise for the ordering check. Detector inputs remain exactly as loaded by WFDB. "
            "These SNR definitions need not match numerically. This was an ordering/loading sanity check only; "
            "it was not used to tune the adaptation or frozen system."
        ),
        "",
        "## Scope of inference and limitations",
        "",
        (
            "This experiment directly broadens the original one-subject severe-noise assessment to 47 documented "
            "subjects under controlled synthetic corruption. Meaningful generalization must be judged separately "
            "by artifact type, using measured probability trends, warning frequency, subject consistency and "
            "objective beat-detection degradation above. It does not establish sensitivity/specificity for "
            "real-world severe-noise labels, and a positive population trend does not guarantee every subject or SNR responds correctly."
        ),
        "",
        *["- " + limitation for limitation in result["limitations"]],
        "",
        "## Frozen integrity and reproducibility",
        "",
        (
            "No model was retrained, recalibrated or modified. Challenge2011 was preserved as well as QDB and "
            "Challenge2017. Step-1 code, SQI definitions, detector code and threshold remain frozen. Before/after "
            "SHA-256 values for the three models and all protected existing backend/research files are in "
            "`step2-noise-stress-verification.json`; the protocol contains the before manifest. No website changes "
            "or deployment were performed. Technical verification is separate from scientific conclusions."
        ),
        "",
        (
            "Run from `backend` with the existing virtual environment: `python -m research.step2_noise_stress "
            "prepare`, then `evaluate`, `summarize`, `verify`. Each stage refuses to overwrite its outputs. "
            "Predictions cache native SQIs and detected/reference peaks; summary/verification stages reuse predictions "
            "without repeating the primary inference. Source archives are read locally, and only temporary single-record "
            "WFDB files and a compact selected-input cache are used. See `step2-noise-stress-tests.json` for targeted "
            "test and final relevant verification results."
        ),
        "",
        (
            "Primary evidence sources are the two local archives, their `SHA256SUMS.txt` files, MIT-BIH "
            "`mitdbdir/intro.htm` and headers, NSTDB `nstdb.txt`/`nstdbgen`, installed WFDB 4.3.1, and the frozen "
            "application runtime. Their relevant contents/hashes are retained in the audit. No external data was downloaded."
        ),
        "",
    ]
    return "\n".join(lines)
