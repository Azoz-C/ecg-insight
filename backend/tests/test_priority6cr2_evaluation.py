"""Failure isolation and audit accounting tests; synthetic metadata only."""

from collections import Counter

from research.priority6cr2.evaluation import _audit_counts, _run_independent_candidates


def test_candidate_exception_does_not_hide_baseline_or_other_candidates():
    counts, times = Counter(), Counter()
    baseline = {"status": "complete", "beats": 4}

    def fail():
        raise RuntimeError("synthetic candidate fault")

    stages = _run_independent_candidates(
        (("qrs", fail), ("pt", lambda: {"status": "complete", "beats": 4}),
         ("diagnostic", lambda: {"flags": 1})),
        counts,
        times,
    )
    assert baseline == {"status": "complete", "beats": 4}
    assert stages["qrs"] is None
    assert stages["pt"] == baseline
    assert stages["diagnostic"] == {"flags": 1}
    assert counts["qrs_failure_RuntimeError"] == 1
    assert set(times) == {"qrs_s", "pt_s", "diagnostic_s"}


def test_reason_only_guard_audit_entries_are_counted():
    counts = Counter()
    _audit_counts(
        {"audit": [
            {"field": "p_peak", "reason": "rr_midpoint_ownership"},
            {"field": "t_peak", "decision": "relocated", "reason": "single_extremum"},
        ]},
        "pt",
        counts,
    )
    assert counts["pt:guard:p_peak:rr_midpoint_ownership"] == 1
    assert counts["pt:decision:t_peak:relocated:single_extremum"] == 1
