"""Deterministic integrity checks for the Priority #2R candidate-lock gate.

This module validates frozen identities and contracts. It does not run XQRS,
score ECG data, modify candidate code, or authorize independent validation.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

READY = "READY FOR SECOND CANDIDATE-LOCK GATE"
UNAUTHORIZED = "SECOND CANDIDATE-LOCK GATE NOT AUTHORIZED — RETURN TO DEVELOPMENT"
INVALID = "SECOND CANDIDATE-LOCK GATE INVALID — NO REGISTERED CANDIDATE"
LOCK_NEITHER = "LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT"
ALLOWED_GATES = {"PASS", "FAIL", "UNRESOLVED"}


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_sha256(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def entry_gate(classification: str, registry: dict[str, Any]) -> tuple[bool, str]:
    if classification != READY:
        return False, UNAUTHORIZED
    candidates = registry.get("candidates", [])
    if not candidates:
        return False, INVALID
    return True, "AUTHORIZED"


def registered_candidate(registry: dict[str, Any], candidate_id: str) -> dict[str, Any]:
    candidates = registry.get("candidates", [])
    ids = [item.get("id") for item in candidates]
    if registry.get("candidate_count") != len(candidates) or len(ids) != len(set(ids)):
        raise ValueError("candidate_registry_count_or_identity_mismatch")
    if candidate_id not in ids:
        raise ValueError("candidate_not_registered_in_preceding_cycle")
    if any("+" in str(item) for item in ids):
        raise ValueError("candidate_combination_is_forbidden")
    return next(item for item in candidates if item.get("id") == candidate_id)


def verify_source_hashes(expected: dict[str, str], actual: dict[str, str]) -> bool:
    return bool(expected) and expected == actual


def verify_xqrs_identity(
    candidate: dict[str, Any], *, version: str, source_sha256: str, default_config: dict[str, Any]
) -> bool:
    return (
        candidate.get("detector") == f"WFDB XQRS {version} exact installed default configuration"
        and candidate.get("source_sha256") == source_sha256
        and candidate.get("configuration") == default_config
        and candidate.get("learn") is True
    )


def verify_unit_contract(contract: dict[str, Any]) -> bool:
    units = contract.get("required_units", {})
    unknown = contract.get("unknown_units", {})
    return (
        units.get("mV") == "identity"
        and "0.001" in units.get("µV", "")
        and "1000" in units.get("V", "")
        and "explicit" in units.get("ADC counts", "").lower()
        and unknown.get("eligible") is False
        and bool(unknown.get("reason"))
    )


def verify_gap_contract(candidate: dict[str, Any], contract: dict[str, Any]) -> bool:
    fresh = candidate.get("fresh_span_rule", "").lower()
    reset = contract.get("gap_reset", "").lower()
    return all(term in fresh for term in ("fresh", "every", "no samples", "adaptive state", "gap")) and all(
        term in reset for term in ("fresh", "zero carried", "each observed span")
    )


def verify_fiducial_contract(candidate: dict[str, Any]) -> bool:
    coordinates = candidate.get("coordinates", {})
    return (
        coordinates.get("event_identity_timing_rr_hr") == "native XQRS QRS fiducial"
        and "descriptive" in coordinates.get("amplitude", "")
        and coordinates.get("anatomical_r_landmark_validated") is False
    )


def verify_replay(expected: dict[str, Any], replay: dict[str, Any]) -> bool:
    """Require exact equality for the explicitly frozen replay summary."""
    return expected == replay


def verify_measurement_status(status: dict[str, Any]) -> bool:
    native = status.get("native_detection", {})
    localization = status.get("localization", {})
    morphology = status.get("morphology", {})
    return (
        "complete" in native
        and "unavailable" in native
        and "complete" in localization
        and "unavailable" in localization
        and all(key in morphology for key in ("complete", "partial", "unavailable"))
        and status.get("native_detections_retained_when_localization_unavailable") is True
        and status.get("cross_gap_rr_or_morphology") is False
    )


def validate_gates(gates: dict[str, dict[str, str]]) -> None:
    if set(gates) != set("ABCDEFG"):
        raise ValueError("all_seven_predeclared_gates_required")
    for name, item in gates.items():
        if item.get("status") not in ALLOWED_GATES or not item.get("explanation"):
            raise ValueError(f"invalid_gate_record:{name}")


def lock_decision(candidate_id: str, gates: dict[str, dict[str, str]]) -> str:
    validate_gates(gates)
    if all(gates[letter]["status"] == "PASS" for letter in "ABCDEFG"):
        return f"LOCK {candidate_id.removeprefix('R2R-')}"
    return LOCK_NEITHER


def deterministic_decision_artifact(candidate_id: str, gates: dict[str, dict[str, str]]) -> dict[str, Any]:
    validate_gates(gates)
    decision = lock_decision(candidate_id, gates)
    return {
        "candidate_ids_considered": [candidate_id],
        "gates": gates,
        "decision": decision,
        "candidate_locked": decision == f"LOCK {candidate_id.removeprefix('R2R-')}",
        "phase4_performed": False,
        "independent_validation_data_accessed": False,
        "production_changed": False,
    }


def verify_validation_quarantine(state: dict[str, Any]) -> bool:
    return (
        state.get("phase4_performed") is False
        and state.get("independent_validation_data_accessed") is False
        and state.get("validation_dataset_scored") is False
    )
