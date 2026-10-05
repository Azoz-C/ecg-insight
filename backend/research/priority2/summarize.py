"""Produce descriptive tables/figures and the Priority #2 evidence report."""

import json
import shutil
from itertools import pairwise

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from research.priority2.evaluation import BEAT_SYMBOLS, DISTANCE_BINS, metrics, score
from research.priority2.prepare import DOCS, OUTPUT, write_json
from research.priority2.run import read_record


def save_table(name, rows):
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    frame.to_csv(DOCS / f"{name}.csv", index=False)
    return frame


def pooled(frame, offsets=()):
    counts = frame[["tp", "fp", "fn"]].sum()
    return metrics(int(counts.tp), int(counts.fp), int(counts.fn), offsets)


def table(frame, columns):
    def cell(value):
        if pd.isna(value):
            return "unavailable"
        if isinstance(value, (float, np.floating)):
            return f"{value:.6g}"
        return str(value).replace("|", "\\|")

    return "\n".join(
        [
            "| " + " | ".join(columns) + " |",
            "| " + " | ".join("---" for _ in columns) + " |",
            *("| " + " | ".join(cell(row[c]) for c in columns) + " |" for _, row in frame.iterrows()),
        ]
    )


def distance_rows(ref, det, reference_distance, detection_distance, group_name):
    rows = []
    for lo, hi in pairwise(DISTANCE_BINS):
        r = ref[(ref[reference_distance] >= lo) & (ref[reference_distance] < hi)]
        d = det[(det[detection_distance] >= lo) & (det[detection_distance] < hi)]
        matched = "perturbed_matched" if "perturbed_matched" in r else "matched"
        tp, fn, fp = int(r[matched].sum()), int((~r[matched]).sum()), int(d.false_positive.sum())
        row = {
            "group": group_name,
            "lower_seconds": lo,
            "upper_seconds": hi if np.isfinite(hi) else None,
            "references": len(r),
            "matched_references": tp,
            "misses": fn,
            "sensitivity": tp / len(r) if len(r) else None,
            "sensitivity_unavailable_reason": None if len(r) else "no_references",
            "detections": len(d),
            "false_positives": fp,
            "ppv": (len(d) - fp) / len(d) if len(d) else None,
            "ppv_unavailable_reason": None if len(d) else "no_detections",
            "f1": None,
            "f1_unavailable_reason": "reference and detection distances can fall in different bins",
        }
        if "baseline_matched" in r:
            row.update(
                {
                    "baseline_matched": int(r.baseline_matched.sum()),
                    "lost_matches": int((r.baseline_matched & ~r.perturbed_matched).sum()),
                    "gained_matches": int((~r.baseline_matched & r.perturbed_matched).sum()),
                    "shifted_matches": int(
                        (
                            r.baseline_matched
                            & r.perturbed_matched
                            & (r.baseline_offset_samples != r.perturbed_offset_samples)
                        ).sum()
                    ),
                }
            )
            offsets = r.loc[r.perturbed_matched, "perturbed_offset_samples"] * 1000 / 360
            shifts = (
                (
                    r.loc[r.baseline_matched & r.perturbed_matched, "perturbed_offset_samples"]
                    - r.loc[r.baseline_matched & r.perturbed_matched, "baseline_offset_samples"]
                )
                * 1000
                / 360
            )
            row["paired_shift_abs_p95_ms"] = float(shifts.abs().quantile(0.95)) if len(shifts) else None
        else:
            offsets = r.loc[r.matched, "offset_ms"]
        row["matched_abs_offset_p50_ms"] = float(offsets.abs().median()) if len(offsets) else None
        row["matched_abs_offset_p95_ms"] = float(offsets.abs().quantile(0.95)) if len(offsets) else None
        rows.append(row)
    return rows


def summarize_baseline():
    baseline = pd.read_csv(OUTPUT / "baseline-metrics.csv")
    refs = pd.read_csv(OUTPUT / "baseline-references.csv.gz")
    dets = pd.read_csv(OUTPUT / "baseline-detections.csv.gz")
    valid = refs[refs.evaluable]
    summaries = []
    for channel in (0, 1, "both"):
        data = baseline if channel == "both" else baseline[baseline.channel == channel]
        r = valid if channel == "both" else valid[valid.channel == channel]
        summaries.append(
            {
                "channel": channel,
                "records": data.record.nunique(),
                **pooled(data, r.loc[r.matched, "offset_samples"]),
                "runtime_seconds": data.runtime_seconds.sum(),
            }
        )
    save_table("baseline-pooled", summaries)
    save_table("baseline-record-channel", baseline)
    record_rows = []
    for record, data in baseline.groupby("record", sort=True):
        record_rows.append(
            {
                "record": record,
                "channel_rule": "both stored channels pooled; repeated references",
                **pooled(data),
            }
        )
    records = save_table("baseline-record", record_rows)
    macro = []
    for name, data in (
        ("primary_channel_0", baseline[baseline.channel == 0]),
        ("channel_1", baseline[baseline.channel == 1]),
        ("both_channels_per_record", records),
    ):
        for metric in ("sensitivity", "ppv", "f1"):
            values = data[metric].dropna()
            macro.append(
                {
                    "population": name,
                    "metric": metric,
                    "records": len(values),
                    "mean": values.mean(),
                    "median": values.median(),
                    "min": values.min(),
                    "p25": values.quantile(0.25),
                    "p75": values.quantile(0.75),
                    "max": values.max(),
                }
            )
    save_table("record-macro", macro)
    symbols = []
    for channel in (0, 1, "both"):
        data = valid if channel == "both" else valid[valid.channel == channel]
        for symbol in sorted(BEAT_SYMBOLS):
            subset = data[data.symbol == symbol]
            tp = int(subset.matched.sum())
            symbols.append(
                {
                    "channel": channel,
                    "symbol": symbol,
                    "references": len(subset),
                    "tp": tp,
                    "fn": len(subset) - tp,
                    "sensitivity": tp / len(subset) if len(subset) else None,
                    "sensitivity_unavailable_reason": None if len(subset) else "symbol_absent",
                    "ppv": None,
                    "ppv_unavailable_reason": "unmatched detection has no reference beat class",
                    "records": subset.record.nunique(),
                }
            )
    save_table("beat-symbol", symbols)
    lead_rows = []
    for (channel, lead), data in baseline.groupby(["channel", "lead"]):
        lead_rows.append({"channel": channel, "lead": lead, "records": len(data), **pooled(data)})
    save_table("lead-strata", lead_rows)
    edges = []
    for channel in (0, 1):
        for side in ("start", "end", "nearest_edge"):
            col = f"{side}_distance_seconds" if side != "nearest_edge" else "nearest_edge_seconds"
            edges.extend(
                distance_rows(
                    valid[valid.channel == channel],
                    dets[(dets.channel == channel) & ~dets.flutter],
                    col,
                    col,
                    f"channel_{channel}_{side}",
                )
            )
    save_table("natural-edge-bins", edges)
    shutil.copy2(OUTPUT / "flutter-activity.csv", DOCS / "flutter-activity.csv")
    return baseline, refs, dets, pd.DataFrame(summaries)


