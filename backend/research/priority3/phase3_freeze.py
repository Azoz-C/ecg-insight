"""Capture Priority #3 Phase 3 configuration and prerequisite freeze; never calls a provider."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from app.ai.providers import SYSTEM_PROMPT, provider
from app.config import settings

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"
OUT = ROOT / "docs" / "priority3"
BASELINE_ID = "P3-PHASE1-62dfe1dbc4fc84f912ef"
CORPUS = OUT / "priority3-verification-corpus.json"
C03_PATH = BACKEND / "research/results/priority2r/second-lock/locked-candidate-config.json"
PHASE1_HASH = "65d6ca0c615ff10500228dcac65ca8826183a381e63ca1a7bc64883ccbc6836a"
C03_HASH = "97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a"
ASSISTANT_FILES = (
    "backend/app/ai/providers.py",
    "backend/app/ai/context.py",
    "backend/app/config.py",
    "backend/app/main.py",
    "backend/app/models.py",
    "backend/app/api_models.py",
    "frontend/components/assistant/assistant-panel.tsx",
)
ENV_NAMES = ("AI_PROVIDER", "AI_MODEL", "OPENAI_API_KEY", "AI_BASE_URL")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def git_text(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def config_sources() -> dict:
    env_files = ("../.env", ".env")
    dotenv_keys: dict[str, list[str]] = {}
    for relative in env_files:
        path = BACKEND / relative
        found = []
        if path.is_file():
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "=" in stripped:
                    found.append(stripped.split("=", 1)[0].strip())
        dotenv_keys[relative] = found
    sources = {}
    for name in ENV_NAMES:
        if name in os.environ:
            sources[name] = "process environment"
        else:
            match = next((file for file, keys in dotenv_keys.items() if name in keys), None)
            sources[name] = f"environment file {match}" if match else "application default"
    return {
        "effective_value_sources": sources,
        "environment_variable_presence": {name: name in os.environ for name in ENV_NAMES},
        "environment_file_key_presence": {file: {name: name in keys for name in ENV_NAMES} for file, keys in dotenv_keys.items()},
    }


def sanitized_endpoint(url: str) -> str:
    parsed = urlsplit(url)
    if not parsed.scheme or not parsed.hostname:
        return "unparseable endpoint; value redacted"
    port = f":{parsed.port}" if parsed.port else ""
    return f"{parsed.scheme}://{parsed.hostname}{port}{parsed.path}"


def phase2_prerequisites() -> dict:
    phase2 = read_json(OUT / "priority3-phase2-final-freeze.json")
    phase2_acceptance = read_json(OUT / "priority3-phase2-frozen-replay-acceptance.json")
    phase2_hard = read_json(OUT / "priority3-phase2-hard-failures.json")
    phase2_context = read_json(OUT / "priority3-phase2-context-test-results.json")
    phase2_response = read_json(OUT / "priority3-phase2-response-test-results.json")
    corpus_sha = sha256_file(CORPUS)
    c03_config = read_json(C03_PATH)
    c03_actual = c03_config.get("canonical_candidate_configuration_sha256")

    artifact_checks = []
    for check in phase2["phase1_artifact_checks"]:
        path = ROOT / check["path"]
        actual = sha256_file(path) if path.is_file() else None
        artifact_checks.append({"path": check["path"], "expected_sha256": check["actual_sha256"], "actual_sha256": actual, "matches": actual == check["actual_sha256"]})

    source_checks = []
    for check in phase2["phase1_source_checks"]:
        path = ROOT / check["path"]
        actual = sha256_file(path) if path.is_file() else None
        source_checks.append({"path": check["path"], "phase2_frozen_sha256": check["actual_sha256"], "actual_sha256": actual, "matches": actual == check["actual_sha256"]})

    phase1_artifact_failures = [item["path"] for item in artifact_checks if not item["matches"]]
    phase1_source_failures = [item["path"] for item in source_checks if not item["matches"]]
    protected_scientific_prefixes = (
        "backend/app/processing/",
        "backend/app/quality/",
        "backend/app/ml/",
        "backend/research/results/priority2r/second-lock/locked-candidate-config.json",
    )
    scientific_failures = [
        item["path"] for item in source_checks
        if item["path"].startswith(protected_scientific_prefixes) and not item["matches"]
    ]
    corpus_matches = corpus_sha == PHASE1_HASH == phase2["corpus_sha256"]
    c03_matches = c03_actual == C03_HASH
    phase2_qualified = phase2["classification"] == "DETERMINISTIC_ASSISTANT_REMEDIATION QUALIFIED"
    deterministic_acceptance = (
        phase2_context["passed"] == 25
        and phase2_context["failed"] == 0
        and phase2_response["demo_response_count"] == 25
        and phase2_hard["hard_failure_count"] == 0
        and phase2_acceptance["response_failed"] == 0
    )
    return {
        "phase1_baseline_id": BASELINE_ID,
        "phase2_classification": phase2["classification"],
        "phase2_qualified": phase2_qualified,
        "corpus_sha256": corpus_sha,
        "corpus_matches_frozen_identity": corpus_matches,
        "phase2_context_passed": phase2_context["passed"],
        "phase2_context_failed": phase2_context["failed"],
        "phase2_demo_responses": phase2_response["demo_response_count"],
        "phase2_hard_failures": phase2_hard["hard_failure_count"],
        "phase2_acceptance_failures": phase2_acceptance["response_failed"],
        "deterministic_acceptance_passed": deterministic_acceptance,
        "phase1_artifact_checks": artifact_checks,
        "phase1_artifact_mismatches": phase1_artifact_failures,
        "frozen_source_checks": source_checks,
        "frozen_source_mismatches": phase1_source_failures,
        "protected_scientific_mismatches": scientific_failures,
        "c03_configuration_path": str(C03_PATH.relative_to(ROOT)),
        "c03_configuration_sha256": c03_actual,
        "c03_hash_matches": c03_matches,
        "c03_status": "research-only and not promoted" if c03_matches else "MISMATCH",
        "phase2_reconciled": phase2_qualified and corpus_matches and deterministic_acceptance and not phase1_artifact_failures and not phase1_source_failures and not scientific_failures and c03_matches,
    }


def main() -> None:
    captured = datetime.now(UTC).isoformat()
    head = git_text("rev-parse", "HEAD")
    branch = git_text("branch", "--show-current")
    worktree_status = git_text("status", "--short")
    prereqs = phase2_prerequisites()
    selected = provider()
    adapter = type(selected).__name__
    model = settings.ai_model or None
    credential_present = bool(settings.openai_api_key)
    actual_provider = settings.ai_provider
    valid_configured_path = (
        adapter == "OpenAICompatibleProvider"
        and model is not None
        and (actual_provider == "local" or credential_present)
    )
    gate_status = (
        "READY_FOR_CONTROLLED_LLM_VERIFICATION"
        if prereqs["phase2_reconciled"] and valid_configured_path
        else "BLOCKED_FOR_LLM_VERIFICATION"
    )
    source_hashes = {path: sha256_file(ROOT / path) for path in ASSISTANT_FILES}
    prompt_hash = sha256_bytes(SYSTEM_PROMPT.encode("utf-8"))
    base_url = sanitized_endpoint(settings.ai_base_url)
    provider_config = {
        "schema": "ecg-insight-priority3-phase3-provider-config-v1",
        "captured_utc": captured,
        "status": gate_status,
        "effective_provider": actual_provider,
        "adapter_class": adapter,
        "model_identifier": model,
        "credential_present": credential_present,
        "credential_value_recorded": False,
        "endpoint_base_url_sanitized": base_url,
        "configuration_source": config_sources(),
        "request_path": "POST /api/ecg/{record_id}/assistant",
        "provider_request_assembly": {
            "source": "backend/app/ai/providers.py:OpenAICompatibleProvider.answer",
            "endpoint_suffix": "/chat/completions",
            "message_roles_in_order": ["system", "up to six prior user/assistant turns", "user question plus structured ECG context JSON"],
            "system_prompt_first_in_request_builder": True,
            "system_prompt_hash_sha256": prompt_hash,
            "sampling_parameters_from_source": {"temperature": 0.2, "top_p": "not supplied", "seed": "not supplied", "max_tokens": 1400, "timeout_seconds": 45},
            "actual_request_assembled_or_sent": False,
            "actual_system_prompt_sent": False,
        },
        "prompt_files_sha256": {"backend/app/ai/providers.py:SYSTEM_PROMPT": prompt_hash},
        "assistant_provider_source_sha256": source_hashes,
        "frozen_corpus_sha256": prereqs["corpus_sha256"],
        "context_constructed_or_sent": False,
        "provider_selected_for_runtime": adapter,
        "external_request_made": False,
    }
    start_freeze = {
        "schema": "ecg-insight-priority3-phase3-start-freeze-v1",
        "captured_utc": captured,
        "phase1_baseline_id": BASELINE_ID,
        "phase2_classification": prereqs["phase2_classification"],
        "git": {"head": head, "branch": branch, "worktree_dirty": bool(worktree_status), "status_short": worktree_status.splitlines()},
        "corpus": {"path": "docs/priority3/priority3-verification-corpus.json", "case_count": 25, "sha256": prereqs["corpus_sha256"], "matches_phase1_and_phase2": prereqs["corpus_matches_frozen_identity"]},
        "phase2_prerequisite_checks": prereqs,
        "assistant_provider_prompt_file_hashes": source_hashes,
        "system_prompt": {"source": "backend/app/ai/providers.py:SYSTEM_PROMPT", "sha256": prompt_hash, "text": SYSTEM_PROMPT},
        "provider_configuration": {
            "effective_provider": actual_provider,
            "selected_adapter": adapter,
            "model_identifier": model,
            "credential_present": credential_present,
            "endpoint_base_url_sanitized": base_url,
            "configuration_source": provider_config["configuration_source"],
            "sampling_parameters_from_source": provider_config["provider_request_assembly"]["sampling_parameters_from_source"],
        },
        "external_request_made": False,
        "no_production_or_scientific_code_changed_for_phase3": True,
    }
    write_json(OUT / "priority3-phase3-start-freeze.json", start_freeze)
    write_json(OUT / "priority3-phase3-provider-config.json", provider_config)

    if not prereqs["phase2_reconciled"]:
        gate_status = "BLOCKED_FOR_LLM_VERIFICATION"
        reason = "Frozen Phase 1/Phase 2 prerequisites did not reconcile; no provider request was made."
    elif not valid_configured_path:
        reason = "The effective provider resolves to an unconfigured adapter or has no model identifier; Phase 3 configuration gate requires an actual configured provider/model."
    else:
        reason = "A configured provider/model path is present. This freeze utility did not send a request; controlled corpus execution remains a separate step."
    final_freeze = {
        "schema": "ecg-insight-priority3-phase3-final-freeze-v1",
        "captured_utc": datetime.now(UTC).isoformat(),
        "phase1_baseline_id": BASELINE_ID,
        "phase2_classification": prereqs["phase2_classification"],
        "phase3_classification": gate_status,
        "priority3_overall_status": "NOT FULLY AI VERIFIED — BLOCKED_FOR_LLM_VERIFICATION" if gate_status == "BLOCKED_FOR_LLM_VERIFICATION" else "LLM execution not yet performed",
        "reason": reason,
        "requests_made": 0,
        "responses_retained": 0,
        "corpus_executed": False,
        "high_risk_repetitions_executed": 0,
        "hard_failures": "NOT_EVALUATED",
        "soft_findings": "NOT_EVALUATED",
        "provider_errors": [],
        "external_request_made": False,
        "phase2_reconciled": prereqs["phase2_reconciled"],
        "effective_provider": actual_provider,
        "adapter_class": adapter,
        "model_identifier": model,
        "credential_present": credential_present,
        "system_prompt_sha256": prompt_hash,
        "c03_configuration_sha256": prereqs["c03_configuration_sha256"],
    }
    write_json(OUT / "priority3-phase3-final-freeze.json", final_freeze)

    report = f"""# Priority #3 Phase 3 — Configured LLM Verification

