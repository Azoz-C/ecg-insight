"""Descriptive threshold and gap support analyses from hash-pinned Phase 2 traces."""

import csv
import gzip
from collections import defaultdict

import numpy as np

from research.priority2r_cycle2.freeze import DOCS, OUT
from research.priority2r_phase3.common import ROOT, digest, read, save

P2OUT = ROOT / "backend/research/results/priority2r/phase2"
P2DOC = ROOT / "docs/priority2r/phase2"


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def quantiles(values):
    values = np.asarray([v for v in values if v is not None and np.isfinite(v)], dtype=float)
    if not len(values):
        return {
            "n": 0,
            "p0": None,
            "p10": None,
            "p25": None,
            "p50": None,
            "p75": None,
            "p90": None,
            "p100": None,
        }
    return {
        "n": len(values),
        **dict(
            zip(
                ("p0", "p10", "p25", "p50", "p75", "p90", "p100"),
                np.quantile(values, [0, 0.1, 0.25, 0.5, 0.75, 0.9, 1]).tolist(),
                strict=True,
            )
        ),
    }


def run_threshold():
    reference_rows, matched_rows = [], []
    grouped = defaultdict(list)
    blocks_out = []
    for record in sorted((P2OUT / "baseline").glob("*-references.csv.gz")):
        stem = record.name.removesuffix("-references.csv.gz")
        meta = read(P2OUT / "baseline" / f"{stem}.json")
        with np.load(P2OUT / "baseline" / f"{stem}-arrays.npz") as data:
            energy, qrs = data["energy"], data["qrs"]
            local_rows = list(rows(record))
            candidate_rows = list(rows(P2OUT / "baseline" / f"{stem}-candidates.csv.gz"))
            by_block = {b["anchor_local"]: b for b in meta["blocks"]}
            block_summaries = {}
            block = max(1, round(8 * float(meta["fs"])))
            for b in meta["blocks"]:
                a, z = b["support_start_local"], b["support_end_local"]
                v = energy[a:z]
                p98 = float(np.quantile(v, 0.98))
                block_summaries[b["anchor_local"]] = {
                    "record": stem.rsplit("-", 1)[0],
                    "channel": int(stem.rsplit("-", 1)[1]),
                    "block_anchor": b["anchor_original"],
                    "assignment_start": b["start_original"],
                    "assignment_end": b["end_original"],
                    "support_start": b["support_start_original"],
                    "support_end": b["support_end_original"],
                    "support_samples": len(v),
                    "median": b["noise_median"],
                    "p98": p98,
                    "p98_minus_median": p98 - b["noise_median"],
                    "threshold": b["threshold"],
                    "eligible_references": 0,
                    "matched": 0,
                    "missed": 0,
                }
                blocks_out.append(block_summaries[b["anchor_local"]])
            lookup = {int(x["candidate_local"]): x for x in candidate_rows}
            candidate_samples = np.fromiter(
                (int(x["candidate_local"]) for x in candidate_rows), dtype=np.int64
            )
            radius = round(0.25 * float(meta["fs"])) + round(0.1 * float(meta["fs"]))
            for r in local_rows:
                if r["evaluable"] != "True":
                    continue
                sample = int(r["local_sample"])
                anchor = sample // block * block
                b = by_block.get(anchor)
                if b is None:
                    continue
                block_row = block_summaries[b["anchor_local"]]
                block_row["eligible_references"] += 1
                block_row["matched"] += int(r["matched"] == "True")
                block_row["missed"] += int(r["matched"] != "True")
                if r["matched"] == "True":
                    c = (
                        lookup.get(int(r["evidence_candidate_local"]))
                        if r["evidence_candidate_local"]
                        else None
                    )
                    energy_value = float(c["energy"]) if c else None
                    threshold_value = float(c["threshold"]) if c else None
                    matched_rows.append(
                        {
                            "record": r["record"],
                            "channel": int(r["channel"]),
                            "lead": r["lead"],
                            "symbol": r["symbol"],
                            "block_anchor": b["anchor_original"],
                            "candidate_energy": energy_value,
                            "threshold": threshold_value,
                            "energy_threshold_ratio": energy_value / threshold_value
                            if threshold_value and energy_value is not None
                            else None,
                            "block_median": b["noise_median"],
                            "block_p98": block_row["p98"],
                            "dynamic_range": block_row["p98_minus_median"],
                            "reference_qrs_max": float(r["qrs_max_abs_in_existing_refinement_radius"])
                            if r["qrs_max_abs_in_existing_refinement_radius"]
                            else None,
                        }
                    )
                if r["stage"] != "below_threshold":
                    continue
                a, z = b["support_start_local"], b["support_end_local"]
                lo, hi = (
                    max(0, sample - round(0.25 * float(meta["fs"]))),
                    min(len(energy), sample + round(0.25 * float(meta["fs"])) + 1),
                )
                wlo, whi = (
                    max(0, sample - round(0.25 * float(meta["fs"])) - round(0.1 * float(meta["fs"]))),
                    min(
                        len(energy),
                        sample + round(0.25 * float(meta["fs"])) + round(0.1 * float(meta["fs"])) + 1,
                    ),
                )
                ci, cz = np.searchsorted(candidate_samples, [sample - radius, sample + radius], side="left")
                opportunities = candidate_rows[ci:cz]
                separated_opportunities = [x for x in opportunities if x["distance_kept"] == "True"]
                nearest_raw = (
                    min(
                        opportunities,
                        key=lambda x: (abs(int(x["candidate_local"]) - sample), int(x["candidate_local"])),
                    )
                    if opportunities
                    else None
                )
                nearest = (
                    min(
                        separated_opportunities,
                        key=lambda x: (abs(int(x["candidate_local"]) - sample), int(x["candidate_local"])),
                    )
                    if separated_opportunities
                    else None
                )
                ev = float(nearest["energy"]) if nearest else None
                thr = float(nearest["threshold"]) if nearest else None
                med = float(np.median(energy[a:z]))
                p98 = float(np.quantile(energy[a:z], 0.98))
                row = {
                    "record": r["record"],
                    "channel": int(r["channel"]),
                    "lead": r["lead"],
                    "symbol": r["symbol"],
                    "reference_index": int(r["reference_index"]),
                    "sample": sample,
                    "span_start": int(r["span_start"]),
                    "span_end": int(r["span_end"]),
                    "block_anchor": b["anchor_original"],
                    "assignment_start": b["start_original"],
                    "assignment_end": b["end_original"],
                    "support_start": b["support_start_original"],
                    "support_end": b["support_end_original"],
                    "support_samples": z - a,
                    "support_duration_seconds": (z - a) / float(meta["fs"]),
                    "block_position_fraction": (sample - b["start_local"])
                    / max(1, b["end_local"] - b["start_local"]),
                    "distance_nearest_assignment_edge_samples": min(
                        sample - b["start_local"], b["end_local"] - 1 - sample
                    ),
                    "candidate_energy": ev,
                    "candidate_threshold": thr,
                    "energy_threshold_ratio": ev / thr
                    if ev is not None and thr is not None and thr > 0
                    else None,
                    "required_threshold_ratio": ev / thr
                    if ev is not None and thr is not None and thr > 0
                    else None,
                    "threshold_margin": thr - ev if ev is not None and thr is not None else None,
                    "median": med,
                    "p98": p98,
                    "p98_minus_median": p98 - med,
                    "median_term": med,
                    "upper_percentile_term": 0.25 * (p98 - med),
                    "threshold_formula": med + 0.25 * (p98 - med),
                    "epsilon_floor_active": med + 0.25 * (p98 - med) < np.finfo(float).eps,
                    "max_energy_150ms": float(np.max(energy[lo:hi])) if hi > lo else None,
                    "max_energy_250ms_plus_refinement": float(np.max(energy[wlo:whi])) if whi > wlo else None,
                    "reference_energy_diagnostic": float(energy[sample]),
                    "qrs_abs_max_existing_refinement_radius": float(
                        np.max(
                            np.abs(
                                qrs[
                                    max(0, sample - round(0.1 * float(meta["fs"]))) : min(
                                        len(qrs), sample + round(0.1 * float(meta["fs"])) + 1
                                    )
                                ]
                            )
                        )
                    ),
                    "nearest_local_max_sample": int(nearest["candidate_local"]) if nearest else None,
                    "nearest_local_max_distance_samples": abs(int(nearest["candidate_local"]) - sample)
                    if nearest
                    else None,
                    "nearest_local_max_energy": ev,
                    "nearest_candidate_would_pass_threshold": bool(
                        nearest and float(nearest["energy"]) > float(nearest["threshold"])
                    ),
                    "candidate_downstream_fate": nearest["decision"]
                    if nearest
                    else "no_local_maximum_in_250ms_plus_refinement_window",
                    "nearest_raw_local_max_sample": int(nearest_raw["candidate_local"])
                    if nearest_raw
                    else None,
                    "nearest_raw_local_max_distance_samples": abs(
                        int(nearest_raw["candidate_local"]) - sample
                    )
                    if nearest_raw
                    else None,
                    "nearest_raw_local_max_energy": float(nearest_raw["energy"]) if nearest_raw else None,
                    "nearest_raw_local_max_threshold": float(nearest_raw["threshold"])
                    if nearest_raw
                    else None,
                    "nearest_raw_local_max_distance_kept": nearest_raw["distance_kept"] == "True"
                    if nearest_raw
                    else None,
                    "reference_spacing_previous_samples": float(r["previous_reference_samples"])
                    if r["previous_reference_samples"]
                    else None,
                    "reference_spacing_next_samples": float(r["next_reference_samples"])
                    if r["next_reference_samples"]
                    else None,
                    "stage": "below_threshold",
                }
                reference_rows.append(row)
                grouped[(r["record"], int(r["channel"]), r["lead"], r["symbol"])].append(row)
    outpath = OUT / "below-threshold-reference-analysis.csv.gz"
    from research.priority2r_phase3.common import csv_write

    csv_write(outpath, reference_rows)
    csv_write(DOCS / "threshold-block-analysis.csv", blocks_out)
    csv_write(
        DOCS / "below-threshold-reference-summary.csv",
        [
            {
                "record": k[0],
                "channel": k[1],
                "lead": k[2],
                "symbol": k[3],
                "misses": len(v),
                **{
                    f"energy_threshold_ratio_{m}": val
                    for m, val in quantiles([x["energy_threshold_ratio"] for x in v]).items()
                },
                **{f"block_median_{m}": val for m, val in quantiles([x["median"] for x in v]).items()},
                **{f"block_p98_{m}": val for m, val in quantiles([x["p98"] for x in v]).items()},
                **{
                    f"block_threshold_{m}": val
                    for m, val in quantiles([x["threshold_formula"] for x in v]).items()
                },
                **{
                    f"local_qrs_energy_max_{m}": val
                    for m, val in quantiles([x["qrs_abs_max_existing_refinement_radius"] for x in v]).items()
                },
                "no_local_maximum": sum(x["nearest_local_max_sample"] is None for x in v),
                "opportunity_below_threshold": sum(
                    x["nearest_local_max_sample"] is not None
                    and not x["nearest_candidate_would_pass_threshold"]
                    for x in v
                ),
                "opportunity_passes_threshold": sum(x["nearest_candidate_would_pass_threshold"] for x in v),
            }
            for k, v in grouped.items()
        ],
    )
    csv_write(
        DOCS / "threshold-pooled-comparator-summary.csv",
        [
            {
                "population": name,
                **{
                    f"candidate_energy_{m}": val
                    for m, val in quantiles([x["candidate_energy"] for x in data]).items()
                },
                **{
                    f"threshold_{m}": val
                    for m, val in quantiles(
                        [x.get("threshold", x.get("candidate_threshold")) for x in data]
                    ).items()
                },
                **{
                    f"median_{m}": val
                    for m, val in quantiles([x.get("block_median", x.get("median")) for x in data]).items()
                },
                **{
                    f"p98_{m}": val
                    for m, val in quantiles([x.get("block_p98", x.get("p98")) for x in data]).items()
                },
                **{
                    f"dynamic_range_{m}": val
                    for m, val in quantiles(
                        [x.get("dynamic_range", x.get("p98_minus_median")) for x in data]
                    ).items()
                },
                **{
                    f"ratio_{m}": val
                    for m, val in quantiles([x["energy_threshold_ratio"] for x in data]).items()
                },
            }
            for name, data in (("matched", matched_rows), ("below_threshold_misses", reference_rows))
        ],
    )
    by_stratum = defaultdict(list)
    for x in matched_rows:
        by_stratum[(x["record"], x["channel"], x["lead"], x["symbol"])].append(x)
    csv_write(
        DOCS / "threshold-matched-reference-summary.csv",
        [
            {
                "record": k[0],
                "channel": k[1],
                "lead": k[2],
                "symbol": k[3],
                "matched": len(v),
                **{
                    f"candidate_energy_{m}": val
                    for m, val in quantiles([x["candidate_energy"] for x in v]).items()
                },
                **{f"threshold_{m}": val for m, val in quantiles([x["threshold"] for x in v]).items()},
                **{f"median_{m}": val for m, val in quantiles([x["block_median"] for x in v]).items()},
                **{f"p98_{m}": val for m, val in quantiles([x["block_p98"] for x in v]).items()},
                **{
                    f"dynamic_range_{m}": val for m, val in quantiles([x["dynamic_range"] for x in v]).items()
                },
                **{
                    f"ratio_{m}": val
                    for m, val in quantiles([x["energy_threshold_ratio"] for x in v]).items()
                },
            }
            for k, v in by_stratum.items()
        ],
    )
    summary = {
        "status": "passed",
        "below_threshold_misses": len(reference_rows),
        "matched_reference_comparators": len(matched_rows),
        "no_candidate_opportunity": sum(x["nearest_local_max_sample"] is None for x in reference_rows),
        "below_threshold_candidate_opportunity": sum(
            x["nearest_local_max_sample"] is not None for x in reference_rows
        ),
        "epsilon_floor_rows": sum(x["epsilon_floor_active"] for x in reference_rows),
        "continuous_measures_only": True,
        "medical_subclasses_created": False,
        "input_source": "Frozen baseline per-reference and candidate traces and exact saved energy/QRS arrays",
        "detailed_rows": "backend/research/results/priority2r/cycle2/below-threshold-reference-analysis.csv.gz",
    }
    save(DOCS / "threshold-decomposition.json", summary)
    print(summary, flush=True)


