"""Human reviewer onboarding, packet-bound assignment and local handoff preparation."""

import hashlib
import shutil
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

from research.step8.contracts import fingerprint, read_json, require, write_new
from research.step8.review import audit_bundle

SLOTS = ("R1", "R2", "adjudicator")
PROTOCOL = Path(__file__).with_name("reviewer-protocol.md")


def protocol_hash():
    return hashlib.sha256(PROTOCOL.read_bytes()).hexdigest()


def packet_identity(manifest):
    return {
        "packet_id": manifest["packet_id"],
        "packet_hash": manifest["packet_hash"],
        "manifest_sha256": fingerprint(manifest),
        "protocol_sha256": protocol_hash(),
    }


def candidate_template(manifest):
    return {
        "version": 1,
        **packet_identity(manifest),
        **{
            slot: {
                "person_id": "",
                "qualification": "",
                "ecg_experience": "",
                "participation_agreed": False,
                "independent_review_agreed": False,
                "protocol_read": False,
                "has_seen_packet_answers_or_predictions": None,
                "attested_on": "",
                "verification": {
                    "confirmed": False,
                    "verified_by": "",
                    "verified_on": "",
                    "evidence_reference": "",
                },
            }
            for slot in SLOTS
        },
    }


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def person_key(value):
    return " ".join(value.split()).casefold() if isinstance(value, str) else ""


def recorded_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value) <= datetime.now(UTC).date()
    except ValueError:
        return False


def assignment_issues(candidates, manifest):
    """Checks documented evidence only. A human custodian must verify its truth."""
    issues = []
    if candidates.get("version") != 1:
        issues.append("candidate_registry_version_mismatch")
    for key, value in packet_identity(manifest).items():
        if candidates.get(key) != value:
            issues.append(key + "_mismatch")
    people = []
    for slot in SLOTS:
        person = candidates.get(slot)
        if not isinstance(person, dict):
            issues.append(slot + ":missing_candidate")
            continue
        for key in ("person_id", "qualification", "ecg_experience"):
            if not nonempty(person.get(key)):
                issues.append(slot + ":missing_" + key)
        identity = person_key(person.get("person_id"))
        if identity:
            people.append(identity)
        for key in ("participation_agreed", "independent_review_agreed", "protocol_read"):
            if person.get(key) is not True:
                issues.append(slot + ":" + key + "_required")
        if person.get("has_seen_packet_answers_or_predictions") is not False:
            issues.append(slot + ":blinding_attestation_required")
        if not recorded_date(person.get("attested_on")):
            issues.append(slot + ":valid_attestation_date_required")
        verification = person.get("verification", {})
        if not isinstance(verification, dict):
            verification = {}
        if verification.get("confirmed") is not True:
            issues.append(slot + ":qualification_verification_required")
        for key in ("verified_by", "evidence_reference"):
            if not nonempty(verification.get(key)):
                issues.append(slot + ":missing_" + key)
        if identity and identity == person_key(verification.get("verified_by")):
            issues.append(slot + ":self_verification_not_accepted")
        if not recorded_date(verification.get("verified_on")):
            issues.append(slot + ":valid_verification_date_required")
    if len(set(people)) != len(people):
        issues.append("reviewer_independence_failure")
    return sorted(set(issues))


def reviewer_status(candidates, manifest):
    issues = assignment_issues(candidates, manifest)
    return {
        "status": "ready_for_assignment" if not issues else "awaiting_verified_reviewers",
        "packet_id": manifest["packet_id"],
        "case_count": len(manifest["cases"]),
        "ready_for_assignment": not issues,
        "blocking_reasons": issues,
        "slots": {
            slot: "ready" if not any(r.startswith(slot + ":") for r in issues) else "incomplete"
            for slot in SLOTS
        },
        "human_responses_created": 0,
        "messages_sent": 0,
        "verification_limit": "Software validates recorded evidence; it does not authenticate professional credentials or human consent.",
    }


def assign_reviewers(candidates, manifest):
    issues = assignment_issues(candidates, manifest)
    require(not issues, "; ".join(issues))
    registry = {
        "version": 2,
        **packet_identity(manifest),
        "candidate_record_sha256": fingerprint(candidates),
        "assigned_at_utc": datetime.now(UTC).isoformat(),
        **{slot: {**candidates[slot], "verified": True} for slot in SLOTS},
    }
    registry["assignment_sha256"] = fingerprint(registry)
    return registry


def validate_assignment(registry, manifest):
    require(registry.get("version") == 2, "documented_reviewer_assignment_required")
    unsigned = {key: value for key, value in registry.items() if key != "assignment_sha256"}
    require(
        registry.get("assignment_sha256") == fingerprint(unsigned), "reviewer_assignment_integrity_failure"
    )
    candidate = {
        "version": 1,
        **{key: registry.get(key) for key in packet_identity(manifest)},
        **{slot: registry.get(slot) for slot in SLOTS},
    }
    issues = assignment_issues(candidate, manifest)
    require(not issues, "; ".join(issues))
    require(all(registry[slot].get("verified") is True for slot in SLOTS), "qualified_reviewers_required")
    return registry["assignment_sha256"]