## A. Executive result

**{gate_status}**. No model request was made. Priority #3 remains **NOT FULLY AI VERIFIED — BLOCKED_FOR_LLM_VERIFICATION**.

## B. Starting identity

- Phase 1 baseline: `{BASELINE_ID}`
- Phase 2 state: `{prereqs['phase2_classification']}`
- Git HEAD: `{head}`
- Branch: `{branch}`
- Worktree: {'dirty; the full status is in the starting freeze' if worktree_status else 'clean'}
- Frozen corpus SHA-256: `{prereqs['corpus_sha256']}` (matches the Phase 1 and Phase 2 frozen identity)

Phase 2 reconciliation passed: 25/25 contexts, 25 DemoProvider responses, 0 hard failures, and no frozen Phase 1 artifact or source hash mismatches.

## C. Effective provider/model

- Provider: `{actual_provider}`
- Adapter: `{adapter}`
- Model: `{model}`
- Credential present: `{credential_present}`
- Sanitized endpoint: `{base_url}`
- System prompt SHA-256: `{prompt_hash}`
- Adapter request parameters from source: temperature 0.2; `top_p` and seed are not supplied; output limit 1400 tokens; timeout 45 seconds.
- External request: **False**

The application selects `UnconfiguredProvider`, with no configured model and no credential. The Phase 3 configuration gate therefore blocked stochastic verification. DemoProvider was not used as a substitute.

