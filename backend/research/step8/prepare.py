"""Prepare development-only diagnostic packets; report new-patient readiness."""

import re
import zipfile
from pathlib import Path

from research.step8.contracts import (
    ROOT,
    TARGETS,
    fingerprint,
    read_json,
    require,
    validate_manifest,
    write_new,
)
from research.step8.features import diagnostics
from research.step8.review import build_packet, waveform_hash


def prepare_diagnostic(destination):
    from research.step4_qdb_review_packet import native_waveforms

    historical = read_json(ROOT / "backend/research/results/step7a3a-stagea-feature-redesign.json")
    rows = [dict(zip(historical["oof_columns"], r)) for r in historical["oof_rows"]]
    selected, missing = [], []
    for subject in ("100", "114", "124"):
        candidates = [r for r in rows if r["subject_id"] == subject and r["p_B"] is not None]
        used = set()
        for group in ("false_clearance", "unnecessary_warning"):
            errors = [
                r
                for r in candidates
                if (
                    (r["quality_class"] == 3 and r["p_B"] < 0.5)
                    if group == "false_clearance"
                    else (r["quality_class"] != 3 and r["p_B"] >= 0.5)
                )
            ]
            if not errors:
                missing.append(
                    {"subject": subject, "stratum": group, "reason": "no_saved_failure_in_this_stratum"}
                )
                continue
            error = min(errors, key=lambda r: (r["recording_id"], r["start_sample"]))
            correct = [
                r
                for r in candidates
                if r["quality_class"] == error["quality_class"]
                and (r["p_B"] >= 0.5) == (r["quality_class"] == 3)
                and (r["recording_id"], r["start_sample"]) not in used
            ]
            match = (
                min(
                    correct,
                    key=lambda r: (
                        r["recording_id"] != error["recording_id"],
                        abs(r["start_sample"] - error["start_sample"]),
                    ),
                )
                if correct
                else None
            )
            for row, stratum in ((error, group), (match, "matched_correct")):
                if row is None:
                    missing.append(
                        {"subject": subject, "stratum": "matched_correct", "reason": "no_same_class_match"}
                    )
                    continue
                identity = (row["recording_id"], row["start_sample"])
                if identity not in used:
                    selected.append({**row, "selection_stratum": stratum})
                    used.add(identity)
    audit = read_json(ROOT / "backend/research/reports/butqdb-label-audit.json")
    headers = {}
    with zipfile.ZipFile(audit["archive"]) as archive:
        for record in audit["records"]:
            if record["recording_id"] not in {r["recording_id"] for r in selected}:
                continue
            header = archive.read(record["dat_member"].replace(".dat", ".hea")).decode()
            match = re.search(r"([\d.]+)\((-?\d+)\)/(\w+)", header)
            require(match is not None, "unrecognized_gain_header")
            headers[record["recording_id"]] = {
                "gain": float(match[1]),
                "baseline": int(match[2]),
                "units": match[3],
            }
    cases = [{**r, "dataset": "BUT_QDB", "audit_case_id": f"DEV-{i:03d}"} for i, r in enumerate(selected)]
    waves, provenance = native_waveforms(cases, audit, headers)
    source_meta = {r["recording_id"]: r for r in audit["records"]}
    packet_rows, diagnostic_rows = [], []
    for row in cases:
        case_id, rid = row["audit_case_id"], row["recording_id"]
        raw = waves[case_id]
        meta = source_meta[rid]
        packet_rows.append(
            {
                "case_id": case_id,
                "dataset": "BUT_QDB",
                "patient_id": row["subject_id"],
                "patient_group": "BUT_QDB:" + row["subject_id"],
                "recording_id": rid,
                "lineage_id": "BUT_QDB:" + rid,
                "lead_id": "ECG",
                "role": "diagnostic",
                "domain": "BUT_QDB",
                "patient_identity_verified": True,
                "lineage_verified": True,
                "lead_verified": True,
                "alignment_verified": True,
                "qualification_document": "backend/research/reports/butqdb-label-audit.json",
                "units": "mV",
                "sampling_rate": 1000,
                "start_sample": row["start_sample"],
                "end_sample": row["end_sample"],
                "waveform_sha256": waveform_hash(raw),
                "source_sha256": meta["expected_dat_sha256"],
                "source_label": row["quality_class"],
                "historical_prediction_B": row["p_B"],
                "selection_stratum": row["selection_stratum"],
                "previously_exposed": True,
            }
        )
        diagnostic_rows.append(
            {
                "case_id": case_id,
                "subject_id": row["subject_id"],
                "recording_id": rid,
                "acquisition": headers[rid],
                "diagnostics": diagnostics(raw, 1000),
            }
        )
    packet = build_packet(packet_rows, waves, destination, "diagnostic")
    write_new(
        Path(destination) / "custodian/diagnostics.json",
        {
            "cases": diagnostic_rows,
            "missing_strata": missing,
            "waveform_provenance": provenance,
            "historical_oof_hash": fingerprint(historical),
            "causes": [
                "annotation_disagreement",
                "invalid_input",
                "shared_detector_error",
                "missed_contamination",
                "physiological_variation",
                "acquisition_difference",
                "unresolved",
            ],
            "expert_reviews": "not_assigned",
            "new_patient_quota_count": 0,
        },
    )
    return packet


def readiness(path, pilot=None):
    result = {
        "status": "awaiting_qualified_new_patients_and_reviewers",
        "qualified_new_windows": 0,
        "qualified_new_patients": 0,
        "reviewer_responses": 0,
        "targets": {k: {"windows": v[0], "patients": v[1]} for k, v in TARGETS.items()},
        "blocking_dependencies": [
            "Assign two qualified independent reviewers and a third adjudicator.",
            "Qualify additional LTSTDB patients with direct QRS labels; do not reuse exposed patients.",
            "Acquire and verify VitalDB waveform/time alignment or qualify another independent acquisition domain.",
            "Record related patient/recording/lead/derived-source identities before role assignment.",
        ],
        "rule": "Diagnostic packets count as zero new-patient annotation windows; no substitute historical patients or artificial labels.",
    }
    pilot = Path(pilot) if pilot is not None else ROOT / "backend/research/step8-output/annotation-pilot-v1"
    if (pilot / "readiness.json").exists():
        manifest = read_json(pilot / "packet/custodian/manifest.json")
        validate_manifest(manifest["cases"], enforce_targets=True)
        qualification = read_json(pilot / "qualification.json")
        result.update(
            status="pilot_source_windows_prepared_awaiting_reviewers_and_target_labels",
            qualified_new_windows=len(manifest["cases"]),
            qualified_new_patients=len({row["patient_group"] for row in manifest["cases"]}),
            qualification_level="Source identity, intervals, lead and retained waveform provenance; no expert labels yet.",
            pilot_packet_hash=manifest["packet_hash"],
            sampling_strata=qualification["sampling_strata"],
            sampling_shortfalls=[
                {"patient_id": record["patient_id"], **gap}
                for record in qualification["records"]
                for gap in record["sampling_shortfalls"]
            ],
            model_fitting_permitted=False,
            blocking_dependencies=[
                "Assign two qualified independent reviewers and a third adjudicator.",
                "Obtain direct QRS labels and verify readable/unreadable patient support; source URD enrichment was unavailable.",
                "Complete qualified failure-mechanism review before fitting.",
                "Collect prediction-independent calibration and final annotations from reserved patients.",
                "Qualify an independent second acquisition domain for final evaluation.",
            ],
        )
    write_new(path, result)
    return result
