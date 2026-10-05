from __future__ import annotations

import copy

import pytest

from research.priority2r_second_lock.gate import (
    INVALID,
    LOCK_NEITHER,
    READY,
    UNAUTHORIZED,
    canonical_sha256,
    deterministic_decision_artifact,
    entry_gate,
    lock_decision,
    registered_candidate,
    validate_gates,
    verify_fiducial_contract,
    verify_gap_contract,
    verify_measurement_status,
    verify_replay,
    verify_source_hashes,
    verify_unit_contract,
    verify_validation_quarantine,
    verify_xqrs_identity,
)


@pytest.fixture
def candidate():
    return {
        "id": "R2R-C03",
        "detector": "WFDB XQRS 4.3.1 exact installed default configuration",
        "source_sha256": "a" * 64,
        "configuration": {
            "hr_init": 75,
            "hr_max": 200,
            "hr_min": 25,
            "qrs_thr_init": 0.13,
            "qrs_thr_min": 0,
            "qrs_width": 0.1,
            "ref_period": 0.2,
            "t_inspect_period": 0,
        },
        "learn": True,
        "fresh_span_rule": "Fresh detector state for every observed span; no samples or adaptive state cross a gap.",
        "coordinates": {
            "event_identity_timing_rr_hr": "native XQRS QRS fiducial",
            "amplitude": "optional same-span local extremum, descriptive only",
            "anatomical_r_landmark_validated": False,
        },
    }


@pytest.fixture
def gates():
    return {
        letter: {"status": "PASS", "explanation": f"Gate {letter} verified."}
        for letter in "ABCDEFG"
    }


def test_entry_classification_branch():
    ok, result = entry_gate(READY, {"candidates": [{"id": "R2R-C03"}]})
    assert (ok, result) == (True, "AUTHORIZED")
    assert entry_gate("XQRS PRODUCT INTEGRATION NOT DEFENSIBLE", {"candidates": []}) == (
        False,
        UNAUTHORIZED,
    )


def test_empty_registry_is_invalid():
    assert entry_gate(READY, {"candidates": []}) == (False, INVALID)


def test_candidate_registry_identity_and_no_creation(candidate):
    registry = {"candidate_count": 1, "candidates": [candidate]}
    assert registered_candidate(registry, "R2R-C03") is candidate
    with pytest.raises(ValueError, match="not_registered"):
        registered_candidate(registry, "R2R-C04")


def test_candidate_registry_rejects_unregistered_new_candidate(candidate):
    registry = {"candidate_count": 1, "candidates": [candidate]}
    with pytest.raises(ValueError, match="candidate_registry_count"):
        registered_candidate({**registry, "candidate_count": 2}, "R2R-C03")


def test_candidate_combination_is_forbidden(candidate):
    combined = {**candidate, "id": "R2R-C03+R2R-C04"}
    with pytest.raises(ValueError, match="combination"):
        registered_candidate({"candidate_count": 1, "candidates": [combined]}, combined["id"])


def test_source_hashes_are_exact():
    expected = {"study.py": "abc", "detectors.py": "def"}
    assert verify_source_hashes(expected, dict(expected))
    assert not verify_source_hashes(expected, {**expected, "study.py": "changed"})


def test_candidate_configuration_hash_is_canonical(candidate):
    assert canonical_sha256(candidate) == canonical_sha256(copy.deepcopy(candidate))
    assert canonical_sha256(candidate) != canonical_sha256({**candidate, "learn": False})


def test_installed_xqrs_source_identity(candidate):
    assert verify_xqrs_identity(
        candidate,
        version="4.3.1",
        source_sha256="a" * 64,
        default_config=candidate["configuration"],
    )
    assert not verify_xqrs_identity(
        candidate,
        version="4.3.1",
        source_sha256="b" * 64,
        default_config=candidate["configuration"],
    )