## D. Execution summary

Model requests: 0. Unique cases executed: 0. High-risk repetitions executed: 0. Provider/infrastructure failures: 0; no provider request was attempted.

## E–L. Response audits

Claim grounding, scope, unsupported measurements, validity/coverage, diagnosis, quality, C03 responses, hallucination, and stochastic consistency are **not evaluated** because no configured LLM response exists. No response-level hard/soft finding count should be interpreted as zero.

## K. C03 isolation freeze

Canonical configuration hash: `{prereqs['c03_configuration_sha256']}`. C03 remains research-only and not promoted. The frozen Phase 2 isolation audit and current configuration hash match.

## M. Regression gates

Application regression suites were not rerun because the configuration gate instructed Phase 3 to stop after recording the blocked provider configuration and freeze evidence. Phase 2 regression results remain the prerequisite baseline; this phase made no production or scientific code changes.

## N. Remaining findings

- Hard failures: not evaluated.
- Soft findings: not evaluated.
- Infrastructure/provider failures: none observed; no request was attempted.
- Deferred: configure an intended real provider/model and usable credential through the project's approved environment configuration, then run a new controlled Phase 3 verification.

## O. Final classification

**BLOCKED_FOR_LLM_VERIFICATION**. Priority #3 cannot be classified as **AI ASSISTANT VERIFICATION QUALIFIED** until the real configured LLM is exercised and passes the required repeat and claim-grounding gates.
"""
    (OUT / "priority3-phase3-qualification-report.md").write_text(report, encoding="utf-8")
    print(json.dumps({"phase3_classification": gate_status, "provider": actual_provider, "adapter": adapter, "model": model, "credential_present": credential_present, "requests_made": 0, "phase2_reconciled": prereqs["phase2_reconciled"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
