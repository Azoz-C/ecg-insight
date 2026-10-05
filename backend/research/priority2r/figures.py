"""Scientific development figures, entirely derived from retained numerical tables."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from research.priority2r.io import DOCS
from research.priority2r.phase1 import immutable, read

NAMES = {
    "baseline": "Frozen baseline",
    "endpoint_off": "Endpoint rejection off",
    "global_threshold_origin": "Original-coordinate thresholds",
    "candidate_distance_off": "Initial distance off",
    "refinement_off": "Refinement off",
    "consistent_competition_energy": "Consistent competition energy",
    "oracle_display": "Full display slice",
    "oracle_qrs": "+ full QRS slice",
    "oracle_features": "+ full feature slices",
}
BLUE, RED, GREEN = "#277da1", "#c64b4b", "#26846f"


def setup():
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.grid": True,
            "grid.alpha": 0.18,
        }
    )


def labels(rows):
    return [
        f"{r.lower_seconds:g}–{r.upper_seconds:g}" if pd.notna(r.upper_seconds) else f"≥{r.lower_seconds:g}"
        for r in rows.itertuples()
    ]


def save(fig, name, note):
    fig.text(0.01, 0.012, note, fontsize=9, color="#555555")
    fig.tight_layout(rect=(0, 0.045, 1, 0.94))
    fig.savefig(DOCS / name, dpi=170)
    plt.close(fig)


def boundary(name, filename):
    data = pd.read_csv(DOCS / "gap-ablation-distance.csv")
    rows = data[(data.variant == name) & (data.family == "distance_sweep")].sort_values("lower_seconds")
    x, ticklabels = np.arange(len(rows)), labels(rows)
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    fig.suptitle(f"{NAMES[name]}: paired boundary effects", fontsize=16)
    axes[0, 0].bar(x - 0.18, rows.lost_matches, 0.36, label="Lost matches", color=RED)
    axes[0, 0].bar(x + 0.18, rows.gained_matches, 0.36, label="Gained matches", color=GREEN)
    axes[0, 0].set_ylabel("Reference beats")
    axes[0, 0].legend()
    axes[0, 1].bar(x, rows.delta_fp, color=RED)
    axes[0, 1].axhline(0, color="#777777", linewidth=0.7)
    axes[0, 1].set_ylabel("Change in false positives\n(detection distance)")
    axes[1, 0].plot(x, rows.absolute_offset_ms_p95, "o-", color=BLUE, label="Matched absolute offset, p95")
    axes[1, 0].plot(
        x, rows.paired_shift_absolute_ms_p95, "s--", color=GREEN, label="Paired absolute shift, p95"
    )
    axes[1, 0].set_ylabel("Milliseconds")
    axes[1, 0].legend(fontsize=8)
    if name == "endpoint_off":
        axes[1, 1].plot(x, rows.recovered_filter_abs_error_mV_p95, "o-", color=BLUE)
        axes[1, 1].set_ylabel("Recovered detection: p95 absolute\nspan−full filtered difference (mV)")
    else:
        axes[1, 1].bar(x, rows.threshold_changed_at_reference, color=BLUE)
        axes[1, 1].set_yscale("symlog", linthresh=1)
        axes[1, 1].set_ylabel("References whose applied threshold changed\n(symmetric log count)")
    for ax in axes.flat:
        ax.set_xticks(x, ticklabels, rotation=35, ha="right")
        ax.set_xlabel("Distance to new boundary (seconds)")
    save(
        fig,
        filename,
        "256 fixed distance-sweep cases; repeated references. Far endpoint effects occur at original record edges. Empty strata remain unavailable."
        if name == "endpoint_off"
        else "256 pre-existing distance-sweep cases; repeated development references. Empty timing/error strata stay unavailable.",
    )


def oracles():
    data = pd.read_csv(DOCS / "filter-oracle-analysis.csv")
    fig, axes = plt.subplots(1, 3, figsize=(16, 5), sharey=True)
    fig.suptitle("DIAGNOSTIC ORACLES — NOT DEPLOYABLE CANDIDATES", fontsize=16)
    for ax, name in zip(axes, ("oracle_display", "oracle_qrs", "oracle_features"), strict=True):
        rows = data[(data.variant == name) & (data.family == "distance_sweep")].sort_values("lower_seconds")
        x = np.arange(len(rows))
        ax.bar(x - 0.18, rows.stage_lost, 0.36, label="Lost", color=RED)
        ax.bar(x + 0.18, rows.stage_gained, 0.36, label="Gained", color=GREEN)
        ax.plot(x, rows.stage_shifted, "o--", label="Timing shifted", color=BLUE, markersize=4)
        ax.text(
            0.03,
            0.95,
            f"Lost {int(rows.stage_lost.sum())}; gained {int(rows.stage_gained.sum())}\n"
            f"Timing shifted {int(rows.stage_shifted.sum())}",
            transform=ax.transAxes,
            va="top",
            fontsize=9,
        )
        ax.set_title(NAMES[name])
        ax.set_xticks(x, labels(rows), rotation=45, ha="right")
        ax.set_xlabel("Distance to new boundary (seconds)")
    axes[0].set_ylabel("Reference beats relative to preceding stage")
    axes[0].legend(loc="upper right", fontsize=8)
    save(
        fig,
        "oracle-stages.png",
        "Conditional successive substitutions; effects interact and are not independent additive causes. Same eligible spans and frozen comparator.",
    )


def records():
    registry = read(DOCS / "candidate-registry.json")["candidates"]
    all_rows = pd.read_csv(DOCS / "full-ablation-metrics.csv")
    baseline = all_rows[all_rows.variant == "baseline"].set_index(["record", "channel"])
    records = sorted(all_rows.record.unique())
    fig, axes = plt.subplots(len(registry), 2, figsize=(17, 3.2 * len(registry)), squeeze=False)
    fig.suptitle("Candidate tradeoffs on all 48 exposed MIT-BIH records", fontsize=16)
    for row, candidate in enumerate(registry):
        selected = all_rows[all_rows.variant == candidate["ablation_config"]].set_index(["record", "channel"])
        for column, metric in enumerate(("sensitivity", "ppv")):
            ax = axes[row, column]
            for channel, color, marker in ((0, BLUE, "o"), (1, RED, "x")):
                values = [
                    (selected.loc[(record, channel), metric] - baseline.loc[(record, channel), metric]) * 100
                    for record in records
                ]
                ax.plot(
                    np.arange(48),
                    values,
                    marker=marker,
                    color=color,
                    linewidth=0.6,
                    markersize=4,
                    label=f"Stored channel {channel}",
                )
            ax.axhline(0, color="#777777", linewidth=0.7)
            ax.set_title(f"{candidate['candidate_id']} · {metric}")
            ax.set_ylabel("Paired change (percentage points)")
            ax.set_xticks(np.arange(48), records, rotation=90, fontsize=7)
            ax.set_xlabel("Record")
            if row == 0:
                ax.legend(fontsize=8)
    save(
        fig,
        "candidate-record-tradeoffs.png",
        "Zero is unchanged. Both channels remain visible; no record exclusion, aggregate ranking, or candidate lock.",
    )


def candidate_boundaries():
    registry = read(DOCS / "candidate-registry.json")["candidates"]
    data = pd.read_csv(DOCS / "gap-ablation-distance.csv")
    fig, axes = plt.subplots(1, len(registry), figsize=(7 * len(registry), 5), squeeze=False)
    fig.suptitle("Candidate paired lost/gained matches by boundary distance", fontsize=16)
    for ax, candidate in zip(axes[0], registry, strict=True):
        r = data[
            (data.variant == candidate["ablation_config"]) & (data.family == "distance_sweep")
        ].sort_values("lower_seconds")
        x = np.arange(len(r))
        ax.bar(x - 0.18, r.lost_matches, 0.36, label="Lost", color=RED)
        ax.bar(x + 0.18, r.gained_matches, 0.36, label="Gained", color=GREEN)
        ax.set_xticks(x, labels(r), rotation=40, ha="right")
        ax.set_title(candidate["candidate_id"])
        ax.set_ylabel("Reference beats")
        ax.set_xlabel("Distance to new boundary (seconds)")
        ax.legend()
    save(
        fig,
        "candidate-boundary-tradeoffs.png",
        "256 fixed distance-sweep cases. Exact sample distances and every paired outcome remain in the ignored per-reference tables.",
    )


def timing():
    data = pd.read_csv(DOCS / "full-ablation-pooled.csv")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    fig.suptitle("Timing offsets of matched development references", fontsize=16)
    for channel, ax in enumerate(axes):
        r = data[data.channel.astype(str) == str(channel)]
        y = np.arange(len(r))
        middle = r.signed_offset_ms_p50.to_numpy()
        ax.errorbar(
            middle,
            y,
            xerr=[middle - r.signed_offset_ms_p5, r.signed_offset_ms_p95 - middle],
            fmt="o",
            capsize=5,
            color=BLUE,
        )
        ax.axvline(0, color="#777777", linewidth=0.7)
        ax.set_yticks(y, [NAMES[name] for name in r.variant])
        ax.set_xlabel("Detection minus reference (ms)\nPoint: median; whiskers: 5th–95th percentile")
        ax.set_title(f"Stored channel {channel}")
    save(
        fig,
        "timing-offset-quantiles.png",
        "Comparator tolerance remains ±150 ms inclusive. Matched timing distributions condition on each variant's matched set; paired shifts reported separately.",
    )


def run():
    setup()
    boundary("endpoint_off", "boundary-endpoint.png")
    boundary("global_threshold_origin", "boundary-threshold-origin.png")
    oracles()
    records()
    candidate_boundaries()
    timing()
    immutable(
        DOCS / "development-figure-data.json",
        {
            "boundary-endpoint.png": "gap-ablation-distance.csv: endpoint_off, distance_sweep",
            "boundary-threshold-origin.png": "gap-ablation-distance.csv: global_threshold_origin, distance_sweep",
            "oracle-stages.png": "filter-oracle-analysis.csv: distance_sweep, sequential controls",
            "candidate-record-tradeoffs.png": "full-ablation-metrics.csv, candidate-registry.json",
            "candidate-boundary-tradeoffs.png": "gap-ablation-distance.csv, candidate-registry.json: distance_sweep",
            "timing-offset-quantiles.png": "full-ablation-pooled.csv: both individual channels; signed p5/p50/p95",
        },
    )


if __name__ == "__main__":
    run()
