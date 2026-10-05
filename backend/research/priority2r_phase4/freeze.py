"""Freeze the validated research runner before its first INCART score."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from research.priority2r_phase4.setup import LOCK, OUT, ROOT, sha


def main() -> None:
    role = json.loads((OUT / "phase4-data-role.json").read_text(encoding="utf-8"))
    assert not role["validation_data_now_exposed"]
    assert (OUT / "phase4-incart-manifest.json").is_file()
    assert (OUT / "phase4-protocol-deviations.json").is_file()
    locked = json.loads((LOCK / "locked-candidate-source-hashes.json").read_text(encoding="utf-8"))["sha256_by_path"]
    paths = {str(path.relative_to(ROOT)).replace("\\", "/")
             for path in (ROOT / "backend/research/priority2r_phase4").glob("*.py")}
    paths |= set(locked)
    paths |= {"backend/tests/test_priority2r_phase4.py", "backend/app/models.py"}
    hashes = {path: sha(ROOT / path) for path in sorted(paths)}
    assert all(hashes[path] == digest for path, digest in locked.items())
    result = {"sealed_utc": datetime.now(UTC).isoformat(),
              "status": "execution_source_frozen_before_first_candidate_score",
              "protocol_sha256": sha(OUT / "phase4-validation-protocol.json"),
              "dataset_manifest_sha256": sha(OUT / "phase4-incart-manifest.json"),
              "protocol_deviations_sha256": sha(OUT / "phase4-protocol-deviations.json"),
              "source_sha256_by_path": hashes}
    path = OUT / "phase4-execution-freeze.json"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(f"EXECUTION FROZEN {len(paths)} files {sha(path)}")


if __name__ == "__main__":
    main()
