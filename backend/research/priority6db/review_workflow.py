"""Offline validation helpers for synthetic ECG reference-review workflows.

The module checks review completeness and disagreement states only. It does
not authenticate reviewers, determine clinical truth, or qualify real data.
"""

from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Any

DECISIONS = {"SUPPORTED", "ABSENT", "AMBIGUOUS", "NOT_ASSESSABLE", "UNSUPPORTED_PATTERN"}
WAVE_TYPES = {"p", "qrs", "t"}
REQUIRED_CASE_FIELDS = {
    "case_token",
    "dataset_release",
    "record_token",
    "lead_id",
    "wave_type",
    "coordinate_grid_id",
    "source_provenance_ref",
    "fixture_only",
    "reviewer_decisions",
    "adjudication",
}
ALLOWED_CASE_FIELDS = REQUIRED_CASE_FIELDS
ALLOWED_REVIEW_FIELDS = {
    "reviewer_ref",
    "decision_date",
    "predictions_hidden",
    "decision",
    "onset_index",
    "peak_index",
    "offset_index",
    "association_status",
    "associated_qrs_token",
    "rationale",
}
ALLOWED_ADJUDICATION_FIELDS = {
    "adjudicator_ref",
    "decision_date",
    "authority_evidence_ref",
    "decision",
    "onset_index",
    "peak_index",
    "offset_index",
    "association_status",
    "associated_qrs_token",
    "association_rationale",
    "rationale",
}


def _decision_signature(decision: dict[str, Any]) -> tuple[Any, ...]:
    return (
        decision.get("decision"),
        decision.get("onset_index"),
        decision.get("peak_index"),
        decision.get("offset_index"),
        decision.get("association_status"),
        decision.get("associated_qrs_token"),
    )


