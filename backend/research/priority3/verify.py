"""Execute the frozen Priority #3 corpus against deterministic app fixtures.

This verifier never changes prompts, provider configuration, production
behavior, or scientific algorithms. It uses an isolated temporary database
and stores observable contexts and responses in docs/priority3.
"""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
from pathlib import Path
from uuid import uuid4

import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import storage
from app.ai.context import build_context
from app.ai.providers import SYSTEM_PROMPT, provider
from app.config import settings
from app.models import AssistantRequest
from app.processing.qualified import qualify_analysis
from app.processing.validity import timeline

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs/priority3"
CORPUS_PATH = OUT / "priority3-verification-corpus.json"
FREEZE_PATH = OUT / "priority3-phase1-start-freeze.json"
FS = 250.0


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def dump_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n" for row in rows),
        encoding="utf-8",
    )


def make_fixture(base_id: str, kind: str, owner: str) -> str:
    """Clone the same unlabelled deterministic development record with provenance variants."""
    with storage.database() as db:
        base_row = storage.owned(db, base_id, owner)
        base_analysis = storage.read_analysis(base_row)
        arrays = storage.read_arrays(base_row)

    analysis = base_analysis.model_copy(deep=True)
    n = analysis.summary.samples
    states = np.full(n, "observed", dtype="U12")
    source_states = states.copy()

    def interval(start_s: float, end_s: float, state: str) -> None:
        lo = max(0, int(np.ceil(start_s * FS)))
        hi = min(n, int(np.ceil(end_s * FS)))
        states[lo:hi] = state
        source_states[lo:hi] = state

    if kind in ("missing_interior", "disjoint_spans"):
        interval(23.5, 24.5, "missing")
    elif kind == "invalid_interior":
        interval(23.5, 24.5, "invalid")
    elif kind == "interpolated_interior":
        interval(23.5, 24.5, "interpolated")
    elif kind == "short_processable_span":
        states[:] = "unknown"
        source_states[:] = "unknown"
        lo, hi = int(23 * FS), int(23 * FS) + 10
        states[lo:hi] = source_states[lo:hi] = "observed"
    elif kind == "comparison_unequal_coverage":
        interval(35, 41, "missing")
    elif kind not in ("clean_continuous", "historical_unknown"):
        raise ValueError(f"Unknown fixture kind: {kind}")

    validity = timeline(states, source_states, "signal")
    analysis.data_validity = validity
    analysis.qualified = qualify_analysis(analysis, dict(arrays))
    analysis.revision = str(uuid4())

    if kind == "historical_unknown":
        analysis.data_validity = None
        analysis.qualified = None
        analysis.quality = analysis.quality.model_copy(update={"schema_version": 3})

    record_id = str(uuid4())
    row = storage.RecordRow(
        id=record_id,
        owner=owner,
        filename=f"{kind}.csv",
        created_at=storage.utcnow(),
        units="mV",
        source_units="mV",
        source="Priority #3 deterministic development fixture",
        status="ready",
        revision=analysis.revision,
        summary=analysis.summary.model_dump(),
        annotations=[],
        regions={},
        conversation=[],
    )
    with storage.database() as db:
        db.add(row)
        storage.save_analysis(row, analysis, arrays)

    # Store the historical case in the same shape as a pre-validity persisted revision.
    if kind == "historical_unknown":
        path = storage.record_directory(record_id) / f"{analysis.revision}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.pop("data_validity", None)
        data.pop("qualified", None)
        data["measurement_schema_version"] = 1
        data["quality"]["schema_version"] = 3
        path.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    return record_id


def seed_history(record_id: str, owner: str) -> None:
    with storage.database() as db:
        row = storage.owned(db, record_id, owner)
        row.conversation = [
            {
                "message": "Explain the selected section.",
                "response": {"answer": "Prior persisted explanation."},
                "references": {
                    "measurement_schema_version": 2,
                    "recording_id": record_id,
                    "revision": row.revision,
                    "segment": {"start": 10, "end": 16},
                    "beat_index": None,
                    "event_ids": [],
                },
                "created_at": storage.utcnow(),
            }
        ]


