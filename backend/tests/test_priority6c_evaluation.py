from types import SimpleNamespace

import numpy as np
import pytest

from research.priority6c import evaluation as ev


def point(sample, status="complete"):
    return {"sample_index": sample, "status": status}


def beat(onset, offset, duration, *, number=1, sample=100, span="i:0"):
    return {
        "beat_index": number,
        "sample_index": sample,
        "span_id": span,
        "landmarks": {"qrs_onset": point(onset), "qrs_offset": point(offset)},
        "measurements": {"qrs_duration_ms": {"status": "complete", "value_ms": duration}},
    }


def test_qrs_summary_counts_unmatched_and_paired_coverage_without_artificial_improvement():
    null = dict.fromkeys(ev.QRS_OUTCOMES)

    def values(on, off, duration):
        return {"qrs_onset": on, "qrs_offset": off, "qrs_duration_ms": duration}

    events = [
        {
            "reference": values(10, 20, 20),
            "matched": True,
            "predictions": {
                "baseline": values(11, 22, 22),
                "rr_midpoint_guard_v1": values(11, 22, 22),
                "qrs_disagreement_guard_v1": values(11, 22, 22),
            },
        },
        {
            "reference": values(40, 50, 20),
            "matched": True,
            "predictions": {
                "baseline": values(45, 50, 10),
                "rr_midpoint_guard_v1": null,
                "qrs_disagreement_guard_v1": null,
            },
        },
        {"reference": values(70, 80, 20), "matched": False, "predictions": {m: null for m in ev.METHODS}},
    ]
    result = ev.summarize_qrs(events, 500)["qrs_onset"]
    assert result["eligible_reference_count"] == 3
    assert result["methods"]["baseline"]["coverage"] == pytest.approx(2 / 3)
    candidate = result["methods"]["rr_midpoint_guard_v1"]
    assert candidate["coverage"] == pytest.approx(1 / 3)
    assert candidate["unavailable_fraction"] == pytest.approx(2 / 3)
    assert candidate["matched_abstention_fraction"] == pytest.approx(1 / 2)
    assert candidate["median_absolute_error_ms"] == 2
    assert result["methods"]["baseline"]["median_absolute_error_ms"] == 6
    paired = result["paired"]["rr_midpoint_guard_v1"]
    assert paired["baseline_only_qualified"] == 1 and paired["candidate_only_qualified"] == 0
    assert paired["incremental_abstention_fraction_of_baseline_available"] == pytest.approx(1 / 2)
    assert paired["baseline_common"]["median_absolute_error_ms"] == 2
    assert paired["candidate_common"]["median_absolute_error_ms"] == 2


def test_metric_percentile_signed_and_empty_and_nonfinite():
    assert ev.metric_summary([])["median_absolute_error_ms"] is None
    summary = ev.metric_summary([-4, 6])
    assert summary["mean_signed_error_ms"] == 1
    assert summary["median_absolute_error_ms"] == 5
    assert summary["p95_absolute_error_ms"] == pytest.approx(5.9)
    with pytest.raises(ValueError, match="nonfinite"):
        ev.metric_summary([float("inf")])


def test_qrs_extraction_does_not_resurrect_missing_or_stale_interval():
    b = beat(90, 110, 40)
    assert ev.qrs_prediction(b) == {"qrs_onset": 90, "qrs_offset": 110, "qrs_duration_ms": 40}
    b["landmarks"]["qrs_onset"]["status"] = "unavailable"
    assert ev.qrs_prediction(b)["qrs_duration_ms"] is None
    b["landmarks"]["qrs_onset"] = point(111)
    assert ev.qrs_prediction(b)["qrs_duration_ms"] is None
    b["landmarks"]["qrs_onset"] = point(90)
    b["measurements"]["qrs_duration_ms"]["value_ms"] = float("inf")
    assert ev.qrs_prediction(b)["qrs_duration_ms"] is None
    assert all(v is None for v in ev.qrs_prediction(None).values())