def run_clipped_support():
    source = ROOT / "backend/research/results/priority2r/phase3/c01-block-audit.csv.gz"
    clipped = []
    full_support = {}
    with gzip.open(source, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["population"] == "full":
                full_support[(row["record"], row["channel"], row["anchor_original"])] = (
                    int(row["support_start"]),
                    int(row["support_end"]),
                    float(row["threshold"]),
                )
                continue
            if row["population"] != "gaps" or row["support_clipped_vs_full"] != "True":
                continue
            full_start, full_end, full_level = full_support[
                (row["record"], row["channel"], row["anchor_original"])
            ]
            available_start, available_end = int(row["support_start"]), int(row["support_end"])
            full_samples = max(0, full_end - full_start)
            retained = max(0, available_end - available_start)
            clipped.append(
                {
                    **row,
                    "intended_full_support_start": full_start,
                    "intended_full_support_end": full_end,
                    "intended_full_support_samples": full_samples,
                    "observed_support_samples": retained,
                    "removed_support_samples": max(0, full_samples - retained),
                    "retained_support_fraction": retained / full_samples if full_samples else None,
                    "median_difference_full": None,
                    "p98_difference_full": None,
                    "threshold_full_record_oracle": full_level,
                    "threshold_difference_full": float(row["threshold_difference_full"]),
                    "counterfactual_role": "Full-record support is hidden-context diagnostic oracle only",
                }
            )
    from research.priority2r_phase3.common import csv_write

    csv_write(DOCS / "clipped-support-analysis.csv", clipped)
    differences = np.abs(np.asarray([float(x["threshold_difference_full"]) for x in clipped]))
    retain = np.asarray([x["retained_support_fraction"] for x in clipped], dtype=float)
    summary = {
        "status": "passed",
        "clipped_blocks": len(clipped),
        "full_context_blocks": 156096 - len(clipped),
        "support_samples_removed_quantiles": quantiles([x["removed_support_samples"] for x in clipped]),
        "retained_support_fraction_quantiles": quantiles(retain),
        "absolute_threshold_difference_full_context": quantiles(differences),
        "median_and_p98_full_values": "Not available in the frozen Phase 3 block-audit table; explicitly unreported rather than reconstructed approximately",
        "causal_effect": "Clipping changes support exactly where a global block intersects an observed-span boundary; threshold consequences vary, no support cutoff inferred",
        "source_sha256": digest(source),
        "counterfactual": "Nondeployable hidden full-record support",
    }
    save(DOCS / "clipped-support-summary.json", summary)
    print(summary, flush=True)


def run_threshold_oracle():
    """Force one below-threshold local maximum at a time as a labeled oracle."""
    detailed = OUT / "below-threshold-reference-analysis.csv.gz"
    grouped = defaultdict(list)
    with gzip.open(detailed, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            grouped[(row["record"], int(row["channel"]))].append(row)
    results = []
    for (record, channel), misses in grouped.items():
        stem = f"{record}-{channel}"
        meta = read(P2OUT / "baseline" / f"{stem}.json")
        candidate_rows = list(rows(P2OUT / "baseline" / f"{stem}-candidates.csv.gz"))
        candidates = {int(r["candidate_local"]): r for r in candidate_rows}
        with np.load(P2OUT / "baseline" / f"{stem}-arrays.npz") as archive:
            ecg, energy = archive["display_filtered"], archive["energy"]
            fs = float(meta["fs"])
            n = len(ecg)
            radius = max(1, round(0.1 * fs))
            med_radius = round(0.3 * fs)
            actual = [
                r for r in candidate_rows if r["distance_kept"] == "True" and r["above_threshold"] == "True"
            ]
            by_sample = {int(r["candidate_local"]): r for r in actual}
            peaks = np.asarray(meta["final_local"], dtype=int)
            for miss in misses:
                target = int(miss["nearest_local_max_sample"])
                forced = candidates[target]
                if forced["distance_kept"] != "True" or forced["above_threshold"] == "True":
                    raise AssertionError("Oracle target is not a separated below-threshold candidate")
                lo = max(0, target - 600)
                hi = min(n, target + 601)
                events = [(sample, row) for sample, row in by_sample.items() if lo <= sample < hi]
                events.append((target, forced))
                events.sort(key=lambda x: x[0])
                survivors = []
                target_peak = None
                target_decision = None
                previous_energy = None
                for candidate, row in events:
                    if "peak_local" in row and row.get("peak_local", "") != "":
                        peak = int(float(row["peak_local"]))
                    else:
                        a, b = max(0, candidate - radius), min(n, candidate + radius + 1)
                        med = float(
                            np.median(ecg[max(0, candidate - med_radius) : min(n, candidate + med_radius)])
                        )
                        peak = a + int(np.argmax(np.abs(ecg[a:b] - med)))
                    endpoint = peak < fs * 0.25 or peak > n - fs * 0.25
                    decision = "endpoint_rejection" if endpoint else "append"
                    if not endpoint and survivors and peak - survivors[-1][1] < fs * 0.25:
                        previous_energy = float(energy[survivors[-1][1]])
                        if float(energy[candidate]) > previous_energy:
                            decision = "replace_previous"
                            survivors[-1] = (candidate, peak)
                        else:
                            decision = "competition_rejected"
                    elif not endpoint:
                        survivors.append((candidate, peak))
                    if candidate == target:
                        target_peak = peak
                        target_decision = decision
                nearest_before = int(peaks[np.argmin(np.abs(peaks - target))]) if len(peaks) else None
                local_final = np.asarray([p for _, p in survivors], dtype=int)
                match = bool(np.any(np.abs(local_final - int(miss["sample"])) <= 0.150 * fs))
                results.append(
                    {
                        "record": record,
                        "channel": channel,
                        "symbol": miss["symbol"],
                        "reference_index": int(miss["reference_index"]),
                        "reference_sample": int(miss["sample"]),
                        "candidate_local_max_sample": target,
                        "candidate_energy": float(forced["energy"]),
                        "frozen_threshold": float(forced["threshold"]),
                        "required_threshold_margin": float(forced["threshold"]) - float(forced["energy"]),
                        "candidate_to_threshold_ratio": float(forced["energy"]) / float(forced["threshold"]),
                        "counterfactual_refined_peak": target_peak,
                        "counterfactual_endpoint_condition": bool(
                            target_peak < fs * 0.25 or target_peak > n - fs * 0.25
                        ),
                        "counterfactual_competition_decision": target_decision,
                        "nearest_baseline_peak_to_candidate": nearest_before,
                        "isolated_oracle_local_match_within_150ms": match,
                        "oracle_scope": "One reference-informed candidate admitted at its observed local maximum; all other thresholds/configuration frozen; local competition replay only; NOT a deployable candidate or measured full-record metric",
                    }
                )
    from research.priority2r_phase3.common import csv_write

    csv_write(OUT / "threshold-admission-oracle.csv.gz", results)
    stages = defaultdict(int)
    for r in results:
        stages[r["counterfactual_competition_decision"]] += 1
    summary = {
        "status": "passed",
        "isolated_reference_oracles": len(results),
        "downstream_decisions": dict(stages),
        "local_matches_after_isolated_admission": sum(
            r["isolated_oracle_local_match_within_150ms"] for r in results
        ),
        "nondeployable": True,
        "no_threshold_coefficient_fitted": True,
        "interpretation": "This oracle isolates the consequence of admitting each observed opportunity one at a time; it does not quantify joint false positives, interacting threshold admissions or a candidate-wide score.",
    }
    save(DOCS / "threshold-admission-oracle.json", summary)
    print(summary, flush=True)


if __name__ == "__main__":
    run_threshold()
