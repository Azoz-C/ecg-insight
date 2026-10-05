"""Execute exactly the presealed INCART detector comparison once."""

from __future__ import annotations

import json
import math
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime

import numpy as np
import wfdb

from research.priority2.evaluation import BEAT_SYMBOLS, TOLERANCE_SECONDS, core, references, score
from research.priority2r_phase4.acquire import DATA, RECORDS
from research.priority2r_phase4.setup import LOCK, OUT, ROOT, sha
from research.priority2r_xqrs_integration.study import run_xqrs

OK = {"success", "success_zero_detections"}
ALGOS = ("current", "c03", "faithful")
SPAN_MIN = 1
RECORD_OUT = OUT / "record-cache"
REF_PERIOD_SECONDS = json.loads((LOCK / "locked-candidate-config.json").read_text(encoding="utf-8"))["xqrs_default_configuration"]["ref_period"]


def protected_hashes_match() -> bool:
    protected = json.loads((LOCK / "second-lock-protected-hashes.json").read_text(encoding="utf-8"))
    return all(sha(ROOT / path) == item["expected_sha256"]
               for family in ("protected_backend_hashes", "frontend_source_config_hashes")
               for path, item in protected[family].items())


def finite_spans(raw: np.ndarray) -> list[tuple[int, int]]:
    good = np.isfinite(raw)
    edges = np.diff(np.r_[False, good, False].astype(int))
    return [(int(a), int(b)) for a, b in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)) if b - a >= SPAN_MIN]


def preflight() -> dict:
    protocol_path = OUT / "phase4-validation-protocol.json"
    seal = json.loads((OUT / "phase4-protocol-seal.json").read_text(encoding="utf-8"))
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    role = json.loads((OUT / "phase4-data-role.json").read_text(encoding="utf-8"))
    deviations = json.loads((OUT / "phase4-protocol-deviations.json").read_text(encoding="utf-8"))
    manifest = json.loads((OUT / "phase4-incart-manifest.json").read_text(encoding="utf-8"))
    execution = json.loads((OUT / "phase4-execution-freeze.json").read_text(encoding="utf-8"))
    lock = json.loads((LOCK / "locked-candidate-source-hashes.json").read_text(encoding="utf-8"))["sha256_by_path"]
    assert seal["status"] == "sealed_before_outcome_access" and sha(protocol_path) == seal["protocol_sha256"]
    assert execution["protocol_sha256"] == seal["protocol_sha256"]
    assert execution["dataset_manifest_sha256"] == sha(OUT / "phase4-incart-manifest.json")
    assert execution["protocol_deviations_sha256"] == sha(OUT / "phase4-protocol-deviations.json")
    assert role["validation_data_now_exposed"] is False and role["protocol_sha256"] == seal["protocol_sha256"]
    assert deviations["outcome_bearing_deviations"] == 0
    assert all(sha(ROOT / p) == h for p, h in lock.items())
    assert protected_hashes_match()
    assert all(sha(ROOT / p) == h for p, h in execution["source_sha256_by_path"].items())
    assert all(sha(ROOT / p) == h for p, h in protocol["baseline_source_sha256_by_path"].items())
    assert protocol["dataset"]["records_intended"] == RECORDS
    assert [x.upper() for x in protocol["dataset"]["leads_intended"]] == manifest["records"][0]["leads"]
    assert set(protocol["frozen_reference_symbols"]) == BEAT_SYMBOLS
    assert TOLERANCE_SECONDS == protocol["matching"]["tolerance_seconds_inclusive"] == 0.150
    assert protocol["algorithms"] == ["frozen_current_production_detector", "locked_R2R_C03", "faithful_WFDB_XQRS_4.3.1_default"]
    assert protocol["data_policy"]["full_record"] == "all official samples and eligible annotations; no outcome exclusions"
    assert manifest["status"] == "verified_headers_before_scoring" and manifest["record_count"] == 75
    assert manifest["intended_record_leads"] == 900 and manifest["source_patient_count"] == 32
    assert all(x["header_contract_valid"] and x["annotation_file_present"] for x in manifest["records"])
    assert all(sha(DATA / x["file"]) == x["sha256"] for x in manifest["files"])
    assert not RECORD_OUT.exists() or not any(RECORD_OUT.iterdir())
    return {x["record"]: x for x in manifest["records"]}


