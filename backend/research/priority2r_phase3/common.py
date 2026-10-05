"""Closed identities and new, immutable Phase 3 output locations."""

import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs/priority2r/phase3"
OUT = ROOT / "backend/research/results/priority2r/phase3"
P2 = ROOT / "docs/priority2"
P1 = ROOT / "docs/priority2r/phase1"
P2R = ROOT / "docs/priority2r/phase2"
OLD = ROOT / "backend/research/results/priority2r/phase2"
IDS = ("baseline", "R2R-C01", "R2R-C02")
VARIANTS = {
    "baseline": "baseline",
    "R2R-C01": "global_threshold_origin",
    "R2R-C02": "consistent_competition_energy",
}
DECISIONS = ("LOCK C01", "LOCK C02", "LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def plain(value):
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, np.generic):
        return value.item()
    return value


def object_hash(value):
    return hashlib.sha256(
        json.dumps(plain(value), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def save(path, value):
    path = Path(path)
    value = plain(value)
    if path.exists():
        if read(path) != value:
            raise ValueError(f"Existing immutable Phase 3 output differs: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


def csv_write(path, rows):
    path = Path(path)
    if path.exists():
        raise ValueError(f"Refusing to replace retained evidence: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf-8", newline="") as stream:
        columns = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(plain(rows))


def checked_id(identity):
    if identity not in IDS:
        raise ValueError("Phase 3 allows baseline, C01 and C02 only; no combination or other variant")
    return VARIANTS[identity]


def require_protocol():
    protocol = read(DOCS / "phase3-lock-protocol.json")
    seal = read(DOCS / "protocol-seal.json")
    assert digest(DOCS / "phase3-lock-protocol.json") == seal["sha256"]
    assert protocol["eligible_candidates"] == list(IDS[1:])
    assert protocol["candidate_combination_permitted"] is False
    assert read(DOCS / "phase3-input-verification.json")["status"] == "passed"
    assert digest(OUT / "input-hashes.json") == protocol["input_hash_manifest_sha256"]
    for name, checksum in protocol["candidate_source_sha256"].items():
        assert digest(ROOT / name) == checksum, f"Frozen candidate source changed: {name}"
    assert digest(ROOT / "backend/research/priority2/evaluation.py") == protocol["evaluator_sha256"]
    return protocol
