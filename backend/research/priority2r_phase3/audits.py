"""Read-only consistency checks on actual frozen detector traces, not new variants."""

from collections import Counter

import numpy as np


def check_bookkeeping(trace):
    """Verify each observed decision against its actual inputs and prior survivors."""
    survivors = []
    energy = trace.arrays.get("energy")
    for event in trace.refinements:
        candidate, peak = event["candidate_local"], event["peak_local"]
        previous = survivors[-1] if survivors else None
        assert event["previous_candidate_local"] == (previous[0] if previous else None)
        assert event["previous_peak_local"] == (previous[1] if previous else None)
        assert event["candidate_energy"] == energy[candidate]
        if previous:
            assert event["previous_candidate_energy"] == energy[previous[0]]
            assert event["previous_refined_energy"] == energy[previous[1]]
        if event["endpoint_condition"]:
            expected = "endpoint_rejection"
        elif previous and peak - previous[1] < trace.fs * 0.25:
            index = previous[0] if trace.config.competition_energy == "candidate" else previous[1]
            expected = "replace_previous" if energy[candidate] > energy[index] else "competition_rejected"
        else:
            expected = "append"
        assert event["decision"] == expected, (candidate, expected, event["decision"])
        if expected == "append":
            survivors.append((candidate, peak))
        elif expected == "replace_previous":
            assert event["replaced_candidate_local"] == survivors[-1][0]
            survivors[-1] = (candidate, peak)
    assert [p for _, p in survivors] == trace.final_local.tolist()
    assert [c for c, _ in survivors] == trace.survivors
    keep = {c for c, _ in survivors}
    assert all(event["final_survivor"] == (event["candidate_local"] in keep) for event in trace.refinements)


def c02_lineage(baseline, candidate):
    assert baseline.offset == candidate.offset and baseline.fs == candidate.fs
    for name in baseline.arrays:
        np.testing.assert_array_equal(baseline.arrays[name], candidate.arrays[name])
    assert baseline.blocks == candidate.blocks
    np.testing.assert_array_equal(baseline.raw_candidates, candidate.raw_candidates)
    np.testing.assert_array_equal(baseline.separated_candidates, candidate.separated_candidates)
    np.testing.assert_array_equal(baseline.suppressors, candidate.suppressors)
    check_bookkeeping(baseline)
    check_bookkeeping(candidate)
    static = (
        "candidate_local",
        "candidate_original",
        "candidate_energy",
        "threshold",
        "search_start_local",
        "search_end_local",
        "median_start_local",
        "median_end_local",
        "local_median",
        "peak_local",
        "peak_original",
        "displacement_samples",
        "peak_minus_median",
        "endpoint_condition",
    )
    changed, counts = [], Counter()
    for old, new in zip(baseline.refinements, candidate.refinements, strict=True):
        assert all(old[name] == new[name] for name in static)
        counts["audited_refinements"] += 1
        previous_same = (old["previous_candidate_local"], old["previous_peak_local"]) == (
            new["previous_candidate_local"],
            new["previous_peak_local"],
        )
        decision_changed = old["decision"] != new["decision"]
        survivor_changed = old["final_survivor"] != new["final_survivor"]
        if not previous_same or decision_changed or survivor_changed:
            if previous_same and decision_changed:
                assert old["decision"] in {"replace_previous", "competition_rejected"}
                assert new["decision"] in {"replace_previous", "competition_rejected"}
                cause = "direct_energy_coordinate_comparison"
            elif not previous_same:
                assert counts["direct_energy_coordinate_comparison"] > 0
                cause = "propagated_previous_survivor"
            else:
                cause = "final_survival_changed_by_later_competition"
            counts[cause] += 1
            counts["changed_decisions"] += int(decision_changed)
            counts["changed_final_survivor_events"] += int(survivor_changed)
            changed.append(
                {
                    "candidate_original": old["candidate_original"],
                    "span_start": baseline.offset,
                    "cause": cause,
                    "decision_changed": decision_changed,
                    "final_survival_changed": survivor_changed,
                    "baseline_spacing_samples": old["peak_local"] - old["previous_peak_local"]
                    if old["previous_peak_local"] is not None
                    else None,
                    "c02_spacing_samples": new["peak_local"] - new["previous_peak_local"]
                    if new["previous_peak_local"] is not None
                    else None,
                    "baseline_winner_candidate_local": old["candidate_local"]
                    if old["decision"] in {"append", "replace_previous"}
                    else old["previous_candidate_local"],
                    "c02_winner_candidate_local": new["candidate_local"]
                    if new["decision"] in {"append", "replace_previous"}
                    else new["previous_candidate_local"],
                    "baseline": old,
                    "C02": new,
                }
            )
    old_samples, new_samples = set(baseline.final_original), set(candidate.final_original)
    explained = {row["baseline"]["peak_original"] for row in changed if row["final_survival_changed"]}
    assert (old_samples ^ new_samples) <= explained
    if changed:
        assert counts["direct_energy_coordinate_comparison"] > 0
    counts["removed_final_samples"] = len(old_samples - new_samples)
    counts["added_final_samples"] = len(new_samples - old_samples)
    return dict(counts), changed


