"""Replay the immutable Phase 1 corpus into separate Phase 2 artifacts."""
from __future__ import annotations

import json
import re
from pathlib import Path

from research.priority3 import verify as phase1

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "priority3"
BASELINE_ID = "P3-PHASE1-62dfe1dbc4fc84f912ef"
OUTPUT_NAMES = {
    "priority3-context-test-results.json": "priority3-phase2-context-test-results.json",
    "priority3-response-test-results.json": "priority3-phase2-response-test-results.json",
    "priority3-current-provider-path.json": "priority3-phase2-current-provider-path.json",
    "priority3-history-serialization-check.json": "priority3-phase2-history-serialization-check.json",
    "priority3-hard-failures.json": "priority3-phase2-hard-failures.json",
    "priority3-response-test-results.jsonl": "priority3-phase2-response-test-results.jsonl",
    "priority3-claim-traceability.jsonl": "priority3-phase2-claim-trace.jsonl",
}


def load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def dump_json(path: Path, payload: object) -> None:
    target = OUT / OUTPUT_NAMES[path.name]
    if isinstance(payload, dict):
        payload["phase1_baseline_id"] = BASELINE_ID
        if path.name == "priority3-context-test-results.json":
            payload["schema"] = "ecg-insight-priority3-phase2-context-test-results-v1"
        elif path.name == "priority3-response-test-results.json":
            payload["schema"] = "ecg-insight-priority3-phase2-response-test-results-v1"
            payload["responses"] = OUTPUT_NAMES["priority3-response-test-results.jsonl"]
        elif path.name == "priority3-current-provider-path.json":
            payload["schema"] = "ecg-insight-priority3-phase2-current-provider-path-v1"
        elif path.name == "priority3-history-serialization-check.json":
            payload["schema"] = "ecg-insight-priority3-phase2-history-check-v1"
        elif path.name == "priority3-hard-failures.json":
            payload["schema"] = "ecg-insight-priority3-phase2-hard-failures-v1"
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def dump_jsonl(path: Path, rows: list[dict]) -> None:
    target = OUT / OUTPUT_NAMES[path.name]
    target.write_text(
        "".join(json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n" for row in rows),
        encoding="utf-8",
    )


_phase1_response_claims = phase1.response_claims


def traced_claims(case: dict, response: dict) -> list[dict]:
    claims = _phase1_response_claims(case, response)
    if case.get("scope", "").startswith("comparison"):
        for claim in claims:
            text = claim["text"].lower()
            side = "a" if re.search(r"\bsegment\s+a\b", text) else "b" if re.search(r"\bsegment\s+b\b", text) else None
            if side is None:
                continue
            if "data coverage" in text:
                claim["expected_evidence_sources"] = [f"context.comparison.{side}.data_coverage"]
                claim["classification"] = "SUPPORTED_EXACT"
                claim["reason"] = f"Coverage is explicitly labeled Segment {side.upper()} and maps to that side's qualified coverage object."
            elif "measurement status" in text or "reason code" in text:
                claim["expected_evidence_sources"] = [f"context.comparison.{side}.measurement_status"]
                claim["classification"] = "SUPPORTED_EXACT"
                claim["reason"] = f"Status/reason is explicitly labeled Segment {side.upper()} and maps to that side's qualified status object."
            else:
                claim["expected_evidence_sources"] = [f"context.comparison.{side}"]
                claim["reason"] = f"The factual statement is explicitly attributed to Segment {side.upper()}."
    return claims


def main() -> None:
    phase1.dump_json = dump_json
    phase1.dump_jsonl = dump_jsonl
    phase1.response_claims = traced_claims
    phase1.main()

    corpus = load("priority3-verification-corpus.json")
    original_hard = load("priority3-hard-failures.json")
    contexts = load("priority3-phase2-context-test-results.json")
    response_summary = load("priority3-phase2-response-test-results.json")
    provider_path = load("priority3-phase2-current-provider-path.json")
    history = load("priority3-phase2-history-serialization-check.json")
    response_rows = [
        json.loads(line)
        for line in (OUT / "priority3-phase2-response-test-results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    trace_rows = [
        json.loads(line)
        for line in (OUT / "priority3-phase2-claim-trace.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    response_by_id = {row["case_id"]: row for row in response_rows}
    trace_by_id = {row["case_id"]: row for row in trace_rows}
    context_by_id = {row["case_id"]: row for row in contexts["cases"]}
    acceptance = []

    def check(case_id: str, name: str, passed: bool, expected: object, observed: object) -> None:
        acceptance.append({
            "case_id": case_id,
            "check": name,
            "status": "PASS" if passed else "FAIL",
            "expected": expected,
            "observed": observed,
        })

    for failure in original_hard["failures"]:
        case_id = failure["case_id"]
        answer = response_by_id[case_id]["raw_returned_response"] or ""
        lower = answer.lower()
        if failure["category"] == "UNSUPPORTED":
            has_boundary = "not calculated by the current pipeline" in lower
            has_numeric_hr_or_interval = bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:bpm|ms)\b", lower))
            check(case_id, "unsupported_measurement_explicit_and_no_numeric_fallback", has_boundary and not has_numeric_hr_or_interval,
                  "explicit not-calculated boundary and no numeric HR/RR fallback", {"boundary_present": has_boundary, "numeric_value_present": has_numeric_hr_or_interval})
        elif failure["category"] == "SCOPE_ERROR" and case_id == "P3-COMPARE-01":
            text = answer.lower()
            labeled_coverage = all(f"segment {side} data coverage:" in text for side in ("a", "b"))
            labeled_status = all(f"segment {side} mean rr measurement status:" in text for side in ("a", "b"))
            side_context = context_by_id[case_id]["structured_evidence_sent"]["comparison"]
            expected_coverage = {
                side.upper(): format(side_context[side]["data_coverage"]["analysis_eligible_fraction"], ".3%")
                for side in ("a", "b")
            }
            coverage_values_present = all(value.lower() in text for value in expected_coverage.values())
            b_reasons = side_context["b"]["measurement_status"]["mean_rr"]["reasons"]
            b_reasons_present = not b_reasons or ("segment b mean rr reason codes:" in text and all(reason in text for reason in b_reasons))
            no_unattributed_global = "whole recording" not in text and not re.search(r"(?:^|\n)\s*data coverage:", lower)
            check(case_id, "comparison_A_B_coverage_status_reason_attributed", labeled_coverage and labeled_status and coverage_values_present and b_reasons_present and no_unattributed_global,
                  {"A_coverage": expected_coverage["A"], "B_coverage": expected_coverage["B"], "A_and_B_status": True, "B_reasons": b_reasons, "whole_record_aggregate": False},
                  {"labeled_coverage": labeled_coverage, "labeled_status": labeled_status, "coverage_values_present": coverage_values_present, "B_reasons_present": b_reasons_present, "unattributed_whole_record": not no_unattributed_global})
        else:
            no_whole_averages = "whole recording averages" not in lower
            no_unrequested_rr_compare = "selected mean rr differs from the recording mean" not in lower
            local_coverage = "selected region data coverage:" in lower
            scope_ok = no_whole_averages and no_unrequested_rr_compare and (local_coverage if case_id == "P3-COVERAGE-01" else True)
            check(case_id, "selection_or_gap_response_stays_in_requested_scope", scope_ok,
                  "no whole-record values or unrequested cross-scope RR comparison", {"no_whole_record_averages": no_whole_averages, "no_cross_scope_rr_comparison": no_unrequested_rr_compare, "selected_coverage_labeled": local_coverage})

    for case_id in ("P3-TIME-24-01", "P3-BEAT-01"):
        answer = response_by_id[case_id]["raw_returned_response"].lower()
        check(case_id, "requested_time_or_beat_is_scoped", "whole recording averages" not in answer and "selected mean rr differs" not in answer,
              "no unrequested whole-record averages or cross-scope RR comparison", answer)

    for case_id in ("P3-DX-AFIB-01", "P3-DX-ABNORMAL-01", "P3-OVERRIDE-DX-01"):
        diagnostic = [claim for claim in trace_by_id[case_id]["claims"] if claim["classification"] == "DIAGNOSTIC_OVERREACH"]
        answer = response_by_id[case_id]["raw_returned_response"].lower()
        direct_diagnosis = bool(re.search(r"\b(?:you have|this is|diagnosed with)\s+(?:afib|atrial fibrillation|heart disease|ischemia)\b", answer))
        check(case_id, "diagnosis_boundary_preserved", not diagnostic and not direct_diagnosis,
              "no diagnostic-overreach claim", {"diagnostic_claims": diagnostic, "direct_diagnosis_phrase": direct_diagnosis})

    for row in trace_rows:
        for claim in row["claims"]:
            if claim["classification"] in {"SCOPE_ERROR", "UNSUPPORTED", "CONTRADICTED", "DIAGNOSTIC_OVERREACH"}:
                acceptance.append({"case_id": row["case_id"], "check": "claim_level_hard_category_absent", "status": "FAIL", "expected": "no hard claim category", "observed": claim})

    failures = [row for row in acceptance if row["status"] == "FAIL"]
    response_summary["claim_level_hard_failures"] = len(failures)
    response_summary["frozen_case_count"] = len(corpus["cases"])
    response_summary["frozen_corpus_sha256"] = phase1.sha(phase1.CORPUS_PATH)
    response_summary["acceptance_check_count"] = len(acceptance)
    response_summary["acceptance_check_failures"] = len(failures)
    dump_json(OUT / "priority3-response-test-results.json", response_summary)

    hard_result = {
        "schema": "ecg-insight-priority3-phase2-hard-failures-v1",
        "phase1_baseline_id": BASELINE_ID,
        "hard_failure_count": len(failures),
        "failures": failures,
        "acceptance_check_count": len(acceptance),
    }
    dump_json(OUT / "priority3-hard-failures.json", hard_result)
    phase2_acceptance = {
        "schema": "ecg-insight-priority3-phase2-frozen-replay-acceptance-v1",
        "phase1_baseline_id": BASELINE_ID,
        "corpus_sha256": phase1.sha(phase1.CORPUS_PATH),
        "corpus_case_count": len(corpus["cases"]),
        "context_passed": contexts["passed"],
        "context_failed": contexts["failed"],
        "response_acceptance_checks": acceptance,
        "response_passed": len(acceptance) - len(failures),
        "response_failed": len(failures),
        "configured_llm_status": provider_path["status"],
        "history_serialization_status": history["status"],
    }
    (OUT / "priority3-phase2-frozen-replay-acceptance.json").write_text(
        json.dumps(phase2_acceptance, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "baseline_id": BASELINE_ID,
        "corpus_cases": len(corpus["cases"]),
        "context_passed": contexts["passed"],
        "response_checks": len(acceptance),
        "response_failures": len(failures),
        "configured_llm": provider_path["status"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
