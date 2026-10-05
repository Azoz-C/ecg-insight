"""Small deterministic gates for the sealed research architecture adapters."""

import gzip
import hashlib
import inspect
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pytest
from wfdb import processing

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from research.priority2r.data import read_known_record
from research.priority2r_architecture.detectors import (
    DecisionEventAggregator,
    Detection,
    detect_with_units,
    localize_extrema,
)
from research.priority2r_architecture.run import (
    _complement_spans,
    _detect_with_watchdog,
    _full_detection_from_canonical_row,
    _full_match_changes,
    _iter_json_array_field,
    _metrics_for_detector_status,
    _stop_gqrs_worker_pool,
    _trace_decisions_near,
    _trace_is_gzip_complete,
    integer_sample,
    verify_context_design,
)
from research.priority2r_phase3.common import ROOT, digest, read

XQRS = "wfdb_xqrs_4_3_1_default"
GQRS = "wfdb_gqrs_4_3_1_default"


def test_integer_sample_accepts_serialized_integral_floats_without_truncation():
    assert integer_sample("0.0") == 0
    assert integer_sample("17") == 17
    with pytest.raises(ValueError, match="integral sample coordinate"):
        integer_sample("17.25")


def test_context_design_and_all_context_inputs_match_the_cycle2_seal():
    design = verify_context_design()
    assert design["selection_rows"] == 330
    assert design["total_context_pairs"] == 11880


def test_detector_timeout_metrics_are_unavailable_not_zero_detections():
    scored_empty_result = {
        "tp": 0,
        "fp": 0,
        "fn": 2601,
        "sensitivity": 0.0,
        "sensitivity_unavailable_reason": None,
        "ppv": None,
        "ppv_unavailable_reason": "zero_denominator",
        "f1": 0.0,
        "f1_unavailable_reason": None,
        "signed_offset_ms_p50": None,
        "timing_unavailable_reason": "no_matched_beats",
    }
    values, status, unavailable_count = _metrics_for_detector_status("execution_timeout", scored_empty_result)
    assert status == "unavailable"
    assert unavailable_count is None
    assert values["tp"] is values["fp"] is values["fn"] is None
    assert values["sensitivity"] is values["ppv"] is values["f1"] is None
    assert values["sensitivity_unavailable_reason"] == "detector_status:execution_timeout"
    assert _metrics_for_detector_status("success_zero_detections", scored_empty_result)[1:] == (
        "scored",
        0,
    )


def test_full_record_gain_loss_comparison_is_unavailable_after_detector_failure():
    assert _full_match_changes("execution_timeout", set(), {1, 2}, {1, 2, 3}) == (None, None)
    assert _full_match_changes("success", {1, 3}, {2, 3}, {1, 2, 3}) == (1, 1)


def test_canonical_full_record_failure_overrides_stale_success_cache():
    stale_cache = Detection(architecture=GQRS, status="success_zero_detections")
    full_row = {
        "architecture": GQRS,
        "detector_status": "execution_timeout",
        "error_type": "DetectorExecutionTimeout",
        "initialization": "timeout_before_result",
    }
    result = _full_detection_from_canonical_row(full_row, stale_cache)
    assert result.status == "execution_timeout"
    assert result.error_type == "DetectorExecutionTimeout"


def pulse_train(fs=360, seconds=20):
    time = np.arange(round(seconds * fs), dtype=float) / fs
    signal = np.zeros_like(time)
    for beat in np.arange(1.0, seconds - 1.0, 1.0):
        signal += np.exp(-0.5 * ((time - beat) / 0.014) ** 2)
        signal -= 0.55 * np.exp(-0.5 * ((time - beat - 0.025) / 0.018) ** 2)
    return signal


