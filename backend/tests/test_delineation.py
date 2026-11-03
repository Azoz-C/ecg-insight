import sys
from types import SimpleNamespace

import numpy as np
import pytest

from app.models import Beat, DataValidity, EligibleSpan, ValidityInterval
from app.processing.delineation import delineate_region

FS = 250.0
N = 2100


def make_analysis(two_spans=True):
    if two_spans:
        intervals = [
            ValidityInterval(start=0, end=1000, state="observed", source_state="observed"),
            ValidityInterval(start=1000, end=1100, state="missing", source_state="missing"),
            ValidityInterval(start=1100, end=N, state="observed", source_state="observed"),
        ]
        spans = [
            EligibleSpan(id="lead-i:0", channel="lead-i", start=0, end=1000, start_time=0, end_time=4),
            EligibleSpan(id="lead-i:1100", channel="lead-i", start=1100, end=N, start_time=4.4, end_time=8.4),
        ]
        locations = [(300, "lead-i:0"), (500, "lead-i:0"), (1400, "lead-i:1100"), (1600, "lead-i:1100")]
    else:
        intervals = [ValidityInterval(start=0, end=N, state="observed", source_state="observed")]
        spans = [EligibleSpan(id="lead-i:0", channel="lead-i", start=0, end=N, start_time=0, end_time=N / FS)]
        locations = [(300, "lead-i:0"), (500, "lead-i:0"), (750, "lead-i:0"), (1000, "lead-i:0")]
    validity = DataValidity(channel="lead-i", samples=N, provenance="source", intervals=intervals)
    beats = [
        Beat(
            index=i + 1,
            sample=sample,
            timestamp=sample / FS,
            r_amplitude=1.0,
            channel="lead-i",
            span_id=span_id,
            flags=[],
        )
        for i, (sample, span_id) in enumerate(locations)
    ]
    analysis = SimpleNamespace(
        summary=SimpleNamespace(sampling_rate=FS, duration=N / FS, samples=N),
        data_validity=validity,
        qualified=SimpleNamespace(spans=spans, beats=beats),
        import_configuration=SimpleNamespace(sampling_rate_source="file_metadata"),
        revision="revision-1",
    )
    arrays = {
        "raw": np.zeros(N),
        "qualified_filtered": np.zeros(N),
        "qualified_baseline": np.zeros(N),
        "qualified_bandpass": np.zeros(N),
    }
    # The excluded interval is deliberately conspicuous; no DWT call may see it.
    if two_spans:
        arrays["qualified_filtered"][1000:1100] = np.nan
        arrays["qualified_baseline"][1000:1100] = np.nan
        arrays["qualified_bandpass"][1000:1100] = np.nan
    return analysis, arrays


def waves_for(rpeaks):
    return {
        "ECG_P_Onsets": [int(r - 70) for r in rpeaks],
        "ECG_P_Peaks": [int(r - 50) for r in rpeaks],
        "ECG_P_Offsets": [int(r - 30) for r in rpeaks],
        "ECG_R_Onsets": [int(r - 10) for r in rpeaks],
        "ECG_Q_Peaks": [int(r - 5) for r in rpeaks],
        "ECG_S_Peaks": [int(r + 5) for r in rpeaks],
        "ECG_R_Offsets": [int(r + 10) for r in rpeaks],
        "ECG_T_Onsets": [int(r + 20) for r in rpeaks],
        "ECG_T_Peaks": [int(r + 50) for r in rpeaks],
        "ECG_T_Offsets": [int(r + 80) for r in rpeaks],
    }


def fake_neurokit(monkeypatch, callback=None):
    calls = []

    def ecg_delineate(signal, rpeaks, sampling_rate, method, show, check):
        calls.append((np.asarray(signal).copy(), np.asarray(rpeaks).copy(), sampling_rate, method))
        result = waves_for(rpeaks)
        return None, callback(result) if callback else result

    monkeypatch.setitem(sys.modules, "neurokit2", SimpleNamespace(ecg_delineate=ecg_delineate))
    return calls


