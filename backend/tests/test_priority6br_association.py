import pytest

from research.priority6br.association import count_states, review_candidates


def wave(kind, onset, peak, offset, start, *, lead="i", record="dev"):
    return {
        "kind": kind,
        "onset": onset,
        "peak": peak,
        "offset": offset,
        "source_indices": [start, start + 1, start + 2],
        "record": record,
        "lead": lead,
    }


def review(waves, observed=None):
    if observed is None:
        observed = [True] * 100
    return review_candidates(waves, record="dev", lead="i", fs=500, observed=observed, upstream_rejections=False)


def complete_sequence():
    return [
        wave("qrs", 5, 6, 7, 0),
        wave("t", 10, 11, 12, 3),
        wave("p", 20, 21, 22, 6),
        wave("qrs", 25, 26, 27, 9),
        wave("t", 30, 31, 32, 12),
        wave("p", 40, 41, 42, 15),
        wave("qrs", 45, 46, 47, 18),
    ]


def test_normal_order_does_not_certify_same_cycle_or_intervals():
    result = review(complete_sequence())
    mid = result["beats"][1]
    assert mid["record"] == "dev" and mid["lead"] == "i"
    assert mid["qrs"]["onset"] == 25 and mid["qrs"]["source_indices"] == [9, 10, 11]
    assert mid["qrs_duration_ms"] == 4.0
    assert mid["p"]["status"] == mid["t"]["status"] == "same_beat_association_unverified"
    assert mid["p"]["candidate_sources"] == [[6, 7, 8]]
    assert mid["t"]["candidate_sources"] == [[12, 13, 14]]
    assert mid["pr_ms"] is mid["qt_ms"] is mid["p_duration_ms"] is None
    assert len(result["unassociated_waves"]) == 4
    assert result["beats"][0]["p"]["status"] == "unsupported_pattern"
    assert result["beats"][-1]["t"]["status"] == "unsupported_pattern"


def test_missing_waves_and_extra_qrs_are_not_treated_as_absent_heart_waves():
    waves = [wave("qrs", 5, 6, 7, 0), wave("qrs", 25, 26, 27, 3), wave("qrs", 45, 46, 47, 6)]
    result = review(waves)
    assert result["beats"][1]["p"]["status"] == "missing_reference"
    assert result["beats"][1]["t"]["status"] == "missing_reference"
    assert result["beats"][1]["qt_ms"] is None


def test_repeated_p_and_t_are_ambiguous_and_not_duplicated():
    waves = [
        wave("qrs", 5, 6, 7, 0),
        wave("p", 10, 11, 12, 3),
        wave("p", 14, 15, 16, 6),
        wave("qrs", 25, 26, 27, 9),
        wave("t", 30, 31, 32, 12),
        wave("t", 34, 35, 36, 15),
        wave("qrs", 45, 46, 47, 18),
    ]
    result = review(waves)
    assert result["beats"][1]["p"]["status"] == "ambiguous_association"
    assert result["beats"][1]["t"]["status"] == "ambiguous_association"
    sources = [tuple(x) for b in result["beats"] for k in ("p", "t") for x in b[k]["candidate_sources"]]
    assert len(sources) == len(set(sources))
    assert len(result["unassociated_waves"]) == 4


def test_invalid_support_blocks_structural_measurement_and_context():
    observed = [True] * 100
    observed[26] = False
    result = review(complete_sequence(), observed)
    beat = result["beats"][1]
    assert beat["qrs_status"] == "invalid_signal_support" and beat["qrs_duration_ms"] is None
    assert beat["p"]["status"] == beat["t"]["status"] == "invalid_signal_support"
    observed = [True] * 100
    observed[15] = False
    result = review(complete_sequence(), observed)
    assert result["beats"][1]["p"]["status"] == "invalid_signal_support"
    assert result["beats"][1]["pr_ms"] is None


def test_invalid_context_without_a_wave_is_not_reported_as_missing_reference():
    waves = [wave("qrs", 5, 6, 7, 0), wave("qrs", 25, 26, 27, 3)]
    observed = [True] * 100
    observed[15] = False
    result = review(waves, observed)
    assert result["beats"][0]["t"]["status"] == "invalid_signal_support"
    assert result["beats"][1]["p"]["status"] == "invalid_signal_support"


def test_first_last_source_samples_and_single_beat_are_safe():
    data = [wave("p", 0, 1, 2, 0), wave("qrs", 94, 96, 99, 3)]
    result = review(data)
    assert result["beats"][0]["qrs_duration_ms"] == 10
    assert result["beats"][0]["p"]["status"] == "unsupported_pattern"
    assert len(result["outside_context_waves"]) == 1


@pytest.mark.parametrize(
    "waves,error",
    [
        ([wave("p", 1, 2, 3, 0, lead="ii")], "record_or_lead_mismatch"),
        ([wave("p", 1, 2, 3, 0, record="other")], "record_or_lead_mismatch"),
        ([wave("qrs", 1, 3, 2, 0)], "unsupported_or_conflicting_wave"),
        ([wave("qrs", 1, 2, 5, 0), wave("t", 4, 6, 7, 3)], "unsupported_overlapping_wave_groups"),
        ([wave("t", 8, 9, 10, 0), wave("qrs", 1, 2, 3, 3)], "unsupported_overlapping_wave_groups"),
        ([wave("qrs", 1, 2, 3, 0), wave("t", 5, 6, 7, 0)], "unsupported_or_conflicting_wave"),
        ([wave("other", 1, 2, 3, 0)], "unsupported_or_conflicting_wave"),
    ],
)
def test_mixed_identity_order_overlap_and_sources_fail_closed(waves, error):
    with pytest.raises(ValueError, match=error):
        review(waves)


def test_explicit_bool_validity_and_rate_are_required():
    with pytest.raises(ValueError, match="boolean"):
        review(complete_sequence(), [1] * 100)
    with pytest.raises(ValueError, match="sampling_rate"):
        review_candidates([], record="dev", lead="i", fs=float("nan"), observed=[True], upstream_rejections=False)
    with pytest.raises(ValueError, match="sampling_rate"):
        review_candidates([], record="dev", lead="i", fs=True, observed=[True], upstream_rejections=False)


def test_nonfinite_computed_duration_is_unavailable():
    result = review_candidates(
        [wave("qrs", 1, 2, 3, 0)], record="dev", lead="i", fs=1e-320,
        observed=[True] * 10, upstream_rejections=False,
    )
    assert result["beats"][0]["qrs_duration_ms"] is None
    assert result["beats"][0]["qrs_status"] == "invalid_numeric_result"


def test_upstream_rejected_marker_keeps_all_context_unsupported():
    result = review_candidates(
        complete_sequence(), record="dev", lead="i", fs=500, observed=[True] * 100, upstream_rejections=True
    )
    assert all(b["p"]["status"] == b["t"]["status"] == "unsupported_pattern" for b in result["beats"])
    assert len(result["unassociated_waves"]) == 4


def test_summary_counts_are_deterministic_and_do_not_report_valid_p_t_references():
    result = review(complete_sequence())
    assert count_states(result) == count_states(review(complete_sequence()))
    assert count_states(result)["qrs_beats"] == 3
    assert all(b["pr_ms"] is None and b["qt_ms"] is None for b in result["beats"])
