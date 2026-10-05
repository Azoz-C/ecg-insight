"""Compact descriptive summaries; no candidate ranking or new benchmark definition."""

import argparse
from collections import defaultdict
from itertools import pairwise

import numpy as np
import pandas as pd

from research.priority2.evaluation import BEAT_SYMBOLS, DISTANCE_BINS, metrics
from research.priority2r.io import DOCS, RESULTS, csv_rows, plain
from research.priority2r.phase1 import DOCS as OLD_DOCS
from research.priority2r.phase1 import OUTPUT as OLD_OUTPUT
from research.priority2r.phase1 import immutable, read

REF_COLUMNS = [
    "case_id",
    "family",
    "record",
    "channel",
    "reference_index",
    "sample",
    "symbol",
    "evaluable",
    "excluded",
    "observed",
    "processable",
    "flutter_excluded",
    "span_id",
    "matched",
    "frozen_matched",
    "full_record_matched",
    "offset_samples",
    "frozen_offset_samples",
    "full_offset_samples",
    "stage",
    "new_boundary_distance_samples",
    "new_boundary_distance_seconds",
    "detection_sample",
    "candidate_was_frozen_endpoint_rejected",
    "real_span_display_minus_full_at_detection",
    "frozen_threshold_at_reference",
    "variant_threshold_at_reference",
    "candidate_energy",
    "candidate_threshold",
    "refinement_shift_samples",
    "refinement_median",
    "frozen_refinement_median",
]
DET_COLUMNS = [
    "case_id",
    "family",
    "record",
    "channel",
    "sample",
    "false_positive",
    "flutter_excluded",
    "new_boundary_distance_samples",
    "new_boundary_distance_seconds",
]


def load_rows(stage, variant, kind):
    use = REF_COLUMNS if kind == "references" else DET_COLUMNS
    paths = sorted((RESULTS / "experiments" / stage).glob(f"*/{variant}-{kind}.csv.gz"))
    expected = 96 if stage == "full" else 592
    assert len(paths) == expected
    return pd.concat(
        [pd.read_csv(path, usecols=lambda column: column in use) for path in paths], ignore_index=True
    )


def paired(ref):
    both = ref.matched & ref.frozen_matched
    return {
        "lost_matches": int((ref.frozen_matched & ~ref.matched).sum()),
        "gained_matches": int((~ref.frozen_matched & ref.matched).sum()),
        "shifted_matches": int((both & (ref.offset_samples != ref.frozen_offset_samples)).sum()),
        "lost_vs_full_record": int((ref.full_record_matched & ~ref.matched).sum()),
        "gained_vs_full_record": int((~ref.full_record_matched & ref.matched).sum()),
    }


def measured(ref, det):
    ref = ref[ref.evaluable]
    det = det[~det.flutter_excluded]
    tp, fp = int(ref.matched.sum()), int(det.false_positive.sum())
    both = ref.matched & ref.frozen_matched
    shifts = (
        (ref.loc[both, "offset_samples"] - ref.loc[both, "frozen_offset_samples"]).to_numpy() * 1000 / 360
    )
    return {
        "references": len(ref),
        "detections": len(det),
        **metrics(tp, fp, len(ref) - tp, ref.loc[ref.matched, "offset_samples"].to_numpy(), 360),
        **paired(ref),
        **{
            f"paired_shift_{kind}_ms_p{q}": float(np.percentile(values, q)) if len(values) else None
            for kind, values in (("signed", shifts), ("absolute", np.abs(shifts)))
            for q in (0, 5, 50, 95, 99, 100)
        },
        "paired_shift_unavailable_reason": None if len(shifts) else "no_jointly_matched_references",
    }


def distance_measured(ref, det):
    """Preserve P2's separate reference/detection denominators at bin edges."""
    result = measured(ref, det)
    detections = det[~det.flutter_excluded]
    matched_detections = int((~detections.false_positive).sum())
    result.update(
        matched_references=result["tp"],
        matched_detections=matched_detections,
        ppv=matched_detections / len(detections) if len(detections) else None,
        ppv_unavailable_reason=None if len(detections) else "no_detections",
        f1=None,
        f1_unavailable_reason="reference and detection distances can fall in different bins",
    )
    return result