def test_delineation_uses_qualified_r_peaks_and_never_joins_excluded_spans(monkeypatch):
    analysis, arrays = make_analysis(two_spans=True)
    original_beats = [
        (b.index, b.sample, b.timestamp, b.previous_rr, b.next_rr) for b in analysis.qualified.beats
    ]
    original_signal = arrays["qualified_filtered"].copy()
    calls = fake_neurokit(monkeypatch)

    result = delineate_region("record-1", analysis, arrays, 0, N / FS)

    assert len(calls) == 2
    assert [len(signal) for signal, _, _, _ in calls] == [521, 521]
    assert [peaks.tolist() for _, peaks, _, _ in calls] == [[160, 360], [160, 360]]
    assert all(method == "dwt" and rate == FS for _, _, rate, method in calls)
    assert all(np.isfinite(signal).all() for signal, _, _, _ in calls)
    assert len(result["beats"]) == 4
    assert result["beats"][2]["sample_index"] == 1400
    assert result["beats"][2]["landmarks"]["p_onset"]["sample_index"] == 1330
    assert result["beats"][2]["landmarks"]["t_offset"]["time_s"] == pytest.approx(5.92)
    assert result["beats"][0]["measurements"]["pr_ms"]["value_ms"] == pytest.approx(240)
    assert result["beats"][0]["measurements"]["qrs_duration_ms"]["value_ms"] == pytest.approx(80)
    assert result["beats"][0]["measurements"]["qt_ms"]["value_ms"] == pytest.approx(360)
    assert result["beats"][0]["measurements"]["p_duration_ms"]["value_ms"] == pytest.approx(160)
    assert result["status"] == "partial"
    assert result["region_summary"]["pr_ms"]["median_ms"] is None
    assert "disjoint_segments_not_aggregated" in result["region_summary"]["pr_ms"]["status"]["reasons"]
    assert result["channel"] == "lead-i"
    assert result["sampling_rate_source"] == "file_metadata"
    assert [
        (b.index, b.sample, b.timestamp, b.previous_rr, b.next_rr) for b in analysis.qualified.beats
    ] == original_beats
    np.testing.assert_array_equal(arrays["qualified_filtered"], original_signal)


def test_selected_region_returns_only_in_region_beats_and_qualified_summary(monkeypatch):
    analysis, arrays = make_analysis(two_spans=True)
    fake_neurokit(monkeypatch)

    result = delineate_region("record-2", analysis, arrays, 0, 3.2)

    assert [beat["sample_index"] for beat in result["beats"]] == [300, 500]
    assert result["region"]["start_sample"] == 0
    assert result["region"]["end_sample"] == 801
    assert result["region_summary"]["pr_ms"]["median_ms"] == pytest.approx(240)
    assert result["region_summary"]["pr_ms"]["status"]["status"] == "complete"


def test_disjoint_region_is_not_summarized_from_only_one_segment(monkeypatch):
    analysis, arrays = make_analysis(two_spans=True)
    analysis.qualified.beats = analysis.qualified.beats[:2]
    fake_neurokit(monkeypatch)

    result = delineate_region("record-disjoint-empty-tail", analysis, arrays, 0, 8.0)

    summary = result["region_summary"]["pr_ms"]
    assert summary["median_ms"] is None
    assert summary["qualified_beats"] == 0
    assert "disjoint_segments_not_aggregated" in summary["status"]["reasons"]
    assert "region_contains_disjoint_observed_spans" in result["reasons"]


def test_region_dwt_uses_only_region_beats_and_nearest_same_span_context(monkeypatch):
    analysis, arrays = make_analysis(two_spans=False)
    calls = fake_neurokit(monkeypatch)

    result = delineate_region("record-windowed", analysis, arrays, 1.99, 2.01)

    assert [beat["sample_index"] for beat in result["beats"]] == [500]
    assert len(calls) == 1
    signal, rpeaks, _, method = calls[0]
    assert method == "dwt"
    assert rpeaks.tolist() == [180, 380, 630]
    assert len(signal) == 811


