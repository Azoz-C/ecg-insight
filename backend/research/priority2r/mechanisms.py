"""Descriptive paired outcomes; no new detector variants or annotation-driven inference."""

import argparse
from itertools import pairwise

import numpy as np
import pandas as pd

from research.priority2.evaluation import DISTANCE_BINS
from research.priority2r.baseline_report import quantiles
from research.priority2r.io import DOCS, RESULTS, csv_rows
from research.priority2r.phase1 import immutable, read


def outcomes(stage):
    assert read(DOCS / f"{stage}-ablations-complete.json")["status"] == "passed"
    case_rows, recovery_rows, refinement_rows = [], [], []
    for path in sorted((RESULTS / "experiments" / stage).glob("*/complete.json")):
        folder = path.parent
        baseline = pd.read_csv(folder / "baseline-references.csv.gz")
        base_det = pd.read_csv(folder / "baseline-detections.csv.gz")
        base_fp = set(base_det.loc[base_det.false_positive, "sample"])
        base_peaks = set(base_det["sample"])
        for summary in read(path)["summaries"]:
            name = summary["variant"]
            r = baseline if name == "baseline" else pd.read_csv(folder / f"{name}-references.csv.gz")
            d = base_det if name == "baseline" else pd.read_csv(folder / f"{name}-detections.csv.gz")
            fp = set(d.loc[d.false_positive, "sample"])
            peaks = set(d["sample"])
            same = r.evaluable & r.matched & r.frozen_matched
            shift = (r.loc[same, "offset_samples"] - r.loc[same, "frozen_offset_samples"]) * 1000 / 360
            row = {k: summary[k] for k in ("case_id", "family", "record", "channel", "variant")}
            row.update(
                {
                    "new_false_positive_samples": len(fp - base_fp),
                    "removed_false_positive_samples": len(base_fp - fp),
                    "new_returned_samples": len(peaks - base_peaks),
                    "removed_returned_samples": len(base_peaks - peaks),
                    "jointly_matched": int(same.sum()),
                    "paired_abs_shift_ms_p95": float(shift.abs().quantile(0.95)) if len(shift) else None,
                    "paired_abs_shift_ms_max": float(shift.abs().max()) if len(shift) else None,
                    "timing_unavailable_reason": None if len(shift) else "no_jointly_matched_references",
                }
            )
            assert (
                row["new_false_positive_samples"] - row["removed_false_positive_samples"]
                == summary["delta_fp"]
            )
            case_rows.append(row)
            if name == "endpoint_off":
                recovered = r[r.evaluable & r.matched & ~r.frozen_matched].copy()
                recovered["frozen_primary_stage"] = baseline.loc[recovered.index, "stage"]
                recovery_rows.extend(recovered.to_dict("records"))
        if len(case_rows) % 96 == 0:
            print(f"Paired mechanism outcomes: {stage} {folder.name}", flush=True)
    csv_rows(DOCS / f"{stage}-paired-outcomes.csv", case_rows)
    # CSV retains explicit empty cells; no NaN is serialized as a biological measurement.
    cleaned = [
        {
            key: None if isinstance(value, float) and not np.isfinite(value) else value
            for key, value in row.items()
        }
        for row in recovery_rows
    ]
    csv_rows(RESULTS / "mechanisms" / f"{stage}-endpoint-recovered.csv.gz", cleaned)
    if recovered_count := len(cleaned):
        recovered = pd.DataFrame(cleaned)
        for channel in ("0", "1", "both"):
            group = recovered if channel == "both" else recovered[recovered.channel == int(channel)]
            for symbol in ["all", *sorted(group.symbol.unique())]:
                rows = group if symbol == "all" else group[group.symbol == symbol]
                refinement_rows.append(
                    {
                        "channel": channel,
                        "symbol": symbol,
                        "recovered": len(rows),
                        "actual_frozen_endpoint_rejected": int(
                            rows.candidate_was_frozen_endpoint_rejected.sum()
                        ),
                        "timing_signed_ms": quantiles(rows.offset_samples * 1000 / 360),
                        "timing_absolute_ms": quantiles(rows.offset_samples.abs() * 1000 / 360),
                        "display_filter_abs_difference_mV": quantiles(
                            rows.real_span_display_minus_full_at_detection.abs()
                        ),
                        "frozen_primary_stages": rows.frozen_primary_stage.value_counts().to_dict(),
                    }
                )
    immutable(
        DOCS / f"{stage}-endpoint-recovery.json",
        {
            "recovered": recovered_count,
            "strata": refinement_rows,
            "false_positives": f"{stage}-paired-outcomes.csv",
            "interpretation": "Paired recovery is distinct from primary attribution. Filter error is real-span minus full-context filtered value at the recovered detection, not error against a physiological truth.",
        },
    )


