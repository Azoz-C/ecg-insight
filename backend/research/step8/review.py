"""Blinded offline packets and independently attributed annotation imports."""

import hashlib
import json
import re
import uuid
import zipfile
from pathlib import Path

import numpy as np

from research.step8.contracts import fingerprint, require, validate_manifest, write_new

VERSION = 1
PUBLIC_KEYS = {"case_id", "sampling_rate", "units", "raw"}


def waveform_hash(raw):
    return hashlib.sha256(np.asarray(raw, dtype="<f8").tobytes()).hexdigest()


def build_packet(rows, waveforms, destination, kind):
    require(kind in {"diagnostic", "new_patient"}, "unknown_packet_kind")
    validate_manifest(rows)
    require(all((r["role"] == "diagnostic") == (kind == "diagnostic") for r in rows), "mixed_packet_roles")
    destination = Path(destination)
    require(not destination.exists(), "packet_destination_already_exists")
    public, private = [], []
    # Random identifiers and order conceal source, native label and selection strata.
    shuffled = sorted(rows, key=lambda _: uuid.uuid4().hex)
    packet_id = uuid.uuid4().hex
    for row in shuffled:
        raw = np.asarray(waveforms[row["case_id"]], dtype=float)
        require(
            raw.ndim == 1 and len(raw) == row["end_sample"] - row["start_sample"],
            "waveform_interval_mismatch",
        )
        require(waveform_hash(raw) == row["waveform_sha256"], "waveform_integrity_failure")
        anonymous = uuid.uuid4().hex[:12]
        public.append(
            {
                "case_id": anonymous,
                "sampling_rate": row["sampling_rate"],
                "units": "mV",
                "raw": [float(v) if np.isfinite(v) else None for v in raw],
            }
        )
        require(row.get("units") == "mV", "explicit_physical_mV_conversion_required")
        private.append({**row, "case_id": anonymous, "original_case_id": row["case_id"]})
    public_hash = fingerprint(public)
    template = Path(__file__).with_name("reviewer.html").read_text(encoding="utf-8")
    for slot in ("R1", "R2"):
        folder = destination / slot
        folder.mkdir(parents=True)
        payload = {
            "version": VERSION,
            "packet_id": packet_id,
            "packet_hash": public_hash,
            "reviewer_slot": slot,
            "cases": public,
        }
        html = template.replace("__PACKET__", json.dumps(payload, allow_nan=False).replace("<", "\\u003c"))
        (folder / "index.html").write_text(html, encoding="utf-8")
        audit_bundle(folder)
        with zipfile.ZipFile(destination / (slot + ".zip"), "x", zipfile.ZIP_DEFLATED) as archive:
            archive.write(folder / "index.html", "index.html")
    manifest = {
        "version": VERSION,
        "packet_id": packet_id,
        "packet_hash": public_hash,
        "kind": kind,
        "cases": private,
        "reviewers_assigned": False,
        "new_patient_quota_count": 0 if kind == "diagnostic" else len(rows),
    }
    write_new(destination / "custodian" / "manifest.json", manifest)
    write_new(
        destination / "custodian" / "reviewer-registry.template.json",
        {
            "R1": {"person_id": "", "qualification": "", "verified": False},
            "R2": {"person_id": "", "qualification": "", "verified": False},
            "adjudicator": {"person_id": "", "qualification": "", "verified": False},
        },
    )
    return manifest


def audit_bundle(folder):
    folder = Path(folder)
    require(
        {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} == {"index.html"},
        "unexpected_file_in_blinded_bundle",
    )
    html = (folder / "index.html").read_text(encoding="utf-8")
    match = re.search(r'<script id="packet" type="application/json">(.*?)</script>', html, re.DOTALL)
    require(match is not None, "missing_public_payload")
    data = json.loads(match.group(1))
    require(
        set(data) == {"version", "packet_id", "packet_hash", "reviewer_slot", "cases"},
        "hidden_packet_metadata",
    )
    require(all(set(row) == PUBLIC_KEYS for row in data["cases"]), "hidden_case_metadata")
    require(
        data["version"] == VERSION and data["reviewer_slot"] in {"R1", "R2"}, "invalid_public_packet_identity"
    )
    require(fingerprint(data["cases"]) == data["packet_hash"], "public_packet_integrity_failure")
    template = Path(__file__).with_name("reviewer.html").read_text(encoding="utf-8")
    require(
        html == template.replace("__PACKET__", match.group(1)), "unapproved_reviewer_code_or_hidden_metadata"
    )
    return {
        "status": "passed",
        "cases": len(data["cases"]),
        "packet_hash": data["packet_hash"],
        "packet_id": data["packet_id"],
        "reviewer_slot": data["reviewer_slot"],
    }


