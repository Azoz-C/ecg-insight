"""Priority #1: structural validity independently of ECG quality or detection."""

import json

import numpy as np
import pytest

from app.models import Beat, ProcessingConfig, Region
from app.processing.features import rhythm_metrics
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from app.processing.pipeline import analyze, analyze_segment
from app.processing.qualified import qualified_rr
from app.processing.validity import coverage, eligible_spans, prepared_validity, source_validity, timeline
from app.sources import SyntheticSource


def provenance(n=3000, gaps=(), channel="Lead A"):
    states = np.full(n, "observed", dtype="U12")
    for a, b, state in gaps:
        states[a:b] = state
    return timeline(states, states, channel)


def beat(sample, span, fs=100):
    return Beat(
        index=1, sample=sample, timestamp=sample / fs, r_amplitude=1, channel=span.channel, span_id=span.id
    )


@pytest.mark.parametrize("state", ["missing", "interpolated", "invalid"])
def test_rr_excludes_gap_with_valid_endpoints(state):
    v = provenance(gaps=[(400, 600, state)])
    spans = eligible_spans(v, 100)
    peaks = [beat(p, spans[0]) for p in (100, 200, 300)] + [beat(p, spans[1]) for p in (700, 800, 900)]
    r, ids, exclusions = qualified_rr(peaks)
    assert r.rr_ms == [1000] * 4
    assert r.rr_times == [2, 3, 8, 9]
    assert ids == [spans[0].id] * 2 + [spans[1].id] * 2
    assert exclusions == 1
    c = coverage(v, 100)
    assert c.analysis_eligible_fraction == 2800 / 3000
    assert c.counts[state] == 200 and c.excluded_intervals == 1


def test_multiple_gaps_selection_boundaries_and_channel_identity():
    a = provenance(gaps=[(300, 500, "missing"), (900, 1000, "interpolated"), (1200, 1300, "invalid")])
    spans = eligible_spans(a, 100)
    assert [(s.start, s.end) for s in spans] == [(0, 300), (500, 900), (1000, 1200), (1300, 3000)]
    peaks = [beat(s.start + 10, s) for s in spans]
    assert qualified_rr(peaks)[0].rr_ms == []
    assert qualified_rr(peaks)[2] == 3
    c = coverage(a, 100, 400, 650, 2.5)
    assert c.requested_samples == 250 and c.analysis_eligible_samples == 150
    assert c.analysis_eligible_fraction == 0.6
    b = provenance(channel="Lead B")
    assert coverage(b, 100, 400, 650).analysis_eligible_fraction == 1
    assert all(s.channel == "Lead A" for s in spans)


def test_source_nonfinite_and_interpolation_are_both_auditable():
    raw = np.array([1, np.nan, np.inf, 2.0])
    source = source_validity(raw)
    assert coverage(source, 100).counts["invalid"] == 2
    processed = prepared_validity(raw, source)
    c = coverage(processed, 100)
    assert c.counts["interpolated"] == 2 and c.source_counts["invalid"] == 2
    assert np.isnan(raw[1]) and np.isinf(raw[2])


def test_rr_requires_explicit_span_and_same_channel():
    span = eligible_spans(provenance(), 100)[0]
    left, right = beat(100, span), beat(200, span)
    right.channel = "Lead B"
    assert qualified_rr([left, right])[0].rr_ms == []
    right.channel = left.channel
    left.span_id = right.span_id = None
    assert qualified_rr([left, right])[0].rr_ms == []


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_nonfinite_production_excludes_without_zero_repair(bad):
    raw, fs = SyntheticSource(duration=10, demo=False).read()
    raw[1000:1004] = bad
    result, arrays = analyze(raw, fs, ProcessingConfig(), True)
    assert result.qualified.coverage.source_counts["invalid"] == 4
    assert result.qualified.coverage.counts["interpolated"] == 4
    assert np.isnan(arrays["qualified_filtered"][1000:1004]).all()
    assert not np.isfinite(arrays["raw"][1000:1004]).any()
    assert result.qualified.rr_exclusions["crosses_excluded_gap"] == 1


@pytest.mark.parametrize("bpm,polarity", [(45, 1), (72, 1), (120, -1), (180, 1)])
def test_all_valid_production_exact_numerical_regression(bpm, polarity):
    raw, fs = SyntheticSource(duration=20, demo=False, bpm=bpm).read()
    raw *= polarity
    config = ProcessingConfig(notch_enabled=True)
    result, arrays = analyze(raw, fs, config, True)
    q = result.qualified
    stages, _ = filter_signal(raw, fs, config)
    peaks, _ = detect_r_peaks(stages["filtered"], fs)
    original = rhythm_metrics(peaks / fs)
    assert q.rhythm == original == result.rhythm
    assert [b.sample for b in q.beats] == peaks.tolist()
    for stage in stages:
        np.testing.assert_array_equal(arrays["qualified_" + stage], stages[stage])
        np.testing.assert_array_equal(arrays[stage], stages[stage])
    assert q.coverage.analysis_eligible_fraction == 1 and q.coverage.excluded_intervals == 0
    assert q.rr_exclusions["crosses_excluded_gap"] == 0
    assert q.measurement_status["mean_hr"].status == "complete"
    assert q.morphology == result.morphology
    assert len(q.spans) == 1