def test_no_xqrs_parameter_drift(candidate):
    assert verify_xqrs_identity(
        candidate,
        version="4.3.1",
        source_sha256=candidate["source_sha256"],
        default_config=candidate["configuration"],
    )
    changed = {**candidate, "configuration": {**candidate["configuration"], "ref_period": 0.21}}
    assert not verify_xqrs_identity(
        changed,
        version="4.3.1",
        source_sha256=candidate["source_sha256"],
        default_config=candidate["configuration"],
    )


def test_candidate_replay_requires_exact_frozen_summary():
    frozen = {"rows": 96, "tp": 214055, "fp": 3680, "fn": 4933}
    assert verify_replay(frozen, dict(frozen))
    assert not verify_replay(frozen, {**frozen, "fp": 3681})


def test_unknown_units_are_unavailable_not_millivolts():
    contract = {
        "required_units": {
            "mV": "identity",
            "µV": "multiply by 0.001",
            "V": "multiply by 1000",
            "ADC counts": "explicit offset and mV/count calibration required",
        },
        "unknown_units": {"eligible": False, "reason": "xqrs_units_unknown"},
    }
    assert verify_unit_contract(contract)
    assert not verify_unit_contract({**contract, "unknown_units": {"eligible": True}})


def test_gap_reset_and_no_cross_gap_access(candidate):
    contract = {"gap_reset": "fresh XQRS instance and zero carried signal/adaptive state for each observed span"}
    assert verify_gap_contract(candidate, contract)
    assert not verify_gap_contract(candidate, {"gap_reset": "reuse detector state between spans"})


def test_rr_uses_native_fiducial_and_localization_is_separate(candidate):
    assert verify_fiducial_contract(candidate)
    changed = {**candidate, "coordinates": {**candidate["coordinates"], "event_identity_timing_rr_hr": "localized extremum"}}
    assert not verify_fiducial_contract(changed)


def test_measurement_status_fields_remain_independent():
    status = {
        "native_detection": {"complete": 4, "unavailable": 1},
        "localization": {"complete": 3, "unavailable": 2},
        "morphology": {"complete": 1, "partial": 2, "unavailable": 2},
        "native_detections_retained_when_localization_unavailable": True,
        "cross_gap_rr_or_morphology": False,
    }
    assert verify_measurement_status(status)
    assert not verify_measurement_status({**status, "native_detections_retained_when_localization_unavailable": False})


def test_frozen_evaluator_identity_is_part_of_hash_set():
    expected = {"backend/research/priority2/evaluation.py": "dffac720"}
    assert verify_source_hashes(expected, expected)
    assert not verify_source_hashes(expected, {"backend/research/priority2/evaluation.py": "mutated"})


def test_validation_quarantine_stays_closed():
    assert verify_validation_quarantine(
        {"phase4_performed": False, "independent_validation_data_accessed": False, "validation_dataset_scored": False}
    )
    assert not verify_validation_quarantine(
        {"phase4_performed": True, "independent_validation_data_accessed": False, "validation_dataset_scored": False}
    )


def test_lock_artifact_is_deterministic_and_lock_neither_is_valid(gates):
    first = deterministic_decision_artifact("R2R-C03", gates)
    second = deterministic_decision_artifact("R2R-C03", gates)
    assert first == second
    assert first["decision"] == "LOCK C03"
    assert first["candidate_locked"] is True
    unresolved = {**gates, "E": {"status": "UNRESOLVED", "explanation": "Tradeoff not resolved."}}
    assert lock_decision("R2R-C03", unresolved) == LOCK_NEITHER
    assert deterministic_decision_artifact("R2R-C03", unresolved)["decision"] == LOCK_NEITHER


def test_gate_table_requires_all_seven_and_explanation(gates):
    validate_gates(gates)
    with pytest.raises(ValueError, match="all_seven"):
        validate_gates({key: value for key, value in gates.items() if key != "G"})
    broken = {**gates, "A": {"status": "PASS", "explanation": ""}}
    with pytest.raises(ValueError, match="invalid_gate_record"):
        validate_gates(broken)