def assess_review_case(case: dict[str, Any]) -> dict[str, Any]:
    """Assess whether a synthetic/restricted review case is complete enough.

    A result of ``READY_FOR_EXTERNAL_SIGNOFF`` is deliberately not equivalent
    to a qualified reference. Reviewers, identities, qualifications and
    evidence must be validated by the independent custodian and clinical lead.
    """
    if not isinstance(case, dict) or not REQUIRED_CASE_FIELDS.issubset(case):
        raise ValueError("review_case_fields_required")
    if set(case) - ALLOWED_CASE_FIELDS:
        raise ValueError("unsupported_review_case_field")
    if any(
        not isinstance(case.get(field), str) or not case[field].strip()
        for field in (
            "case_token",
            "dataset_release",
            "record_token",
            "lead_id",
            "coordinate_grid_id",
            "source_provenance_ref",
        )
    ):
        raise ValueError("review_case_identity_required")
    if case.get("wave_type") not in WAVE_TYPES:
        raise ValueError("unsupported_wave_type")
    if not isinstance(case.get("fixture_only"), bool):
        raise TypeError("fixture_only_flag_required")
    decisions = case.get("reviewer_decisions")
    if not isinstance(decisions, list) or len(decisions) != 2:
        return {"status": "MISSING_REVIEW", "qualified_reference": False}

    reviewer_ids: list[str] = []
    for decision in decisions:
        if not isinstance(decision, dict):
            raise TypeError("reviewer_decision_must_be_object")
        if set(decision) - ALLOWED_REVIEW_FIELDS:
            raise ValueError("unsupported_reviewer_decision_field")
        reviewer_id = decision.get("reviewer_ref")
        if not isinstance(reviewer_id, str) or not reviewer_id.strip():
            raise ValueError("reviewer_ref_required")
        reviewer_ids.append(reviewer_id)
        try:
            date.fromisoformat(decision.get("decision_date", ""))
        except (TypeError, ValueError):
            raise ValueError("review_date_invalid") from None
        if decision.get("predictions_hidden") is not True:
            raise ValueError("review_must_be_blinded")
        if decision.get("decision") not in DECISIONS:
            raise ValueError("invalid_review_decision")
        if case["wave_type"] == "qrs" and any(
            decision.get(key) is not None
            for key in ("association_status", "associated_qrs_token")
        ):
            raise ValueError("qrs_review_cannot_have_qrs_association")
        if not isinstance(decision.get("rationale"), str) or not decision["rationale"].strip():
            raise ValueError("review_rationale_required")
        supported = decision["decision"] == "SUPPORTED"
        onset = decision.get("onset_index")
        offset = decision.get("offset_index")
        peak = decision.get("peak_index")
        if supported:
            if type(onset) is not int or type(offset) is not int or onset >= offset:
                raise ValueError("supported_review_requires_ordered_indices")
            if peak is not None and (type(peak) is not int or not onset <= peak <= offset):
                raise ValueError("review_peak_outside_wave_bounds")
        elif any(value is not None for value in (onset, offset, peak)):
            raise ValueError("non_supported_review_cannot_supply_indices")
    if reviewer_ids[0] == reviewer_ids[1]:
        raise ValueError("independent_reviewers_must_be_distinct")

    disagreement = _decision_signature(decisions[0]) != _decision_signature(decisions[1])
    adjudication = case.get("adjudication")
    if not isinstance(adjudication, dict):
        state = "REVIEWER_DISAGREEMENT" if disagreement else "AWAITING_ADJUDICATION_RECORD"
    else:
        if set(adjudication) - ALLOWED_ADJUDICATION_FIELDS:
            raise ValueError("unsupported_adjudication_field")
        if adjudication.get("decision") not in DECISIONS:
            raise ValueError("invalid_adjudication_decision")
        if not isinstance(adjudication.get("rationale"), str) or not adjudication["rationale"].strip():
            raise ValueError("adjudication_rationale_required")
        if not isinstance(adjudication.get("adjudicator_ref"), str) or not adjudication["adjudicator_ref"].strip():
            raise ValueError("adjudicator_ref_required")
        try:
            date.fromisoformat(adjudication.get("decision_date", ""))
        except (TypeError, ValueError):
            raise ValueError("adjudication_date_invalid") from None
        if adjudication.get("adjudicator_ref") in reviewer_ids:
            raise ValueError("adjudicator_must_be_independent_of_first_pass")
        if not isinstance(adjudication.get("authority_evidence_ref"), str) or not adjudication["authority_evidence_ref"].strip():
            raise ValueError("adjudicator_authority_evidence_required")
        final_decision = adjudication["decision"]
        if final_decision == "SUPPORTED":
            if type(adjudication.get("onset_index")) is not int or type(adjudication.get("offset_index")) is not int:
                raise ValueError("supported_adjudication_requires_indices")
            if adjudication["onset_index"] >= adjudication["offset_index"]:
                raise ValueError("adjudication_endpoints_not_ordered")
            if case["wave_type"] == "qrs" and any(
                adjudication.get(key) is not None
                for key in ("association_status", "associated_qrs_token", "association_rationale")
            ):
                raise ValueError("qrs_adjudication_cannot_have_qrs_association")
            if case["wave_type"] in {"p", "t"} and (
                adjudication.get("association_status") != "ASSOCIATED"
                or not isinstance(adjudication.get("associated_qrs_token"), str)
                or not adjudication["associated_qrs_token"].strip()
                or not isinstance(adjudication.get("association_rationale"), str)
                or not adjudication["association_rationale"].strip()
            ):
                state = "INTERVAL_REFERENCE_NOT_ELIGIBLE"
            else:
                state = "READY_FOR_EXTERNAL_SIGNOFF"
        else:
            if any(
                adjudication.get(key) is not None
                for key in ("onset_index", "peak_index", "offset_index", "associated_qrs_token")
            ):
                raise ValueError("non_supported_adjudication_cannot_supply_measurement_indices")
            state = "READY_FOR_EXTERNAL_SIGNOFF" if final_decision == "ABSENT" else "UNRESOLVED_REVIEW_OUTCOME"

    return {
        "status": state,
        "qualified_reference": False,
        "fixture_only": case["fixture_only"],
        "note": "Workflow completeness is not clinical qualification; external identity, authority, provenance, and sign-off remain required.",
    }


def privacy_safe_summary(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Return aggregate workflow states only; omit all case/record tokens."""
    counts: Counter[str] = Counter()
    fixtures = 0
    for case in cases:
        result = assess_review_case(case)
        counts[result["status"]] += 1
        fixtures += bool(case.get("fixture_only"))
    return {
        "schema_version": "priority6db.review-summary.v1",
        "case_count": len(cases),
        "fixture_case_count": fixtures,
        "states": dict(sorted(counts.items())),
        "qualified_reference_count": 0,
    }
