"""Denominator and shift accounting tests; no clinical or patient evidence."""

import pytest

from research.priority6cr.evaluation import _shift_summary, summarize


def _event(reference, baseline, candidate, matched=True):
    def qrs(on, off):
        return {"qrs_onset": on, "qrs_offset": off,
                "qrs_duration_ms": None if on is None or off is None else (off - on) * 2.0}
    return {"reference": qrs(*reference), "baseline": qrs(*baseline),
            "candidate": qrs(*candidate), "matched": matched}


def test_matched_and_missing_references_contribute_to_denominator_and_common_pairs():
    events = [_event((100, 150), (98, 152), (99, 151)),
              _event((200, 250), (198, 251), (None, None)),
              _event((300, 350), (None, None), (None, None), False)]
    qrs = summarize(events, 500)["qrs_onset"]
    assert qrs["eligible"] == 3
    assert qrs["matched"] == 2
    assert qrs["baseline"]["coverage"] == pytest.approx(2 / 3)
    assert qrs["candidate"]["coverage"] == pytest.approx(1 / 3)
    assert qrs["baseline_only"] == 1
    assert qrs["baseline_common"]["median_absolute_error_ms"] == 4
    assert qrs["candidate_common"]["median_absolute_error_ms"] == 2
    assert qrs["common_better_count"] == 1


def test_candidate_only_and_empty_denominator_are_explicit():
    qrs = summarize([_event((100, 150), (None, None), (99, 151))], 500)["qrs_onset"]
    assert qrs["candidate_only"] == 1
    empty = summarize([], 500)["qrs_offset"]
    assert empty["baseline"]["coverage"] is None
    assert empty["candidate"]["n"] == 0


def test_shift_summary_is_signed_and_empty_safe():
    assert _shift_summary([-4.0, 0.0, 8.0]) == {
        "count": 3, "negative": 1, "positive": 1, "zero": 1,
        "median_signed_ms": 0.0, "maximum_absolute_ms": 8.0,
    }
    assert _shift_summary([])["median_signed_ms"] is None
