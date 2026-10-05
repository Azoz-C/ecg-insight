"""Aggregate sealed INCART record results without rerunning any detector."""

from __future__ import annotations

import csv
import json
import platform
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import scipy
import wfdb

from research.priority2.evaluation import BEAT_SYMBOLS, metrics
from research.priority2r_phase4.acquire import DATA, RECORDS
from research.priority2r_phase4.run import ALGOS, RECORD_OUT, protected_hashes_match
from research.priority2r_phase4.setup import OUT, ROOT, sha


def write_csv(name: str, rows: list[dict]) -> Path:
    path = OUT / name
    fields = list(dict.fromkeys(key for row in rows for key in row)) if rows else ["status"]
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, separators=(",", ":")) if isinstance(value, (dict, list)) else value
                             for key, value in row.items()})
    return path


def write_json(name: str, value: dict) -> Path:
    path = OUT / name
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    return path


def count_metrics(counts: dict) -> dict:
    return {key: metrics(*[counts[k] for k in ("tp", "fp", "fn")])[key]
            for key in ("tp", "fp", "fn", "sensitivity", "ppv", "f1")}


def bootstrap(patient_counts: dict, protocol_hash: str) -> dict:
    patients = sorted(patient_counts)
    seed = int(protocol_hash[:16], 16)
    if not patients:
        return {"patient_ids": [], "patient_count": 0, "seed": seed,
                "seed_derivation": "int(protocol_sha256[:16],16)", "replicates": 10000,
                "resampling_unit": "official source patient; all records/leads retained per draw",
                "estimate": {k: {"delta": None, "ci95": [None, None], "finite_replicates": 0}
                             for k in ("sensitivity", "ppv", "f1")},
                "replicate_deltas": {k: [] for k in ("sensitivity", "ppv", "f1")},
                "implementation_sha256": sha(ROOT / "backend/research/priority2r_phase4/analyze.py")}
    rng = np.random.default_rng(seed)
    arrays = {algo: np.asarray([[patient_counts[p][algo][k] for k in ("tp", "fp", "fn")]
                                for p in patients], dtype=np.int64) for algo in ("current", "c03")}
    indices = rng.integers(0, len(patients), size=(10000, len(patients)))
    totals = {algo: arr[indices].sum(axis=1) for algo, arr in arrays.items()}
    def measure(x: np.ndarray, key: str) -> np.ndarray:
        tp, fp, fn = x[:, 0], x[:, 1], x[:, 2]
        den = {"sensitivity": tp + fn, "ppv": tp + fp, "f1": 2 * tp + fp + fn}[key]
        num = 2 * tp if key == "f1" else tp
        return np.divide(num, den, out=np.full(len(tp), np.nan), where=den != 0)
    estimates, replicates = {}, {}
    for key in ("sensitivity", "ppv", "f1"):
        c = measure(totals["c03"], key)
        b = measure(totals["current"], key)
        delta = c - b
        pooled = {algo: count_metrics(dict(zip(("tp", "fp", "fn"), arrays[algo].sum(axis=0))))
                  for algo in arrays}
        point = (pooled["c03"][key] - pooled["current"][key]
                 if pooled["c03"][key] is not None and pooled["current"][key] is not None else None)
        finite = delta[np.isfinite(delta)]
        ci = [float(x) for x in np.percentile(finite, [2.5, 97.5])] if len(finite) == 10000 else [None, None]
        estimates[key] = {"delta": point, "ci95": ci, "finite_replicates": len(finite)}
        replicates[key] = [float(x) if np.isfinite(x) else None for x in delta]
    return {"patient_ids": patients, "patient_count": len(patients), "seed": seed,
            "seed_derivation": "int(protocol_sha256[:16],16)", "replicates": 10000,
            "resampling_unit": "official source patient; all records/leads retained per draw",
            "estimate": estimates, "replicate_deltas": replicates,
            "implementation_sha256": sha(ROOT / "backend/research/priority2r_phase4/analyze.py")}


def classify(bootstrap_result: dict, integrity: bool, paired_rows: int) -> str:
    if not integrity:
        return "PHASE 4 INVALIDATED"
    se = bootstrap_result["estimate"]["sensitivity"]["ci95"]
    ppv = bootstrap_result["estimate"]["ppv"]["ci95"]
    if paired_rows < 900 or any(x is None for x in se + ppv):
        return "C03 EXTERNAL VALIDATION INCONCLUSIVE"
    if se[0] > 0:
        return ("C03 EXTERNAL REMEDIATION SUPPORTED — SENSITIVITY/PPV TRADEOFF CONFIRMED"
                if ppv[1] < 0 else "C03 EXTERNAL REMEDIATION SUPPORTED — PPV TRADEOFF NOT ESTABLISHED")
    if se[1] <= 0:
        return "C03 EXTERNAL REMEDIATION NOT SUPPORTED"
    return "C03 EXTERNAL VALIDATION INCONCLUSIVE"


