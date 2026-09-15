"""Bounded Step-2 contracts; no full dataset run or detector/model changes."""

import inspect
import zipfile
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from app.processing.preprocessing import prepare_signal
from app.quality.inference import frozen_probabilities, research_model_state
from research import step2_noise_stress as step2
from research.butqdb_model import probabilities as qdb_probabilities
from research.challenge2017_data import aggregate_windows
from research.challenge2017_model import probability as challenge_probability


def zip_fixture(path, names):
    with zipfile.ZipFile(path, "w") as archive:
        for name in names:
            archive.writestr("dataset/" + name, "fixture")


def test_zip_detection_uses_contents_and_rejects_duplicates(tmp_path):
    mit = ["100.hea", "201.hea", "202.hea", "intro.htm"]
    noise = ["bw.hea", "ma.hea", "em.hea", "nstdbgen"]
    zip_fixture(tmp_path / "unrelated-a.zip", mit)
    zip_fixture(tmp_path / "unrelated-b.zip", noise)
    assert set(step2.discover_archives(tmp_path)) == {"mitdb", "nstdb"}
    zip_fixture(tmp_path / "duplicate.zip", mit)
    with pytest.raises(ValueError, match="Ambiguous"):
        step2.discover_archives(tmp_path)


def test_zip_missing_or_corrupt_rejected(tmp_path):
    with pytest.raises(ValueError, match="Both"):
        step2.discover_archives(tmp_path)
    (tmp_path / "bad.zip").write_text("not a zip")
    with pytest.raises(ValueError, match="Unreadable"):
        step2.discover_archives(tmp_path)


def test_fixed_segments_and_documented_fallback():
    assert step2.segment_ranges(650000, 360) == [
        (108000, 118800, False),
        (324000, 334800, False),
        (540000, 550800, False),
    ]
    assert step2.segment_ranges(90 * 100, 100) == [(6000, 9000, True), (3000, 6000, True), (0, 3000, True)]
    with pytest.raises(ValueError):
        step2.segment_ranges(8999, 100)


def test_noise_selection_deterministic_in_bounds_and_not_outcome_based():
    a = step2.noise_excerpt("100", 1, "ma", 650000, 10800)
    assert a == step2.noise_excerpt("100", 1, "ma", 650000, 10800)
    assert a != step2.noise_excerpt("101", 1, "ma", 650000, 10800)
    assert a["noise_end_sample"] - a["noise_start_sample"] == 10800
    assert 0 <= a["noise_start_sample"] < a["noise_end_sample"] <= 650000
    # The APIs accept no waveform/model result and cannot search for preferred outcomes.
    assert list(inspect.signature(step2.segment_ranges).parameters) == ["sample_count", "fs"]
    assert list(inspect.signature(step2.noise_excerpt).parameters) == [
        "record_id",
        "segment_index",
        "noise_type",
        "noise_length",
        "width",
    ]
    assert step2.NOISE_TYPES == {
        "bw": "baseline wander",
        "ma": "muscle/EMG artifact",
        "em": "electrode-motion artifact",
    }


@pytest.mark.parametrize("snr", step2.SNRS)
def test_snr_accuracy_units_and_baseline_preservation(snr):
    t = np.arange(10800) / 360
    x = 2.3 + 0.3 * np.sin(2 * np.pi * 1.1 * t) + 0.1 * np.cos(2 * np.pi * 12 * t)
    n = 37 + 123 * np.sin(2 * np.pi * 0.33 * t)
    saved_x, saved_n = x.copy(), n.copy()
    mixed, info = step2.mix_noise(x, n, snr)
    np.testing.assert_array_equal(x, saved_x)
    np.testing.assert_array_equal(n, saved_n)
    assert mixed.mean() == pytest.approx(x.mean(), abs=1e-14)
    measured = 10 * np.log10(np.var(x) / np.mean((mixed - x) ** 2))
    assert measured == pytest.approx(snr, abs=1e-10)
    assert info["output_units"] == "mV"
    # Arbitrary native noise calibration/DC cancels; physical ECG scale persists.
    scaled, _ = step2.mix_noise(x * 1000, 5 * n + 100, snr)
    np.testing.assert_allclose(scaled, mixed * 1000, rtol=1e-13, atol=1e-11)


