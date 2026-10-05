"""Fail-closed, secret-scrubbed diagnostics for the Priority 3A smoke harness.

This module is research/verification tooling. It observes the application's
existing HTTPX call without changing the provider request or production route.
The diagnostic JSON is committed atomically immediately after the provider
response (or transport exception), before the route returns to SQLite teardown.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx
from sqlalchemy.exc import SQLAlchemyError

_SAFE_RESPONSE_HEADERS = {
    "x-request-id",
    "request-id",
    "openai-request-id",
    "retry-after",
    "x-ratelimit-limit-requests",
    "x-ratelimit-remaining-requests",
    "x-ratelimit-reset-requests",
    "x-ratelimit-limit-tokens",
    "x-ratelimit-remaining-tokens",
    "x-ratelimit-reset-tokens",
}
_SECRET_PATTERNS = (
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+"),
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"(?i)\b(api[_ -]?key|authorization|access[_ -]?token|secret)\s*[:=]\s*[^\s,;]+"),
    re.compile(r"(?i)\b(cookie|set-cookie)\s*[:=]\s*[^\r\n]+"),
)
_URL_PATTERN = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)
_TEXT_LIMIT = 1200


def _sanitize_url(value: Any) -> str | None:
    if value is None:
        return None
    try:
        parsed = urlsplit(str(value))
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return None
        host = parsed.hostname
        if parsed.port:
            host = f"{host}:{parsed.port}"
        return urlunsplit((parsed.scheme, host, parsed.path, "", ""))
    except (TypeError, ValueError):
        return None


def sanitize_text(value: Any, limit: int = _TEXT_LIMIT) -> str | None:
    """Keep useful provider wording while removing common credential forms."""
    if value is None:
        return None
    text = str(value)
    text = _URL_PATTERN.sub(lambda match: _sanitize_url(match.group(0)) or "[URL REDACTED]", text)
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text[:limit]


def _safe_string(value: Any, limit: int = 160) -> str | None:
    if value is None or not isinstance(value, (str, int, float, bool)):
        return None
    return sanitize_text(value, limit)


def _safe_usage(value: Any) -> dict[str, int] | None:
    if not isinstance(value, dict):
        return None
    allowed = ("prompt_tokens", "completion_tokens", "total_tokens", "input_tokens", "output_tokens")
    result = {key: value[key] for key in allowed if isinstance(value.get(key), int) and not isinstance(value.get(key), bool)}
    return result or None


def _error_fields(payload: Any) -> tuple[str | None, str | None, str | None, str | None]:
    if not isinstance(payload, dict):
        return None, None, None, None
    error = payload.get("error", payload)
    if not isinstance(error, dict):
        return None, None, _safe_string(error), None
    return (
        _safe_string(error.get("type")),
        _safe_string(error.get("code")),
        sanitize_text(error.get("message")),
        _safe_string(error.get("param")),
    )


def classify_http_failure(status: int, error_type: str | None, error_code: str | None, message: str | None) -> str:
    """Map retained HTTP evidence to the narrowest supported provider result."""
    evidence = " ".join(item or "" for item in (error_type, error_code, message)).lower()
    if status == 401:
        return "LLM_AUTHENTICATION_FAILED"
    model_error = any(term in evidence for term in ("model_not_found", "model not found", "model access", "model is not available", "does not have access to model"))
    if model_error:
        return "LLM_MODEL_ACCESS_FAILED"
    if status == 403:
        return "LLM_AUTHORIZATION_FAILED"
    if status == 404:
        return "LLM_REQUEST_CONTRACT_FAILED"
    if status == 429:
        if any(term in evidence for term in ("insufficient_quota", "billing", "quota", "credits", "hard limit")):
            return "LLM_QUOTA_OR_BILLING_BLOCKED"
        return "LLM_RATE_LIMITED"
    if 400 <= status < 500:
        return "LLM_REQUEST_CONTRACT_FAILED"
    if status >= 500:
        return "LLM_PROVIDER_CONNECTIVITY_FAILED"
    return "LLM_RESPONSE_PARSING_FAILED"


def _classify_transport(exc: BaseException) -> str:
    if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError, httpx.ProxyError)):
        return "LLM_PROVIDER_CONNECTIVITY_FAILED"
    if isinstance(exc, httpx.HTTPError):
        return "LLM_PROVIDER_CONNECTIVITY_FAILED"
    return "DIAGNOSTIC_CAPTURE_FAILED"


def _request_contract(body: Any, timeout_seconds: float | None) -> dict[str, Any]:
    body = body if isinstance(body, dict) else {}
    return {
        "model": _safe_string(body.get("model")),
        "reasoning_effort": _safe_string(body.get("reasoning_effort")),
        "max_completion_tokens": body.get("max_completion_tokens") if isinstance(body.get("max_completion_tokens"), int) else None,
        "temperature_present": "temperature" in body,
        "top_p_present": "top_p" in body,
        "top_logprobs_present": "top_logprobs" in body,
        "logprobs_present": "logprobs" in body,
        "max_tokens_present": "max_tokens" in body,
        "timeout_seconds": timeout_seconds if isinstance(timeout_seconds, (int, float)) else None,
        "request_body_recorded": False,
        "authorization_header_recorded": False,
    }


def atomic_write_json(path: str | Path, value: dict[str, Any]) -> None:
    """Write and fsync a JSON artifact, then atomically replace its target."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd, temporary_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, target)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise


