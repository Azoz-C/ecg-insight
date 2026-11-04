"""Verify a pinned LUDB archive and stage provisional, separate research partitions.

The same OS account retains access to all files. This is a workflow guard, not a
security boundary or evidence of an independently blinded test set.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import stat
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

PREFIX = "lobachevsky-university-electrocardiography-database-1.0.1/"
DOMAIN = "ludb-1.0.1:phase6b:subject:"
LEADS = ("i", "ii", "iii", "avr", "avl", "avf", "v1", "v2", "v3", "v4", "v5", "v6")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_checksums(data: bytes) -> dict[str, str]:
    entries: dict[str, str] = {}
    for raw in data.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64}) {1,2}([^\r\n]+)", raw)
        if not match:
            raise ValueError("malformed checksum line")
        digest, name = match.groups()
        path = PurePosixPath(name)
        if path.is_absolute() or any(x in (".", "..") for x in path.parts) or "\\" in name:
            raise ValueError("unsafe checksum path")
        if name in entries:
            raise ValueError("duplicate checksum path")
        entries[name] = digest
    return entries


def allocate(subject_ids: list[str]) -> tuple[list[str], list[str]]:
    if not subject_ids or len(set(subject_ids)) != len(subject_ids):
        raise ValueError("empty or duplicate subject group identifiers")
    if any(not re.fullmatch(r"[0-9]+", s) for s in subject_ids):
        raise ValueError("unsupported canonical subject identifier")
    ordered = sorted(subject_ids, key=lambda s: (sha256((DOMAIN + s).encode()), s))
    count = math.floor(len(ordered) * 0.20)
    return ordered[count:], ordered[:count]


def read_verified_archive(archive: Path, official_checksums: bytes) -> tuple[dict[str, bytes], dict]:
    """Hash bytes without interpreting test signal/annotation content; reject any mismatch."""
    expected = parse_checksums(official_checksums)
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate archive entry")
        if any(not n.startswith(PREFIX) or n.endswith("/") for n in names):
            raise ValueError("unexpected archive layout")
        files = {n[len(PREFIX):]: z.read(n) for n in names}
    if files.get("SHA256SUMS.txt") != official_checksums:
        raise ValueError("archive and separately fetched official manifest differ")
    if set(files) != set(expected) | {"SHA256SUMS.txt"}:
        raise ValueError("archive and manifest file sets differ")
    failed = [name for name, digest in expected.items() if sha256(files[name]) != digest]
    if failed:
        raise ValueError(f"checksum failures: {len(failed)}")
    records = files["RECORDS"].decode("utf-8").splitlines()
    if any(not re.fullmatch(r"data/[0-9]+", x) for x in records):
        raise ValueError("unsupported record identifier")
    ids = [x.removeprefix("data/") for x in records]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate record identifier")
    for subject in ids:
        for ext in ("hea", "dat", *LEADS):
            if f"data/{subject}.{ext}" not in files:
                raise ValueError("missing required record file")
    dat_hashes = [expected[f"data/{s}.dat"] for s in ids]
    return files, {
        "records": ids,
        "file_count": len(expected),
        "bytes": sum(len(files[n]) for n in expected),
        "duplicate_signal_hashes": sum(n - 1 for n in Counter(dat_hashes).values()),
        "manifest_sha256": sha256(official_checksums),
    }


def write_new(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(data)
    path.chmod(stat.S_IREAD)


def stage(archive: Path, destination: Path, official_checksums: bytes) -> dict:
    """Verify first; write exclusive files. Output has no test identifiers."""
    files, summary = read_verified_archive(archive, official_checksums)
    if summary["duplicate_signal_hashes"]:
        raise ValueError("duplicate source signals require provenance review")
    development, test = allocate(summary["records"])
    if set(development) & set(test) or set(development) | set(test) != set(summary["records"]):
        raise ValueError("partition overlap or omission")
    if destination.exists():
        raise FileExistsError("refusing to overwrite existing staged data")
    destination.mkdir(parents=True)
    test_set = set(test)
    for name, data in files.items():
        if name.startswith("data/"):
            record = PurePosixPath(name).name.split(".", 1)[0]
            if record not in summary["records"]:
                raise ValueError("unlisted record")
            path = destination / ("custody/test" if record in test_set else "development") / name
        else:
            path = destination / "custody/release-metadata" / name
        write_new(path, data)
    dev_manifest = {"release": "ludb-1.0.1", "partition": "development", "record_ids": development,
                    "status": "provisional; dependency exposure and subject linkage unresolved"}
    private_manifest = {"release": "ludb-1.0.1", "domain": DOMAIN, "canonical_id": "RECORDS numeric stem",
                        "development": development, "test": test, "subject_linkage": "provisional"}
    dev_bytes = (json.dumps(dev_manifest, sort_keys=True, indent=2) + "\n").encode()
    private_bytes = (json.dumps(private_manifest, sort_keys=True, indent=2) + "\n").encode()
    write_new(destination / "development/manifest.json", dev_bytes)
    write_new(destination / "custody/partition-manifest.json", private_bytes)
    return {k: v for k, v in summary.items() if k != "records"} | {
        "development_count": len(development), "test_count": len(test),
        "development_manifest_sha256": sha256(dev_bytes), "custody_manifest_sha256": sha256(private_bytes),
    }


def development_record_path(root: Path, record_id: str) -> Path:
    """Fail closed for callers using this helper; not OS-level access control."""
    manifest = json.loads((root / "development/manifest.json").read_text(encoding="utf-8"))
    if record_id not in manifest["record_ids"] or not re.fullmatch(r"[0-9]+", record_id):
        log_operation(root, "developer", "development_access_denied")
        raise PermissionError("record not in development partition")
    log_operation(root, "developer", "development_access_allowed")
    return root / "development/data" / record_id


def log_operation(root: Path, actor: str, event: str) -> None:
    """Append an operational event. Not tamper-proof and not an OS access audit."""
    if actor not in {"developer", "custodian"} or not re.fullmatch(r"[a-z_]+", event):
        raise ValueError("unsupported audit event")
    path = root / "logs" / f"{actor}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as out:
        out.write(json.dumps({"utc": datetime.now(UTC).isoformat(), "actor": actor, "event": event}) + "\n")