def validate_responses(export, manifest, slot, registry):
    from research.step8.onboarding import validate_assignment

    require(
        export.get("version") == VERSION
        and export.get("packet_id") == manifest["packet_id"]
        and export.get("packet_hash") == manifest["packet_hash"],
        "annotation_version_or_packet_mismatch",
    )
    require(export.get("reviewer_slot") == slot, "reviewer_slot_mismatch")
    validate_assignment(registry, manifest)
    person = registry.get(slot, {})
    require(
        person.get("verified") is True
        and bool(person.get("qualification"))
        and bool(person.get("person_id")),
        "qualified_reviewer_not_assigned",
    )
    require(export.get("person_id") == person["person_id"], "reviewer_identity_mismatch")
    require(export.get("independent_review") is True, "independent_review_attestation_required")
    responses = export.get("responses", [])
    ids = [r.get("case_id") for r in responses]
    require(len(ids) == len(set(ids)), "duplicate_response")
    require(set(ids) == {r["case_id"] for r in manifest["cases"]}, "missing_or_unexpected_cases")
    for response in responses:
        require(response.get("label") in {"readable", "unreadable", "uncertain"}, "blank_or_invalid_response")
        for pair in response.get("contamination_intervals", []):
            require(
                isinstance(pair, list)
                and len(pair) == 2
                and all(isinstance(v, (int, float)) for v in pair)
                and 0 <= pair[0] < pair[1] <= 10,
                "invalid_contamination_interval",
            )
        require(isinstance(response.get("notes", ""), str), "invalid_reviewer_notes")
    return {r["case_id"]: r for r in responses}


def merge_reviews(manifest, first, second, registry, adjudications=None):
    a = validate_responses(first, manifest, "R1", registry)
    b = validate_responses(second, manifest, "R2", registry)
    people = [registry[slot]["person_id"] for slot in ("R1", "R2")]
    require(len(set(people)) == 2, "reviewer_independence_failure")
    disagreements = [
        key
        for key in a
        if any(
            a[key].get(field) != b[key].get(field)
            for field in ("label", "contamination_intervals", "morphology")
        )
    ]
    adj = {}
    if adjudications is not None:
        require(
            adjudications.get("version") == VERSION
            and adjudications.get("packet_hash") == manifest["packet_hash"],
            "adjudication_version_or_packet_mismatch",
        )
        person = registry.get("adjudicator", {})
        require(
            person.get("verified") is True
            and bool(person.get("qualification"))
            and bool(person.get("person_id"))
            and person["person_id"] not in people,
            "qualified_independent_adjudicator_required",
        )
        require(adjudications.get("person_id") == person["person_id"], "adjudicator_identity_mismatch")
        rows = adjudications.get("responses", [])
        require(len({r["case_id"] for r in rows}) == len(rows), "duplicate_adjudication")
        adj = {r["case_id"]: r for r in rows}
        require(set(adj) == set(disagreements), "adjudication_case_mismatch")
        for r in rows:
            require(
                r.get("label") in {"readable", "unreadable", "uncertain"} and bool(r.get("rationale")),
                "incomplete_adjudication",
            )
    output = []
    hashes = [fingerprint(first), fingerprint(second)]
    for row in manifest["cases"]:
        key = row["case_id"]
        disputed = key in disagreements
        answer = adj.get(key) if disputed else a[key]
        annotation = {
            "version": VERSION,
            "complete": answer is not None,
            "label": answer["label"] if answer else "uncertain",
            "reviewer_ids": people,
            "qualification_verified": True,
            "response_hashes": hashes,
            "disagreement": disputed,
            "independent_responses": [a[key], b[key]],
            "adjudicator_id": registry["adjudicator"]["person_id"] if key in adj else None,
            "adjudication": adj.get(key),
            "packet_hash": manifest["packet_hash"],
            "reviewer_assignment_sha256": registry["assignment_sha256"],
            "reviewer_protocol_sha256": registry["protocol_sha256"],
        }
        output.append({**row, "annotation": annotation})
    return {
        "status": "awaiting_adjudication" if disagreements and not adj else "complete",
        "rows": output,
        "disagreement_count": len(disagreements),
        "case_count": len(a),
        "reviewer_assignment": registry,
        "adjudication_template": {
            "version": VERSION,
            "packet_hash": manifest["packet_hash"],
            "person_id": "",
            "responses": [{"case_id": key, "label": "", "rationale": ""} for key in disagreements],
        },
    }
