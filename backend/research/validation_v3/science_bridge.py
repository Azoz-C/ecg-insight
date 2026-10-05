"""Verbatim frozen scientific helpers extracted without behavior changes."""
import time

import numpy as np

from research.priority2.evaluation import BEAT_SYMBOLS, core, score
from research.priority2r_xqrs_integration.study import run_xqrs

OK = {"success", "success_zero_detections"}
SPAN_MIN = 1
REF_PERIOD_SECONDS = 0.2

def finite_spans(raw: np.ndarray) -> list[tuple[int, int]]:
    good = np.isfinite(raw)
    edges = np.diff(np.r_[False, good, False].astype(int))
    return [(int(a), int(b)) for a, b in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)) if b - a >= SPAN_MIN]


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
