import hashlib

from research.priority6db.gate_checker import (
    APPROVAL_REQUIREMENTS,
    GATE_REQUIREMENTS,
    evaluate_gate_register,
)


def _write_evidence(tmp_path, relative_path, content):
    path = tmp_path / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _complete_register(tmp_path):
    register = {"schema_version": "priority6db.gate-evidence.v1", "gates": {}}
    for gate_id, requirements in GATE_REQUIREMENTS.items():
        register["gates"][gate_id] = {"requirements": {}}
        for requirement_id in requirements:
            base = f"evidence/{gate_id}/{requirement_id}.txt"
            digest = _write_evidence(tmp_path, base, f"synthetic evidence for {requirement_id}")
            item = {
                "status": "VERIFIED",
                "evidence_class": "synthetic_fixture",
                "evidence_path": base,
                "sha256": digest,
            }
            expected_role = APPROVAL_REQUIREMENTS.get(gate_id, {}).get(requirement_id)
            if expected_role is not None:
                approval_path = f"approvals/{gate_id}/{requirement_id}.txt"
                authority_path = f"authority/{gate_id}/{requirement_id}.txt"
                item["approval"] = {
                    "approver_ref": f"fixture-approver-{gate_id}-{requirement_id}",
                    "role": expected_role,
                    "decision": "APPROVED",
                    "decision_date": "2030-01-02",
                    "evidence_path": approval_path,
                    "sha256": _write_evidence(tmp_path, approval_path, "synthetic approval fixture"),
                    "authority_verifier_ref": f"fixture-verifier-{gate_id}-{requirement_id}",
                    "authority_evidence_path": authority_path,
                    "authority_evidence_sha256": _write_evidence(
                        tmp_path, authority_path, "synthetic authority fixture"
                    ),
                }
            register["gates"][gate_id]["requirements"][requirement_id] = item
    return register


def test_empty_evidence_register_fails_closed_and_reports_each_gate(tmp_path):
    result = evaluate_gate_register(
        {"schema_version": "priority6db.gate-evidence.v1", "gates": {}}, tmp_path
    )
    assert result["status"] == "BLOCKED"
    assert [result["gates"][gate]["status"] for gate in ("G1", "G2", "G3")] == [
        "BLOCKED",
        "BLOCKED",
        "BLOCKED",
    ]
    assert result["authorization_granted"] is False


def test_complete_synthetic_fixture_only_passes_in_explicit_test_mode(tmp_path):
    register = _complete_register(tmp_path)
    blocked = evaluate_gate_register(register, tmp_path)
    assert blocked["status"] == "BLOCKED"
    assert any(
        blocker["reason"] == "synthetic_evidence_not_authoritative"
        for blocker in blocked["gates"]["G1"]["blockers"]
    )

    fixture_result = evaluate_gate_register(register, tmp_path, allow_synthetic_fixtures=True)
    assert fixture_result["status"] == "PASS"
    assert fixture_result["synthetic_validation_only"] is True
    assert fixture_result["authorization_granted"] is False


def test_hash_mismatch_and_missing_approval_block_gate(tmp_path):
    register = _complete_register(tmp_path)
    item = register["gates"]["G1"]["requirements"]["official_release_identity"]
    item["sha256"] = "0" * 64
    approval = register["gates"]["G1"]["requirements"]["assigned_independent_custodian"]
    del approval["approval"]
    result = evaluate_gate_register(register, tmp_path, allow_synthetic_fixtures=True)
    reasons = {blocker["reason"] for blocker in result["gates"]["G1"]["blockers"]}
    assert "evidence_sha256_mismatch" in reasons
    assert "approval_missing" in reasons
    assert result["gates"]["G2"]["status"] == "BLOCKED"
    assert result["gates"]["G3"]["status"] == "BLOCKED"


def test_invalid_approval_and_path_traversal_cannot_pass(tmp_path):
    register = _complete_register(tmp_path)
    item = register["gates"]["G1"]["requirements"]["rights_and_use_authorization"]
    item["approval"]["decision"] = "APPROVED_BY_ASSUMPTION"
    item["approval"]["evidence_path"] = "../outside.txt"
    result = evaluate_gate_register(register, tmp_path, allow_synthetic_fixtures=True)
    reasons = {blocker["reason"] for blocker in result["gates"]["G1"]["blockers"]}
    assert "approval_not_approved" in reasons
    assert "evidence_file_missing_or_outside_root" in reasons


def test_invalid_status_value_is_blocked_not_interpreted_as_approval(tmp_path):
    register = _complete_register(tmp_path)
    register["gates"]["G1"]["requirements"]["official_release_identity"]["status"] = "DONE"
    result = evaluate_gate_register(register, tmp_path, allow_synthetic_fixtures=True)
    assert result["gates"]["G1"]["requirements"]["official_release_identity"] == "BLOCKED"
