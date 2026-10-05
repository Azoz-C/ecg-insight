"""Lossless research output and regeneration metadata; all large output is ignored."""

import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from research.priority2r.phase1 import ROOT, digest, immutable

RESULTS = ROOT / "backend/research/results/priority2r/phase2"
DOCS = ROOT / "docs/priority2r/phase2"


def plain(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, dict):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(item) for item in value]
    return value


def csv_rows(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ValueError(f"Refusing to overwrite research evidence: {path}")
    rows = [plain(row) for row in rows]
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "wt", encoding="utf-8", newline="") as stream:
        if not rows:
            return
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value, allow_nan=False) if isinstance(value, (dict, list)) else value
                    for key, value in row.items()
                }
            )


def save_trace(prefix, trace, *, full_arrays=False):
    prefix = Path(prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    events = Path(str(prefix) + "-candidates.csv.gz")
    csv_rows(events, trace.candidate_rows())
    array_file = Path(str(prefix) + "-arrays.npz")
    if full_arrays:
        if array_file.exists():
            raise ValueError(f"Refusing to overwrite trace arrays: {array_file}")
        np.savez_compressed(array_file, **trace.arrays)
    metadata = {
        "fs": trace.fs,
        "start": trace.offset,
        "end": trace.offset + len(trace.ecg),
        "config": trace.config.to_dict(),
        "diagnostic_oracle": trace.oracle is not None,
        "blocks": trace.blocks,
        "final_local": trace.final_local.tolist(),
        "final_original": trace.final_original.tolist(),
        "arrays": {
            key: {
                "dtype": str(value.dtype),
                "shape": list(value.shape),
                "sha256": hashlib.sha256(value.tobytes()).hexdigest(),
            }
            for key, value in trace.arrays.items()
        },
        "candidate_events": events.relative_to(ROOT).as_posix(),
        "candidate_events_sha256": digest(events),
        "stored_arrays": array_file.relative_to(ROOT).as_posix() if full_arrays else None,
        "array_file_sha256": digest(array_file) if full_arrays else None,
        "regeneration": "Load only the frozen development record and this observed span; apply frozen display filter and trace_detector with this config. Oracle traces require the explicitly labeled full-context recipe.",
    }
    immutable(Path(str(prefix) + ".json"), plain(metadata))
    return metadata
