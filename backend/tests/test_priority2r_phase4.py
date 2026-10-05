"""Synthetic and metadata-only gates before one-shot external scoring."""

import json

import numpy as np

from research.priority2.evaluation import BEAT_SYMBOLS, TOLERANCE_SECONDS, match_beats, references
from research.priority2r_phase4.acquire import DATA, RECORDS
from research.priority2r_phase4.analyze import bootstrap
from research.priority2r_phase4.manifest import LEADS, header_metadata
from research.priority2r_phase4.run import ALGOS, boundary_challenge, finite_spans, one_lead, preflight
from research.priority2r_phase4.setup import LOCK, OUT, ROOT, sha
from research.priority2r_xqrs_integration.study import _calibrate


def test_protocol_seal_and_lock_bytes():
    seal = json.loads((OUT / "phase4-protocol-seal.json").read_text(encoding="utf-8"))
    protocol = json.loads((OUT / "phase4-validation-protocol.json").read_text(encoding="utf-8"))
    lock = json.loads((LOCK / "locked-candidate-source-hashes.json").read_text(encoding="utf-8"))["sha256_by_path"]
    assert sha(OUT / "phase4-validation-protocol.json") == seal["protocol_sha256"]
    assert protocol["candidate"]["configuration_sha256"] == "97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a"
    assert all(sha(ROOT / path) == digest for path, digest in lock.items())
    assert protocol["algorithms"] == ["frozen_current_production_detector", "locked_R2R_C03", "faithful_WFDB_XQRS_4.3.1_default"]
    assert ALGOS == ("current", "c03", "faithful")
    assert protocol["dataset"]["records_intended"] == RECORDS
    assert set(protocol["frozen_reference_symbols"]) == BEAT_SYMBOLS
    assert not protocol["data_policy"]["full_record"].startswith("selected")
    contamination = json.loads((OUT / "phase4-contamination-check.json").read_text(encoding="utf-8"))
    assert contamination["outcome_bearing_hits"] == 0


def test_physical_unit_conversion_contract():
    values = np.array([-1.0, 0.0, 1.0])
    np.testing.assert_allclose(_calibrate(values, "mV"), values)
    np.testing.assert_allclose(_calibrate(values * 1000, "µV"), values)
    np.testing.assert_allclose(_calibrate(values / 1000, "V"), values)
    import pytest
    with pytest.raises(ValueError):
        _calibrate(values, "unknown")


def test_frozen_matching_uses_257_hz_temporal_rule():
    assert TOLERANCE_SECONDS == 0.150
    assert 38 / 257 < TOLERANCE_SECONDS < 39 / 257
    matches, _ = match_beats([1000], [1038], 257)
    assert matches == {0: 38}
    matches, _ = match_beats([1000], [1039], 257)
    assert matches == {}


def test_finite_observed_spans_are_maximal():
    assert finite_spans(np.array([np.nan, 1, 2, np.nan, 3, np.nan])) == [(1, 3), (4, 5)]


def test_official_metadata_enumeration_without_outcomes():
    manifest = json.loads((OUT / "phase4-incart-manifest.json").read_text(encoding="utf-8"))
    assert manifest["record_count"] == 75 and manifest["intended_record_leads"] == 900
    assert manifest["source_patient_count"] == 32
    assert len(manifest["records"]) == 75
    assert all(x["leads"] == LEADS and x["physical_units"] == ["mV"] * 12 for x in manifest["records"])
    assert all(header_metadata(x["record"])["patient_id"] == x["patient_id"] for x in manifest["records"])
    assert all((DATA / f"{x}.{ext}").exists() for x in RECORDS for ext in ("hea", "dat", "atr"))


def test_official_annotation_structure_after_protocol_seal():
    import wfdb

    assert (OUT / "phase4-protocol-seal.json").exists()
    for record in RECORDS:
        ann = wfdb.rdann(str(DATA / record), "atr")
        refs, symbols, flutter = references(ann, 462600)
        assert len(refs) == len(symbols)
        assert all(symbol in BEAT_SYMBOLS for symbol in symbols)
        assert all(0 <= a < b <= 462600 for a, b in flutter)


def test_preflight_and_data_role():
    role = json.loads((OUT / "phase4-data-role.json").read_text(encoding="utf-8"))
    if role["validation_data_now_exposed"]:
        assert role["role"].replace("\u00e2\u20ac\u201d", "\u2014") == "EXTERNAL VALIDATION \u2014 NOW EXPOSED"
        assert role["exposure_marked_before_first_score_utc"]
    else:
        assert len(preflight()) == 75


def test_synthetic_three_algorithms_and_boundary_are_serializable():
    fs = 257.0
    t = np.arange(20 * int(fs)) / fs
    raw = 0.01 * np.sin(2 * np.pi * t)
    refs = np.array([257, 514], dtype=int)
    symbols = np.array(["N", "V"])
    identity = {"patient_id": 0, "record": "SYN", "channel": 0, "lead": "I", "fs": fs}
    row = one_lead(raw, fs, refs, symbols, [], identity, "mV")
    assert set(row["algorithms"]) == set(ALGOS)
    assert row["algorithms"]["faithful"]["algorithm_identity"] == "wfdb_xqrs_4_3_1_default"
    assert row["algorithms"]["c03"]["algorithm_identity"] == "xqrs_initial_state_ablation"
    assert row["reference_support"] == 2
    json.dumps(row, allow_nan=False)
    challenge = boundary_challenge(raw, fs, refs, symbols, [], 257, identity, "mV")
    assert challenge["status"] == "scored"
    assert challenge["start"] == 257 - round(0.5 * 0.2 * fs)
    json.dumps(challenge, allow_nan=False)


