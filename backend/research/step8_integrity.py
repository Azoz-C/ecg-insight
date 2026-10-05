"""Create once, or verify, the immutable Step 8 local artifact inventory."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "docs/step8/protected-artifacts.json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["create", "verify"])
    args = parser.parse_args()
    if args.action == "create":
        if MANIFEST.exists():
            raise SystemExit("Refusing to overwrite the baseline manifest.")
        directories = [
            ROOT / "backend/research" / name for name in ("models", "reports", "results", "datasets")
        ]
        directories += sorted((ROOT / "backend").glob("training*"))
        files = sorted(
            {p for d in directories for p in d.rglob("*") if p.is_file() and p.suffix != ".crdownload"}
        )
        inventory = {
            p.relative_to(ROOT).as_posix(): {"bytes": p.stat().st_size, "sha256": digest(p)} for p in files
        }
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text(
            json.dumps(
                {
                    "scope": "Local historical artifacts; exposure is tracked separately. No untouched-validation claim.",
                    "files": inventory,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"Preserved {len(inventory)} artifacts in {MANIFEST}")
    else:
        inventory = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
        failures = [
            name
            for name, entry in inventory.items()
            if not (ROOT / name).is_file() or digest(ROOT / name) != entry["sha256"]
        ]
        if failures:
            raise SystemExit("Integrity failure: " + ", ".join(failures))
        print(f"Verified {len(inventory)} unchanged protected artifacts.")


if __name__ == "__main__":
    main()
