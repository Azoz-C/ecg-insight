"""Retain the predeclared first-case trace windows, including unfavorable examples."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from research.priority2r.data import observed_traces, read_known_record
from research.priority2r.experiments import array_hash, variant_traces
from research.priority2r.io import DOCS, RESULTS, csv_rows
from research.priority2r.phase1 import DOCS as OLD_DOCS
from research.priority2r.phase1 import immutable, read
from research.priority2r.trace import trace_detector


def run():
    selected = {}
    for case in read(OLD_DOCS / "gap-manifest.json"):
        folder = RESULTS / "experiments/gaps" / case["case_id"]
        assert (folder / "complete.json").exists(), (
            "Earlier case incomplete: first-case selection is not yet possible"
        )
        r = pd.read_csv(folder / "baseline-references.csv.gz")
        if "endpoint" not in selected:
            chosen = r[r.evaluable & (r.stage == "endpoint_rejection")].sort_values("sample")
            if not chosen.empty:
                selected["endpoint"] = case, chosen.iloc[0]
        if "threshold_origin" not in selected:
            v = pd.read_csv(folder / "global_threshold_origin-references.csv.gz")
            chosen = v[
                v.evaluable
                & (v.new_boundary_distance_seconds > 30)
                & v.frozen_threshold_at_reference.notna()
                & v.variant_threshold_at_reference.notna()
                & (v.frozen_threshold_at_reference != v.variant_threshold_at_reference)
            ].sort_values("sample")
            if not chosen.empty:
                selected["threshold_origin"] = case, chosen.iloc[0]
        if len(selected) == 2:
            break
    assert len(selected) == 2
    metadata = []
    fig, axes = plt.subplots(2, 2, figsize=(14, 8))
    for index, (kind, (case, row)) in enumerate(selected.items()):
        record, channel, fs = case["record"], case["channel"], case["fs"]
        folder = RESULTS / "experiments/gaps" / case["case_id"]
        old = read(folder / "baseline.json")
        meta = next(tr for tr in old["traces"] if tr["start"] <= row["sample"] < tr["end"])
        start, end = meta["start"], meta["end"]
        data, _, _, _ = read_known_record("mitdb", record)
        real, unavailable = observed_traces(data.p_signal[:, channel], fs, [(start, end)])
        assert not unavailable
        trace = real[0]
        for name, expected in meta["array_sha256"].items():
            assert array_hash(trace.arrays[name]) == expected
        with np.load(RESULTS / "baseline" / f"{record}-{channel}-arrays.npz") as archive:
            full = trace_detector(archive["display_filtered"], fs)
        name = "endpoint_off" if kind == "endpoint" else "global_threshold_origin"
        variant = variant_traces(name, real, full)[0]
        sample = int(row["sample"])
        low, high = max(start, sample - round(4 * fs)), min(end, sample + round(4 * fs))
        positions = np.arange(low, high)
        local = positions - start
        values = {
            "sample": positions,
            "seconds_relative_reference": (positions - sample) / fs,
            "raw_observed_mV": data.p_signal[positions, channel],
            "display_span_mV": trace.ecg[local],
            "display_full_context_oracle_mV": full.ecg[positions],
            "qrs_span_mV": trace.arrays["qrs"][local],
            "qrs_full_context_oracle_mV": full.arrays["qrs"][positions],
            "energy_span": trace.arrays["energy"][local],
            "energy_full_context_oracle": full.arrays["energy"][positions],
            "threshold_span": trace.arrays["thresholds"][local],
            "threshold_variant": variant.arrays["thresholds"][local],
        }
        output = RESULTS / "figures" / f"gap-{kind}.csv.gz"
        csv_rows(output, pd.DataFrame(values).to_dict("records"))
        ax, lower = axes[0, index], axes[1, index]
        x = values["seconds_relative_reference"]
        ax.plot(x, values["display_span_mV"], label="Actual span", color="#277da1", linewidth=1)
        ax.plot(
            x,
            values["display_full_context_oracle_mV"],
            label="Full-context oracle",
            color="#d08324",
            linewidth=0.8,
            alpha=0.7,
        )
        for tr, marker, color, label in (
            (trace, "o", "#277da1", "Frozen peaks"),
            (variant, "x", "#c64b4b", "Variant peaks"),
        ):
            peaks = tr.final_original[(tr.final_original >= low) & (tr.final_original < high)]
            ax.scatter(
                (peaks - sample) / fs, tr.ecg[peaks - start], marker=marker, color=color, s=25, label=label
            )
        ax.axvline(0, color="#333333", linestyle="--", linewidth=0.8, label="Reference")
        ax.set_ylabel("Display-filtered mV")
        ax.set_title(
            f"{case['case_id']} · {record}/ch{channel} · {kind}\nreference {sample}; new-boundary distance {row.new_boundary_distance_seconds:.3f} s"
        )
        ax.legend(fontsize=8)
        lower.plot(x, values["energy_span"], label="Actual integrated energy", color="#277da1")
        lower.plot(x, values["threshold_span"], label="Frozen threshold", color="#c64b4b")
        lower.plot(x, values["threshold_variant"], label="Variant threshold", color="#26846f", linestyle="--")
        lower.axvline(0, color="#333333", linestyle="--", linewidth=0.8)
        lower.set_ylabel("Squared-gradient moving mean / threshold")
        lower.set_xlabel("Seconds relative to selected reference")
        lower.legend(fontsize=8)
        for axis in (ax, lower):
            axis.grid(alpha=0.15)
        metadata.append(
            {
                "example": kind,
                "case_id": case["case_id"],
                "record": record,
                "channel": channel,
                "reference_sample": sample,
                "window": [low, high],
                "observed_span": [start, end],
                "new_boundary_distance_seconds": float(row.new_boundary_distance_seconds),
                "frozen_matched": bool(row.frozen_matched),
                "selected_variant_matched": bool(row.matched),
                "input_selection_variant": "baseline" if kind == "endpoint" else name,
                "comparison_variant": name,
                "data_file": str(output.relative_to(RESULTS)),
                "oracle_label": "DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE",
            }
        )
    fig.suptitle("Predeclared first-case trace examples — exposed development data", fontsize=15)
    fig.text(
        0.02,
        0.02,
        "The earliest endpoint miss may be an original record edge: selection was not restricted to new losses. Full-context lines are diagnostic oracles.",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.055, 1, 0.94))
    fig.savefig(DOCS / "gap-trace-examples.png", dpi=170)
    plt.close(fig)
    immutable(
        DOCS / "gap-trace-examples.json",
        {
            "rule": read(DOCS / "phase2-plan.json")["example_selection"]["gap"],
            "within_case_order": "First qualifying reference in original sample order; no favorable-outcome selection",
            "endpoint_scope": "First actual endpoint rejection, including original edges; not silently redefined as a new-gap recovery",
            "examples": metadata,
        },
    )


if __name__ == "__main__":
    run()
