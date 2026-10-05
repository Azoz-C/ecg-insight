"""Deterministic generic evidence writer; no dataset or acceptance constants."""
import json
from pathlib import Path


def write_evidence(path: Path, evidence: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(evidence, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