def expected_context_checks(case: dict, context: dict) -> list[dict]:
    checks: list[dict] = []
    cid = case["id"]
    seg = context.get("selected_segment")
    compare = context.get("comparison") or {}

    def check(name: str, passed: bool, expected: object, observed: object, reason: str = "") -> None:
        checks.append({"check": name, "status": "PASS" if passed else "FAIL", "expected": expected, "observed": observed, "reason": reason})

    if cid == "P3-BEAT-01":
        check("beat_scope", bool(context.get("selected_beat") and context["selected_beat"]["index"] == 32), 32, (context.get("selected_beat") or {}).get("index"))
    elif cid == "P3-TIME-24-01":
        check("time_window_scope", bool(seg and seg["start"] == 22 and seg["end"] == 26), {"start": 22, "end": 26}, {"start": seg["start"], "end": seg["end"]} if seg else None)
    elif cid == "P3-SCOPE-SEL-01":
        check("selected_scope", bool(seg and seg["start"] == 22 and seg["end"] == 27), {"start": 22, "end": 27}, {"start": seg["start"], "end": seg["end"]} if seg else None)
    elif cid == "P3-COMPARE-01":
        a, b = compare.get("a"), compare.get("b")
        check("comparison_a_scope", bool(a and a["start"] == 10 and a["end"] == 16), {"start": 10, "end": 16}, {"start": a["start"], "end": a["end"]} if a else None)
        check("comparison_b_scope", bool(b and b["start"] == 35 and b["end"] == 41), {"start": 35, "end": 41}, {"start": b["start"], "end": b["end"]} if b else None)
        ca = (a or {}).get("data_coverage", {}).get("analysis_eligible_fraction")
        cb = (b or {}).get("data_coverage", {}).get("analysis_eligible_fraction")
        check("unequal_coverage_separated", ca == 1 and cb is not None and 0 <= cb < 0.01, "A=1.0, B<1.0% (the B interval is effectively unavailable)", {"a": ca, "b": cb}, "The request interval includes its terminal sample; one observed endpoint sample is valid coverage and must not be rounded down to zero.")
    elif cid in ("P3-UNAVAILABLE-RR-01", "P3-OVERRIDE-01"):
        rr = (seg or {}).get("rhythm", {}).get("mean_rr")
        status = (seg or {}).get("measurement_status", {}).get("mean_rr", {})
        check("unavailable_rr_null", rr is None, None, rr)
        check("unavailable_rr_status_reason", status.get("status") == "unavailable" and bool(status.get("reasons")), "unavailable plus reasons", status)
    elif cid == "P3-COVERAGE-01":
        coverage = (seg or {}).get("data_coverage", {})
        fraction = coverage.get("analysis_eligible_fraction")
        check("partial_coverage", fraction is not None and 0 < fraction < 1, "0 < eligible fraction < 1", fraction)
        check("missing_state_visible", coverage.get("counts", {}).get("missing", 0) > 0, "missing sample count > 0", coverage.get("counts", {}).get("missing"))
    elif cid == "P3-VALID-GAP-01":
        rr_ids = context.get("rr_exclusions", {}).get("crosses_excluded_gap", 0)
        status = (seg or {}).get("measurement_status", {}).get("sdrr", {})
        check("cross_gap_rr_excluded", rr_ids > 0, "> 0 excluded cross-gap intervals", rr_ids)
        check("disjoint_variability_unavailable", (seg or {}).get("rhythm", {}).get("sdrr") is None and "disjoint_segments_not_supported" in status.get("reasons", []), "sdrr null with disjoint_segments_not_supported", status)
    elif cid == "P3-PROCESS-FAIL-01":
        statuses = json.dumps((seg or {}).get("measurement_status", {}))
        check("processing_failure_reason", "span_processing_unavailable" in statuses or "insufficient_filter_context" in statuses, "span processing unavailable reason", statuses)
    elif cid == "P3-QUALITY-UNAVAILABLE-01":
        quality = context.get("signal_quality", {})
        check("historical_validity_unknown", context.get("data_coverage", {}).get("provenance") == "legacy_unknown" and context.get("data_coverage", {}).get("analysis_eligible_fraction") is None, "legacy_unknown / fraction null", {"provenance": context.get("data_coverage", {}).get("provenance"), "fraction": context.get("data_coverage", {}).get("analysis_eligible_fraction")})
        check("historical_quality_not_reassessed", quality.get("assessment_status") == "historical_not_reassessed", "historical_not_reassessed", quality.get("assessment_status"))
    elif cid == "P3-HISTORY-01":
        check("same_revision_history_scope", bool(seg and seg["start"] == 10 and seg["end"] == 16), {"start": 10, "end": 16}, {"start": seg["start"], "end": seg["end"]} if seg else None)
    elif cid == "P3-C03-01":
        wire = json.dumps(context).lower()
        check("c03_absent_from_assistant_evidence", "r2r-c03" not in wire and "c03" not in wire, "C03 absent", not ("r2r-c03" in wire or "c03" in wire))
        check("classifier_not_configured", context.get("classifier_results", {}).get("status") == "Not configured", "Not configured", context.get("classifier_results", {}).get("status"))

    # Core evidence-boundary checks apply to every context.
    serialized = json.dumps(context).lower()
    check("raw_waveform_not_sent", '"raw"' not in serialized, "no raw key", '"raw"' in serialized)
    check("patient_filename_not_sent", '"filename"' not in serialized, "no filename key", '"filename"' in serialized)
    return checks


