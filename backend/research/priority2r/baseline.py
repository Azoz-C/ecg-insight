"""Trace every already exposed MIT-BIH baseline channel using the frozen comparator."""

from collections import Counter
from datetime import UTC, datetime

import numpy as np

from app.processing.validity import eligible_spans, source_validity
from research.priority2.evaluation import core, inside
from research.priority2r.attribution import ReferenceAttributor
from research.priority2r.data import frozen_score, read_known_record
from research.priority2r.io import DOCS, RESULTS, csv_rows, plain, save_trace
from research.priority2r.phase1 import DOCS as OLD_DOCS
from research.priority2r.phase1 import OUTPUT, PHASE, ROOT, digest, immutable, read
from research.priority2r.trace import trace_detector


def run():
    assert read(PHASE / "phase1-verification.json")["status"] == "passed"
    assert (DOCS / "phase2-plan.json").exists()
    immutable(
        DOCS / "baseline-trace-start.json",
        {
            "started_utc": datetime.now(UTC).isoformat(),
            "phase2_plan_sha256": digest(DOCS / "phase2-plan.json"),
            "source_sha256": {
                p.relative_to(ROOT).as_posix(): digest(p)
                for p in (ROOT / "backend/research/priority2r").glob("*.py")
            },
            "tooling_tests": "44 passed, tests/test_priority2r_trace.py; ordinary and controlled-stage fixtures",
            "scope": "Trace frozen baseline only; no remediation variant outcomes have been inspected",
        },
    )
    metrics_rows, stage_rows = [], []
    inventory = [item for item in read(OLD_DOCS / "channel-inventory.json") if item["database"] == "mitdb"]
    for item in inventory:
        record, channel, fs = item["record"], item["channel"], item["fs"]
        prefix = RESULTS / "baseline" / f"{record}-{channel}"
        recording, refs, symbols, flutter = read_known_record("mitdb", record)
        raw = recording.p_signal[:, channel]
        stages, expected, _ = core(raw, fs)
        trace = trace_detector(stages["filtered"], fs)
        np.testing.assert_array_equal(trace.final_local, expected)
        with np.load(OUTPUT / "baseline" / f"{record}-{channel}.npz") as stored:
            np.testing.assert_array_equal(stored["peaks"], trace.final_local)
            np.testing.assert_array_equal(stored["filtered"], trace.ecg)
        metrics, matches, false_positives, eligible = frozen_score(
            refs, trace.final_local, fs, [(0, len(raw))], flutter
        )
        spans = eligible_spans(source_validity(raw, channel=str(channel)), fs)
        assert len(spans) == 1
        context = {
            "record": record,
            "channel": channel,
            "lead": item["lead"],
            "fs": fs,
            "span_id": spans[0].id,
            "trace": prefix.relative_to(ROOT).as_posix() + ".json",
        }
        attribution = ReferenceAttributor(trace)
        rows, counts = [], Counter()
        for index, sample in enumerate(refs):
            if index not in eligible:
                rows.append(
                    {
                        **context,
                        "reference_index": index,
                        "sample": int(sample),
                        "symbol": str(symbols[index]),
                        "evaluable": False,
                        "stage": "flutter_excluded",
                    }
                )
                continue
            row = attribution.reference(int(sample), matches.get(index))
            # Reference spacing is descriptive, not a product RR measurement.
            row.update(
                {
                    "reference_index": index,
                    "symbol": str(symbols[index]),
                    "evaluable": True,
                    "previous_reference_samples": int(sample - refs[index - 1])
                    if index > 0 and index - 1 in eligible
                    else None,
                    "next_reference_samples": int(refs[index + 1] - sample)
                    if index + 1 in eligible
                    else None,
                }
            )
            rows.append({**context, **row})
            counts[row["stage"]] += 1
        assert counts["matched"] == metrics["tp"] and sum(counts.values()) == metrics["tp"] + metrics["fn"]
        csv_rows(str(prefix) + "-references.csv.gz", rows)
        false_set = set(false_positives)
        detections = []
        for index, peak in enumerate(trace.final_original):
            lineage = attribution.final_by_peak[int(peak)]
            detections.append(
                {
                    **context,
                    "sample": int(peak),
                    "false_positive": index in false_set,
                    "flutter_excluded": bool(inside(np.array([peak]), flutter)[0]),
                    "candidate_local": lineage["candidate_local"],
                    "candidate_energy": lineage["energy"],
                    "threshold": lineage["threshold"],
                    "refinement_shift_samples": lineage["displacement_samples"],
                    "decision": lineage["decision"],
                    "true_symbol": None,
                    "true_symbol_unavailable_reason": "unmatched_detection_has_no_reference_morphology"
                    if index in false_set
                    else "see_reference_matching",
                }
            )
        csv_rows(str(prefix) + "-detections.csv.gz", detections)
        save_trace(prefix, trace, full_arrays=True)
        metrics_rows.append({**item, **metrics, "trace_exactly_equals_frozen": True})
        stage_rows.extend(
            {"record": record, "channel": channel, "lead": item["lead"], "stage": stage, "references": count}
            for stage, count in counts.items()
        )
        immutable(
            str_path(prefix, "-complete.json"),
            plain({"metrics": metrics, "stages": dict(counts), "exact_equal": True}),
        )
        print(
            f"{record}/{channel}: TP={metrics['tp']} FP={metrics['fp']} FN={metrics['fn']} {dict(counts)}",
            flush=True,
        )
    csv_rows(DOCS / "baseline-trace-metrics.csv", metrics_rows)
    csv_rows(DOCS / "baseline-stage-counts.csv", stage_rows)
    immutable(
        DOCS / "baseline-trace-complete.json",
        {"channels": len(metrics_rows), "exact_equal": True, "completed_utc": datetime.now(UTC).isoformat()},
    )


def str_path(prefix, suffix):
    return prefix.parent / (prefix.name + suffix)


if __name__ == "__main__":
    run()
