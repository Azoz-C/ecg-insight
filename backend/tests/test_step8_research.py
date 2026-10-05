import copy

import numpy as np
import pytest

from research.step8.contracts import GateError, qualify, validate_manifest
from research.step8.evaluation import clustered_report
from research.step8.experiment import fit_model, policy_metrics, predict, run_experiment, transform
from research.step8.features import diagnostics, template_diagnostics
from research.step8.onboarding import assign_reviewers, candidate_template
from research.step8.review import audit_bundle, build_packet, merge_reviews, waveform_hash
from research.step8.utility import measurement_report, restricted_rr


@pytest.fixture(autouse=True)
def isolated_cohort_registry(tmp_path, monkeypatch):
    # Synthetic patients must never read or modify the actual study assignments.
    monkeypatch.setattr("research.step8.contracts.COHORT_RESERVATIONS", tmp_path / "cohorts.json")


def source(case="case1", patient="001", role="development_pilot", raw=None):
    raw = np.sin(np.arange(2500) / 20) if raw is None else raw
    return {
        "case_id": case,
        "dataset": "LTSTDB",
        "patient_id": patient,
        "patient_group": "LTSTDB:" + patient,
        "recording_id": "record-" + patient,
        "lineage_id": "lineage-" + patient,
        "lead_id": "ECG1",
        "role": role,
        "domain": "LTSTDB",
        "waveform_sha256": waveform_hash(raw),
        "source_sha256": "a" * 64,
        "qualification_document": "synthetic-test-fixture-only",
        "patient_identity_verified": True,
        "lineage_verified": True,
        "lead_verified": True,
        "alignment_verified": True,
        "sampling_rate": 250,
        "start_sample": 0,
        "end_sample": 2500,
        "target": "qrs_identifiable_throughout_interval",
        "label_origin": "new_direct_expert_annotation",
        "previously_exposed": False,
        "units": "mV",
        "selection": "independent_of_model_predictions",
    }


def test_source_qualification_and_overlap_fail_closed():
    row = source()
    assert qualify(row) == []
    assert "previously_exposed_patient_not_new" in qualify(source(patient="029"))
    for field in ("patient_id", "lineage_id", "lead_id", "qualification_document"):
        invalid = copy.deepcopy(row)
        del invalid[field]
        assert "missing_" + field in qualify(invalid)
    invalid = {**row, "dataset": "Challenge2017", "label_origin": "recording_label"}
    assert "dataset_reserved_for_separate_task" in qualify(invalid)
    assert "requires_direct_interval_qrs_annotation" in qualify(invalid)
    with pytest.raises(GateError, match="patient_overlap"):
        validate_manifest([row, source("case2", role="calibration", raw=np.arange(2500))])
    with pytest.raises(GateError, match="duplicate_source_waveform"):
        validate_manifest([row, source("case2", patient="002")])
    with pytest.raises(GateError, match="reviewer_evidence"):
        validate_manifest([row], require_labels=True)
    with pytest.raises(GateError, match="reviewer_evidence"):
        run_experiment([row], {})