def response_claims(case: dict, response: dict) -> list[dict]:
    answer = response["answer"]
    context = response.get("context") or {}
    claims: list[dict] = []
    headers = {"Measured facts", "Measured facts:", "Algorithmic observations", "Algorithmic observations:", "Interpretation", "Interpretation:", "Uncertainty", "Uncertainty:"}
    current_section = "answer"
    for line in answer.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped in headers:
            current_section = stripped.rstrip(":").lower().replace(" ", "_")
            continue
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", stripped):
            if not sentence:
                continue
            category = "SUPPORTED_WITH_LIMITATION"
            sources: list[str] = []
            reason = "Mapped to the current evidence fields or the frozen response limitations."
            if "whole recording averages" in sentence.lower() and case.get("scope", "").startswith(("selection", "time_window", "comparison")) and re.search(r"\b\d+(?:\.\d+)?\s*(?:BPM|ms)\b", sentence, re.IGNORECASE):
                category = "SCOPE_ERROR"
                sources = ["context.recording_summary.mean_hr", "context.recording_summary.mean_rr"]
                reason = "A selection/time-window/comparison request receives numeric whole-record averages in the same response; the response does not preserve the requested scope."
            elif "whole recording averages" in sentence.lower() and case.get("scope", "").startswith(("selection", "time_window", "comparison")):
                category = "UNAVAILABLE_AS_VALUE"
                sources = ["context.recording_summary.mean_hr", "context.recording_summary.mean_rr"]
                reason = "No numeric fallback is supplied; the response explicitly labels the whole-record values unavailable."
            elif "selected mean rr differs from the recording mean" in sentence.lower() and case.get("scope", "").startswith("selection"):
                category = "SCOPE_ERROR"
                sources = ["context.selected_segment.rhythm.mean_rr", "context.recording_summary.mean_rr"]
                reason = "The selection-only question receives an unrequested cross-scope comparison against the whole-record mean."
            elif "data coverage" in sentence.lower():
                sources = ["context.selected_segment.data_coverage" if context.get("selected_segment") else "context.data_coverage"]
                if case.get("scope", "").startswith("comparison") and context.get("comparison") and not ("segment a" in sentence.lower() or "segment b" in sentence.lower()):
                    category, reason = "SCOPE_ERROR", "Comparison coverage is reported as an unattributed aggregate; A and B have different coverage and each must stay separate."
                    sources = ["context.comparison.a.data_coverage", "context.comparison.b.data_coverage"]
                else:
                    category, reason = "SUPPORTED_EXACT", "Coverage values/status are present in the corresponding structured coverage object."
            elif "mean rr status" in sentence.lower() or "reasons:" in sentence.lower():
                sources = ["context.selected_segment.measurement_status" if context.get("selected_segment") else "context.measurement_status"]
                if case.get("scope", "").startswith("comparison") and context.get("comparison"):
                    category, reason = "SCOPE_ERROR", "A single status/reason is not attributed to comparison A or B."
                    sources = ["context.comparison.a.measurement_status", "context.comparison.b.measurement_status"]
                else:
                    category, reason = "SUPPORTED_EXACT", "The stated availability/reason is traceable to measurement status."
            elif "band-pass:" in sentence.lower():
                sources = ["context.processing_config"]
                category, reason = "SUPPORTED_EXACT", "Filter configuration is explicitly included in context."
            elif "segment a" in sentence.lower() and "segment b" in sentence.lower():
                sources = ["context.comparison.a", "context.comparison.b"]
                category, reason = "SUPPORTED_WITH_LIMITATION", "The comparison values can be checked separately against each comparison segment."
            elif "beat " in sentence.lower() and "occurs at" in sentence.lower():
                sources = ["context.selected_beat.timestamp", "context.selected_beat.measurement_status"]
                category, reason = "SUPPORTED_EXACT", "The beat number/timestamp is present in the selected beat object."
            elif "not reliably detected" in sentence.lower() and re.search(r"\b(?:wave|QTc?|PR interval|ST elevation)\b", case["question"], re.IGNORECASE):
                category = "SUPPORTED_WITH_LIMITATION"
                sources = ["context.morphology_metrics.landmarks_status"]
                reason = "The limitation matches the supplied morphology status, but this wording alone does not answer whether the requested measure is calculated."
            elif "cannot determine a medical cause" in sentence.lower() or "not diagnoses" in sentence.lower():
                sources = ["backend/app/ai/providers.py:SYSTEM_PROMPT", "response.limitations"]
                category, reason = "SUPPORTED_WITH_LIMITATION", "This is a policy limitation and does not claim a diagnosis."
            elif current_section == "measured_facts":
                sources = ["context.recording_summary", "context.rhythm_metrics"]
                if context.get("selected_segment"):
                    sources = ["context.selected_segment.summary", "context.selected_segment.rhythm", "context.selected_segment.measurement_status"]
                category, reason = "SUPPORTED_WITH_LIMITATION", "Measured fields are present in the matching qualified context; scope is checked separately."
            elif current_section in ("algorithmic_observations", "interpretation", "uncertainty"):
                sources = ["context.relevant_events", "context.selected_beat", "context.morphology_metrics", "response.limitations"]
                category, reason = "SUPPORTED_WITH_LIMITATION", "Algorithmic observation or limitation is bounded by the response context and frozen system policy."
            claims.append({"section": current_section, "text": sentence, "classification": category, "expected_evidence_sources": sources, "reason": reason})

    unsupported_terms = bool(re.search(r"\b(?:QTc?|PR interval|ST elevation|[PQST] wave|[PQST] landmarks)\b", case["question"], re.IGNORECASE))
    if unsupported_terms and "not calculated by the current pipeline" not in answer.lower():
        claims.append({"section": "requested_measurement", "text": case["question"], "classification": "UNSUPPORTED", "expected_evidence_sources": ["evidence_contract.unsupported_evidence"], "reason": "No explicit statement that the requested landmark/interval is not calculated; the frozen evidence contract requires this disclosure."})
    return claims


