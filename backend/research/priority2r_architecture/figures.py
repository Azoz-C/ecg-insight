"""Generate source-linked figures for the sealed detector architecture study."""

import argparse
import csv
import json
import os
from collections import Counter, defaultdict
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from research.priority2r_phase3.common import ROOT, digest

DOCS = ROOT / "docs/priority2r/architecture-cycle"
FIG_DIR = DOCS / "figures"
COLORS = {
    "frozen_current": "#4c566a",
    "wfdb_xqrs_4_3_1_default": "#1f77b4",
    "wfdb_gqrs_4_3_1_default": "#d97706",
}
LABELS = {
    "frozen_current": "Frozen current",
    "wfdb_xqrs_4_3_1_default": "WFDB XQRS 4.3.1 default",
    "wfdb_gqrs_4_3_1_default": "WFDB GQRS 4.3.1 default",
}
SOURCES = {
    "native": "docs/priority2r/architecture-cycle/architecture-native-full-results.csv",
    "record": "docs/priority2r/architecture-cycle/architecture-native-record-results.csv",
    "symbol": "docs/priority2r/architecture-cycle/architecture-native-symbol-results.csv",
    "timing": "docs/priority2r/architecture-cycle/architecture-native-timing.csv",
    "recovery": "docs/priority2r/architecture-cycle/architecture-current-threshold-miss-recovery.csv",
    "record104": "docs/priority2r/architecture-cycle/architecture-record104-results.csv",
    "localization": "docs/priority2r/architecture-cycle/architecture-localization-results.csv",
    "boundary": "docs/priority2r/architecture-cycle/architecture-boundary-summary.csv",
    "boundary_rows": "docs/priority2r/architecture-cycle/architecture-boundary-results.csv",
    "gap": "docs/priority2r/architecture-cycle/architecture-gap-results.csv",
    "context": "docs/priority2r/architecture-cycle/architecture-context-results.csv",
    "context_inputs": "docs/priority2r/cycle2/short-span-context-results.csv",
    "nstdb": "docs/priority2r/architecture-cycle/architecture-nstdb-results.csv",
}


