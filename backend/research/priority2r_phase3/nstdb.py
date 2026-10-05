"""Previously deferred development robustness, using the exact frozen schedule."""

from collections import Counter
from datetime import UTC, datetime
from itertools import pairwise

import numpy as np
import pandas as pd

from research.priority2.evaluation import metrics, noise_schedule, score
from research.priority2r.experiments import trace_metadata
from research.priority2r_phase3.audits import c01_blocks, c02_lineage
from research.priority2r_phase3.common import (
    DOCS,
    IDS,
    OUT,
    P2,
    ROOT,
    csv_write,
    digest,
    read,
    require_protocol,
    save,
)
from research.priority2r_phase3.replay import enrich_lineage, infer, known_input, paired, source_seal


def frozen_intervals(record, n, fs):
    rows = [row for row in read(P2 / "nstdb-intervals.json") if row["record"] == record]
    assert [{k: row[k] for k in ("start", "end", "condition")} for row in rows] == noise_schedule(n, fs)
    assert rows[0]["start"] == 0 and rows[-1]["end"] == n
    assert all(left["end"] == right["start"] for left, right in pairwise(rows))
    return rows


def check_old_interval(actual, expected):
    for name, value in actual.items():
        old = expected[name]
        if pd.isna(old):
            old = None
        assert old == value, (name, old, value)


def run_case(item, old):
    record, channel, fs, n = item["record"], item["channel"], item["fs"], item["samples"]
    cid = f"{record}-{channel}"
    destination = OUT / "nstdb" / f"{cid}.json"
    if destination.exists():
        return read(destination)
    recording, refs, symbols, flutter = known_input("nstdb", record)
    traces, unavailable = infer(recording.p_signal[:, channel], fs, [(0, n)])
    assert not unavailable
    traces = {identity: values[0] for identity, values in traces.items()}
    with np.load(ROOT / "backend/research/results/priority2/nstdb" / f"{cid}.npz") as cache:
        np.testing.assert_array_equal(cache["filtered"], traces["baseline"].ecg)
        np.testing.assert_array_equal(cache["peaks"], traces["baseline"].final_original)
    c01 = c01_blocks(
        traces["baseline"], traces["R2R-C01"], traces["baseline"].blocks, traces["baseline"].arrays["energy"]
    )
    assert all(row["threshold_equal_full"] and not row["support_clipped_vs_full"] for row in c01)
    lineage_counts, events = c02_lineage(traces["baseline"], traces["R2R-C02"])
    peaks = {identity: trace.final_original for identity, trace in traces.items()}
    full_scores = {identity: score(refs, values, fs, [(0, n)], flutter) for identity, values in peaks.items()}
    changed_samples = enrich_lineage(
        events,
        refs,
        symbols,
        full_scores["baseline"],
        full_scores["R2R-C02"],
        peaks["baseline"],
        peaks["R2R-C02"],
    )
    rows, evidence = [], []
    for index, interval in enumerate(frozen_intervals(record, n, fs)):
        scored = {
            identity: score(refs, values, fs, [(interval["start"], interval["end"])], flutter)
            for identity, values in peaks.items()
        }
        expected = old[(old.record == record) & (old.channel == channel) & (old.interval_index == index)]
        assert len(expected) == 1
        check_old_interval(scored["baseline"][0], expected.iloc[0])
        assert scored["R2R-C01"] == scored["baseline"]
        baseline_matches, baseline_fp = (
            scored["baseline"][1],
            set(map(int, peaks["baseline"][scored["baseline"][2]])),
        )
        for identity in IDS:
            values, matches, fp, eligible = scored[identity]
            comparison = paired(scored["baseline"], scored[identity], peaks["baseline"], peaks[identity])
            context = {
                "candidate_id": identity,
                "record": record,
                "parent_record": item["parent_record"],
                "channel": channel,
                "snr_db": item["snr_db"],
                "interval_index": index,
                "condition": interval["condition"],
                "start": interval["start"],
                "end": interval["end"],
                "fs": fs,
                "references": len(eligible),
            }
            rows.append({**context, **values, **comparison})
            fp_samples = set(map(int, peaks[identity][fp]))
            evidence.append(
                {
                    **context,
                    "matches": matches,
                    "eligible_reference_indices": sorted(eligible),
                    "false_positive_samples": sorted(fp_samples),
                    "offset_samples": list(matches.values()),
                    "lost_reference_indices": sorted(baseline_matches.keys() - matches.keys()),
                    "gained_reference_indices": sorted(matches.keys() - baseline_matches.keys()),
                    "new_fp_samples": sorted(fp_samples - baseline_fp),
                    "removed_fp_samples": sorted(baseline_fp - fp_samples),
                }
            )
        for event in events:
            sample = event["baseline"]["peak_original"]
            if interval["start"] <= sample < interval["end"]:
                event["interval_index"] = index
                event["condition"] = interval["condition"]
                event["interval_reference_consequence"] = {}
                for label, identity in (("baseline", "baseline"), ("C02", "R2R-C02")):
                    mapping = {
                        int(refs[i] + offset): (i, offset) for i, offset in scored[identity][1].items()
                    }
                    match = mapping.get(sample) if event[label]["final_survivor"] else None
                    event["interval_reference_consequence"][label] = {
                        "reference_index": match[0] if match else None,
                        "symbol": str(symbols[match[0]]) if match else None,
                        "offset_samples": match[1] if match else None,
                        "final_survivor": event[label]["final_survivor"],
                    }
    result = {
        "status": "passed",
        "case_id": cid,
        "parent_record": item["parent_record"],
        "channel": channel,
        "snr_db": item["snr_db"],
        "protocol_sha256": digest(DOCS / "phase3-lock-protocol.json"),
        "baseline_arrays_peaks_intervals_exact_priority2": True,
        "c01_full_invariance": True,
        "traces": {identity: trace_metadata(trace) for identity, trace in traces.items()},
        "rows": rows,
        "interval_evidence": evidence,
        "c02_audit_counts": lineage_counts,
        "c02_changed_events": events,
        "c02_changed_final_samples": changed_samples,
        "full_record_scores": {identity: result[0] for identity, result in full_scores.items()},
        "full_reference_consequence_label": "Uninterrupted-record matching; interval_reference_consequence uses the frozen NSTDB reporting intervals",
    }
    save(destination, result)
    print(f"NSTDB {cid}: baseline exact, C01 invariant, C02 lineage audited", flush=True)
    return result


