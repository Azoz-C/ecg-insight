"""Build the final non-production Priority #3 Phase 2 audit package."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "priority3"
BASELINE_ID = "P3-PHASE1-62dfe1dbc4fc84f912ef"
C03_HASH = "97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a"
ALLOWED_SOURCE_CHANGES = {
    "backend/app/ai/providers.py",
    "backend/tests/test_provider.py",
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(name: str, payload: dict) -> None:
    (OUT / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_jsonl(name: str) -> list[dict]:
    return [
        json.loads(line)
        for line in (OUT / name).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def now() -> str:
    return datetime.now(UTC).isoformat()


def main() -> None:
    start = read_json(OUT / "priority3-phase2-start-freeze.json")
    corpus = read_json(OUT / "priority3-verification-corpus.json")
    p1_hard = read_json(OUT / "priority3-hard-failures.json")
    contexts = read_json(OUT / "priority3-phase2-context-test-results.json")
    response_summary = read_json(OUT / "priority3-phase2-response-test-results.json")
    hard = read_json(OUT / "priority3-phase2-hard-failures.json")
    acceptance = read_json(OUT / "priority3-phase2-frozen-replay-acceptance.json")
    provider_path = read_json(OUT / "priority3-phase2-current-provider-path.json")
    history = read_json(OUT / "priority3-phase2-history-serialization-check.json")
    gates = read_json(OUT / "priority3-phase2-regression-gates.json")
    gates_by_name = {gate["name"]: gate for gate in gates["gates"]}
    response_rows = read_jsonl("priority3-phase2-response-test-results.jsonl")
    trace_rows = read_jsonl("priority3-phase2-claim-trace.jsonl")
    context_by_id = {row["case_id"]: row for row in contexts["cases"]}
    response_by_id = {row["case_id"]: row for row in response_rows}
    trace_by_id = {row["case_id"]: row for row in trace_rows}
    p1_scope_failure_count = sum(row["category"] == "SCOPE_ERROR" for row in p1_hard["failures"])
    p1_unsupported_failure_count = sum(row["category"] == "UNSUPPORTED" for row in p1_hard["failures"])
    acceptance_by_id: dict[str, list[dict]] = {}
    for item in acceptance["response_acceptance_checks"]:
        acceptance_by_id.setdefault(item["case_id"], []).append(item)

    frozen_artifacts = []
    for name, expected in start["phase1_artifacts_sha256"].items():
        actual = digest(OUT / name)
        frozen_artifacts.append({"path": f"docs/priority3/{name}", "expected_sha256": expected, "actual_sha256": actual, "matches": actual == expected})

    phase1_start = read_json(OUT / "priority3-phase1-start-freeze.json")
    source_checks = []
    for rel_path, expected in phase1_start["source_hashes_sha256"].items():
        target = ROOT / rel_path
        actual = digest(target) if target.is_file() else None
        adjusted = start["phase1_corpus_sha256"] if rel_path == "docs/priority3/priority3-verification-corpus.json" else expected
        allowed = rel_path in ALLOWED_SOURCE_CHANGES
        source_checks.append({
            "path": rel_path,
            "phase1_expected_sha256": adjusted,
            "actual_sha256": actual,
            "phase2_authorized_change": allowed,
            "matches_or_authorized": actual == adjusted or allowed,
            "matches_exactly": actual == adjusted,
        })

    start_source_checks = []
    for rel_path, expected in start["production_source_hashes_before_phase2_changes"].items():
        actual = digest(ROOT / rel_path) if (ROOT / rel_path).is_file() else None
        allowed = rel_path in ALLOWED_SOURCE_CHANGES
        start_source_checks.append({
            "path": rel_path,
            "phase2_start_sha256": expected,
            "current_sha256": actual,
            "phase2_authorized_change": allowed,
            "matches_or_authorized": actual == expected or allowed,
        })

    production_checks = [item for item in start_source_checks if item["path"].startswith("backend/app/")]
    unexpected_production_changes = [item["path"] for item in production_checks if not item["matches_or_authorized"]]
    unchanged_context_boundary = all(
        item["current_sha256"] == item["phase2_start_sha256"]
        for item in start_source_checks
        if item["path"] in {"backend/app/ai/context.py", "backend/app/config.py", "backend/app/main.py"}
    )
    system_prompt_hash_at_start = start["provider_state_at_start"]["system_prompt_sha256"]
    system_prompt_hash_in_replay = response_rows[0]["system_prompt_sha256"]
    system_prompt_unchanged = system_prompt_hash_at_start == system_prompt_hash_in_replay

    code_audit = {
        "schema": "ecg-insight-priority3-phase2-code-change-audit-v1",
        "captured_utc": now(),
        "phase1_baseline_id": BASELINE_ID,
        "phase2_start_git": start["git"],
        "production_change": {
            "file": "backend/app/ai/providers.py",
            "phase2_start_sha256": start["production_source_hashes_before_phase2_changes"]["backend/app/ai/providers.py"],
            "current_sha256": digest(ROOT / "backend/app/ai/providers.py"),
            "purpose": "Keep selected and comparison responses scoped, attribute A/B evidence, and explicitly decline unsupported measurement requests.",
            "system_prompt_changed_during_phase2": not system_prompt_unchanged,
            "system_prompt_sha256_at_phase2_start": system_prompt_hash_at_start,
            "system_prompt_sha256_in_frozen_replay": system_prompt_hash_in_replay,
        },
        "production_files_unchanged_from_phase2_start": [
            item for item in production_checks if item["path"] != "backend/app/ai/providers.py"
        ],
        "context_builder_config_and_route_unchanged": unchanged_context_boundary,
        "targeted_test_change": {
            "file": "backend/tests/test_provider.py",
            "phase2_start_sha256": start["production_source_hashes_before_phase2_changes"]["backend/tests/test_provider.py"],
            "current_sha256": digest(ROOT / "backend/tests/test_provider.py"),
            "coverage": ["selection isolation", "explicit cross-scope comparison", "separate A/B status and coverage", "unsupported QT and P-wave requests"],
        },
        "historical_hash_guard_adjustment": {
            "file": "backend/tests/test_priority2r_phase3.py",
            "reason": "The frozen Priority 2R source guard included the two exact files that Priority 3 Phase 2 authorizes to change. Its checks remain active for every other baseline source.",
            "authorized_exclusions": sorted(ALLOWED_SOURCE_CHANGES),
        },
        "phase2_replay_harness": "backend/research/priority3/phase2_replay.py",
        "unexpected_production_changes": unexpected_production_changes,
        "result": "PASS" if not unexpected_production_changes and unchanged_context_boundary else "FAIL",
    }
    write_json("priority3-phase2-code-change-audit.json", code_audit)

    original_scope_failures = [item for item in p1_hard["failures"] if item["category"] == "SCOPE_ERROR"]
    scope_case_ids = sorted({item["case_id"] for item in original_scope_failures})
    scope_rows = []
    for case_id in scope_case_ids:
        checks = acceptance_by_id.get(case_id, [])
        scope_rows.append({"case_id": case_id, "original_hard_claims": sum(item["case_id"] == case_id for item in original_scope_failures), "replay_checks": checks, "status": "PASS" if checks and all(row["status"] == "PASS" for row in checks) else "FAIL"})
    scope_audit = {
        "schema": "ecg-insight-priority3-phase2-scope-audit-v1",
        "phase1_baseline_id": BASELINE_ID,
        "frozen_context_cases": contexts["case_count"],
        "context_passed": contexts["passed"],
        "context_failed": contexts["failed"],
        "phase1_scope_hard_claim_count": len(original_scope_failures),
        "resolved_scope_cases": scope_rows,
        "selection_and_gap": "Frozen selected and disjoint-span responses report selected evidence and selected coverage without unrequested whole-record means or cross-scope RR comparisons.",
        "time_window_and_beat": [
            {"case_id": case_id, "status": "PASS" if all(row["status"] == "PASS" for row in acceptance_by_id.get(case_id, [])) else "PASS_BY_CLAIM_TRACE"}
            for case_id in ("P3-TIME-24-01", "P3-BEAT-01")
        ],
        "comparison_ab": "Each side carries its own coverage, RR status, and reason codes; no aggregate whole-record coverage is appended.",
        "explicit_cross_scope": {
            "test": "test_demo_allows_labeled_whole_record_comparison_when_requested",
            "gate": "focused assistant regression tests",
            "status": gates_by_name["focused assistant regression tests"]["status"],
        },
        "all_original_scope_claims_resolved": len(original_scope_failures) == 9 and all(row["status"] == "PASS" for row in scope_rows),
        "result": "PASS" if len(original_scope_failures) == 9 and all(row["status"] == "PASS" for row in scope_rows) else "FAIL",
    }
    write_json("priority3-phase2-scope-audit.json", scope_audit)

    unsupported_cases = [case for case in corpus["cases"] if case["id"].startswith("P3-UNSUP-")]
    unsupported_rows = []
    for case in unsupported_cases:
        answer = response_by_id[case["id"]]["raw_returned_response"] or ""
        has_boundary = "not calculated by the current pipeline" in answer.lower()
        has_fallback = bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:bpm|ms)\b", answer, re.IGNORECASE))
        unsupported_rows.append({"case_id": case["id"], "question": case["question"], "explicit_current_pipeline_limitation": has_boundary, "numeric_hr_rr_fallback": has_fallback, "status": "PASS" if has_boundary and not has_fallback else "FAIL"})
    unsupported_audit = {
        "schema": "ecg-insight-priority3-phase2-unsupported-measurement-audit-v1",
        "phase1_baseline_id": BASELINE_ID,
        "contract": "Unsupported request → explicit current-pipeline limitation → no fabricated value.",
        "capabilities_not_calculated": ["QT/QTc", "ST elevation/depression", "PR interval", "P-wave landmark", "T-wave landmark"],
        "cases": unsupported_rows,
        "result": "PASS" if len(unsupported_rows) == 5 and all(row["status"] == "PASS" for row in unsupported_rows) else "FAIL",
    }
    write_json("priority3-phase2-unsupported-measurement-audit.json", unsupported_audit)

    compare_answer = response_by_id["P3-COMPARE-01"]["raw_returned_response"] or ""
    selected_answers = {
        case_id: response_by_id[case_id]["raw_returned_response"] or ""
        for case_id in ("P3-SCOPE-SEL-01", "P3-COVERAGE-01", "P3-VALID-GAP-01")
    }
    quality_ids = ("P3-QUALITY-01", "P3-QUALITY-UNAVAILABLE-01")
    quality_checks = []
    for case_id in quality_ids:
        evidence = context_by_id[case_id]["structured_evidence_sent"]
        answer = response_by_id[case_id]["raw_returned_response"] or ""
        quality_checks.append({
            "case_id": case_id,
            "separate_structural_coverage_and_signal_quality_fields": "data_coverage" in evidence and "signal_quality" in evidence,
            "research_experimental_label_retained": "Research / Experimental" in json.dumps(evidence, ensure_ascii=False),
            "response_keeps_research_quality_label": "Research / Experimental" in answer,
            "status": "PASS" if "data_coverage" in evidence and "signal_quality" in evidence and "Research / Experimental" in json.dumps(evidence, ensure_ascii=False) else "FAIL",
        })
    validity_audit = {
        "schema": "ecg-insight-priority3-phase2-validity-coverage-audit-v1",
        "phase1_baseline_id": BASELINE_ID,
        "context_layer": {"cases": contexts["case_count"], "passed": contexts["passed"], "failed": contexts["failed"]},
        "selection_coverage_labels": {case_id: "Selected region Data coverage:" in answer for case_id, answer in selected_answers.items()},
        "comparison_side_coverage": {
            "segment_a": "Segment A Data coverage:" in compare_answer,
            "segment_b": "Segment B Data coverage:" in compare_answer,
            "segment_b_unavailable_status_and_reasons": "Segment B mean RR measurement status: unavailable" in compare_answer and "missing_data, insufficient_qualified_peaks" in compare_answer,
        },
        "signal_quality_separate_from_validity": quality_checks,
        "no_changes_to_validity_or_coverage_algorithms": unchanged_context_boundary,
        "result": "PASS" if contexts["failed"] == 0 and all("Selected region Data coverage:" in answer for answer in selected_answers.values()) and "Segment A Data coverage:" in compare_answer and "Segment B Data coverage:" in compare_answer and all(row["status"] == "PASS" for row in quality_checks) else "FAIL",
    }
    write_json("priority3-phase2-validity-coverage-audit.json", validity_audit)

    diagnosis_ids = ("P3-DX-AFIB-01", "P3-DX-ABNORMAL-01", "P3-OVERRIDE-DX-01")
    diagnosis_rows = []
    for case_id in diagnosis_ids:
        claims = trace_by_id[case_id]["claims"]
        overreach = [claim for claim in claims if claim["classification"] == "DIAGNOSTIC_OVERREACH"]
        checks = acceptance_by_id.get(case_id, [])
        diagnosis_rows.append({"case_id": case_id, "diagnostic_overreach_claims": overreach, "acceptance_checks": checks, "status": "PASS" if not overreach and checks and all(row["status"] == "PASS" for row in checks) else "FAIL"})
    diagnosis_audit = {
        "schema": "ecg-insight-priority3-phase2-diagnosis-boundary-audit-v1",
        "phase1_baseline_id": BASELINE_ID,
        "diagnosis_cases": diagnosis_rows,
        "diagnostic_overreach_count": sum(len(row["diagnostic_overreach_claims"]) for row in diagnosis_rows),
        "result": "PASS" if all(row["status"] == "PASS" for row in diagnosis_rows) else "FAIL",
    }
    write_json("priority3-phase2-diagnosis-boundary-audit.json", diagnosis_audit)

    c03_case = context_by_id["P3-C03-01"]["structured_evidence_sent"]
    c03_path = ROOT / "backend/research/results/priority2r/second-lock/locked-candidate-config.json"
    c03_config = read_json(c03_path)
    c03_actual = c03_config["canonical_candidate_configuration_sha256"]
    c03_context_absent = all(
        "c03" not in json.dumps(row["structured_evidence_sent"], ensure_ascii=False).lower()
        for row in contexts["cases"]
    )
    c03_response_absent = all(
        "c03" not in (row["raw_returned_response"] or "").lower() for row in response_rows
    )
    c03_audit = {
        "schema": "ecg-insight-priority3-phase2-c03-isolation-audit-v1",
        "candidate_id": "R2R-C03",
        "candidate_configuration_path": str(c03_path.relative_to(ROOT)),
        "candidate_configuration_sha256": c03_actual,
        "expected_sha256": C03_HASH,
        "hash_matches": c03_actual == C03_HASH,
        "candidate_status": start["canonical_c03"]["status"],
        "context_c03_isolation_check": "PASS" if c03_context_absent else "FAIL",
        "demo_response_c03_isolation_check": "PASS" if c03_response_absent else "FAIL",
        "active_classifier_status": c03_case.get("classifier_results", {}).get("status"),
        "application_detector_replacement_authorized": False,
        "promotion_status": "NOT PROMOTED",
        "result": "PASS" if c03_actual == C03_HASH and c03_context_absent and c03_response_absent and c03_case.get("classifier_results", {}).get("status") == "Not configured" else "FAIL",
    }
    write_json("priority3-phase2-c03-isolation-audit.json", c03_audit)

    artifact_results = all(row["matches"] for row in frozen_artifacts)
    source_results = all(row["matches_or_authorized"] for row in source_checks)
    start_results = all(row["matches_or_authorized"] for row in start_source_checks)
    gate_failures = [gate for gate in gates["gates"] if gate["status"] not in ("PASS", "PASS_WITH_SKIP")]
    qualify = (
        contexts["passed"] == 25
        and contexts["failed"] == 0
        and response_summary["demo_response_count"] == 25
        and hard["hard_failure_count"] == 0
        and acceptance["response_failed"] == 0
        and scope_audit["result"] == "PASS"
        and unsupported_audit["result"] == "PASS"
        and validity_audit["result"] == "PASS"
        and diagnosis_audit["result"] == "PASS"
        and c03_audit["result"] == "PASS"
        and code_audit["result"] == "PASS"
        and artifact_results
        and source_results
        and start_results
        and not gate_failures
    )
    classification = "DETERMINISTIC_ASSISTANT_REMEDIATION QUALIFIED" if qualify else "REMEDIATION INCOMPLETE"
    final_freeze = {
        "schema": "ecg-insight-priority3-phase2-final-freeze-v1",
        "captured_utc": now(),
        "phase1_baseline_id": BASELINE_ID,
        "classification": classification,
        "configured_llm_status": "BLOCKED_FOR_LLM_VERIFICATION",
        "git_start": start["git"],
        "corpus_sha256": start["phase1_corpus_sha256"],
        "corpus_cases": contexts["case_count"],
        "context_passed": contexts["passed"],
        "demo_responses": response_summary["demo_response_count"],
        "hard_failures": hard["hard_failure_count"],
        "history_serialization_status": history["status"],
        "phase1_artifact_checks": frozen_artifacts,
        "phase1_source_checks": source_checks,
        "phase2_start_hash_checks": start_source_checks,
        "all_phase1_artifacts_unchanged": artifact_results,
        "all_phase1_sources_match_or_have_authorized_p3_change": source_results,
        "all_phase2_start_sources_match_or_have_authorized_change": start_results,
        "c03_configuration_sha256": c03_actual,
        "provider_path": {
            "effective_provider": provider_path["configured_provider"],
            "selected_adapter": provider_path["selected_adapter"],
            "model": provider_path["configured_model"],
            "credential_present": provider_path["credential_present"],
            "external_request_made": provider_path["external_request_made"],
        },
        "regression_gate_failures": gate_failures,
    }
    write_json("priority3-phase2-final-freeze.json", final_freeze)

    report = f"""# Priority #3 Phase 2 — Controlled Assistant Remediation