def c01_blocks(baseline, candidate, full_blocks, full_energy):
    """Verify actual global blocks on their own observed energy; full data are audit-only."""
    assert baseline.offset == candidate.offset and baseline.fs == candidate.fs
    for name in ("display_filtered", "qrs", "gradient", "squared_gradient", "energy"):
        if name in baseline.arrays:
            np.testing.assert_array_equal(baseline.arrays[name], candidate.arrays[name])
    np.testing.assert_array_equal(baseline.separated_candidates, candidate.separated_candidates)
    block = max(1, round(8 * candidate.fs))
    offset, n = candidate.offset, len(candidate.ecg)
    if offset % block == 0:
        for name in baseline.arrays:
            np.testing.assert_array_equal(baseline.arrays[name], candidate.arrays[name])
        np.testing.assert_array_equal(baseline.final_original, candidate.final_original)
    reference_blocks = {row["anchor_original"]: row for row in full_blocks}
    expected_anchors = list(range(-(offset % block), n, block)) if candidate.blocks else []
    assert [row["anchor_local"] for row in candidate.blocks] == expected_anchors
    rows = []
    for event in candidate.blocks:
        start = event["anchor_local"]
        stop = min(n, start + block)
        lo, hi = max(0, start - block // 2), min(n, stop + block // 2)
        assert event["start_local"] == max(0, start) and event["end_local"] == stop
        assert (event["support_start_local"], event["support_end_local"]) == (lo, hi)
        assert offset <= event["support_start_original"] < event["support_end_original"] <= offset + n
        local = candidate.arrays["energy"][lo:hi]
        noise = float(np.median(local))
        level = max(noise + 0.25 * (float(np.quantile(local, 0.98)) - noise), np.finfo(float).eps)
        assert event["noise_median"] == noise and event["threshold"] == level
        assert np.all(candidate.arrays["thresholds"][max(0, start) : stop] == level)
        full = reference_blocks[event["anchor_original"]]
        same_support = (event["support_start_original"], event["support_end_original"]) == (
            full["support_start_original"],
            full["support_end_original"],
        )
        same_energy = np.array_equal(local, full_energy[offset + lo : offset + hi])
        if same_support and same_energy:
            assert level == full["threshold"]
        rows.append(
            {
                "span_start": offset,
                "span_end": offset + n,
                "anchor_original": event["anchor_original"],
                "assignment_start": event["start_original"],
                "assignment_end": event["end_original"],
                "support_start": offset + lo,
                "support_end": offset + hi,
                "support_clipped_vs_full": not same_support,
                "same_coordinate_energy_exact": same_energy,
                "threshold": level,
                "full_threshold": full["threshold"],
                "threshold_equal_full": level == full["threshold"],
                "threshold_difference_full": level - full["threshold"],
                "baseline_threshold_at_assignment_start": float(baseline.arrays["thresholds"][max(0, start)]),
                "zero_origin_equivalence_required": offset % block == 0,
            }
        )
    return rows
