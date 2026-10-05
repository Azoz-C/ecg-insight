"""Deterministic categorical gate; no score, tolerance or automatic winner."""

from research.priority2r_phase3.common import DECISIONS, IDS, object_hash, save


def choose(gates):
    if set(gates) != set(IDS[1:]):
        raise ValueError("Exactly C01 and C02 are eligible")
    for candidate in gates.values():
        if set(candidate) != set("ABCDEF"):
            raise ValueError("Every candidate requires all six gates")
        if any(row["status"] not in {"PASS", "FAIL", "UNRESOLVED"} for row in candidate.values()):
            raise ValueError("Gate statuses are categorical")
        if any(not row.get("explanation") for row in candidate.values()):
            raise ValueError("Each gate needs its evidence explanation")
    eligible = [
        identity
        for identity, values in gates.items()
        if all(row["status"] == "PASS" for row in values.values())
    ]
    return (
        {"R2R-C01": DECISIONS[0], "R2R-C02": DECISIONS[1]}[eligible[0]]
        if len(eligible) == 1
        else DECISIONS[2]
    )


def lock_payload(identity, protocol, evidence):
    if identity not in IDS[1:]:
        raise ValueError("Not a registered Phase 2 candidate")
    return {
        "candidate_id": identity,
        "source_sha256": protocol["candidate_source_sha256"],
        "configuration": protocol["candidate_configuration"][identity],
        "constants": protocol["candidate_constants"][identity],
        "evaluator_sha256": protocol["evaluator_sha256"],
        "development_data_role": protocol["permitted_datasets"],
        "phase3_evidence_sha256": object_hash(evidence),
        "production_approved": False,
        "independent_validation_performed": False,
    }


def emit_decision(folder, gates, protocol, evidence, return_reasons):
    decision = choose(gates)
    payload = {
        "decision": decision,
        "gate_assessments": gates,
        "evidence": evidence,
        "candidate_locked": decision != DECISIONS[2],
        "phase4_performed": False,
        "production_changed": False,
        "new_development_performed": False,
    }
    save(folder / "phase3-decision.json", payload)
    if decision == DECISIONS[2]:
        assert not list(folder.glob("locked-*.json")), "No lock artifacts may accompany LOCK NEITHER"
        save(folder / "phase3-return-to-development.json", return_reasons)
    else:
        identity = "R2R-C01" if decision == DECISIONS[0] else "R2R-C02"
        save(folder / "locked-candidate.json", lock_payload(identity, protocol, evidence))
    return decision