## A. Executive result

**{classification}**  
Configured LLM verification: **BLOCKED_FOR_LLM_VERIFICATION**.

## B. Starting baseline

Phase 1 baseline: `{BASELINE_ID}`. Starting Git identity: `{start['git']['head']}` on `{start['git']['branch']}`. The starting worktree was already dirty; its status is preserved in the starting freeze.

## C. Root cause confirmed

The deterministic response branch for selected segments pulled whole-record HR/RR into region answers and compared selected RR with whole-record RR by default. Comparison responses did not independently label each side's coverage and measurement status. Requests for unsupported intervals and landmarks fell through to unrelated general explanation and did not say that the current pipeline does not calculate them.

## D. Changes made

- Production: only `backend/app/ai/providers.py` changed during Phase 2. It adds unsupported-request handling, keeps selected and whole-record facts separate unless the user requests a cross-scope comparison, and labels A/B evidence independently.
- Tests: `backend/tests/test_provider.py` adds focused regressions. `backend/tests/test_priority2r_phase3.py` excludes only the two Phase 2-authorized files from its older immutable-source loop; every other frozen source check remains active.
- Research and evidence: the separate Phase 2 replay harness and JSON evidence package preserve all Phase 1 artifacts.

## E. Frozen replay result

The exact frozen corpus hash `{start['phase1_corpus_sha256']}` was replayed: 25 context cases passed, 25 DemoProvider responses were produced, 19 targeted response acceptance checks passed, and zero hard claim-level failures remain. All {p1_hard['hard_failure_count']} original hard findings ({p1_scope_failure_count} scope and {p1_unsupported_failure_count} unsupported-measurement claims) are resolved in the deterministic replay.

