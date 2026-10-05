"""Read-only raw-input regeneration of any already recorded development case."""

import argparse
import json

import numpy as np

from research.priority2r.data import frozen_score, observed_traces, read_known_record
from research.priority2r.experiments import array_hash, variant_traces
from research.priority2r.io import RESULTS
from research.priority2r.phase1 import DOCS as OLD_DOCS
from research.priority2r.phase1 import read
from research.priority2r.trace import CONFIGS


def replay(stage, case_id, variant="baseline"):
    if stage == "full":
        allowed = {
            f"{row['record']}-{row['channel']}"
            for row in read(OLD_DOCS / "channel-inventory.json")
            if row["database"] == "mitdb"
        }
    elif stage == "gaps":
        allowed = {row["case_id"] for row in read(OLD_DOCS / "gap-manifest.json")}
    else:
        raise ValueError("Unknown recorded population")
    if case_id not in allowed:
        raise ValueError("Case is outside the frozen development manifest")
    if variant not in {*CONFIGS, "oracle_display", "oracle_qrs", "oracle_features"}:
        raise ValueError("Unknown predeclared variant")
    folder = RESULTS / "experiments" / stage / case_id
    stored = read(folder / f"{variant}.json")
    baseline = read(folder / "baseline.json")
    context = stored["summary"]
    recording, refs, _, flutter = read_known_record("mitdb", str(context["record"]))
    raw, fs = recording.p_signal[:, context["channel"]], context["fs"]
    spans = [(tr["start"], tr["end"]) for tr in baseline["traces"]]
    # Only the recorded processable observed spans are read by a non-oracle detector.
    # Hidden original values in gaps are never passed into candidate filtering.
    real, unavailable = observed_traces(raw, fs, spans)
    assert not unavailable
    full = None
    if variant.startswith("oracle_"):
        full_traces, _ = observed_traces(raw, fs, [(0, len(raw))])
        full = full_traces[0]
    traces = variant_traces(variant, real, full)
    for tr, expected in zip(traces, stored["traces"], strict=True):
        assert tr.final_original.tolist() == expected["final_original"]
        for name, checksum in expected["array_sha256"].items():
            assert array_hash(tr.arrays[name]) == checksum, (case_id, variant, name)
        assert tr.blocks == expected["blocks"]
    peaks = np.concatenate([tr.final_original for tr in traces]) if traces else np.array([], dtype=int)
    assert array_hash(peaks) == stored["peaks_sha256"]
    values, _, _, _ = frozen_score(refs, peaks, fs, spans, flutter)
    assert all(value == context[name] for name, value in values.items())
    return {
        "stage": stage,
        "case_id": case_id,
        "variant": variant,
        "status": "passed",
        "exact_arrays_blocks_peaks_metrics": True,
        "oracle_warning": stored["oracle_warning"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("full", "gaps"))
    parser.add_argument("case_id")
    parser.add_argument("--variant", default="baseline")
    args = parser.parse_args()
    print(json.dumps(replay(args.stage, args.case_id, args.variant), indent=2))