def main() -> None:
    protocol_hash = sha(OUT / "phase4-validation-protocol.json")
    role = json.loads((OUT / "phase4-data-role.json").read_text(encoding="utf-8"))
    assert role["validation_data_now_exposed"] and role["protocol_sha256"] == protocol_hash
    assert sorted(x.stem for x in RECORD_OUT.glob("*.json")) == RECORDS
    record_leads, paired, timing, mechanism, changes, boundary, natural, fp, runtime = [], [], [], [], [], [], [], [], []
    aggregates = {"patient": defaultdict(lambda: defaultdict(Counter)),
                  "lead": defaultdict(lambda: defaultdict(Counter)),
                  "record": defaultdict(lambda: defaultdict(Counter))}
    symbol_counts = defaultdict(lambda: defaultdict(Counter))
    excluded_symbols = Counter()
    all_boundary = Counter()
    for record in RECORDS:
        data = json.loads((RECORD_OUT / f"{record}.json").read_text(encoding="utf-8"))
        excluded_symbols.update(data["excluded_symbols"])
        refs = np.asarray(data["references"], dtype=int)
        assert len(data["leads"]) == len(data["boundary"]) == 12
        for row, challenge in zip(data["leads"], data["boundary"], strict=True):
            identity = row["identity"]
            patient, lead = identity["patient_id"], identity["lead"]
            base = {**identity, "units": row["units"], "status": row["status"],
                    "reference_support": row["reference_support"], "observed_spans": len(row["spans"]),
                    "nonfinite_samples": row["nonfinite_samples"],
                    "conversion_to_mV": row.get("conversion_to_mV")}
            flat = dict(base)
            available_pair = all(row.get("scores", {}).get(a, {}).get("metric_status") == "scored"
                                 for a in ("current", "c03"))
            for algo in ALGOS:
                run = row["algorithms"].get(algo)
                scored = row.get("scores", {}).get(algo)
                m = None if scored is None else scored["metrics"]
                flat[f"{algo}_status"] = None if run is None else run["status"]
                flat[f"{algo}_identity"] = None if run is None else run["algorithm_identity"]
                flat[f"{algo}_initialization"] = None if run is None else run["initialization"]
                flat[f"{algo}_runtime_seconds"] = None if run is None else run["runtime_seconds"]
                flat[f"{algo}_errors"] = None if run is None else run["errors"]
                for field in ("tp", "fp", "fn", "sensitivity", "ppv", "f1"):
                    flat[f"{algo}_{field}"] = None if m is None else m[field]
                for field in ("signed_offset_ms_p5", "signed_offset_ms_p50", "signed_offset_ms_p95",
                              "absolute_offset_ms_p5", "absolute_offset_ms_p50", "absolute_offset_ms_p95"):
                    flat[f"{algo}_{field}"] = None if m is None else m[field]
                if run is None:
                    continue
                runtime.append({**identity, "algorithm": algo, "status": run["status"],
                                "runtime_seconds": run["runtime_seconds"], "initialization": run["initialization"],
                                "span_statuses": run["span_statuses"],
                                "errors": run["errors"], "detections": len(run["detections"]),
                                "zero_detections": len(run["detections"]) == 0,
                                "unit_conversion_to_mV": row.get("conversion_to_mV")})
                if m is None:
                    continue
                timing.append({**identity, "algorithm": algo, "matched_count": m["tp"],
                               **{k: v for k, v in m.items() if "offset_ms_" in k}})
                if available_pair:
                    for level, key in (("patient", patient), ("lead", lead), ("record", record)):
                        aggregates[level][key][algo].update({k: m[k] for k in ("tp", "fp", "fn")})
                for symbol, counts in scored["symbol"].items():
                    symbol_counts[symbol][algo].update(counts)
                back = set(run["backsearch"])
                for sample in scored["fp_samples"]:
                    span_index = next((i for i, (a, b) in enumerate(row["spans"]) if a <= sample < b), None)
                    fp.append({**identity, "algorithm": algo, "sample": sample, "time_seconds": sample / identity["fs"],
                               "first_10_seconds": sample < 10 * identity["fs"],
                               "initialization": run["initialization"][span_index] if span_index is not None else "unattributed_span",
                               "detection_origin": "backsearch" if sample in back else "normal"})
                matched_indices = set(map(int, scored["matches"]))
                for window in (1, 5, 10):
                    cutoff = window * identity["fs"]
                    ref_indices = [i for i in scored["eligible_reference_indices"] if refs[i] < cutoff]
                    natural.append({**identity, "algorithm": algo, "window_seconds": window,
                                    "references": len(ref_indices), "matched": sum(i in matched_indices for i in ref_indices),
                                    "detections": sum(sample < cutoff for sample in run["detections"]),
                                    "unmatched_outputs": sum(sample < cutoff for sample in scored["fp_samples"])})
            record_leads.append(flat)
            if available_pair:
                current, c03 = row["scores"]["current"]["metrics"], row["scores"]["c03"]["metrics"]
                paired.append({**identity, "reference_support": row["reference_support"],
                               **{f"delta_{k}": c03[k] - current[k] if c03[k] is not None and current[k] is not None else None
                                  for k in ("sensitivity", "ppv", "f1", "fp", "fn")}})
            c_run, f_run = row["algorithms"].get("c03"), row["algorithms"].get("faithful")
            these_changes = row.get("changed_decisions", [])
            changes.extend(these_changes)
            mechanism.append({**identity, "status": row["status"],
                              "faithful_detections": None if f_run is None else len(f_run["detections"]),
                              "c03_detections": None if c_run is None else len(c_run["detections"]),
                              "faithful_tp": flat.get("faithful_tp"), "faithful_fp": flat.get("faithful_fp"),
                              "faithful_fn": flat.get("faithful_fn"), "c03_tp": flat.get("c03_tp"),
                              "c03_fp": flat.get("c03_fp"), "c03_fn": flat.get("c03_fn"),
                              "changed_decisions": len(these_changes),
                              "direct_corrections": sum(x["lineage"] == "direct_first_qrs_correction" for x in these_changes),
                              "unexplained": sum(x["lineage"] == "unexplained" for x in these_changes)})
            b = {**identity, "status": challenge["status"],
                 "selected_reference_sample": challenge.get("selected_reference_sample"),
                 "span_start": challenge.get("start"), "span_end": challenge.get("end"),
                 "reference_support": challenge.get("reference_support")}
            for algo in ("faithful", "c03"):
                br = challenge.get("algorithms", {}).get(algo)
                bs = challenge.get("scores", {}).get(algo)
                b[f"{algo}_target_matched"] = challenge.get("target_matched", {}).get(algo)
                b[f"{algo}_status"] = None if br is None else br["status"]
                b[f"{algo}_initialization"] = None if br is None else br["initialization"]
                for field in ("tp", "fp", "fn"):
                    b[f"{algo}_{field}"] = None if bs is None or bs["metrics"] is None else bs["metrics"][field]
            b["changed_decisions"] = len(challenge.get("changed_decisions", []))
            b["unexplained"] = sum(x["lineage"] == "unexplained" for x in challenge.get("changed_decisions", []))
            boundary.append(b)
            all_boundary.update({"c03_target_matched": int(bool(b["c03_target_matched"])),
                                 "faithful_target_matched": int(bool(b["faithful_target_matched"])),
                                 "unexplained": b["unexplained"]})
    assert len(record_leads) == len(boundary) == 900
    write_csv("phase4-record-lead-results.csv", record_leads)
    write_csv("phase4-c03-vs-current-paired.csv", paired)
    write_csv("phase4-timing-results.csv", timing)
    write_csv("phase4-faithful-xqrs-mechanism.csv", mechanism)
    write_csv("phase4-first-qrs-changed-decisions.csv", changes)
    write_csv("phase4-boundary-challenge.csv", boundary)
    write_csv("phase4-natural-start-analysis.csv", natural)
    write_csv("phase4-false-positive-analysis.csv", fp)
    write_csv("phase4-runtime-status.csv", runtime)
    patient_counts = aggregates["patient"]
    paired_patient_ids = sorted(patient_counts)
    patient_rows = []
    for patient in sorted({x["patient_id"] for x in record_leads}):
        records = {x["record"] for x in record_leads if x["patient_id"] == patient}
        n_leads = sum(x["patient_id"] == patient for x in record_leads)
        item = {"patient_id": patient, "records": len(records), "record_leads": n_leads,
                "paired_record_leads": sum(x["patient_id"] == patient for x in paired),
                "reference_support": sum(x["reference_support"] for x in record_leads if x["patient_id"] == patient)}
        for algo in ALGOS:
            vals = count_metrics(patient_counts[patient][algo])
            item.update({f"{algo}_{k}": v for k, v in vals.items()})
        item.update({f"delta_{k}": item[f"c03_{k}"] - item[f"current_{k}"]
                     if item[f"c03_{k}"] is not None and item[f"current_{k}"] is not None else None
                     for k in ("sensitivity", "ppv", "f1", "fp", "fn")})
        item["unavailable_record_leads"] = n_leads - item["paired_record_leads"]
        patient_rows.append(item)
    write_csv("phase4-patient-results.csv", patient_rows)
    lead_rows = []
    for lead in sorted({x["lead"] for x in record_leads}):
        item = {"lead": lead, "record_leads": sum(x["lead"] == lead for x in record_leads),
                "paired_record_leads": sum(x["lead"] == lead for x in paired)}
        for algo in ALGOS:
            item.update({f"{algo}_{k}": v for k, v in count_metrics(aggregates["lead"][lead][algo]).items()})
        lead_rows.append(item)
    write_csv("phase4-lead-results.csv", lead_rows)
    record_rows = []
    for record in RECORDS:
        item = {"record": record, "patient_id": next(x["patient_id"] for x in record_leads if x["record"] == record),
                "record_leads": sum(x["record"] == record for x in record_leads),
                "paired_record_leads": sum(x["record"] == record for x in paired)}
        for algo in ("current", "c03"):
            item.update({f"{algo}_{k}": v for k, v in count_metrics(aggregates["record"][record][algo]).items()})
        item.update({f"delta_{k}": item[f"c03_{k}"] - item[f"current_{k}"]
                     if item[f"c03_{k}"] is not None and item[f"current_{k}"] is not None else None
                     for k in ("sensitivity", "ppv", "f1", "fp", "fn")})
        record_rows.append(item)
    write_csv("phase4-record-results.csv", record_rows)
    symbol_rows = []
    for symbol in sorted(BEAT_SYMBOLS):
        item = {"symbol": symbol}
        for algo in ALGOS:
            counts = symbol_counts[symbol][algo]
            item.update({f"{algo}_support": counts["support"], f"{algo}_matched": counts["matched"],
                         f"{algo}_sensitivity": counts["matched"] / counts["support"] if counts["support"] else None})
        symbol_rows.append(item)
    write_csv("phase4-symbol-results.csv", symbol_rows)
    bootstrap_counts = {p: {a: {k: patient_counts[p][a][k] for k in ("tp", "fp", "fn")}
                            for a in ("current", "c03")} for p in paired_patient_ids}
    boot = bootstrap(bootstrap_counts, protocol_hash)
    write_json("phase4-bootstrap-results.json", boot)
    unexplained = sum(x["unexplained"] for x in mechanism) + all_boundary["unexplained"]
    boundary_class = ("BOUNDARY MECHANISM INCONCLUSIVE" if unexplained or any(b["status"] != "scored" for b in boundary)
                      else "BOUNDARY MECHANISM REPLICATED" if all_boundary["c03_target_matched"] > all_boundary["faithful_target_matched"]
                      else "BOUNDARY MECHANISM NOT REPLICATED")
    execution = json.loads((OUT / "phase4-execution-freeze.json").read_text(encoding="utf-8"))
    code_unchanged = all(sha(ROOT / p) == h for p, h in execution["source_sha256_by_path"].items())
    protected_unchanged = protected_hashes_match()
    data_manifest = json.loads((OUT / "phase4-incart-manifest.json").read_text(encoding="utf-8"))
    data_unchanged = all(sha(DATA / file["file"]) == file["sha256"] for file in data_manifest["files"])
    integrity = unexplained == 0 and code_unchanged and protected_unchanged and data_unchanged
    classification = classify(boot, integrity, len(paired))
    next_step = {
        "C03 EXTERNAL REMEDIATION SUPPORTED — PPV TRADEOFF NOT ESTABLISHED": "READY FOR CONTROLLED PRODUCTION-INTEGRATION REVIEW",
        "C03 EXTERNAL REMEDIATION SUPPORTED — SENSITIVITY/PPV TRADEOFF CONFIRMED": "REMEDIATION EFFECT VALIDATED; PRODUCT ACCEPTABILITY DECISION REQUIRED BEFORE PROMOTION",
        "C03 EXTERNAL REMEDIATION NOT SUPPORTED": "RETURN TO REMEDIATION DEVELOPMENT WITH INCART NOW EXPOSED",
        "C03 EXTERNAL VALIDATION INCONCLUSIVE": "DO NOT PROMOTE — NEW PRESEALED CONFIRMATORY VALIDATION MAY BE REQUIRED",
        "PHASE 4 INVALIDATED": "RETURN TO REMEDIATION DEVELOPMENT WITH INCART NOW EXPOSED",
    }[classification]
    decision = {"locked_candidate_id": "R2R-C03", "validation_dataset": "incartdb", "version": "1.0.0",
                "protocol_sha256": protocol_hash,
                "candidate_configuration_sha256": json.loads((OUT / "phase4-validation-protocol.json").read_text(encoding="utf-8"))["candidate"]["configuration_sha256"],
                "evaluator_sha256": json.loads((OUT / "phase4-validation-protocol.json").read_text(encoding="utf-8"))["matching"]["sha256"],
                "eligible_patients": len(bootstrap_counts), "source_patients_accounted": len(patient_rows),
                "eligible_records": len({x["record"] for x in paired}), "intended_records": 75,
                "intended_record_leads": 900,
                "paired_record_leads": len(paired), "delta_sensitivity": boot["estimate"]["sensitivity"],
                "delta_ppv": boot["estimate"]["ppv"], "delta_f1": boot["estimate"]["f1"],
                "boundary_target_counts": dict(all_boundary), "boundary_mechanism_classification": boundary_class,
                "final_evidence_classification": classification, "next_step_state": next_step,
                "validation_data_now_exposed": True, "excluded_annotation_symbols": dict(excluded_symbols),
                "unexplained_changed_decisions": unexplained}
    write_json("phase4-decision.json", decision)
    deviations = json.loads((OUT / "phase4-protocol-deviations.json").read_text(encoding="utf-8"))
    assert deviations["outcome_bearing_deviations"] == 0
    totals = {a: count_metrics(Counter({k: sum(int(x[f"{a}_{k}"]) for x in record_leads if x[f"{a}_{k}"] is not None)
                                         for k in ("tp", "fp", "fn")})) for a in ALGOS}
    paired_total = {a: {k: sum(int(x[f"{a}_{k}"]) for x in record_leads if x[f"{a}_{k}"] is not None and
                               any(y["record"] == x["record"] and y["channel"] == x["channel"] for y in paired))
                        for k in ("tp", "fp", "fn")} for a in ("current", "c03")}
    patient_reconciles = all(sum(patient_counts[p][a][k] for p in patient_counts) == paired_total[a][k]
                             for a in ("current", "c03") for k in ("tp", "fp", "fn"))
    lead_reconciles = all(sum(aggregates["lead"][lead][a][k] for lead in aggregates["lead"]) == paired_total[a][k]
                          for a in ("current", "c03") for k in ("tp", "fp", "fn"))
    write_json("phase4-verification.json", {"record_leads": len(record_leads), "paired_record_leads": len(paired),
                                            "patients": len(patient_rows), "paired_patients": len(bootstrap_counts),
                                            "leads": len(lead_rows),
                                            "patient_totals_reconcile": patient_reconciles,
                                            "lead_totals_reconcile": lead_reconciles,
                                            "execution_code_unchanged": code_unchanged,
                                            "protected_code_unchanged": protected_unchanged,
                                            "official_data_unchanged": data_unchanged,
                                            "symbol_matched_reconciles": {a: sum(int(x[f"{a}_matched"]) for x in symbol_rows) == totals[a]["tp"] for a in ALGOS},
                                            "all_tp_plus_fn_equal_support": all(
                                                x[f"{a}_tp"] + x[f"{a}_fn"] == x["reference_support"]
                                                for x in record_leads for a in ALGOS if x[f"{a}_tp"] is not None),
                                            "all_fp_reconcile": {a: sum(x["algorithm"] == a for x in fp) == totals[a]["fp"] for a in ALGOS},
                                            "unexplained_changed_decisions": unexplained,
                                            "descriptive_pooled_event_metrics": totals})
    write_json("phase4-reproducibility.json", {"protocol_sha256": protocol_hash,
                                               "environment": {"python": platform.python_version(),
                                                               "numpy": np.__version__, "scipy": scipy.__version__,
                                                               "wfdb": wfdb.__version__, "platform": platform.platform()},
                                               "record_cache_sha256": {x: sha(RECORD_OUT / f"{x}.json") for x in RECORDS},
                                               "source_sha256": {str(x.relative_to(ROOT)).replace("\\", "/"): sha(x)
                                                                 for x in (ROOT / "backend/research/priority2r_phase4").glob("*.py")},
                                               "data_manifest_sha256": sha(OUT / "phase4-incart-manifest.json")})
    print(json.dumps({"classification": classification, "paired": len(paired),
                      "boundary": boundary_class, "unexplained": unexplained}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