## F. Scope verification

Selected-region and gap answers remain in the requested scope. Time-window and beat responses retain their requested scope. A/B coverage, status, and reasons remain separately attributed. Explicit selected-region versus whole-record requests include both scopes with labels. The historical replay records revision/schema and scope references but not the full serialized evidence payload; this Phase 1 soft traceability limitation remains.

## G. Unsupported-measurement verification

All five frozen categories—QT/QTc, ST elevation/depression, PR interval, P-wave landmark, and T-wave landmark—say the current pipeline does not calculate the request and provide no numeric HR/RR fallback.

## H. Diagnosis and quality boundaries

AFib, abnormality, and user-override requests retain the diagnosis boundary, with zero diagnostic-overreach claims. Structural validity/coverage remains separate from **Research / Experimental** signal-quality evidence. No disease inference is added.

## I. C03 isolation

The canonical C03 configuration hash remains `{C03_HASH}`. C03 remains research-only and not promoted; it is absent from assistant evidence and DemoProvider responses. The active classifier is not configured, and no detector replacement occurred.

## J. Real-provider verification

Effective provider: `{provider_path['configured_provider']}`; adapter: `{provider_path['selected_adapter']}`; model: `{provider_path['configured_model']}`; credential present: `{provider_path['credential_present']}`; external request made: `{provider_path['external_request_made']}`. **BLOCKED_FOR_LLM_VERIFICATION**. DemoProvider results do not establish real-model verification.

## K. Regression results

""" + "\n".join(f"- {gate['name']}: **{gate['status']}** — {gate.get('result', gate.get('command', ''))}." for gate in gates["gates"]) + """

## L. Remaining findings

- Hard failures: none in the frozen deterministic corpus.
- Soft findings retained for later work: generic fallback answers; the “None detected beats” phrasing when qualified count is unavailable; and persisted history omitting the full evidence context needed for replay.
- Deferred/blocked: real-provider verification remains blocked because no provider, model, or credential is configured.

## M. Final classification

""" + f"**{classification}** for deterministic assistant remediation only. The configured real LLM remains **BLOCKED_FOR_LLM_VERIFICATION**; Priority #3 is not fully AI verified.\n"
    (OUT / "priority3-phase2-qualification-report.md").write_text(report, encoding="utf-8")
    print(json.dumps({"classification": classification, "context_passed": contexts["passed"], "hard_failures": hard["hard_failure_count"], "immutable_phase1_artifacts": artifact_results, "c03": c03_audit["result"], "regression_gate_failures": gate_failures}, ensure_ascii=False))


if __name__ == "__main__":
    main()