def test_source_mask_requires_observed_provenance_and_finite_values():
    intervals = [
        SimpleNamespace(start=0, end=2, state="observed", source_state="observed"),
        SimpleNamespace(start=2, end=3, state="interpolated", source_state="invalid"),
        SimpleNamespace(start=3, end=4, state="observed", source_state="observed"),
    ]
    validity = SimpleNamespace(samples=4, provenance="source", intervals=intervals)
    assert ev._observed_mask(validity, np.array([1, np.nan, 1, 1])).tolist() == [True, False, False, True]
    validity.provenance = "legacy_unknown"
    assert not ev._observed_mask(validity, np.ones(4)).any()


def test_candidates_must_preserve_beat_identity_and_channel():
    baseline = {"channel": "i", "beats": [beat(90, 110, 40)]}
    same = {"channel": "i", "beats": [beat(90, 110, 40)]}
    candidate = {name: same for name in ev.METHODS[1:]}
    assert len(ev._same_beat_outputs(baseline, candidate)["baseline"]) == 1
    wrong = {"channel": "ii", "beats": [beat(90, 110, 40)]}
    with pytest.raises(ValueError, match="channel"):
        ev._same_beat_outputs(baseline, {ev.METHODS[1]: same, ev.METHODS[2]: wrong})
    wrong = {"channel": "i", "beats": [beat(90, 110, 40, sample=101)]}
    with pytest.raises(ValueError, match="identity"):
        ev._same_beat_outputs(baseline, {ev.METHODS[1]: same, ev.METHODS[2]: wrong})


def test_freeze_rejects_missing_source_inventory_before_data_access(tmp_path):
    freeze = {"configuration": ev.CONFIG, "source_sha256": {}, "versions": {}}
    with pytest.raises(ValueError, match="inventory"):
        ev._validate_freeze(tmp_path, freeze)


def test_unmatched_references_remain_in_denominator_and_not_zero_errors():
    ref = {"qrs": {"onset": 10, "offset": 20}}
    events = ev._reference_only_events([ref], 500)
    result = ev.summarize_qrs(events, 500)
    assert result["qrs_duration_ms"]["eligible_reference_count"] == 1
    for method in ev.METHODS:
        assert result["qrs_duration_ms"]["methods"][method]["coverage"] == 0
        assert result["qrs_duration_ms"]["methods"][method]["median_absolute_error_ms"] is None


def test_qrs_candidate_pt_fields_not_reported_as_qualified_predictions():
    all_beats = {name: {(1, 100, "i:0"): beat(90, 110, 40)} for name in ev.METHODS}
    result = ev._availability(all_beats, [(1, 100, "i:0")])
    assert result["qrs_disagreement_guard_v1"]["available_counts"]["p_onset"] == 0
    assert result["qrs_disagreement_guard_v1"]["available_counts"]["qt_ms"] == 0


def test_candidate_failure_preserves_comparator_and_yields_unavailable_candidate():
    baseline = {"channel": "i", "beats": [beat(90, 110, 40)], "region_summary": {"old": True}}
    failure = ev._failed_candidate(baseline, "candidate_processing_failure")
    assert ev.qrs_prediction(baseline["beats"][0])["qrs_duration_ms"] == 40
    assert all(v is None for v in ev.qrs_prediction(failure["beats"][0]).values())
    assert failure["audit"][0]["reason"] == "candidate_processing_failure"
    assert failure["region_summary"] is None
    assert set(ev._index_beats(failure)) == set(ev._index_beats(baseline))


def test_record_aggregation_does_not_serialize_ordinal_or_reference_events():
    import json

    ref = {"qrs_onset": 10, "qrs_offset": 20, "qrs_duration_ms": 20}
    event = {"reference": ref, "matched": True, "predictions": {method: dict(ref) for method in ev.METHODS}}
    records = [
        {"status": "processed", "development_ordinal": 12345, "qrs_metrics": ev.summarize_qrs([event], 500)}
    ]
    out = json.dumps(ev.aggregate_record_outcomes(records))
    assert "development_ordinal" not in out and "12345" not in out and "reference" not in out
