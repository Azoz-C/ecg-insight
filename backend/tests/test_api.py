import hashlib
import io
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.sources import SyntheticSource


def upload_csv(client, times=None, units="mV", name="known-rate.csv"):
    raw, fs = SyntheticSource(duration=10, bpm=60, demo=False).read()
    if times is None:
        times = np.arange(len(raw)) / fs
    buffer = io.StringIO()
    np.savetxt(buffer, np.column_stack([times, raw]), delimiter=",", header="time,ecg", comments="")
    result = client.post("/api/ecg/upload", files={"file": (name, buffer.getvalue(), "text/csv")})
    assert result.status_code == 200, result.text
    payload = {
        "upload_id": result.json()["upload_id"],
        "time_column": "time",
        "time_unit": "s",
        "signal_column": "ecg",
        "sampling_rate": 250,
        "units": units,
    }
    return result.json(), client.post("/api/ecg/analyze", json=payload)


def test_quality_configuration_and_legacy_migration(client):
    from app import storage

    _, response = upload_csv(client)
    record = response.json()
    rid = record['id']
    before = record['analysis']
    updated = client.post(f'/api/ecg/{rid}/quality', json={'window_seconds': 5, 'powerline_frequency': 50})
    assert updated.status_code == 200, updated.text
    current = updated.json()['analysis']
    assert current['beats'] == before['beats']
    assert current['rhythm'] == before['rhythm']
    assert current['processing_config'] == before['processing_config']
    assert current['quality']['features']['powerline_ratio']['available']
    assert len(current['quality']['windows']) == 2
    assert current['summary']['quality_score'] is None
    assert client.get('/api/quality/methods').json()['probability_meter_enabled'] is False
    # Simulate an actual old persisted revision, including stale assistant history.
    with storage.database() as db:
        row = db.get(storage.RecordRow, rid)
        path = storage.record_directory(rid) / f'{row.revision}.json'
        legacy = json.loads(path.read_text(encoding='utf-8'))
        legacy['quality'] = {'score': 69, 'motion_artifact_likelihood': .5}
        legacy['summary']['quality_score'] = 69
        path.write_text(json.dumps(legacy), encoding='utf-8')
        row.conversation = [{'role': 'assistant', 'content': 'Legacy quality is 69'}]
    migrated = client.get(f'/api/ecg/{rid}').json()['analysis']
    assert migrated['revision'] == current['revision']
    assert migrated['quality']['provenance_status'] == 'historical_not_reassessed'
    assert migrated['summary']['quality_score'] is None
    assert migrated['quality']['motion_artifact_likelihood'] is None
    assert migrated['beats'] == current['beats']
    assert client.get(f'/api/ecg/{rid}/conversation').json() == [{'role': 'assistant', 'content': 'Legacy quality is 69'}]
    assert json.loads(path.read_text(encoding='utf-8')) == legacy
    reassessed = client.post(f'/api/ecg/{rid}/quality', json={}).json()['analysis']
    assert reassessed['revision'] != current['revision']
    assert reassessed['quality']['schema_version'] == 4
    assert reassessed['quality']['provenance_status'] == 'current_analysis'


def test_upload_demo_reprocessing_raw_preservation_and_report_data(client):
    inspection, response = upload_csv(client)
    assert inspection["estimated_sampling_rate"] is None  # Bare time header does not establish units.
    assert inspection["column_details"][0]["median_interval"] == pytest.approx(0.004)
    assert response.status_code == 200, response.text
    record = response.json()
    rid = record["id"]
    assert abs(record["analysis"]["summary"]["mean_hr"] - 60) < 1
    raw = client.get(f"/api/ecg/{rid}/signal?start=0&end=5&max_points=20000").json()["raw"]
    config = record["analysis"]["processing_config"]
    config.update({"notch_enabled": True, "notch_frequency": 50, "highcut": 35})
    processed = client.post("/api/ecg/filter", json={"recording_id": rid, "config": config})
    assert processed.status_code == 200, processed.text
    assert processed.json()["analysis"]["revision"] != record["analysis"]["revision"]
    assert client.get(f"/api/ecg/{rid}/signal?start=0&end=5&max_points=20000").json()["raw"] == raw
    for route in ("summary", "beats", "events", "frequency", "morphology", "beats/2"):
        assert client.get(f"/api/ecg/{rid}/{route}").status_code == 200
    demo = client.post("/api/ecg/demo").json()
    assert demo["source"] == "Synthetic ECG Demo"
    assert demo["analysis"]["summary"]["beats"] > 50
    assert demo["analysis"]["classifier"]["status"] == "Not configured"