def test_architecture_seal_pins_wfdb_source_defaults_and_unchanged_scorer():
    docs = ROOT / "docs/priority2r/architecture-cycle"
    seal = read(docs / "architecture-study-seal.json")
    protocol = read(docs / "architecture-study-protocol.json")
    audit = read(docs / "architecture-source-audit.json")
    start = read(docs / "start/architecture-cycle-start.json")

    source = Path(inspect.getsourcefile(processing.XQRS))
    assert seal["status"] == "passed" and seal["sealed_before_scoring"]
    assert version("wfdb") == "4.3.1"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == audit["implementation_sha256"]
    assert digest(ROOT / "backend/research/priority2/evaluation.py") == protocol["source_sha256"][
        "backend/research/priority2/evaluation.py"
    ]
    assert protocol["architectures"] == ["frozen_current", XQRS, GQRS]
    assert protocol["candidate_ids_registered_before_results"] == []
    conf = processing.XQRS.Conf()
    assert {
        name: getattr(conf, name)
        for name in ("hr_init", "hr_max", "hr_min", "qrs_width", "qrs_thr_init", "qrs_thr_min", "ref_period", "t_inspect_period")
    } == protocol["xqrs_default_conf"]
    assert audit["gqrs"]["default_parameters"]["threshold"] == 1.0
    assert audit["pan_tompkins_or_hamilton"]["status"] == "NOT ELIGIBLE — IMPLEMENTATION PROVENANCE INSUFFICIENT"
    assert not protocol["candidate_ids_registered_before_results"]
    assert start["status"] == "passed"
    assert digest(ROOT / "backend/app/processing/peaks.py") == start["source_hashes"][
        "backend/app/processing/peaks.py"
    ]
    assert not {"record", "symbol", "annotation", "reference"} & set(
        inspect.signature(detect_with_units).parameters
    )


def test_instrumented_xqrs_fiducials_equal_native_wfdb_default():
    signal = pulse_train()
    observed = detect_with_units(XQRS, signal, 360, units="mV")
    native = processing.xqrs_detect(signal, 360, learn=True, verbose=False)

    assert observed.status in {"success", "success_zero_detections"}
    np.testing.assert_array_equal(observed.fiducials, native)
    assert observed.initialization == "default_fallback"
    assert observed.final_state["decision_counts"]


def test_physical_unit_adapters_produce_same_native_coordinates():
    signal = pulse_train(seconds=12)
    for architecture in (XQRS, GQRS):
        mv = detect_with_units(architecture, signal, 360, units="mV")
        uv = detect_with_units(architecture, signal * 1000, 360, units="µV")
        adc = detect_with_units(
            architecture,
            signal * 100,
            360,
            units="ADC counts",
            adc_mv_per_count=0.01,
        )
        assert mv.status == uv.status == adc.status
        np.testing.assert_array_equal(mv.fiducials, uv.fiducials)
        np.testing.assert_array_equal(mv.fiducials, adc.fiducials)
        assert np.all((mv.fiducials >= 0) & (mv.fiducials < len(signal)))
        if architecture == GQRS and mv.status in {"success", "success_zero_detections"}:
            assert mv.adc["bits"] == 24 and mv.adc["zero"] == 0 and mv.adc["gain"] > 0


def test_unknown_calibration_and_unsupported_rates_return_structured_status():
    signal = pulse_train(seconds=12)
    unknown = detect_with_units(XQRS, signal, 360, units="Unknown")
    unscaled_adc = detect_with_units(XQRS, signal, 360, units="ADC counts")
    unsupported_x = detect_with_units(XQRS, signal, 40, units="mV")
    unsupported_g = detect_with_units(GQRS, signal, 50, units="mV")

    assert unknown.status == unscaled_adc.status == "missing_required_metadata"
    assert unsupported_x.status == unsupported_g.status == "unsupported_sampling_rate"
    assert unknown.error_type == "MissingPhysicalCalibration"


def test_each_gap_island_is_a_separate_local_coordinate_run():
    gaps = [(1200, 1440), (2800, 3160)]
    spans = _complement_spans(4320, gaps)
    assert spans == [(0, 1200), (1440, 2800), (3160, 4320)]
    signal = pulse_train(seconds=12)
    mapped = []
    for start, end in spans:
        span = signal[start:end]
        first = detect_with_units(XQRS, span, 360, units="mV")
        second = detect_with_units(XQRS, span, 360, units="mV")
        np.testing.assert_array_equal(first.fiducials, second.fiducials)
        assert first.status == second.status
        mapped.extend((first.fiducials + start).tolist())
    assert all(any(start <= sample < end for start, end in spans) for sample in mapped)
    assert not any(start <= sample < end for start, end in gaps for sample in mapped)