def summarize_gaps():
    manifest = json.loads((DOCS / "gap-manifest.json").read_text())
    ref_frames, det_frames = [], []
    for case in manifest:
        prefix = OUTPUT / "gaps" / case["case_id"]
        r = pd.read_csv(str(prefix) + "-references.csv.gz")
        d = pd.read_csv(str(prefix) + "-detections.csv.gz")
        d["family"] = case["family"]
        ref_frames.append(r[r.evaluable])
        det_frames.append(d[~d.flutter])
    refs, dets = pd.concat(ref_frames, ignore_index=True), pd.concat(det_frames, ignore_index=True)
    distances = []
    for family, r in refs.groupby("family"):
        distances.extend(
            distance_rows(
                r,
                dets[dets.family == family],
                "new_boundary_distance_seconds",
                "new_boundary_distance_seconds",
                family,
            )
        )
    save_table("gap-distance-bins", distances)
    gaps = pd.read_csv(OUTPUT / "gap-metrics.csv")
    save_table("gap-case-metrics", gaps)
    families = []
    for (family, reachable), group in gaps.groupby(["family", "production_reachable"]):
        row = {
            "family": family,
            "production_reachable": reachable,
            "cases": len(group),
            "parent_records": group.record.nunique(),
            **pooled(group),
        }
        for key in (
            "excluded_references",
            "unavailable_observed_references",
            "unavailable_observed_samples",
            "lost_matches",
            "gained_matches",
            "shifted_matches",
            "evaluable_references",
        ):
            row[key] = int(group[key].sum())
        families.append(row)
    save_table("gap-family-metrics", families)
    per_record = []
    for (record, family), group in gaps.groupby(["record", "family"]):
        per_record.append(
            {
                "record": record,
                "family": family,
                "cases": len(group),
                **pooled(group),
                "lost_matches": int(group.lost_matches.sum()),
                "gained_matches": int(group.gained_matches.sum()),
            }
        )
    save_table("gap-record-metrics", per_record)
    errors = pd.read_csv(OUTPUT / "gap-filter-bins.csv")
    save_table("gap-filter-case-bins", errors)
    curve = []
    for (family, lower), group in errors.groupby(["family", "lower_seconds"]):
        good = group[group.samples > 0]
        curve.append(
            {
                "family": family,
                "lower_seconds": lower,
                "upper_seconds": group.upper_seconds.iloc[0],
                "cases": len(good),
                "samples_in_case_quantiles": int(good.samples.sum()),
                "median_case_p95_abs_mV": good.p95_abs.median(),
                "min_case_p95_abs_mV": good.p95_abs.min(),
                "max_case_p95_abs_mV": good.p95_abs.max(),
                "maximum_absolute_mV": good.max_abs.max(),
                "median_case_p95_normalized": good.p95_normalized.median(),
                "aggregation": "distribution of within-case quantiles, not pooled sample quantile",
            }
        )
    save_table("gap-filter-distance", curve)
    availability = pd.read_csv(OUTPUT / "processing-availability.csv")
    save_table("processing-availability", availability)
    islands = []
    for length, group in gaps[gaps.family == "short_span"].groupby("island_samples"):
        ids = set(group.case_id)
        # Exact island rows, rather than nearby flanking spans.
        count, matched, unavailable = 0, 0, 0
        for case in (c for c in manifest if c["case_id"] in ids):
            rows = pd.read_csv(OUTPUT / "gaps" / (case["case_id"] + "-references.csv.gz"))
            a, b = case["gaps"][0][1], case["gaps"][1][0]
            island = rows[(rows["sample"] >= a) & (rows["sample"] < b)]
            count += len(island)
            matched += int(island.perturbed_matched.sum())
            unavailable += int((~island.processable).sum())
        islands.append(
            {
                "island_samples": int(length),
                "cases": len(group),
                "unavailable_islands": int((group.unavailable_observed_samples > 0).sum()),
                "island_references": count,
                "unavailable_references": unavailable,
                "evaluable_references": count - unavailable,
                "matched_references": matched,
            }
        )
    save_table("short-islands", islands)
    # Secondary counterfactual with the identical scoring population. This does
    # not replace the stored full-record matched status used in paired beat rows.
    paired = []
    for (record, channel), group in gaps.groupby(["record", "channel"]):
        _data, reference, _symbols, flutter = read_record("mitdb", str(record))
        with np.load(OUTPUT / "baseline" / f"{record}-{channel}.npz") as stored:
            peaks = stored["peaks"]
        for _, case in group.iterrows():
            summary = json.loads((OUTPUT / "gaps" / (case.case_id + ".json")).read_text())
            spans = [(s["start"], s["end"]) for s in summary["spans"] if s["status"] == "complete"]
            counts, _, _, _ = score(reference, peaks, case.fs, spans, flutter)
            paired.append(
                {
                    "case_id": case.case_id,
                    "record": record,
                    "channel": channel,
                    "family": case.family,
                    "baseline_tp_same_spans": counts["tp"],
                    "baseline_fp_same_spans": counts["fp"],
                    "baseline_fn_same_spans": counts["fn"],
                    "perturbed_tp": case.tp,
                    "perturbed_fp": case.fp,
                    "perturbed_fn": case.fn,
                    "delta_fp_same_spans": case.fp - counts["fp"],
                    "delta_fn_same_spans": case.fn - counts["fn"],
                }
            )
    save_table("gap-paired-counts", paired)
    return gaps, pd.DataFrame(families)


