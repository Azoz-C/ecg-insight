"""Frozen runtime integration contracts; no fitting or dataset extraction."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.ai.context import quality_context
from app.models import Quality, QualityConfig, QualityFeature
from app.quality import features, inference
from app.quality import research_runtime as runtime
from research.butqdb_model import probabilities as original_qdb_probabilities
from research.challenge2017_data import aggregate_windows, window_ranges
from research.challenge2017_model import probability as original_noise_probability

THRESHOLD = 0.09927344557931661


@pytest.fixture
def cheap_sqi(monkeypatch):
    values = {k: QualityFeature(value=0.25, available=True, method="Fixture") for k in features.FEATURE_NAMES}
    monkeypatch.setattr(features, "extract_features", lambda *args: values)
    return values


def controlled_predictions(monkeypatch, native_class, noise_probabilities):
    probabilities = iter(noise_probabilities)

    def predict(model, rows):
        if model["classes"] == [1, 2, 3]:
            p = np.full((len(rows), 3), 0.1)
            p[:, native_class - 1] = 0.8
            return p
        return np.array([next(probabilities)])

    monkeypatch.setattr(runtime, "frozen_probabilities", predict)


def run(seconds, values, fs=100):
    return runtime.attach_research_quality(Quality(features=values), np.sin(np.arange(round(seconds * fs)) / fs * 7), fs)


@pytest.mark.parametrize(
    "native,flag,status",
    [
        (1, False, "no_additional_warning"),
        (2, True, "requires_review"),
        (3, False, "poor_quality"),
        (3, True, "poor_quality"),
        (1, True, "requires_review"),
        (2, False, "no_additional_warning"),
    ],
)
def test_staged_class_is_never_overridden(monkeypatch, cheap_sqi, native, flag, status):
    controlled_predictions(monkeypatch, native, [0.7 if flag else 0.01])
    q = run(10, cheap_sqi)
    assert q.qdb_quality_class == native
    assert q.qdb_class_probabilities[f"class_{native}"] == 0.8
    assert q.challenge2017_noise_flag is flag
    assert q.combined_review_status == status
    assert q.qdb_windows[0].combined_review_status == status
    assert q.score is None and q.quality_probability is None


@pytest.mark.parametrize("probability,flag", [(np.nextafter(THRESHOLD, 0), False), (THRESHOLD, True)])
def test_exact_frozen_threshold(monkeypatch, cheap_sqi, probability, flag):
    assert inference.research_model_state("challenge2017")["decision_threshold"] == THRESHOLD
    controlled_predictions(monkeypatch, 2, [probability])
    q = run(10, cheap_sqi)
    assert q.challenge2017_noise_threshold == THRESHOLD
    assert q.challenge2017_noise_flag is flag


@pytest.mark.parametrize(
    "name,original",
    [
        ("qdb", original_qdb_probabilities),
        ("challenge2017", original_noise_probability),
    ],
)
def test_frozen_inference_matches_original_helpers(name, original):
    model = inference.research_model_state(name)
    # Model-median fixtures exercise frozen math without reading any dataset.
    frame = pd.DataFrame([model["imputation_medians"]] * 3, columns=model["feature_list"])
    frame.loc[0, model["feature_list"][0]] = np.nan
    frame.loc[1, model["feature_list"][-1]] = np.inf
    actual = inference.frozen_probabilities(model, frame.to_dict("records"))
    np.testing.assert_allclose(actual, original(frame, model), rtol=0, atol=1e-14)


@pytest.mark.parametrize(
    "missing,corrupt", [("challenge2017", False), ("challenge2017", True), ("qdb", False)]
)
def test_artifact_failure_preserves_other_output(monkeypatch, tmp_path, cheap_sqi, caplog, missing, corrupt):
    source = inference.RESEARCH_MODEL_DIR
    for name, (version, _) in inference.RESEARCH_MODELS.items():
        target = tmp_path / f"{version}.json"
        if name != missing:
            target.write_bytes((source / target.name).read_bytes())
        elif corrupt:
            target.write_text('{"invalid": true}', encoding="utf-8")
    monkeypatch.setattr(inference, "RESEARCH_MODEL_DIR", tmp_path)
    q = run(30, cheap_sqi)
    if missing == "challenge2017":
        assert all(w.qdb_quality_class in (1, 2, 3) for w in q.qdb_windows)
        assert q.challenge2017_noise_probability is None
        assert q.challenge2017_noise_flag is None
        assert q.severe_noise_status == "unavailable"
    else:
        assert all(w.qdb_quality_class is None and w.qdb_class_probabilities is None for w in q.qdb_windows)
        assert q.qdb_status == "unavailable"
        assert q.challenge2017_noise_probability is not None
    assert "missing, corrupt or incompatible" in caplog.text
    assert str(tmp_path) not in json.dumps(q.model_metadata)


def test_secondary_runtime_failure_preserves_primary(monkeypatch, cheap_sqi, caplog):
    original = runtime.frozen_probabilities

    def fail_secondary(model, rows):
        if model["classes"] == [0, 1]:
            raise RuntimeError("Synthetic inference failure")
        return original(model, rows)

    monkeypatch.setattr(runtime, "frozen_probabilities", fail_secondary)
    q = run(30, cheap_sqi)
    assert all(w.qdb_quality_class is not None for w in q.qdb_windows)
    assert q.challenge2017_noise_probability is None
    assert q.challenge2017_noise_flag is None
    assert "Secondary severe-noise region inference unavailable" in caplog.text


def test_long_recording_has_contextual_regions_not_average(monkeypatch, cheap_sqi):
    controlled_predictions(monkeypatch, 2, [0.01, 0.7, 0.2])
    q = run(65, cheap_sqi)
    assert [(r.start, r.end) for r in q.severe_noise_regions] == [(0, 30), (30, 60), (60, 65)]
    assert [r.probability for r in q.severe_noise_regions] == [0.01, 0.7, 0.2]
    assert q.severe_noise_analyzed_regions == 3 and q.severe_noise_flagged_regions == 2
    assert q.severe_noise_flagged_fraction == pytest.approx(2 / 3)
    assert q.challenge2017_noise_probability is None and q.qdb_quality_class is None
    assert q.qdb_status == "per_window" and q.severe_noise_limited_regions == 1
    assert [w.challenge2017_noise_flag for w in q.qdb_windows] == [False] * 3 + [True] * 4
    context = quality_context(q, origin=12)
    assert context["qdb_window_results"][3]["qdb_quality_class"] == 2
    assert context["qdb_window_results"][3]["challenge2017_noise_probability"] == 0.7
    assert context["qdb_window_results"][3]["region_start"] == 42
    assert context["severe_noise_regions"][0]["start"] == 42
    assert context["challenge2017_noise_threshold"] == THRESHOLD
    assert "NEVER changes" in context["limitations"]


@pytest.mark.parametrize("seconds,available", [(10, True), (4, False)])
def test_short_recordings_are_limited(monkeypatch, cheap_sqi, seconds, available):
    controlled_predictions(monkeypatch, 1, [0.01])
    q = run(seconds, cheap_sqi)
    region = q.severe_noise_regions[0]
    assert region.status == ("limited_duration" if available else "unavailable")
    assert q.severe_noise_status == region.status
    assert runtime.SHORT_NOTE in region.note
    assert (region.probability is not None) is available
    assert (q.qdb_quality_class == 1) is available
    if not available:
        assert region.flagged is None and q.qdb_class_probabilities is None


@pytest.mark.parametrize("seconds", [10, 30])
def test_primary_runtime_failure_preserves_secondary(monkeypatch, cheap_sqi, seconds):
    def fail_primary(model, rows):
        if model["classes"] == [1, 2, 3]:
            raise RuntimeError("Primary inference failure")
        return np.array([0.7])

    monkeypatch.setattr(runtime, "frozen_probabilities", fail_primary)
    q = run(seconds, cheap_sqi)
    assert q.qdb_quality is None and q.qdb_quality_class is None
    assert q.qdb_class_probabilities is None and q.qdb_status == "unavailable"
    assert all(w.qdb_quality is None and w.review_status == "unavailable" for w in q.qdb_windows)
    assert q.severe_noise["probability"] == 0.7 and q.severe_noise["flagged"] is True
    assert q.review_status == "unavailable"


def test_failed_short_secondary_is_unavailable_not_limited(monkeypatch, cheap_sqi):
    def fail_secondary(model, rows):
        if model["classes"] == [0, 1]:
            raise RuntimeError("Secondary inference failure")
        return np.array([[0.1, 0.8, 0.1]])

    monkeypatch.setattr(runtime, "frozen_probabilities", fail_secondary)
    q = run(10, cheap_sqi)
    assert q.qdb_quality["class"] == 2
    assert q.severe_noise["status"] == "unavailable"
    assert q.severe_noise["probability"] is None and q.severe_noise["flagged"] is None
    assert q.severe_noise_regions[0].status == "unavailable"


def test_explicit_outputs_and_context_round_trip(monkeypatch, cheap_sqi):
    controlled_predictions(monkeypatch, 2, [0.7])
    q = Quality.model_validate_json(run(10, cheap_sqi).model_dump_json())
    assert q.qdb_quality == {"class": 2, "probabilities": {"class_1": 0.1, "class_2": 0.8, "class_3": 0.1}}
    assert q.review_status == "requires_review"
    assert q.severe_noise == {
        "probability": 0.7, "threshold": THRESHOLD, "flagged": True,
        "model": "challenge2017-noise-sqi-v1", "status": "limited_duration",
        "regions_analyzed": 1, "regions_flagged": 1,
    }
    context = quality_context(q, origin=42)
    for value in [context, context["qdb_window_results"][0]]:
        assert value["qdb_quality_class"] == 2
        assert value["qdb_class_probabilities"] == q.qdb_class_probabilities
        assert value["challenge2017_noise_probability"] == 0.7
        assert value["challenge2017_noise_threshold"] == THRESHOLD and value["challenge2017_noise_flag"] is True
        assert value["combined_review_status"] == "requires_review"
        assert (value["region_start"], value["region_end"]) == (42, 52)
        assert "detector_agreement_sqi" in value["features"]


def test_region_boundaries_do_not_depend_on_predictions(monkeypatch, cheap_sqi):
    for native in (1, 2, 3):
        for noise in (0.01, 0.7):
            controlled_predictions(monkeypatch, native, [noise] * 3)
            q = run(65, cheap_sqi)
            assert [(r.start, r.end) for r in q.severe_noise_regions] == [(0, 30), (30, 60), (60, 65)]
            assert [w.qdb_quality_class for w in q.qdb_windows] == [native] * 7
            assert q.severe_noise["probability"] is None
            assert q.severe_noise["regions_analyzed"] == 3


def test_actual_sqi_aggregation_and_display_settings_preserve_frozen_predictions():
    fs = 100
    t = np.arange(30 * fs) / fs
    raw = np.sin(2 * np.pi * t) + 0.15 * np.sin(2 * np.pi * 14 * t)
    q = features.recording_quality(raw, fs, config=QualityConfig(window_seconds=5, powerline_frequency=60))
    model = inference.research_model_state("challenge2017")
    cfg = QualityConfig(**model["metadata"]["quality_config"])
    values = [features.extract_features(raw[a:b], fs, cfg) for a, b in window_ranges(len(raw), fs)]
    aggregate = aggregate_windows(
        [{k: f.value if f.available else None for k, f in row.items()} for row in values]
    )
    expected = original_noise_probability(pd.DataFrame([aggregate]), model)[0]
    assert q.challenge2017_noise_probability == pytest.approx(expected, abs=1e-14)
    qdb = inference.research_model_state("qdb")
    cfg = QualityConfig(**qdb["metadata"]["quality_config"])
    values = features.extract_features(raw[: 10 * fs], fs, cfg)
    expected = original_qdb_probabilities(
        pd.DataFrame([{k: f.value if f.available else None for k, f in values.items()}]), qdb
    )[0]
    np.testing.assert_allclose(
        list(q.qdb_windows[0].qdb_class_probabilities.values()), expected, rtol=0, atol=1e-14
    )
    assert len(q.windows) == 6 and len(q.qdb_windows) == 3


def test_runtime_metadata_has_only_public_provenance():
    from app.main import quality_methods

    metadata = quality_methods()
    encoded = json.dumps(metadata)
    assert "butqdb-sqi-v2-research" in encoded and "challenge2017-noise-sqi-v1" in encoded
    assert "Research / Experimental" in encoded and str(THRESHOLD) in encoded
    assert str(Path.cwd()) not in encoded and "training_archive" not in encoded


def test_demo_assistant_explains_separate_targets(client, monkeypatch, cheap_sqi):
    controlled_predictions(monkeypatch, 2, [0.7] * 100)
    record = client.post("/api/ecg/demo").json()
    response = client.post(
        f"/api/ecg/{record['id']}/assistant", json={"message": "Explain signal quality", "demo_mode": True}
    )
    assert response.status_code == 200
    result = response.json()
    assert "Native QDB class: 2" in result["answer"]
    assert "QRS detection may remain usable" in result["answer"]
    assert "does not change the native QDB class" in result["answer"]
    assert result["context"]["signal_quality"]["challenge2017_noise_threshold"] == THRESHOLD


def test_fractional_sampling_rate_keeps_qdb_windows_inside_context(monkeypatch, cheap_sqi):
    controlled_predictions(monkeypatch, 2, [0.7] * 3)
    q = run(65, cheap_sqi, fs=100.04)
    assert all(w.challenge2017_noise_flag is True for w in q.qdb_windows)
    assert all(
        w.severe_noise_region_start <= w.start < w.end <= w.severe_noise_region_end for w in q.qdb_windows
    )