def test_sessions_do_not_expose_other_recordings_or_uploads(client):
    _, response = upload_csv(client)
    rid = response.json()["id"]
    from app.main import app

    with TestClient(app) as other:
        assert other.get("/api/ecg").json() == []
        for route in ("", "/signal", "/beats", "/events", "/summary", "/conversation"):
            assert other.get(f"/api/ecg/{rid}{route}").status_code == 404
        assert other.delete(f"/api/ecg/{rid}").status_code == 404
        assert other.post(f"/api/ecg/{rid}/assistant", json={"message": "Explain"}).status_code == 404


def test_regions_context_followup_and_no_ai_fallback(client):
    record = client.post("/api/ecg/demo").json()
    rid = record["id"]
    selection = {"start": 22, "end": 27}
    segment = client.post(f"/api/ecg/{rid}/segment/analyze", json=selection)
    assert segment.status_code == 200
    payload = {"message": "Why does this part look different?", "segment": selection}
    unavailable = client.post(f"/api/ecg/{rid}/assistant", json=payload).json()
    assert unavailable["provider"] == "none"
    assert "not configured" in unavailable["answer"]
    payload["demo_mode"] = True
    answer = client.post(f"/api/ecg/{rid}/assistant", json=payload).json()
    assert answer["provider"] == "demo"
    assert answer["context"]["selected_segment"]["beats"] == segment.json()["beats"]
    assert answer["context"]["selected_segment"]["rhythm"] == segment.json()["rhythm"]
    assert "raw" not in answer["context"]
    assert len(json.dumps(answer["context"])) < 30000
    first = client.post(
        f"/api/ecg/{rid}/assistant", json={"message": "Why was Beat 32 flagged?", "demo_mode": True}
    ).json()
    assert first["context"]["selected_beat"]["index"] == 32
    second = client.post(
        f"/api/ecg/{rid}/assistant", json={"message": "Compare it with beat 31.", "demo_mode": True}
    ).json()
    assert second["context"]["comparison"]["previous_beat"]["index"] == 32
    assert second["referenced_beats"] == [32, 31]
    saved = client.get(f"/api/ecg/{rid}/conversation").json()
    assert saved[-1]["references"]["recording_id"] == rid
    assert saved[-1]["references"]["revision"] == record["analysis"]["revision"]
    provenance = saved[-1]["response"]["evidence_provenance"]
    assert provenance["schema_version"] == 1
    assert provenance["recording_revision"] == record["analysis"]["revision"]
    assert provenance["measurement_schema_version"] == 2
    assert provenance["scope"] == {"kind": "beat_comparison", "beat_indices": [32, 31]}
    assert len(provenance["context_sha256"]) == 64
    assert provenance["context_storage"] == "hash_only"
    assert provenance["replayability"] == "requires_revision_and_matching_context_builder"
    assert provenance["adapter"] == "DemoProvider"
    assert provenance["model"] is None
    assert "context" not in saved[-1]["response"]
    assert first["evidence_provenance"]["created_at"] == saved[-2]["created_at"]
    canonical_context = json.dumps(
        first["context"], sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    assert saved[-2]["response"]["evidence_provenance"]["context_sha256"] == hashlib.sha256(
        canonical_context.encode("utf-8")
    ).hexdigest()
    assert "OPENAI_API_KEY" not in json.dumps(saved)
    assert "Authorization" not in json.dumps(saved)
    assert client.get(f"/api/ecg/{rid}").json()["regions"]["selected"] == selection
    assert client.post(f"/api/ecg/{rid}/segment/analyze", json={"start": 59, "end": 90}).status_code == 422


def test_annotations_compare_rename_and_delete_persist(client):
    record = client.post("/api/ecg/demo").json()
    rid = record["id"]
    note = {"start": 22, "end": 27, "title": "Timing review", "notes": "Long interval", "category": "Rhythm"}
    created = client.post(f"/api/ecg/{rid}/annotations", json=note)
    assert created.status_code == 200
    assert client.get(f"/api/ecg/{rid}").json()["annotations"][0]["title"] == "Timing review"
    compared = client.post(
        f"/api/ecg/{rid}/compare", json={"a": {"start": 2, "end": 8}, "b": {"start": 22, "end": 28}}
    )
    assert compared.status_code == 200
    assert compared.json()["a"]["rhythm"]["mean_rr"] != compared.json()["b"]["rhythm"]["mean_rr"]
    assert client.patch(f"/api/ecg/{rid}", json={"filename": "Renamed demo"}).status_code == 200
    assert client.get("/api/ecg").json()[0]["filename"] == "Renamed demo"
    assert client.delete(f"/api/ecg/{rid}").status_code == 200
    assert client.get(f"/api/ecg/{rid}").status_code == 404


def test_malformed_irregular_duplicate_and_non_numeric(client):
    assert (
        client.post(
            "/api/ecg/upload", files={"file": ("bad.csv", b"time,ecg\n1,2,3", "text/csv")}
        ).status_code
        == 422
    )
    assert (
        client.post("/api/ecg/upload", files={"file": ("bad.pdf", b"pdf", "application/pdf")}).status_code
        == 415
    )
    raw, fs = SyntheticSource(duration=10).read()
    times = np.arange(len(raw)) / fs
    times[100] = times[99]
    _, response = upload_csv(client, times)
    assert response.status_code == 422
    assert "duplicate" in response.json()["detail"]
    times = np.arange(len(raw)) / fs
    times[100] += 0.001
    _, response = upload_csv(client, times)
    assert response.status_code == 422
    assert "Irregular sampling" in response.json()["detail"]


def test_decimation_bound_and_detail(client):
    r = client.post("/api/ecg/demo").json()
    rid = r["id"]
    coarse = client.get(f"/api/ecg/{rid}/signal?max_points=500").json()
    assert coarse["displayed_samples"] <= 500
    assert coarse["original_samples"] == 15000
    detailed = client.get(f"/api/ecg/{rid}/signal?start=1&end=2&max_points=500").json()
    assert detailed["displayed_samples"] == 251
    assert detailed["times"][0] == 1
    assert detailed["times"][-1] == 2


def test_emergency_guidance_without_provider(client):
    r = client.post("/api/ecg/demo").json()
    response = client.post(
        f"/api/ecg/{r['id']}/assistant", json={"message": "I have severe chest pain"}
    ).json()
    assert response["provider"] == "safety"
    assert "urgent medical help" in response["answer"]


def test_origin_and_cookie_security(client):
    response = client.get("/api/health")
    assert "HttpOnly" in response.headers.get("set-cookie", "")
    assert "SameSite=strict" in response.headers.get("set-cookie", "")
    assert client.post("/api/ecg/demo", headers={"Origin": "https://untrusted.example"}).status_code == 403
    assert response.headers["cache-control"] == "no-store"


def test_saved_region_slots_and_payload_limit(client):
    record = client.post("/api/ecg/demo").json()
    rid = record["id"]
    region = {"start": 2, "end": 8, "slot": "a"}
    response = client.post(f"/api/ecg/{rid}/regions", json=region)
    assert response.status_code == 200
    assert client.get(f"/api/ecg/{rid}").json()["regions"]["a"] == {"start": 2, "end": 8}
    response = client.post("/api/ecg/upload", content=b"", headers={"content-length": str(30 * 1024 * 1024)})
    assert response.status_code == 413


def test_old_beat_context_is_not_reused_after_reprocessing(client):
    record = client.post("/api/ecg/demo").json()
    rid = record["id"]
    first = client.post(f"/api/ecg/{rid}/assistant", json={"message": "Explain Beat 32", "demo_mode": True})
    assert first.status_code == 200
    config = record["analysis"]["processing_config"]
    config["highcut"] = 35
    assert client.post("/api/ecg/filter", json={"recording_id": rid, "config": config}).status_code == 200
    next_answer = client.post(
        f"/api/ecg/{rid}/assistant", json={"message": "Compare it with beat 31", "demo_mode": True}
    ).json()
    assert next_answer["context"]["selected_beat"]["index"] == 31
    assert next_answer["context"]["comparison"] is None


def test_worst_morphology_and_noise_questions_use_computed_context(client):
    record = client.post("/api/ecg/demo").json()
    rid = record["id"]
    expected = min(
        (b for b in record["analysis"]["beats"] if b["morphology_similarity"] is not None),
        key=lambda b: b["morphology_similarity"],
    )
    answer = client.post(
        f"/api/ecg/{rid}/assistant",
        json={"message": "Which beat differs most from average?", "demo_mode": True},
    ).json()
    assert answer["context"]["selected_beat"]["index"] == expected["index"]
    answer = client.post(
        f"/api/ecg/{rid}/assistant",
        json={"message": "Which part contains the most noise?", "demo_mode": True},
    ).json()
    expected_region = max(
        record["analysis"]["quality"]["severe_noise_regions"], key=lambda r: r["probability"]
    )
    selected = answer["context"]["selected_segment"]
    assert selected["start"] == expected_region["start"]
    assert selected["end"] == min(expected_region["end"], record["analysis"]["summary"]["duration"])
    assert selected["quality"]["quality_probability"] is None
    assert "does not change the native QDB class" in answer["answer"]