def run_algorithm(algo: str, raw: np.ndarray, fs: float, spans: list[tuple[int, int]]) -> dict:
    detections, backsearch, decisions = [], [], []
    statuses, initialization, runtimes, errors = [], [], [], []
    initial_states, final_states = [], []
    for start, end in spans:
        segment = raw[start:end]
        if algo == "current":
            before = time.perf_counter()
            try:
                _, peaks, state = core(segment, fs)
                peaks = np.asarray(peaks, dtype=int)
                status = "success" if len(peaks) else "success_zero_detections"
                err = None
                init = "not_applicable"
                initial, final = {}, {"detector": state["detector"]}
                local_decisions, local_backsearch = [], []
            except Exception as exc:  # noqa: BLE001 -- retain the failure, never substitute zero detections
                peaks = np.array([], dtype=int)
                status, err, init = "algorithm_exception", f"{type(exc).__name__}: {exc}", "not_applicable"
                initial, final, local_decisions, local_backsearch = {}, {}, [], []
            elapsed = time.perf_counter() - before
            algorithm_identity = "frozen_current_production_detector"
        else:
            result = run_xqrs(segment, fs, units="mV", learn=True,
                              initial_state_ablation=(algo == "c03"), capture_decisions=True)
            peaks, status, init = result.fiducials, result.status, result.initialization
            err = None if not result.error_type else f"{result.error_type}: {result.error_message}"
            elapsed, initial, final = result.runtime_seconds, result.initial_state, result.final_state
            algorithm_identity = result.architecture
            local_decisions, local_backsearch = result.decisions, result.backsearch_fiducials
        statuses.append(status)
        initialization.append(init)
        runtimes.append(elapsed)
        errors.append(err)
        initial_states.append(initial)
        final_states.append(final)
        if status in OK:
            detections.extend((peaks + start).tolist())
            backsearch.extend(start + int(x) for x in local_backsearch)
            decisions.extend({**d, "sample_global": start + int(d["sample_local"]), "span_start": start,
                              "span_end": end, "span_index": len(statuses) - 1,
                              "decision_sequence": sequence}
                             for sequence, d in enumerate(local_decisions) if "sample_local" in d)
    overall = ("success_zero_detections" if not detections else "success") if all(s in OK for s in statuses) else "unavailable"
    return {"algorithm_identity": algorithm_identity if spans else
            ("frozen_current_production_detector" if algo == "current" else
             "xqrs_initial_state_ablation" if algo == "c03" else "wfdb_xqrs_4_3_1_default"),
            "status": overall, "span_statuses": statuses, "initialization": initialization,
            "runtime_seconds": sum(runtimes), "errors": [e for e in errors if e],
            "detections": sorted(int(x) for x in detections), "backsearch": sorted(backsearch),
            "decisions": decisions, "initial_states": initial_states, "final_states": final_states}


def scored(algorithm: dict, refs: np.ndarray, symbols: np.ndarray, fs: float,
           spans: list[tuple[int, int]], flutter: list[tuple[int, int]]) -> dict:
    if algorithm["status"] == "unavailable":
        return {"metric_status": "unavailable", "metrics": None, "matches": {}, "fp_samples": [],
                "eligible_reference_indices": [], "symbol": {}, "timing_offsets_ms": []}
    detections = np.asarray(algorithm["detections"], dtype=int)
    metrics, matches, fp_indices, eligible = score(refs, detections, fs, spans, flutter)
    symbol = {}
    for s in sorted(BEAT_SYMBOLS):
        indices = [i for i in eligible if symbols[i] == s]
        symbol[s] = {"support": len(indices), "matched": sum(i in matches for i in indices)}
    return {"metric_status": "scored", "metrics": metrics,
            "matches": {str(i): int(x) for i, x in matches.items()},
            "fp_samples": [int(detections[i]) for i in fp_indices],
            "eligible_reference_indices": sorted(eligible), "symbol": symbol,
            "timing_offsets_ms": [float(x) * 1000 / fs for x in matches.values()]}