def test_missing_landmark_is_unavailable_and_does_not_shift_beat_alignment(monkeypatch):
    analysis, arrays = make_analysis(two_spans=False)

    def remove_first_p_onset(waves):
        waves["ECG_P_Onsets"][0] = np.nan
        return waves

    fake_neurokit(monkeypatch, remove_first_p_onset)
    result = delineate_region("record-3", analysis, arrays, 0, 8.0)

    first, second = result["beats"][:2]
    assert first["sample_index"] == 300
    assert second["sample_index"] == 500
    assert first["landmarks"]["p_onset"]["status"] == "unavailable"
    assert first["measurements"]["pr_ms"]["value_ms"] is None
    assert first["measurements"]["pr_ms"]["reasons"] == ["delineator_missing_landmark"]
    assert second["measurements"]["pr_ms"]["value_ms"] == pytest.approx(240)
    assert result["region_summary"]["pr_ms"]["status"]["status"] == "partial"


def test_unaligned_library_output_fails_closed_instead_of_shifting_points(monkeypatch):
    analysis, arrays = make_analysis(two_spans=False)

    def shorten_p_output(waves):
        waves["ECG_P_Peaks"] = waves["ECG_P_Peaks"][1:]
        return waves

    fake_neurokit(monkeypatch, shorten_p_output)
    result = delineate_region("record-4", analysis, arrays, 0, 8.0)

    for beat in result["beats"]:
        point = beat["landmarks"]["p_peak"]
        assert point["status"] == "unavailable"
        assert point["reason"] == "delineator_output_not_aligned_to_r_peaks"
    assert [beat["sample_index"] for beat in result["beats"]] == [300, 500, 750, 1000]


def test_order_rejection_explains_p_offset_qrs_overlap_in_landmark_and_interval(monkeypatch):
    analysis, arrays = make_analysis(two_spans=False)

    def ecg_delineate(signal, rpeaks, sampling_rate, method, show, check):
        result = waves_for(rpeaks)
        result["ECG_P_Offsets"] = [int(r - 5) for r in rpeaks]
        return None, result

    monkeypatch.setitem(sys.modules, "neurokit2", SimpleNamespace(ecg_delineate=ecg_delineate))
    result = delineate_region("record-p-qrs-order", analysis, arrays, 0, 8.0)

    beat = result["beats"][0]
    assert beat["landmarks"]["p_onset"]["reason"] == "p_offset_after_qrs_onset"
    assert beat["measurements"]["pr_ms"]["value_ms"] is None
    assert beat["measurements"]["pr_ms"]["reasons"] == ["p_offset_after_qrs_onset"]


def test_offline_method_comparison_is_explicit_and_separately_cached(monkeypatch):
    import app.processing.delineation as module

    analysis, arrays = make_analysis(two_spans=False)
    calls = []
    cwt_inputs = []

    def ecg_delineate(signal, rpeaks, sampling_rate, method, show, check):
        calls.append((np.asarray(signal).copy(), np.asarray(rpeaks).copy(), sampling_rate, method))
        return None, waves_for(rpeaks)

    def cwt_onsets(signal, rpeaks, sampling_rate):
        cwt_inputs.append((np.asarray(signal).copy(), np.asarray(rpeaks).copy(), sampling_rate))
        return [int(r - 12) for r in rpeaks]

    monkeypatch.setitem(sys.modules, "neurokit2", SimpleNamespace(ecg_delineate=ecg_delineate))
    monkeypatch.setattr(module, "_cwt_r_onsets", cwt_onsets)

    dwt = delineate_region("record-method-comparison", analysis, arrays, 0, 8.0)
    hybrid = delineate_region("record-method-comparison", analysis, arrays, 0, 8.0, method="dwt_cwt_onset")

    assert [call[3] for call in calls] == ["dwt", "dwt"]
    assert len(cwt_inputs) == 1
    assert dwt["method"].endswith("method='dwt')")
    assert "CWT QRS-onset refinement" in hybrid["method"]
    assert hybrid["beats"][0]["landmarks"]["qrs_onset"]["sample_index"] == 288


