import io
import json

import numpy as np
import pytest

from app.ai.context import ContextBudgetExceeded, build_context, enforce_context_budget
from app.models import AssistantRequest, ProcessingConfig, Region
from app.processing.pipeline import analyze
from app.quality.features import recording_quality
from app.quality.validity import signal_validity
from app.sources import SyntheticSource


@pytest.mark.parametrize(
    "raw,status",
    [
        (np.zeros(2500), "no_signal_information"),
        (np.ones(2500) * 9, "no_signal_information"),
        (np.full(2500, np.nan), "no_signal_information"),
        (np.r_[np.nan, np.arange(2499)], "incomplete_input"),
    ],
)
def test_invalid_windows_never_get_learned_probabilities(raw, status):
    q = recording_quality(raw, 250)
    assert q.validity.status == status
    assert q.qdb_quality_class is None and q.qdb_class_probabilities is None
    assert q.challenge2017_noise_probability is None and q.challenge2017_noise_flag is None
    assert q.combined_review_status == "requires_review"
    assert q.assessment_coverage_fraction == 0
    assert q.stage_a is None
    assert all(w.qdb_quality_class is None for w in q.qdb_windows)


@pytest.mark.parametrize("fs", [0, -1, np.nan, np.inf, True, "250"])
def test_invalid_timebase(fs):
    assert signal_validity(np.arange(100), fs).status == "invalid_input"
    q = recording_quality(np.arange(100), fs)
    assert q.qdb_quality_class is None and q.review_status == "requires_review"
    with pytest.raises(ValueError, match="Invalid ECG input"):
        analyze(np.arange(100), fs, ProcessingConfig(), False)


def test_original_timestamp_checks_and_low_amplitude():
    x = np.sin(np.arange(2500) / 25) * 1e-20
    t = np.arange(2500) / 250
    assert signal_validity(x, 250, t).status == "available"
    for bad in (t[::-1], np.zeros(2500), t[:-1], t * 2):
        assert signal_validity(x, 250, bad).status == "invalid_input"
    assert recording_quality(x, 250).validity.status == "available"
    assert signal_validity(np.array([2**63, 2**63 + 1], dtype=np.uint64), 250).status == "available"


def test_whole_valid_recording_with_invalid_constituent_requires_review():
    raw, fs = SyntheticSource(duration=30, demo=False).read()
    raw[2500:5000] = 0
    q = recording_quality(raw, fs)
    assert q.validity.status == "available"
    assert q.qdb_windows[1].validity.status == "no_signal_information"
    assert q.qdb_windows[1].qdb_quality_class is None
    assert q.severe_noise_regions[0].probability is None
    assert q.combined_review_status == "requires_review"


def test_short_and_tail_are_unsupported_not_bad_ecg():
    raw, fs = SyntheticSource(duration=13, demo=False).read()
    q = recording_quality(raw[-750:], fs)
    assert q.validity.status == "available" and q.assessment_status == "unsupported"
    assert q.qdb_quality_class is None
    q = recording_quality(raw, fs)
    assert q.qdb_windows[-1].assessment_status == "unsupported"
    assert q.qdb_windows[-1].qdb_quality_class is None
    assert q.combined_review_status == "requires_review"


def test_context_budget_preserves_selection_and_fails_closed(client):
    from app import storage

    rid = client.post("/api/ecg/demo").json()["id"]
    with storage.database() as db:
        row = db.get(storage.RecordRow, rid)
        context = build_context(row, AssistantRequest(message="quality", segment=Region(start=22, end=27)))
    assert len(json.dumps(context.model_dump())) < 30000
    assert "window_quality" not in context.signal_quality
    assert "review_status" not in context.signal_quality
    selected = context.selected_segment.copy()
    context.signal_quality["qdb_window_results"] *= 1000
    bounded = enforce_context_budget(context)
    assert bounded.selected_segment == selected
    assert bounded.signal_quality["model_metadata"] == context.signal_quality["model_metadata"]
    assert len(json.dumps(bounded.model_dump())) < 30000
    bounded.selected_segment["quality"]["assessment_reasons"] = ["X" * 30000]
    with pytest.raises(ContextBudgetExceeded):
        enforce_context_budget(bounded)
    # Strict boundary: the exact serialized size is unavailable, never <= limit.
    with pytest.raises(ContextBudgetExceeded):
        enforce_context_budget(bounded, 1)


def test_context_overflow_returns_structured_unavailable(client, monkeypatch):
    from app import main

    rid = client.post("/api/ecg/demo").json()["id"]

    def overflow(*args):
        raise ContextBudgetExceeded()

    monkeypatch.setattr(main, "build_context", overflow)
    result = client.post(f"/api/ecg/{rid}/assistant", json={"message": "quality", "demo_mode": True}).json()
    assert result["provider"] == "unavailable" and result["context"] is None


def test_flat_upload_reanalysis_selection_and_assistant(client):
    buffer = io.StringIO()
    np.savetxt(
        buffer,
        np.column_stack([np.arange(2500) / 250, np.zeros(2500)]),
        delimiter=",",
        header="time,ecg",
        comments="",
    )
    upload = client.post(
        "/api/ecg/upload", files={"file": ("flat.csv", buffer.getvalue(), "text/csv")}
    ).json()
    response = client.post(
        "/api/ecg/analyze",
        json={
            "upload_id": upload["upload_id"],
            "signal_column": "ecg",
            "time_column": "time",
            "time_unit": "s",
            "sampling_rate": 250,
            "units": "mV",
        },
    )
    assert response.status_code == 200, response.text
    record = response.json()
    rid = record["id"]
    q = record["analysis"]["quality"]
    assert q["schema_version"] == 4 and q["qdb_quality_class"] is None
    assert record["analysis"]["summary"]["beats"] == 0
    revision = record["analysis"]["revision"]
    answer = client.post(
        f"/api/ecg/{rid}/assistant",
        json={"message": "Explain signal quality", "demo_mode": True, "segment": {"start": 1, "end": 9}},
    ).json()
    assert "Review required" in answer["answer"] and "constant_no_information" in answer["answer"]
    for _ in range(2):
        assert client.get(f"/api/ecg/{rid}").json()["analysis"]["revision"] == revision
    changed = client.post(f"/api/ecg/{rid}/quality", json={}).json()["analysis"]
    assert changed["revision"] != revision and changed["quality"]["qdb_quality_class"] is None
