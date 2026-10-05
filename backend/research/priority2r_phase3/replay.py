"""Exact raw replay of the two registered candidates plus their frozen control."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from functools import lru_cache

import numpy as np
import pandas as pd

from app.processing.validity import eligible_spans
from research.priority2.evaluation import perturb, score
from research.priority2r.candidates import candidate_config
from research.priority2r.data import observed_traces, read_known_record
from research.priority2r.experiments import array_hash
from research.priority2r.trace import trace_detector
from research.priority2r_phase3.audits import c01_blocks, c02_lineage
from research.priority2r_phase3.common import (
    DOCS,
    IDS,
    OLD,
    OUT,
    P2,
    ROOT,
    checked_id,
    digest,
    object_hash,
    read,
    require_protocol,
    save,
)


@lru_cache(maxsize=2)
def known_input(database, record):
    inventory = read(P2 / "channel-inventory.json")
    if database not in {"mitdb", "nstdb"} or (database, record) not in {
        (row["database"], row["record"]) for row in inventory
    }:
        raise ValueError("External annotated dataset quarantine")
    if database == "nstdb":
        assert read(DOCS / "phase3-candidate-replay.json")["status"] == "passed"
    files = read(P2 / "dataset-manifest.json")[database]["files_used_sha256"]
    for extension in ("hea", "dat", "atr"):
        filename = f"{record}.{extension}"
        assert digest(ROOT / "backend/research/datasets/priority2" / database / filename) == files[filename]
    return read_known_record(database, record)


def infer(raw, fs, spans):
    """No labels or identity arguments; identical span display input is reused."""
    baseline, unavailable = observed_traces(raw, fs, spans)
    results = {"baseline": baseline}
    for identity in IDS[1:]:
        checked_id(identity)
        results[identity] = [
            trace_detector(tr.ecg, fs, offset=tr.offset, config=candidate_config(identity)) for tr in baseline
        ]
    return results, unavailable


def verify_trace(traces, stored):
    for trace, expected in zip(traces, stored["traces"], strict=True):
        assert trace.offset == expected["start"]
        assert trace.offset + len(trace.ecg) == expected["end"]
        assert trace.config.to_dict() == expected["config"]
        assert trace.final_original.tolist() == expected["final_original"]
        assert trace.final_local.tolist() == expected["final_local"]
        assert trace.blocks == expected["blocks"]
        assert {name: array_hash(values) for name, values in trace.arrays.items()} == expected["array_sha256"]
    peaks = np.concatenate([tr.final_original for tr in traces]) if traces else np.array([], dtype=int)
    assert array_hash(peaks) == stored["peaks_sha256"]
    return peaks


def paired(baseline, current, baseline_peaks, peaks):
    _, bm, bfp, be = baseline
    _, cm, cfp, ce = current
    assert be == ce
    old_fp, new_fp = set(map(int, baseline_peaks[bfp])), set(map(int, peaks[cfp]))
    return {
        "lost_matches": len(bm.keys() - cm.keys()),
        "gained_matches": len(cm.keys() - bm.keys()),
        "shifted_matches": sum(bm[i] != cm[i] for i in bm.keys() & cm.keys()),
        "new_false_positive_samples": len(new_fp - old_fp),
        "removed_false_positive_samples": len(old_fp - new_fp),
    }


def verify_rows(folder, variant, refs, peaks, scoring):
    values, matches, fp_indices, eligible = scoring
    frame = pd.read_csv(
        folder / f"{variant}-references.csv.gz",
        usecols=[
            "reference_index",
            "sample",
            "evaluable",
            "matched",
            "offset_samples",
        ],
    )
    np.testing.assert_array_equal(frame["sample"], refs)
    assert eligible == set(frame.loc[frame.evaluable, "reference_index"])
    assert matches == dict(
        zip(
            frame.loc[frame.matched, "reference_index"],
            frame.loc[frame.matched, "offset_samples"],
            strict=True,
        )
    )
    detections = pd.read_csv(folder / f"{variant}-detections.csv.gz", usecols=["sample", "false_positive"])
    np.testing.assert_array_equal(detections["sample"], peaks)
    assert set(fp_indices) == set(np.flatnonzero(detections.false_positive.to_numpy()))
    return values


@lru_cache(maxsize=2)
def full_context(record, channel):
    metadata = read(OLD / "experiments/full" / f"{record}-{channel}" / "baseline.json")
    with np.load(OLD / "baseline" / f"{record}-{channel}-arrays.npz") as arrays:
        energy = arrays["energy"]
    return metadata["traces"][0]["blocks"], energy


def enrich_lineage(events, refs, symbols, base_score, c02_score, base_peaks, c02_peaks):
    mappings = {
        "baseline": {int(refs[i] + offset): (i, offset) for i, offset in base_score[1].items()},
        "C02": {int(refs[i] + offset): (i, offset) for i, offset in c02_score[1].items()},
    }
    for row in events:
        for label in ("baseline", "C02"):
            event = row[label]
            match = mappings[label].get(event["peak_original"]) if event["final_survivor"] else None
            row[label + "_reference_consequence"] = {
                "final_sample": event["peak_original"] if event["final_survivor"] else None,
                "matched_reference_index": match[0] if match else None,
                "reference_symbol": str(symbols[match[0]]) if match else None,
                "offset_samples": match[1] if match else None,
                "reason": "not_a_final_survivor"
                if not event["final_survivor"]
                else "matched"
                if match
                else "unmatched_or_flutter_activity",
            }
    changed = []
    for sample in sorted(set(map(int, base_peaks)) ^ set(map(int, c02_peaks))):
        row = {
            "sample": sample,
            "baseline_returned": sample in base_peaks,
            "c02_returned": sample in c02_peaks,
        }
        for label, mapping in mappings.items():
            match = mapping.get(sample)
            row[label + "_reference_index"] = match[0] if match else None
            row[label + "_reference_symbol"] = str(symbols[match[0]]) if match else None
        changed.append(row)
    return changed


def execute_case(stage, case):
    require_protocol()
    cid = case["case_id"] if stage == "gaps" else f"{case['record']}-{case['channel']}"
    destination = OUT / "replay" / stage / f"{cid}.json"
    if destination.exists():
        item = read(destination)
        assert item["status"] == "passed" and item["protocol_sha256"] == digest(
            DOCS / "phase3-lock-protocol.json"
        )
        return {"case_id": cid, "stage": stage, "status": "passed"}
    record, channel, fs = str(case["record"]), case["channel"], case["fs"]
    recording, refs, symbols, flutter = known_input("mitdb", record)
    raw = recording.p_signal[:, channel]
    spans = [{"start": 0, "end": len(raw), "id": f"{channel}:0", "status": "complete"}]
    if stage == "gaps":
        raw, validity = perturb(
            raw,
            fs,
            case["gaps"],
            case["state"],
            case["source_state"],
            case["production_reachable"],
            str(channel),
        )
        spans = [span.model_dump() for span in eligible_spans(validity, fs)]
    traces, unavailable = infer(raw, fs, [(s["start"], s["end"]) for s in spans])
    folder = OLD / "experiments" / stage / cid
    if stage == "gaps":
        assert unavailable == read(folder / "complete.json")["unavailable_spans"]
        frozen_spans = read(ROOT / "backend/research/results/priority2/gaps" / f"{cid}.json")["spans"]
        assert [(s["start"], s["end"], s["id"]) for s in spans] == [
            (s["start"], s["end"], s["id"]) for s in frozen_spans
        ]
    available = [(tr.offset, tr.offset + len(tr.ecg)) for tr in traces["baseline"]]
    peaks, scoring, results = {}, {}, {}
    for identity in IDS:
        variant = checked_id(identity)
        expected = read(folder / f"{variant}.json")
        peaks[identity] = verify_trace(traces[identity], expected)
        scoring[identity] = score(refs, peaks[identity], fs, available, flutter)
        values = verify_rows(folder, variant, refs, peaks[identity], scoring[identity])
        assert all(expected["summary"][name] == value for name, value in values.items())
        pair = paired(scoring["baseline"], scoring[identity], peaks["baseline"], peaks[identity])
        for name in ("lost_matches", "gained_matches", "shifted_matches"):
            assert pair[name] == expected["summary"][name]
        results[identity] = {
            **values,
            **pair,
            "peaks_sha256": expected["peaks_sha256"],
            "eligible_reference_sha256": object_hash(sorted(scoring[identity][3])),
            "matches_sha256": object_hash(scoring[identity][1]),
            "old_output_metadata_sha256": digest(folder / f"{variant}.json"),
            "arrays_blocks_peaks_metrics_reference_pairings_exact": True,
        }
    full_blocks, full_energy = full_context(record, channel)
    blocks, events, counts = [], [], Counter()
    for base, c01, c02 in zip(*(traces[name] for name in IDS), strict=True):
        blocks.extend(c01_blocks(base, c01, full_blocks, full_energy))
        values, changed = c02_lineage(base, c02)
        counts.update(values)
        events.extend(changed)
    changed_samples = enrich_lineage(
        events, refs, symbols, scoring["baseline"], scoring["R2R-C02"], peaks["baseline"], peaks["R2R-C02"]
    )
    save(
        destination,
        {
            "status": "passed",
            "stage": stage,
            "case_id": cid,
            "record": record,
            "channel": channel,
            "family": case.get("family", "fully_observed"),
            "fs": fs,
            "protocol_sha256": digest(DOCS / "phase3-lock-protocol.json"),
            "outputs": results,
            "unavailable_spans": unavailable,
            "observed_spans": spans,
            "c01_block_audit": blocks,
            "c02_audit_counts": dict(counts),
            "c02_changed_events": events,
            "c02_changed_final_samples": changed_samples,
        },
    )
    return {"case_id": cid, "stage": stage, "status": "passed"}


def source_seal():
    files = ("__init__.py", "common.py", "audits.py", "replay.py")
    return {
        f"backend/research/priority2r_phase3/{name}": digest(
            ROOT / "backend/research/priority2r_phase3" / name
        )
        for name in files
    }


def run(stage, workers=2):
    require_protocol()
    start = DOCS / f"replay-{stage}-start.json"
    source = source_seal()
    if start.exists():
        assert read(start)["source_sha256"] == source, "Replay tooling changed after execution started"
    else:
        save(
            start,
            {
                "started_utc": datetime.now(UTC).isoformat(),
                "source_sha256": source,
                "protocol_sha256": digest(DOCS / "phase3-lock-protocol.json"),
                "workers": workers,
            },
        )
    cases = (
        read(P2 / "gap-manifest.json")
        if stage == "gaps"
        else [row for row in read(P2 / "channel-inventory.json") if row["database"] == "mitdb"]
    )
    assert len(cases) == (592 if stage == "gaps" else 96)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute_case, stage, case) for case in cases]
        for index, future in enumerate(as_completed(futures), 1):
            result = future.result()
            if index % 8 == 0 or index == len(cases):
                print(
                    f"Exact {stage} replay and mechanism audits: {index}/{len(cases)}; {result['case_id']}",
                    flush=True,
                )
    assert source == source_seal()
    save(
        DOCS / f"replay-{stage}-complete.json",
        {
            "status": "passed",
            "cases": len(cases),
            "candidate_runs": len(cases) * 2,
            "control_runs": len(cases),
            "start_sha256": digest(start),
        },
    )
    if all((DOCS / f"replay-{name}-complete.json").exists() for name in ("full", "gaps")):
        save(
            DOCS / "phase3-candidate-replay.json",
            {
                "status": "passed",
                "full": read(DOCS / "replay-full-complete.json"),
                "gaps": read(DOCS / "replay-gaps-complete.json"),
                "discrepancies": [],
                "raw_inputs_regenerated": True,
                "arrays_blocks_peaks_metrics_eligibility_pairings_exact": True,
                "candidate_combinations_or_other_variants": False,
            },
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("full", "gaps"))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    run(args.stage, args.workers)
