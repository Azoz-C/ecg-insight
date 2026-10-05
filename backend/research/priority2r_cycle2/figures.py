"""Development diagnostic plots with complete underlying tables and untruncated axes."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from research.priority2r_cycle2.freeze import DOCS
from research.priority2r_phase3.common import digest, read, save

plt.rcParams.update({"font.size": 10, "axes.titlesize": 12, "figure.dpi": 150})


def record104_plot():
    data = read(DOCS / "record104-threshold-analysis.json")
    symbols = ["/", "f", "Q", "V"]
    miss = data["missed_reference_continuous_quantiles_by_symbol"]
    match = data["matched_reference_continuous_quantiles_by_symbol"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), layout="constrained")
    x = np.arange(len(symbols))
    w = 0.36
    axes[0].bar(
        x - w / 2, [miss[s]["energy_threshold_ratio_p50"] for s in symbols], w, label="Below-threshold misses"
    )
    axes[0].bar(x + w / 2, [match[s]["ratio_p50"] for s in symbols], w, label="Matched references")
    axes[0].axhline(1, color="black", linewidth=0.8, linestyle="--")
    axes[0].set_ylabel("Local candidate energy / its threshold")
    axes[0].set_xticks(x, symbols)
    axes[0].set_title("Record 104 / channel 0: ratio median")
    axes[0].legend(frameon=False)
    axes[1].bar(x - w / 2, [miss[s]["block_threshold_p50"] for s in symbols], w, label="Miss block threshold")
    axes[1].bar(x + w / 2, [match[s]["threshold_p50"] for s in symbols], w, label="Matched threshold")
    axes[1].set_ylabel("Integrated squared-gradient threshold")
    axes[1].set_xticks(x, symbols)
    axes[1].set_title("Frozen threshold medians")
    axes[1].legend(frameon=False)
    fig.suptitle("Continuous detector quantities; symbols are strata, not medical classes")
    fig.savefig(DOCS / "record104-threshold-components.png", bbox_inches="tight")
    plt.close(fig)


def context_plot():
    d = pd.read_csv(DOCS / "boundary-context-surface.csv")
    levels = sorted(d.pre_samples.unique())
    matrix = np.zeros((len(levels), len(levels)))
    for _, r in d.iterrows():
        matrix[levels.index(r.pre_samples), levels.index(r.post_samples)] = r.target_matches / r.contexts
    fig, ax = plt.subplots(figsize=(7.2, 6), layout="constrained")
    image = ax.imshow(matrix, origin="lower", vmin=0, vmax=1, aspect="auto", cmap="viridis")
    ax.set_xticks(range(len(levels)), levels)
    ax.set_yticks(range(len(levels)), levels)
    ax.set_xlabel("Observed post-beat context (samples)")
    ax.set_ylabel("Observed pre-beat context (samples)")
    ax.set_title("Target-reference match proportion in deterministic development strata")
    for i in range(len(levels)):
        for j in range(len(levels)):
            r = d[(d.pre_samples == levels[i]) & (d.post_samples == levels[j])].iloc[0]
            ax.text(
                j,
                i,
                f"{int(r.target_matches)}/{int(r.contexts)}",
                ha="center",
                va="center",
                color="white" if matrix[i, j] < 0.55 else "black",
                fontsize=8,
            )
    fig.colorbar(image, ax=ax, label="Matched selected target references / 330 strata")
    fig.savefig(DOCS / "boundary-context-response.png", bbox_inches="tight")
    plt.close(fig)


def boundary_plot():
    d = pd.read_csv(DOCS / "boundary-failure-attribution.csv")
    counts = d.primary_blocking_category.value_counts().sort_values()
    fig, ax = plt.subplots(figsize=(10, 4.8), layout="constrained")
    ax.barh(range(len(counts)), counts.values, color="#456a86")
    ax.set_yticks(range(len(counts)), [x.replace("_", " ") for x in counts.index])
    ax.set_xlabel("Fixed boundary reference/case pairs (n=200)")
    ax.set_title("First blocking stage; oracle-change category uses hidden full-context diagnostic features")
    ax.set_xlim(0, max(counts.values) * 1.12)
    for i, value in enumerate(counts.values):
        ax.text(value + 0.5, i, str(value), va="center")
    fig.savefig(DOCS / "immediate-boundary-stages.png", bbox_inches="tight")
    plt.close(fig)


def support_plot():
    d = pd.read_csv(DOCS / "clipped-support-statistics.csv")
    y = d.threshold_difference.to_numpy()
    lim = max(abs(y.min()), abs(y.max())) * 1.05
    fig, ax = plt.subplots(figsize=(7.3, 4.8), layout="constrained")
    ax.scatter(d.retained_support_fraction, y, s=10, alpha=0.4, color="#884d52", edgecolors="none")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xlim(0, 1)
    ax.set_ylim(-lim, lim)
    ax.set_xlabel("Observed same-span support / corresponding full support")
    ax.set_ylabel("Observed clipped threshold − hidden full-context threshold")
    ax.set_title("All 1,810 affected C01 blocks; full support is diagnostic only")
    fig.savefig(DOCS / "clipped-support-changes.png", bbox_inches="tight")
    plt.close(fig)


def ratio_plot():
    d = pd.read_csv(DOCS / "threshold-pooled-comparator-summary.csv").set_index("population")
    names = ["matched", "below_threshold_misses"]
    fig, ax = plt.subplots(figsize=(7.4, 4.5), layout="constrained")
    colors = ["#397c68", "#a75850"]
    for i, name in enumerate(names):
        row = d.loc[name]
        lo, mid, hi = (float(row[f"ratio_{p}"]) for p in ("p10", "p50", "p90"))
        ax.errorbar(
            mid,
            i,
            xerr=[[mid - lo], [hi - mid]],
            fmt="o",
            capsize=4,
            color=colors[i],
            label=f"n={int(row.ratio_n):,}",
        )
    ax.axvline(1, color="black", linewidth=0.8, linestyle="--")
    ax.set_yticks([0, 1], ["Matched references", "Below-threshold misses"])
    ax.set_xlabel("Nearest separated local-maximum energy / its actual frozen threshold (p10–p90; dot=p50)")
    ax.set_title("Threshold opportunity distribution, exposed MIT-BIH development")
    ax.legend(frameon=False)
    fig.savefig(DOCS / "threshold-energy-ratios.png", bbox_inches="tight")
    plt.close(fig)


def run():
    for name, function in (
        ("threshold-energy-ratios.png", ratio_plot),
        ("record104-threshold-components.png", record104_plot),
        ("boundary-context-response.png", context_plot),
        ("immediate-boundary-stages.png", boundary_plot),
        ("clipped-support-changes.png", support_plot),
    ):
        path = DOCS / name
        if path.exists():
            raise ValueError(f"Refusing to overwrite Cycle 2 figure: {path}")
        function()
    inputs = {
        name: digest(DOCS / name)
        for name in (
            "threshold-pooled-comparator-summary.csv",
            "below-threshold-reference-summary.csv",
            "threshold-matched-reference-summary.csv",
            "record104-threshold-analysis.json",
            "boundary-context-surface.csv",
            "boundary-failure-attribution.csv",
            "clipped-support-statistics.csv",
        )
    }
    figures = {
        name: digest(DOCS / name)
        for name in (
            "threshold-energy-ratios.png",
            "record104-threshold-components.png",
            "boundary-context-response.png",
            "immediate-boundary-stages.png",
            "clipped-support-changes.png",
        )
    }
    save(
        DOCS / "cycle2-figure-hashes.json",
        {
            "status": "passed",
            "underlying_data_sha256": inputs,
            "figure_sha256": figures,
            "axes_untruncated": True,
            "smoothing": False,
            "inferential_intervals": False,
        },
    )
    print({"figures": list(figures)}, flush=True)


if __name__ == "__main__":
    run()