def summarize_nstdb():
    data = pd.read_csv(OUTPUT / "nstdb-metrics.csv")
    save_table("nstdb-interval-metrics", data)
    rows = []
    for (parent, channel, snr, condition), group in data.groupby(
        ["parent_record", "channel", "snr_db", "condition"]
    ):
        rows.append(
            {
                "parent_record": parent,
                "channel": channel,
                "snr_db": snr,
                "condition": condition,
                "intervals": len(group),
                **pooled(group),
                **{
                    "paired_parent_" + key: value
                    for key, value in pooled(
                        group.rename(columns={c: "derivative_" + c for c in ("tp", "fp", "fn")}).rename(
                            columns={"parent_" + c: c for c in ("tp", "fp", "fn")}
                        )
                    ).items()
                },
            }
        )
    save_table("nstdb-parent-channel", rows)
    rows = []
    for (channel, snr, condition), group in data.groupby(["channel", "snr_db", "condition"]):
        rows.append(
            {"channel": channel, "snr_db": snr, "condition": condition, "parents": 2, **pooled(group)}
        )
    return save_table("nstdb-pooled", rows)


def figure_done(fig, name):
    fig.savefig(DOCS / (name + ".png"), dpi=170, bbox_inches="tight")
    plt.close(fig)


def plots(baseline, refs):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(9, 4))
    for name in ("250-default", "360-default", "500-default", "360-notch50", "360-notch60"):
        data = pd.read_csv(OUTPUT / ("filter-response-" + name + ".csv.gz"))
        ax.plot(data.hz, data.forward_backward_db, label=name, linewidth=1)
    ax.set(
        xscale="log",
        xlim=(0.1, 120),
        ylim=(-70, 2),
        xlabel="Frequency (Hz)",
        ylabel="Effective magnitude (dB)",
        title="Production cascade |H|²; default and optional notch configurations",
    )
    ax.axhline(-3, color="grey", linestyle=":", linewidth=0.7)
    ax.legend(fontsize=8, ncol=2)
    ax.grid(alpha=0.2)
    figure_done(fig, "filter-response")

    fig, axes = plt.subplots(2, 1, figsize=(14, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    for channel, color in ((0, "#176c9e"), (1, "#bc4927")):
        data = baseline[baseline.channel == channel].sort_values("record")
        x = np.arange(len(data))
        for metric, style in (("sensitivity", "o"), ("ppv", "x"), ("f1", "_")):
            axes[0].plot(
                x + (0.13 if channel else -0.13),
                data[metric],
                style,
                color=color,
                label=f"Channel {channel}: {metric}",
                markersize=4,
                alpha=0.8,
            )
        axes[1].plot(x, data.tp + data.fn, ".", color=color, label=f"Channel {channel}")
    axes[0].set(
        ylabel="Proportion",
        ylim=(0, 1.03),
        title="MIT-BIH: 48 records, both stored channels; primary = channel 0",
    )
    axes[0].legend(ncol=3, fontsize=8, loc="lower left")
    axes[1].set(
        ylabel="References",
        xlabel="Record (channels share reference beats)",
        xticks=x,
        xticklabels=data.record.astype(str),
    )
    axes[1].tick_params(axis="x", rotation=90, labelsize=8)
    fig.tight_layout()
    figure_done(fig, "record-performance")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    histogram = []
    bins = np.linspace(-150, 150, 61)
    for channel, ax in enumerate(axes):
        values = refs.loc[(refs.channel == channel) & refs.evaluable & refs.matched, "offset_ms"]
        counts, edges, _ = ax.hist(values, bins=bins, color="#176c9e")
        ax.set(
            xlabel="Detection minus reference (ms)",
            ylabel="Matched beats (log scale)",
            yscale="log",
            title=f"Channel {channel}: n={len(values):,}",
        )
        histogram.extend(
            {"channel": channel, "lower_ms": a, "upper_ms": b, "matched_beats": int(c)}
            for a, b, c in zip(edges[:-1], edges[1:], counts, strict=True)
        )
    save_table("timing-histogram", histogram)
    figure_done(fig, "timing-offsets")

    labels = [f"{a:g}–{b:g}" if np.isfinite(b) else f"≥{a:g}" for a, b in pairwise(DISTANCE_BINS)]
    error = pd.read_csv(DOCS / "gap-filter-distance.csv")
    error = error[error.family == "distance_sweep"].sort_values("lower_seconds")
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    x = np.arange(len(error))
    axes[0].plot(x, error.median_case_p95_abs_mV, "o-", label="Median of 256 casewise 95th percentiles")
    axes[0].fill_between(
        x, error.min_case_p95_abs_mV, error.max_case_p95_abs_mV, alpha=0.2, label="Casewise min–max"
    )
    axes[0].set_yscale("symlog", linthresh=1e-12)
    axes[0].set(
        ylabel="Absolute difference (mV)",
        title="36-sample gaps: filter differences from full-record processing",
    )
    axes[0].legend(fontsize=8)
    axes[1].bar(x, error.samples_in_case_quantiles, color="#176c9e")
    axes[1].set_yscale("log")
    axes[1].set(
        ylabel="Samples",
        xlabel="Distance from new observed endpoint (seconds; descriptive bins)",
        xticks=x,
        xticklabels=labels,
    )
    fig.tight_layout()
    figure_done(fig, "gap-filter-distance")

    gap = pd.read_csv(DOCS / "gap-distance-bins.csv")
    gap = gap[gap.group == "distance_sweep"].sort_values("lower_seconds")
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    axes[0].plot(x, 1 - gap.sensitivity, "o-", label="Perturbed misses / eligible references")
    axes[0].plot(
        x, 1 - gap.baseline_matched / gap.references, "s--", label="Full-record misses / same references"
    )
    axes[0].plot(x, 1 - gap.ppv, "x-", label="False positives / detections in bin")
    axes[0].set(
        ylabel="Error fraction",
        title="Distance from synthetic boundary; repeated cases, eight parent records",
    )
    axes[0].legend(fontsize=8)
    axes[1].bar(x - 0.16, gap.references, width=0.32, label="References")
    axes[1].bar(x + 0.16, gap.detections, width=0.32, label="Detections")
    axes[1].set(
        yscale="log",
        ylabel="Denominator",
        xlabel="Distance from new endpoint (seconds)",
        xticks=x,
        xticklabels=labels,
    )
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    figure_done(fig, "gap-detector-distance")

    natural = pd.read_csv(DOCS / "natural-edge-bins.csv")
    fig, axes = plt.subplots(2, 2, figsize=(12, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    for col, side in enumerate(("start", "end")):
        for channel, marker in ((0, "o"), (1, "s")):
            d = natural[natural.group == f"channel_{channel}_{side}"].sort_values("lower_seconds")
            axes[0, col].plot(x, 1 - d.sensitivity, marker + "-", label=f"Channel {channel} miss fraction")
            axes[1, col].plot(x, d.references, marker + "-", label=f"Channel {channel}")
        axes[0, col].set(title=f"Natural record {side}", ylabel="Miss fraction", ylim=(-0.03, 1.03))
        axes[0, col].legend(fontsize=8)
        axes[1, col].set(
            yscale="symlog",
            ylabel="Reference count",
            xlabel="Distance (seconds)",
            xticks=x,
            xticklabels=labels,
        )
        axes[1, col].tick_params(axis="x", rotation=45)
    fig.suptitle("No artificial edge exclusion; sparse bins retain their denominators")
    fig.tight_layout()
    figure_done(fig, "natural-edges")

    engineering = pd.read_csv(DOCS / "engineering-edge-bins.csv")
    fig, panels = plt.subplots(2, 2, figsize=(12, 7), sharex="col", gridspec_kw={"height_ratios": [3, 1]})
    for column, side in enumerate(("start", "end")):
        ax = panels[0, column]
        for (fs, phase), data in engineering[
            (engineering.side == side) & (engineering.lower_seconds < 30)
        ].groupby(["fs", "phase_index"]):
            data = data.sort_values("lower_seconds")
            ax.plot(
                np.arange(len(data)), data.p95_abs_error, "o-", markersize=3, label=f"{fs} Hz, phase {phase}"
            )
            if phase == 0:
                panels[1, column].plot(
                    np.arange(len(data)), data.samples, "o-", markersize=3, label=f"{fs} Hz (each phase)"
                )
        ax.set_yscale("symlog", linthresh=1e-12)
        ax.set(
            title=f"Synthetic record {side}",
            ylabel="95th percentile absolute error (arbitrary units)",
        )
        ax.legend(fontsize=7)
        panels[1, column].set(
            yscale="log",
            ylabel="Samples per bin",
            xlabel="Distance (seconds; nearest half of record)",
            xticks=np.arange(len(data)),
            xticklabels=labels[:-1],
        )
        panels[1, column].tick_params(axis="x", rotation=45)
        panels[1, column].legend(fontsize=7)
    fig.suptitle("Known infinite sinusoid-response target; 60-second engineering signals")
    fig.tight_layout()
    figure_done(fig, "engineering-edges")

    noise = pd.read_csv(DOCS / "nstdb-pooled.csv")
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    for channel in (0, 1):
        for condition, style in (("noisy", "o-"), ("interleaved_clean", "s--")):
            d = noise[(noise.channel == channel) & (noise.condition == condition)].sort_values("snr_db")
            axes[0].plot(d.snr_db, d.f1, style, label=f"Channel {channel} {condition}")
            if condition == "noisy":
                axes[1].plot(d.snr_db, d.tp + d.fn, "o-", label=f"Channel {channel} references")
    axes[0].set(
        ylabel="F1",
        ylim=(0, 1.03),
        title="Official NSTDB electrode-motion derivatives: only TWO parent records",
    )
    axes[0].legend(fontsize=8)
    axes[1].set(ylabel="References", xlabel="Documented SNR (dB)", xticks=[-6, 0, 6, 12, 18, 24])
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    figure_done(fig, "nstdb-performance")


def report(baseline, pooled_data, gap_families, noise):
    def read(name):
        return pd.read_csv(DOCS / (name + ".csv"))

    symbols = read("beat-symbol")
    primary_symbols = symbols[symbols.channel == "0"]
    gaps = read("gap-distance-bins")
    sweep = gaps[gaps.group == "distance_sweep"]
    errors = read("gap-filter-distance")
    errors = errors[errors.family == "distance_sweep"]
    edges = read("natural-edge-bins")
    edges = edges[edges.group.isin(["channel_0_start", "channel_0_end"])]
    engineering = read("engineering-edge-bins")
    engineering = engineering[
        (engineering.fs == 360) & (engineering.phase_index == 0) & (engineering.lower_seconds < 30)
    ]
    macro = read("record-macro")
    short = read("short-islands")
    architecture = json.loads((DOCS / "architecture.json").read_text())
    response = json.loads((DOCS / "filter-characteristics.json").read_text())
    response_rows = [
        {
            "configuration": r["configuration"],
            "effective_order": r["effective_order"],
            "minus_3_db_crossings_hz": str([round(v, 6) for v in r["minus_3_db_crossings_hz"]]),
            "at_0_5_hz_db": r["at_0_5_hz_db"],
            "at_40_hz_db": r["at_40_hz_db"],
        }
        for r in response
    ]
    activity = read("flutter-activity")
    primary = baseline[baseline.channel == 0]
    channels = baseline.pivot(index="record", columns="channel", values="f1")
    channel_difference = (channels[0] - channels[1]).abs() * 100
    paired = read("gap-paired-counts")
    paired_sweep = paired[paired.family == "distance_sweep"]
    check_path = DOCS / "final-checks.json"
    checks = (
        json.loads(check_path.read_text())
        if check_path.exists()
        else {"status": "Final regression checks pending"}
    )
    text = f"""# Priority #2 — frozen filter and beat-detector characterization

Decision: **REMEDIATION REQUIRED**, as a separately controlled future task. The unchanged detector has reproducible, substantial reference-beat misses in some observed records/channels, and new observed-span boundaries produce additional losses. This is an engineering characterization decision, not a newly invented numerical clinical acceptance criterion. **No filter, detector, eligibility, quality threshold, selection rule or guard band was changed.**

## Architecture and frozen baseline

The actual implementation was read in `app/processing/pipeline.py`, `preprocessing.py`, `filters.py`, `peaks.py`, `qualified.py`, `validity.py`, `features.py`, `beats.py`, and configuration models. Machine-readable detail, source hashes, actual coefficients and installed padding source are in [architecture.json](architecture.json).

Installed SciPy is **{architecture["scipy"]}**. Default preparation requires at least 3 seconds, <=2% nonfinite samples, individual nonfinite runs <=100 ms and no missing edge sample; interpolation retains the original grid. There is no amplitude normalization. Defaults are second-order 0.5 Hz Butterworth highpass followed by a Butterworth bandpass of prototype order 4 at 0.5–40 Hz (8 poles). Both use SOS `sosfiltfilt`. The optional notch is `iirnotch`, Q=30, 50 or 60 Hz, BA `filtfilt`, disabled by default. Odd reflection is the installed default. Actual padding lengths are 9 samples for baseline removal, 27 for the bandpass, 9 for optional notch, and 15 for the detector QRS band. Default qualified filtering needs **28 samples**, not 3 seconds. Padding is a numerical requirement, not an error-free duration or a guard.

The detector applies a second-order-prototype 5–18 Hz bandpass at 360 Hz, squared sample gradient, and a 120 ms moving mean (reflect mode). Candidates have 250 ms minimum separation. Eight-second threshold blocks use median + 0.25*(98th percentile−median), with a float-epsilon floor and support extended by half a block on either side. Refinement selects the largest absolute deviation from a local median within ±100 ms in the display-filtered signal. Returned locations are experimental extrema, not validated anatomical R landmarks. Existing code rejects extrema `<fs*0.25` or `>n-fs*0.25`; close refinements compete using candidate energy against energy at the previous refined index. Polarity handling is absolute deviation. There is no carried state; threshold origins reset at each span. The detector is nonlinear and has no single transfer function.

Priority #1 remains intact: each observed span is processed independently, original sample/channel/span coordinates persist, RR cannot cross gaps, and selections restrict parent detections without refiltering. Qualified processing catches only padding-related ValueErrors as `insufficient_filter_context`; other exceptions propagate. Beat segmentation uses complete −250/+450 ms windows and a mean template, with Pearson correlation when enough complete beats exist. It does not establish P/Q/S/T landmarks. RR plausibility and rhythm heuristics are unchanged and do not gate reference-beat scoring.

Before this package: **303 backend tests passed (5 existing warnings), 20 Chromium tests passed (0 failed/flaky/skipped)**; frontend typecheck, lint, optimized build and diff check passed. Backend lint revealed one pre-existing I001 import-order violation in `pipeline.py`, contrary to the handoff expectation. Only those imports were reordered; a source/AST integrity check verifies no executable statement or imported name changed. [Baseline checks](baseline-checks.json), [frozen file hashes](frozen-before.json).

## Data, inclusion and comparison

The official MIT-BIH Arrhythmia Database v1.0.0 contains 48 two-channel records from 47 subjects at 360 Hz, with cardiologist-reviewed reference annotations. Both stored channels were evaluated separately; **channel 0 was declared primary before outcomes**. Channels are not independent subjects. Records 201 and 202 share a subject according to the bundled official directory. These files were previously used in project research, so independent reference annotations do not imply a previously unseen development dataset. [Official MIT-BIH description](https://physionet.org/content/mitdb/1.0.0/).

Audited project ZIPs in `backend/training4` were reused, never modified. Every file in their bundled SHA256 manifests was verified again, and archive hashes match the prior audit. Read-only copies of root-level `.hea/.dat/.atr` files are in ignored `backend/research/datasets/priority2`. [Dataset manifest](dataset-manifest.json) records archive/file checksums and official version URLs. [Channel inventory](channel-inventory.json) records lead, stored order, physical units, gain, baseline, sampling rate and annotation source. All analyzed ECG channels have WFDB-calibrated mV units (WFDB default mV for omitted header unit, corroborated by the official directory). No Kaggle/mirror data or resampling was used.

The inclusion set is exactly `N L R B A a J S V r F e j n E / f Q ?`. All unusual beat classes remain eligible. Non-beat annotations are not beat references. Bracketed ventricular flutter intervals include both endpoint marker samples and are represented as half-open `[start,end+1)` exclusions; unmatched isolated flutter markers raise an evaluator error. Ordinary references/detections in these intervals are excluded from TP/FP/FN. Detector activity is descriptive only. [Inclusion counts](reference-inclusion.json), [flutter activity](flutter-activity.csv).

One-to-one, temporally ordered matching uses an inclusive **150 ms** tolerance (54 native samples). Within temporal compatibility components it maximizes match count, then minimizes total absolute offset; equal objectives resolve to lexicographically earlier reference/detection index pairs. Matching is separate within processable observed spans and outside flutter intervals. Duplicates cannot add TP. This deterministic specification is documented and tested; it is not a claim of identical implementation to `bxb`. A compatible `bxb` executable was unavailable, so that independent cross-check is **not measured**. The tolerance is a [WFDB benchmark convention](https://physionet.org/physiotools/wag/bxb-1.htm), not clinical timing acceptability, a guard band or EC57 compliance.

Sensitivity=TP/(TP+FN), PPV=TP/(TP+FP), F1=2TP/(2TP+FP+FN). Undefined ratios/timing values are null with explicit reasons. Offsets are detected sample minus reference sample. Full-record data are scored from sample 0 through n−1; no learning period or added edge exclusion is removed. The adapter invokes actual production preparation/filter/detector functions; the gap adapter calls actual `qualify_analysis`. It omits independent SQI/model computation, which cannot gate these samples. Tests compare its arrays/detections exactly with full `analyze` and qualified output.

## A. Baseline detector reliability

{table(pooled_data, ["channel", "records", "tp", "fp", "fn", "sensitivity", "ppv", "f1", "absolute_offset_ms_p50", "absolute_offset_ms_p95", "absolute_offset_ms_p99"])}

The “both” row repeats each record's reference beats across two channels and is not an independent population sample. There were **{int(baseline.exception.notna().sum())} detector exceptions** and **{int(baseline.zero_detections.sum())} zero-detection channels**. Core processing took {baseline.runtime_seconds.sum():.3f} seconds across 96 channel runs, excluding loading, scoring, compression and quality inference. Timing quantiles condition on successful matches and therefore do not summarize missed beats.

{table(macro, ["population", "metric", "records", "mean", "median", "min", "p25", "p75", "max"])}

All 96 rows are in [per-record/channel metrics](baseline-record-channel.csv); [record metrics](baseline-record.csv) pool both channels per record explicitly. No beat-level or derivative-level confidence intervals are calculated. These are descriptive counts and record distributions, avoiding artificial precision from correlated beats/channels.

![Record metrics and denominators](record-performance.png)
![Matched timing distribution](timing-offsets.png)

## B. Beat-type behavior

Primary-channel strata (absent symbols stay unavailable):

{table(primary_symbols, ["symbol", "records", "references", "tp", "fn", "sensitivity"])}

[Both-channel and individual-channel symbol results](beat-symbol.csv) retain all classes. On the primary channel, misses include 924/7,130 V references, 866/7,028 paced (`/`) references, 134/982 fusion-of-paced (`f`) references and 84/150 `a` references. The 150-reference `a` stratum spans seven records; the Q stratum has only 33 references. Support matters when interpreting these differences. Unmatched detections have no true reference morphology; class-specific FP/PPV is **unavailable**, rather than assigning false detections a guessed class. These are annotation strata, not diagnoses produced by the application.

## C. Channel dependence

The fixed primary-channel F1 ranges from {primary.f1.min():.6f} to {primary.f1.max():.6f}. Absolute within-record F1 differences between stored channels have median **{channel_difference.median():.6f} percentage points** and maximum **{channel_difference.max():.6f} percentage points**. Stored channel 1 has its own full results; no best-channel substitution was made. The worst primary-channel examples are:

{table(primary.sort_values("f1").head(8), ["record", "channel", "lead", "tp", "fp", "fn", "sensitivity", "ppv", "f1"])}

Lead-specific counts are in [lead strata](lead-strata.csv); differences mix lead orientation, morphology and record composition and do not establish causal superiority of a lead. Full paired record rows allow the channel gap to be inspected without treating channels as separate patients.

## D. Actual filter response

The default cascade has effective forward/backward order 20; optional notch raises that to 24. Magnitudes were computed from the coefficients returned by production `filter_signal`, combining stage transfer functions and squaring the single-pass magnitude. This describes the interior linear response, not finite-record edge transients or nonlinear detection. The −3 dB crossings below are interpolated against absolute unit gain, rather than assuming nominal cutoffs survive the cascade and double application.

{table(pd.DataFrame(response_rows), ["configuration", "effective_order", "minus_3_db_crossings_hz", "at_0_5_hz_db", "at_40_hz_db"])}

At 360 Hz the default effective −3 dB passband is approximately **0.674198–36.193687 Hz**. The 0.5 Hz response is −12.0412 dB and 40 Hz is −6.02060 dB. Engineering rates 250/360/500 Hz come from existing tests/native data; no reference ECG was resampled. This does not establish medical appropriateness of a passband or detector validity outside 360 Hz. Full response grids, including single-pass magnitude, are in ignored `research/results/priority2/filter-response-*.csv.gz`.

![Implemented frequency responses](filter-response.png)

## E. Natural record edges

All references and detections retain exact start/end distances in samples and seconds. Primary-channel prespecified bins:

{table(edges, ["group", "lower_seconds", "upper_seconds", "references", "misses", "sensitivity", "detections", "false_positives", "ppv", "matched_abs_offset_p95_ms"])}

Null upper bound denotes the final open-ended bin, not an undefined measurement. Sparse bins cannot establish a universal decay law. The existing 250 ms rejection is part of these measured outcomes. Exact raw/filtered values at the first/last 30 seconds are saved for every channel, together with the full filtered record. **Natural-edge waveform distortion accuracy is not measured**: neither a clean-waveform target nor continuation beyond the recorded endpoints is available. Raw-minus-filtered differences would combine intended filtering and distortion and are not treated as error ground truth. Detector error and matched timing versus edge distance are measured. No selection edge is treated as a new filtering boundary.

![Natural-edge detection and sparse support](natural-edges.png)

Supplemental engineering check: six 60-second deterministic sinusoid mixtures (250/360/500 Hz; two phase offsets) have an analytically known infinite-duration forward/backward target from the actual coefficient responses. Their design was saved before their own evaluation, after the principal dataset results; it is labelled supplemental, not retrospectively presented as part of the original perturbation design. This measures numerical finite-record edge error in **arbitrary signal units**, not ECG morphology accuracy. Parameters and declaration are in [engineering-edge-design.json](engineering-edge-design.json); every raw, filtered, target and signed-error sample is saved in `engineering-edge-*.csv.gz`. Below is the 360 Hz phase-0 result, restricted for display to each endpoint's nearest half of the record so the opposite edge does not masquerade as slow decay.

{table(engineering, ["side", "lower_seconds", "upper_seconds", "samples", "median_abs_error", "p95_abs_error", "max_abs_error"])}

![Known-target engineering edge error](engineering-edges.png)

## F–G. New gap boundaries and distance behavior

[The sealed manifest](gap-manifest.json) contains **592** conditions over **8 parent records × 2 channels**: records 100, 106, 114, 122, 203, 213, 222 and 234, selected by evenly spaced positions in the sorted inventory. Full records are processed every time. Anchors are the 25th/50th/75th reference-index positions, never chosen by detector outcomes. Sampling limits repeated full-record compute/storage; it is not representative population sampling.

The 36-sample distance sweep places gaps before/after median anchors at 0,18,36,90,180,360,720,1800 samples from the adjacent observed endpoint. Length sweeps use 1,9,18,180,720 samples at a fixed 90-sample anchor distance; 36-sample cases already occur in the distance sweep. Included anchor samples, source-state equivalence and short islands are separate families. Only <=36-sample runs with <=2% total missing and intact record edges are labelled production-reachable, with actual `prepare_signal` enforcement. Accepted missing/invalid source samples become effective interpolated samples. Direct effective missing/invalid replay and longer gaps are research-only conditions, not claims about importer acceptance.

The original coordinate grid and observed waveform samples remain unchanged. Excluded samples become NaN only in a separate research copy; no gap closure, resampling or concatenation occurs. Per-reference rows include symbol/sample/time, exact new and parent-span endpoint distances, both match indicators and timing offsets, excluded/observed/processable flags, and span ID. Inside-gap references are reported separately, never FN. Unprocessable observed references are separately unavailable, never FN. All other processable references remain eligible, including at distance zero. Forty-eight state-replay comparisons require byte-identical qualified waveform/peak hashes against their controls.

{table(gap_families, ["family", "production_reachable", "cases", "parent_records", "tp", "fp", "fn", "excluded_references", "unavailable_observed_references", "lost_matches", "gained_matches", "shifted_matches"])}

Counts repeat descendants of the same original signals. [Case metrics](gap-case-metrics.csv), [per-parent metrics](gap-record-metrics.csv), and [family metrics](gap-family-metrics.csv) preserve lineage. Paired lost/gained matches compare each eligible reference with the full-record detector. Threshold-window alignment changes throughout a split span, so not every distant detection change can be attributed solely to a local filter transient.

As a secondary count comparison, full-record detections were also rescored on the identical processable spans used by each perturbation. In the 256 distance-sweep cases, total FP changes from **{int(paired_sweep.baseline_fp_same_spans.sum())}** to **{int(paired_sweep.perturbed_fp.sum())}**, and FN changes from **{int(paired_sweep.baseline_fn_same_spans.sum())}** to **{int(paired_sweep.perturbed_fn.sum())}**. [Paired counts](gap-paired-counts.csv) retain every case. This comparison removes predictions within excluded/unavailable samples on both sides; it does not replace the full-record baseline match indicators.

Distance-sweep detector outcomes:

Across the 256 distance-sweep conditions, **0 of 200 processable references less than 250 ms from a new observed endpoint were matched**, compared with **190 of those 200** in full-record processing. This is a measured result for this fixed design, consistent with the existing edge rejection; it is not a proposed new exclusion rule. Distant outcomes also change, so a fixed local guard alone is not established by these observations.

{table(sweep, ["lower_seconds", "upper_seconds", "references", "baseline_matched", "matched_references", "misses", "lost_matches", "gained_matches", "shifted_matches", "detections", "false_positives", "ppv", "paired_shift_abs_p95_ms"])}

Sensitivity uses reference distance; PPV uses detection distance. A matched pair may cross a reporting-bin boundary, so binwise F1 is unavailable rather than combining incompatible TP denominators. Whole-span and whole-case F1 use ordinary consistent event counts. These bins describe results; they are not proposed acceptance thresholds.

Filter error is perturbed minus full-record filtered value at the same observed, processable sample. Raw signed/absolute differences are in mV. Dimensionless absolute error divides by the full original channel's raw IQR; zero/nonfinite IQR yields unavailable normalization. Every compared sample and its exact sample/second distance are saved in `gaps/*-filter-errors.npz` with both physical and normalized errors.

{table(errors, ["lower_seconds", "upper_seconds", "cases", "samples_in_case_quantiles", "median_case_p95_abs_mV", "max_case_p95_abs_mV", "maximum_absolute_mV", "median_case_p95_normalized"])}

These are distributions of casewise quantiles, not a falsely labelled pooled 95th percentile. Actual per-case quantiles and raw samples remain available. Differences generally vary with boundary proximity and waveform context; the curves do **not** establish a universal negligible-error distance. The figure's symmetric-log linear region is display scaling only. **No guard band is justified or implemented by this experiment.**

![Gap filter differences](gap-filter-distance.png)
![Gap detector changes](gap-detector-distance.png)

## H. Short-span processing availability

{table(short, ["island_samples", "cases", "unavailable_islands", "island_references", "unavailable_references", "evaluable_references", "matched_references"])}

These islands are created with two independently accepted 36-sample gaps. Structural coverage remains observed inside the island, even if filtering is unavailable. Lengths <=27 fail the current numerical padding requirement; >=28 can be filtered. Numerical processability does not promise detection: the existing detector's boundary rejection and window behavior still apply. [Availability rows](processing-availability.csv) preserve every observed span, status, reasons and actual exception detail. No added minimum-length policy was inferred.

## I. Official NSTDB noise stress

The official root-level derivatives of parents 118/119 use calibrated electrode-motion artifact at +24,+18,+12,+6,0,−6 dB. They were processed at native 360 Hz, both channels, with their supplied `.atr` files. Noise-only bw/ma/em are not scored as ECG reference records; no new noise mixing was performed. [Official NSTDB](https://physionet.org/content/nstdb/1.0.0/).

The documented schedule is initial 300 seconds clean, followed by alternating 120-second noisy/clean intervals, clipped to record end. Each full record was filtered once; intervals restrict scoring and create no new filter boundaries. Parent detections were rescored on the same derivative references and intervals for a paired comparator. [WFDB nst protocol](https://physionet.org/physiotools/wag/nst-1.htm), [exact interval manifest](nstdb-intervals.json), [reference alignment audit](nstdb-reference-alignment.json).

{table(noise[noise.condition == "noisy"], ["channel", "snr_db", "parents", "tp", "fp", "fn", "sensitivity", "ppv", "f1"])}

Clean and initial-clean conditions are retained in [NSTDB pooled metrics](nstdb-pooled.csv). [Parent/channel metrics](nstdb-parent-channel.csv) include corresponding parent counts, while [interval metrics](nstdb-interval-metrics.csv) preserve every scheduled interval and full-record runtime. SNR is a documented perturbation level, not a quality label or a detector acceptance threshold. **Only two original parent records support these derivatives; they cannot establish population generalization.**

![NSTDB performance and reference support](nstdb-performance.png)

## J. Scope and limitations

This measures reference-beat detection at native 360 Hz and descriptive effects of frozen filtering/qualified boundaries. It does not validate diagnosis, arrhythmia classification, true R-landmark timing, waveform morphology fidelity, NN-labelled HRV, other populations/devices/rates, real-time acquisition, or universal clinical safety. MIT-BIH is a historical, selected cohort; channels share events, 201/202 share a subject, gap cases repeat signals, and NSTDB has only two parents. No inferential confidence intervals were calculated. No thresholds, cutoffs, refractory periods or gap distances were optimized. Class-specific false-positive attribution, clean-waveform natural-edge accuracy, `bxb` equivalence, and non-360-Hz clinical detector performance are **not measured**.

Flutter intervals total {activity[activity.channel == 0].seconds.sum():.6f} seconds across original records; activity across two channels totals {int(activity.detector_activity.sum())} returned peaks. These are not scored as ordinary beats and do not establish accuracy in flutter/fibrillation.

## K. Remediation decision and preserved systems

**REMEDIATION REQUIRED.** In particular, record 104/channel 0 misses 999 of 2,229 ordinary reference beats while the full signal remains observed; broader channel/morphology limitations and paired gap-boundary losses are quantified above. The follow-up must establish a controlled scientific change and separate evaluation, preserving these results as its baseline. This decision does not nominate a replacement detector, select a new threshold, or infer a guard band from a plot or padding length. No remediation implementation is included here.

Production quality models, coefficients, features, labels, thresholds, dataset splits, SQIs and assistant provider/model configuration were not edited. Priority #1 provenance, original analytical results, gap-safe RR and parent-based selections remain unchanged. The sole existing production-file edit is import sorting in `pipeline.py`; source-body and imported-name equivalence are verified separately. Protected hashes and final tests are recorded below and in the machine-readable verification files.

## Reproduction, artifacts and verification

From `backend`, using the existing environment and audited caches:

```powershell
.\\.venv\\Scripts\\python.exe -m research.priority2.prepare
.\\.venv\\Scripts\\python.exe -m pytest -q tests/test_priority2_evaluation.py
.\\.venv\\Scripts\\python.exe -m research.priority2.run baseline
.\\.venv\\Scripts\\python.exe -m research.priority2.run responses
.\\.venv\\Scripts\\python.exe -m research.priority2.run engineering-edges
.\\.venv\\Scripts\\python.exe -m research.priority2.run gaps --workers 2
.\\.venv\\Scripts\\python.exe -m research.priority2.run nstdb
.\\.venv\\Scripts\\python.exe -m research.priority2.summarize
.\\.venv\\Scripts\\python.exe -m research.priority2.verify
```

Preparation verifies identical frozen manifests on rerun. Gap execution resumes completed case outputs; verification checks completeness and source/data hashes. To perform a fully fresh repetition use a separate checkout/output copy; never overwrite the evidence with a tuned detector. Large raw arrays, original data and per-event gzip CSVs remain in ignored research directories; compact tables, plots, manifests and this report are versionable under `docs/priority2`. Every figure has underlying raw values and denominator tables. [Artifact inventory](artifact-inventory.json) lists checksums, sizes and roles; [reproducibility](reproducibility.json) records package versions/source hashes/stage timings.

Files added by this task are `backend/research/priority2/{{__init__,evaluation,prepare,run,summarize,verify}}.py`, `backend/tests/test_priority2_evaluation.py`, and the artifacts listed in `docs/priority2/artifact-inventory.json`. Existing `backend/app/processing/pipeline.py` has only the documented import-order correction. Other pre-existing working-tree changes belong to earlier tasks and were preserved. No test expectation or tolerance from Priority #1 was loosened.

Final checks:

```json
{json.dumps(checks, indent=2)}
```

The initial evaluator test run caught an incorrect test-fixture annotation-array length (one extra symbol): 34 passed, 1 failed. The corrected evaluator then passed 35 tests. Two independent checks increased the suite to 37 evaluator tests and the full suite passed 340 tests. A later preparation rerun exposed tuple/list comparison after JSON serialization; canonical JSON comparison fixed the reload check without changing any sealed bytes, and a regression test raised evaluator coverage to 38. The preparation rerun then verified the same pre-evaluation design. Final full-suite results appear above. Scoring/production behavior was not altered to accommodate benchmark results.
"""
    (DOCS / "README.md").write_text(text, encoding="utf-8")


def main():
    baseline, refs, _dets, summary = summarize_baseline()
    _gaps, families = summarize_gaps()
    noise = summarize_nstdb()
    plots(baseline, refs)
    report(baseline, summary, families, noise)
    write_json(
        DOCS / "decision.json",
        {
            "decision": "REMEDIATION REQUIRED",
            "production_behavior_changed": False,
            "basis": "Substantial reproducible misses in observed MIT-BIH record/channel strata and paired gap-boundary losses; see measured tables. No post-hoc clinical pass/fail criterion.",
            "guard_band_established": False,
            "next_step": "Separately authorized controlled remediation; no tuning in this task",
        },
    )
    print("Wrote Priority #2 descriptive summaries, eight figures and report", flush=True)


if __name__ == "__main__":
    main()
