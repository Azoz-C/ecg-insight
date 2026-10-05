import hashlib
import inspect
from pathlib import Path

import numpy as np
import pytest
from wfdb import processing

from research.priority2r.data import read_known_record
from research.priority2r_phase3.common import ROOT, read
from research.priority2r_xqrs_integration import study

QRS_SOURCE_SHA256 = "ea01fb189275a636a39d139d3c3dbe6e21a36d606f84987b7a2f5c5fd035284a"


def _pulse_train(fs=250, duration=20):
    t = np.arange(round(duration * fs), dtype=float) / fs
    return sum(
        (
            np.exp(-0.5 * ((t - second) / 0.014) ** 2)
            - 0.55 * np.exp(-0.5 * ((t - second - 0.025) / 0.018) ** 2)
            for second in np.arange(1, duration - 1, 1)
        ),
        start=np.zeros_like(t),
    )


def test_installed_wfdb_xqrs_source_hash_and_default_configuration_are_exact():
    source = Path(inspect.getsourcefile(processing.XQRS)).resolve()
    assert hashlib.file_digest(source.open("rb"), "sha256").hexdigest() == QRS_SOURCE_SHA256
    config = processing.XQRS.Conf()
    assert {
        name: getattr(config, name)
        for name in (
            "hr_init",
            "hr_max",
            "hr_min",
            "qrs_width",
            "qrs_thr_init",
            "qrs_thr_min",
            "ref_period",
            "t_inspect_period",
        )
    } == {
        "hr_init": 75,
        "hr_max": 200,
        "hr_min": 25,
        "qrs_width": 0.1,
        "qrs_thr_init": 0.13,
        "qrs_thr_min": 0,
        "ref_period": 0.2,
        "t_inspect_period": 0,
    }