@pytest.mark.parametrize(
    ("cwt_offset", "expected_offset"),
    [(8, 10), (7, 7)],  # 8 ms preserves DWT; 12 ms divergence selects CWT at 250 Hz.
)
def test_agreement_guard_preserves_close_dwt_and_selects_divergent_cwt(
    monkeypatch, cwt_offset, expected_offset
):
    import app.processing.delineation as module

    analysis, arrays = make_analysis(two_spans=False)
    calls = fake_neurokit(monkeypatch)
    monkeypatch.setattr(
        module,
        "_cwt_r_onsets",
        lambda signal, rpeaks, fs: [int(r - cwt_offset) for r in rpeaks],
    )

    result = delineate_region(
        f"record-cwt-agreement-{cwt_offset}",
        analysis,
        arrays,
        0,
        8.0,
        method="dwt_cwt_agreement",
    )

    point = result["beats"][1]["landmarks"]["qrs_onset"]
    assert point["sample_index"] == 500 - expected_offset
    assert point["status"] == "complete"
    assert [call[3] for call in calls] == ["dwt"]


def test_agreement_guard_uses_valid_cwt_when_dwt_is_missing(monkeypatch):
    import app.processing.delineation as module

    analysis, arrays = make_analysis(two_spans=False)

    def remove_first_onset(waves):
        waves["ECG_R_Onsets"][1] = np.nan
        return waves

    fake_neurokit(monkeypatch, remove_first_onset)
    monkeypatch.setattr(
        module,
        "_cwt_r_onsets",
        lambda signal, rpeaks, fs: [int(r - 7) for r in rpeaks],
    )

    result = delineate_region(
        "record-cwt-recovers-missing-dwt", analysis, arrays, 0, 8.0, method="dwt_cwt_agreement"
    )

    point = result["beats"][1]["landmarks"]["qrs_onset"]
    assert point["sample_index"] == 500 - 7
    assert point["status"] == "complete"


def test_agreement_guard_falls_back_to_dwt_when_refinement_fails(monkeypatch):
    import app.processing.delineation as module

    analysis, arrays = make_analysis(two_spans=False)
    fake_neurokit(monkeypatch)

    def failed_refinement(signal, rpeaks, fs):
        raise RuntimeError("test-only CWT failure")

    monkeypatch.setattr(module, "_cwt_r_onsets", failed_refinement)
    result = delineate_region(
        "record-cwt-failure-fallback", analysis, arrays, 0, 8.0, method="dwt_cwt_agreement"
    )

    assert result["beats"][1]["landmarks"]["qrs_onset"]["sample_index"] == 490
    assert result["beats"][1]["measurements"]["qrs_duration_ms"]["status"] == "complete"


def test_prominence_candidates_are_selected_by_frozen_agreement_limits(monkeypatch):
    analysis, arrays = make_analysis(two_spans=False)
    calls = []

    def ecg_delineate(signal, rpeaks, sampling_rate, method, show, check):
        calls.append(method)
        result = waves_for(rpeaks)
        if method == "prominence":
            result["ECG_P_Onsets"] = [int(r - 80) for r in rpeaks]
            result["ECG_P_Offsets"] = [int(r - 32) for r in rpeaks]
            result["ECG_R_Onsets"] = [int(r - 20) for r in rpeaks]
            result["ECG_R_Offsets"] = [int(r + 40) for r in rpeaks]
            result["ECG_T_Offsets"] = [int(r + 100) for r in rpeaks]
        return None, result

    monkeypatch.setitem(sys.modules, "neurokit2", SimpleNamespace(ecg_delineate=ecg_delineate))
    result = delineate_region(
        "record-prominence-agreement", analysis, arrays, 0, 8.0, method="dwt_prominence_guarded"
    )

    beat = result["beats"][1]
    # P onset is fallback-only, while divergent P offset/QRS/T points use the
    # frozen development agreement limits when the candidates remain ordered.
    assert beat["landmarks"]["p_onset"]["sample_index"] == 430
    assert beat["landmarks"]["p_offset"]["sample_index"] == 468
    assert beat["landmarks"]["qrs_onset"]["sample_index"] == 480
    assert beat["landmarks"]["qrs_offset"]["sample_index"] == 510
    assert beat["landmarks"]["t_offset"]["sample_index"] == 600
    assert calls == ["dwt", "prominence"]


