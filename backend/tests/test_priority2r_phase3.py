"""Phase 3 tooling contracts; no production policy or scientific tolerance added."""

import subprocess
from copy import deepcopy

import numpy as np
import pytest

from research.priority2.evaluation import BEAT_SYMBOLS, noise_schedule
from research.priority2r.candidates import CANDIDATES, candidate_config, run_candidate
from research.priority2r.experiments import array_hash, trace_metadata
from research.priority2r.trace import trace_detector
from research.priority2r_phase3.audits import c01_blocks, c02_lineage
from research.priority2r_phase3.common import (
    DOCS,
    IDS,
    P2,
    P2R,
    ROOT,
    checked_id,
    digest,
    object_hash,
    read,
    require_protocol,
    verify_source_baselines,
)
from research.priority2r_phase3.decision import choose, emit_decision, lock_payload
from research.priority2r_phase3.replay import infer, known_input, verify_trace


def test_protocol_and_registered_source_configuration_are_frozen():
    protocol = require_protocol()
    assert tuple(CANDIDATES) == IDS[1:]
    assert protocol["reference_inclusion"] == sorted(BEAT_SYMBOLS)
    assert protocol["inclusive_tolerance_seconds"] == 0.150
    for candidate in read(P2R / "candidate-registry.json")["candidates"]:
        identity = candidate["candidate_id"]
        assert protocol["candidate_configuration"][identity] == candidate_config(identity).to_dict()
        assert object_hash(candidate["configuration"]) == protocol["candidate_config_sha256"][identity]


@pytest.mark.parametrize(
    "identity",
    [
        "C03",
        "C01+C02",
        "R2R-C01+R2R-C02",
        "endpoint_off",
        "refinement_off",
        "oracle_display",
        "candidate_distance_off",
    ],
)
def test_no_unapproved_variant_can_enter_gate(identity):
    with pytest.raises(ValueError, match="Phase 3 allows"):
        checked_id(identity)


@pytest.mark.parametrize(
    "database,record", [("external", "100"), ("mitdb", "../external/100"), ("nstdb", "not-registered")]
)
def test_quarantine_before_reading_signal(database, record, monkeypatch):
    monkeypatch.setattr(
        "research.priority2r_phase3.replay.read_known_record",
        lambda *args: pytest.fail("External data opened"),
    )
    with pytest.raises(ValueError, match="quarantine"):
        known_input(database, record)


def test_frozen_nstdb_inputs_schedule_and_comparator():
    protocol = require_protocol()
    for name, key in (
        ("dataset-manifest.json", "data_manifest_sha256"),
        ("nstdb-intervals.json", "nstdb_interval_manifest_sha256"),
        ("reference-inclusion.json", "reference_inclusion_manifest_sha256"),
    ):
        assert digest(P2 / name) == protocol[key]
    assert digest(ROOT / "backend/research/priority2/evaluation.py") == protocol["evaluator_sha256"]
    intervals = read(P2 / "nstdb-intervals.json")
    inventory = [row for row in read(P2 / "channel-inventory.json") if row["database"] == "nstdb"]
    assert len(inventory) == 24
    assert {row["parent_record"] for row in inventory} == {"118", "119"}
    assert {row["snr_db"] for row in inventory} == {-6, 0, 6, 12, 18, 24}
    for row in inventory:
        actual = [
            {key: value[key] for key in ("start", "end", "condition")}
            for value in intervals
            if value["record"] == row["record"]
        ]
        assert actual == noise_schedule(row["samples"], row["fs"])


@pytest.mark.parametrize("identity", IDS[1:])
def test_replay_adapter_exact_candidate_and_gap_isolation(identity):
    t = np.arange(6000) / 360
    raw = np.sin(2 * np.pi * 1.1 * t) ** 15
    spans = [(0, 2100), (2300, len(raw))]
    raw[2100:2300] = np.nan
    traces, unavailable = infer(raw, 360, spans)
    expected, old_unavailable = run_candidate(identity, raw, 360, spans)
    assert unavailable == old_unavailable == []
    for left, right in zip(traces[identity], expected, strict=True):
        assert left.offset == right.offset
        assert left.oracle is None
        assert left.blocks == right.blocks
        for name in left.arrays:
            np.testing.assert_array_equal(left.arrays[name], right.arrays[name])
        np.testing.assert_array_equal(left.final_original, right.final_original)


