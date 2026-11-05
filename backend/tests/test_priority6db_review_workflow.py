import copy

import pytest

from research.priority6db.review_workflow import assess_review_case, privacy_safe_summary


def _reviewer(reviewer_ref, *, outcome="SUPPORTED", association="UNVERIFIED"):
    return {
        "reviewer_ref": reviewer_ref,
        "decision_date": "2030-01-01",
        "predictions_hidden": True,
        "decision": outcome,
        "onset_index": 100 if outcome == "SUPPORTED" else None,
        "peak_index": 110 if outcome == "SUPPORTED" else None,
        "offset_index": 120 if outcome == "SUPPORTED" else None,
        "association_status": association,
        "associated_qrs_token": None,
        "rationale": "synthetic review fixture only",
    }


def _case(wave_type="p"):
    association = "UNVERIFIED" if wave_type in {"p", "t"} else None
    return {
        "case_token": "SYNTHETIC-CASE-001",
        "dataset_release": "synthetic-fixture-v1",
        "record_token": "SYNTHETIC-RECORD-001",
        "lead_id": "II",
        "wave_type": wave_type,
        "coordinate_grid_id": "synthetic-grid-500hz",
        "source_provenance_ref": "synthetic fixture provenance",
        "fixture_only": True,
        "reviewer_decisions": [
            _reviewer("fixture-reviewer-a", association=association),
            _reviewer("fixture-reviewer-b", association=association),
        ],
        "adjudication": None,
    }


def _adjudication(**extra):
    result = {
        "adjudicator_ref": "fixture-independent-adjudicator",
        "decision_date": "2030-01-02",
        "authority_evidence_ref": "synthetic authority fixture; not a real qualification",
        "decision": "SUPPORTED",
        "onset_index": 100,
        "peak_index": 110,
        "offset_index": 120,
        "association_status": "ASSOCIATED",
        "associated_qrs_token": "SYNTHETIC-QRS-001",
        "association_rationale": "explicit synthetic same-beat fixture",
        "rationale": "synthetic adjudication fixture only",
    }
    result.update(extra)
    return result


def test_two_blinded_reviews_wait_for_explicit_adjudication():
    case = _case()
    result = assess_review_case(case)
    assert result["status"] == "AWAITING_ADJUDICATION_RECORD"
    assert result["qualified_reference"] is False


def test_disagreement_is_preserved_until_explicit_adjudication():
    case = _case("qrs")
    case["reviewer_decisions"][1]["onset_index"] = 101
    assert assess_review_case(case)["status"] == "REVIEWER_DISAGREEMENT"

    case["adjudication"] = _adjudication(
        association_status=None,
        associated_qrs_token=None,
        association_rationale=None,
    )
    assert assess_review_case(case)["status"] == "READY_FOR_EXTERNAL_SIGNOFF"


def test_pt_without_explicit_same_beat_association_is_not_interval_eligible():
    case = _case("t")
    case["adjudication"] = _adjudication(
        association_status="UNVERIFIED",
        associated_qrs_token=None,
        association_rationale=None,
    )
    assert assess_review_case(case)["status"] == "INTERVAL_REFERENCE_NOT_ELIGIBLE"
    assert assess_review_case(case)["qualified_reference"] is False


def test_absent_is_distinct_and_never_has_coordinates():
    case = _case("p")
    case["reviewer_decisions"] = [_reviewer("fixture-reviewer-a", outcome="ABSENT"), _reviewer("fixture-reviewer-b", outcome="ABSENT")]
    case["adjudication"] = {
        "adjudicator_ref": "fixture-independent-adjudicator",
        "decision_date": "2030-01-02",
        "authority_evidence_ref": "synthetic authority fixture",
        "decision": "ABSENT",
        "onset_index": None,
        "peak_index": None,
        "offset_index": None,
        "associated_qrs_token": None,
        "rationale": "synthetic absent-wave fixture",
    }
    assert assess_review_case(case)["status"] == "READY_FOR_EXTERNAL_SIGNOFF"

    invalid = copy.deepcopy(case)
    invalid["adjudication"]["onset_index"] = 0
    with pytest.raises(ValueError, match="non_supported_adjudication"):
        assess_review_case(invalid)


def test_reviewer_identity_and_blinding_are_required():
    case = _case()
    case["reviewer_decisions"][1]["reviewer_ref"] = "fixture-reviewer-a"
    with pytest.raises(ValueError, match="independent_reviewers"):
        assess_review_case(case)

    case = _case()
    case["reviewer_decisions"][0]["predictions_hidden"] = False
    with pytest.raises(ValueError, match="blinded"):
        assess_review_case(case)

    case = _case()
    case["waveform"] = [0.0, 1.0]
    with pytest.raises(ValueError, match="unsupported_review_case_field"):
        assess_review_case(case)


def test_privacy_safe_summary_contains_counts_without_case_tokens():
    case = _case()
    summary = privacy_safe_summary([case])
    rendered = str(summary)
    assert summary["case_count"] == 1
    assert summary["fixture_case_count"] == 1
    assert "SYNTHETIC-CASE" not in rendered
    assert summary["qualified_reference_count"] == 0