def changed_decisions(c03: dict, faithful: dict, c_score: dict, f_score: dict,
                      refs: np.ndarray, fs: float, identity: dict) -> list[dict]:
    c_events = [d for d in c03["decisions"] if "accepted" in d]
    f_events = [d for d in faithful["decisions"] if "accepted" in d]
    def grouped(events: list[dict]) -> dict:
        result = defaultdict(list)
        for d in events:
            result[(d["span_index"], d["sample_global"])].append(d)
        return result
    ce, fe = grouped(c_events), grouped(f_events)
    direct = []
    for key in set(ce) & set(fe):
        for c, f in zip(ce[key], fe[key]):
            if (c.get("initial_state_ablation") and c.get("accepted") and
                    not f.get("accepted") and f.get("decision") == "refractory_rejection" and
                    c["energy"] > c["threshold"]):
                direct.append(key)
    anchors = sorted(direct)
    anchor_orders = {key: min(d["decision_sequence"] for d in ce[key]
                              if d.get("initial_state_ablation") and d.get("accepted"))
                     for key in anchors}
    c_only = set(c03["detections"]) - set(faithful["detections"])
    f_only = set(faithful["detections"]) - set(c03["detections"])
    c_match_samples = {int(refs[int(i)] + offset) for i, offset in c_score["matches"].items()}
    f_match_samples = {int(refs[int(i)] + offset) for i, offset in f_score["matches"].items()}
    c_fp_samples = set(c_score["fp_samples"])
    f_fp_samples = set(f_score["fp_samples"])
    rows = []
    keys = sorted(k for k in set(ce) | set(fe) if
                  [(d.get("decision"), d.get("accepted")) for d in ce.get(k, [])] !=
                  [(d.get("decision"), d.get("accepted")) for d in fe.get(k, [])])
    for span_index, sample in keys:
        c = ce.get((span_index, sample), [])
        f = fe.get((span_index, sample), [])
        sample_events = c + f
        nearest_index = int(np.argmin(np.abs(refs - sample))) if len(refs) else None
        nearest = int(refs[nearest_index]) if nearest_index is not None else None
        c_reference_matched = nearest_index is not None and str(nearest_index) in c_score["matches"]
        f_reference_matched = nearest_index is not None and str(nearest_index) in f_score["matches"]
        relevant_anchors = [a for a in anchors if a[0] == span_index]
        anchor = min(relevant_anchors, key=anchor_orders.get) if relevant_anchors else None
        direct_here = (span_index, sample) in direct
        change_order = min(d["decision_sequence"] for d in sample_events)
        lineage = ("direct_first_qrs_correction" if direct_here else
                   "downstream_state_propagation" if anchor and change_order >= anchor_orders[anchor] else
                   "unexplained")
        rows.append({**identity, "span_index": span_index, "candidate_sample": sample,
                     "candidate_time_seconds": sample / fs, "nearest_reference_sample": nearest,
                     "reference_distance_ms": None if nearest is None else (sample - nearest) * 1000 / fs,
                     "within_150ms_reference": nearest is not None and abs(sample - nearest) <= TOLERANCE_SECONDS * fs,
                     "nearest_reference_c03_matched": c_reference_matched,
                     "nearest_reference_faithful_matched": f_reference_matched,
                     "nearest_reference_eligible": nearest_index in c_score["eligible_reference_indices"] if nearest_index is not None else False,
                     "nearest_reference_consequence": (
                         "faithful_FN_to_C03_TP" if c_reference_matched and not f_reference_matched else
                         "C03_FN_from_faithful_TP" if f_reference_matched and not c_reference_matched else
                         "both_matched" if c_reference_matched and f_reference_matched else "both_unmatched"),
                     "prior_accepted_same_span_qrs": any(x < sample and x >= sample_events[0]["span_start"] for x in c03["detections"]),
                     "initial_last_qrs_ind": c03["initial_states"][span_index].get("last_qrs_sample"),
                     "faithful_previous_qrs_local": f[0].get("previous_qrs_local") if f else None,
                     "c03_previous_qrs_local": c[0].get("previous_qrs_local") if c else None,
                     "faithful_refractory_ok": None if not f else sample - f[0]["span_start"] - f[0]["previous_qrs_local"] > int(REF_PERIOD_SECONDS * fs),
                     "faithful_threshold_ok": None if not f else f[0]["energy"] > f[0]["threshold"],
                     "c03_threshold_ok": None if not c else c[0]["energy"] > c[0]["threshold"],
                     "faithful_events": f, "c03_events": c,
                     "faithful_output": sample in faithful["detections"], "c03_output": sample in c03["detections"],
                     "c03_only_output": sample in c_only, "faithful_only_output": sample in f_only,
                     "c03_output_consequence": "TP" if sample in c_match_samples else "FP" if sample in c_fp_samples else None,
                     "faithful_output_consequence": "TP" if sample in f_match_samples else "FP" if sample in f_fp_samples else None,
                     "lineage": lineage, "direct_anchor_sample": anchor[1] if anchor else None})
    if (c_only or f_only) and not rows:
        rows.append({**identity, "lineage": "unexplained", "reason": "output difference without decision trace",
                     "c03_only_outputs": sorted(c_only), "faithful_only_outputs": sorted(f_only)})
    return rows


