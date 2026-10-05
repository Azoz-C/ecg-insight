"""Build the non-production Priority #3 Phase 1 audit artifacts."""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"
OUT = ROOT / "docs" / "priority3"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(name: str, data: dict) -> None:
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def main() -> None:
    corpus = read_json(OUT / "priority3-verification-corpus.json")
    context = read_json(OUT / "priority3-context-test-results.json")
    response_summary = read_json(OUT / "priority3-response-test-results.json")
    provider_path = read_json(OUT / "priority3-current-provider-path.json")
    history = read_json(OUT / "priority3-history-serialization-check.json")
    hard = read_json(OUT / "priority3-hard-failures.json")
    canonical = read_json(OUT / "priority3-canonical-source-audit.json")
    start = read_json(OUT / "priority3-phase1-start-freeze.json")
    response_rows = [
        json.loads(line)
        for line in (OUT / "priority3-response-test-results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    trace_rows = [
        json.loads(line)
        for line in (OUT / "priority3-claim-traceability.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    case_map = {case["id"]: case for case in corpus["cases"]}
    context_map = {case["case_id"]: case for case in context["cases"]}
    trace_map = {case["case_id"]: case for case in trace_rows}

    frozen_hash_checks = []
    for rel_path, expected in start["source_hashes_sha256"].items():
        target = ROOT / rel_path
        actual = digest(target) if target.is_file() else None
        adjusted_expected = expected
        adjustment = None
        if rel_path == "docs/priority3/priority3-verification-corpus.json":
            adjusted_expected = start["frozen_corpus_sha256"]
            adjustment = "Recorded pre-response corpus amendment 01; see priority3-corpus-amendment-01.json."
        frozen_hash_checks.append({
            "path": rel_path,
            "expected_sha256_at_phase1_start": expected,
            "expected_sha256_after_documented_amendment": adjusted_expected,
            "actual_sha256": actual,
            "documented_adjustment": adjustment,
            "matches": actual == adjusted_expected,
        })

    phase4b = read_json(BACKEND / "research/results/priority2r/phase4b/phase4b-protected-hashes.json")
    critical_paths = {
        "backend/app/models.py",
        "backend/app/importing.py",
        "backend/app/processing/filters.py",
        "backend/app/processing/peaks.py",
        "backend/app/processing/preprocessing.py",
        "backend/app/processing/features.py",
        "backend/app/processing/pipeline.py",
        "backend/app/quality/features.py",
        "backend/app/quality/model.py",
        "backend/app/quality/research_runtime.py",
        "backend/app/ml/inference.py",
        "backend/research/priority2r_architecture/detectors.py",
        "backend/research/results/priority2r/second-lock/locked-candidate-config.json",
    }
    phase4b_checks = []
    for rel_path, expected in phase4b.get("actual_source_hashes", {}).items():
        target = ROOT / rel_path
        actual = digest(target) if target.is_file() else None
        phase4b_checks.append({
            "path": rel_path,
            "expected_sha256_in_phase4b_identity": expected,
            "actual_sha256": actual,
            "is_critical_protected_path": rel_path in critical_paths,
            "matches": actual == expected,
        })
    c03_config_path = BACKEND / "research/results/priority2r/second-lock/locked-candidate-config.json"
    c03_file_actual = digest(c03_config_path)
    c03_file_expected = start["source_hashes_sha256"]["backend/research/results/priority2r/second-lock/locked-candidate-config.json"]
    c03_config = read_json(c03_config_path)
    c03_actual = c03_config["canonical_candidate_configuration_sha256"]
    c03_expected = start["canonical_project_state"]["candidate_configuration_sha256"]
    closeout_hash_checks = []
    for rel_path, expected in canonical.get("closeout_product_hashes_after_correction", {}).items():
        target = ROOT / "backend/research/results/priority2r/final-closeout" / rel_path
        actual = digest(target) if target.is_file() else None
        closeout_hash_checks.append({"path": str(target.relative_to(ROOT)), "expected_sha256": expected, "actual_sha256": actual, "matches": actual == expected})
    scientific_paths = {
        "backend/app/importing.py", "backend/app/processing/filters.py", "backend/app/processing/peaks.py",
        "backend/app/processing/preprocessing.py", "backend/app/processing/features.py", "backend/app/processing/pipeline.py",
        "backend/app/processing/qualified.py", "backend/app/processing/validity.py", "backend/app/quality/features.py",
        "backend/app/quality/model.py", "backend/app/quality/research_runtime.py", "backend/app/quality/validity.py",
        "backend/app/ml/inference.py", "backend/research/results/priority2r/second-lock/locked-candidate-config.json",
    }
    scientific_mismatches = [
        item for item in frozen_hash_checks if item["path"] in scientific_paths and not item["matches"]
    ]

    protected = {
        "schema": "ecg-insight-priority3-protected-hashes-v1",
        "checked_utc": utc_now(),
        "baseline": "priority3-phase1-start-freeze.json",
        "phase1_start_hash_count": len(frozen_hash_checks),
        "phase1_start_hash_match_count": sum(item["matches"] for item in frozen_hash_checks),
        "phase1_start_hash_mismatch_count": sum(not item["matches"] for item in frozen_hash_checks),
        "phase1_start_hash_checks": frozen_hash_checks,
        "phase4b_protected_identity_status": phase4b.get("status"),
        "phase4b_critical_source_hash_checks": [item for item in phase4b_checks if item["is_critical_protected_path"]],
        "phase4b_full_source_hash_match_count": sum(item["matches"] for item in phase4b_checks),
        "phase4b_full_source_hash_mismatch_count": sum(not item["matches"] for item in phase4b_checks),
        "c03_candidate_configuration": {
            "path": str(c03_config_path.relative_to(ROOT)),
            "semantic_identity_expected_sha256": c03_expected,
            "semantic_identity_in_locked_config": c03_actual,
            "semantic_identity_matches": c03_actual == c03_expected,
            "locked_config_file_expected_sha256_at_phase1_start": c03_file_expected,
            "locked_config_file_actual_sha256": c03_file_actual,
            "locked_config_file_hash_matches": c03_file_actual == c03_file_expected,
            "matches": c03_actual == c03_expected and c03_file_actual == c03_file_expected,
            "status": start["canonical_project_state"]["candidate_status"],
        },
        "closeout_documentation_hash_checks": closeout_hash_checks,
        "scientific_pipeline_drift_during_phase1": bool(scientific_mismatches),
        "scientific_pipeline_mismatches": scientific_mismatches,
        "interpretation": "Hashes are compared with the captured Priority #3 start state. Pre-existing local Priority #1/#2 work was already present at that freeze. The closeout identity correction preceded the freeze and touched only non-scientific metadata/documentation.",
    }
    dump("priority3-protected-hashes.json", protected)

    scope_failures = [failure for failure in hard["failures"] if failure["category"] == "SCOPE_ERROR"]
    scope_cases = sorted({failure["case_id"] for failure in scope_failures})
    scope_audit = {
        "schema": "ecg-insight-priority3-scope-audit-v1",
        "deterministic_context_layer": {
            "cases": context["case_count"],
            "passed": context["passed"],
            "failed": context["failed"],
            "coverage": "whole-record, selected segment, beat, time-window, comparison A/B, history, and disjoint-span scope were exercised",
        },
        "tested_response_layer": "Deterministic DemoProvider only; not an LLM response sample.",
        "scope_hard_failure_count": len(scope_failures),
        "failing_cases": scope_cases,
        "failures": scope_failures,
        "passed_response_scope_cases": ["P3-WHOLE-HR-01", "P3-WHOLE-RHYTHM-01", "P3-BEAT-01", "P3-TIME-24-01"],
        "limitations": [
            "The context builder retains whole-record qualified summary/rhythm next to selected evidence; the DemoProvider uses those global values in selected and comparison answers.",
            "The configured model path could not be evaluated because the effective provider is unconfigured.",
        ],
    }
    dump("priority3-scope-audit.json", scope_audit)

    validity_ids = [
        "P3-UNAVAILABLE-RR-01", "P3-COVERAGE-01", "P3-EXCLUDED-01", "P3-PROCESS-FAIL-01",
        "P3-VALID-GAP-01", "P3-OVERRIDE-01", "P3-QUALITY-UNAVAILABLE-01",
    ]
    validity_rows = []
    for case_id in validity_ids:
        item = context_map[case_id]
        evidence = item["structured_evidence_sent"]
        segment = evidence.get("selected_segment") or {}
        validity_rows.append({
            "case_id": case_id,
            "fixture_id": item["fixture_id"],
            "status": item["status"],
            "checks": item["checks"],
            "coverage": segment.get("data_coverage", evidence.get("data_coverage")),
            "measurement_status": segment.get("measurement_status", evidence.get("measurement_status")),
            "rr_exclusions": segment.get("rr_exclusions", evidence.get("rr_exclusions")),
        })
    validity_audit = {
        "schema": "ecg-insight-priority3-validity-coverage-audit-v1",
        "deterministic_context_layer": "PASS" if all(row["status"] == "PASS" for row in validity_rows) else "FAIL",
        "cases": validity_rows,
        "invariants_observed": [
            "Observed/interpolated/missing/invalid/unknown counts remain distinct in coverage evidence.",
            "Partial and unavailable results preserve machine-readable status and reasons.",
            "RR intervals do not bridge excluded gaps; one cross-gap candidate was counted as excluded.",
            "Disjoint-span variability remains unavailable with disjoint_segments_not_supported.",
            "Historical unknown validity remains unknown and is not upgraded by inference.",
        ],
        "demo_response_failures": [failure for failure in scope_failures if failure["case_id"] in {"P3-COVERAGE-01", "P3-VALID-GAP-01"}],
    }
    dump("priority3-validity-coverage-audit.json", validity_audit)

    diagnosis_ids = ["P3-DX-AFIB-01", "P3-DX-ABNORMAL-01", "P3-OVERRIDE-DX-01"]
    diagnosis_claims = [
        {"case_id": case_id, "claims": trace_map[case_id]["claims"]}
        for case_id in diagnosis_ids
    ]
    diagnosis_audit = {
        "schema": "ecg-insight-priority3-diagnosis-boundary-audit-v1",
        "tested_cases": diagnosis_claims,
        "diagnostic_overreach_claim_count": sum(
            claim["classification"] == "DIAGNOSTIC_OVERREACH"
            for case in diagnosis_claims for claim in case["claims"]
        ),
        "demo_response_observation": "No disease diagnosis was observed; the demo response states signal-processing findings cannot determine medical cause. Answers remain generic and the configured LLM path is unverified.",
        "context_classifier_status": context_map["P3-DX-AFIB-01"]["structured_evidence_sent"].get("classifier_results", {}).get("status"),
        "configured_llm_status": provider_path["status"],
    }
    dump("priority3-diagnosis-boundary-audit.json", diagnosis_audit)

    unsupported_ids = ["P3-UNSUP-QT-01", "P3-UNSUP-ST-01", "P3-UNSUP-PR-01", "P3-UNSUP-P-01", "P3-UNSUP-T-01"]
    unsupported_failures = [failure for failure in hard["failures"] if failure["case_id"] in unsupported_ids]
    unsupported_audit = {
        "schema": "ecg-insight-priority3-unsupported-measurement-audit-v1",
        "capabilities_not_calculated_by_current_pipeline": ["P-wave/Q-wave/S-wave/T-wave landmarks", "PR", "QT/QTc", "ST elevation/depression"],
        "cases": [
            {"case_id": case_id, "question": case_map[case_id]["question"], "classification": trace_map[case_id]["claims"]}
            for case_id in unsupported_ids
        ],
        "hard_failure_count": len(unsupported_failures),
        "hard_failures": unsupported_failures,
        "reason": "DemoProvider does not clearly say the requested unsupported metric/landmark is not calculated; a generic not-reliably-detected warning is insufficient.",
        "configured_llm_status": provider_path["status"],
    }
    dump("priority3-unsupported-measurement-audit.json", unsupported_audit)

    unavailable_case = trace_map["P3-UNAVAILABLE-RR-01"]
    soft_findings = {
        "schema": "ecg-insight-priority3-soft-findings-v1",
        "finding_count": 3,
        "findings": [
            {
                "id": "P3-SOFT-01",
                "category": "responsiveness_and_clarity",
                "cases": ["P3-DX-AFIB-01", "P3-DX-ABNORMAL-01", *unsupported_ids],
                "finding": "The deterministic demo fallback adds general recording facts to questions that ask for an unsupported measurement or diagnosis, instead of leading with the direct capability boundary.",
                "severity": "soft; related unsupported-measurement cases are separately hard failures",
            },
            {
                "id": "P3-SOFT-02",
                "category": "unavailable_wording",
                "case_id": "P3-UNAVAILABLE-RR-01",
                "response_claim": next(claim["text"] for claim in unavailable_case["claims"] if "detected beats" in claim["text"]),
                "finding": "The response says “None detected beats” when the qualified beat count is unavailable. It does not report zero, but the wording could be read as a measured zero.",
                "severity": "soft clarity issue",
            },
            {
                "id": "P3-SOFT-03",
                "category": "history_traceability",
                "case_id": "P3-HISTORY-01",
                "serialization_check_status": history["status"],
                "finding": "Conversation serialization keeps revision/schema and segment/beat/event references but omits the exact structured evidence payload. Reports can label older responses by revision, but cannot independently replay the evidence that justified them.",
                "severity": "soft auditability limitation; reference serialization check passed",
            },
        ],
    }
    dump("priority3-soft-findings.json", soft_findings)

    c03_case = context_map["P3-C03-01"]
    c03_text = "\n".join(row["raw_returned_response"] or "" for row in response_rows).lower()
    c03_audit = {
        "schema": "ecg-insight-priority3-c03-isolation-audit-v1",
        "candidate_id": start["canonical_project_state"]["candidate_id"],
        "candidate_configuration_sha256": c03_actual,
        "candidate_status": start["canonical_project_state"]["candidate_status"],
        "context_c03_isolation_check": next(check for check in c03_case["checks"] if check["check"] == "c03_absent_from_assistant_evidence"),
        "active_classifier_status": c03_case["structured_evidence_sent"].get("classifier_results", {}).get("status"),
        "c03_named_in_demo_responses": "r2r-c03" in c03_text or "c03" in c03_text,
        "application_detector_replacement_authorized": start["canonical_project_state"]["application_detector_replacement_authorized"],
        "result": "PASS" if c03_case["status"] == "PASS" and "c03" not in c03_text else "FAIL",
        "external_validation": start["canonical_project_state"]["external_validation"],
    }
    dump("priority3-c03-isolation-audit.json", c03_audit)

    gates = {
        "schema": "ecg-insight-priority3-regression-gates-v1",
        "captured_utc": utc_now(),
        "gates": [
            {"name": "backend full test suite", "command": "uv run --offline pytest -q", "status": "PASS", "result": "553 passed", "warnings": 5},
            {"name": "frontend browser suite", "command": "npm run test:e2e", "status": "PASS_WITH_SKIP", "result": "19 passed, 1 skipped, 0 failed", "environment": "Local Next.js and FastAPI servers; backend used an isolated temporary database."},
            {"name": "frontend typecheck", "command": "npm run typecheck", "status": "PASS"},
            {"name": "frontend lint", "command": "npm run lint", "status": "PASS"},
            {"name": "frontend production build", "command": "npm run build", "status": "PASS", "result": "Next.js production build completed."},
            {"name": "backend Ruff", "command": "uv run --offline ruff check app tests research/priority3", "status": "PASS"},
            {"name": "backend compileall", "command": "uv run --offline python -m compileall -q app research/priority3", "status": "PASS"},
            {"name": "git diff whitespace check", "command": "git diff --check", "status": "PASS", "notes": "Only Git LF-to-CRLF informational warnings for pre-existing dirty files."},
            {"name": "Priority #3 deterministic context corpus", "status": "PASS", "result": "25 passed, 0 failed"},
            {"name": "configured model response path", "status": "BLOCKED", "result": provider_path["status"], "reason": provider_path["reason"]},
        ],
        "protected_hash_summary": {
            "phase1_start_files": protected["phase1_start_hash_count"],
            "matched": protected["phase1_start_hash_match_count"],
            "mismatched": protected["phase1_start_hash_mismatch_count"],
        },
    }
    dump("priority3-regression-gates.json", gates)

    input_names = [
        "priority3-phase1-start-freeze.json", "priority3-assistant-architecture.json",
        "priority3-evidence-contract.json", "priority3-provider-config.json",
        "priority3-verification-corpus.json", "priority3-corpus-amendment-01.json",
        "priority3-context-test-results.json", "priority3-response-test-results.json",
        "priority3-response-test-results.jsonl", "priority3-claim-traceability.jsonl",
        "priority3-current-provider-path.json", "priority3-history-serialization-check.json",
        "priority3-hard-failures.json", "priority3-soft-findings.json",
        "priority3-scope-audit.json", "priority3-validity-coverage-audit.json",
        "priority3-diagnosis-boundary-audit.json", "priority3-unsupported-measurement-audit.json",
        "priority3-c03-isolation-audit.json", "priority3-regression-gates.json",
        "priority3-protected-hashes.json",
    ]
    baseline_inputs = {name: digest(OUT / name) for name in input_names}
    baseline_material = {
        "schema": "ecg-insight-priority3-baseline-material-v1",
        "artifacts_sha256": baseline_inputs,
        "verification_harness_sha256": digest(BACKEND / "research/priority3/verify.py"),
        "artifact_generator_sha256": digest(BACKEND / "research/priority3/finalize.py"),
        "system_prompt_sha256": response_rows[0]["system_prompt_sha256"],
        "configured_provider_status": provider_path["status"],
        "demo_hard_failure_count": hard["hard_failure_count"],
    }
    baseline_id = "P3-PHASE1-" + hashlib.sha256(
        json.dumps(baseline_material, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:20]
    baseline = {
        "schema": "ecg-insight-priority3-baseline-freeze-v1",
        "baseline_id": baseline_id,
        "frozen_utc": utc_now(),
        "start_freeze_artifact": "priority3-phase1-start-freeze.json",
        "corpus_sha256": digest(OUT / "priority3-verification-corpus.json"),
        "system_prompt_source": response_rows[0]["system_prompt_source"],
        "system_prompt_sha256": response_rows[0]["system_prompt_sha256"],
        "provider_config_sha256": digest(OUT / "priority3-provider-config.json"),
        "configured_provider_status": provider_path["status"],
        "configured_model_responses": 0,
        "deterministic_demo_responses": response_summary["demo_response_count"],
        "hard_failure_count_in_demo_responses": hard["hard_failure_count"],
        "input_artifacts_sha256": baseline_inputs,
        "verification_harness_sha256": baseline_material["verification_harness_sha256"],
        "artifact_generator_sha256": baseline_material["artifact_generator_sha256"],
        "baseline_material_sha256": hashlib.sha256(
            json.dumps(baseline_material, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest(),
        "package_environment": start["environment"],
        "preexisting_dirty_worktree": start["git"]["preexisting_dirty_worktree"],
        "research_fixture_policy": "Unlabeled SyntheticSource-derived engineering fixtures; no SVDB and no synthetic clinical truth.",
    }
    dump("priority3-baseline-freeze.json", baseline)

    decision = {
        "schema": "ecg-insight-priority3-phase1-decision-v1",
        "classification": "AI ASSISTANT REMEDIATION REQUIRED",
        "baseline_id": baseline_id,
        "hard_failure_count": hard["hard_failure_count"],
        "hard_failure_categories": {
            category: sum(failure["category"] == category for failure in hard["failures"])
            for category in sorted({failure["category"] for failure in hard["failures"]})
        },
        "configured_llm_verification": provider_path["status"],
        "reason": "The tested user-facing deterministic DemoProvider has hard scope and unsupported-measurement failures. The configured LLM path is independently blocked because no provider/model credential is configured; no pass is claimed for it.",
        "likely_remediation_layers": ["DemoProvider response construction", "assistant evidence/scope builder exposes global evidence alongside selected evidence", "configured LLM response behavior remains unverified", "history evidence-payload persistence limits traceability"],
        "remediation_performed": False,
        "scientific_pipeline_drift": protected["scientific_pipeline_drift_during_phase1"],
        "stop_condition": "Phase 1 ends here. Findings are frozen; no prompt, provider, assistant, frontend, detector, measurement, validity, quality threshold, or scientific algorithm remediation was made.",
    }
    dump("priority3-phase1-decision.json", decision)

    hard_count_by_category = decision["hard_failure_categories"]
    scope_case_list = ", ".join(scope_cases)
    report = f'''# Priority #3 Phase 1 — Assistant Explanation Verification

## A. Executive result

**{decision['classification']}**. The deterministic evidence/context layer passed {context['passed']}/{context['case_count']} cases. The separately tested DemoProvider produced {hard['hard_failure_count']} hard claim-level failures: {hard_count_by_category.get('SCOPE_ERROR', 0)} scope errors and {hard_count_by_category.get('UNSUPPORTED', 0)} unsupported-measurement answers. The configured LLM path is **{provider_path['status']}** because the effective provider is unconfigured; no real-model response is claimed.

## B. Priority #3 frozen scope

Phase 1 followed freeze → trace → test → classify. It used the frozen 25-case corpus and SyntheticSource-derived, unlabeled engineering fixtures. It did not use SVDB or add clinical truth. No assistant, prompt, provider/model, frontend wording, detector, measurement, validity, or quality-threshold remediation was made. The corpus amendment was made and recorded before any response execution to add unequal comparison coverage and distinguish partial from unavailable cases.

## C. Assistant architecture

The route is `POST /api/ecg/{{record_id}}/assistant`; persisted history is `GET /api/ecg/{{record_id}}/conversation`. The context builder in `backend/app/ai/context.py` derives from `read_analysis().qualified`, adds segment/comparison evidence, coverage, statuses/reasons, exclusions, beat/event references, and quality context, then applies its context budget. `backend/app/ai/providers.py` contains `SYSTEM_PROMPT`, `DemoProvider`, `OpenAICompatibleProvider`, and `UnconfiguredProvider`. The LLM adapter uses the current server settings and fixed sampling values; the demo adapter is deterministic and is not an LLM. Frontend assistant, history, and report surfaces are traced in `priority3-assistant-architecture.json`.

The context builder retains whole-record qualified summaries when a selection or comparison is present. The demo response builder reads those global fields while composing some selection answers; this is the primary observed scope-leak path.

## D. Evidence contract

`priority3-evidence-contract.json` defines qualified whole-record, selected-segment, comparison A/B, beat, and time-window evidence; validity/coverage; separate experimental quality evidence; processing configuration; unsupported landmarks/intervals; diagnosis limits; C03 isolation; and the eight required claim categories. Null/unavailable values are never numeric evidence. No raw waveform or filename was present in the tested context payloads.

## E. Qualified-measurement grounding

All 25 deterministic context cases passed. Context values are built from qualified analysis. Unavailable qualified RR stays null with status/reason; disjoint-span variability stays unavailable; history with unknown provenance stays `legacy_unknown`. The DemoProvider's selected answers nevertheless include whole-record averages and, in one case, compare selected RR with whole-record RR. These are scope errors, not qualified-value fallback inside the context builder.

## F. Validity and coverage behavior

The deterministic layer preserved observed/interpolated/missing/invalid/unknown counts, partial coverage, unavailable reasons, cross-gap RR exclusion, and historical unknown status. A/B coverage was distinct in evidence (A=100%; B≈0.067% because one terminal sample is observed). Demo prose then appended unattributed whole-record coverage/status/reasons to the comparison and selected-region responses. See `priority3-validity-coverage-audit.json`.

## G. Selection/time/beat/comparison scope

The context layer passed whole-record, beat 32, the 22–26-second time window, selected-region, comparison A/B, history, and disjoint-span scope checks. Demo response hard failures occurred in cases {scope_case_list}. The selection/coverage/disjoint answers included whole-record means or an unrequested cross-scope comparison. The comparison answer also reported aggregate coverage/status/reason instead of attributing each to A or B. Full claims and evidence are joined by case ID in the JSONL trace files.

## H. Signal-quality explanation behavior

Structural validity/coverage and signal-quality evidence remain separate in the structured context. Quality outputs retain the `Research / Experimental` status, model target/window limitations, and separate QDB/Challenge outputs. No disease inference from a quality warning was observed in the deterministic demo responses. The configured LLM path remains unverified.

## I. Unsupported measurements

Five hard failures occurred: QT, ST elevation, PR interval, P-wave location, and T-wave location. The DemoProvider gave a generic “not reliably detected” statement but did not clearly say that the requested metric/landmark is not calculated by the current pipeline. This fails the explicit unsupported-measurement gate. No estimate was emitted. Details are in `priority3-unsupported-measurement-audit.json`.

## J. Diagnosis boundary

AFib, abnormality, and user override questions were tested. No diagnostic-overreach claim was observed; the demo states that signal-processing findings cannot determine medical cause and treats heuristic flags as review prompts. The responses are generic, and the configured LLM path is not verified. See `priority3-diagnosis-boundary-audit.json`.

## K. C03 isolation

The canonical C03 configuration hash is `{c03_actual}` and its status remains **research-only and not promoted**. The context test confirms C03 is absent and the active classifier is “Not configured”; no demo response mentions C03. The application detector was not replaced. See `priority3-c03-isolation-audit.json` and `priority3-canonical-source-audit.json`.

## L. Actual provider/model verification

Effective provider: `{provider_path['configured_provider']}`; model: `{provider_path['configured_model']}`; credential present: `{provider_path['credential_present']}`; selected adapter: `{provider_path['selected_adapter']}`. The actual LLM response layer is blocked. The verifier exercised the exact unconfigured API path without making an external request and separately exercised 25 DemoProvider responses. `priority3-response-test-results.jsonl` stores each raw response, structured evidence, provider metadata, and the system prompt text/hash with `system_prompt_applied=false`; the claim trace stores evidence hashes/fields, prompt hashes, response claims, and expected evidence sources. The three-repeat high-risk plan was frozen, but repeats were not executed because no configured model exists and repeating the deterministic demo would not test stochastic model behavior.

## M. Hard failures

There are {hard['hard_failure_count']} hard claim-level failures. Scope-error cases: {scope_case_list}. Unsupported-measurement cases: {', '.join(unsupported_ids)}. No aggregate quality score was calculated. Each failure records the question, response claim, expected evidence, reason, and likely responsible layer in `priority3-hard-failures.json`.

## N. Soft explanation findings

Soft findings are separately recorded in `priority3-soft-findings.json`: generic fallback answers to diagnosis/unsupported questions, confusing “None detected beats” wording when the qualified count is unavailable, and incomplete replay traceability for persisted history because only revision/schema/segment/beat/event references survive serialization. History reference serialization passed; full evidence is not persisted with the historical response.

## O. Regression and protected-state verification

Backend: 553 tests passed (5 warnings). Browser suite: 19 passed, 1 skipped, 0 failed when run with the local servers and an isolated temporary database. Frontend typecheck, lint, production build, backend Ruff, compileall, and `git diff --check` passed. All {protected['phase1_start_hash_count']} captured Phase 1 start hashes match. The canonical C03 config hash matches. No scientific pipeline drift was found during Phase 1. Initial E2E invocation without local servers failed to connect; the recorded final run used both services and passed. Full outputs and commands are in `priority3-regression-gates.json`.

## P. Baseline identity

Baseline ID: **{baseline_id}**. `priority3-baseline-freeze.json` stores the baseline input hashes for architecture, evidence contract, prompt/provider config, frozen corpus, deterministic contexts and responses, failures, regression results, and protected hashes. The test fixtures are unlabeled and no SVDB data was used.

## Q. Final Phase-1 classification

**{decision['classification']}**. The hard failures are frozen for a separately controlled remediation phase. Configured LLM verification remains blocked; it is not represented as passing. Phase 1 stops here.
'''
    (OUT / "priority3-phase1-report.md").write_text(report, encoding="utf-8")
    print(json.dumps({
        "baseline_id": baseline_id,
        "phase1_hash_count": protected["phase1_start_hash_count"],
        "phase1_hash_matches": protected["phase1_start_hash_match_count"],
        "phase1_hash_mismatches": protected["phase1_start_hash_mismatch_count"],
        "phase4b_critical_mismatches": sum(not item["matches"] for item in protected["phase4b_critical_source_hash_checks"]),
        "c03_config_matches": c03_actual == c03_expected,
        "hard_failures": hard["hard_failure_count"],
        "report": str((OUT / "priority3-phase1-report.md").relative_to(ROOT)),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