def prepare_onboarding(manifest, destination):
    destination = Path(destination)
    require(not destination.exists(), "onboarding_destination_already_exists")
    candidates = candidate_template(manifest)
    destination.mkdir(parents=True)
    shutil.copyfile(PROTOCOL, destination / "reviewer-instructions.md")
    write_new(destination / "custodian/candidate-registry.template.json", candidates)
    status = reviewer_status(candidates, manifest)
    write_new(destination / "custodian/readiness.json", status)
    cases = len(manifest["cases"])
    workload = (
        f"{cases / 120:.1f}–{cases / 60:.1f} hours" if cases >= 60 else f"{cases / 2:g}–{cases:g} minutes"
    )
    invitation = f"""Subject: Invitation to independently review ECG research waveforms

We are seeking two qualified ECG reviewers and a separate adjudicator for a research project about signal readability.

Each independent reviewer would assess {cases} ten-second raw ECG windows using an offline interface, recording whether QRS complexes are identifiable throughout each interval, any uncertain or contaminated intervals, and notes. No model predictions, source answer keys or predicted beat markers are shown.

At 30–60 seconds per case, the initial estimate is {workload} per independent reviewer, before onboarding, breaks and difficult cases. Adjudication time depends on disagreements. Timing, availability, compensation and recognition are to be agreed with the project lead; no commitment has been made.

If interested, please provide your project person ID or name, ECG-reading qualifications/training and relevant practical experience, availability, and whether you agree to independent blinded review under the attached instructions. Please disclose any prior access to this packet's answer keys or model predictions. The project custodian will verify qualifications before assignment.

This is an invitation draft. Recipient and sender details must be supplied by the project lead. No message has been sent.
"""
    (destination / "recruitment-draft.txt").write_text(invitation, encoding="utf-8")
    for slot in SLOTS:
        form = f"""# Reviewer intake — {slot}

Packet: `{manifest["packet_id"]}`. Read `reviewer-instructions.md` before answering.

- Name or stable project person ID:
- ECG-reading role, qualification and training:
- Relevant experience reading noisy ECG and unusual rhythms:
- Availability for the assigned role:
- Agree to participate? (yes/no):
- Agree to independent review under the supplied instructions? (yes/no):
- Have you read those instructions? (yes/no):
- Have you seen this packet's answer keys or model predictions? (yes/no; explain any exposure):
- Date of your attestation (YYYY-MM-DD):

Return this form privately to the project custodian. Do not include patient information or identity-document numbers. Qualification evidence should be a relevant professional/training reference that the custodian can check.

Custodian record (completed after checking, not by the applicant):

- Qualification evidence/reference checked:
- Checked by (person ID):
- Check date (YYYY-MM-DD):
- Qualification accepted for this research task? (yes/no):

All fields are intentionally blank. An intake form is not a reviewer assignment or an annotation.
"""
        (destination / f"{slot}-intake.md").write_text(form, encoding="utf-8")
    (destination / "README.md").write_text(
        "# Reviewer onboarding\n\nNo reviewers are assigned and no invitations have been sent.\n\n"
        "1. The project lead chooses potential reviewers and agrees availability, compensation and recognition.\n"
        "2. Use the recruitment draft and give each candidate their intake form and reviewer instructions.\n"
        "3. The custodian verifies ECG qualifications, records genuine consent and checks that the three people are distinct.\n"
        "4. Copy the candidate registry template to a new local file and transcribe the real evidence. Never prefill acceptance or verification.\n"
        "5. Run `reviewer-status`, then `assign-reviewers`. Assignment is blocked until every role qualifies.\n"
        "6. Run `release-reviewers` to create local handoff files; it does not send anything. Keep the custodian registry private.\n"
        "7. Preserve independent exports and import them using the assigned registry. Adjudicate after both reviews are complete.\n\n"
        "Existing packet files and historical artifacts are unchanged. Recruitment does not establish scientific target performance.\n",
        encoding="utf-8",
    )
    return status


def release_reviewers(packet, manifest, registry, destination):
    assignment_hash = validate_assignment(registry, manifest)
    packet, destination = Path(packet), Path(destination)
    require(not destination.exists(), "reviewer_release_destination_already_exists")
    require(read_json(packet / "custodian/manifest.json") == manifest, "release_packet_manifest_mismatch")
    for slot in ("R1", "R2"):
        audit = audit_bundle(packet / slot)
        require(audit["packet_hash"] == manifest["packet_hash"], "release_packet_hash_mismatch")
        require(
            audit["packet_id"] == manifest["packet_id"] and audit["reviewer_slot"] == slot,
            "release_reviewer_slot_or_packet_mismatch",
        )
        with zipfile.ZipFile(packet / (slot + ".zip")) as archive:
            require(
                archive.namelist() == ["index.html"]
                and archive.read("index.html") == (packet / slot / "index.html").read_bytes(),
                "release_archive_blinding_failure",
            )
    destination.mkdir(parents=True)
    artifacts = {}
    for slot in ("R1", "R2"):
        shutil.copyfile(packet / (slot + ".zip"), destination / (slot + ".zip"))
        artifacts[slot + ".zip"] = hashlib.sha256((destination / (slot + ".zip")).read_bytes()).hexdigest()
        (destination / (slot + "-assignment.txt")).write_text(
            f"Reviewer slot: {slot}\nPerson ID: {registry[slot]['person_id']}\nPacket: {manifest['packet_id']}\n"
            f"Read reviewer-instructions.md and use only {slot}.zip. Return responses privately to the custodian.\n",
            encoding="utf-8",
        )
    shutil.copyfile(PROTOCOL, destination / "reviewer-instructions.md")
    result = {
        "status": "prepared_for_manual_delivery",
        "messages_sent": 0,
        "assignment_sha256": assignment_hash,
        **packet_identity(manifest),
        "zip_sha256": artifacts,
        "distribution": "Give each reviewer only their ZIP, their assignment note and reviewer-instructions.md. Keep this release manifest and the other reviewer's files private.",
    }
    write_new(destination / "custodian/release-manifest.json", result)
    return result