def one_lead(raw: np.ndarray, fs: float, refs: np.ndarray, symbols: np.ndarray,
             flutter: list[tuple[int, int]], identity: dict, units: str) -> dict:
    spans = finite_spans(raw)
    eligible_support = sum(any(a <= x < b for a, b in spans) and
                           not any(a <= x < b for a, b in flutter) for x in refs)
    if units not in {"mV", "µV", "V"}:
        return {"identity": identity, "status": "xqrs_units_unavailable", "units": units,
                "spans": spans, "nonfinite_samples": int((~np.isfinite(raw)).sum()),
                "reference_support": int(eligible_support), "algorithms": {}}
    factor = {"mV": 1.0, "µV": 0.001, "V": 1000.0}[units]
    raw_mv = raw * factor
    runs = {name: run_algorithm(name, raw_mv, fs, spans) for name in ALGOS}
    scores = {name: scored(runs[name], refs, symbols, fs, spans, flutter) for name in ALGOS}
    changes = (changed_decisions(runs["c03"], runs["faithful"], scores["c03"], scores["faithful"], refs, fs, identity)
               if runs["c03"]["status"] in OK and runs["faithful"]["status"] in OK else [])
    for result in runs.values():
        result["decision_count"] = len(result["decisions"])
        result["decisions"] = []  # Changed decisions retain their full trace; no large unchanged trace in the record cache.
    return {"identity": identity, "status": "scored" if all(r["status"] in OK for r in runs.values()) else "partial_unavailable",
            "units": units, "conversion_to_mV": factor, "spans": spans,
            "nonfinite_samples": int((~np.isfinite(raw_mv)).sum()),
            "reference_support": int(eligible_support), "algorithms": runs, "scores": scores,
            "changed_decisions": changes}


def boundary_challenge(raw: np.ndarray, fs: float, refs: np.ndarray, symbols: np.ndarray,
                       flutter: list[tuple[int, int]], selected: int | None,
                       identity: dict, units: str) -> dict:
    if selected is None:
        return {"status": "no_eligible_target", "identity": identity}
    if units not in {"mV", "µV", "V"}:
        return {"status": "xqrs_units_unavailable", "identity": identity, "selected_reference_sample": selected}
    protocol = json.loads((OUT / "phase4-validation-protocol.json").read_text(encoding="utf-8"))
    period = protocol["boundary_challenge"]["ref_period_seconds"]
    start = selected - round(0.5 * period * fs)
    end = selected + math.ceil(10 * fs) + 1
    if start < 0 or end > len(raw):
        return {"status": "predeclared_insufficient_record_context", "identity": identity,
                "selected_reference_sample": selected}
    factor = {"mV": 1.0, "µV": 0.001, "V": 1000.0}[units]
    segment = raw[start:end] * factor
    if not np.isfinite(segment).all():
        return {"status": "nonfinite_boundary_span_unavailable", "identity": identity,
                "selected_reference_sample": selected, "start": start, "end": end}
    local_indices = [i for i, x in enumerate(refs) if start <= x < end]
    local_refs = refs[local_indices] - start
    local_symbols = symbols[local_indices]
    local_flutter = [(max(0, a - start), min(end - start, b - start))
                     for a, b in flutter if a < end and b > start]
    spans = [(0, len(segment))]
    runs = {name: run_algorithm(name, segment, fs, spans) for name in ("faithful", "c03")}
    scores = {name: scored(runs[name], local_refs, local_symbols, fs, spans, local_flutter)
              for name in runs}
    target_index = next((i for i, x in enumerate(local_refs) if x == selected - start), None)
    challenge = {"status": "scored" if all(x["status"] in OK for x in runs.values()) else "unavailable",
                 "identity": identity, "selected_reference_sample": selected, "start": start, "end": end,
                 "ref_period_seconds": period, "reference_support": len(local_refs), "target_local_index": target_index,
                 "algorithms": runs, "scores": scores,
                 "target_matched": {name: target_index is not None and str(target_index) in scores[name]["matches"]
                                    for name in runs}}
    if challenge["status"] == "scored":
        challenge["changed_decisions"] = changed_decisions(runs["c03"], runs["faithful"],
                                                            scores["c03"], scores["faithful"],
                                                            local_refs, fs, identity)
    for result in runs.values():
        result["decision_count"] = len(result["decisions"])
        result["decisions"] = []
    return challenge