def test_blinding_and_independent_annotation_import(tmp_path):
    raw = np.sin(np.arange(2500) / 20)
    row = source()
    row["source_label"] = "SECRET-READABLE"
    row["prediction"] = 0.99
    manifest = build_packet([row], {"case1": raw}, tmp_path / "packet", "new_patient")
    assert audit_bundle(tmp_path / "packet/R1")["status"] == "passed"
    html = (tmp_path / "packet/R1/index.html").read_text()
    assert (
        "SECRET-READABLE" not in html and "lineage-001" not in html and "qualification_document" not in html
    )
    case = manifest["cases"][0]["case_id"]
    candidates = candidate_template(manifest)
    for slot, person in [("R1", "person1"), ("R2", "person2"), ("adjudicator", "person3")]:
        candidates[slot].update(
            person_id=person,
            qualification="Synthetic test qualification",
            ecg_experience="Synthetic test experience",
            participation_agreed=True,
            independent_review_agreed=True,
            protocol_read=True,
            has_seen_packet_answers_or_predictions=False,
            attested_on="2026-01-01",
            verification={
                "confirmed": True,
                "verified_by": "test-custodian",
                "verified_on": "2026-01-01",
                "evidence_reference": "synthetic-only",
            },
        )
    registry = assign_reviewers(candidates, manifest)

    def export(slot, label):
        return {
            "version": 1,
            "packet_id": manifest["packet_id"],
            "packet_hash": manifest["packet_hash"],
            "reviewer_slot": slot,
            "person_id": registry[slot]["person_id"],
            "independent_review": True,
            "responses": [{"case_id": case, "label": label, "contamination_intervals": [], "notes": "test"}],
        }

    a, b = export("R1", "readable"), export("R2", "unreadable")
    merged = merge_reviews(manifest, a, b, registry)
    assert merged["status"] == "awaiting_adjudication"
    assert not merged["rows"][0]["annotation"]["complete"]
    adjudication = merged["adjudication_template"]
    adjudication["person_id"] = "person3"
    adjudication["responses"][0].update(label="uncertain", rationale="Evidence ambiguous")
    done = merge_reviews(manifest, a, b, registry, adjudication)
    assert done["rows"][0]["annotation"]["label"] == "uncertain"
    assert done["rows"][0]["source_label"] == "SECRET-READABLE"
    assert done["rows"][0]["annotation"]["disagreement"] is True
    validate_manifest(done["rows"], require_labels=True)
    bad = copy.deepcopy(a)
    bad["responses"] *= 2
    with pytest.raises(GateError, match="duplicate_response"):
        merge_reviews(manifest, bad, b, registry)
    bad = copy.deepcopy(a)
    bad["responses"] = []
    with pytest.raises(GateError, match="missing_or_unexpected"):
        merge_reviews(manifest, bad, b, registry)
    bad = copy.deepcopy(a)
    bad["version"] = 2
    with pytest.raises(GateError, match="annotation_version"):
        merge_reviews(manifest, bad, b, registry)
    registry["R2"]["person_id"] = "person1"
    b["person_id"] = "person1"
    with pytest.raises(GateError, match="assignment_integrity_failure"):
        merge_reviews(manifest, a, b, registry)
    (tmp_path / "packet/R1/hidden.json").write_text("{}")
    with pytest.raises(GateError, match="unexpected_file"):
        audit_bundle(tmp_path / "packet/R1")


def test_fold_only_preprocessing_and_frozen_parity():
    x = np.array([[0, 2], [1, np.nan], [2, 3], [4, 5], [5, 6], [6, 7]], float)
    y = np.array([0, 0, 0, 1, 1, 1])
    people = np.array(["a", "b", "c", "d", "e", "f"])
    state = fit_model(x, y, people)
    assert state["medians"] == [3.0, 5.0]
    copy_state = copy.deepcopy(state)
    extreme = np.array([[1e10, 1e12]])
    predict(extreme, state)
    assert state == copy_state
    from scipy.special import expit

    np.testing.assert_allclose(
        predict(x, state),
        expit(transform(x, state) @ state["coefficients"] + state["intercept"]),
        rtol=0,
        atol=1e-15,
    )
    assert np.isnan(predict(np.array([[np.nan, np.nan]]), state)[0])
    with pytest.raises(GateError, match="unsupported_training_features"):
        fit_model(np.full((6, 2), np.nan), y, people)


@pytest.mark.parametrize("fs", [100, 250, 500, 1000])
def test_template_definitions_inversion_and_sampling_rates(fs):
    t = np.arange(fs * 10) / fs
    raw = sum(np.exp(-(((t - k) / 0.02) ** 2)) for k in range(1, 10))
    peaks = np.array([round(k * fs) for k in range(1, 10)])
    a, b = template_diagnostics(raw, fs, peaks), template_diagnostics(-raw, fs, peaks)
    assert a["valid_template_candidate_fraction"] == 1
    assert a["template_available"] and a["template_correlation_p10"] > 0.99
    assert a["template_correlation_p10"] == pytest.approx(b["template_correlation_p10"])
    assert template_diagnostics(raw, fs, [])["template_correlation_p10"] is None
    diagnostics_zero = diagnostics(np.zeros(fs * 10), fs)
    assert diagnostics_zero["matched_candidates_per_second"] is None


def test_policy_abstention_and_uncertain_truth_are_separate():
    m = policy_metrics([1, 1, 0, 0, -1], [0.8, np.nan, 0.1, 0.7, 0.2])
    assert m["unreadable_detected"] == 1 and m["unreadable_review"] == 1
    assert m["unreadable_warning_rate"] == 1 and m["readable_clearance"] == 0.5
    assert m["review"] == 1 and m["uncertain_reference"] == 1
    assert m["coverage"] == 0.8


def test_sparse_or_degenerate_patient_uncertainty_is_inconclusive():
    rows = [
        {**source(str(i), str(i)), "annotation": {"label": "unreadable" if i % 2 else "readable"}}
        for i in range(40)
    ]
    scores = np.array([float(i % 2) for i in range(40)])
    result = clustered_report(rows, scores, 0.5, repetitions=30)
    assert result["status"] == "inconclusive"
    assert all(b["lower_95"] is None for b in result["bounds"].values())


