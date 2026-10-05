"""Read-only Phase 4B reporting of locked v3 outputs under the sealed protocol."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from research.validation_v3.contract import (
    digest,
    file_hash,
    make_job,
    output_identity,
    session_identity,
    validate_descriptor,
    verify_package,
)
from research.validation_v3.runner import verify_complete_record
from research.validation_v3.science_bridge import scored
from research.validation_v3.statistics import bootstrap, count_metrics

BASE = Path(__file__).resolve().parent / "results/priority2r/phase4b"
PACKAGE = BASE.parent / "phase4r3/phase4r3-package-candidate-final.json"
ALGOS = ("current", "c03", "faithful")
KEYS = ("tp", "fp", "fn")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(name, value):
    with (BASE / name).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def counts():
    return dict.fromkeys(KEYS, 0)


def add(target, source):
    for key in KEYS:
        target[key] += int(source[key])


def timing(values):
    arr = np.asarray(values, dtype=float)
    return {"count": len(values), "signed_median_ms": float(np.median(arr)) if len(arr) else None,
            "absolute_median_ms": float(np.median(np.abs(arr))) if len(arr) else None,
            "absolute_p95_ms": float(np.percentile(np.abs(arr), 95)) if len(arr) else None}


def evidence():
    package, descriptor, protocol = read(PACKAGE), read(BASE / "phase4b-svdb-descriptor.json"), read(BASE / "phase4b-validation-protocol.json")
    verify_package(package)
    validate_descriptor(descriptor)
    identity = session_identity(package, protocol, descriptor)
    assert identity == read(BASE / "phase4b-session-identity.json")
    assert digest(protocol) == read(BASE / "phase4b-protocol-seal.json")["protocol_canonical_sha256"]
    run = BASE / "one-shot-run"
    completion = read(run / "completion.json")
    assert completion["status"] == "complete", "Incomplete execution cannot yield scientific inference"
    rows, boundaries, starts, fp_rows, failures = [], [], [], [], []
    clusters = {}
    pooled = {algo: counts() for algo in ALGOS}
    channels = defaultdict(lambda: {algo: counts() for algo in ALGOS})
    symbol = defaultdict(lambda: {algo: {"support": 0, "matched": 0} for algo in ALGOS})
    offsets = {algo: [] for algo in ALGOS}
    lineage, excluded = Counter(), Counter()
    boundary_targets = Counter()
    integrity = []
    hashes = {}
    with (BASE / "phase4b-changed-decisions.jsonl").open("x", encoding="utf-8") as changes:
        for spec in descriptor["records"]:
            rec = spec["record"]
            directory = run / "records" / rec
            ok, reason = verify_complete_record(directory, identity["identity_sha256"])
            assert ok, (rec, reason)
            data = read(directory / "record.json")
            assert data["validation_input"] == output_identity(make_job(package, protocol, descriptor, rec, directory))
            assert len(data["leads"]) == spec["metadata"]["signal_count"]
            assert sorted(x["identity"]["channel"] for x in data["leads"]) == list(range(spec["metadata"]["signal_count"]))
            hashes[rec] = read(directory / "complete.json")
            excluded.update(data["excluded_symbols"])
            clusters[rec] = {algo: counts() for algo in ALGOS}
            sidecar_count = 0
            covered = defaultdict(lambda: {"c03": set(), "faithful": set()})
            with (directory / "changed-decisions.jsonl").open(encoding="utf-8") as stream:
                for line in stream:
                    change = json.loads(line)
                    lineage[(change["scope"], change["lineage"])] += 1
                    sidecar_count += 1
                    for algo in ("c03", "faithful"):
                        if change.get(algo + "_only_output"):
                            covered[(change["scope"], change["channel"])][algo].add(change["candidate_sample"])
                    changes.write(line)
                    if change["lineage"] not in {"direct_first_qrs_correction", "downstream_state_propagation"}:
                        integrity.append({"record": rec, "reason": "unexplained changed decision"})
            assert sidecar_count == hashes[rec]["changed_decision_rows"]
            for scope, items in (("lead", data["leads"]), ("boundary", data["boundary"])):
                for item in items:
                    alg = item.get("algorithms", {})
                    if all(alg.get(a, {}).get("status") in {"success", "success_zero_detections"} for a in ("c03", "faithful")):
                        for algo, other in (("c03", "faithful"), ("faithful", "c03")):
                            difference = set(alg[algo]["detections"]) - set(alg[other]["detections"])
                            if difference != covered[(scope, item["identity"]["channel"])][algo]:
                                integrity.append({"record": rec, "scope": scope, "channel": item["identity"]["channel"],
                                                  "reason": "Output difference not exactly covered by changed-decision audit", "algorithm": algo})
            for lead in data["leads"]:
                ident = lead["identity"]
                fs = ident["fs"]
                for algo in ALGOS:
                    result = lead["algorithms"].get(algo, {})
                    score = lead["scores"].get(algo, {})
                    row = {**ident, "cluster": rec, "algorithm": algo, "units": lead["units"],
                           "lead_status": lead["status"], "processing_status": result.get("status", lead["status"]),
                           "reason_codes": result.get("errors", []), "initialization": result.get("initialization", []),
                           "runtime_seconds": result.get("runtime_seconds"), "eligible_references": len(score.get("eligible_reference_indices", [])),
                           "metric_status": score.get("metric_status", "unavailable"), "metrics": score.get("metrics"),
                           "timing": timing(score.get("timing_offsets_ms", [])),
                           "signed_sample_offsets": list(score.get("matches", {}).values()),
                           "signed_timing_offsets_ms": score.get("timing_offsets_ms", []),
                           "absolute_timing_offsets_ms": [abs(x) for x in score.get("timing_offsets_ms", [])]}
                    rows.append(row)
                    if row["metric_status"] != "scored":
                        failures.append(row)
                        continue
                    for target in (pooled[algo], clusters[rec][algo], channels[str(ident["channel"])][algo]):
                        add(target, score["metrics"])
                    offsets[algo].extend(score["timing_offsets_ms"])
                    for sym, val in score["symbol"].items():
                        symbol[sym][algo]["support"] += val["support"]
                        symbol[sym][algo]["matched"] += val["matched"]
                    fps = score["fp_samples"]
                    back = set(result["backsearch"])
                    fp_rows.append({**ident, "cluster": rec, "algorithm": algo, "total_fp": len(fps),
                                    "early_first_10s": sum(x < 10 * fs for x in fps),
                                    "remainder": sum(x >= 10 * fs for x in fps),
                                    "backsearch_fp": sum(x in back for x in fps) if algo != "current" else None,
                                    "normal_fp": sum(x not in back for x in fps) if algo != "current" else None,
                                    "pathway_note": "Current detector does not expose this pathway" if algo == "current" else "Persisted backsearch coordinates",
                                    "initialization": result["initialization"], "fp_samples": fps})
                    for seconds in protocol["natural_start"]["seconds"]:
                        end = min(spec["metadata"]["samples"], int(np.ceil(seconds * fs)))
                        spans = [(a, min(b, end)) for a, b in lead["spans"] if a < end]
                        flutter = [(a, min(b, end)) for a, b in data["flutter"] if a < end]
                        natural = scored({**result, "detections": [x for x in result["detections"] if 0 <= x < end]},
                                         np.asarray(data["references"]), np.asarray(data["symbols"]), fs, spans, flutter)
                        starts.append({**ident, "algorithm": algo, "seconds": seconds, "score": natural})
            for boundary in data["boundary"]:
                boundaries.append(boundary)
                if boundary["status"] == "scored":
                    for algo in ("faithful", "c03"):
                        boundary_targets[algo] += int(boundary["target_matched"][algo])
                else:
                    boundary_targets["unavailable"] += 1
    expected = descriptor["expected_record_channel_count"]
    assert len(rows) == expected * 3
    assert len(boundaries) == expected
    bootstrap_result = bootstrap(clusters, digest(protocol)) if not failures else {"status": "INCONCLUSIVE_UNAVAILABLE_PRIMARY_ROWS"}
    boundary_class = ("BOUNDARY MECHANISM INCONCLUSIVE" if boundary_targets["unavailable"] or integrity else
                      "BOUNDARY MECHANISM REPLICATED" if boundary_targets["c03"] > boundary_targets["faithful"] else
                      "BOUNDARY MECHANISM NOT REPLICATED")
    metrics = {algo: count_metrics(c) for algo, c in pooled.items()}
    comparisons = {other: {k: metrics["c03"][k] - metrics[other][k] if metrics["c03"][k] is not None and metrics[other][k] is not None else None
                          for k in (*KEYS, "sensitivity", "ppv", "f1")} for other in ("current", "faithful")}
    resource = resource_summary(run, package["resource_policy"])
    if not resource["limits_pass"]:
        integrity.append({"reason": "resource limits failed"})
    classification, next_state = classify(bootstrap_result, bool(failures), bool(integrity))
    artifacts = {
        "phase4b-record-channel-results.json": rows,
        "phase4b-cluster-results.json": {rec: {algo: count_metrics(c) for algo, c in val.items()} for rec, val in clusters.items()},
        "phase4b-channel-results.json": {ch: {algo: count_metrics(c) for algo, c in val.items()} for ch, val in channels.items()},
        "phase4b-symbol-results.json": {s: {algo: {**v, "sensitivity": v["matched"] / v["support"] if v["support"] else None} for algo, v in val.items()} for s, val in symbol.items() if any(v["support"] for v in val.values())},
        "phase4b-timing-results.json": {algo: timing(val) for algo, val in offsets.items()},
        "phase4b-comparisons.json": {"pooled": metrics, "c03_minus": comparisons, "denominator": "all intended channels" if not failures else "available rows only; no primary inference"},
        "phase4b-changed-decision-audit.json": {"lineage_counts": [{"scope": s, "lineage": l, "count": n} for (s, l), n in sorted(lineage.items())], "integrity_failures": integrity, "sidecar_sha256": file_hash(BASE / "phase4b-changed-decisions.jsonl")},
        "phase4b-boundary-challenge.json": {"classification": boundary_class, "target_counts": dict(boundary_targets), "rows": boundaries},
        "phase4b-natural-start.json": starts,
        "phase4b-false-positive-analysis.json": {"rows": fp_rows, "delta_fp_c03_current": comparisons["current"]["fp"], "no_true_class_assigned": True},
        "phase4b-bootstrap-results.json": bootstrap_result,
        "phase4b-resource-summary.json": resource,
        "phase4b-failure-accounting.json": {"records_intended": len(descriptor["records"]), "record_channels_intended": expected, "record_channels_accounted": len(rows) // 3, "algorithm_rows": len(rows), "unavailable_rows": failures, "integrity_failures": integrity, "processing_statuses": dict(Counter(r["processing_status"] for r in rows)), "excluded_annotation_symbols_counted_once_per_record": dict(excluded)},
        "phase4b-completion-hashes.json": hashes,
        "phase4b-provisional-decision.json": {"classification": classification, "next_state": next_state, "boundary_classification": boundary_class, "pending": "final regression/protected-hash/reproducibility gates", "session": identity},
    }
    for name, value in artifacts.items():
        write(name, value)
    print(json.dumps({"classification_pending_final_integrity": classification, "pooled": metrics, "bootstrap": bootstrap_result.get("estimate"), "boundary": boundary_class}, indent=2))


def resource_summary(run, policy):
    peaks, lows, samples = {}, {}, 0
    with (run / "runtime-resource.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            samples += 1
            for key in ("parent_rss_bytes", "worker_rss_bytes", "available_system_bytes", "parent_handle_count", "parent_thread_count", "active_workers"):
                if row.get(key):
                    value = int(row[key])
                    peaks[key] = max(peaks.get(key, value), value)
                    lows[key] = min(lows.get(key, value), value)
    status = read(run / "status.json")
    good = (samples > 0 and peaks["parent_rss_bytes"] < policy["parent_reserve_bytes"]
            and peaks["worker_rss_bytes"] <= policy["worker_peak_budget_bytes"]
            and lows["available_system_bytes"] >= policy["stop_if_available_system_memory_below_bytes"]
            and peaks["active_workers"] == policy["max_active_record_workers"]
            and all(r["status"] == "complete" and not r.get("terminated_for_resource_floor", False) for r in status["records"].values()))
    return {"samples": samples, "minima": lows, "maxima": peaks, "limits_pass": good,
            "policy": policy, "worker_lifecycle": status, "telemetry_sha256": file_hash(run / "runtime-resource.csv")}


def classify(result, unavailable, invalid):
    if invalid:
        return "PHASE 4B INVALIDATED", "PRIORITY #2R PHASE 4B INVALIDATED — NO EXTERNAL VALIDATION CONCLUSION"
    estimates = result.get("estimate", {})
    se = estimates.get("sensitivity", {}).get("ci95", [None, None])
    ppv = estimates.get("ppv", {}).get("ci95", [None, None])
    if unavailable or None in se or None in ppv or se[0] <= 0 <= se[1]:
        return "C03 EXTERNAL VALIDATION INCONCLUSIVE", "PRIORITY #2R VALIDATION COMPLETE — EXTERNAL EVIDENCE INCONCLUSIVE"
    if se[0] > 0:
        if ppv[1] < 0:
            return "C03 EXTERNAL REMEDIATION SUPPORTED — SENSITIVITY/PPV TRADEOFF CONFIRMED", "PRIORITY #2R VALIDATION COMPLETE — PRODUCT ACCEPTABILITY REVIEW REQUIRED"
        return "C03 EXTERNAL REMEDIATION SUPPORTED — PPV TRADEOFF NOT ESTABLISHED", "PRIORITY #2R VALIDATION COMPLETE — READY FOR PRIORITY #2R CLOSEOUT / PRODUCTION-INTEGRATION DECISION REVIEW"
    return "C03 EXTERNAL REMEDIATION NOT SUPPORTED", "PRIORITY #2R VALIDATION COMPLETE — DO NOT PROMOTE C03"


if __name__ == "__main__":
    evidence()