def test_localization_adapter_matches_only_the_sealed_extremum_operation():
    fs = 360
    signal = pulse_train(seconds=12)
    native = np.array([360, 720, 1080, 1440], dtype=np.int64)
    actual, status = localize_extrema(signal, fs, native)
    stages, _ = filter_signal(signal, fs, ProcessingConfig())
    display = np.asarray(stages["filtered"], dtype=float)
    expected = []
    for candidate in native:
        lo, hi = max(0, candidate - 36), min(len(display), candidate + 37)
        base_lo, base_hi = max(0, candidate - 108), min(len(display), candidate + 108)
        baseline = np.median(display[base_lo:base_hi])
        expected.append(lo + int(np.argmax(np.abs(display[lo:hi] - baseline))))

    assert status == "success"
    np.testing.assert_array_equal(actual, expected)
    assert np.all((actual >= 0) & (actual < len(signal)))


def test_short_spans_are_structured_and_never_emit_out_of_grid_coordinates():
    for architecture in (XQRS, GQRS):
        result = detect_with_units(architecture, np.zeros(8), 360, units="mV")
        assert result.status in {
            "success",
            "success_zero_detections",
            "insufficient_numerical_context",
            "algorithm_exception",
        }
        assert np.all((result.fiducials >= 0) & (result.fiducials < 8))


def test_validation_quarantine_rejects_records_outside_the_frozen_inventory():
    try:
        read_known_record("validation", "unlisted")
    except ValueError as exc:
        assert "outside frozen development inventory" in str(exc)
    else:
        raise AssertionError("Unlisted annotated data escaped the frozen development allowlist")


def test_trace_analysis_streams_target_neighborhoods_from_gzip_json(tmp_path):
    events = [
        {"sample_local": 10, "decision": "accepted"},
        {"sample_local": 100, "decision": "adaptive_threshold_rejection"},
        {"sample_local": 400, "state_update": "noise"},
    ]
    path = tmp_path / "trace.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        json.dump({"summary": {"architecture": XQRS}, "native_fiducials": [10], "threshold_decisions": events}, stream)

    assert _trace_is_gzip_complete(path)
    assert list(_iter_json_array_field(path, "threshold_decisions")) == events
    assert _trace_decisions_near(path, [105], 10) == [events[1]]
    path.write_bytes(path.read_bytes() + b"changed")
    assert not _trace_is_gzip_complete(path)


def test_repeated_backsearch_trace_aggregation_preserves_attempts_and_threshold_range():
    aggregate = DecisionEventAggregator()
    for threshold, backsearch, reason in (
        (0.8, False, "adaptive_threshold_rejection"),
        (0.6, True, "adaptive_threshold_rejection"),
        (0.4, True, "refractory_rejection"),
    ):
        aggregate.add(
            {
                "sample_local": 100,
                "backsearch": backsearch,
                "energy": 0.3,
                "threshold": threshold,
                "previous_qrs_local": 50,
                "rr_recent_samples": 75.0,
                "decision": reason,
                "accepted": False,
            }
        )
    event = aggregate.events()[0]
    assert event["attempt_count"] == 3
    assert event["backsearch_attempts"] == 2
    assert event["decision_counts_by_reason"] == {
        "adaptive_threshold_rejection": 2,
        "refractory_rejection": 1,
    }
    assert event["min_threshold"] == 0.4 and event["max_threshold"] == 0.8
    assert event["decision"] == "mixed_attempts"


def test_gqrs_watchdog_executes_the_faithful_detector_in_an_isolated_worker():
    signal = pulse_train(seconds=8)
    try:
        result = _detect_with_watchdog(
            GQRS, signal, 360, units="mV", capture_decisions=False,
            decision_samples=(), decision_radius=0,
        )
        assert result.status in {"success", "success_zero_detections"}
        assert np.all((result.fiducials >= 0) & (result.fiducials < len(signal)))
    finally:
        _stop_gqrs_worker_pool()
