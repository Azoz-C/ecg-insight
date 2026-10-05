"""Acquire only official, predeclared INCART v1.0.0 files."""

from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from research.priority2r_phase4.setup import LOCK, OUT, ROOT, SOURCE_URL, sha

DATA = ROOT / "backend/research/datasets/incartdb-1.0.0"
RECORDS = [f"I{i:02d}" for i in range(1, 76)]
FILES = [f"{record}.{ext}" for record in RECORDS for ext in ("hea", "dat", "atr")]
FILES += ["RECORDS", "ANNOTATORS", "record-descriptions.txt", "files-patients-diagnoses.txt"]


def acquire(name: str) -> dict:
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / name
    if not path.exists():
        error = None
        for attempt in range(8):
            try:
                response = requests.get(SOURCE_URL + name, timeout=(30, 600), stream=True)
                response.raise_for_status()
                part = path.with_suffix(path.suffix + ".part")
                with part.open("wb") as target:
                    for chunk in response.iter_content(1024 * 1024):
                        target.write(chunk)
                if response.headers.get("Content-Length") and part.stat().st_size != int(response.headers["Content-Length"]):
                    raise OSError(f"Content-Length mismatch for {name}")
                part.replace(path)
                break
            except (requests.RequestException, OSError) as exc:
                error = repr(exc)
                time.sleep(min(2**attempt, 30))
        else:
            return {"file": name, "status": "unavailable", "error": error}
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return {"file": name, "source": SOURCE_URL + name, "bytes": path.stat().st_size,
            "sha256": digest.hexdigest(), "record": name[:3] if name[:3] in RECORDS else None,
            "file_type": path.suffix[1:] if path.suffix else "metadata", "status": "acquired"}


def main() -> None:
    seal = json.loads((OUT / "phase4-protocol-seal.json").read_text(encoding="utf-8"))
    assert seal["status"] == "sealed_before_outcome_access"
    assert sha(OUT / "phase4-validation-protocol.json") == seal["protocol_sha256"]
    assert sha(LOCK / "locked-artifact-manifest.json") == seal["lock_manifest_sha256"]
    assert not (OUT / "phase4-incart-download.json").exists()
    rows = []
    with ThreadPoolExecutor(max_workers=8) as executor:
        pending = {executor.submit(acquire, name): name for name in FILES}
        for completed in as_completed(pending):
            row = completed.result()
            rows.append(row)
            print(f"{len(rows)}/{len(FILES)} {row['file']} {row['status']}", flush=True)
    rows.sort(key=lambda x: x["file"])
    path = OUT / "phase4-incart-download.json"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({"source": SOURCE_URL, "files": rows, "complete": all(x["status"] == "acquired" for x in rows)}, stream, indent=2)
        stream.write("\n")
    print(f"COMPLETE={all(x['status'] == 'acquired' for x in rows)}")


if __name__ == "__main__":
    main()
