import numpy as np
import pytest

from app.models import ProcessingConfig, Region
from app.processing.features import rhythm_metrics
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from app.processing.pipeline import analyze, analyze_segment
from app.processing.preprocessing import parse_table, prepare_signal, sampling_rate
from app.processing.quality import quality_metrics
from app.sources import SyntheticSource


def tone_amplitude(values, hz, fs):
    t = np.arange(len(values)) / fs
    return abs(np.mean(values * np.exp(-2j * np.pi * hz * t))) * 2


def test_sampling_rate_detects_500_hz():
    fs, jitter = sampling_rate(np.arange(5000) / 500)
    assert fs == pytest.approx(500, rel=1e-8)
    assert jitter < 1e-8


@pytest.mark.parametrize("time", [[0, 0.1, 0.1, 0.2], [0, 0.2, 0.1], [0, np.nan, 1]])
def test_invalid_timestamps(time):
    with pytest.raises(ValueError):
        sampling_rate(np.asarray(time))


def test_bandpass_attenuates_out_of_band_and_preserves_phase():
    fs = 250
    t = np.arange(30 * fs) / fs
    raw = np.sin(2 * np.pi * 0.1 * t) + np.sin(2 * np.pi * 10 * t) + np.sin(2 * np.pi * 80 * t)
    stages, _ = filter_signal(raw, fs, ProcessingConfig(baseline_removal=False))
    output = stages["filtered"][5 * fs : -5 * fs]
    assert tone_amplitude(output, 10, fs) == pytest.approx(1, abs=0.03)
    assert tone_amplitude(output, 0.1, fs) < 0.04
    assert tone_amplitude(output, 80, fs) < 0.02
    reference = np.sin(2 * np.pi * 10 * t)[5 * fs : -5 * fs]
    assert np.corrcoef(reference, output)[0, 1] > 0.99
    assert np.array_equal(
        raw, np.sin(2 * np.pi * 0.1 * t) + np.sin(2 * np.pi * 10 * t) + np.sin(2 * np.pi * 80 * t)
    )


@pytest.mark.parametrize("mains", [50, 60])
def test_notch_rejects_mains_preserves_qrs_band(mains):
    fs = 250
    t = np.arange(20 * fs) / fs
    raw = np.sin(2 * np.pi * mains * t) + np.sin(2 * np.pi * 10 * t)
    output, _ = filter_signal(
        raw,
        fs,
        ProcessingConfig(
            bandpass_enabled=False, baseline_removal=False, notch_enabled=True, notch_frequency=mains
        ),
    )
    values = output["filtered"][3 * fs : -3 * fs]
    assert tone_amplitude(values, mains, fs) < 0.02
    assert tone_amplitude(values, 10, fs) > 0.97


def test_filter_bypass_and_baseline_toggle():
    raw, fs = SyntheticSource(duration=10).read()
    stages, _ = filter_signal(raw, fs, ProcessingConfig(bandpass_enabled=False, baseline_removal=False))
    np.testing.assert_array_equal(stages["filtered"], raw)
    assert not np.shares_memory(stages["filtered"], raw)
    on, _ = filter_signal(raw, fs, ProcessingConfig(bandpass_enabled=False, baseline_removal=True))
    assert not np.array_equal(on["filtered"], raw)


@pytest.mark.parametrize(
    "fs, config", [(80, ProcessingConfig()), (100, ProcessingConfig(notch_enabled=True))]
)
def test_nyquist_validation(fs, config):
    with pytest.raises(ValueError, match="Nyquist"):
        filter_signal(np.ones(1000), fs, config)


@pytest.mark.parametrize("bpm", [45, 60, 72, 120, 180])
@pytest.mark.parametrize("polarity", [1, -1])
def test_peak_detection_known_rates_and_polarities(bpm, polarity):
    raw, fs = SyntheticSource(duration=30, bpm=bpm, demo=False, seed=17).read()
    result, _ = analyze(raw * polarity, fs, ProcessingConfig(), True)
    assert result.summary.mean_hr == pytest.approx(bpm, abs=1)
    expected_times = np.arange(0.7, 29.5, 60 / bpm)
    detected_times = np.asarray([b.timestamp for b in result.beats])
    nearest = [np.min(np.abs(detected_times - t)) for t in expected_times if t < 29.45]
    assert max(nearest) < 0.03
    assert abs(len(detected_times) - len(expected_times)) <= 1


def test_rr_statistics_reject_impossible_and_do_not_bridge_gaps():
    times = np.cumsum([0, 1, 1.1, 0.1, 1.2, 1.3])
    metrics = rhythm_metrics(times)
    assert metrics.excluded_intervals == 1
    assert metrics.mean_hr == pytest.approx(np.mean(60 / np.array([1, 1.1, 1.2, 1.3])))
    assert metrics.rmssd == pytest.approx(100)
    assert metrics.sdnn is None
    assert metrics.instantaneous_hr[2] is None


def test_segment_excludes_boundary_crossing_intervals():
    raw, fs = SyntheticSource(duration=20, bpm=60, demo=False).read()
    analysis, arrays = analyze(raw, fs, ProcessingConfig(), True)
    segment = analyze_segment(analysis, arrays, Region(start=4.9, end=8.9), "mV")
    assert segment.beats == 4
    assert len(segment.rhythm.rr_ms) == 3
    assert all(4.9 <= t <= 8.9 for t in segment.r_peaks)
    assert segment.rhythm.mean_hr == pytest.approx(60, abs=0.5)
    single = analyze_segment(analysis, arrays, Region(start=5.4, end=5.9), "mV")
    assert single.rhythm.mean_hr is None
    assert single.beats == 1


def test_quality_flat_noise_clipping_and_uncalibrated_units():
    fs = 250
    raw, _ = SyntheticSource(duration=20, demo=False).read()
    clean = quality_metrics(raw, fs, True)
    noise = quality_metrics(raw + np.random.default_rng(1).normal(0, 0.6, len(raw)), fs, True)
    clipped = quality_metrics(np.clip(raw, -0.1, 0.1), fs, True)
    flat = quality_metrics(np.zeros(3000), fs, True)
    assert clean.score is None and noise.score is None
    assert clipped.features["clipping_fraction"].value >= clean.features["clipping_fraction"].value
    assert flat.score is None
    assert flat.features["flat_fraction"].value == 1
    assert quality_metrics(raw, fs, False).extreme_amplitude_fraction is None
    peaks, _ = detect_r_peaks(np.zeros(3000), fs)
    assert len(peaks) == 0


def test_interpolation_preserves_original_and_rejects_long_gaps():
    raw = np.sin(np.arange(2000) / 250)
    raw[400:404] = np.nan
    before = raw.copy()
    prepared, warnings = prepare_signal(raw, 250)
    assert np.isfinite(prepared).all()
    np.testing.assert_equal(raw, before)
    assert warnings
    raw[500:530] = np.nan
    with pytest.raises(ValueError, match="100 ms"):
        prepare_signal(raw, 250)


@pytest.mark.parametrize("data", [b"", b"hello\nworld", b"a,b\n1,2,3\n4,5", b"\x00\x01", b"\xff\xff"])
def test_invalid_file_handling(data):
    with pytest.raises(ValueError):
        parse_table(data)


@pytest.mark.parametrize(
    "data,columns",
    [
        (b"0,1\n1,2\n2,3", 2),
        (b"ecg\n.1\n.2\n.3", 1),
        (b"time\tecg\n0\t1\n1\t2", 2),
        (b"time ecg\n0 1\n1 2", 2),
    ],
)
def test_table_formats(data, columns):
    assert len(parse_table(data).columns) == columns
