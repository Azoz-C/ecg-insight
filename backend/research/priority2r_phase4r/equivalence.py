"""Exact scientific-output comparison against the frozen Phase 4 record caches."""

from __future__ import annotations

import argparse
import csv
import json
import os
import uuid
from pathlib import Path

ALGORITHM_FIELDS = (
    "algorithm_identity", "status", "span_statuses", "initialization", "errors",
    "detections", "backsearch", "decision_count", "initial_states", "final_states",
)
LEAD_FIELDS = (
    "identity", "status", "units", "conversion_to_mV", "spans",
    "nonfinite_samples", "reference_support",
)


def _changed_rows(
    rows: list[dict], *, record: str, channel: int, scope: str
) -> list[dict]:
    return [
        {key: value for key, value in row.items() if key != "scope"}
        for row in rows
        if row.get("scope") == scope
        and row.get("record") == record
        and row.get("channel") == channel
    ]


def _without_runtime(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: _without_runtime(item) for key, item in value.items()
            if key != "runtime_seconds"
        }
    if isinstance(value, list):
        return [_without_runtime(item) for item in value]
    return value


def compare_record_outputs(old: dict, new: dict, changed_rows: list[dict]) -> list[dict]:
    """Return field-level mismatches; empty means exact deterministic equivalence."""
    diffs: list[dict] = []

    def compare(path: str, expected: object, actual: object) -> None:
        if expected != actual:
            diffs.append({"path": path, "expected": expected, "actual": actual})

    for key in (
        "record", "patient_id", "annotation_count", "included_reference_count",
        "excluded_symbols", "references", "symbols", "flutter",
        "boundary_selected_reference_sample",
    ):
        compare(key, old.get(key), new.get(key))
    old_leads, new_leads = old.get("leads", []), new.get("leads", [])
    compare("lead_count", len(old_leads), len(new_leads))
    for index, (old_lead, new_lead) in enumerate(zip(old_leads, new_leads, strict=False)):
        path = f"leads[{index}]"
        for key in LEAD_FIELDS:
            compare(f"{path}.{key}", old_lead.get(key), new_lead.get(key))
        compare(f"{path}.scores", old_lead.get("scores", {}), new_lead.get("scores", {}))
        old_algorithms, new_algorithms = old_lead.get("algorithms", {}), new_lead.get("algorithms", {})
        compare(f"{path}.algorithm_names", sorted(old_algorithms), sorted(new_algorithms))
        for name in sorted(set(old_algorithms) | set(new_algorithms)):
            expected = old_algorithms.get(name, {})
            actual = new_algorithms.get(name, {})
            for key in ALGORITHM_FIELDS:
                compare(f"{path}.algorithms.{name}.{key}", expected.get(key), actual.get(key))
        channel = int(old_lead.get("identity", {}).get("channel", index))
        expected_changes = old_lead.get("changed_decisions", [])
        actual_changes = _changed_rows(
            changed_rows, record=old["record"], channel=channel, scope="lead"
        )
        compare(f"{path}.changed_decisions", expected_changes, actual_changes)
        compare(
            f"{path}.changed_decisions_count", len(expected_changes),
            new_lead.get("changed_decisions_count"),
        )

    old_boundary, new_boundary = old.get("boundary", []), new.get("boundary", [])
    compare("boundary_count", len(old_boundary), len(new_boundary))
    for index, (expected, actual) in enumerate(zip(old_boundary, new_boundary, strict=False)):
        path = f"boundary[{index}]"
        expected_without_changes = {
            key: value for key, value in expected.items() if key != "changed_decisions"
        }
        actual_without_changes = {
            key: value for key, value in actual.items()
            if key not in {"changed_decisions_artifact", "changed_decisions_count"}
        }
        compare(
            path,
            _without_runtime(expected_without_changes),
            _without_runtime(actual_without_changes),
        )
        channel = int(expected.get("identity", {}).get("channel", index))
        expected_changes = expected.get("changed_decisions", [])
        actual_changes = _changed_rows(
            changed_rows, record=old["record"], channel=channel, scope="boundary"
        )
        compare(f"{path}.changed_decisions", expected_changes, actual_changes)
        if "changed_decisions_artifact" in actual:
            compare(
                f"{path}.changed_decisions_count", len(expected_changes),
                actual.get("changed_decisions_count"),
            )
    return diffs


def compare_replay(
    run_dir: Path,
    records: list[str],
    *,
    old_cache: Path,
    output_csv: Path,
) -> dict:
    """Compare completed repaired-run records with frozen Phase 4 caches."""
    from research.priority2r_phase4r.runner import _read_json, verify_complete_record

    identity_path = run_dir / "execution-identity.json"
    identity = _read_json(identity_path)
    rows = []
    for record in records:
        record_dir = run_dir / "records" / record
        verified, reason = verify_complete_record(
            record_dir, identity["identity_sha256"]
        )
        if not verified:
            rows.append({
                "record": record, "status": "not_complete_or_invalid",
                "reason": reason, "mismatch_count": None, "mismatch_paths": "",
            })
            continue
        old_path = old_cache / f"{record}.json"
        old = json.loads(old_path.read_text(encoding="utf-8"))
        new = json.loads((record_dir / "record.json").read_text(encoding="utf-8"))
        with (record_dir / "changed-decisions.jsonl").open(
            encoding="utf-8"
        ) as stream:
            changed = [json.loads(line) for line in stream]
        diffs = compare_record_outputs(old, new, changed)
        rows.append({
            "record": record,
            "status": "exact" if not diffs else "mismatch",
            "reason": "" if not diffs else "field-level output mismatch",
            "mismatch_count": len(diffs),
            "mismatch_paths": json.dumps(
                [diff["path"] for diff in diffs], ensure_ascii=False,
                separators=(",", ":"),
            ),
        })

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    temp = output_csv.with_name(f".{output_csv.name}.{uuid.uuid4().hex}.tmp")
    fields = ("record", "status", "reason", "mismatch_count", "mismatch_paths")
    with temp.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, output_csv)
    return {
        "records_requested": len(records),
        "records_exact": sum(row["status"] == "exact" for row in rows),
        "records_mismatched": sum(row["status"] == "mismatch" for row in rows),
        "records_not_complete": sum(
            row["status"] == "not_complete_or_invalid" for row in rows
        ),
        "output_csv": str(output_csv),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--records", nargs="*")
    parser.add_argument(
        "--old-cache", type=Path,
        default=Path(__file__).resolve().parents[1]
        / "results/priority2r/phase4/record-cache",
    )
    parser.add_argument(
        "--output-csv", type=Path,
        default=Path(__file__).resolve().parents[1]
        / "results/priority2r/phase4r/phase4r-old-new-equivalence.csv",
    )
    args = parser.parse_args()
    records = args.records or sorted(path.stem for path in args.old_cache.glob("*.json"))
    result = compare_replay(
        args.run_dir, records, old_cache=args.old_cache, output_csv=args.output_csv
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["records_exact"] != len(records):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
