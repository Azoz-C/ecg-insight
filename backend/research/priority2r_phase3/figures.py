"""Descriptive scientific figures; fixed full probability axes and retained data."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from research.priority2r_phase3.common import DOCS, IDS, digest, read, save

COLORS = {"baseline": "#354957", "R2R-C01": "#138a88", "R2R-C02": "#d77526"}
MARKERS = {"baseline": "o", "R2R-C01": "s", "R2R-C02": "x"}


def probability(axis):
    axis.set_ylim(0, 1.025)
    axis.set_yticks([0, 0.25, 0.5, 0.75, 1])
    axis.grid(alpha=0.2)


def draw(axis, x, y, identity):
    axis.plot(
        x,
        y,
        color=COLORS[identity],
        marker=MARKERS[identity],
        markersize=5 if identity == "baseline" else 4,
        fillstyle="none",
        linewidth=0.9,
        linestyle="-" if identity == "baseline" else "--",
        label=identity,
    )


def run():
    assert read(DOCS / "phase3-analysis-complete.json")["status"] == "passed"
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    manifest = []

    def finish(fig, name, sources, note):
        fig.text(0.02, 0.018, note, fontsize=9)
        fig.tight_layout(rect=(0, 0.06, 1, 0.95))
        fig.savefig(DOCS / f"{name}.png", dpi=160)
        plt.close(fig)
        manifest.append(
            {
                "figure": f"{name}.png",
                "underlying_data": {source: digest(DOCS / source) for source in sources},
                "note": note,
            }
        )

    records = pd.read_csv(DOCS / "phase3-mit-record-channel.csv")
    fig, axes = plt.subplots(2, 2, figsize=(14, 8))
    for channel in (0, 1):
        for col, metric in enumerate(("sensitivity", "ppv")):
            axis = axes[channel, col]
            for identity in IDS:
                data = records[(records.channel == channel) & (records.candidate_id == identity)].sort_values(
                    "record"
                )
                draw(axis, np.arange(len(data)), data[metric], identity)
            axis.set_xticks(np.arange(0, len(data), 4), data.record.iloc[::4].astype(str), rotation=45)
            axis.set_title(f"Stored channel {channel} · {metric}")
            axis.set_xlabel("MIT-BIH record (all 48 shown)")
            probability(axis)
    axes[0, 0].legend(loc="lower left")
    fig.suptitle("Paired full-record development results · baseline / C01 / C02", fontsize=15)
    finish(
        fig,
        "phase3-record-pairs",
        ["phase3-mit-record-channel.csv"],
        "Full 0–1 metric axes. C01 overlaps baseline exactly; small C02 changes are tabulated. Channels are paired, not independent patients.",
    )

    noise = pd.read_csv(DOCS / "phase3-nstdb-results.csv")
    for condition in ("noisy", "initial_clean", "interleaved_clean"):
        fig, axes = plt.subplots(2, 3, figsize=(14, 8))
        for channel in (0, 1):
            for col, metric in enumerate(("sensitivity", "ppv", "f1")):
                axis = axes[channel, col]
                for identity in IDS:
                    data = noise[
                        (noise.channel == channel)
                        & (noise.candidate_id == identity)
                        & (noise.condition == condition)
                    ].sort_values("snr_db")
                    draw(axis, data.snr_db, data[metric], identity)
                axis.set_title(f"Channel {channel} · {metric}")
                axis.set_xticks([-6, 0, 6, 12, 18, 24])
                axis.set_xlabel("Derivative SNR condition (dB)")
                probability(axis)
        axes[0, 0].legend(loc="lower right")
        fig.suptitle(f"NSTDB exposed development · {condition.replace('_', ' ')} intervals", fontsize=15)
        finish(
            fig,
            f"phase3-nstdb-{condition}",
            ["phase3-nstdb-results.csv"],
            "Two parent records only; conditions and channels are repeated derivatives. Points are observed conditions, without smoothing or confidence intervals.",
        )

    parent = pd.read_csv(DOCS / "phase3-nstdb-parent-channel.csv")
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    paired_extent = int(parent[["gained_matches", "lost_matches"]].to_numpy().max())
    for row, record in enumerate((118, 119)):
        for channel in (0, 1):
            axis = axes[row, channel]
            data = parent[
                (parent.parent_record == record)
                & (parent.channel == channel)
                & (parent.candidate_id == "R2R-C02")
                & (parent.condition == "noisy")
            ].sort_values("snr_db")
            x = np.arange(len(data))
            axis.bar(x - 0.18, data.gained_matches, 0.36, label="C02 gained", color="#138a88")
            axis.bar(x + 0.18, -data.lost_matches, 0.36, label="C02 lost", color="#b44845")
            axis.axhline(0, color="#354957", linewidth=0.8)
            axis.set_xticks(x, data.snr_db)
            axis.set_xlabel("SNR (dB)")
            axis.set_ylabel("Paired reference matches")
            axis.set_ylim(-paired_extent - 0.5, paired_extent + 0.5)
            axis.set_yticks(range(-paired_extent, paired_extent + 1))
            axis.set_title(f"Parent {record} · channel {channel}")
            axis.grid(axis="y", alpha=0.2)
    axes[0, 0].legend()
    fig.suptitle("NSTDB noisy intervals · C02 gains and losses against baseline", fontsize=15)
    finish(
        fig,
        "phase3-nstdb-paired",
        ["phase3-nstdb-parent-channel.csv"],
        "C01 gained/lost counts are exactly zero. Positive and negative bars show separate counts, not net benefit; two parents do not support population claims.",
    )

    distance = pd.read_csv(DOCS / "phase3-gap-distance.csv")
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    for axis, metric in zip(axes, ("sensitivity", "ppv"), strict=True):
        for identity in IDS:
            data = distance[
                (distance.candidate_id == identity) & (distance.family == "distance_sweep")
            ].sort_values("lower_seconds")
            draw(axis, np.arange(len(data)), data[metric], identity)
        labels = [
            f"{lower:g}–{upper:g}" if np.isfinite(upper) else f"{lower:g}+"
            for lower, upper in zip(data.lower_seconds, data.upper_seconds, strict=True)
        ]
        axis.set_xticks(np.arange(len(data)), labels, rotation=40)
        axis.set_xlabel("Distance from new boundary (seconds; fixed bins)")
        axis.set_title(metric)
        probability(axis)
    axes[0].legend(loc="lower right")
    fig.suptitle("Gap boundary failures remain under both registered candidates", fontsize=15)
    finish(
        fig,
        "phase3-gap-boundary",
        ["phase3-gap-distance.csv", "phase3-boundary-table.csv"],
        "Se uses reference-distance bins; PPV uses detection-distance bins. All candidates match 0/200 references <250 ms. No safe distance is inferred.",
    )

    stages = pd.read_csv(DOCS / "phase3-full-failure-stages.csv")
    stages = (
        stages[stages.stage != "matched"]
        .groupby(["candidate_id", "stage"])
        .references.sum()
        .unstack(fill_value=0)
        .reindex(IDS)
    )
    fig, axis = plt.subplots(figsize=(11, 6.5))
    bottom = np.zeros(3)
    order = ["below_threshold", *[name for name in stages.columns if name != "below_threshold"]]
    for index, stage in enumerate(order):
        values = stages[stage].to_numpy()
        label = (
            "refinement outside tolerance"
            if stage == "returned_outside_tolerance"
            else stage.replace("_", " ")
        )
        axis.bar(
            IDS,
            values,
            bottom=bottom,
            label=label,
            color="#536975" if index == 0 else plt.get_cmap("tab10")(index),
        )
        bottom += values
    for index, total in enumerate(bottom):
        axis.text(index, total + 90, f"{int(total):,}", ha="center")
    axis.set_ylim(0, max(bottom) * 1.1)
    axis.set_ylabel("Fully observed missed references (both channels)")
    axis.set_title("Dominant threshold-related misses remain", fontsize=15)
    axis.legend(loc="center left", bbox_to_anchor=(1, 0.5))
    finish(
        fig,
        "phase3-dominant-failure",
        ["phase3-full-failure-stages.csv", "phase3-dominant-failure-table.csv"],
        "One exclusive primary stage per eligible missed reference; repeated channels are not independent patients. Absolute counts; axis begins at zero.",
    )
    save(DOCS / "phase3-figure-data.json", manifest)
    print(f"Generated {len(manifest)} figures with hashed underlying CSV data", flush=True)


if __name__ == "__main__":
    run()
