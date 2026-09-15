import asyncio
import json

import httpx

from app.ai.providers import OpenAICompatibleProvider
from app.config import settings
from app.models import AssistantContext


def test_structured_provider_filters_fabricated_links_and_sends_no_raw_arrays(client, monkeypatch):
    record = client.post("/api/ecg/demo").json()
    rid = record["id"]
    reply = client.post(
        f"/api/ecg/{rid}/assistant", json={"message": "Explain Beat 2", "demo_mode": True}
    ).json()
    context = AssistantContext.model_validate(reply["context"])
    captured = {}

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, headers, json):
            captured.update(json)
            body = {
                "answer": "The supplied beat occurs at the measured timestamp.",
                "referenced_beats": [2, 999999],
                "referenced_regions": [{"start": 999, "end": 1000, "label": "Invented region"}],
            }
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={"choices": [{"message": {"content": __import__("json").dumps(body)}}]},
            )

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(settings, "ai_model", "test-model")
    monkeypatch.setattr(settings, "ai_provider", "local")
    result = asyncio.run(OpenAICompatibleProvider().answer("Explain", context, []))
    assert result.referenced_beats == [2]
    assert result.referenced_regions == []
    sent = json.loads(captured["messages"][-1]["content"])["ecg_context"]
    assert "raw" not in sent and "filename" not in sent


def test_provider_failure_is_an_explicit_recoverable_response(client, monkeypatch):
    record = client.post("/api/ecg/demo").json()
    monkeypatch.setattr(settings, "ai_provider", "local")
    monkeypatch.setattr(settings, "ai_model", "test-model")

    async def broken(self, *args):
        raise httpx.ConnectError("Private upstream error")

    monkeypatch.setattr(OpenAICompatibleProvider, "answer", broken)
    response = client.post(f"/api/ecg/{record['id']}/assistant", json={"message": "Explain"})
    assert response.status_code == 200
    assert response.json()["provider"] == "error"
    assert "Private upstream error" not in response.text