def one_record(record: str, metadata: dict) -> str:
    signal = wfdb.rdrecord(str(DATA / record), physical=True)
    ann = wfdb.rdann(str(DATA / record), "atr")
    assert signal.fs == metadata["fs"] and signal.sig_len == metadata["samples"]
    refs, symbols, flutter = references(ann, signal.sig_len)
    excluded = Counter(s for s in ann.symbol if s not in BEAT_SYMBOLS)
    first_allowed = math.ceil(60 * signal.fs)
    last_allowed = signal.sig_len - 1 - math.ceil(10 * signal.fs)
    selected = next((int(x) for x in refs if first_allowed <= x <= last_allowed and
                     not any(a <= x < b for a, b in flutter)), None)
    rows = []
    boundary_rows = []
    for channel in range(signal.n_sig):
        identity = {"patient_id": metadata["patient_id"], "record": record, "channel": channel,
                    "lead": signal.sig_name[channel], "fs": signal.fs,
                    "adc_gain_per_mV": metadata["adc_gain_per_mV"][channel],
                    "digital_baseline": metadata["baseline"][channel]}
        row = one_lead(signal.p_signal[:, channel], signal.fs, refs, symbols, flutter,
                       identity, signal.units[channel])
        rows.append(row)
        boundary_rows.append(boundary_challenge(signal.p_signal[:, channel], signal.fs,
                                                refs, symbols, flutter, selected, identity,
                                                signal.units[channel]))
    output = {"record": record, "patient_id": metadata["patient_id"], "annotation_count": len(ann.sample),
              "included_reference_count": len(refs), "excluded_symbols": dict(excluded),
              "references": refs.tolist(), "symbols": symbols.tolist(), "flutter": flutter,
              "leads": rows, "boundary_selected_reference_sample": selected,
              "boundary": boundary_rows}
    RECORD_OUT.mkdir(exist_ok=True)
    path = RECORD_OUT / f"{record}.json"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(output, stream, separators=(",", ":"), allow_nan=False)
    return record


def expose() -> None:
    path = OUT / "phase4-data-role.json"
    role = json.loads(path.read_text(encoding="utf-8"))
    assert not role["validation_data_now_exposed"]
    role.update({"role": "EXTERNAL VALIDATION — NOW EXPOSED",
                 "exposure_marked_before_first_score_utc": datetime.now(UTC).isoformat(),
                 "validation_data_now_exposed": True})
    path.write_text(json.dumps(role, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    metadata = preflight()
    expose()  # Conservative irreversible transition before first outcome-producing worker.
    RECORD_OUT.mkdir(exist_ok=True)
    try:
        first = one_record(RECORDS[0], metadata[RECORDS[0]])
    except Exception as exc:
        print(f"PHASE 4 INVALIDATED BY IMPLEMENTATION DEFECT {RECORDS[0]}: {type(exc).__name__}: {exc}", flush=True)
        raise
    role_path = OUT / "phase4-data-role.json"
    role = json.loads(role_path.read_text(encoding="utf-8"))
    role["first_record_completed_utc"] = datetime.now(UTC).isoformat()
    role_path.write_text(json.dumps(role, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"SCORED {first}", flush=True)
    with ProcessPoolExecutor(max_workers=6) as executor:
        jobs = {executor.submit(one_record, record, metadata[record]): record for record in RECORDS[1:]}
        for job in as_completed(jobs):
            record = jobs[job]
            try:
                done = job.result()
                print(f"SCORED {done}", flush=True)
            except Exception as exc:
                print(f"PHASE 4 INVALIDATED BY IMPLEMENTATION DEFECT {record}: {type(exc).__name__}: {exc}", flush=True)
                raise


if __name__ == "__main__":
    main()