def pool_rows(rows, evidence, keys):
    frame = pd.DataFrame(rows)
    by_interval = {
        (row["candidate_id"], row["record"], row["channel"], row["interval_index"]): row for row in evidence
    }
    result = []
    for values, group in frame.groupby(keys, sort=True, dropna=False):
        values = values if isinstance(values, tuple) else (values,)
        offsets = [
            offset
            for row in group.to_dict("records")
            for offset in by_interval[
                (row["candidate_id"], row["record"], row["channel"], row["interval_index"])
            ]["offset_samples"]
        ]
        totals = {
            name: int(group[name].sum())
            for name in (
                "tp",
                "fp",
                "fn",
                "lost_matches",
                "gained_matches",
                "shifted_matches",
                "new_false_positive_samples",
                "removed_false_positive_samples",
            )
        }
        result.append(
            {
                **dict(zip(keys, values, strict=True)),
                "parents": int(group.parent_record.nunique()),
                "intervals": len(group),
                "references": int(group.references.sum()),
                **totals,
                **metrics(totals["tp"], totals["fp"], totals["fn"], offsets),
                "data_role": "exposed_development",
                "source_database_parent_count": 2,
            }
        )
    return result


def run():
    require_protocol()
    assert read(DOCS / "phase3-candidate-replay.json")["status"] == "passed"
    source = {**source_seal(), "backend/research/priority2r_phase3/nstdb.py": digest(__file__)}
    start = DOCS / "nstdb-start.json"
    if start.exists():
        assert read(start)["source_sha256"] == source
    else:
        save(
            start,
            {
                "started_utc": datetime.now(UTC).isoformat(),
                "source_sha256": source,
                "protocol_sha256": digest(DOCS / "phase3-lock-protocol.json"),
            },
        )
    old = pd.read_csv(
        ROOT / "backend/research/results/priority2/nstdb-metrics.csv", float_precision="round_trip"
    )
    inventory = [row for row in read(P2 / "channel-inventory.json") if row["database"] == "nstdb"]
    assert len(inventory) == 24
    cases = [run_case(item, old) for item in inventory]
    rows = [row for case in cases for row in case["rows"]]
    evidence = [row for case in cases for row in case["interval_evidence"]]
    parent = pool_rows(rows, evidence, ["candidate_id", "parent_record", "channel", "snr_db", "condition"])
    pooled = pool_rows(rows, evidence, ["candidate_id", "channel", "snr_db", "condition"])
    csv_write(DOCS / "phase3-nstdb-interval-results.csv", rows)
    csv_write(DOCS / "phase3-nstdb-parent-channel.csv", parent)
    csv_write(DOCS / "phase3-nstdb-results.csv", pooled)
    counts = Counter()
    for case in cases:
        counts.update(case["c02_audit_counts"])
    save(
        DOCS / "nstdb-complete.json",
        {
            "status": "passed",
            "channels": 24,
            "candidate_runs": 48,
            "interval_rows": len(rows),
            "parents": ["118", "119"],
            "c01_exact_invariance": True,
            "c02_audit_counts": dict(counts),
            "start_sha256": digest(start),
            "all_results_development_exposed": True,
        },
    )


if __name__ == "__main__":
    run()
