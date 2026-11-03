from research.priority4.compare_independent import _aggregate, _bootstrap_delta, _record_values


def _record(name: str, landmark_error: float | None) -> dict:
    beat = {
        "landmarks": {
            "p_onset": {
                "reference_sample": 10,
                "prediction_sample": 10 if landmark_error is None else 10 + landmark_error,
                "prediction_status": "unavailable" if landmark_error is None else "complete",
                "prediction_reason": "outside_qualified_span" if landmark_error is None else None,
                "signed_error_ms": landmark_error,
            }
        },
        "measurements": {},
    }
    return {
        "record": name,
        "metrics": {
            "p_onset": {
                "eligible_annotations": 1,
                "qualified_predictions": int(landmark_error is not None),
                "invalid_reference_intervals": 0,
                "unmatched_reference_annotations": 0,
            }
        },
        "beat_details": [beat],
    }


def test_record_values_preserve_unavailable_reason_and_signed_error():
    available = _record_values(_record("a", -12.0), "p_onset")
    missing = _record_values(_record("b", None), "p_onset")

    assert available["eligible"] == 1
    assert available["qualified"] == 1
    assert available["mean_signed_error_ms"] == -12.0
    assert available["median_absolute_error_ms"] == 12.0
    assert missing["coverage"] == 0
    assert missing["unavailable_reasons"] == {"outside_qualified_span": 1}


def test_cluster_bootstrap_is_seeded_and_keeps_records_as_units():
    baseline = {"a": _record_values(_record("a", 0.0), "p_onset"), "b": _record_values(_record("b", None), "p_onset")}
    candidate = {"a": _record_values(_record("a", 0.0), "p_onset"), "b": _record_values(_record("b", 8.0), "p_onset")}

    first = _bootstrap_delta(baseline, candidate, ["a", "b"], 20261103, 1000)
    second = _bootstrap_delta(baseline, candidate, ["a", "b"], 20261103, 1000)
    aggregate = _aggregate(candidate, ["a", "b"])

    assert first == second
    assert first["coverage_difference_percentage_points"]["ci_95_percentile"] == [0.0, 100.0]
    assert aggregate["mean_signed_error_ms"] == 4.0