def test_rr_never_bridges_excluded_gap_and_utility_retains_original():
    beats = np.arange(0, 10, dtype=float)
    rr = restricted_rr(beats, [(0, 3), (6, 10)])
    assert rr == [1000] * 5
    report = measurement_report(beats, beats + 0.02, 10, [(0, 3), (6, 10)], [(0, 10)])
    assert report["original"]["timing_mae_ms"] == pytest.approx(20)
    assert report["original"]["heart_rate_mae_bpm"] == pytest.approx(0, abs=1e-10)
    assert report["readable_retention"] == 0.7
    assert report["original"]["reference_beats"] == 10
    assert report["quality_restricted_additional"]["reference_beats"] == 7


def test_synthetic_workflow_gates_calibration_freeze_and_single_use(tmp_path, monkeypatch):
    """Entirely synthetic contract fixtures; no patient data or research result is written."""
    from research.step8 import contracts
    from research.step8.contracts import fingerprint
    from research.step8.evaluation import calibrate, evaluate_frozen, freeze
    from research.step8.features import ADDITIONS, B_FEATURES, FEATURE_VERSION

    monkeypatch.setattr(contracts, "FINAL_CLAIMS_DIR", tmp_path / "final-patient-claims")

    rows = []
    for role, offset, people in (("development_pilot", 0, 20), ("calibration", 300, 20), ("final", 500, 40)):
        for person in range(1, people + 1):
            for window in range(20):
                row = source(f"{role}-{person}-{window}", f"{offset + person:03d}", role)
                label = window % 2
                values = {
                    k: float((2 * label - 1) * (2 + 0.01 * person + 0.005 * window))
                    for k in B_FEATURES + ADDITIONS
                }
                row.update(
                    waveform_sha256=fingerprint(row["case_id"]),
                    features=values,
                    feature_version=FEATURE_VERSION,
                    validity_status="available",
                    sampling_distribution="synthetic balanced software test only",
                    annotation={
                        "version": 1,
                        "complete": True,
                        "label": "unreadable" if label else "readable",
                        "reviewer_ids": ["synthetic1", "synthetic2"],
                        "qualification_verified": True,
                        "response_hashes": [
                            fingerprint("synthetic-reviewer-1"),
                            fingerprint("synthetic-reviewer-2"),
                        ],
                        "independent_responses": [
                            {
                                "case_id": row["case_id"],
                                "label": "unreadable" if label else "readable",
                                "contamination_intervals": [],
                            }
                            for _ in range(2)
                        ],
                        "disagreement": False,
                    },
                )
                row["feature_provenance"] = {
                    "values_sha256": fingerprint(values),
                    "waveform_sha256": row["waveform_sha256"],
                }
                if role == "final" and person > 20:
                    row.update(
                        dataset="VitalDB", domain="VitalDB", waveform_alignment_evidence="synthetic-test-only"
                    )
                rows.append(row)
    mechanism = {
        "version": 1,
        "qualified_review_complete": True,
        "evidence_hashes": ["synthetic-only"],
        "feature_mechanisms": {k: "synthetic gate exercise" for k in ADDITIONS},
    }
    result = run_experiment(rows, mechanism, tmp_path / "started.json")
    assert result["candidate"] is not None
    assert len(result["results"]["B"]["folds"]) == len(result["results"]["C"]["folds"]) == 20
    with pytest.raises(FileExistsError):
        run_experiment(rows, mechanism, tmp_path / "started.json")
    calibration = calibrate(result["candidate"], rows)
    assert calibration["status"] == "ready_for_frozen_evaluation"
    frozen = freeze(result["candidate"], calibration, rows, tmp_path / "frozen.json")
    changed = copy.deepcopy(rows)
    changed[-1]["lead_id"] = "different"
    with pytest.raises(GateError, match="frozen_manifest_changed"):
        evaluate_frozen(frozen, changed, tmp_path / "evaluation.json")
    evaluation = evaluate_frozen(frozen, rows, tmp_path / "evaluation.json")
    assert evaluation["status"] == "not_promoted"  # Perfect constant bootstrap estimates are inconclusive.
    assert set(evaluation["domains"]) == {"LTSTDB", "VitalDB"}
    with pytest.raises(FileExistsError):
        evaluate_frozen(frozen, rows, tmp_path / "evaluation.json")
    with pytest.raises(GateError, match="previously_scored_confirmation_patient"):
        evaluate_frozen(frozen, rows, tmp_path / "different-output-name.json")
