def test_delineation_route_is_additive_and_uses_requested_region(client, monkeypatch):
    from app import main

    record = client.post("/api/ecg/demo").json()
    observed = {}

    def fake_delineation(record_id, analysis, arrays, start, end, method):
        observed.update(
            record_id=record_id,
            revision=analysis.revision,
            start=start,
            end=end,
            method=method,
            has_qualified_signal="qualified_filtered" in arrays,
        )
        return {
            "experimental": True,
            "clinically_validated": False,
            "status": "unavailable",
            "reasons": ["test_fixture"],
            "beats": [],
        }

    monkeypatch.setattr(main, "delineate_region", fake_delineation)
    response = client.get(f"/api/ecg/{record['id']}/delineation?start=4&end=9")

    assert response.status_code == 200, response.text
    assert response.json()["experimental"] is True
    assert response.json()["clinically_validated"] is False
    assert observed == {
        "record_id": record["id"],
        "revision": record["analysis"]["revision"],
        "start": 4.0,
        "end": 9.0,
        "method": "dwt_cwt_onset",
        "has_qualified_signal": True,
    }


def test_delineation_route_returns_422_for_invalid_region(client):
    record = client.post("/api/ecg/demo").json()

    response = client.get(f"/api/ecg/{record['id']}/delineation?start=4&end=4")

    assert response.status_code == 422
