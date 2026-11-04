"""Bounded aggregate-only candidate review of the provisional development set.

Requires the local Phase 6B loader, which is a separate untracked baseline in
this workspace. Reads no reserved data and runs no delineation algorithm.
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from research.priority6b.ludb_reference import LEADS, load_development_record
from research.priority6br.association import count_states, review_candidates


def run(staged_root):
    manifest = json.loads((staged_root / "development" / "manifest.json").read_text(encoding="utf8"))
    ids = manifest["record_ids"][:16]
    if len(ids) != 16 or len(set(ids)) != 16:
        raise ValueError("insufficient_development_records")
    counts = Counter()
    for record in ids:
        for lead in LEADS:
            data = load_development_record(staged_root, record, lead)
            parsed = data["annotations"]
            counts["lead_records"] += 1
            counts["rejected_groups"] += len(parsed["rejected"])
            counts.update("rejected_" + item["reason"] for item in parsed["rejected"])
            counts.update("wave_" + wave["kind"] for wave in parsed["waves"])
            waves = [dict(wave, record=record, lead=lead) for wave in parsed["waves"]]
            reviewed = review_candidates(
                waves,
                record=record,
                lead=lead,
                fs=data["fs"],
                observed=np.isfinite(data["signal_mv"]).tolist(),
                upstream_rejections=bool(parsed["rejected"]),
            )
            counts.update(count_states(reviewed))
    return dict(sorted(counts.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    counts = run(args.root)
    canonical = json.dumps(counts, sort_keys=True, separators=(",", ":")).encode()
    print(json.dumps({"counts": counts, "counts_sha256": hashlib.sha256(canonical).hexdigest()}, sort_keys=True))


if __name__ == "__main__":
    main()
