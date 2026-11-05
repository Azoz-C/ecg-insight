"""Evidence-presence checker for future G1/G2/G3 authorization reviews.

This module verifies structure, file presence, and SHA-256 identity. It does
not authenticate people, decide professional qualifications, grant legal
rights, or itself authorize data access or scientific evaluation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

GATE_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "G1": (
        "official_release_identity",
        "rights_and_use_authorization",
        "custodian_controlled_destination",
        "assigned_independent_custodian",
        "integrity_and_extraction_plan",
        "data_protection_and_retention_plan",
    ),
    "G2": (
        "source_format_and_grid_mapping",
        "development_cohort_and_subject_grouping",
        "approved_reference_review_protocol",
        "authorized_reviewers",
        "uncertainty_and_disagreement_policy",
        "sealed_cohort_separation",
    ),
    "G3": (
        "dataset_and_subject_independence",
        "annotation_provenance_qualification",
        "same_beat_reference_qualification",
        "custody_access_denial_verification",
        "frozen_algorithm_adapter_and_configuration",
        "approved_primary_endpoints",
        "approved_accuracy_and_coverage_criteria",
        "statistical_sample_size_and_precision_plan",
        "clinical_and_statistical_signoffs",
        "incident_and_disclosure_policy",
    ),
}

APPROVAL_REQUIREMENTS: dict[str, dict[str, str]] = {
    "G1": {
        "rights_and_use_authorization": "dataset_rights_holder_or_legal_reviewer",
        "custodian_controlled_destination": "independent_custodian",
        "assigned_independent_custodian": "independent_custodian",
        "data_protection_and_retention_plan": "institutional_data_protection_reviewer",
    },
    "G2": {
        "approved_reference_review_protocol": "qualified_ecg_clinical_lead",
        "authorized_reviewers": "independent_custodian_and_clinical_lead",
        "uncertainty_and_disagreement_policy": "qualified_ecg_clinical_lead",
        "sealed_cohort_separation": "independent_custodian",
    },
    "G3": {
        "same_beat_reference_qualification": "qualified_ecg_clinical_lead",
        "custody_access_denial_verification": "independent_security_verifier",
        "frozen_algorithm_adapter_and_configuration": "independent_custodian_and_verifier",
        "approved_primary_endpoints": "qualified_ecg_clinical_lead_and_statistician",
        "approved_accuracy_and_coverage_criteria": "qualified_ecg_clinical_lead_and_statistician",
        "statistical_sample_size_and_precision_plan": "independent_statistician",
        "clinical_and_statistical_signoffs": "qualified_ecg_clinical_lead_and_statistician",
        "incident_and_disclosure_policy": "independent_custodian_and_institutional_reviewer",
    },
}

VALID_EVIDENCE_STATUSES = {
    "VERIFIED",
    "PARTIALLY_VERIFIED",
    "AWAITING_EXTERNAL_RESPONSE",
    "REQUIRES_EXPERT_REVIEW",
    "UNRESOLVED",
    "FAILED",
}
VALID_EVIDENCE_CLASSES = {
    "official_source",
    "human_approval",
    "verified_process",
    "source_document",
    "synthetic_fixture",
}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_evidence_path(root: Path, value: Any) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        return None
    candidate = (root / value).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def _file_evidence(root: Path, path_value: Any, hash_value: Any) -> str | None:
    path = _safe_evidence_path(root, path_value)
    if path is None:
        return "evidence_file_missing_or_outside_root"
    if not isinstance(hash_value, str) or not _SHA256_RE.fullmatch(hash_value):
        return "evidence_sha256_missing_or_invalid"
    if _sha256(path) != hash_value:
        return "evidence_sha256_mismatch"
    return None


def _approval_reasons(
    root: Path,
    approval: Any,
    expected_role: str,
) -> list[str]:
    if not isinstance(approval, dict):
        return ["approval_missing"]
    reasons: list[str] = []
    if not isinstance(approval.get("approver_ref"), str) or not approval["approver_ref"].strip():
        reasons.append("approval_identity_missing")
    if approval.get("role") != expected_role:
        reasons.append("approval_role_mismatch")
    if approval.get("decision") != "APPROVED":
        reasons.append("approval_not_approved")
    try:
        date.fromisoformat(approval.get("decision_date", ""))
    except (TypeError, ValueError):
        reasons.append("approval_date_invalid")
    reasons.extend(
        reason
        for reason in (
            _file_evidence(root, approval.get("evidence_path"), approval.get("sha256")),
            _file_evidence(
                root,
                approval.get("authority_evidence_path"),
                approval.get("authority_evidence_sha256"),
            ),
        )
        if reason is not None
    )
    if approval.get("authority_verifier_ref") == approval.get("approver_ref"):
        reasons.append("approval_authority_not_independently_verified")
    if not isinstance(approval.get("authority_verifier_ref"), str) or not approval["authority_verifier_ref"].strip():
        reasons.append("approval_authority_verifier_missing")
    return reasons


def evaluate_gate_register(
    register: dict[str, Any], evidence_root: str | Path, *, allow_synthetic_fixtures: bool = False
) -> dict[str, Any]:
    """Return fail-closed G1/G2/G3 evidence completeness without granting access.

    Evidence files must be relative to ``evidence_root`` and have matching
    SHA-256 values. Human approvals additionally require a distinct authority
    verifier and a separately hashed authority evidence file. The caller is
    responsible for verifying those identities and qualifications.
    """
    if not isinstance(register, dict) or register.get("schema_version") != "priority6db.gate-evidence.v1":
        raise ValueError("unsupported_gate_register_schema")
    root = Path(evidence_root).resolve()
    gates = register.get("gates")
    if not isinstance(gates, dict):
        raise TypeError("gate_entries_required")

    results: dict[str, Any] = {}
    for gate_id, required_ids in GATE_REQUIREMENTS.items():
        entry = gates.get(gate_id)
        items = entry.get("requirements") if isinstance(entry, dict) else None
        blockers: list[dict[str, str]] = []
        requirement_results: dict[str, str] = {}
        if not isinstance(items, dict):
            items = {}
        for requirement_id in required_ids:
            item = items.get(requirement_id)
            reasons: list[str] = []
            if not isinstance(item, dict):
                reasons.append("requirement_missing")
            else:
                status = item.get("status")
                evidence_class = item.get("evidence_class")
                if status not in VALID_EVIDENCE_STATUSES:
                    reasons.append("status_missing_or_invalid")
                elif status != "VERIFIED":
                    reasons.append(f"status_{status.lower()}")
                if evidence_class not in VALID_EVIDENCE_CLASSES:
                    reasons.append("evidence_class_missing_or_invalid")
                elif evidence_class == "synthetic_fixture" and not allow_synthetic_fixtures:
                    reasons.append("synthetic_evidence_not_authoritative")
                if status == "VERIFIED":
                    file_reason = _file_evidence(root, item.get("evidence_path"), item.get("sha256"))
                    if file_reason is not None:
                        reasons.append(file_reason)
                expected_role = APPROVAL_REQUIREMENTS.get(gate_id, {}).get(requirement_id)
                if expected_role is not None:
                    reasons.extend(_approval_reasons(root, item.get("approval"), expected_role))
            if reasons:
                requirement_results[requirement_id] = "BLOCKED"
                blockers.extend(
                    {"requirement": requirement_id, "reason": reason} for reason in reasons
                )
            else:
                requirement_results[requirement_id] = "PASS"

        prerequisites = {"G1": (), "G2": ("G1",), "G3": ("G1", "G2")}[gate_id]
        failed_prerequisites = [
            dependency
            for dependency in prerequisites
            if results.get(dependency, {}).get("status") != "PASS"
        ]
        if failed_prerequisites:
            blockers.extend(
                {"requirement": gate_id, "reason": f"prerequisite_{dependency}_blocked"}
                for dependency in failed_prerequisites
            )
        results[gate_id] = {
            "status": "PASS" if not blockers else "BLOCKED",
            "requirements": requirement_results,
            "blockers": blockers,
        }

    all_pass = all(results[gate_id]["status"] == "PASS" for gate_id in GATE_REQUIREMENTS)
    return {
        "schema_version": "priority6db.gate-result.v1",
        "status": "PASS" if all_pass else "BLOCKED",
        "gates": results,
        "synthetic_validation_only": allow_synthetic_fixtures,
        "authorization_granted": False,
        "note": "Evidence completeness only; external authorized decision-makers retain all authorization authority.",
    }


def main() -> int:
    """CLI: evaluate a non-sensitive JSON register and emit JSON to stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    register = json.loads(args.register.read_text(encoding="utf-8"))
    result = evaluate_gate_register(register, args.evidence_root)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0 if result["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