def baseline_polarity():
    rows = pd.concat(
        [
            pd.read_csv(
                path,
                usecols=["record", "channel", "symbol", "stage", "matched", "refinement_peak_minus_median"],
            )
            for path in sorted((RESULTS / "baseline").glob("*-references.csv.gz"))
        ],
        ignore_index=True,
    )
    rows["extremum_sign"] = np.select(
        [
            rows.refinement_peak_minus_median > 0,
            rows.refinement_peak_minus_median < 0,
            rows.refinement_peak_minus_median == 0,
        ],
        ["positive", "negative", "zero"],
        default="unavailable",
    )
    grouped = (
        rows.groupby(["record", "channel", "symbol", "stage", "matched", "extremum_sign"])
        .size()
        .reset_index(name="references")
    )
    csv_rows(DOCS / "baseline-refinement-polarity.csv", grouped.to_dict("records"))


def median_context():
    """Compare actual span median with full-context median at the SAME candidate.

    This is descriptive oracle context, not a further detector ablation. A median
    difference alone cannot distinguish filter effects from truncated support.
    """
    assert read(DOCS / "gaps-ablations-complete.json")["status"] == "passed"
    cache, rows = {}, []
    for path in sorted((RESULTS / "experiments/gaps").glob("*/baseline-references.csv.gz")):
        r = pd.read_csv(
            path,
            usecols=[
                "case_id",
                "family",
                "record",
                "channel",
                "sample",
                "evaluable",
                "matched",
                "stage",
                "new_boundary_distance_seconds",
                "evidence_candidate_original",
                "refinement_median",
            ],
        )
        r = r[r.evaluable & r.refinement_median.notna() & (r.new_boundary_distance_seconds < 30)]
        if r.empty:
            continue
        key = (int(r.iloc[0].record), int(r.iloc[0].channel))
        if key not in cache:
            cache.clear()
            with np.load(RESULTS / "baseline" / f"{key[0]}-{key[1]}-arrays.npz") as a:
                cache[key] = a["display_filtered"]
        ecg = cache[key]
        for item in r.to_dict("records"):
            candidate = int(item["evidence_candidate_original"])
            median = float(np.median(ecg[max(0, candidate - 108) : min(len(ecg), candidate + 108)]))
            rows.append(
                {
                    **item,
                    "full_context_same_candidate_median": median,
                    "span_minus_full_median": item["refinement_median"] - median,
                }
            )
    csv_rows(RESULTS / "mechanisms/gap-median-context.csv.gz", rows)
    frame, summary = pd.DataFrame(rows), []
    for low, high in pairwise(DISTANCE_BINS):
        if low >= 30:
            continue
        for matched in (False, True):
            group = frame[
                (frame.new_boundary_distance_seconds >= low)
                & (frame.new_boundary_distance_seconds < high)
                & (frame.matched == matched)
            ]
            summary.append(
                {
                    "lower_seconds": low,
                    "upper_seconds": high,
                    "matched": matched,
                    "references_with_actual_refinement": len(group),
                    "median_difference_mV": quantiles(group.span_minus_full_median),
                    "absolute_median_difference_mV": quantiles(group.span_minus_full_median.abs()),
                }
            )
    immutable(
        DOCS / "refinement-median-boundary.json",
        {
            "scope": "All eligible references <30 seconds from new boundaries that actually reach refinement; fixed existing P2 distance bins",
            "label": "DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE",
            "strata": summary,
            "limitation": "Descriptive context comparison; median versus waveform-boundary contributions are not independently identified. Non-QRS anatomy and clinical morphology are unresolved.",
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("full", "gaps", "polarity", "median"))
    stage = parser.parse_args().stage
    if stage == "polarity":
        baseline_polarity()
    elif stage == "median":
        median_context()
    else:
        outcomes(stage)