def test_prominence_failure_keeps_dwt_results(monkeypatch):
    analysis, arrays = make_analysis(two_spans=False)
    calls = []

    def ecg_delineate(signal, rpeaks, sampling_rate, method, show, check):
        calls.append(method)
        if method == "prominence":
            raise RuntimeError("test-only prominence failure")
        return None, waves_for(rpeaks)

    monkeypatch.setitem(sys.modules, "neurokit2", SimpleNamespace(ecg_delineate=ecg_delineate))
    result = delineate_region(
        "record-prominence-failure", analysis, arrays, 0, 8.0, method="dwt_prominence_guarded"
    )

    assert result["beats"][1]["landmarks"]["qrs_onset"]["sample_index"] == 490
    assert result["beats"][1]["measurements"]["pr_ms"]["status"] == "complete"
    assert calls == ["dwt", "prominence"]


def test_unsupported_offline_delineation_method_is_rejected():
    analysis, arrays = make_analysis(two_spans=False)

    with pytest.raises(ValueError, match="must be 'dwt', 'cwt', 'prominence'"):
        delineate_region("record-unsupported-method", analysis, arrays, 0, 8.0, method="peak")


def test_span_edge_context_is_unavailable_and_reasoned(monkeypatch):
    analysis, arrays = make_analysis(two_spans=False)
    analysis.qualified.beats = [
        Beat(
            index=i + 1,
            sample=sample,
            timestamp=sample / FS,
            r_amplitude=1,
            channel="lead-i",
            span_id="lead-i:0",
        )
        for i, sample in enumerate((100, 350, 600, 850))
    ]
    analysis.qualified.spans = [
        EligibleSpan(id="lead-i:0", channel="lead-i", start=0, end=N, start_time=0, end_time=N / FS)
    ]
    fake_neurokit(monkeypatch)

    result = delineate_region("record-5", analysis, arrays, 0, 8.0)

    assert result["beats"][0]["landmarks"]["p_onset"]["status"] == "unavailable"
    assert (
        result["beats"][0]["landmarks"]["p_onset"]["reason"]
        == "insufficient_observed_context_at_span_boundary"
    )
    assert result["beats"][1]["measurements"]["pr_ms"]["status"] == "complete"


def test_legacy_unknown_validity_returns_unavailable_instead_of_using_original_peaks(monkeypatch):
    analysis, arrays = make_analysis(two_spans=False)
    analysis.data_validity = None
    calls = fake_neurokit(monkeypatch)

    result = delineate_region("legacy-record", analysis, arrays, 0, 8.0)

    assert result["status"] == "unavailable"
    assert result["beats"] == []
    assert "validity_provenance_unavailable" in result["reasons"]
    assert calls == []


def test_bad_region_is_rejected():
    analysis, arrays = make_analysis(two_spans=False)
    with pytest.raises(ValueError, match="must lie within"):
        delineate_region("record-6", analysis, arrays, 5, 4)


