"""Descriptive baseline root-cause tables and deterministic trace figures."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from research.priority2r.io import DOCS, RESULTS, csv_rows, plain
from research.priority2r.phase1 import ROOT, immutable, read

LABELS = {
    "below_threshold": "threshold",
    "candidate_distance_suppression": "initial separation",
    "endpoint_rejection": "endpoint rejection",
    "refined_peak_competition": "refined competition",
    "refinement_displacement": "refinement moved outside tolerance",
    "returned_outside_tolerance": "refinement outside tolerance",
}
COLORS = ["#c64b4b", "#777777", "#277da1", "#43aa8b", "#7157a3", "#ed9b40"]


def quantiles(values):
    values = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float)
    valid = values[np.isfinite(values)]
    return {
        "finite": len(valid),
        "unavailable": len(values) - len(valid),
        **{f"p{q}": float(np.percentile(valid, q)) if len(valid) else None for q in (0, 5, 50, 95, 100)},
    }


def run():
    assert read(DOCS / "baseline-trace-complete.json")["exact_equal"]
    paths = sorted((RESULTS / "baseline").glob("*-references.csv.gz"))
    columns = [
        "record",
        "channel",
        "lead",
        "fs",
        "sample",
        "symbol",
        "evaluable",
        "matched",
        "stage",
        "evidence_candidate_local",
        "candidate_energy",
        "candidate_threshold",
        "energy_threshold_ratio",
        "qrs_max_abs_in_existing_refinement_radius",
        "refinement_shift_samples",
        "refinement_median",
        "refined_sample",
        "actual_decision",
        "previous_reference_samples",
        "next_reference_samples",
    ]
    refs = pd.concat([pd.read_csv(path, usecols=columns) for path in paths], ignore_index=True)
    refs = refs[refs.evaluable].copy()
    refs["matched"] = refs.matched.astype(bool)
    metrics = pd.read_csv(DOCS / "baseline-trace-metrics.csv")
    counts = (
        refs.groupby(["record", "channel", "lead", "symbol", "stage"])
        .size()
        .rename("references")
        .reset_index()
    )
    csv_rows(DOCS / "baseline-stage-symbol-counts.csv", counts.to_dict("records"))
    features = [
        "qrs_max_abs_in_existing_refinement_radius",
        "candidate_energy",
        "candidate_threshold",
        "energy_threshold_ratio",
        "refinement_shift_samples",
        "refinement_median",
        "previous_reference_samples",
        "next_reference_samples",
    ]
    distributions = []
    for (channel, matched, symbol), frame in refs.groupby(["channel", "matched", "symbol"]):
        for feature in features:
            distributions.append(
                {
                    "channel": channel,
                    "matched": matched,
                    "symbol": symbol,
                    "references": len(frame),
                    "feature": feature,
                    **quantiles(frame[feature]),
                }
            )
    csv_rows(DOCS / "baseline-feature-distributions.csv", distributions)
    target = refs[refs.record == 104]
    record104 = []
    for channel, frame in target.groupby("channel"):
        item = metrics[(metrics.record == 104) & (metrics.channel == channel)].iloc[0]
        groups = []
        for (symbol, matched), group in frame.groupby(["symbol", "matched"]):
            groups.append(
                {
                    "symbol": symbol,
                    "matched": matched,
                    "references": len(group),
                    "features": {feature: quantiles(group[feature]) for feature in features},
                }
            )
        record104.append(
            {
                "channel": channel,
                "lead": item.lead,
                "references": len(frame),
                "tp": int(item.tp),
                "fp": int(item.fp),
                "fn": int(item.fn),
                "sensitivity": float(item.sensitivity),
                "ppv": float(item.ppv),
                "f1": float(item.f1),
                "stage_counts": frame.stage.value_counts().to_dict(),
                "symbol_features": groups,
            }
        )
    chosen = target[target.channel == 0]
    examples = [
        group.sort_values("sample").iloc[0].to_dict()
        for _, group in chosen[~chosen.matched].groupby("stage", sort=True)
    ]
    examples.append(chosen[chosen.matched].sort_values("sample").iloc[0].to_dict())
    # DataFrame missing diagnostic fields become explicit nulls in the compact JSON.
    examples = [
        {
            key: None if isinstance(value, float) and not np.isfinite(value) else value
            for key, value in row.items()
        }
        for row in examples
    ]
    immutable(
        DOCS / "record104-analysis.json",
        plain(
            {
                "channels": record104,
                "examples": examples,
                "selection_rule": "First missed reference in each nonempty primary stage on channel 0, in original-time order; first matched reference as control",
                "primary_label_note": "returned_outside_tolerance identifies the selected refinement extremum, which may subsequently be endpoint-rejected; see actual_decision. It does not assert that a final detection was returned.",
                "physiological_cause": "Not established by trace alone; lower detector-band amplitude or energy relative to the actual threshold is descriptive. No record/class-specific rule or threshold tuning was introduced.",
            }
        ),
    )
    stage_plot(refs, metrics)
    symbol_plot(refs)
    energy_plot(refs)
    examples_plot(examples)
    immutable(
        DOCS / "baseline-figure-data.json",
        {
            "failure-stage-record.png": "baseline-stage-symbol-counts.csv; summed over symbols, misses only; denominators baseline-trace-metrics.csv",
            "failure-stage-symbol.png": "baseline-stage-symbol-counts.csv; summed over records; all reference support shown",
            "energy-threshold.png": {
                "input_files": [p.relative_to(ROOT).as_posix() for p in paths],
                "columns": ["channel", "matched", "candidate_energy", "candidate_threshold"],
                "sampling": "all finite positive candidate-energy/threshold points; displayed support and unavailable counts",
            },
            "record104-traces.png": {
                "selection": "record104-analysis.json",
                "arrays": "backend/research/results/priority2r/phase2/baseline/104-0-arrays.npz",
                "point_values": "backend/research/results/priority2r/phase2/figures/record104-*.csv.gz",
            },
        },
    )
    print("Baseline root-cause tables and four scientific figures written", flush=True)


def stage_plot(refs, metrics):
    fig, axes = plt.subplots(1, 2, figsize=(15, 13), sharey=True)
    records = sorted(refs.record.unique())
    for channel, ax in enumerate(axes):
        frame = refs[(refs.channel == channel) & ~refs.matched]
        bottom = np.zeros(len(records))
        for (stage, label), color in zip(LABELS.items(), COLORS, strict=True):
            counts = (
                frame[frame.stage == stage].groupby("record").size().reindex(records, fill_value=0).to_numpy()
            )
            ax.barh(np.arange(len(records)), counts, left=bottom, color=color, label=label)
            bottom += counts
        channel_metrics = metrics[metrics.channel == channel]
        ax.set_title(
            f"Stored channel {channel}: {int(channel_metrics.fn.sum()):,} misses / {int((channel_metrics.tp + channel_metrics.fn).sum()):,} references"
        )
        ax.set_xlabel("Missed reference observations")
        ax.set_yticks(np.arange(len(records)), [str(r) for r in records], fontsize=8)
        ax.grid(axis="x", alpha=0.2)
        ax.set_axisbelow(True)
    axes[0].invert_yaxis()
    axes[0].set_ylabel("MIT-BIH record — exposed development data")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=3, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(DOCS / "failure-stage-record.png", dpi=150)
    plt.close(fig)


def symbol_plot(refs):
    from research.priority2.evaluation import BEAT_SYMBOLS

    symbols = sorted(BEAT_SYMBOLS)
    fig, axes = plt.subplots(1, 2, figsize=(15, 7))
    for channel, ax in enumerate(axes):
        frame = refs[refs.channel == channel]
        support = frame.groupby("symbol").size().reindex(symbols, fill_value=0)
        misses = frame[~frame.matched]
        bottom = np.zeros(len(symbols))
        for (stage, label), color in zip(LABELS.items(), COLORS, strict=True):
            values = (
                misses[misses.stage == stage]
                .groupby("symbol")
                .size()
                .reindex(symbols, fill_value=0)
                .to_numpy()
            )
            ax.barh(np.arange(len(symbols)), values, left=bottom, color=color, label=label)
            bottom += values
        ax.set_yticks(
            np.arange(len(symbols)), [f"{symbol}   n={support[symbol]:,}" for symbol in symbols], fontsize=8
        )
        ax.set_xlabel("Missed reference observations")
        ax.set_title(f"Channel {channel}; annotation classes, not diagnoses")
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0.2)
        ax.set_axisbelow(True)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=3, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    fig.savefig(DOCS / "failure-stage-symbol.png", dpi=150)
    plt.close(fig)


def energy_plot(refs):
    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    for channel in (0, 1):
        cohort = refs[refs.channel == channel]
        valid = cohort[
            np.isfinite(cohort.candidate_energy)
            & np.isfinite(cohort.candidate_threshold)
            & (cohort.candidate_energy > 0)
            & (cohort.candidate_threshold > 0)
        ]
        lower = min(valid.candidate_energy.min(), valid.candidate_threshold.min())
        upper = max(valid.candidate_energy.max(), valid.candidate_threshold.max())
        for column, matched in enumerate((True, False)):
            ax = axes[channel, column]
            points = valid[valid.matched == matched]
            density = ax.hexbin(
                points.candidate_threshold,
                points.candidate_energy,
                gridsize=55,
                bins="log",
                xscale="log",
                yscale="log",
                mincnt=1,
                cmap="viridis",
            )
            ax.plot(
                [lower, upper], [lower, upper], "--", color="#c64b4b", linewidth=1, label="energy = threshold"
            )
            ax.set(
                xlim=(lower, upper),
                ylim=(lower, upper),
                xlabel="Actual candidate threshold",
                ylabel="Candidate energy",
            )
            missing = len(cohort[cohort.matched == matched]) - len(points)
            ax.set_title(
                f"Channel {channel}, {'matched' if matched else 'missed'}: n={len(points):,}; unavailable/nonpositive={missing}"
            )
            fig.colorbar(density, ax=ax, label="Reference observations per cell")
    fig.suptitle("Candidate energy and used threshold — descriptive opportunity-path evidence", fontsize=13)
    fig.tight_layout()
    fig.savefig(DOCS / "energy-threshold.png", dpi=150)
    plt.close(fig)


def examples_plot(examples):
    with np.load(RESULTS / "baseline/104-0-arrays.npz") as archive:
        arrays = {key: archive[key] for key in archive.files}
    fs = 360
    fig, axes = plt.subplots(len(examples), 3, figsize=(16, 3.1 * len(examples)), squeeze=False)
    for i, row in enumerate(examples):
        sample = int(row["sample"])
        start, end = max(0, sample - 4 * fs), min(len(arrays["energy"]), sample + 4 * fs + 1)
        indices = np.arange(start, end)
        records = [
            {
                "sample": int(index),
                "time_seconds": index / fs,
                **{
                    key: float(arrays[key][index])
                    for key in ("display_filtered", "qrs", "energy", "thresholds")
                },
            }
            for index in indices
        ]
        csv_rows(RESULTS / "figures" / f"record104-{row['stage']}.csv.gz", records)
        for j, key in enumerate(("display_filtered", "qrs", "energy")):
            ax = axes[i, j]
            ax.plot(indices / fs, arrays[key][indices], linewidth=0.85, color="#234c6b", label=key)
            ax.axvline(sample / fs, color="black", linestyle="--", linewidth=0.9, label="reference")
            candidate = row["evidence_candidate_local"]
            if candidate is not None:
                ax.axvline(candidate / fs, color="#da8c22", linestyle=":", linewidth=1, label="candidate")
            if row["refined_sample"] is not None:
                ax.axvline(
                    row["refined_sample"] / fs,
                    color="#7157a3",
                    linestyle="-.",
                    linewidth=0.9,
                    label="refinement extremum",
                )
            if key == "energy":
                ax.plot(
                    indices / fs,
                    arrays["thresholds"][indices],
                    color="#b34646",
                    linewidth=1,
                    label="used threshold",
                )
            ax.set_xlim(start / fs, (end - 1) / fs)
            ax.set_xlabel("Original time (s)")
            ax.set_ylabel("mV" if key != "energy" else "Squared gradient moving mean")
            ax.grid(alpha=0.2)
            ax.set_title(
                f"{LABELS.get(row['stage'], row['stage'])}; ref={sample}, symbol={row['symbol']}\n{key}",
                fontsize=10,
            )
            if i == 0:
                ax.legend(fontsize=7, loc="upper right")
    fig.suptitle(
        "Record 104 / stored channel 0 (V5) — deterministic first examples; extrema are not validated R landmarks",
        fontsize=13,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(DOCS / "record104-traces.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    run()
