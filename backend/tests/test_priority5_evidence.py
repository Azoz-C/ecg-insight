import hashlib
import json

import numpy as np
import pytest

from app.models import QualityConfig
from app.processing.validity import timeline
from app.quality.evidence import assess_evidence


def assess(x, fs=100, states=None, **kwargs):
    states = np.full(len(x), "observed", dtype="U12") if states is None else states
    valid = timeline(states, states, "Lead A")
    return assess_evidence(x, fs, valid, QualityConfig(**kwargs), "record", "revision")


def test_controlled_spectral_ratios_and_frequency_support():
    fs = 250
    t = np.arange(10 * fs) / fs
    x = np.sin(2 * np.pi * 10 * t) + 0.5 * np.sin(2 * np.pi * 50 * t)
    result = assess(x, fs, powerline_frequency=50)
    sqis = result.windows[0].sqis
    assert sqis["spectral_sqi"].value == pytest.approx(0.8, abs=0.03)
    assert sqis["powerline_ratio"].value == pytest.approx(0.2, abs=0.03)
    assert sqis["baseline_wander_ratio"].value < 0.001
    low_fs = assess(np.sin(2 * np.pi * 10 * np.arange(500) / 50), 50, powerline_frequency=50)
    assert not low_fs.windows[0].sqis["powerline_ratio"].available
    assert result.qrs_usability == result.morphology_usability == "unable_to_determine"


def test_gap_exclusion_preserves_original_coordinates_and_never_bridges():
    fs = 100
    x = np.sin(np.arange(3000) / 10)
    states = np.full(len(x), "observed", dtype="U12")
    states[800:1200] = "interpolated"
    result = assess(x, fs, states)
    assert [(w.start_sample, w.end_sample, w.status) for w in result.windows] == [
        (0, 800, "assessed"),
        (800, 1200, "excluded"),
        (1200, 2000, "assessed"),
        (2000, 3000, "assessed"),
    ]
    assert result.coverage.excluded_samples == 400
    assert result.coverage.assessed_samples == 2600
    assert result.excluded_regions[0].state == "interpolated"
    assert all(not (w.start_sample < 800 and w.end_sample > 1200) for w in result.windows)


def test_plateau_localization_flatline_and_unknown_rails_are_qualified():
    fs = 100
    x = np.sin(np.arange(1000) / 12)
    x[250:390] = 5
    result = assess(x, fs)
    flat = [a for a in result.artifacts if a.category == "flatline"]
    clip = [a for a in result.artifacts if a.category == "clipping"]
    assert [(a.start_sample, a.end_sample) for a in flat] == [(250, 390)]
    assert [(a.start_sample, a.end_sample) for a in clip] == [(250, 390)]
    assert clip[0].status == "candidate" and "unknown" in clip[0].evidence
    constant = assess(np.ones(1000), fs)
    assert constant.assessment_status == "signal_invalid"
    assert constant.artifacts[0].category == "flatline"
    assert constant.coverage.assessed_samples == 0


def test_short_unknown_unsupported_and_numerical_inputs_are_not_good_quality():
    assert assess(np.arange(200, dtype=float)).windows[0].status == "unassessed"
    states = np.full(1000, "unknown", dtype="U12")
    unknown = assess(np.arange(1000, dtype=float), states=states)
    assert unknown.assessment_status == "insufficient_evidence"
    assert unknown.coverage.observed_samples == 0
    assert assess(np.arange(1000, dtype=float), fs=20).assessment_status == "unsupported_input"
    extreme = assess(np.linspace(1e300, 2e300, 1000))
    assert extreme.windows[0].reasons == ["numeric_range_unsupported"]
    json.dumps(extreme.model_dump(mode="json"), allow_nan=False)

    bad = np.arange(1000, dtype=float)
    bad[17] = np.inf
    invalid = assess(bad)
    assert invalid.windows[0].stage0_status == "signal_invalid"
    assert invalid.windows[0].sqis == {}
    json.dumps(invalid.model_dump(mode="json"), allow_nan=False)


def test_request_size_limit_is_explicit():
    with pytest.raises(ValueError, match="request at most 1000"):
        assess(np.ones(500_001), fs=50)


@pytest.mark.parametrize("amplitude", [0.0, 1e-120, 1.0])
def test_json_serialization_for_constant_and_small_amplitude_signals(amplitude):
    x = amplitude * np.sin(2 * np.pi * 10 * np.arange(1000) / 100)
    result = assess(x, fs=100, powerline_frequency=50)
    encoded = result.model_dump_json()
    decoded = json.loads(encoded, parse_constant=lambda x: pytest.fail(f"Nonfinite JSON token: {x}"))
    assert decoded["coverage"]["requested_samples"] == 1000
    assert decoded["qrs_usability"] == "unable_to_determine"


def test_region_query_matches_full_window_and_clips_localized_artifacts():
    x = np.sin(np.arange(2000) / 12)
    x[250:390] = 5
    full = assess(x)
    valid = timeline(np.full(2000, "observed"), np.full(2000, "observed"), "Lead A")
    region = assess_evidence(x, 100, valid, QualityConfig(), "record", "revision", 300, 800)
    assert region.windows[0].sqis == full.windows[0].sqis
    assert (region.artifacts[0].start_sample, region.artifacts[0].end_sample) == (300, 390)
    assert region.coverage.requested_samples == region.coverage.assessed_samples == 500


def test_quality_evidence_api_revision_and_legacy_provenance(client):
    from app import storage

    record = client.post("/api/ecg/demo").json()
    rid = record["id"]
    path = f"/api/ecg/{rid}/quality/evidence"
    with storage.database() as db:
        row = db.get(storage.RecordRow, rid)
        directory = storage.record_directory(rid)
        analysis_path = directory / f"{row.revision}.json"
        arrays_path = directory / f"{row.revision}.npz"
        saved_hashes = tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (analysis_path, arrays_path))
        original_raw = storage.read_arrays(row)["raw"].copy()
    response = client.get(path, params={"start_sample": 100, "end_sample": 500})
    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence["recording_id"] == rid and evidence["revision"] == record["analysis"]["revision"]
    assert evidence["start_sample"] == 100 and evidence["end_sample"] == 500
    after = client.get(f"/api/ecg/{rid}").json()["analysis"]
    assert after["revision"] == record["analysis"]["revision"]
    assert after["qualified"] == record["analysis"]["qualified"]
    assert after["beats"] == record["analysis"]["beats"]
    assert (
        tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (analysis_path, arrays_path))
        == saved_hashes
    )
    with storage.database() as db:
        np.testing.assert_array_equal(
            storage.read_arrays(db.get(storage.RecordRow, rid))["raw"], original_raw
        )
    assert client.get(path, params={"start_sample": 500, "end_sample": 100}).status_code == 422
    changed = client.post(f"/api/ecg/{rid}/quality", json={}).json()
    assert client.get(path).json()["revision"] == changed["analysis"]["revision"]
    with storage.database() as db:
        row = db.get(storage.RecordRow, rid)
        revision_path = storage.record_directory(rid) / f"{row.revision}.json"
        data = json.loads(revision_path.read_text(encoding="utf-8"))
        data.pop("data_validity", None)
        revision_path.write_text(json.dumps(data), encoding="utf-8")
    legacy = client.get(path).json()
    assert legacy["assessment_status"] == "insufficient_evidence"
    assert legacy["coverage"]["observed_samples"] == 0
    assert legacy["excluded_regions"][0]["state"] == "unknown"
