"""Bounded structural qualification only; never runs PQRST delineation.

Reads only the provisional development manifest and its records through the
development helper. Prints aggregate, non-patient-level counts to stdout.
"""

import argparse
import hashlib
import json
import time
import tracemalloc
from collections import Counter
from pathlib import Path

import numpy as np

from app.models import ProcessingConfig
from app.processing.pipeline import analyze
from research.priority6b.ludb_reference import LEADS, load_development_record, match_qrs_to_r, reference_beats


def run(root: Path, count: int):
    manifest = json.loads((root / "development" / "manifest.json").read_text(encoding="utf-8"))
    ids = manifest["record_ids"][:count]
    if count < 1 or len(ids) != count or len(set(ids)) != count:
        raise ValueError("invalid_requested_record_count")
    counts, symbols, rejected, units, rates, lengths = (Counter() for _ in range(6))
    matching = Counter()
    for rid in ids:
        for lead in LEADS:
            d = load_development_record(root, rid, lead)
            counts["record_leads"] += 1
            units[d["source_units"]] += 1
            rates[str(d["fs"])] += 1
            lengths[str(d["sample_count"])] += 1
            symbols.update(a["symbol"] for a in d["annotations"]["raw"])
            rejected.update(r["reason"] for r in d["annotations"]["rejected"])
            counts.update("wave_" + w["kind"] for w in d["annotations"]["waves"])
            finite = np.isfinite(d["signal_mv"])
            counts["nonfinite_samples"] += int((~finite).sum())
            beats = reference_beats(d["annotations"]["waves"], finite, d["fs"])
            counts["qrs_beats"] += len(beats)
            if lead == "i":
                try:
                    analysis, _ = analyze(
                        d["signal_mv"], d["fs"], ProcessingConfig(), True, data_validity=d["validity"]
                    )
                    peaks = [int(b.sample) for b in analysis.qualified.beats]
                    intervals = [
                        (b["qrs"]["onset"], b["qrs"]["offset"])
                        for b in beats
                        if b["qrs_duration_ms"] is not None
                    ]
                    result = match_qrs_to_r(intervals, peaks)
                    matching["channels_processed"] += 1
                    for key in (
                        "pairs",
                        "unmatched_reference",
                        "unmatched_detection",
                        "ambiguous_reference",
                        "ambiguous_detection",
                    ):
                        matching[key] += len(result[key])
                except Exception as exc:  # noqa: BLE001  # Retain aggregate failure types without patient data.
                    matching["failed_" + type(exc).__name__] += 1
    return {
        "record_count": len(ids),
        "counts": dict(counts),
        "symbols": dict(symbols),
        "rejections": dict(rejected),
        "source_units": dict(units),
        "rates_hz": dict(rates),
        "sample_counts": dict(lengths),
        "matching": dict(matching),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--records", type=int, default=8)
    args = parser.parse_args()
    tracemalloc.start()
    started = time.perf_counter()
    result = run(args.root, args.records)
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    digest = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    print(
        json.dumps(
            {
                "structural_counts": result,
                "aggregate_sha256": digest,
                "elapsed_seconds": round(elapsed, 3),
                "python_tracemalloc_peak_bytes": peak,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