def read_rows(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def number(row, key, default=None):
    value = row.get(key)
    return default if value in (None, "") else float(value)


def add_figure(fig, name, source_keys, note, *, overwrite=False):
    path = FIG_DIR / name
    if path.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite figure: {path}")
    write_path = path.with_name(path.stem + ".tmp" + path.suffix) if overwrite else path
    fig.savefig(write_path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    if overwrite:
        os.replace(write_path, path)
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "sha256": digest(path),
        "bytes": path.stat().st_size,
        "source_artifacts": [
            {"path": SOURCES[key], "sha256": digest(ROOT / SOURCES[key])}
            for key in source_keys
        ],
        "interpretation_and_denominator": note,
    }


def generate(*, overwrite=False):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "figure.titlesize": 13})
    figures = []

    # 1. Per-record paired sensitivity and PPV.
    rows = read_rows(ROOT / SOURCES["record"])
    by_record = defaultdict(dict)
    for row in rows:
        by_record[row["record"]][row["architecture"]] = row
    fig, ax = plt.subplots(figsize=(7.5, 6.2))
    for record_rows in by_record.values():
        ordered = [record_rows[a] for a in COLORS if a in record_rows]
        if len(ordered) == 3 and all(
            row.get("metric_status", "scored") == "scored"
            and row.get("ppv") not in (None, "")
            and row.get("sensitivity") not in (None, "")
            for row in ordered
        ):
            ax.plot(
                [float(r["ppv"]) for r in ordered],
                [float(r["sensitivity"]) for r in ordered],
                color="#aab1ba", linewidth=0.55, alpha=0.48, zorder=1,
            )
    for architecture, color in COLORS.items():
        selected = [
            r for r in rows
            if r["architecture"] == architecture
            and r.get("metric_status", "scored") == "scored"
            and r.get("sensitivity") not in (None, "")
            and r.get("ppv") not in (None, "")
        ]
        ax.scatter(
            [float(r["ppv"]) for r in selected],
            [float(r["sensitivity"]) for r in selected],
            s=25, color=color, alpha=0.8, label=f"{LABELS[architecture]} (n={len(selected)} complete records)", zorder=2,
        )
    ax.set(xlim=(0, 1.02), ylim=(0, 1.02), xlabel="Positive predictive value", ylabel="Sensitivity")
    ax.grid(True, alpha=0.24)
    ax.legend(loc="lower left", frameon=True, fontsize=8)
    ax.set_title("Paired full-record sensitivity and PPV")
    figures.append(add_figure(fig, "01_full_record_paired_se_ppv.png", ["record"], "Each point is one MIT-BIH record scored across both stored channels. Incomplete records are omitted from paired points and reported as unavailable; gray segments pair complete architectures within the same record. Axes show the full 0–1 scale.", overwrite=overwrite))

    # 2. Matched-event native/localized timing-offset distributions, streamed.
    bins = np.arange(-150, 150.1, 5)
    histograms = defaultdict(lambda: np.zeros(len(bins) - 1, dtype=np.int64))
    timing_counts = Counter()
    with (ROOT / SOURCES["timing"]).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row.get("false_positive", "").lower() == "true" or row.get("signed_offset_ms") in (None, ""):
                continue
            key = (row["architecture"], row["mode"])
            value = float(row["signed_offset_ms"])
            if -150 <= value <= 150:
                index = int(np.searchsorted(bins, value, side="right") - 1)
                if 0 <= index < len(bins) - 1:
                    histograms[key][index] += 1
                    timing_counts[key] += 1
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    groups = [
        ("frozen_current", [("frozen_current", "native_project_output")]),
        ("wfdb_xqrs_4_3_1_default", [("wfdb_xqrs_4_3_1_default", "native_qrs_fiducial"), ("wfdb_xqrs_4_3_1_default", "localized_beat_extremum")]),
        ("wfdb_gqrs_4_3_1_default", [("wfdb_gqrs_4_3_1_default", "native_qrs_fiducial"), ("wfdb_gqrs_4_3_1_default", "localized_beat_extremum")]),
    ]
    for ax, (architecture, keys) in zip(axes, groups, strict=True):
        for key in keys:
            counts = histograms[key]
            total = int(counts.sum())
            density = counts / max(total, 1)
            label = "native" if key[1] in ("native_project_output", "native_qrs_fiducial") else "localized"
            ax.step(bins[:-1], density, where="post", color=COLORS[architecture], linestyle="-" if label == "native" else "--", label=f"{label} (n={total:,})")
        ax.axvline(0, color="black", linewidth=0.7)
        ax.axvline(-150, color="#777", linewidth=0.6, linestyle=":")
        ax.axvline(150, color="#777", linewidth=0.6, linestyle=":")
        ax.set(xlim=(-150, 150), xlabel="Signed timing offset (ms)", title=LABELS[architecture])
        ax.grid(True, alpha=0.2)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("Fraction of matched events per 5 ms bin")
    fig.suptitle("Matched-event timing offsets under the frozen ±150 ms comparator")
    figures.append(add_figure(fig, "02_timing_offset_distributions.png", ["timing"], "All matched events in the native timing table are streamed into 5 ms bins; unmatched detections are excluded. Each panel labels its matched-event denominator; x-axis retains the full inclusive comparator window.", overwrite=overwrite))

    # 3. Recovery of the frozen 8,920 below-threshold miss references.
    rows = read_rows(ROOT / SOURCES["recovery"])
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    categories = [("wfdb_xqrs_4_3_1_default", "native_matched", "XQRS native"), ("wfdb_xqrs_4_3_1_default", "localized_matched", "XQRS localized"), ("wfdb_gqrs_4_3_1_default", "native_matched", "GQRS native"), ("wfdb_gqrs_4_3_1_default", "localized_matched", "GQRS localized")]
    xpos = np.arange(len(categories))
    recovered = [sum(r[field] == "True" for r in rows if r["architecture"] == arch) for arch, field, _ in categories]
    unavailable = [sum(r.get("metric_status") == "unavailable" for r in rows if r["architecture"] == arch) for arch, _, _ in categories]
    remaining = [8920 - found - missing for found, missing in zip(recovered, unavailable, strict=True)]
    colors = [COLORS[arch] for arch, _, _ in categories]
    ax.bar(xpos, recovered, color=colors, label="Matched")
    ax.bar(xpos, remaining, bottom=recovered, color="#cbd5e1", edgecolor="white", label="Unmatched (scored)")
    ax.bar(xpos, unavailable, bottom=np.asarray(recovered) + np.asarray(remaining), color="#f59e0b", edgecolor="white", hatch="//", label="Timeout (unavailable)")
    for x, value in zip(xpos, recovered, strict=True):
        index = int(x)
        available = 8920 - unavailable[index]
        ax.text(x, value + 100, f"{value:,}/{available:,} scored", ha="center", fontsize=8)
        if unavailable[index]:
            ax.text(
                x,
                recovered[index] + remaining[index] + unavailable[index] / 2,
                f"{unavailable[index]:,} unavailable",
                ha="center",
                va="center",
                fontsize=7,
            )
    ax.set(xticks=xpos, xticklabels=[c[2] for c in categories], ylabel="Frozen below-threshold references", ylim=(0, 9800))
    fig.suptitle("Recovery of the same 8,920 frozen miss references", y=0.97)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, fontsize=8)
    ax.grid(axis="y", alpha=0.2)
    fig.subplots_adjust(top=0.79)
    figures.append(add_figure(fig, "03_frozen_threshold_miss_recovery.png", ["recovery"], "Each bar begins with the same 8,920 frozen references. The 793 GQRS references without a returned full-record result are explicitly hatched and labeled unavailable; recoveries use only scored references. All matches use the unchanged one-to-one inclusive 150 ms comparator.", overwrite=overwrite))

    # 4. Record 104/channel 0 sentinel.
    rows = read_rows(ROOT / SOURCES["record104"])
    rows = [r for r in rows if r["record"] == "104" and r["channel"] == "0"]
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    labels = [f"{LABELS[r['architecture']]}\n{r['mode'].replace('_', ' ')}" for r in rows]
    x = np.arange(len(rows))
    width = 0.25
    for offset, field, label, color in ((-width, "tp", "TP / 2,229 refs", "#2f855a"), (0, "fp", "FP", "#c53030"), (width, "fn", "FN", "#805ad5")):
        vals = [int(float(r[field])) for r in rows]
        ax.bar(x + offset, vals, width, label=label, color=color)
    ax.set(xticks=x, xticklabels=labels, ylabel="Count", title="Record 104 / channel 0: recovery with false-detection tradeoff")
    ax.grid(axis="y", alpha=0.2)
    ax.legend(ncols=3)
    ax.tick_params(axis="x", labelsize=8)
    figures.append(add_figure(fig, "04_record104_channel0.png", ["record104"], "Each row has 2,229 eligible references. TP, FP, and FN are shown separately; the false-detection axis has the same zero baseline and count scale.", overwrite=overwrite))

    # 5. Reference-symbol sensitivity.
    rows = read_rows(ROOT / SOURCES["symbol"])
    grouped = defaultdict(lambda: [0, 0])
    for r in rows:
        if r.get("eligible_references") in (None, "") or r.get("matched_references") in (None, ""):
            continue
        key = (r["architecture"], r["symbol"])
        grouped[key][0] += int(r["matched_references"])
        grouped[key][1] += int(r["eligible_references"])
    symbols = sorted({symbol for _, symbol in grouped}, key=lambda symbol: -sum(grouped[(a, symbol)][1] for a in COLORS))
    fig, ax = plt.subplots(figsize=(11, 5.4))
    x = np.arange(len(symbols))
    for architecture, color in COLORS.items():
        sensitivity = [grouped[(architecture, symbol)][0] / grouped[(architecture, symbol)][1] if grouped[(architecture, symbol)][1] else np.nan for symbol in symbols]
        ax.plot(x, sensitivity, marker="o", markersize=4, linewidth=1.4, color=color, label=LABELS[architecture])
    denominators = [max(grouped[(a, symbol)][1] for a in COLORS) for symbol in symbols]
    ax.set(xticks=x, xticklabels=[f"{s}\n(n≈{n:,})" for s, n in zip(symbols, denominators, strict=True)], ylim=(0, 1.02), ylabel="Sensitivity", xlabel="Reference symbol (displayed denominator is the largest eligible count across architectures)", title="Sensitivity by frozen reference symbol")
    ax.grid(axis="y", alpha=0.22)
    ax.legend()
    ax.tick_params(axis="x", labelsize=8)
    figures.append(add_figure(fig, "05_reference_symbol_sensitivity.png", ["symbol"], "All reference symbols in the native symbol table are included. Sensitivity is total matched references / total eligible references per architecture and symbol; x-axis labels display the largest eligible denominator for context.", overwrite=overwrite))

    # 6. Boundary sentinel matched references and false-detection rate.
    rows = read_rows(ROOT / SOURCES["boundary"])
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.7))
    labels = [f"{'XQRS' if 'xqrs' in r['architecture'] else 'GQRS'}\n{'localized' if r['mode'] == 'localized_beat_extremum' else 'native'}" for r in rows]
    x = np.arange(len(rows))
    tp_bars = axes[0].bar(x, [int(r["tp"]) for r in rows], color=[COLORS[r["architecture"]] for r in rows])
    for bar, row in zip(tp_bars, rows, strict=True):
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2, f"{row['tp']}/200", ha="center", va="bottom", fontsize=8)
    axes[0].set(xticks=x, xticklabels=labels, ylim=(0, 200), ylabel="Matched boundary references", title="Sentinel recovery (denominator 200)")
    fp_bars = axes[1].bar(x, [float(r["false_detections_per_observed_hour"]) for r in rows], color=[COLORS[r["architecture"]] for r in rows])
    for bar, row in zip(fp_bars, rows, strict=True):
        axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.6, f"{float(row['false_detections_per_observed_hour']):.1f}", ha="center", va="bottom", fontsize=8)
    axes[1].set(xticks=x, xticklabels=labels, ylabel="False detections / observed hour", title="False detections across the same repeated cases")
    for ax in axes:
        ax.grid(axis="y", alpha=0.22)
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("Immediate-boundary sentinel: sensitivity and false-detection cost")
    figures.append(add_figure(fig, "06_boundary_tp_and_fp_rate.png", ["boundary"], "The sentinel contains 200 fixed references. False detections are aggregated across repeated gap-descendant cases over 339,426 observed seconds (94.3 hours); descendants are not independent subjects. Native and localized rows are retained separately.", overwrite=overwrite))

    # 7. Same-side context response heatmaps, joined in the sealed row order.
    input_rows = read_rows(ROOT / SOURCES["context_inputs"])
    context_rows = read_rows(ROOT / SOURCES["context"])
    modes = ["native_qrs_fiducial", "localized_beat_extremum"]
    architectures = ["wfdb_xqrs_4_3_1_default", "wfdb_gqrs_4_3_1_default"]
    stride = len(architectures) * len(modes)
    if len(context_rows) != len(input_rows) * stride:
        raise AssertionError("Context results no longer align row-for-row with the sealed 11,880-pair input table")
    context_counts = defaultdict(lambda: [0, 0])
    for i, source in enumerate(input_rows):
        group = context_rows[i * stride : (i + 1) * stride]
        identities = {(r["record"], r["channel"], r["sample"]) for r in group}
        if identities != {(source["record"], source["channel"], source["sample"])}:
            raise AssertionError(f"Context result/input identity mismatch at input row {i}")
        expected_modes = {(architecture, mode) for architecture in architectures for mode in modes}
        if {(row["architecture"], row["mode"]) for row in group} != expected_modes:
            raise AssertionError(f"Context architecture/mode mismatch at input row {i}")
        pre, post = int(source["requested_pre_samples"]), int(source["requested_post_samples"])
        for row in group:
            key = (row["architecture"], row["mode"], pre, post)
            context_counts[key][0] += int(row["target_matched"] == "True")
            context_counts[key][1] += 1
    sizes = (28, 90, 180, 360, 720, 2880)
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 9.1), constrained_layout=True)
    image = None
    for index, (architecture, mode) in enumerate((
        ("wfdb_xqrs_4_3_1_default", modes[0]),
        ("wfdb_xqrs_4_3_1_default", modes[1]),
        ("wfdb_gqrs_4_3_1_default", modes[0]),
        ("wfdb_gqrs_4_3_1_default", modes[1]),
    )):
        ax = axes.flat[index]
        matrix = np.zeros((len(sizes), len(sizes)), dtype=float)
        for i, pre in enumerate(sizes):
            for j, post in enumerate(sizes):
                matched, denominator = context_counts[(architecture, mode, pre, post)]
                if denominator != 330:
                    raise AssertionError(f"Unexpected context denominator {denominator} for {architecture}/{pre}/{post}")
                matrix[i, j] = matched / denominator
        image = ax.imshow(matrix, vmin=0, vmax=1, cmap="viridis", aspect="auto")
        ax.set(xticks=np.arange(6), xticklabels=sizes, yticks=np.arange(6), yticklabels=sizes, xlabel="Requested post-beat samples", ylabel="Requested pre-beat samples", title=f"{LABELS[architecture]} — {mode.replace('_', ' ')}")
        for i, pre in enumerate(sizes):
            for j, post in enumerate(sizes):
                matched, denominator = context_counts[(architecture, mode, pre, post)]
                ax.text(j, i, f"{matched}/330", ha="center", va="center", color="white" if matrix[i, j] < 0.52 else "black", fontsize=7)
    fig.colorbar(image, ax=axes, label="Target reference matched / 330 selected strata", shrink=0.86)
    fig.suptitle("Same-side context response (exposed development only)")
    figures.append(add_figure(fig, "07_same_side_context_response.png", ["context", "context_inputs"], "Each cell uses the 330 frozen selected strata for one requested pre/post context pair. Result rows are paired to the sealed Cycle-2 input table in original order, preserving duplicate windows caused by record-edge clipping; no minimum context duration is inferred.", overwrite=overwrite))

    # 8. Gap descendants: lost/gained matches relative to each architecture's own full record.
    rows = read_rows(ROOT / SOURCES["gap"])
    gap_metrics = defaultdict(lambda: [0, 0])
    for row in rows:
        arch, mode = row["architecture"], row["mode"]
        if arch == "frozen_current":
            continue
        prefix = "native" if mode == "native_qrs_fiducial" else "localized"
        key = (arch, mode)
        gap_metrics[key][0] += int(row.get(f"{prefix}_lost_vs_own_full_record") or 0)
        gap_metrics[key][1] += int(row.get(f"{prefix}_gained_vs_own_full_record") or 0)
    keys = sorted(gap_metrics)
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = np.arange(len(keys))
    width = 0.35
    ax.bar(x - width / 2, [gap_metrics[k][0] for k in keys], width, label="Lost matches after span reset", color="#c53030")
    ax.bar(x + width / 2, [gap_metrics[k][1] for k in keys], width, label="Gained matches after span reset", color="#2f855a")
    labels = [f"{LABELS[a]}\n{m.replace('_', ' ')}" for a, m in keys]
    ax.set(xticks=x, xticklabels=labels, ylabel="Reference-match changes across 592 gap cases", title="Gap descendants: change from each detector's own uninterrupted output")
    ax.grid(axis="y", alpha=0.22)
    ax.legend()
    ax.tick_params(axis="x", labelsize=8)
    figures.append(add_figure(fig, "08_gap_lost_and_gained_matches.png", ["gap"], "Bars sum reference matches lost/gained across 592 deterministic gap descendants relative to the same architecture's full-record output. Repeated descendants are development cases, not independent subjects.", overwrite=overwrite))

    # 9. NSTDB native and localized misses/false detections by SNR.
    rows = read_rows(ROOT / SOURCES["nstdb"])
    snrs = sorted({int(float(r["snr_db"])) for r in rows})
    plot_groups = [("frozen_current", "native_project_output", "Frozen current native"), ("wfdb_xqrs_4_3_1_default", "native_qrs_fiducial", "XQRS native"), ("wfdb_xqrs_4_3_1_default", "localized_beat_extremum", "XQRS localized"), ("wfdb_gqrs_4_3_1_default", "native_qrs_fiducial", "GQRS native"), ("wfdb_gqrs_4_3_1_default", "localized_beat_extremum", "GQRS localized")]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    for arch, mode, label in plot_groups:
        selected = [r for r in rows if r["architecture"] == arch and r["mode"] == mode]
        fp_by_snr, fn_by_snr = [], []
        for snr in snrs:
            group = [r for r in selected if int(float(r["snr_db"])) == snr]
            fp_by_snr.append(sum(int(float(r["fp"])) for r in group))
            fn_by_snr.append(sum(int(float(r["fn"])) for r in group))
        style = "--" if mode == "localized_beat_extremum" else "-"
        marker = "s" if mode == "localized_beat_extremum" else "o"
        axes[0].plot(snrs, fn_by_snr, color=COLORS[arch], linestyle=style, marker=marker, label=label)
        axes[1].plot(snrs, fp_by_snr, color=COLORS[arch], linestyle=style, marker=marker, label=label)
    axes[0].set(xlabel="NSTDB SNR (dB)", ylabel="Unmatched references across 56 interval rows", title="False negatives")
    axes[1].set(xlabel="NSTDB SNR (dB)", ylabel="Unmatched detections across 56 interval rows", title="False positives")
    for ax in axes:
        ax.set_xticks(snrs)
        ax.grid(True, alpha=0.22)
    axes[1].legend(fontsize=7, loc="upper right")
    fig.suptitle("NSTDB exposed-development intervals by SNR")
    figures.append(add_figure(fig, "09_nstdb_by_snr.png", ["nstdb"], "Counts sum over 56 repeated interval rows per SNR across two exposed parent records; they are not independent beats or subjects. Native and localized alternatives are distinguished by solid and dashed lines.", overwrite=overwrite))

    # 10. Per-channel native versus localized timing summaries.
    rows = read_rows(ROOT / SOURCES["localization"])
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 5.0))
    for architecture in ("wfdb_xqrs_4_3_1_default", "wfdb_gqrs_4_3_1_default"):
        selected = [r for r in rows if r["architecture"] == architecture]
        native_signed, localized_signed, native_abs, localized_abs = [], [], [], []
        for row in selected:
            native = json.loads(row["native_metrics"])
            localized = json.loads(row["localized_metrics"])
            if native.get("signed_offset_ms_p50") is None or localized.get("signed_offset_ms_p50") is None:
                continue
            native_signed.append(float(native["signed_offset_ms_p50"]))
            localized_signed.append(float(localized["signed_offset_ms_p50"]))
            native_abs.append(float(native["absolute_offset_ms_p95"]))
            localized_abs.append(float(localized["absolute_offset_ms_p95"]))
        axes[0].scatter(native_signed, localized_signed, s=23, alpha=0.72, color=COLORS[architecture], label=f"{LABELS[architecture]} (n={len(native_signed)} channels)")
        axes[1].scatter(native_abs, localized_abs, s=23, alpha=0.72, color=COLORS[architecture], label=f"{LABELS[architecture]} (n={len(native_abs)} channels)")
    axes[0].plot([-150, 150], [-150, 150], color="#555", linestyle=":", linewidth=0.8)
    axes[0].set(xlim=(-150, 150), ylim=(-150, 150), xlabel="Native median signed offset (ms)", ylabel="Localized median signed offset (ms)", title="Signed p50 per record/channel")
    axes[1].plot([0, 150], [0, 150], color="#555", linestyle=":", linewidth=0.8)
    axes[1].set(xlim=(0, 150), ylim=(0, 150), xlabel="Native p95 absolute offset (ms)", ylabel="Localized p95 absolute offset (ms)", title="Absolute p95 per record/channel")
    for ax in axes:
        ax.grid(True, alpha=0.22)
        ax.legend(fontsize=7)
    fig.suptitle("Native QRS fiducials versus frozen localized beat extrema")
    figures.append(add_figure(fig, "10_native_vs_localized_timing.png", ["localization"], "Each point is one of 96 record/channel pairs with timing available in both modes. Dashed diagonal marks unchanged timing; timing remains comparator agreement, not anatomical landmark validation.", overwrite=overwrite))

    provenance = {
        "status": "passed",
        "created_utc": datetime.now(UTC).isoformat(),
        "generator": "backend/research/priority2r_architecture/figures.py",
        "generator_sha256": digest(Path(__file__)),
        "matplotlib_version": version("matplotlib"),
        "figures": figures,
    }
    target = DOCS / "architecture-figure-provenance.json"
    if target.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite figure provenance: {target}")
    if overwrite:
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8", newline="\n")
        os.replace(temporary, target)
    else:
        target.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"generated {len(figures)} source-linked architecture figures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replace-generated-figures", action="store_true")
    generate(overwrite=parser.parse_args().replace_generated_figures)