class ProviderDiagnosticsCapture:
    """Wrap the application's existing AsyncClient.post and persist before return."""

    def __init__(self, path: str | Path, metadata: dict[str, Any]):
        self.path = Path(path)
        self.metadata = {
            "provider": _safe_string(metadata.get("provider")),
            "adapter": _safe_string(metadata.get("adapter")),
            "model": _safe_string(metadata.get("model")),
            "reasoning_effort": _safe_string(metadata.get("reasoning_effort")),
            "sanitized_endpoint": _sanitize_url(metadata.get("endpoint")),
            "credential_present": bool(metadata.get("credential_present")),
            "system_prompt_sha256": _safe_string(metadata.get("system_prompt_sha256")),
        }
        self.external_request_count = 0
        self.last_record: dict[str, Any] | None = None
        self.persistence_error: str | None = None

    def _persist(self, record: dict[str, Any]) -> None:
        self.last_record = record
        try:
            atomic_write_json(self.path, record)
        except Exception as exc:  # keep a sanitized in-memory signal for the verifier
            self.persistence_error = type(exc).__name__
            raise

    def wrap_post(self, original_post: Callable[..., Any]) -> Callable[..., Any]:
        async def observed_post(*args: Any, **kwargs: Any):
            self.external_request_count += 1
            started = time.perf_counter()
            timestamp = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            request_url = kwargs.get("url")
            client_obj = None
            if args and hasattr(args[0], "timeout"):
                client_obj = args[0]
                if request_url is None and len(args) > 1:
                    request_url = args[1]
            elif request_url is None and args:
                request_url = args[0]
            timeout_obj = kwargs.get("timeout", getattr(client_obj, "timeout", None))
            timeout_value = timeout_obj if isinstance(timeout_obj, (int, float)) else None
            if timeout_value is None and hasattr(timeout_obj, "read"):
                timeout_value = getattr(timeout_obj, "read", None)
            record: dict[str, Any] = {
                "schema": "ecg-insight-priority3-provider-diagnostic-capture-v1",
                "request_timestamp_utc": timestamp,
                **self.metadata,
                "sanitized_request_endpoint": _sanitize_url(request_url) or self.metadata["sanitized_endpoint"],
                "external_request_count": self.external_request_count,
                "request_contract": _request_contract(kwargs.get("json"), timeout_value),
                "provider_http_status": None,
                "provider_request_id": None,
                "provider_error_type": None,
                "provider_error_code": None,
                "provider_error_message": None,
                "safe_response_headers": {},
                "finish_reason": None,
                "usage": None,
                "latency_ms": None,
                "adapter_exception_class": None,
                "response_parsing_error_class": None,
                "response_received": False,
                "response_shape_valid": None,
                "response_content_nonempty": None,
                "provider_response_body_recorded": False,
                "classification": "PENDING_PROVIDER_RESULT",
                "persistence_order": "persisted inside HTTPX wrapper before returning/raising to the application route",
            }
            try:
                response = await original_post(*args, **kwargs)
            except httpx.HTTPError as exc:
                response = getattr(exc, "response", None)
                record["adapter_exception_class"] = type(exc).__name__
                record["provider_error_message"] = sanitize_text(exc)
                record["classification"] = _classify_transport(exc)
                if response is not None:
                    self._apply_response(record, response)
                record["latency_ms"] = round((time.perf_counter() - started) * 1000, 3)
                self._persist(record)
                raise
            except Exception as exc:
                record["adapter_exception_class"] = type(exc).__name__
                record["provider_error_message"] = sanitize_text(exc)
                record["classification"] = _classify_transport(exc)
                record["latency_ms"] = round((time.perf_counter() - started) * 1000, 3)
                self._persist(record)
                raise
            self._apply_response(record, response)
            record["latency_ms"] = round((time.perf_counter() - started) * 1000, 3)
            self._persist(record)
            return response

        return observed_post

    @staticmethod
    def _apply_response(record: dict[str, Any], response: Any) -> None:
        record["response_received"] = True
        status = getattr(response, "status_code", None)
        record["provider_http_status"] = status if isinstance(status, int) else None
        headers = getattr(response, "headers", {}) or {}
        safe_headers = {}
        for key, value in headers.items():
            lowered = str(key).lower()
            if lowered in _SAFE_RESPONSE_HEADERS:
                safe_headers[lowered] = sanitize_text(value, 200)
        record["safe_response_headers"] = safe_headers
        record["provider_request_id"] = next(
            (safe_headers[name] for name in ("x-request-id", "openai-request-id", "request-id") if safe_headers.get(name)),
            None,
        )
        try:
            payload = response.json()
        except (ValueError, TypeError, AttributeError) as exc:
            record["response_parsing_error_class"] = type(exc).__name__
            record["adapter_exception_class"] = type(exc).__name__ if not (isinstance(status, int) and status >= 400) else "httpx.HTTPStatusError"
            record["classification"] = (
                classify_http_failure(status, None, None, None)
                if isinstance(status, int) and status >= 400
                else "LLM_RESPONSE_PARSING_FAILED"
            )
            return
        if isinstance(status, int) and status >= 400:
            record["adapter_exception_class"] = "httpx.HTTPStatusError"
            error_type, error_code, message, param = _error_fields(payload)
            record["provider_error_type"] = error_type
            record["provider_error_code"] = error_code
            record["provider_error_message"] = message
            record["provider_error_param"] = param
            record["classification"] = classify_http_failure(status, error_type, error_code, message)
            record["usage"] = _safe_usage(payload.get("usage")) if isinstance(payload, dict) else None
            return
        record["usage"] = _safe_usage(payload.get("usage")) if isinstance(payload, dict) else None
        choices = payload.get("choices") if isinstance(payload, dict) else None
        first = choices[0] if isinstance(choices, list) and choices else None
        message = first.get("message") if isinstance(first, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        shape_valid = isinstance(first, dict) and isinstance(message, dict) and isinstance(content, str)
        record["response_shape_valid"] = bool(shape_valid)
        record["response_content_nonempty"] = bool(content.strip()) if isinstance(content, str) else False
        record["provider_response_id"] = _safe_string(payload.get("id")) if isinstance(payload, dict) else None
        record["provider_returned_model"] = _safe_string(payload.get("model")) if isinstance(payload, dict) else None
        record["finish_reason"] = _safe_string(first.get("finish_reason")) if isinstance(first, dict) else None
        if not shape_valid:
            if not isinstance(payload, dict):
                parse_error = "TypeError"
            elif "choices" not in payload:
                parse_error = "KeyError"
            elif not isinstance(choices, list):
                parse_error = "TypeError"
            elif not choices:
                parse_error = "IndexError"
            elif (
                not isinstance(first, dict)
                or "message" not in first
                or not isinstance(message, dict)
                or "content" not in message
            ):
                parse_error = "KeyError"
            else:
                parse_error = "TypeError"
            record["response_parsing_error_class"] = parse_error
            record["adapter_exception_class"] = parse_error
        record["classification"] = "UPSTREAM_RESPONSE_RECEIVED" if shape_valid else "LLM_RESPONSE_PARSING_FAILED"


def cleanup_sqlite_database(
    engine: Any,
    database_path: str | Path,
    audit_path: str | Path,
    remove_file: Callable[[Path], Any] | None = None,
) -> dict[str, Any]:
    """Dispose pooled SQLite handles before deletion and audit cleanup separately."""
    path = Path(database_path)
    audit: dict[str, Any] = {
        "schema": "ecg-insight-priority3-diagnostics-cleanup-audit-v1",
        "database_path_recorded": False,
        "engine_dispose_attempted": True,
        "engine_dispose_status": "PASS",
        "cleanup_status": "PASS",
        "cleanup_exception_class": None,
        "provider_evidence_preservation": "provider artifact is already atomically persisted independently of this cleanup step",
    }
    try:
        engine.dispose()
    except (SQLAlchemyError, OSError, RuntimeError) as exc:
        audit["engine_dispose_status"] = "FAIL"
        audit["cleanup_exception_class"] = type(exc).__name__
    try:
        if remove_file is None:
            path.unlink(missing_ok=True)
        else:
            remove_file(path)
    except (OSError, RuntimeError) as exc:
        audit["cleanup_status"] = "FAIL"
        audit["cleanup_exception_class"] = type(exc).__name__
    atomic_write_json(audit_path, audit)
    return audit