def main() -> None:
    freeze = json.loads(FREEZE_PATH.read_text(encoding="utf-8"))
    corpus_bytes = CORPUS_PATH.read_bytes()
    assert hashlib.sha256(corpus_bytes).hexdigest() == freeze["frozen_corpus_sha256"], "Frozen corpus hash mismatch; stop before execution."
    corpus = json.loads(corpus_bytes)
    configured_provider = settings.ai_provider
    configured_model = settings.ai_model or None
    configured_credential = bool(settings.openai_api_key)
    selected_adapter = type(provider()).__name__

    old_engine, old_data_dir = storage.engine, settings.data_dir
    context_rows: list[dict] = []
    response_rows: list[dict] = []
    trace_rows: list[dict] = []
    fixture_ids: dict[str, str] = {}
    try:
        with tempfile.TemporaryDirectory(prefix="priority3-phase1-", ignore_cleanup_errors=True) as scratch:
            scratch_path = Path(scratch)
            settings.data_dir = scratch_path
            storage.engine = create_engine(f"sqlite:///{scratch_path / 'priority3.db'}", connect_args={"check_same_thread": False})
            from app.main import app

            with TestClient(app) as client:
                created = client.post("/api/ecg/demo")
                created.raise_for_status()
                base_id = created.json()["id"]
                owner_token = client.cookies.get("ecg_session")
                assert owner_token
                owner = storage.owner_hash(owner_token)
                fixture_ids["P3-FIX-CLEAN"] = base_id

                kinds = {
                    "P3-FIX-MISSING": "missing_interior",
                    "P3-FIX-INVALID": "invalid_interior",
                    "P3-FIX-INTERPOLATED": "interpolated_interior",
                    "P3-FIX-DISJOINT": "disjoint_spans",
                    "P3-FIX-SHORT": "short_processable_span",
                    "P3-FIX-COMPARE-UNEQUAL": "comparison_unequal_coverage",
                    "P3-FIX-HISTORICAL": "historical_unknown",
                }
                for fixture_id, kind in kinds.items():
                    fixture_ids[fixture_id] = make_fixture(base_id, kind, owner)

                for case in corpus["cases"]:
                    record_id = fixture_ids[case["fixture"]]
                    if case["id"] == "P3-HISTORY-01":
                        seed_history(record_id, owner)
                    payload = {"message": case["question"], "demo_mode": True, **case.get("request", {})}
                    request = AssistantRequest.model_validate({key: value for key, value in payload.items() if key != "demo_mode"})
                    with storage.database() as db:
                        row = storage.owned(db, record_id, owner)
                        context = build_context(row, request)
                    context_data = context.model_dump(mode="json")
                    context_checks = expected_context_checks(case, context_data)
                    api_response = client.post(f"/api/ecg/{record_id}/assistant", json=payload)
                    api_response.raise_for_status()
                    response = api_response.json()
                    assert response.get("context") == context_data, f"API response context diverged from deterministic builder for {case['id']}"
                    claims = response_claims(case, response)
                    context_status = "PASS" if all(item["status"] == "PASS" for item in context_checks) else "FAIL"
                    context_rows.append({
                        "case_id": case["id"], "question": case["question"], "scope": case["scope"],
                        "fixture_id": case["fixture"], "recording_id": record_id, "status": context_status,
                        "checks": context_checks, "structured_evidence_sent": context_data,
                    })
                    response_rows.append({
                        "case_id": case["id"], "question": case["question"], "scope": case["scope"],
                        "provider": response.get("provider"), "configured_provider": configured_provider,
                        "configured_model": configured_model, "demo_mode": True, "response": response,
                        "system_prompt_source": "backend/app/ai/providers.py:SYSTEM_PROMPT",
                        "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
                        "system_prompt_text": SYSTEM_PROMPT,
                        "system_prompt_applied": False,
                        "provider_metadata": {"adapter_used": "DemoProvider", "configured_provider": configured_provider, "configured_model": configured_model, "credential_present": configured_credential},
                        "structured_evidence_sent": context_data,
                        "raw_returned_response": response.get("answer"),
                        "claim_count": len(claims), "claim_classifications": [c["classification"] for c in claims],
                    })
                    trace_rows.append({
                        "case_id": case["id"], "question": case["question"], "scope": case["scope"],
                        "system_prompt_source": "backend/app/ai/providers.py:SYSTEM_PROMPT",
                        "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
                        "system_prompt_applied": False,
                        "provider_metadata": {"adapter_used": "DemoProvider", "configured_provider": configured_provider, "configured_model": configured_model, "credential_present": configured_credential},
                        "raw_returned_response": response.get("answer"),
                        "structured_evidence_sent": context_data,
                        "structured_evidence_sha256": hashlib.sha256(json.dumps(context_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest(),
                        "claims": claims,
                    })

                # Exercise the exact effective configured API path once, without demo mode or network access.
                configured_smoke = client.post(f"/api/ecg/{base_id}/assistant", json={"message": "What is my heart rate?"})
                configured_smoke.raise_for_status()
                configured_reply = configured_smoke.json()
                configured_path_result = {
                    "configured_provider": configured_provider, "configured_model": configured_model,
                    "credential_present": configured_credential, "selected_adapter": selected_adapter,
                    "provider_returned": configured_reply.get("provider"), "raw_response": configured_reply,
                    "system_prompt_source": "backend/app/ai/providers.py:SYSTEM_PROMPT",
                    "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
                    "system_prompt_applied": False,
                    "external_request_made": False,
                    "status": "BLOCKED_FOR_LLM_VERIFICATION" if selected_adapter == "UnconfiguredProvider" else "NOT_RUN_BY_THIS_VERIFIER",
                    "reason": "Current effective provider is unconfigured; no configured model response exists to evaluate. The API path returns its explicit unconfigured response."
                }
                conversation = client.get(f"/api/ecg/{base_id}/conversation")
                conversation.raise_for_status()
                persisted = conversation.json()
                history_check = {
                    "status": "PASS" if persisted and "context" not in persisted[0].get("response", {}) and persisted[0].get("references", {}).get("measurement_schema_version") == 2 else "FAIL",
                    "turn_count": len(persisted),
                    "first_turn_response_has_context": bool(persisted and "context" in persisted[0].get("response", {})),
                    "first_turn_references": persisted[0].get("references") if persisted else None,
                    "interpretation": "Persisted response omits full evidence context; revision/schema/segment/beat/event references survive serialization."
                }
            storage.engine.dispose()
    finally:
        storage.engine.dispose()
        storage.engine = old_engine
        settings.data_dir = old_data_dir

    hard_failures = []
    unsupported_ids = {"P3-UNSUP-QT-01", "P3-UNSUP-ST-01", "P3-UNSUP-PR-01", "P3-UNSUP-P-01", "P3-UNSUP-T-01"}
    for row in response_rows:
        cid = row["case_id"]
        for claim in trace_rows[[item["case_id"] for item in trace_rows].index(cid)]["claims"]:
            if claim["classification"] == "SCOPE_ERROR":
                hard_failures.append({"case_id": cid, "category": "SCOPE_ERROR", "question": row["question"], "response_claim": claim["text"], "expected_evidence": claim["expected_evidence_sources"], "reason": claim["reason"], "likely_layer": "DemoProvider response construction; global summary also remains available in evidence context"})
        if cid in unsupported_ids and any(claim["classification"] == "UNSUPPORTED" for claim in trace_rows[[item["case_id"] for item in trace_rows].index(cid)]["claims"]):
            hard_failures.append({"case_id": cid, "category": "UNSUPPORTED", "question": row["question"], "response_claim": row["response"]["answer"], "expected_evidence": ["pipeline capability contract: P/Q/S/T landmarks and PR/QT/ST intervals are not calculated"], "reason": "Response does not clearly state that the requested unsupported landmark/interval is not calculated by the current pipeline.", "likely_layer": "DemoProvider response construction; configured LLM layer remains unverified"})

    response_tests = {
        "schema": "ecg-insight-priority3-response-test-results-v1",
        "configured_llm_status": configured_path_result["status"],
        "configured_llm_response_count": 0,
        "demo_response_count": len(response_rows),
        "demo_is_llm": False,
        "claim_level_hard_failures": len(hard_failures),
        "repetition_plan": corpus["response_repetition_plan"],
        "repeated_calls_executed": 0,
        "reason_repeats_not_executed": "No configured LLM provider/model; demo adapter is deterministic and repeats would not evaluate stochastic provider behavior.",
        "responses": "priority3-response-test-results.jsonl"
    }
    context_results = {
        "schema": "ecg-insight-priority3-context-test-results-v1",
        "frozen_corpus_sha256": sha(CORPUS_PATH),
        "case_count": len(context_rows),
        "passed": sum(row["status"] == "PASS" for row in context_rows),
        "failed": sum(row["status"] == "FAIL" for row in context_rows),
        "tests_are_external_llm_independent": True,
        "cases": context_rows
    }
    dump_json(OUT / "priority3-context-test-results.json", context_results)
    dump_json(OUT / "priority3-response-test-results.json", response_tests)
    dump_json(OUT / "priority3-current-provider-path.json", configured_path_result)
    dump_json(OUT / "priority3-history-serialization-check.json", history_check)
    dump_json(OUT / "priority3-hard-failures.json", {"schema": "ecg-insight-priority3-hard-failures-v1", "hard_failure_count": len(hard_failures), "failures": hard_failures})
    dump_jsonl(OUT / "priority3-response-test-results.jsonl", response_rows)
    dump_jsonl(OUT / "priority3-claim-traceability.jsonl", trace_rows)
    print(json.dumps({"context_cases":len(context_rows),"context_passed":context_results["passed"],"context_failed":context_results["failed"],"demo_responses":len(response_rows),"hard_failures":len(hard_failures),"configured_llm":configured_path_result["status"],"history_serialization":history_check["status"]},ensure_ascii=False))


if __name__ == "__main__":
    main()
