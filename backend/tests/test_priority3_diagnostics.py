import asyncio
import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine, text

from research.priority3.diagnostics import ProviderDiagnosticsCapture, cleanup_sqlite_database


class MockResponse:
    def __init__(self, status_code, payload, headers=None):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


METADATA = {
    "provider": "openai",
    "adapter": "OpenAICompatibleProvider",
    "model": "gpt-6-luna",
    "reasoning_effort": "medium",
    "endpoint": "https://api.openai.com/v1",
    "credential_present": True,
    "system_prompt_sha256": "5b5ff2a74b29081fe24ee32c874738b1e6dd03d672b6286e4ae79bdb911f02ac",
}


async def capture_response(tmp_path, response, body=None):
    artifact = tmp_path / "provider.json"
    capture = ProviderDiagnosticsCapture(artifact, METADATA)

    async def original_post(*args, **kwargs):
        return response

    wrapped = capture.wrap_post(original_post)
    await wrapped(
        "https://api.openai.com/v1/chat/completions?api_key=sk-proj-DO_NOT_STORE",
        json=body or {
            "model": "gpt-6-luna",
            "reasoning_effort": "medium",
            "max_completion_tokens": 1400,
            "messages": [{"role": "user", "content": "synthetic"}],
        },
        timeout=45,
        headers={"Authorization": "Bearer sk-proj-DO_NOT_STORE"},
    )
    return json.loads(artifact.read_text(encoding="utf-8")), capture


@pytest.mark.parametrize(
    ("status", "error", "expected"),
    [
        (401, {"type": "invalid_request_error", "code": "invalid_api_key", "message": "Invalid API key sk-proj-DO_NOT_STORE"}, "LLM_AUTHENTICATION_FAILED"),
        (403, {"type": "permission_error", "code": "project_forbidden", "message": "Project permission denied"}, "LLM_AUTHORIZATION_FAILED"),
        (403, {"type": "permission_error", "code": "model_not_found", "message": "Model access denied"}, "LLM_MODEL_ACCESS_FAILED"),
        (404, {"type": "invalid_request_error", "code": "model_not_found", "message": "The model gpt-6-luna was not found"}, "LLM_MODEL_ACCESS_FAILED"),
        (400, {"type": "invalid_request_error", "code": "unsupported_parameter", "message": "Unsupported parameter reasoning_effort"}, "LLM_REQUEST_CONTRACT_FAILED"),
        (429, {"type": "rate_limit_error", "code": "rate_limit_exceeded", "message": "Rate limit reached"}, "LLM_RATE_LIMITED"),
        (429, {"type": "insufficient_quota", "code": "insufficient_quota", "message": "Billing quota exceeded"}, "LLM_QUOTA_OR_BILLING_BLOCKED"),
    ],
)
def test_provider_http_errors_are_classified_and_scrubbed(tmp_path, status, error, expected):
    headers = {
        "x-request-id": "req-test-123",
        "set-cookie": "session=DO_NOT_STORE",
        "openai-project": "secret-project-header",
        "retry-after": "2",
    }
    record, capture = asyncio.run(capture_response(tmp_path, MockResponse(status, {"error": error}, headers)))
    serialized = json.dumps(record)
    assert record["classification"] == expected
    assert record["provider_http_status"] == status
    assert record["provider_request_id"] == "req-test-123"
    assert record["safe_response_headers"] == {"x-request-id": "req-test-123", "retry-after": "2"}
    assert "DO_NOT_STORE" not in serialized
    assert "secret-project-header" not in serialized
    assert "Authorization" not in serialized
    assert record["external_request_count"] == 1
    assert capture.external_request_count == 1


def test_transport_timeout_is_retained(tmp_path):
    artifact = tmp_path / "provider.json"
    capture = ProviderDiagnosticsCapture(artifact, METADATA)

    async def original_post(*args, **kwargs):
        raise httpx.ConnectTimeout("Connect timed out to https://api.openai.com/v1?api_key=sk-proj-DO_NOT_STORE")

    async def call():
        with pytest.raises(httpx.ConnectTimeout):
            await capture.wrap_post(original_post)("https://api.openai.com/v1/chat/completions", json={}, timeout=45)

    asyncio.run(call())
    record = json.loads(artifact.read_text(encoding="utf-8"))
    assert record["classification"] == "LLM_PROVIDER_CONNECTIVITY_FAILED"
    assert record["adapter_exception_class"] == "ConnectTimeout"
    assert "DO_NOT_STORE" not in json.dumps(record)