def symbol_rows(refs, variant, population):
    rows = []
    for channel in ("0", "1", "both"):
        cohort = refs[refs.evaluable & ((refs.channel == int(channel)) if channel != "both" else True)]
        for symbol in sorted(BEAT_SYMBOLS):
            group = cohort[cohort.symbol == symbol]
            tp, count = int(group.matched.sum()), len(group)
            offsets = group.loc[group.matched, "offset_samples"].to_numpy(dtype=float) * 1000 / 360
            rows.append(
                {
                    "variant": variant,
                    "population": population,
                    "channel": channel,
                    "symbol": symbol,
                    "references": count,
                    "records": int(group.record.nunique()),
                    "tp": tp,
                    "fn": count - tp,
                    "sensitivity": tp / count if count else None,
                    "sensitivity_unavailable_reason": None if count else "no_reference_support",
                    "ppv": None,
                    "ppv_unavailable_reason": "unmatched_detections_have_no_true_symbol",
                    "absolute_offset_ms_p50": float(np.median(np.abs(offsets))) if len(offsets) else None,
                    "absolute_offset_ms_p95": float(np.quantile(np.abs(offsets), 0.95))
                    if len(offsets)
                    else None,
                    "timing_unavailable_reason": None if len(offsets) else "no_matched_beats",
                    **paired(group),
                }
            )
    return rows