@pytest.mark.parametrize("state", ["missing", "interpolated", "invalid"])
def test_production_segments_filters_and_rr_without_bridging(state):
    raw, fs = SyntheticSource(duration=20, bpm=60, demo=False).read()
    v = provenance(len(raw), [(2000, 2500, state)])
    result, arrays = analyze(raw, fs, ProcessingConfig(), True, data_validity=v)
    q = result.qualified
    assert len(q.spans) == 2
    assert np.isnan(arrays["qualified_filtered"][2000:2500]).all()
    assert np.isfinite(arrays["filtered"]).all()  # original still available
    for span in q.spans:
        expected, _ = filter_signal(raw[span.start : span.end], fs, ProcessingConfig())
        np.testing.assert_array_equal(
            arrays["qualified_filtered"][span.start : span.end], expected["filtered"]
        )
    assert q.rr_exclusions["crosses_excluded_gap"] == 1
    for t, rr in zip(q.rhythm.rr_times, q.rhythm.rr_ms):
        assert t < 8 or t - rr / 1000 >= 10
    assert q.measurement_status["mean_hr"].status == "partial"
    for metric in ("sdrr", "cv", "rmssd", "mean_similarity"):
        assert q.measurement_status[metric].status == "unavailable"
        assert "disjoint_segments_not_supported" in q.measurement_status[metric].reasons
    selected = analyze_segment(result, arrays, Region(start=8, end=9), "mV").qualified
    assert selected.coverage.analysis_eligible_fraction == 0
    assert selected.summary.mean_hr is None and selected.summary.beats is None
    assert selected.rhythm.rr_ms == [] and selected.summary.mean_rr is None
    assert selected.measurement_status["mean_rr"].status == "unavailable"
    boundary = analyze_segment(result, arrays, Region(start=7.8, end=8.4), "mV").qualified
    assert boundary.coverage.start_sample == 1950 and boundary.coverage.end_sample == 2101
    assert all(7.8 <= b.timestamp <= 8.4 for b in boundary.beats)
    assert boundary.coverage.analysis_eligible_fraction == 50 / 151


def test_insufficient_peaks_short_library_span_and_flat_observed_data():
    raw, fs = SyntheticSource(duration=10, demo=False).read()
    # These five observed samples cannot satisfy SciPy's actual padlen.
    v = provenance(len(raw), [(0, 500, "missing"), (505, len(raw), "missing")])
    result, _ = analyze(raw, fs, ProcessingConfig(), True, data_validity=v)
    q = result.qualified
    assert q.spans[0].status == "unavailable"
    assert q.spans[0].reasons == ["insufficient_filter_context"]
    assert q.summary.mean_hr is None and q.summary.beats is None
    assert q.coverage.analysis_eligible_samples == 5  # eligibility != successful processing
    result, arrays = analyze(raw, fs, ProcessingConfig(), True)
    single = analyze_segment(result, arrays, Region(start=0.5, end=0.8), "mV").qualified
    assert single.rhythm.mean_rr is None
    assert "insufficient_qualified_peaks" in single.measurement_status["mean_rr"].reasons
    flat, _ = analyze(np.ones(2500), 250, ProcessingConfig(), True)
    assert flat.qualified.coverage.analysis_eligible_fraction == 1
    assert flat.qualified.summary.beats == 0  # actual zero detections, not unavailable placeholder


def upload_multichannel(client):
    raw, fs = SyntheticSource(duration=15, demo=False, bpm=60).read()
    lines = ["lead_a,lead_b"]
    for i, x in enumerate(raw):
        token = "" if 1500 <= i < 1510 else "NaN" if 1700 <= i < 1704 else str(x)
        lines.append(f"{token},{x}")
    upload = client.post(
        "/api/ecg/upload", files={"file": ("leads.csv", "\n".join(lines), "text/csv")}
    ).json()
    result = client.post(
        "/api/ecg/analyze",
        json={"upload_id": upload["upload_id"], "signal_column": "lead_a", "sampling_rate": fs},
    )
    assert result.status_code == 200, result.text
    return result.json()