def test_success_metadata_is_persisted_without_response_body(tmp_path):
    db_path = tmp_path / "success.sqlite"
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE smoke (id INTEGER PRIMARY KEY)"))
    record, capture = asyncio.run(capture_response(
        tmp_path,
        MockResponse(
            200,
            {
                "id": "chatcmpl-test-123",
                "model": "gpt-6-luna",
                "choices": [{"message": {"content": "LLM_PROVIDER_CONNECTED"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 4, "total_tokens": 15},
            },
            {"x-request-id": "req-success-123"},
        ),
    ))
    assert record["classification"] == "UPSTREAM_RESPONSE_RECEIVED"
    assert record["provider_http_status"] == 200
    assert record["provider_response_id"] == "chatcmpl-test-123"
    assert record["finish_reason"] == "stop"
    assert record["usage"] == {"prompt_tokens": 11, "completion_tokens": 4, "total_tokens": 15}
    assert record["response_shape_valid"] is True
    assert record["response_content_nonempty"] is True
    assert "LLM_PROVIDER_CONNECTED" not in json.dumps(record)
    assert capture.external_request_count == 1
    cleanup = cleanup_sqlite_database(engine, db_path, tmp_path / "cleanup-success.json")
    assert cleanup["cleanup_status"] == "PASS"
    assert not db_path.exists()
    assert json.loads((tmp_path / "provider.json").read_text(encoding="utf-8"))["usage"]["total_tokens"] == 15


def test_success_status_with_unparseable_payload_is_retained_as_parse_failure(tmp_path):
    record, _ = asyncio.run(capture_response(tmp_path, MockResponse(200, ValueError("not JSON"))))
    assert record["classification"] == "LLM_RESPONSE_PARSING_FAILED"
    assert record["response_parsing_error_class"] == "ValueError"


def test_capture_survives_sqlite_cleanup_failure_and_cleanup_is_separate(tmp_path):
    db_path = tmp_path / "smoke.sqlite"
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE smoke (id INTEGER PRIMARY KEY)"))
        connection.execute(text("INSERT INTO smoke (id) VALUES (1)"))

    _, capture = asyncio.run(capture_response(tmp_path, MockResponse(401, {"error": {"code": "invalid_api_key", "message": "Rejected"}})))
    provider_path = tmp_path / "provider.json"
    cleanup_path = tmp_path / "cleanup.json"

    def locked_delete(path: Path):
        raise PermissionError("simulated Windows SQLite file lock")

    cleanup = cleanup_sqlite_database(engine, db_path, cleanup_path, remove_file=locked_delete)
    assert cleanup["cleanup_status"] == "FAIL"
    assert cleanup["cleanup_exception_class"] == "PermissionError"
    assert json.loads(provider_path.read_text(encoding="utf-8"))["classification"] == "LLM_AUTHENTICATION_FAILED"
    assert json.loads(cleanup_path.read_text(encoding="utf-8"))["cleanup_status"] == "FAIL"
    assert capture.external_request_count == 1
    engine.dispose()
    db_path.unlink(missing_ok=True)


def test_sqlite_connections_are_disposed_before_successful_cleanup(tmp_path):
    db_path = tmp_path / "success.sqlite"
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE smoke (id INTEGER PRIMARY KEY)"))
    artifact = tmp_path / "provider.json"
    from research.priority3.diagnostics import atomic_write_json

    atomic_write_json(artifact, {"classification": "LLM_RESPONSE_PARSING_FAILED"})
    cleanup = cleanup_sqlite_database(engine, db_path, tmp_path / "cleanup-success.json")
    assert cleanup["cleanup_status"] == "PASS"
    assert not db_path.exists()
    assert json.loads(artifact.read_text(encoding="utf-8"))["classification"] == "LLM_RESPONSE_PARSING_FAILED"


def test_application_route_persists_provider_diagnostics_before_cleanup(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import storage
    from app.config import settings
    from app.main import app

    database_path = tmp_path / "route.sqlite"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(storage, "engine", engine)
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "ai_provider", "openai")
    monkeypatch.setattr(settings, "ai_model", "gpt-6-luna")
    monkeypatch.setattr(settings, "ai_reasoning_effort", "medium")
    monkeypatch.setattr(settings, "openai_api_key", "test-only-not-a-real-credential")
    artifact_path = tmp_path / "provider.json"
    capture = ProviderDiagnosticsCapture(artifact_path, METADATA)
    calls = []

    async def mock_post(client, url, *args, **kwargs):
        calls.append({"url": url, "timeout": client.timeout})
        request = httpx.Request("POST", url)
        return httpx.Response(
            401,
            json={"error": {"type": "authentication_error", "code": "invalid_api_key", "message": "Rejected test credential"}},
            headers={"x-request-id": "req-route-test"},
            request=request,
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", capture.wrap_post(mock_post))
    with TestClient(app) as client:
        created = client.post("/api/ecg/demo")
        assert created.status_code == 200
        response = client.post(
            f"/api/ecg/{created.json()['id']}/assistant",
            json={"message": "Provide a brief status."},
        )
        assert response.status_code == 200
        assert response.json()["provider"] == "error"

    provider_record = json.loads(artifact_path.read_text(encoding="utf-8"))
    assert provider_record["classification"] == "LLM_AUTHENTICATION_FAILED"
    assert provider_record["provider_http_status"] == 401
    assert provider_record["adapter_exception_class"] == "httpx.HTTPStatusError"
    assert provider_record["provider_request_id"] == "req-route-test"
    contract = provider_record["request_contract"]
    assert contract["timeout_seconds"] == 45
    assert contract["model"] == "gpt-6-luna"
    assert contract["reasoning_effort"] == "medium"
    assert contract["max_completion_tokens"] == 1400
    assert contract["temperature_present"] is False
    assert contract["top_p_present"] is False
    assert contract["top_logprobs_present"] is False
    assert contract["logprobs_present"] is False
    assert contract["max_tokens_present"] is False
    assert calls and capture.external_request_count == 1

    def locked_delete(path):
        raise PermissionError("simulated Windows SQLite file lock")

    cleanup = cleanup_sqlite_database(engine, database_path, tmp_path / "cleanup.json", remove_file=locked_delete)
    assert cleanup["cleanup_status"] == "FAIL"
    assert json.loads(artifact_path.read_text(encoding="utf-8"))["classification"] == "LLM_AUTHENTICATION_FAILED"
    assert json.loads((tmp_path / "cleanup.json").read_text(encoding="utf-8"))["cleanup_exception_class"] == "PermissionError"
    engine.dispose()
    database_path.unlink(missing_ok=True)
