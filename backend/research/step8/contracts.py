"""Source qualification and patient/lineage role isolation, before fitting."""

import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FINAL_CLAIMS_DIR = ROOT / "backend/research/step8-output/final-patient-claims"
COHORT_RESERVATIONS = ROOT / "docs/step8/cohort-reservations.json"
SUPERVISED = {"development_pilot", "calibration", "final"}
TARGETS = {"development_pilot": (400, 20), "calibration": (400, 20), "final": (800, 40)}


class GateError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise GateError(reason)


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def exposure_ledger():
    return read_json(ROOT / "docs/step8/exposure-ledger.json")


def patient_claim_keys(row):
    return [
        fingerprint(value)
        for value in (
            "group:" + row["patient_group"],
            "patient:" + row["dataset"] + ":" + row["patient_id"],
            "lineage:" + row["lineage_id"],
        )
    ]


def claim_final_patients(rows, frozen_hash):
    """Persistent single-use claims survive changed output names and new frozen files."""
    FINAL_CLAIMS_DIR.mkdir(parents=True, exist_ok=True)
    lock = FINAL_CLAIMS_DIR / "claim.lock"
    handle = lock.open("x", encoding="utf-8")
    try:
        with handle:
            keys = {key for row in rows for key in patient_claim_keys(row)}
            require(
                not any((FINAL_CLAIMS_DIR / (key + ".json")).exists() for key in keys),
                "final_patient_already_scored_fresh_confirmation_required",
            )
            for key in sorted(keys):
                write_new(
                    FINAL_CLAIMS_DIR / (key + ".json"),
                    {"frozen_hash": frozen_hash, "status": "final_scoring_started", "identity_sha256": key},
                )
    finally:
        lock.unlink()


def qualify(row, ledger=None):
    """Returns specific reasons, not guessed dataset equivalence or identity."""
    reasons = []
    for key in (
        "case_id",
        "dataset",
        "patient_id",
        "patient_group",
        "recording_id",
        "lineage_id",
        "lead_id",
        "role",
        "domain",
        "waveform_sha256",
        "source_sha256",
        "qualification_document",
    ):
        if not isinstance(row.get(key), str) or not row[key].strip():
            reasons.append("missing_" + key)
    for key in ("patient_identity_verified", "lineage_verified", "lead_verified", "alignment_verified"):
        if row.get(key) is not True:
            reasons.append(key + "_required")
    fs, start, end = row.get("sampling_rate"), row.get("start_sample"), row.get("end_sample")
    if (
        not isinstance(fs, (int, float))
        or isinstance(fs, bool)
        or not math.isfinite(fs)
        or fs <= 0
        or not isinstance(start, int)
        or isinstance(start, bool)
        or not isinstance(end, int)
        or start < 0
        or end <= start
    ):
        reasons.append("invalid_interval_or_timebase")
    elif end - start != round(10 * fs):
        reasons.append("requires_exact_ten_second_window")
    for key in ("source_sha256", "waveform_sha256"):
        value = row.get(key, "")
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            reasons.append("invalid_" + key)
    dataset, role = row.get("dataset"), row.get("role")
    if dataset in {"LTSTDB", "BUT_QDB"} and (
        len(row.get("patient_id", "")) != 3 or not row.get("patient_id", "").isdigit()
    ):
        reasons.append("canonical_three_digit_patient_code_required")
    if role not in SUPERVISED | {
        "diagnostic",
        "historical",
        "proxy_stress",
        "detector_benchmark",
        "development_native",
    }:
        reasons.append("unknown_role")
    if dataset not in {
        "BUT_QDB",
        "LTSTDB",
        "VitalDB",
        "SEU_AM_ECG",
        "ECGAssess",
        "Challenge2011",
        "Challenge2017",
        "MIT_BIH_NSTDB",
    }:
        reasons.append("unknown_dataset")
    if role in SUPERVISED:
        if COHORT_RESERVATIONS.exists():
            reserved = read_json(COHORT_RESERVATIONS)
            for assignment in reserved["assignments"]:
                if (dataset, row.get("patient_id")) != (assignment["dataset"], assignment["patient_id"]):
                    continue
                if role != assignment["role"]:
                    reasons.append("reserved_patient_role_mismatch")
                if row.get("cohort_id") != assignment["cohort_id"]:
                    reasons.append("reserved_patient_cohort_mismatch")
                if row.get("recording_id") not in assignment["records"]:
                    reasons.append("reserved_patient_record_mismatch")
                if row.get("patient_group") != assignment["patient_group"]:
                    reasons.append("reserved_patient_group_mismatch")
        if all(
            isinstance(row.get(k), str) and row[k]
            for k in ("patient_group", "dataset", "patient_id", "lineage_id")
        ) and any((FINAL_CLAIMS_DIR / (key + ".json")).exists() for key in patient_claim_keys(row)):
            reasons.append("previously_scored_confirmation_patient")
        if (
            row.get("target") != "qrs_identifiable_throughout_interval"
            or row.get("label_origin") != "new_direct_expert_annotation"
        ):
            reasons.append("requires_direct_interval_qrs_annotation")
        if dataset in {"Challenge2011", "Challenge2017", "MIT_BIH_NSTDB"}:
            reasons.append("dataset_reserved_for_separate_task")
        if dataset == "SEU_AM_ECG" and not row.get("authoritative_patient_linkage"):
            reasons.append("missing_authoritative_episode_patient_linkage")
        if dataset == "VitalDB" and not row.get("waveform_alignment_evidence"):
            reasons.append("missing_waveform_time_alignment_evidence")
        if dataset == "ECGAssess" and row.get("disputed_lead_association", True):
            reasons.append("disputed_lead_association_excluded")
        ledger = ledger if ledger is not None else exposure_ledger()
        exposed = ledger.get("patients", {}).get(dataset, [])
        if row.get("patient_id") in exposed or row.get("patient_group") in ledger.get("patient_groups", []):
            reasons.append("previously_exposed_patient_not_new")
        if row.get("previously_exposed") is not False:
            reasons.append("new_patient_exposure_not_established")
        if role in {"calibration", "final"} and row.get("selection") != "independent_of_model_predictions":
            reasons.append("prediction_independent_sampling_required")
    return sorted(set(reasons))


