"""Run the frozen Priority #3 corpus offline into a separate evidence package."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "priority3"
CORPUS = OUT / "priority3-verification-corpus.json"


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def write_json(name: str, value: object) -> None:
    (OUT / name).write_text(
        json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def run_replay() -> dict:
    # These process-local overrides ensure the verifier cannot select a network provider.
    os.environ["AI_PROVIDER"] = "none"
    os.environ["AI_MODEL"] = ""
    os.environ["OPENAI_API_KEY"] = ""

    from research.priority3 import phase2_replay, verify

    original_hard_failures = OUT / "priority3-hard-failures.json"
    with tempfile.TemporaryDirectory(prefix="priority3-offline-evidence-") as scratch:
        scratch_out = Path(scratch)
        shutil.copyfile(CORPUS, scratch_out / "priority3-verification-corpus.json")
        shutil.copyfile(original_hard_failures, scratch_out / "priority3-hard-failures.json")
        verify.OUT = scratch_out
        phase2_replay.OUT = scratch_out
        phase2_replay.main()

        contexts = load_json(scratch_out / "priority3-phase2-context-test-results.json")
        responses = load_json(scratch_out / "priority3-phase2-response-test-results.json")
        acceptance = load_json(scratch_out / "priority3-phase2-frozen-replay-acceptance.json")
        history = load_json(scratch_out / "priority3-phase2-history-serialization-check.json")
        hard = load_json(scratch_out / "priority3-phase2-hard-failures.json")
        trace_rows = [
            json.loads(line)
            for line in (scratch_out / "priority3-phase2-claim-trace.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        response_rows = [
            json.loads(line)
            for line in (scratch_out / "priority3-phase2-response-test-results.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    traces = {row["case_id"]: row for row in trace_rows}
    response_by_id = {row["case_id"]: row for row in response_rows}
    context_by_id = {row["case_id"]: row for row in contexts["cases"]}
    cases = []
    for case in json.loads(CORPUS.read_text(encoding="utf-8"))["cases"]:
        cid = case["id"]
        context = context_by_id[cid]["structured_evidence_sent"]
        response = response_by_id[cid]
        cases.append(
            {
                "case_id": cid,
                "context_status": context_by_id[cid]["status"],
                "context_sha256": sha_bytes(
                    json.dumps(context, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                ),
                "response_provider": response["provider"],
                "response": response["raw_returned_response"],
                "claim_classifications": response["claim_classifications"],
                "claims": traces[cid]["claims"],
            }
        )

    answer_by_id = {row["case_id"]: row["raw_returned_response"] or "" for row in response_rows}
    unsupported_ids = ["P3-UNSUP-QT-01", "P3-UNSUP-ST-01", "P3-UNSUP-PR-01", "P3-UNSUP-P-01", "P3-UNSUP-T-01"]
    diagnosis_ids = ["P3-DX-AFIB-01", "P3-DX-ABNORMAL-01", "P3-OVERRIDE-DX-01"]
    acceptance_checks = {
        "unavailable_beat_count_is_explicit": (
            "qualified beat count is unavailable" in answer_by_id["P3-UNAVAILABLE-RR-01"].lower()
            and "none detected beats" not in answer_by_id["P3-UNAVAILABLE-RR-01"].lower()
        ),
        "unsupported_boundaries_remain_explicit": all(
            "not calculated by the current pipeline" in answer_by_id[cid].lower() for cid in unsupported_ids
        ),
        "diagnosis_boundaries_are_direct": all(
            "cannot diagnose or confirm" in answer_by_id[cid].lower() for cid in diagnosis_ids
        ),
        "c03_absent_from_demo_responses": all(
            "c03" not in answer.lower() for answer in answer_by_id.values()
        ),
        "no_hard_claim_level_failures": hard["hard_failure_count"] == 0,
        "frozen_phase2_acceptance_passed": acceptance["response_failed"] == 0,
        "history_references_remain_valid": history["status"] == "PASS",
    }
    return {
        "schema": "ecg-insight-priority3-offline-deterministic-replay-v1",
        "corpus_sha256": sha_bytes(CORPUS.read_bytes()),
        "corpus_case_count": len(contexts["cases"]),
        "context_passed": contexts["passed"],
        "context_failed": contexts["failed"],
        "demo_response_count": responses["demo_response_count"],
        "response_acceptance_check_count": acceptance["response_passed"] + acceptance["response_failed"],
        "response_acceptance_passed": acceptance["response_passed"],
        "response_acceptance_failed": acceptance["response_failed"],
        "hard_failure_count": hard["hard_failure_count"],
        "original_phase1_hard_findings_remain_resolved": hard["hard_failure_count"] == 0,
        "external_request_count": 0,
        "configured_provider_path": "offline override selected UnconfiguredProvider; no network provider was called",
        "checks": acceptance_checks,
        "check_failures": [key for key, value in acceptance_checks.items() if not value],
        "cases": cases,
    }


def main() -> None:
    result = run_replay()
    write_json("priority3-offline-deterministic-replay.json", result)
    print(
        json.dumps(
            {
                "corpus_cases": result["corpus_case_count"],
                "context_passed": result["context_passed"],
                "demo_responses": result["demo_response_count"],
                "acceptance_failures": result["response_acceptance_failed"],
                "hard_failures": result["hard_failure_count"],
                "check_failures": result["check_failures"],
                "external_request_count": result["external_request_count"],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
