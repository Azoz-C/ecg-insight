"""Onboarding fixtures are synthetic. They never create actual reviewer assignments."""

import copy
import json
import zipfile

import numpy as np
import pytest

from research.step8.contracts import GateError, read_json
from research.step8.onboarding import (
    assign_reviewers,
    assignment_issues,
    candidate_template,
    prepare_onboarding,
    release_reviewers,
    reviewer_status,
    validate_assignment,
)
from research.step8.review import build_packet, merge_reviews, waveform_hash


@pytest.fixture
def packet(tmp_path):
    raw = np.sin(np.arange(2500) / 20)
    row = {
        "case_id": "test-case",
        "dataset": "BUT_QDB",
        "patient_id": "100",
        "patient_group": "BUT_QDB:100",
        "recording_id": "synthetic",
        "lineage_id": "synthetic",
        "lead_id": "ECG",
        "role": "diagnostic",
        "domain": "synthetic",
        "patient_identity_verified": True,
        "lineage_verified": True,
        "lead_verified": True,
        "alignment_verified": True,
        "qualification_document": "synthetic-only",
        "sampling_rate": 250,
        "start_sample": 0,
        "end_sample": 2500,
        "waveform_sha256": waveform_hash(raw),
        "source_sha256": "a" * 64,
        "units": "mV",
    }
    manifest = build_packet([row], {"test-case": raw}, tmp_path / "packet", "diagnostic")
    return manifest, tmp_path / "packet"


def qualified_candidates(manifest):
    candidates = candidate_template(manifest)
    for slot in ("R1", "R2", "adjudicator"):
        candidates[slot].update(
            person_id="test-" + slot,
            qualification="Synthetic qualification",
            ecg_experience="Synthetic ECG experience",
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
    return candidates


def test_blank_onboarding_never_assigns_people_or_creates_labels(packet, tmp_path):
    manifest, _ = packet
    destination = tmp_path / "onboarding"
    status = prepare_onboarding(manifest, destination)
    assert status["status"] == "awaiting_verified_reviewers"
    assert not status["ready_for_assignment"]
    assert status["human_responses_created"] == status["messages_sent"] == 0
    candidates = read_json(destination / "custodian/candidate-registry.template.json")
    for slot in ("R1", "R2", "adjudicator"):
        assert candidates[slot]["person_id"] == ""
        assert candidates[slot]["verification"]["confirmed"] is False
    with pytest.raises(GateError, match="qualification_verification_required"):
        assign_reviewers(candidates, manifest)
    with pytest.raises(GateError, match="already_exists"):
        prepare_onboarding(manifest, destination)


def test_qualification_consent_blinding_and_identity_fail_closed(packet):
    manifest, _ = packet
    candidates = qualified_candidates(manifest)
    assert assignment_issues(candidates, manifest) == []
    for field, value, expected in [
        ("qualification", " ", "missing_qualification"),
        ("ecg_experience", "", "missing_ecg_experience"),
        ("participation_agreed", False, "participation_agreed_required"),
        ("independent_review_agreed", False, "independent_review_agreed_required"),
        ("has_seen_packet_answers_or_predictions", True, "blinding_attestation_required"),
        ("attested_on", "not a date", "valid_attestation_date_required"),
    ]:
        bad = copy.deepcopy(candidates)
        bad["R1"][field] = value
        with pytest.raises(GateError, match=expected):
            assign_reviewers(bad, manifest)
    bad = copy.deepcopy(candidates)
    bad["adjudicator"]["person_id"] = " TEST-r1 "
    assert "reviewer_independence_failure" in assignment_issues(bad, manifest)
    bad = copy.deepcopy(candidates)
    bad["R1"]["verification"]["verified_by"] = bad["R1"]["person_id"]
    with pytest.raises(GateError, match="self_verification"):
        assign_reviewers(bad, manifest)


def test_assignment_is_bound_to_packet_protocol_and_recorded_evidence(packet):
    manifest, _ = packet
    candidates = qualified_candidates(manifest)
    assigned = assign_reviewers(candidates, manifest)
    assert validate_assignment(assigned, manifest) == assigned["assignment_sha256"]
    bad = copy.deepcopy(assigned)
    bad["R1"]["qualification"] = "changed after assignment"
    with pytest.raises(GateError, match="assignment_integrity"):
        validate_assignment(bad, manifest)
    with pytest.raises(GateError, match="packet_hash_mismatch"):
        validate_assignment(assigned, {**manifest, "packet_hash": "b" * 64})
    candidates["protocol_sha256"] = "b" * 64
    with pytest.raises(GateError, match="protocol_sha256_mismatch"):
        assign_reviewers(candidates, manifest)


def test_release_preserves_blinded_archives_and_is_not_a_send(packet, tmp_path):
    manifest, folder = packet
    registry = assign_reviewers(qualified_candidates(manifest), manifest)
    destination = tmp_path / "release"
    result = release_reviewers(folder, manifest, registry, destination)
    assert result["status"] == "prepared_for_manual_delivery" and result["messages_sent"] == 0
    for slot in ("R1", "R2"):
        assert (destination / (slot + ".zip")).read_bytes() == (folder / (slot + ".zip")).read_bytes()
        with zipfile.ZipFile(destination / (slot + ".zip")) as archive:
            assert archive.namelist() == ["index.html"]
            assert b"Synthetic qualification" not in archive.read("index.html")
    with pytest.raises(GateError, match="already_exists"):
        release_reviewers(folder, manifest, registry, destination)
    with zipfile.ZipFile(folder / "R1.zip", "a") as archive:
        archive.writestr("secret.json", json.dumps({"model_prediction": 0.99}))
    with pytest.raises(GateError, match="archive_blinding_failure"):
        release_reviewers(folder, manifest, registry, tmp_path / "bad-release")
    assert not (tmp_path / "bad-release").exists()


def test_import_requires_documented_assignment_and_preserves_its_provenance(packet):
    manifest, _ = packet
    registry = assign_reviewers(qualified_candidates(manifest), manifest)

    def response(slot):
        return {
            "version": 1,
            "packet_id": manifest["packet_id"],
            "packet_hash": manifest["packet_hash"],
            "reviewer_slot": slot,
            "person_id": registry[slot]["person_id"],
            "independent_review": True,
            "responses": [
                {
                    "case_id": manifest["cases"][0]["case_id"],
                    "label": "uncertain",
                    "notes": "synthetic only",
                    "contamination_intervals": [],
                }
            ],
        }

    a, b = response("R1"), response("R2")
    with pytest.raises(GateError, match="documented_reviewer_assignment"):
        merge_reviews(manifest, a, b, {slot: registry[slot] for slot in ("R1", "R2", "adjudicator")})
    result = merge_reviews(manifest, a, b, registry)
    assert result["reviewer_assignment"] == registry
    assert result["rows"][0]["annotation"]["reviewer_assignment_sha256"] == registry["assignment_sha256"]
    assert result["rows"][0]["annotation"]["label"] == "uncertain"
    assert reviewer_status(qualified_candidates(manifest), manifest)["ready_for_assignment"]


def test_release_rejects_swapped_reviewer_bundles(packet, tmp_path):
    manifest, folder = packet
    registry = assign_reviewers(qualified_candidates(manifest), manifest)
    (folder / "R1/index.html").write_bytes((folder / "R2/index.html").read_bytes())
    (folder / "R1.zip").write_bytes((folder / "R2.zip").read_bytes())
    with pytest.raises(GateError, match="release_reviewer_slot_or_packet_mismatch"):
        release_reviewers(folder, manifest, registry, tmp_path / "swapped")
    assert not (tmp_path / "swapped").exists()