def test_unknown_units_are_rejected_before_detector_construction(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Unknown units reached native XQRS")

    monkeypatch.setattr(study, "IntegrationXQRS", forbidden)
    result = study.run_xqrs(_pulse_train(), 250, units="Unknown")
    assert result.status == "missing_required_metadata"
    assert result.error_type == "MissingPhysicalCalibration"
    assert result.fiducials.size == 0


@pytest.mark.parametrize(
    ("units", "scale", "gain", "offset"),
    [("mV", 1.0, None, 0), ("µV", 1000.0, None, 0), ("V", 0.001, None, 0), ("ADC counts", 1000.0, 0.001, 2048)],
)
def test_calibrated_units_convert_to_the_same_native_xqrs_events(units, scale, gain, offset):
    signal = _pulse_train()
    expected = study.run_xqrs(signal, 250, units="mV", learn=True)
    supplied = signal * scale if units != "ADC counts" else signal / gain + offset
    actual = study.run_xqrs(
        supplied,
        250,
        units=units,
        adc_mv_per_count=gain,
        adc_offset=offset,
        learn=True,
    )
    assert actual.status == expected.status
    assert actual.initialization == expected.initialization
    np.testing.assert_array_equal(actual.fiducials, expected.fiducials)


def test_learning_success_and_fallback_are_reported_separately():
    learned = study.run_xqrs(_pulse_train(250), 250, units="mV", learn=True)
    assert learned.status == "success"
    assert learned.initialization == "learned"
    assert len(learned.learning_samples) == 8
    fallback = study.run_xqrs(_pulse_train(360, duration=10), 360, units="mV", learn=True)
    assert fallback.status == "success"
    assert fallback.initialization == "default_fallback"
    assert len(fallback.learning_samples) < 8
    diagnostic = study.run_xqrs(_pulse_train(250), 250, units="mV", learn=False)
    assert diagnostic.status in study.OK
    assert diagnostic.initialization == "default_initialization_learn_false"
    assert not diagnostic.learning_samples


def test_installed_xqrs_backsearch_acceptance_trace_matches_native_fiducials():
    recording, _, _, _ = read_known_record("mitdb", "101")
    raw = np.asarray(recording.p_signal[:, 1], dtype=float)
    result = study.run_xqrs(raw, recording.fs, units=recording.units[1], learn=True)
    assert result.status == "success"
    assert len(result.backsearch_fiducials) == 929
    assert set(result.backsearch_fiducials).issubset(set(result.fiducials.tolist()))
    traced_backsearch_updates = {
        int(event["sample_local"])
        for event in result.decisions
        if event.get("state_update") == "qrs_backsearch"
    }
    assert traced_backsearch_updates == set(result.backsearch_fiducials)


def test_fresh_span_calls_have_no_carried_state_and_are_deterministic():
    signal = _pulse_train(250, duration=12)
    first = study.run_xqrs(signal, 250, units="mV", learn=True)
    study.run_xqrs(signal[::-1].copy(), 250, units="mV", learn=True)
    second = study.run_xqrs(signal, 250, units="mV", learn=True)
    np.testing.assert_array_equal(first.fiducials, second.fiducials)
    assert first.initial_state == second.initial_state
    assert first.final_state == second.final_state


def test_initial_state_ablation_skips_only_the_nonexistent_prior_qrs_refractory_check():
    values = np.linspace(0.0, 1.0, 100)
    regular = study.IntegrationXQRS(values, 250)
    ablated = study.IntegrationXQRS(values, 250, initial_state_ablation=True)
    for detector in (regular, ablated):
        detector.last_qrs_peak_num = None
        detector.last_qrs_ind = 0
        detector.peak_inds_i = np.asarray([10], dtype=int)
        detector.sig_i = np.zeros(11, dtype=float)
        detector.sig_i[10] = 2.0
        detector.qrs_thr = 1.0
        detector.ref_period = 50
        detector.t_inspect_period = 0
        detector.rr_recent = 250.0
    assert regular._is_qrs(0) is False
    assert ablated._is_qrs(0) is True
    assert ablated._attempt_counts == {"accepted": 1}
    assert regular._attempt_counts == {"refractory_rejection": 1}


def test_focused_trace_aggregates_repeated_rejections_with_threshold_history():
    trace = study.FocusedDecisionLog(focus_samples=[100], radius=10)
    trace({"sample_local": 100, "decision": "refractory_rejection", "backsearch": True, "accepted": False, "energy": 0.4, "threshold": 1.0, "rr_recent_samples": 240.0, "previous_qrs_local": 10})
    trace({"sample_local": 100, "decision": "refractory_rejection", "backsearch": True, "accepted": False, "energy": 0.6, "threshold": 1.5, "rr_recent_samples": 250.0, "previous_qrs_local": 20})
    trace({"sample_local": 110, "decision": "accepted", "backsearch": False, "accepted": True, "energy": 2.0, "threshold": 1.2, "rr_recent_samples": 250.0, "previous_qrs_local": 20})

    assert len(trace.events) == 2
    rejected = trace.events[0]
    assert rejected["decision_ordinal"] == 0
    assert rejected["repeated_attempt_count"] == 2
    assert rejected["first_threshold"] == 1.0
    assert rejected["last_threshold"] == 1.5
    assert rejected["minimum_threshold"] == 1.0
    assert rejected["maximum_threshold"] == 1.5
    assert rejected["first_previous_qrs_local"] == 10
    assert rejected["last_previous_qrs_local"] == 20


def test_bounded_label_focused_trace_does_not_change_detector_inference():
    signal = _pulse_train(250, duration=12)
    baseline = study.run_xqrs(signal, 250, units="mV", learn=True, capture_decisions=False)
    focused = study.run_variant_span(signal, 250, units="mV", learn=True, focus_samples=[100, 600, 1200])

    assert focused.status == baseline.status
    np.testing.assert_array_equal(focused.fiducials, baseline.fiducials)
    assert focused.initial_state == baseline.initial_state
    assert focused.final_state == baseline.final_state


def test_native_fiducials_alone_produce_rr_and_localization_failure_keeps_detection():
    signal = np.sin(np.arange(1000, dtype=float) / 20)
    native = study._beats_summary(signal, np.asarray([100, 300, 500]), 250, include_native_rr=True)
    localized = study._beats_summary(signal, np.asarray([110, 310, 510]), 250, include_native_rr=False)
    assert native["rr_count"] == 2
    assert native["median_rr_ms"] == 800.0
    assert localized["rr_count"] == 0

    synthetic_detection = study.Detection(
        architecture="wfdb_xqrs_4_3_1_default",
        status="success",
        fiducials=np.asarray([2], dtype=np.int64),
    )
    row, _ = study._measurement_rows(
        "short-span",
        np.asarray([0.0, 1.0, 0.0]),
        250,
        synthetic_detection,
        variant="test",
        record="test",
        channel=0,
        start=50,
        end=53,
    )
    assert row["native_detection_count"] == 1
    assert row["native_detection_measurement_status"] == "complete"
    assert row["native_detection_retained_on_localization_failure"] is True
    assert row["localization_measurement_status"] == "unavailable"

    short_but_filterable = np.sin(np.arange(500, dtype=float) / 20)
    short_row, _ = study._measurement_rows(
        "two-second-span",
        short_but_filterable,
        250,
        synthetic_detection,
        variant="test",
        record="test",
        channel=0,
        start=0,
        end=len(short_but_filterable),
    )
    assert short_row["native_detection_count"] == 1
    assert short_row["frozen_current_comparison_status"] == "unavailable_insufficient_numerical_context"


def test_boundary_causal_trace_and_frozen_design_hashes_remain_sealed():
    summary = read(ROOT / "backend/research/results/priority2r/xqrs-integration/xqrs-boundary-refractory-summary.json")
    assert summary["cases"] == 81
    assert summary["mechanism_counts"] == {"B_initial_state_before_any_accepted_same_span_qrs": 81}
    assert summary["ablation_authorized"] is True
    plan = study.check_seal()
    assert plan["evaluator"]["sha256"] == hashlib.file_digest(
        (ROOT / plan["evaluator"]["path"]).open("rb"), "sha256"
    ).hexdigest()
    assert len(study._read_csv(ROOT / "docs/priority2r/cycle2/short-span-context-results.csv")) == 11880


def test_nstdb_matrix_expectation_counts_only_the_frozen_channel_interval_schedule():
    inventory = [row for row in read(ROOT / "docs/priority2/channel-inventory.json") if row["database"] == "nstdb"]
    intervals = read(ROOT / "docs/priority2/nstdb-intervals.json")

    assert len(inventory) == 24
    assert study._expected_nstdb_rows(inventory, intervals) == 336


def test_development_adapter_keeps_reference_labels_out_of_inference_and_quarantine_closed():
    assert not {"references", "symbols", "record_id", "annotations"}.intersection(inspect.signature(study.run_xqrs).parameters)
    with pytest.raises(ValueError, match="Validation quarantine"):
        read_known_record("private-validation", "100")
    assert study.read(ROOT / "docs/priority2r/xqrs-integration/xqrs-integration-plan-seal.json")["candidate_count_at_seal"] == 0


def test_protected_production_sources_match_the_cycle_start_freeze():
    freeze = study.read(ROOT / "docs/priority2r/xqrs-integration/start/xqrs-integration-start-freeze.json")
    for relative, expected in freeze["source_hashes"].items():
        if relative.startswith("installed_"):
            continue
        path = ROOT / relative
        assert hashlib.file_digest(path.open("rb"), "sha256").hexdigest() == expected
