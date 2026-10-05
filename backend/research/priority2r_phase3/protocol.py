"""Declare the lock gate before any new candidate result is generated."""

from datetime import UTC, datetime

from research.priority2.evaluation import BEAT_SYMBOLS, TOLERANCE_SECONDS
from research.priority2r.candidates import CANDIDATES, candidate_config
from research.priority2r_phase3.common import (
    DECISIONS,
    DOCS,
    IDS,
    OUT,
    P1,
    P2,
    P2R,
    ROOT,
    digest,
    object_hash,
    read,
    save,
)

GATES = {
    "A": "Mechanism integrity: exact registered source/config, reproducible inference, no annotation input/tuning, original sample and span identities",
    "B": "Priority #1 integrity: no gap bridging/concatenation, RR crossing, source-state/provenance/coverage/quality/selection-policy change",
    "C": "Evaluator integrity: exact frozen score/inclusion/flutter/150 ms inclusive comparator, denominators and detected-minus-reference timing",
    "D": "Causal coherence: every change explained by the registered mechanism, including downstream propagation; unexplained changes block lock",
    "E": "Development robustness: expose every adverse record/channel/symbol/gap/noise stratum; unresolved acceptability requiring an invented tolerance blocks lock",
    "F": "Scope sufficiency: suitable as THE Priority #2R remediation sent to independent validation; a narrow coordinate-consistency improvement leaving dominant threshold and immediate-boundary failures essentially untouched is insufficient",
}