def validate_manifest(rows, require_labels=False, enforce_targets=False, ledger=None):
    require(bool(rows), "No qualified cases available")
    cases, groups, lineages, waves, patients = set(), {}, {}, {}, {}
    for row in rows:
        reasons = qualify(row, ledger)
        require(not reasons, str(row.get("case_id")) + ": " + ", ".join(reasons))
        require(row["case_id"] not in cases, "duplicate_case_id")
        cases.add(row["case_id"])
        role = row["role"]
        for mapping, key, label in (
            (groups, row["patient_group"], "patient_overlap"),
            (patients, (row["dataset"], row["patient_id"]), "patient_alias_overlap"),
            (lineages, row["lineage_id"], "source_lineage_overlap"),
        ):
            require(key not in mapping or mapping[key] == role, label)
            mapping[key] = role
        # Exact duplicates, including different aliases/leads/derived records, cannot add support.
        require(row["waveform_sha256"] not in waves, "duplicate_source_waveform")
        waves[row["waveform_sha256"]] = role
        if require_labels and role in SUPERVISED:
            ann = row.get("annotation", {})
            require(
                ann.get("version") == 1 and ann.get("complete") is True, "missing_complete_reviewer_evidence"
            )
            require(ann.get("label") in {"readable", "unreadable", "uncertain"}, "invalid_annotation_target")
            require(len(set(ann.get("reviewer_ids", []))) == 2, "independent_reviewers_required")
            require(
                ann.get("qualification_verified") is True and bool(ann.get("response_hashes")),
                "missing_annotation_provenance",
            )
            hashes = ann.get("response_hashes", [])
            require(
                len(hashes) == 2
                and all(
                    isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h)
                    for h in hashes
                ),
                "missing_two_response_hashes",
            )
            responses = ann.get("independent_responses", [])
            require(
                len(responses) == 2
                and all(
                    r.get("case_id") == row["case_id"]
                    and r.get("label") in {"readable", "unreadable", "uncertain"}
                    for r in responses
                ),
                "missing_independent_response_evidence",
            )
            disputed = any(
                responses[0].get(k) != responses[1].get(k)
                for k in ("label", "contamination_intervals", "morphology")
            )
            require(ann.get("disagreement") is disputed, "disagreement_provenance_mismatch")
            if not disputed:
                require(ann["label"] == responses[0]["label"], "consensus_label_mismatch")
            if ann.get("disagreement"):
                require(
                    ann.get("adjudicator_id") not in ann["reviewer_ids"] and bool(ann.get("adjudicator_id")),
                    "independent_adjudication_required",
                )
                require(
                    ann.get("adjudication", {}).get("label") == ann["label"]
                    and bool(ann.get("adjudication", {}).get("rationale")),
                    "missing_adjudication_evidence",
                )
    if enforce_targets:
        for role in {r["role"] for r in rows} & SUPERVISED:
            subset = [r for r in rows if r["role"] == role]
            windows, patients = TARGETS[role]
            require(
                len(subset) >= windows and len({r["patient_group"] for r in subset}) >= patients,
                "insufficient_collection_support_" + role,
            )
    return {"status": "passed", "cases": len(rows), "manifest_sha256": fingerprint(rows)}
