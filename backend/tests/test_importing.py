import io

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.importing import configure_import, inspect_table
from app.models import ImportConfiguration
from app.processing.preprocessing import parse_table
from app.sources import SyntheticSource


def csv_bytes(columns, header=None):
    buffer = io.StringIO()
    np.savetxt(buffer, np.column_stack(columns), delimiter=",", header=header or "", comments="", fmt="%.12g")
    return buffer.getvalue().encode()


def upload(client, content):
    r = client.post("/api/ecg/upload", files={"file": ("research.csv", content, "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def test_rrest_headerless_104999_samples_selects_only_confirmed_ecg(client, monkeypatch):
    from app import main

    original_analyze = main.analyze
    received = []

    def observe(raw, fs, config, calibrated, **kwargs):
        received.append((raw.copy(), fs, calibrated))
        return original_analyze(raw, fs, config, calibrated, **kwargs)

    monkeypatch.setattr(main, "analyze", observe)
    n = 104999
    t = np.arange(n) / 500
    ppg = 0.4 + 0.25 * np.sin(2 * np.pi * 1.2 * t)
    ecg = np.exp(-0.5 * (((t + 0.4) % (1 / 1.2) - 0.4) / 0.012) ** 2)
    content = csv_bytes([ppg, ecg])
    data = upload(client, content)
    assert data["rows"] == n
    assert data["columns"] == data["numeric_columns"] == ["Column 1", "Column 2"]
    assert data["suggested_signal_column"] is None
    assert data["suggested_time_column"] is None
    assert data["estimated_sampling_rate"] is None
    assert all(2 <= len(c["preview_values"]) <= 602 for c in data["column_details"])
    for body in (
        {"upload_id": data["upload_id"]},
        {"upload_id": data["upload_id"], "signal_column": "Column 2"},
    ):
        assert client.post("/api/ecg/analyze", json=body).status_code == 422
    assert received == []
    r = client.post(
        "/api/ecg/analyze",
        json={"upload_id": data["upload_id"], "signal_column": "Column 2", "sampling_rate": 500},
    )
    assert r.status_code == 200, r.text
    record = r.json()
    assert len(received) == 1
    np.testing.assert_array_equal(received[0][0], parse_table(content)["Column 2"].to_numpy())
    assert received[0][1:] == (500, False)
    assert record["units"] == record["source_units"] == "Unknown"
    assert record["analysis"]["summary"]["duration"] == pytest.approx(209.998)
    assert record["import_configuration"]["sampling_rate_source"] == "user_entered"
    assert record["analysis"]["quality"]["extreme_amplitude_fraction"] is None
    assert record["analysis"]["summary"]["mean_hr"] == pytest.approx(72, abs=1)


@pytest.mark.parametrize(
    "header,unit,scale", [("time", "s", 1), ("time_ms", "ms", 1000), ("timestamp_us", "us", 1000000)]
)
def test_timestamp_units_and_detection(client, header, unit, scale):
    raw, fs = SyntheticSource(duration=8, fs=500, demo=False).read()
    data = upload(client, csv_bytes([np.arange(len(raw)) / fs * scale, raw], f"{header},ecg"))
    assert data["suggested_signal_column"] is None
    assert data["suggested_time_column"] == header
    if header == "time":
        assert data["estimated_sampling_rate"] is None  # Must confirm ambiguous units.
    else:
        assert data["estimated_sampling_rate"] == pytest.approx(500)
    r = client.post(
        "/api/ecg/analyze",
        json={
            "upload_id": data["upload_id"],
            "signal_column": "ecg",
            "time_column": header,
            "time_unit": unit,
            "sampling_rate": 500,
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["analysis"]["summary"]["sampling_rate"] == pytest.approx(500)
    assert r.json()["analysis"]["summary"]["duration"] == pytest.approx((len(raw) - 1) / fs)
    assert r.json()["import_configuration"]["sampling_rate_source"] == "timestamp_detected"


def test_every_signal_channel_is_available_and_header_is_preserved(client):
    t = np.arange(2000) / 500
    data = upload(client, csv_bytes([t, np.sin(t * 8), np.sin(t * 12)], "timestamp,lead1,lead2"))
    assert data["numeric_columns"] == ["timestamp", "lead1", "lead2"]
    assert data["suggested_signal_column"] is None
    frame = parse_table(csv_bytes([t, np.sin(t * 8), np.sin(t * 12)], "timestamp,lead1,lead2"))
    for lead in ["lead1", "lead2"]:
        raw, _, _, cfg = configure_import(
            frame,
            ImportConfiguration(
                signal_column=lead, time_column="timestamp", time_unit="s", sampling_rate=500
            ),
        )
        np.testing.assert_array_equal(raw, frame[lead])
        assert cfg.selected_signal_column == lead


@pytest.mark.parametrize("kind", ["irregular", "duplicates", "reversed", "missing"])
def test_bad_timestamps_warn_and_never_supply_an_estimate(client, kind):
    t = np.arange(2000) / 500
    if kind == "irregular":
        t[500] += 0.0005
    elif kind == "duplicates":
        t[500] = t[499]
    elif kind == "reversed":
        t[500] = t[498]
    else:
        t[500] = np.nan
    data = upload(client, csv_bytes([t, np.sin(np.arange(2000))], "time_ms,ecg"))
    assert data["estimated_sampling_rate"] is None
    assert data["column_details"][0]["warnings"]
    r = client.post(
        "/api/ecg/analyze",
        json={
            "upload_id": data["upload_id"],
            "signal_column": "ecg",
            "time_column": "time_ms",
            "time_unit": "s",
            "sampling_rate": 500,
            "override_sampling_rate": True,
        },
    )
    assert r.status_code == 422


def test_inspects_mixed_columns_missing_values_and_flat_signal():
    frame = parse_table(b"label,Lead I,flat\na,1,2\nb,,2\nc,3,2\nd,4,2\ne,5,2\n")
    data = inspect_table(frame, "id", "x.csv")
    assert data.numeric_columns == ["Lead I", "flat"]
    assert data.column_details[0].nonnumeric_values == 5
    assert data.column_details[1].missing_values == 1
    assert "Constant/flat" in data.column_details[2].warnings[0]


@pytest.mark.parametrize("fs", [None, 0, -1, 25, 10001])
def test_rate_must_be_explicit_and_supported(client, fs):
    data = upload(client, csv_bytes([np.sin(np.arange(2000)), np.cos(np.arange(2000))]))
    body = {"upload_id": data["upload_id"], "signal_column": "Column 2"}
    if fs is not None:
        body["sampling_rate"] = fs
    assert client.post("/api/ecg/analyze", json=body).status_code == 422


def test_reconfiguration_replaces_raw_fs_and_all_derived_results(client):
    lead1, _ = SyntheticSource(duration=15, fs=500, bpm=60, demo=False).read()
    lead2, _ = SyntheticSource(duration=15, fs=500, bpm=90, demo=False).read()
    content = csv_bytes([lead1, lead2], "PPG,ECG")
    data = upload(client, content)
    body = {"signal_column": "PPG", "sampling_rate": 500, "units": "Unknown"}
    first = client.post("/api/ecg/analyze", json={"upload_id": data["upload_id"], **body}).json()
    rid = first["id"]
    assert client.get(f"/api/ecg/{rid}/inspection").json()["columns"] == ["PPG", "ECG"]
    client.post(f"/api/ecg/{rid}/regions", json={"slot": "a", "start": 1, "end": 5})
    client.post(f"/api/ecg/{rid}/annotations", json={"start": 1, "end": 5, "title": "Old channel"})
    client.post(f"/api/ecg/{rid}/assistant", json={"message": "Explain beat 2", "demo_mode": True})
    body["signal_column"] = "ECG"
    response = client.post(f"/api/ecg/{rid}/configure", json=body)
    assert response.status_code == 200, response.text
    second = response.json()
    assert second["analysis"]["revision"] != first["analysis"]["revision"]
    assert second["analysis"]["summary"]["mean_hr"] == pytest.approx(90, abs=1)
    assert first["analysis"]["summary"]["mean_hr"] == pytest.approx(60, abs=1)
    assert second["annotations"] == [] and second["regions"] == {}
    assert client.get(f"/api/ecg/{rid}/conversation").json() == []
    raw = client.get(f"/api/ecg/{rid}/signal?start=0&end=2&max_points=20000").json()["raw"]
    np.testing.assert_array_equal(raw, parse_table(content)["ECG"].to_numpy()[:1001])
    body["sampling_rate"] = 250
    third = client.post(f"/api/ecg/{rid}/configure", json=body).json()
    assert third["analysis"]["summary"]["duration"] == 30
    assert third["analysis"]["summary"]["sampling_rate"] == 250
    assert third["analysis"]["summary"]["mean_hr"] == pytest.approx(45, abs=1)
    assert third["analysis"]["debug"]["coefficients"] != second["analysis"]["debug"]["coefficients"]
    assert third["analysis"]["rhythm"]["mean_rr"] == pytest.approx(
        second["analysis"]["rhythm"]["mean_rr"] * 2, abs=10
    )
    frequency = client.get(f"/api/ecg/{rid}/frequency").json()
    assert max(frequency["frequency"]) == pytest.approx(125)
    ai = client.post(
        f"/api/ecg/{rid}/assistant", json={"message": "Explain this recording", "demo_mode": True}
    ).json()
    assert ai["context"]["recording_summary"] == third["analysis"]["summary"]
    filtered = client.post(
        "/api/ecg/filter", json={"recording_id": rid, "config": third["analysis"]["processing_config"]}
    ).json()
    assert filtered["import_configuration"] == third["import_configuration"]
    assert filtered["analysis"]["summary"]["duration"] == 30
    assert client.get(f"/api/ecg/{rid}").json()["import_configuration"] == third["import_configuration"]


def test_timestamp_override_is_explicit_and_persisted(client):
    raw = np.sin(np.arange(4000))
    data = upload(client, csv_bytes([np.arange(4000) / 500, raw], "time,ecg"))
    body = {
        "upload_id": data["upload_id"],
        "signal_column": "ecg",
        "time_column": "time",
        "sampling_rate": 250,
    }
    assert client.post("/api/ecg/analyze", json=body).status_code == 422
    body["time_unit"] = "s"
    assert client.post("/api/ecg/analyze", json=body).status_code == 422
    body["override_sampling_rate"] = True
    result = client.post("/api/ecg/analyze", json=body).json()
    assert result["analysis"]["summary"]["duration"] == 16
    assert result["import_configuration"]["timestamp_duration"] == pytest.approx(7.998)
    assert result["import_configuration"]["sampling_rate_source"] == "user_entered"


def test_reconfigure_and_preview_require_ownership(client):
    from app.main import app

    data = upload(client, csv_bytes([np.sin(np.arange(2000))]))
    body = {"signal_column": "Column 1", "sampling_rate": 500}
    record = client.post("/api/ecg/analyze", json={"upload_id": data["upload_id"], **body}).json()
    pending = upload(client, csv_bytes([np.sin(np.arange(2000))]))
    with TestClient(app) as other:
        assert other.get(f"/api/ecg/uploads/{pending['upload_id']}/inspection").status_code == 404
        assert other.get(f"/api/ecg/{record['id']}/inspection").status_code == 404
        assert other.post(f"/api/ecg/{record['id']}/configure", json=body).status_code == 404


def test_failed_reconfiguration_leaves_existing_analysis_intact(client):
    values = np.sin(np.arange(2000))
    data = upload(client, csv_bytes([values]))
    body = {"signal_column": "Column 1", "sampling_rate": 500}
    original = client.post("/api/ecg/analyze", json={"upload_id": data["upload_id"], **body}).json()
    rid = original["id"]
    assert (
        client.post(f"/api/ecg/{rid}/configure", json={**body, "signal_column": "missing"}).status_code == 422
    )
    assert client.get(f"/api/ecg/{rid}").json() == original


def test_late_assistant_response_cannot_restore_old_context(client, monkeypatch):
    import anyio

    from app import main
    from app.models import AssistantResponse

    data = upload(client, csv_bytes([np.sin(np.arange(2000))]))
    body = {"signal_column": "Column 1", "sampling_rate": 500}
    record = client.post("/api/ecg/analyze", json={"upload_id": data["upload_id"], **body}).json()
    rid = record["id"]

    class DelayedProvider:
        async def answer(self, message, context, history):
            await anyio.to_thread.run_sync(
                lambda: client.post(f"/api/ecg/{rid}/configure", json={**body, "sampling_rate": 250})
            )
            return AssistantResponse(answer="Old measurements", provider="demo", context=context)

    monkeypatch.setattr(main, "provider", lambda _: DelayedProvider())
    response = client.post(f"/api/ecg/{rid}/assistant", json={"message": "Explain this recording"})
    assert response.status_code == 409
    assert client.get(f"/api/ecg/{rid}/conversation").json() == []


def test_duplicate_headers_rejected_and_initial_missing_value_is_not_a_header():
    with pytest.raises(ValueError, match="unique"):
        parse_table(b"ECG, ECG\n1,2\n3,4")
    frame = parse_table(b"NA,1\n2,3\n4,5\n6,7\n")
    assert list(frame) == ["Column 1", "Column 2"]
    assert len(frame) == 4
    assert np.isnan(frame.iloc[0, 0])
    single = parse_table(b"signal\n1\n\n3\n4\n")
    assert len(single) == 4
    assert np.isnan(single.iloc[1, 0])