def test_api_persistence_context_reconfiguration_and_multichannel(client):
    record = upload_multichannel(client)
    rid, a = record["id"], record["analysis"]
    q = a["qualified"]
    assert client.get(f"/api/ecg/{rid}/measurements").json() == q
    assert client.get(f"/api/ecg/{rid}/summary?qualified=true").json() == q["summary"]
    assert client.get(f"/api/ecg/{rid}/beats?qualified=true").json() == q["beats"]
    assert q["coverage"]["source_counts"]["missing"] == 10
    assert q["coverage"]["source_counts"]["invalid"] == 4
    assert q["coverage"]["counts"]["interpolated"] == 14
    assert q["coverage"]["channel"] == "lead_a"
    assert q["measurement_status"]["mean_hr"]["status"] == "partial"
    assert client.get(f"/api/ecg/{rid}").json()["analysis"] == a
    history = client.get("/api/ecg").json()[0]
    assert history["qualified_summary"] == q["summary"]
    assert history["summary"] == a["summary"]
    signal = client.get(f"/api/ecg/{rid}/signal?start=5&end=8&max_points=100").json()
    assert None in signal["qualified_filtered"]
    assert all(v is not None for v in signal["filtered"])
    # The selection covers one observed peak, so original neighboring RR must
    # never fill an unavailable qualified result in assistant context.
    answer = client.post(
        f"/api/ecg/{rid}/assistant",
        json={"message": "Explain this segment", "segment": {"start": 5.9, "end": 6.1}, "demo_mode": True},
    )
    assert answer.status_code == 200, answer.text
    c = answer.json()["context"]
    assert c["data_coverage"] == q["coverage"]
    assert c["measurement_status"]["mean_hr"]["status"] == "partial"
    assert c["selected_segment"]["rhythm"]["mean_rr"] is None
    assert c["selected_segment"]["measurement_status"]["mean_rr"]["status"] == "unavailable"
    assert "original" not in c and "qualified" not in c["selected_segment"]
    assert "Data coverage" in answer.json()["answer"]
    filtered = client.post(
        "/api/ecg/filter", json={"recording_id": rid, "config": a["processing_config"]}
    ).json()
    assert filtered["analysis"]["data_validity"] == a["data_validity"]
    updated = client.post(
        f"/api/ecg/{rid}/configure", json={"signal_column": "lead_b", "sampling_rate": 250, "units": "V"}
    )
    assert updated.status_code == 200, updated.text
    b = updated.json()
    assert b["analysis"]["revision"] != a["revision"]
    assert b["analysis"]["qualified"]["coverage"]["analysis_eligible_fraction"] == 1
    assert b["analysis"]["qualified"]["coverage"]["channel"] == "lead_b"
    assert all(beat["channel"] == "lead_b" for beat in b["analysis"]["qualified"]["beats"])
    assert b["regions"] == {} and client.get(f"/api/ecg/{rid}/conversation").json() == []


def test_historical_unknown_never_assumes_full_coverage(client):
    from app import storage

    record = client.post("/api/ecg/demo").json()
    rid = record["id"]
    with storage.database() as db:
        row = db.get(storage.RecordRow, rid)
        path = storage.record_directory(rid) / f"{row.revision}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for key in ("data_validity", "qualified", "measurement_schema_version"):
            data.pop(key, None)
        path.write_text(json.dumps(data), encoding="utf-8")
        before = path.read_bytes()
    current = client.get(f"/api/ecg/{rid}").json()["analysis"]
    assert current["summary"]["mean_hr"] is not None
    assert current["qualified"]["summary"]["mean_hr"] is None
    assert current["qualified"]["coverage"]["analysis_eligible_fraction"] is None
    assert path.read_bytes() == before
    c = client.post(f"/api/ecg/{rid}/assistant", json={"message": "Mean HR?", "demo_mode": True}).json()[
        "context"
    ]
    assert c["recording_summary"]["mean_hr"] is None
    assert c["rhythm_metrics"]["mean_rr"] is None
    assert c["relevant_events"] == []
    assert "legacy_validity_unknown" in c["measurement_status"]["mean_hr"]["reasons"]


def test_assistant_does_not_present_overlapping_whole_record_events_as_selected_findings(client):
    # Use a fixed-rate source that triggers the EXISTING whole-span rate flag.
    raw, fs = SyntheticSource(duration=10, bpm=45, demo=False).read()
    uploaded = client.post(
        "/api/ecg/upload", files={"file": ("rate.csv", "ecg\n" + "\n".join(map(str, raw)), "text/csv")}
    ).json()
    record = client.post(
        "/api/ecg/analyze",
        json={
            "upload_id": uploaded["upload_id"],
            "signal_column": "ecg",
            "sampling_rate": fs,
        },
    ).json()
    q = record["analysis"]["qualified"]
    left, right = q["beats"][:2]
    center = (left["timestamp"] + right["timestamp"]) / 2
    region = {"start": center - 0.06, "end": center + 0.06}
    assert any(e["start_time"] < region["start"] and e["end_time"] > region["end"] for e in q["events"])
    response = client.post(
        f"/api/ecg/{record['id']}/assistant",
        json={
            "message": "Explain this section",
            "segment": region,
            "demo_mode": True,
        },
    )
    assert response.status_code == 200, response.text
    context = response.json()["context"]
    assert context["selected_segment"]["rhythm"]["mean_rr"] is None
    assert context["selected_segment"]["events"] == []
    assert context["relevant_events"] == []