def test_lead_and_physical_units_are_header_based():
    h = SimpleNamespace(
        n_sig=2, sig_name=["V5", "MLII"], adc_gain=[200, 200], units=["mV", "mV"], baseline=[1024, 1024]
    )
    assert step2.select_lead(h) == 1
    x = step2.physical_mv(np.array([[1024, 1224], [1024, 824]]), h, 1)
    np.testing.assert_array_equal(x, [1, -1])
    h.sig_name = ["V5", "V2"]
    assert step2.select_lead(h) == 0


def test_only_true_beat_annotations_and_rpeak_matching():
    symbols = ["+", "N", "V", "/", "f", "!", "[", "]", "|", "x", "Q", "~", '"']
    assert step2.beat_samples(range(100, 113), symbols, 100, 113).tolist() == [1, 2, 3, 4, 10]
    metrics = step2.beat_metrics([10, 100, 200, 400, 999], [10, 115, 116, 185, 700, 999], 100, 1000)
    assert (metrics["tp"], metrics["fp"], metrics["fn"]) == (2, 2, 1)
    assert metrics["sensitivity"] == pytest.approx(2 / 3)
    assert metrics["ppv"] == 0.5
    assert metrics["f1"] == pytest.approx(4 / 7)
    assert step2.beat_metrics([], [], 100, 1000)["f1"] is None


def test_subject_weighting_shared_subject_and_constant_trends():
    rows = []
    for subject, record, value in [("201_202", "201", 0), ("201_202", "202", 0), ("100", "100", 1)]:
        for segment in range(3):
            rows.append(
                {
                    "subject_id": subject,
                    "record_id": record,
                    "segment_id": f"{record}_{segment}",
                    "noise_type": "bw",
                    "snr_db": 24,
                    **dict.fromkeys(step2.METRICS, value),
                    "tp": 1,
                    "fp": 0,
                    "fn": 0,
                    **{f"qdb_p3_window_{i}": value for i in range(3)},
                }
            )
    subjects, conditions = step2.condition_summary(pd.DataFrame(rows))
    assert len(subjects) == 2
    assert conditions.iloc[0].challenge_warning == 0.5  # Not the naive 1/3 segment fraction.
    assert conditions.iloc[0].subjects == 2
    assert step2.rho([1, 2, 3], [1, 1, 1]) is None
    assert step2.rho([1, 2, 3], [3, 2, 1]) == -1


def test_actual_frozen_runtime_model_parity_and_existing_main_detector():
    fs = 360
    t = np.arange(30 * fs) / fs
    raw = np.sin(2 * np.pi * t) + 0.2 * np.sin(2 * np.pi * 12 * t)
    before = raw.copy()
    actual = step2.infer_segment(raw, fs, np.array([360, 720]))
    qdb, challenge = research_model_state("qdb"), research_model_state("challenge2017")
    assert challenge["decision_threshold"] == step2.THRESHOLD
    values = [
        {k: f["value"] if f["available"] else None for k, f in w["features"].items()}
        for w in actual["qdb_native_windows"]
    ]
    frame = pd.DataFrame(values)
    expected_qdb = qdb_probabilities(frame, qdb)
    np.testing.assert_allclose(frozen_probabilities(qdb, values), expected_qdb, atol=1e-14, rtol=0)
    for i, w in enumerate(actual["qdb_native_windows"]):
        np.testing.assert_allclose(
            list(w["qdb_class_probabilities"].values()), expected_qdb[i], atol=1e-14, rtol=0
        )
    # Only the mains feature differs between configurations, and it is not retained
    # by the frozen Challenge model. Other window SQIs are exactly shared.
    assert not any(n.startswith("powerline_ratio_") for n in challenge["feature_list"])
    expected_challenge = challenge_probability(pd.DataFrame([aggregate_windows(values)]), challenge)[0]
    assert actual["metrics"]["challenge_probability"] == pytest.approx(expected_challenge, abs=1e-14)
    prepared, _ = prepare_signal(raw, fs)
    stages, _ = filter_signal(prepared, fs, ProcessingConfig())
    peaks, _ = detect_r_peaks(stages["filtered"], fs)
    assert actual["rpeak"]["detected_full_segment"] == peaks.tolist()
    np.testing.assert_array_equal(raw, before)