def declare():
    assert not (DOCS / "phase3-lock-protocol.json").exists(), "Protocol already sealed"
    assert read(DOCS / "phase3-input-verification.json")["status"] == "passed"
    assert read(DOCS / "phase3-input-recheck.json")["status"] == "passed"
    registry = read(P2R / "candidate-registry.json")
    assert tuple(CANDIDATES) == IDS[1:]
    assert [c["candidate_id"] for c in registry["candidates"]] == list(IDS[1:])
    for candidate in registry["candidates"]:
        assert candidate["configuration"] == candidate_config(candidate["candidate_id"]).to_dict()
    for name, checksum in registry["source_sha256"].items():
        assert digest(ROOT / name) == checksum
    manifest = {
        "declared_utc": datetime.now(UTC).isoformat(),
        "phase": 3,
        "scope": "Controlled candidate-lock gate only",
        "eligible_candidates": list(IDS[1:]),
        "control": "baseline",
        "candidate_combination_permitted": False,
        "candidate_source_sha256": registry["source_sha256"],
        "candidate_configuration": {c["candidate_id"]: c["configuration"] for c in registry["candidates"]},
        "candidate_config_sha256": {
            c["candidate_id"]: object_hash(c["configuration"]) for c in registry["candidates"]
        },
        "candidate_constants": {c["candidate_id"]: c["parameters"] for c in registry["candidates"]},
        "baseline_source_sha256": read(P1 / "source-hashes.json"),
        "baseline_identity": "Frozen default production; Phase 1 current bytes; Phase 2 baseline hashes",
        "phase2_inventory_sha256": digest(P2R / "artifact-inventory.json"),
        "input_hash_manifest_sha256": digest(OUT / "input-hashes.json"),
        "input_recheck_sha256": digest(DOCS / "phase3-input-recheck.json"),
        "evaluator_sha256": digest(ROOT / "backend/research/priority2/evaluation.py"),
        "reference_inclusion": sorted(BEAT_SYMBOLS),
        "inclusive_tolerance_seconds": TOLERANCE_SECONDS,
        "permitted_datasets": "Only exact frozen MIT-BIH/NSTDB inventory, 592 frozen gap cases, prior engineering/synthetic fixtures; development/exposed",
        "prohibited_datasets": "All other annotated ECG datasets: no search, download, open, inspect or score; no Phase 4",
        "data_manifest_sha256": digest(P2 / "dataset-manifest.json"),
        "nstdb_interval_manifest_sha256": digest(P2 / "nstdb-intervals.json"),
        "reference_inclusion_manifest_sha256": digest(P2 / "reference-inclusion.json"),
        "replay_plan": {
            "full": "All 96 MIT-BIH channels: regenerate baseline/C01/C02 from raw; compare every retained array hash, threshold block, peak and frozen score against Phase 2",
            "gaps": "All 592 frozen cases: regenerate each observed span independently, including unavailable spans; baseline/C01/C02 only; exact output hashes, eligible sets, pairings, timing, gained/lost and FP turnover",
            "reuse": "Within a case, reuse the identical independently filtered display array between detector configurations; no oracle values and no filtered values from another span",
            "resume": "Immutable per-case outputs plus pinned execution-tool source hashes; resume completed cases only with same protocol/tool/source hashes",
        },
        "nstdb_plan": {
            "prerequisite": "Every full and gap candidate replay must pass before NSTDB candidate execution",
            "records": "All 24 frozen derivative channels: parents 118/119, channels 0/1, SNR +24,+18,+12,+6,0,-6 dB",
            "variants": list(IDS),
            "processing": "Process each uninterrupted full derivative once per frozen detector configuration; intervals restrict scoring, never refilter or reset threshold origins",
            "schedule": "Exact Priority #2 interval manifest and noise_schedule: 300 s initial clean, alternating 120 s noisy/interleaved-clean clipped at record end",
            "metrics": "TP/FP/FN, Se/PPV/F1, exact reference eligibility, signed/absolute timing, baseline lost/gained/shifted, new/removed FP samples at interval/parent-channel-SNR-condition and pooled levels",
            "pooling": "Preserve two parents and separate conditions; pooled metrics sum counts/offsets across existing interval matches, no rematching across intervals; no independent-patient or confidence-interval claim",
            "baseline": "Exact raw filter/peaks and every interval metric must reproduce Priority #2",
            "C01": "Full-record start=0 should produce identical arrays, peaks, match/timing results; any difference is a blocker",
            "tuning": "Forbidden; no new SNR/noise mixture/threshold/candidate/combination",
        },
        "mechanism_plan": {
            "C01": "Audit every original-coordinate block assignment/support and frozen formula on its actual span energy; quantify clipping separately from local-origin change; compare threshold/chosen/final effects with frozen full-context development controls; no additional oracle execution",
            "C02": "Audit all baseline/C02 refinements and simulate only decision bookkeeping from observed trace events. Verify unchanged upstream/refinement quantities, each winner comparison, every direct divergence and propagated previous-survivor change, and every final detection difference. Store coordinates/energies/spacing/winners/consequences; inspect all adverse cases",
            "context": "Explicit dominant-failure/symbol/104 tables; fixed 200 immediate-boundary references; all short islands with structural/numerical/detection/sufficiency distinctions",
        },
        "test_plan": [
            "Closed C01/C02 identities/config/source hashes; forbid combination/controls/external data",
            "Frozen NSTDB input and interval hashes; comparator and inclusion unchanged",
            "Exact full/gap replay, C01 zero-origin invariance, C02 decision lineage including propagated changes",
            "Protected sources and validity unchanged; no-lock path produces no lock files; deterministic decision and artifact payload",
            "Full backend, explicit evaluator suite, Priority #2R and Phase 3 tests, Ruff, diff check, final protected hash verification",
            "Carry forward frozen frontend evidence only if final code/config hashes unchanged",
        ],
        "lockability_principles": GATES,
        "gate_values": ["PASS", "FAIL", "UNRESOLVED"],
        "decision_rule": "All A-F must PASS to lock. If exactly one candidate qualifies, lock it. If neither qualifies or evidence cannot distinguish a justified single choice, LOCK NEITHER. No numerical acceptance thresholds, weighted scores, F1 ranking or obligation to advance",
        "allowed_final_decisions": list(DECISIONS),
        "absence_of_defensible_candidate": DECISIONS[2],
        "figures": "Full-axis Se/PPV paired records; NSTDB Se/PPV/F1 by SNR and condition; parent/channel lost/gained; gap-distance failure; remaining failure composition; underlying CSV retained",
        "stop": "Exactly one decision after all checks; no Phase 4, production promotion, new remediation or Priority #3 even if neither locks",
    }
    save(DOCS / "phase3-lock-protocol.json", manifest)
    save(
        DOCS / "protocol-seal.json",
        {"sha256": digest(DOCS / "phase3-lock-protocol.json"), "sealed_before_new_candidate_results": True},
    )
    print("Phase 3 lock protocol sealed before candidate analyses", flush=True)


if __name__ == "__main__":
    declare()
