"""Candidate boundaries and delegation to the exact measured research mechanisms."""

import inspect

import numpy as np
import pytest

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from research.priority2r.candidates import CANDIDATES, candidate_config, run_candidate
from research.priority2r.data import observed_traces
from research.priority2r.trace import CONFIGS, DetectorConfig


@pytest.mark.parametrize("candidate_id", CANDIDATES)
def test_candidate_adapter_is_identical_to_measured_config_and_cannot_borrow_gap(candidate_id):
    t = np.arange(4000) / 360
    raw = np.sin(2 * np.pi * 1.2 * t) ** 15 + 0.02 * np.sin(2 * np.pi * 14 * t)
    spans = [(0, 1700), (1900, 4000)]
    expected, _ = observed_traces(raw, 360, spans, CONFIGS[CANDIDATES[candidate_id]])
    changed = raw.copy()
    changed[1700:1900] = np.nan
    actual, unavailable = run_candidate(candidate_id, changed, 360, spans)
    assert not unavailable
    for left, right in zip(expected, actual, strict=True):
        assert left.offset == right.offset
        np.testing.assert_array_equal(left.final_original, right.final_original)
        for name, array in left.arrays.items():
            np.testing.assert_array_equal(array, right.arrays[name])
        assert right.oracle is None


@pytest.mark.parametrize(
    "candidate_id,changed", [("R2R-C01", "threshold_origin"), ("R2R-C02", "competition_energy")]
)
def test_each_registered_candidate_changes_exactly_one_frozen_mechanism(candidate_id, changed):
    config = candidate_config(candidate_id)
    original = DetectorConfig().to_dict()
    assert {key for key, value in config.to_dict().items() if original[key] != value} == {changed}
    assert DetectorConfig(**config.to_dict()) == config


def test_original_coordinate_candidate_keeps_all_observed_default_exact():
    t = np.arange(6000) / 360
    raw = np.sin(2 * np.pi * 1.1 * t) ** 15
    filtered, _ = filter_signal(raw, 360, ProcessingConfig())
    expected, _ = detect_r_peaks(filtered["filtered"], 360)
    traces, unavailable = run_candidate("R2R-C01", raw, 360, [(0, len(raw))])
    assert not unavailable
    np.testing.assert_array_equal(traces[0].final_original, expected)


def test_candidate_interface_excludes_oracles_labels_and_identity():
    assert list(inspect.signature(run_candidate).parameters) == [
        "candidate_id",
        "raw",
        "fs",
        "observed_spans",
    ]
    for name in ("oracle_display", "endpoint_off", "record104", "unknown"):
        with pytest.raises(ValueError, match="Unknown research candidate"):
            candidate_config(name)