def test_c01_zero_origin_and_block_formula_audit():
    t = np.arange(6000) / 360
    raw = np.sin(2 * np.pi * 1.1 * t) ** 15
    traces, _ = infer(raw, 360, [(0, len(raw))])
    baseline, candidate = traces["baseline"][0], traces["R2R-C01"][0]
    rows = c01_blocks(baseline, candidate, baseline.blocks, baseline.arrays["energy"])
    assert rows and all(row["threshold_equal_full"] and not row["support_clipped_vs_full"] for row in rows)
    np.testing.assert_array_equal(baseline.final_original, candidate.final_original)


def test_c02_audit_frozen_phase2_synthetic_competition_and_detects_corruption():
    # The already exposed Phase 2 decision fixture: synthetic downstream input only.
    energy, waveform = np.zeros(1200), np.zeros(1200)
    energy[100], energy[126] = 2, 1
    waveform[109], waveform[119] = 2, 3
    baseline = trace_detector(waveform, 100, diagnostic_oracle={"energy": energy})
    candidate = trace_detector(
        waveform, 100, config=candidate_config("R2R-C02"), diagnostic_oracle={"energy": energy}
    )
    counts, events = c02_lineage(baseline, candidate)
    assert counts["direct_energy_coordinate_comparison"] == 1
    assert counts["removed_final_samples"] == counts["added_final_samples"] == 1
    assert any(
        row["baseline"]["previous_refined_energy"] == 0 and row["baseline"]["previous_candidate_energy"] == 2
        for row in events
    )
    candidate.refinements[-1]["decision"] = "replace_previous"
    with pytest.raises(AssertionError):
        c02_lineage(baseline, candidate)


def test_exact_replay_checker_rejects_peak_drift():
    t = np.arange(4000) / 360
    traces, _ = infer(np.sin(2 * np.pi * t) ** 15, 360, [(0, len(t))])
    trace = traces["R2R-C02"][0]
    stored = {"traces": [trace_metadata(trace)], "peaks_sha256": array_hash(trace.final_original)}
    verify_trace([trace], stored)
    stored["peaks_sha256"] = "0" * 64
    with pytest.raises(AssertionError):
        verify_trace([trace], stored)


def gates(status="PASS"):
    return {
        identity: {gate: {"status": status, "explanation": "Deterministic gate fixture"} for gate in "ABCDEF"}
        for identity in IDS[1:]
    }


def test_lock_neither_does_not_create_lock_artifacts(tmp_path):
    values = gates()
    for identity in IDS[1:]:
        values[identity]["F"]["status"] = "FAIL"
    decision = emit_decision(tmp_path, values, {}, {"fixture": True}, {"reason": "scope"})
    assert decision == "LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT"
    assert (tmp_path / "phase3-return-to-development.json").is_file()
    assert not list(tmp_path.glob("locked-*"))
    assert not list(tmp_path.glob("phase4-*"))


@pytest.mark.parametrize("status", ["FAIL", "UNRESOLVED"])
def test_any_failed_or_unresolved_gate_blocks_lock(status):
    for gate in "ABCDEF":
        values = gates()
        values["R2R-C01"][gate]["status"] = status
        values["R2R-C02"]["F"]["status"] = "FAIL"
        assert choose(values).startswith("LOCK NEITHER")


def test_no_arbitrary_tiebreak_and_deterministic_lock_payload():
    assert choose(gates()).startswith("LOCK NEITHER")
    values = gates()
    values["R2R-C02"]["F"]["status"] = "FAIL"
    assert choose(values) == "LOCK C01"
    protocol = require_protocol()
    one = lock_payload("R2R-C01", protocol, {"a": 1, "b": 2})
    two = lock_payload("R2R-C01", deepcopy(protocol), {"b": 2, "a": 1})
    assert object_hash(one) == object_hash(two)
    with pytest.raises(ValueError):
        lock_payload("C01+C02", protocol, {})