def test_cluster_bootstrap_keeps_patient_totals_and_is_deterministic():
    counts = {
        1: {"current": {"tp": 8, "fp": 2, "fn": 2}, "c03": {"tp": 9, "fp": 3, "fn": 1}},
        2: {"current": {"tp": 20, "fp": 4, "fn": 5}, "c03": {"tp": 23, "fp": 7, "fn": 2}},
    }
    first = bootstrap(counts, "0" * 64)
    second = bootstrap(counts, "0" * 64)
    assert first == second
    assert first["estimate"]["sensitivity"]["delta"] == 32 / 35 - 28 / 35
    assert first["replicates"] == 10000
    assert first["patient_count"] == 2


def test_synthetic_first_qrs_change_has_locked_lineage():
    fs = 257
    t = np.arange(10 * fs) / fs
    centers = np.arange(0.1, 10, 1)
    raw = sum((np.exp(-0.5 * ((t - s) / 0.012) ** 2) -
               0.4 * np.exp(-0.5 * ((t - s - 0.02) / 0.018) ** 2)
               for s in centers), start=np.zeros_like(t))
    refs = np.array([round(s * fs) for s in centers])
    identity = {"patient_id": 0, "record": "SYN", "channel": 0, "lead": "I", "fs": fs}
    result = one_lead(raw, fs, refs, np.array(["N"] * len(refs)), [], identity, "mV")
    assert len(result["algorithms"]["c03"]["detections"]) > len(result["algorithms"]["faithful"]["detections"])
    assert result["changed_decisions"]
    assert all(x["lineage"] != "unexplained" for x in result["changed_decisions"])
    assert any(x["lineage"] == "direct_first_qrs_correction" for x in result["changed_decisions"])


def test_postvalidation_accounting_if_exposed():
    import pytest

    role = json.loads((OUT / "phase4-data-role.json").read_text(encoding="utf-8"))
    if not role["validation_data_now_exposed"]:
        pytest.skip("Prevalidation gate: no INCART outcomes scored yet")
    verification = json.loads((OUT / "phase4-verification.json").read_text(encoding="utf-8"))
    decision = json.loads((OUT / "phase4-decision.json").read_text(encoding="utf-8"))
    assert role["validation_data_now_exposed"] is True
    if decision["final_evidence_classification"] == "PHASE 4 INVALIDATED":
        assert verification["status"] == "invalidated_before_full_validation"
        assert verification["fully_persisted_record_leads"] == 168
        assert verification["primary_paired_analysis_performed"] is False
        assert verification["bootstrap_performed"] is False
        assert decision["eligible_patients"] == 0
        assert decision["eligible_record_leads"] == 0
        assert decision["partial_outcomes_used_for_inference"] is False
        return
    assert verification["record_leads"] == 900
    assert verification["patients"] == 32
    assert verification["leads"] == 12
    assert verification["all_tp_plus_fn_equal_support"]
    assert verification["patient_totals_reconcile"]
    assert verification["lead_totals_reconcile"]
    assert verification["execution_code_unchanged"]
    assert verification["protected_code_unchanged"]
    assert verification["official_data_unchanged"]
    assert all(verification["symbol_matched_reconciles"].values())
    assert all(verification["all_fp_reconcile"].values())
    assert decision["validation_data_now_exposed"]


def test_postvalidation_boundary_design_if_exposed():
    import math

    import pytest

    from research.priority2r_phase4.run import RECORD_OUT, REF_PERIOD_SECONDS

    role = json.loads((OUT / "phase4-data-role.json").read_text(encoding="utf-8"))
    if not role["validation_data_now_exposed"]:
        pytest.skip("Prevalidation gate: no INCART outcomes scored yet")
    if not role["validation_data_now_exposed"]:
        pytest.skip("Prevalidation gate: no INCART outcomes scored yet")
    decision = json.loads((OUT / "phase4-decision.json").read_text(encoding="utf-8"))
    if decision["final_evidence_classification"] == "PHASE 4 INVALIDATED":
        completed = json.loads((OUT / "phase4-invalidated-run.json").read_text(encoding="utf-8"))
        records = completed["fully_persisted_records"]
        assert {path.stem for path in RECORD_OUT.glob("*.json")} == set(records)
    else:
        records = RECORDS
    for record in records:
        data = json.loads((RECORD_OUT / f"{record}.json").read_text(encoding="utf-8"))
        target = data["boundary_selected_reference_sample"]
        assert target is not None
        assert target >= math.ceil(60 * 257)
        assert target <= 462600 - 1 - math.ceil(10 * 257)
        assert len(data["boundary"]) == 12
        for row in data["boundary"]:
            assert row["selected_reference_sample"] == target
            assert row["start"] == target - round(0.5 * REF_PERIOD_SECONDS * 257)
            assert row["end"] == target + math.ceil(10 * 257) + 1