@pytest.mark.parametrize(
    ("sampling_rate", "method"),
    [
        (250, "dwt"),
        (500, "dwt"),
        (250, "dwt_cwt_onset"),
        (500, "dwt_cwt_onset"),
        (250, "dwt_cwt_agreement"),
        (500, "dwt_cwt_agreement"),
        (250, "dwt_prominence_guarded"),
        (500, "dwt_prominence_guarded"),
    ],
)
def test_neurokit_detects_known_synthetic_pqrst_peaks(sampling_rate, method):
    import neurokit2 as nk

    sample_count = sampling_rate * 12
    samples = np.arange(sample_count)
    rpeaks = np.asarray([2, 4, 6, 8, 10]) * sampling_rate
    waveform = np.zeros(sample_count, dtype=float)

    def gaussian(center, amplitude, width):
        return amplitude * np.exp(-0.5 * ((samples - center) / width) ** 2)

    for rpeak in rpeaks:
        waveform += gaussian(rpeak - round(0.4 * sampling_rate), 0.15, round(0.04 * sampling_rate))
        waveform += gaussian(rpeak - round(0.024 * sampling_rate), -0.15, round(0.008 * sampling_rate))
        waveform += gaussian(rpeak, 1.0, 2)  # Existing R input
        waveform += gaussian(rpeak + round(0.028 * sampling_rate), -0.25, round(0.008 * sampling_rate))
        waveform += gaussian(rpeak + round(0.3 * sampling_rate), 0.3, round(0.088 * sampling_rate))

    analysis, arrays = make_analysis(two_spans=False)
    analysis.summary.samples = sample_count
    analysis.summary.sampling_rate = sampling_rate
    analysis.summary.duration = (sample_count - 1) / sampling_rate
    analysis.data_validity = DataValidity(
        channel="lead-i",
        samples=sample_count,
        provenance="source",
        intervals=[ValidityInterval(start=0, end=sample_count, state="observed", source_state="observed")],
    )
    analysis.qualified.spans = [
        EligibleSpan(
            id="lead-i:0",
            channel="lead-i",
            start=0,
            end=sample_count,
            start_time=0,
            end_time=sample_count / sampling_rate,
        )
    ]
    analysis.qualified.beats = [
        Beat(
            index=i + 1,
            sample=int(sample),
            timestamp=float(sample / sampling_rate),
            r_amplitude=1.0,
            channel="lead-i",
            span_id="lead-i:0",
        )
        for i, sample in enumerate(rpeaks)
    ]
    arrays = {
        "raw": waveform.copy(),
        "qualified_filtered": waveform.copy(),
        "qualified_baseline": waveform.copy(),
        "qualified_bandpass": waveform.copy(),
    }

    result = delineate_region(
        f"synthetic-real-{method}-{sampling_rate}",
        analysis,
        arrays,
        0,
        analysis.summary.duration,
        method=method,
    )
    beat = result["beats"][2]
    center = int(rpeaks[2])

    assert result["method_version"] == nk.__version__
    assert beat["landmarks"]["r_peak"]["sample_index"] == center
    qrs_onset = beat["landmarks"]["qrs_onset"]
    assert qrs_onset["status"] == "complete"
    assert qrs_onset["time_s"] == pytest.approx(qrs_onset["sample_index"] / sampling_rate)
    assert beat["landmarks"]["p_peak"]["sample_index"] == center - round(0.4 * sampling_rate)
    assert beat["landmarks"]["q_peak"]["sample_index"] == center - round(0.024 * sampling_rate)
    assert beat["landmarks"]["s_peak"]["sample_index"] == center + round(0.028 * sampling_rate)
    assert beat["landmarks"]["t_peak"]["sample_index"] == center + round(0.3 * sampling_rate)
    assert beat["measurements"]["pr_ms"]["value_ms"] is not None
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is not None
    assert beat["measurements"]["qt_ms"]["value_ms"] is not None
    assert beat["measurements"]["p_duration_ms"]["value_ms"] is not None


@pytest.mark.parametrize("sampling_rate", [250, 500])
def test_boundary_only_cwt_matches_pinned_public_cwt_qrs_onsets(sampling_rate):
    import neurokit2 as nk

    from app.processing.delineation import _cwt_r_onsets

    sample_count = sampling_rate * 12
    samples = np.arange(sample_count)
    rpeaks = np.asarray([2, 4, 6, 8, 10]) * sampling_rate
    waveform = np.zeros(sample_count, dtype=float)

    def gaussian(center, amplitude, width):
        return amplitude * np.exp(-0.5 * ((samples - center) / width) ** 2)

    for rpeak in rpeaks:
        waveform += gaussian(rpeak - 0.4 * sampling_rate, 0.15, 0.04 * sampling_rate)
        waveform += gaussian(rpeak - 0.024 * sampling_rate, -0.15, 0.008 * sampling_rate)
        waveform += gaussian(rpeak, 1.0, 2)
        waveform += gaussian(rpeak + 0.028 * sampling_rate, -0.25, 0.008 * sampling_rate)
        waveform += gaussian(rpeak + 0.3 * sampling_rate, 0.3, 0.088 * sampling_rate)

    _, public_waves = nk.ecg_delineate(
        waveform, rpeaks=rpeaks, sampling_rate=sampling_rate, method="cwt", show=False, check=False
    )
    public = np.asarray(public_waves["ECG_R_Onsets"], dtype=float)
    direct = np.asarray(_cwt_r_onsets(waveform, rpeaks, sampling_rate), dtype=float)

    assert len(public) == len(direct) == len(rpeaks)
    np.testing.assert_array_equal(direct, public)