def test_protected_source_and_models_unchanged():
    protocol = require_protocol()
    # Priority #3 assistant/history paths are authorized by their own phase
    # freezes. Priority #4 added the ECG viewer and NeuroKit2 dependency/lock;
    # preserve Phase 3's historical hashes while checking those exact files
    # against the separately pinned Priority #4R starting freeze.
    priority4r_freeze = ROOT / "docs/priority4r/priority4r-start-freeze-2026-11-03.json"
    assert digest(priority4r_freeze) == "b3dea604a5bc3df43db518e78a179d9430590bb2305048a21372082f5322ecf2"
    freeze = read(priority4r_freeze)
    current_hashes = {row["path"]: row["sha256"] for row in freeze["relevant_source_sha256"]}
    # Keep the historical P4R pin and explicitly enumerate exact later
    # Priority 5/5R revisions. This is not a path exemption: any other bytes
    # fail. Priority 5R started with an existing user legend edit; the two 5R
    # viewer variants differ only by that conditional legend. Details and the
    # starting-state provenance are in docs/priority5r/source-guard-audit.md.
    accepted_viewer = {
        "5e914f77b0974898b59ccee116032bf520b67fd42dce786b0990968525819cc9",
        "6ef16dc0c5ab52a57a8a91a00b0eeb98b18224886a58c002c7154c2ef4daac1a",
        "314f46d5306a8c7f629833189c04b74d9c878e765cfe3f27976058239ee02444",
        "c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9",
        # Independent committed loading-state legend; original user edit remains unstaged.
        "4d7db3aa0512f481a8c626964752ca07b2ed8cef85b373ff2f5c9b838d6da022",
    }
    later_hashes = {
        "frontend/components/ecg/ecg-viewer.tsx": accepted_viewer,
        "frontend/components/ecg/quality-panel.tsx": {
            protocol["baseline_source_sha256"]["frontend/components/ecg/quality-panel.tsx"],
            "d9f0873cfc3fc94c90f987c6d3d86443100d2e5eb00559a34b9fcc0d46b4d5c4",
        },
        "frontend/components/ecg/workspace.tsx": {
            protocol["baseline_source_sha256"]["frontend/components/ecg/workspace.tsx"],
            "f8f972985dff928a870c606a7ca4157c20b6acfeac7c7c03b766a09f210de7b1",
            "e4b02fd155c6764028ddf11069780049947f7d37e856feb13f31cef254bd739c",
            # Re-verification: clarify that the bounded part is requested;
            # the remainder is unloaded. See priority5r/reverification-audit.
            "af1ff2ef358352d1e95aced5e40bb2c0011965b2812a46a58d8b665abd394004",
        },
        # Committed 5R import regression adds revision/channel assertions and
        # a scoped timeout; its exact bytes remain protected.
        "frontend/tests/importing.spec.ts": {
            protocol["baseline_source_sha256"]["frontend/tests/importing.spec.ts"],
            "8cb8814df6008da12a26188a294ac5494d977dc282c71527716b083d7e7b9e52",
        },
    }
    for path, accepted in later_hashes.items():
        actual = digest(ROOT / path)
        assert actual in accepted, f"Unrecognized protected source revision: {path}: {actual}"
        current_hashes[path] = actual
    authorized_paths = {
        "backend/pyproject.toml",
        "backend/uv.lock",
        "frontend/components/ecg/ecg-viewer.tsx",
        "frontend/components/ecg/quality-panel.tsx",
        "frontend/components/ecg/workspace.tsx",
        "frontend/tests/importing.spec.ts",
    }
    generated_paths = {"frontend/next-env.d.ts"}
    assert authorized_paths <= set(protocol["baseline_source_sha256"])
    assert authorized_paths <= set(current_hashes)
    assert generated_paths <= set(protocol["baseline_source_sha256"])
    # These previously authorized Priority #3 assistant/history paths remain
    # covered by their separate Priority #3 phase freezes and audits.
    p3_authorized = {
        "backend/app/ai/providers.py",
        "backend/app/config.py",
        "backend/app/main.py",
        "backend/app/models.py",
        "backend/tests/test_api.py",
        "backend/tests/test_provider.py",
        "frontend/components/assistant/assistant-panel.tsx",
        "frontend/components/ecg/analysis-tabs.tsx",
        "frontend/components/report.tsx",
        "frontend/tests/workspace.spec.ts",
        "frontend/types/ecg.ts",
    }
    integrity = verify_source_baselines(
        protocol,
        authorized_current_baselines={path: current_hashes[path] for path in authorized_paths},
        historically_exempt_paths=p3_authorized,
        non_source_generated_paths=generated_paths,
    )
    assert integrity["checked_paths"] == len(protocol["baseline_source_sha256"])
    assert integrity["authorized_current_baseline_paths"] == sorted(authorized_paths)
    assert integrity["historically_exempt_paths"] == sorted(p3_authorized)
    assert integrity["non_source_generated_paths"] == sorted(generated_paths)
    assert not integrity["mismatches"]
    for name in p3_authorized:
        assert name in protocol["baseline_source_sha256"]
    generated_inventory = subprocess.run(
        ["git", "ls-files", "--", "frontend/next-env.d.ts"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    generated_ignore = subprocess.run(
        ["git", "check-ignore", "--quiet", "frontend/next-env.d.ts"],
        cwd=ROOT,
        check=False,
    )
    assert not generated_inventory.stdout.strip()
    assert generated_ignore.returncode == 0


def test_completed_full_and_gap_replay_matches_frozen_candidates():
    result = read(DOCS / "phase3-candidate-replay.json")
    assert result["status"] == "passed" and not result["discrepancies"]
    assert result["full"]["cases"] == 96 and result["gaps"]["cases"] == 592
    assert result["full"]["candidate_runs"] == 192 and result["gaps"]["candidate_runs"] == 1184
    assert result["arrays_blocks_peaks_metrics_eligibility_pairings_exact"]


def test_nstdb_all_raw_files_still_match_frozen_manifest():
    files = read(P2 / "dataset-manifest.json")["nstdb"]["files_used_sha256"]
    for name, checksum in files.items():
        assert digest(ROOT / "backend/research/datasets/priority2/nstdb" / name) == checksum


def test_nstdb_completed_baseline_reproduction_and_c01_invariance():
    result = read(DOCS / "nstdb-complete.json")
    assert result["status"] == "passed" and result["c01_exact_invariance"]
    assert result["channels"] == 24 and result["candidate_runs"] == 48
    assert result["parents"] == ["118", "119"]


def test_nstdb_pool_preserves_interval_matching_without_cross_interval_recovery():
    from research.priority2.evaluation import score
    from research.priority2r_phase3.nstdb import pool_rows

    refs, peaks = np.array([99, 151]), np.array([101, 152])
    rows, evidence = [], []
    for index, span in enumerate([(0, 100), (100, 200)]):
        values, matches, _, eligible = score(refs, peaks, 360, [span])
        context = {
            "candidate_id": "baseline",
            "record": "engineering",
            "parent_record": "fixture",
            "channel": 0,
            "interval_index": index,
            "condition": "clean",
        }
        rows.append(
            {
                **context,
                **values,
                "references": len(eligible),
                "lost_matches": 0,
                "gained_matches": 0,
                "shifted_matches": 0,
                "new_false_positive_samples": 0,
                "removed_false_positive_samples": 0,
            }
        )
        evidence.append({**context, "offset_samples": list(matches.values())})
    pooled = pool_rows(rows, evidence, ["candidate_id", "channel", "condition"])[0]
    assert (pooled["tp"], pooled["fp"], pooled["fn"]) == (1, 1, 1)
    assert score(refs, peaks, 360, [(0, 200)])[0]["tp"] == 2