def full():
    assert read(DOCS / "full-ablations-complete.json")["status"] == "passed"
    pooled, symbols, stages, distributions = [], [], [], []
    per_record = pd.read_csv(DOCS / "full-ablation-metrics.csv")
    for variant in read(DOCS / "ablation-activation.json")["active_configs"]:
        refs, det = load_rows("full", variant, "references"), load_rows("full", variant, "detections")
        for channel in ("0", "1", "both"):
            r = refs[refs.channel == int(channel)] if channel != "both" else refs
            d = det[det.channel == int(channel)] if channel != "both" else det
            pooled.append({"variant": variant, "channel": channel, "records": 48, **measured(r, d)})
        symbols.extend(symbol_rows(refs, variant, "fully_observed"))
        stages.extend(
            {"variant": variant, "channel": int(channel), "stage": name, "references": int(count)}
            for (channel, name), count in refs.groupby(["channel", "stage"]).size().items()
        )
        for channel in (0, 1):
            cohort = per_record[(per_record.variant == variant) & (per_record.channel == channel)]
            for name in ("sensitivity", "ppv", "f1"):
                values = cohort[name].to_numpy()
                distributions.append(
                    {
                        "variant": variant,
                        "channel": channel,
                        "metric": name,
                        "records": len(values),
                        "mean": float(values.mean()),
                        "minimum": float(values.min()),
                        "p25": float(np.quantile(values, 0.25)),
                        "median": float(np.median(values)),
                        "p75": float(np.quantile(values, 0.75)),
                        "maximum": float(values.max()),
                    }
                )
        print(f"Summarized full-record {variant}", flush=True)
    csv_rows(DOCS / "full-ablation-pooled.csv", pooled)
    csv_rows(DOCS / "full-ablation-symbols.csv", symbols)
    csv_rows(DOCS / "full-ablation-stages.csv", stages)
    csv_rows(DOCS / "full-ablation-record-distribution.csv", distributions)
    immutable(DOCS / "full-summary-complete.json", {"status": "passed", "variants": len(pooled) // 3})


def distance_rows(refs, detections, variant):
    rows = []
    families = ["all", *sorted(refs.family.unique())]
    for family in families:
        group = refs if family == "all" else refs[refs.family == family]
        det = detections if family == "all" else detections[detections.family == family]
        for low, high in pairwise(DISTANCE_BINS):
            r = group[
                (group.new_boundary_distance_seconds >= low) & (group.new_boundary_distance_seconds < high)
            ]
            d = det[(det.new_boundary_distance_seconds >= low) & (det.new_boundary_distance_seconds < high)]
            r = r[r.evaluable]
            row = {
                "variant": variant,
                "family": family,
                "lower_seconds": low,
                "upper_seconds": high if np.isfinite(high) else None,
                **distance_measured(r, d),
            }
            recovered = r[~r.frozen_matched & r.matched]
            error = recovered.real_span_display_minus_full_at_detection.dropna().abs().to_numpy()
            row.update(
                {
                    "recovered_from_actual_frozen_endpoint_rejection": int(
                        recovered.candidate_was_frozen_endpoint_rejected.fillna(False).astype(bool).sum()
                    ),
                    "recovered_filter_error_count": len(error),
                    "recovered_filter_abs_error_mV_p50": float(np.median(error)) if len(error) else None,
                    "recovered_filter_abs_error_mV_p95": float(np.quantile(error, 0.95))
                    if len(error)
                    else None,
                    "recovered_filter_abs_error_mV_max": float(error.max()) if len(error) else None,
                    "recovered_filter_error_unavailable_reason": None
                    if len(error)
                    else "no_recovered_detection_with_filter_comparison",
                }
            )
            valid = r.frozen_threshold_at_reference.notna() & r.variant_threshold_at_reference.notna()
            changes = (
                r.loc[valid, "variant_threshold_at_reference"] - r.loc[valid, "frozen_threshold_at_reference"]
            )
            row["threshold_changed_at_reference"] = int((changes != 0).sum())
            row["threshold_abs_change_p50"] = float(changes.abs().median()) if len(changes) else None
            row["threshold_abs_change_p95"] = float(changes.abs().quantile(0.95)) if len(changes) else None
            rows.append(row)
    return rows


def gaps():
    assert read(DOCS / "gaps-ablations-complete.json")["status"] == "passed"
    activation = read(DOCS / "ablation-activation.json")
    variants = activation["active_configs"] + activation["oracle_gap_controls"]
    pooled, by_distance, symbols, stage_rows, short_rows = [], [], [], [], []
    oracle_bins = []
    previous_oracle = None
    for variant in variants:
        refs, det = load_rows("gaps", variant, "references"), load_rows("gaps", variant, "detections")
        for family in ["all", *sorted(refs.family.unique())]:
            for channel in ("0", "1", "both"):
                r = refs if family == "all" else refs[refs.family == family]
                d = det if family == "all" else det[det.family == family]
                if channel != "both":
                    r, d = r[r.channel == int(channel)], d[d.channel == int(channel)]
                pooled.append(
                    {
                        "variant": variant,
                        "family": family,
                        "channel": channel,
                        "cases": int(r.case_id.nunique()),
                        "parent_records": int(r.record.nunique()),
                        "excluded_references": int(r.excluded.sum()),
                        "unavailable_observed_references": int((r.observed & ~r.processable).sum()),
                        **measured(r, d),
                    }
                )
        by_distance.extend(distance_rows(refs, det, variant))
        symbols.extend(symbol_rows(refs, variant, "all_gap_descendants"))
        stage_rows.extend(
            {
                "variant": variant,
                "family": family,
                "record": int(record),
                "channel": int(channel),
                "symbol": symbol,
                "stage": name,
                "references": int(count),
            }
            for (family, record, channel, symbol, name), count in refs.groupby(
                ["family", "record", "channel", "symbol", "stage"]
            )
            .size()
            .items()
        )
        if variant.startswith("oracle_"):
            if previous_oracle is None:
                prev_matched, prev_offsets = (
                    refs.frozen_matched.to_numpy(),
                    refs.frozen_offset_samples.to_numpy(),
                )
            else:
                assert np.array_equal(refs["sample"].to_numpy(), previous_oracle["samples"])
                prev_matched, prev_offsets = previous_oracle["matched"], previous_oracle["offsets"]
            for family in ["all", "distance_sweep"]:
                for low, high in pairwise(DISTANCE_BINS):
                    selected = (
                        refs.evaluable
                        & (refs.new_boundary_distance_seconds >= low)
                        & (refs.new_boundary_distance_seconds < high)
                    )
                    if family != "all":
                        selected &= refs.family == family
                    mask = selected.to_numpy()
                    current = refs.matched.to_numpy()
                    oracle_bins.append(
                        {
                            "variant": variant,
                            "family": family,
                            "lower_seconds": low,
                            "upper_seconds": high if np.isfinite(high) else None,
                            "references": int(mask.sum()),
                            "control_matches": int((mask & prev_matched).sum()),
                            "variant_matches": int((mask & current).sum()),
                            "stage_lost": int((mask & prev_matched & ~current).sum()),
                            "stage_gained": int((mask & ~prev_matched & current).sum()),
                            "stage_shifted": int(
                                (
                                    mask
                                    & prev_matched
                                    & current
                                    & (refs.offset_samples.to_numpy() != prev_offsets)
                                ).sum()
                            ),
                            "control": "baseline"
                            if variant == "oracle_display"
                            else "oracle_display"
                            if variant == "oracle_qrs"
                            else "oracle_qrs",
                            "label": "DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE",
                        }
                    )
            previous_oracle = {
                "samples": refs["sample"].to_numpy(),
                "matched": refs.matched.to_numpy(),
                "offsets": refs.offset_samples.to_numpy(),
            }
        print(f"Summarized gaps {variant}", flush=True)
    cases = {case["case_id"]: case for case in read(OLD_DOCS / "gap-manifest.json")}
    for cid, case in cases.items():
        if case["family"] != "short_span":
            continue
        completion = read(RESULTS / "experiments/gaps" / cid / "complete.json")
        old = read(OLD_OUTPUT / "gaps" / f"{cid}.json")
        for variant in variants:
            metadata = read(RESULTS / "experiments/gaps" / cid / f"{variant}.json")
            rows = pd.read_csv(RESULTS / "experiments/gaps" / cid / f"{variant}-references.csv.gz")
            for span in old["spans"]:
                if span["end"] - span["start"] != case["island_samples"]:
                    continue
                r = rows[(rows["sample"] >= span["start"]) & (rows["sample"] < span["end"])]
                tr = next((t for t in metadata["traces"] if t["start"] == span["start"]), None)
                short_rows.append(
                    {
                        "case_id": cid,
                        "variant": variant,
                        "record": case["record"],
                        "channel": case["channel"],
                        "island_samples": case["island_samples"],
                        "observed": True,
                        "processable": tr is not None,
                        "references": len(r),
                        "eligible_references": int(r.evaluable.sum()),
                        "matched": int(r.matched.sum()),
                        "returned_peaks": len(tr["final_local"]) if tr else None,
                        "stage_counts": r.stage.value_counts().to_dict(),
                        "processing_reason": None if tr else "insufficient_filter_context",
                        "scientifically_sufficient_context": "unresolved",
                    }
                )
        assert completion["status"] == "passed"
    assert len(short_rows) == 112 * len(variants)
    for rows, keys in ((pooled, ("family", "channel")), (by_distance, ("family", "lower_seconds"))):
        frozen_rows = {tuple(row[key] for key in keys): row for row in rows if row["variant"] == "baseline"}
        for row in rows:
            baseline = frozen_rows[tuple(row[key] for key in keys)]
            for name in ("tp", "fp", "fn", "sensitivity", "ppv"):
                row[f"frozen_{name}"] = baseline[name]
                row[f"delta_{name}"] = (
                    row[name] - baseline[name]
                    if row[name] is not None and baseline[name] is not None
                    else None
                )
    csv_rows(DOCS / "gap-ablation-pooled.csv", pooled)
    csv_rows(DOCS / "gap-ablation-distance.csv", by_distance)
    csv_rows(DOCS / "gap-ablation-symbols.csv", symbols)
    csv_rows(DOCS / "gap-ablation-stages.csv", stage_rows)
    csv_rows(DOCS / "short-span-development.csv", short_rows)
    csv_rows(DOCS / "endpoint-ablation.csv", [row for row in by_distance if row["variant"] == "endpoint_off"])
    csv_rows(
        DOCS / "threshold-origin-ablation.csv",
        [row for row in by_distance if row["variant"] == "global_threshold_origin"],
    )
    csv_rows(DOCS / "filter-oracle-analysis.csv", oracle_bins)
    failure_attribution(stage_rows)
    immutable(
        DOCS / "gap-summary-complete.json", {"status": "passed", "variants": len(variants), "cases": 592}
    )


def failure_attribution(gap_stages):
    baseline = pd.read_csv(DOCS / "baseline-stage-symbol-counts.csv").to_dict("records")
    rows = [{"population": "fully_observed", "family": "fully_observed", **row} for row in baseline]
    rows.extend({"population": "gap_descendant", **row} for row in gap_stages if row["variant"] == "baseline")
    csv_rows(DOCS / "failure-attribution-summary.csv", rows)
    totals = defaultdict(lambda: defaultdict(int))
    for row in rows:
        totals[row["population"]][row["stage"]] += row["references"]
    immutable(
        DOCS / "failure-attribution.json",
        plain(
            {
                "primary_stage_totals": dict(totals),
                "summary": "failure-attribution-summary.csv",
                "definition": "attribution-definitions.json",
                "complete_per_reference_evidence": "Ignored baseline and experiments/gaps/*/baseline-references.csv.gz; all opportunity IDs and trace/candidate evidence retained",
                "variant_failure_stages": "full-ablation-stages.csv and gap-ablation-stages.csv; detailed variant reference files remain ignored",
                "legacy_stage_label": "returned_outside_tolerance is displayed as refinement outside tolerance; it does not imply a final returned detection",
                "causal_interpretation": "Mutually exclusive earliest blocking stage on the feasible opportunity paths, distinct from single-mechanism counterfactual recovery. Candidate physiology is not identified by annotations alone.",
                "excluded_and_unavailable": "Separate stage/accounting categories; not ordinary false negatives",
                "independence": "Gap descendants and channels repeat references; not independent patient observations",
            }
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("full", "gaps"))
    args = parser.parse_args()
    {"full": full, "gaps": gaps}[args.stage]()
