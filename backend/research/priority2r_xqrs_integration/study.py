"""Run the sealed XQRS product-integration experiments on exposed development data."""

from __future__ import annotations

import argparse
import csv
import gc
import gzip
import json
import time
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from research.priority2.evaluation import core, inside, score
from research.priority2r.data import read_known_record
from research.priority2r_architecture import run as architecture_run
from research.priority2r_architecture.detectors import (
    AuditedXQRS,
    Detection,
    _error_status,
    localize_extrema,
)
from research.priority2r_phase3.common import ROOT, digest, read, save

DOCS = ROOT / "docs/priority2r/xqrs-integration"
OUT = ROOT / "backend/research/results/priority2r/xqrs-integration"
P2 = ROOT / "docs/priority2"
C2 = ROOT / "docs/priority2r/cycle2"
ARCH = ROOT / "docs/priority2r/architecture-cycle"
EXPERIMENTS = ("XQRS-431-default-learn-false-diagnostic",)
OK = {"success", "success_zero_detections"}


def write_csv(path: Path, rows: list[dict], *, append: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        if not path.exists():
            path.write_text("status\n", encoding="utf-8", newline="\n")
        return
    exists = path.exists()
    mode = "a" if append else "x"
    if not append and exists:
        raise FileExistsError(path)
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open(mode, encoding="utf-8", newline="", errors="strict") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        if not append or not exists:
            writer.writeheader()
        writer.writerows(rows)


FIDUCIAL_FIELDS=("variant","database","record","channel","lead","span_id","span_start_original","span_end_original","qrs_fiducial_sample","qrs_fiducial_time_seconds","localized_extremum_sample","localized_extremum_time_seconds","localization_delta_samples","localization_status","event_identity_coordinate","timing_coordinate","rr_hr_coordinate","amplitude_anchor_coordinate","anatomical_r_landmark_validated")


def append_fiducial_rows(path, rows):
    if not rows:
        return
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    existed=path.exists()
    with gzip.open(path,"at",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=FIDUCIAL_FIELDS,extrasaction="ignore")
        if not existed: writer.writeheader()
        writer.writerows(rows)


def _fiducial_rows(native, localized, localization_status, *, variant, database, record, channel, lead, span_id, start, end, fs):
    native=np.asarray(native,dtype=np.int64); localized=np.asarray(localized,dtype=np.int64)
    paired=len(native)==len(localized) and localization_status.startswith("success")
    return [{
        "variant":variant,"database":database,"record":record,"channel":channel,"lead":lead,"span_id":span_id,
        "span_start_original":start,"span_end_original":end,
        "qrs_fiducial_sample":int(start+sample),"qrs_fiducial_time_seconds":float((start+sample)/fs),
        "localized_extremum_sample":int(start+localized[i]) if paired else None,
        "localized_extremum_time_seconds":float((start+localized[i])/fs) if paired else None,
        "localization_delta_samples":int(localized[i]-sample) if paired else None,
        "localization_status":localization_status,
        "event_identity_coordinate":"qrs_fiducial_sample","timing_coordinate":"qrs_fiducial_sample","rr_hr_coordinate":"qrs_fiducial_sample",
        "amplitude_anchor_coordinate":"localized_extremum_sample_optional_descriptive","anatomical_r_landmark_validated":False,
    } for i,sample in enumerate(native)]


def check_seal():
    seal = read(DOCS / "xqrs-integration-plan-seal.json")
    assert seal["status"] == "passed" and seal["sealed_before_new_outcome_comparisons"]
    for file_key, path in (
        ("start_freeze_sha256", DOCS / "start/xqrs-integration-start-freeze.json"),
        ("source_audit_sha256", DOCS / "xqrs-source-audit.json"),
        ("unit_contract_sha256", DOCS / "xqrs-unit-contract.json"),
        ("experiment_plan_sha256", DOCS / "xqrs-integration-experiment-plan.json"),
    ):
        assert digest(path) == seal[file_key], f"Sealed document changed: {path}"
    plan = read(DOCS / "xqrs-integration-experiment-plan.json")
    assert plan["status"] == "sealed_before_new_outcome_comparisons"
    assert digest(ROOT / "backend/research/priority2/evaluation.py") == plan["evaluator"]["sha256"]
    assert digest(ROOT / "backend/.venv/Lib/site-packages/wfdb/processing/qrs.py") == read(
        DOCS / "xqrs-source-audit.json"
    )["sha256"]
    return plan


class IntegrationXQRS(AuditedXQRS):
    """Installed XQRS with outcome-blind tracing and only predeclared ablations."""

    def __init__(self, sig, fs, *, initial_state_ablation=False, **kwargs):
        self.initial_state_ablation = initial_state_ablation
        super().__init__(sig, fs, **kwargs)

    def _is_qrs(self, peak_num, backsearch=False):
        if not self.initial_state_ablation or self.last_qrs_peak_num is not None:
            return super()._is_qrs(peak_num, backsearch=backsearch)
        sample = int(self.peak_inds_i[peak_num])
        previous = int(self.last_qrs_ind)
        energy = float(self.sig_i[sample])
        threshold = float(self.qrs_thr / 2 if backsearch else self.qrs_thr)
        # The sole semantic ablation: before a first accepted QRS in this span,
        # there is no prior online QRS to which the refractory test can apply.
        refractory_ok = True
        threshold_ok = energy > threshold
        accepted = threshold_ok
        reason = "accepted" if accepted else "adaptive_threshold_rejection"
        self._attempt_counts[reason] = self._attempt_counts.get(reason, 0) + 1
        self._record_decision(
            {
                "sample_local": sample,
                "backsearch": bool(backsearch),
                "energy": energy,
                "threshold": threshold,
                "previous_qrs_local": previous,
                "rr_recent_samples": float(self.rr_recent),
                "decision": reason,
                "accepted": accepted,
                "initial_state_ablation": True,
                "refractory_ok": refractory_ok,
            }
        )
        return accepted


def _calibrate(values, units, adc_mv_per_count=None, adc_offset=0.0):
    values = np.asarray(values, dtype=float)
    if units == "mV":
        return values
    if units == "µV":
        return values * 0.001
    if units == "V":
        return values * 1000.0
    if units == "ADC counts" and adc_mv_per_count is not None:
        return (values - float(adc_offset)) * float(adc_mv_per_count)
    raise ValueError(f"xqrs_units_unknown_or_uncalibrated:{units}")


def run_xqrs(
    raw,
    fs,
    *,
    units="mV",
    adc_mv_per_count=None,
    adc_offset=0.0,
    learn=True,
    initial_state_ablation=False,
    decision_sink=None,
    capture_decisions=True,
    decision_samples=(),
    decision_radius=0,
):
    """Run a fresh default-configuration XQRS instance on one observed span."""
    name = "xqrs_initial_state_ablation" if initial_state_ablation else (
        "wfdb_xqrs_4_3_1_default" if learn else "wfdb_xqrs_4_3_1_default_learn_false_diagnostic"
    )
    result = Detection(architecture=name, status="not_run")
    try:
        values = _calibrate(raw, units, adc_mv_per_count, adc_offset)
    except ValueError as exc:
        result.status = "missing_required_metadata"
        result.error_type = "MissingPhysicalCalibration"
        result.error_message = str(exc)
        return result
    if values.ndim != 1 or not np.isfinite(values).all():
        result.status, result.error_type = "algorithm_exception", "InvalidObservedSpan"
        result.error_message = "XQRS input must be one finite one-dimensional observed span."
        return result
    if fs <= 40:
        result.status, result.error_type = "unsupported_sampling_rate", "UnsupportedSamplingRate"
        result.error_message = "The pinned default 5–20 Hz bandpass requires fs greater than 40 Hz."
        return result
    if len(values) == 0:
        result.status, result.error_type = "insufficient_numerical_context", "InsufficientNumericalContext"
        result.error_message = "An empty observed span cannot be passed to the pinned XQRS numerical stages."
        return result
    if np.ptp(values) == 0:
        result.status = "success_zero_detections"
        result.initialization = "not_attempted_flat_signal"
        return result
    start = time.perf_counter()
    learn_invoked = False
    try:
        detector = IntegrationXQRS(
            values,
            fs,
            initial_state_ablation=initial_state_ablation,
            decision_sink=decision_sink,
            capture_decisions=capture_decisions,
            decision_samples=decision_samples,
            decision_radius=decision_radius,
        )
        learn_invoked = bool(learn)
        detector.detect(learn=learn, verbose=False)
        result.runtime_seconds = time.perf_counter() - start
        result.fiducials = np.asarray(detector.qrs_inds, dtype=np.int64)
        result.status = "success" if len(result.fiducials) else "success_zero_detections"
        result.initialization = (
            "default_initialization_learn_false"
            if not learn
            else "learned"
            if getattr(detector, "learned_init_params", False)
            else "default_fallback"
        )
        result.learning_samples = list(detector._calibration_locals)
        result.init_context_samples = result.learning_samples[-1] + 1 if len(result.learning_samples) >= 8 else None
        result.local_maxima = int(getattr(detector, "n_peaks_i", 0))
        result.decisions = detector._threshold_trace + detector._focused_aggregator.events()
        result.backsearch_fiducials = [int(x) for x in detector.backsearch_qrs_inds]
        result.initial_state = detector._init_snapshots[0] if detector._init_snapshots else {}
        result.final_state = {
            "learn_requested": bool(learn),
            "learning_attempted": learn_invoked,
            "qrs_amp": float(detector.qrs_amp_recent),
            "noise_amp": float(detector.noise_amp_recent),
            "threshold": float(detector.qrs_thr),
            "rr_recent_samples": float(detector.rr_recent),
            "decision_counts": detector._attempt_counts,
            "first_accepted_qrs_local": int(detector.qrs_inds[0]) if len(detector.qrs_inds) else None,
            "initial_last_qrs_sample": result.initial_state.get("last_qrs_sample"),
            "initial_last_qrs_peak_num": None,
        }
    except Exception as exc:  # noqa: BLE001 -- structured research status is required for every span
        result.runtime_seconds = time.perf_counter() - start
        result.status = _error_status(exc)
        result.error_type, result.error_message = type(exc).__name__, str(exc)
        result.final_state = {
            "learn_requested": bool(learn),
            "learning_attempted": learn_invoked,
        }
    return result


def row_for_span(span_id, result, *, variant, record=None, channel=None, fs=None, start=0, end=None, context=None):
    state = result.initial_state or {}
    decisions = [x for x in result.decisions if x.get("event_type") == "peak_decision_summary" or "decision" in x]
    first_rejected = next((x for x in decisions if not x.get("accepted_any", x.get("accepted", False))), None)
    return {
        "span_id": span_id,
        "variant": variant,
        "record": record,
        "channel": channel,
        "fs": fs,
        "span_start": start,
        "span_end": end,
        "span_samples": None if end is None else end - start,
        "detector_status": result.status,
        "learn_requested": bool(result.final_state.get("learn_requested", variant != "XQRS-431-default-learn-false-diagnostic")),
        "learn_attempted": bool(result.final_state.get("learning_attempted", False)),
        "learn_succeeded": result.initialization == "learned",
        "calibration_beats_located": len(result.learning_samples),
        "learned_or_default_initialization": result.initialization,
        "initial_threshold": state.get("threshold"),
        "initial_rr_samples": state.get("rr_recent_samples"),
        "initial_qrs_amplitude": state.get("qrs_amp"),
        "initial_noise_amplitude": state.get("noise_amp"),
        "initial_last_qrs_ind": state.get("last_qrs_sample"),
        "first_accepted_qrs_local": result.final_state.get("first_accepted_qrs_local"),
        "first_accepted_qrs_distance_from_span_start": result.final_state.get("first_accepted_qrs_local"),
        "first_accepted_qrs_original": (start + result.final_state["first_accepted_qrs_local"])
        if result.final_state.get("first_accepted_qrs_local") is not None
        else None,
        "first_candidate_rejection": json.dumps(first_rejected, sort_keys=True) if first_rejected else None,
        "candidate_rejection_preview": json.dumps([x for x in decisions if x.get("decision_counts_by_reason", x.get("decision")) and "refractory_rejection" in str(x.get("decision_counts_by_reason", x.get("decision")))][:5], sort_keys=True),
        "detection_count": len(result.fiducials) if result.status in OK else None,
        "backsearch_count": len(result.backsearch_fiducials),
        "runtime_seconds": result.runtime_seconds,
        "error_type": result.error_type,
        "error_message": result.error_message,
        **(context or {}),
    }


def _record(record, cache):
    key = ("mitdb", str(record))
    if key not in cache:
        while len(cache) >= 2:
            cache.pop(next(iter(cache)))
        cache[key] = read_known_record(*key)
    else:
        cache[key] = cache.pop(key)
    return cache[key]


def _spans(n, gaps):
    cursor, spans = 0, []
    for a, b in sorted((int(x), int(y)) for x, y in gaps):
        if not 0 <= cursor <= a < b <= n:
            raise ValueError("Invalid frozen gap geometry")
        if a > cursor:
            spans.append((cursor, a))
        cursor = b
    if cursor < n:
        spans.append((cursor, n))
    return spans


def trace_boundary():
    """Capture exact installed XQRS decisions around every prior refractory miss."""
    check_seal()
    cases = {x["case_id"]: x for x in read(P2 / "gap-manifest.json")}
    with (ARCH / "architecture-boundary-results.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    base = [r for r in rows if r["architecture"] == "wfdb_xqrs_4_3_1_default" and r["mode"] == "native_qrs_fiducial"]
    misses = [r for r in base if r["failure_reason"] == "refractory_rejection"]
    assert len(base) == 200 and len(misses) == 81
    cache, out, init_rows = {}, [], []
    for index, miss in enumerate(misses, 1):
        case = cases[miss["case_id"]]
        recording, refs, _symbols, flutter = _record(case["record"], cache)
        channel, fs = int(case["channel"]), float(case["fs"])
        raw = np.asarray(recording.p_signal[:, channel], dtype=float)
        sample = int(miss["sample"])
        spans = _spans(len(raw), case["gaps"])
        start, end = next((a, b) for a, b in spans if a <= sample < b)
        sink = []
        radius = round(0.150 * fs)
        result = run_xqrs(
            raw[start:end], fs, units=recording.units[channel], learn=True,
            capture_decisions=False,
            decision_sink=lambda event, sink=sink, target=sample-start, radius=radius: sink.append(dict(event))
            if event.get("sample_local") is not None and abs(int(event["sample_local"])-target) <= radius else None,
        )
        accepted = sorted(int(x) for x in result.fiducials if int(x) < sample - start)
        local_decisions = [e for e in sink if e.get("decision") == "refractory_rejection"]
        event = min(local_decisions, key=lambda e: abs(int(e["sample_local"])-(sample-start))) if local_decisions else None
        prior = int(event["previous_qrs_local"]) if event else result.initial_state.get("last_qrs_sample")
        prior_is_accepted = prior in accepted
        if event and prior_is_accepted:
            category = "A_real_previously_accepted_same_span_qrs"
        elif event and not accepted:
            category = "B_initial_state_before_any_accepted_same_span_qrs"
        elif event:
            category = "C_previous_state_not_in_accepted_history_requires_trace_review"
        else:
            category = "trace_mismatch_no_refractory_decision_near_reference"
        ref_idx = int(miss["reference_index"])
        earlier_refs = [int(refs[i]) for i in range(len(refs)) if int(refs[i]) < sample and start <= int(refs[i]) < end and not inside(np.asarray([refs[i]]), flutter)[0]]
        out.append({
            "case_id": miss["case_id"], "record": miss["record"], "channel": miss["channel"],
            "reference_index": ref_idx, "reference_sample_original": sample,
            "span_start_original": start, "span_end_original": end,
            "reference_sample_local": sample-start,
            "distance_from_span_start_samples": sample-start,
            "learned_init_params": result.initialization == "learned",
            "calibration_beats_located": len(result.learning_samples),
            "calibration_qrs_local": json.dumps(result.learning_samples),
            "initial_last_qrs_ind": result.initial_state.get("last_qrs_sample"),
            "current_last_qrs_ind_at_rejection": event.get("previous_qrs_local") if event else None,
            "candidate_mwi_peak_local": event.get("sample_local") if event else None,
            "candidate_mwi_peak_original": start + int(event["sample_local"]) if event else None,
            "candidate_distance_from_span_start": event.get("sample_local") if event else None,
            "candidate_to_previous_qrs_samples": int(event["sample_local"])-int(event["previous_qrs_local"]) if event else None,
            "refractory_samples": round(0.2*fs),
            "initial_rr_samples": result.initial_state.get("rr_recent_samples"),
            "initial_threshold": result.initial_state.get("threshold"),
            "mwi_energy": event.get("energy") if event else None,
            "threshold": event.get("threshold") if event else None,
            "rr_recent_samples_at_rejection": event.get("rr_recent_samples") if event else None,
            "exact_boolean_rejection": f"candidate({event.get('sample_local')}) - last_qrs_ind({event.get('previous_qrs_local')}) <= ref_period({round(0.2*fs)})" if event else None,
            "accepted_qrs_before_rejection": json.dumps(accepted),
            "earlier_eligible_same_span_references": json.dumps(earlier_refs),
            "accepted_same_span_qrs_before_reference": bool(accepted),
            "mechanism_category": category,
            "status": result.status,
        })
        init_rows.append({**row_for_span(f"{miss['case_id']}:{start}-{end}", result, variant="XQRS-431-default-learn-true", record=miss["record"], channel=channel, fs=fs, start=start, end=end), "boundary_case_id": miss["case_id"], "reference_sample": sample})
        if index % 16 == 0:
            print(f"boundary trace {index}/81", flush=True)
    write_csv(OUT / "xqrs-boundary-refractory-analysis.csv", out)
    write_csv(OUT / "xqrs-initialization-audit.csv", init_rows)
    counts = Counter(x["mechanism_category"] for x in out)
    summary = {"status":"passed" if len(out)==81 else "incomplete","cases":len(out),"mechanism_counts":dict(counts),"initialization_counts":dict(Counter("learned" if x["learned_init_params"] else "default_fallback" for x in out)),"ablation_authorized":counts["B_initial_state_before_any_accepted_same_span_qrs"]>0 and not any(x["mechanism_category"].startswith("C_") or x["mechanism_category"].startswith("trace_mismatch") for x in out),"ablation_rule":"Any initial-state ablation must still be checked case-by-case against same-span accepted QRS history and the no-prior-online-QRS semantic."}
    save(OUT / "xqrs-boundary-refractory-summary.json", summary)
    print(json.dumps(summary, indent=2))


def _read_csv(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(Path(path), "rt", encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _expected_nstdb_rows(inventory, intervals):
    """Count channel-by-frozen-interval rows, excluding other architectures."""
    return sum(
        sum(str(interval["record"]) == str(item["record"]) for interval in intervals)
        for item in inventory
    )


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def _metric_values(refs, detections, fs, spans, flutter, status):
    raw, matches, fp, eligible = score(refs, detections, fs, spans, flutter)
    if status in OK:
        return raw, matches, fp, eligible, "scored"
    return {k: None for k in raw}, {}, [], eligible, f"unavailable:{status}"


class FocusedDecisionLog:
    """Bound trace memory while retaining all accepted outputs and target lineage."""

    def __init__(self, focus_samples=(), radius=0, initial_rejection_limit=32):
        self.targets=sorted(int(x) for x in focus_samples)
        self.radius=int(radius)
        self.initial_rejection_limit=int(initial_rejection_limit)
        self.first_rejections=0
        self.decision_count=0
        self.focused_rejections={}
        self.events=[]

    def __call__(self,event):
        if "decision" not in event or "sample_local" not in event:
            return
        ordinal=self.decision_count
        self.decision_count+=1
        sample=int(event["sample_local"])
        focused=False
        if self.targets:
            pos=bisect_left(self.targets,sample-self.radius)
            focused=pos<len(self.targets) and self.targets[pos]<=sample+self.radius
        accepted=bool(event.get("accepted"))
        if accepted:
            self.events.append({**event,"decision_ordinal":ordinal})
        elif focused:
            key=(sample,bool(event.get("backsearch")),str(event["decision"]))
            summary=self.focused_rejections.get(key)
            threshold=float(event["threshold"])
            energy=float(event["energy"])
            if summary is None:
                summary={
                    **event,
                    "decision_ordinal":ordinal,
                    "repeated_attempt_count":1,
                    "first_threshold":threshold,
                    "last_threshold":threshold,
                    "minimum_threshold":threshold,
                    "maximum_threshold":threshold,
                    "first_energy":energy,
                    "last_energy":energy,
                    "first_rr_recent_samples":event.get("rr_recent_samples"),
                    "last_rr_recent_samples":event.get("rr_recent_samples"),
                    "first_previous_qrs_local":event.get("previous_qrs_local"),
                    "last_previous_qrs_local":event.get("previous_qrs_local"),
                }
                self.focused_rejections[key]=summary
                self.events.append(summary)
            else:
                summary["repeated_attempt_count"]+=1
                summary["last_threshold"]=threshold
                summary["minimum_threshold"]=min(summary["minimum_threshold"],threshold)
                summary["maximum_threshold"]=max(summary["maximum_threshold"],threshold)
                summary["last_energy"]=energy
                summary["last_rr_recent_samples"]=event.get("rr_recent_samples")
                summary["last_previous_qrs_local"]=event.get("previous_qrs_local")
        elif self.first_rejections<self.initial_rejection_limit:
            self.events.append({**event,"decision_ordinal":ordinal})
        if not accepted:
            self.first_rejections+=1


def run_variant_span(raw,fs,*,units,learn,initial_state_ablation=False,focus_samples=()):
    """Capture accepted lineage and focused diagnostics without feeding labels to inference."""
    trace=FocusedDecisionLog(focus_samples,round(0.150*fs))
    result=run_xqrs(raw,fs,units=units,learn=learn,initial_state_ablation=initial_state_ablation,decision_sink=trace,capture_decisions=False)
    result.decisions=trace.events
    return result


def _beats_summary(signal, peaks, fs, *, include_native_rr):
    peaks = np.asarray(peaks, dtype=np.int64)
    values = np.asarray(signal, dtype=float)
    before, after = round(0.25 * fs), round(0.45 * fs)
    windows=[]; complete=[]
    for i, peak in enumerate(peaks):
        if peak-before>=0 and peak+after<len(values):
            windows.append(values[peak-before:peak+after+1]); complete.append(i)
    template=np.mean(windows,axis=0) if windows else np.array([],dtype=float)
    similarity=[]
    if len(windows)>=3 and np.std(template)>1e-10:
        for window in windows:
            if np.std(window)>1e-10:
                similarity.append(float(np.clip(np.corrcoef(window,template)[0,1],-1,1)))
    amplitude = values[peaks] if len(peaks) else np.array([], dtype=float)
    rr = np.diff(peaks) * (1000.0 / fs) if include_native_rr else np.array([],dtype=float)
    hr_rr = rr[(rr >= 250.0) & (rr <= 2500.0)]
    return {
        "detections": len(peaks),
        "complete_beats": len(windows),
        "template_available": bool(template.size),
        "morphology_similarity_values": similarity,
        "morphology_similarity_available": bool(similarity),
        "mean_morphology_similarity": float(np.mean(similarity)) if similarity else None,
        "amplitude_values": amplitude,
        "mean_anchor_amplitude": float(np.mean(amplitude)) if len(amplitude) else None,
        "anchor_amplitude_sd": float(np.std(amplitude, ddof=1)) if len(amplitude) > 1 else None,
        "complete_window_boundary_loss": len(peaks) - len(windows),
        "rr_count": len(rr),
        "median_rr_ms": float(np.median(rr)) if len(rr) else None,
        "hr_eligible_rr_count": len(hr_rr),
        "mean_hr_bpm": float(np.mean(60000.0 / hr_rr)) if len(hr_rr) else None,
    }


def _measurement_rows(span_id, raw, fs, result, *, variant, record, channel, start, end):
    native = result.fiducials if result.status in OK else np.array([], dtype=np.int64)
    native_metrics = None
    localized = np.array([], dtype=np.int64)
    if result.status in OK:
        localized, loc_status = localize_extrema(raw, fs, native)
    else:
        loc_status = f"not_attempted_due_to_native_status:{result.status}"
    filtered, filter_status = None, "success"
    current_metrics_status = "not_attempted_due_to_filter_context"
    try:
        stages, _ = filter_signal(np.asarray(raw, dtype=float), fs, ProcessingConfig())
        filtered = np.asarray(stages["filtered"], dtype=float)
    except ValueError as exc:
        if "padlen" not in str(exc).lower() and "length" not in str(exc).lower():
            raise
        filter_status = "insufficient_numerical_context"
    if filtered is not None:
        native_metrics = _beats_summary(filtered, native, fs, include_native_rr=True)
        localized_metrics = _beats_summary(filtered, localized, fs, include_native_rr=False) if loc_status.startswith("success") else None
        current_metrics = None
        current_metrics_status = "success"
        try:
            _, current_peaks, _ = core(np.asarray(raw, dtype=float), fs)
            current_metrics = _beats_summary(filtered, current_peaks, fs, include_native_rr=True)
        except ValueError as exc:
            message = str(exc).lower()
            if not any(token in message for token in ("padlen", "length", "at least 3 seconds")):
                raise
            current_metrics_status = "unavailable_insufficient_numerical_context"
        alignment = (localized - native).astype(int) if len(localized) == len(native) else np.array([], dtype=int)
        loc_status_out = loc_status
    else:
        localized_metrics, current_metrics, alignment = None, None, np.array([], dtype=int)
        loc_status_out = f"unavailable_due_to_filter:{filter_status}"
    row = {
        "span_id": span_id,
        "variant": variant,
        "record": record,
        "channel": channel,
        "span_start": start,
        "span_end": end,
        "sampling_rate_hz": fs,
        "native_detection_status": result.status,
        "native_detection_count": len(native),
        "frozen_current_comparison_status": current_metrics_status,
        "localization_status": loc_status_out,
        "localized_extremum_count": len(localized),
        "filter_status": filter_status,
        "native_coordinate_semantics": "qrs_fiducial_sample: event identity, event timing, RR and HR; not validated anatomical R landmark",
        "localized_coordinate_semantics": "localized_extremum_sample: optional descriptive local-amplitude anchor and alternate fixed-window center only",
        "amplitude_semantics": "localized_extremum_amplitude is descriptive; anatomical R amplitude is unvalidated",
        "native_to_localized_offset_samples_p50": float(np.percentile(alignment, 50)) if len(alignment) else None,
        "native_to_localized_absolute_offset_samples_p95": float(np.percentile(np.abs(alignment), 95)) if len(alignment) else None,
        "native_summary": _json({k: v for k, v in (native_metrics or {}).items() if k not in {"amplitude_values", "morphology_similarity_values"}}),
        "localized_summary": _json({k: v for k, v in (localized_metrics or {}).items() if k not in {"amplitude_values", "morphology_similarity_values"}}) if localized_metrics else None,
        "frozen_current_summary": _json({k: v for k, v in (current_metrics or {}).items() if k not in {"amplitude_values", "morphology_similarity_values"}}) if current_metrics else None,
        "native_detection_retained_on_localization_failure": bool(result.status in OK and not loc_status.startswith("success")),
        "native_detection_measurement_status": "complete" if result.status in OK else "unavailable",
        "native_detection_unavailable_reason": None if result.status in OK else result.status,
        "localization_measurement_status": "complete" if loc_status.startswith("success") else "unavailable",
        "localization_unavailable_reason": None if loc_status.startswith("success") else loc_status,
        "rr_gap_rule": "RR and HR derived only from consecutive native fiducials within this single observed span",
        "beat_window_before_ms": 250,
        "beat_window_after_ms": 450,
        "clinical_or_anatomical_claim": False,
    }
    if native_metrics and localized_metrics:
        row["native_complete_beats"] = native_metrics["complete_beats"]
        row["localized_complete_beats"] = localized_metrics["complete_beats"]
        row["native_template_available"] = native_metrics["template_available"]
        row["localized_template_available"] = localized_metrics["template_available"]
        row["native_morphology_similarity_available"] = native_metrics["morphology_similarity_available"]
        row["localized_morphology_similarity_available"] = localized_metrics["morphology_similarity_available"]
        row["native_mean_morphology_similarity"] = native_metrics["mean_morphology_similarity"]
        row["localized_mean_morphology_similarity"] = localized_metrics["mean_morphology_similarity"]
        row["native_rr_count"] = native_metrics["rr_count"]
        row["native_median_rr_ms"] = native_metrics["median_rr_ms"]
    if native_metrics:
        if native_metrics["complete_beats"] == native_metrics["detections"] and native_metrics["morphology_similarity_available"]:
            morphology_status = "complete"
        elif native_metrics["complete_beats"] > 0 or native_metrics["morphology_similarity_available"]:
            morphology_status = "partial"
        else:
            morphology_status = "unavailable"
        row["morphology_measurement_status"] = morphology_status
        row["morphology_unavailable_reason"] = None if morphology_status == "complete" else "morphology_context_unavailable"
    else:
        row["morphology_measurement_status"] = "unavailable"
        row["morphology_unavailable_reason"] = f"xqrs_{filter_status}"
    if localized_metrics:
        if localized_metrics["complete_beats"] == localized_metrics["detections"] and localized_metrics["morphology_similarity_available"]:
            row["localized_morphology_measurement_status"] = "complete"
        elif localized_metrics["complete_beats"] or localized_metrics["morphology_similarity_available"]:
            row["localized_morphology_measurement_status"] = "partial"
        else:
            row["localized_morphology_measurement_status"] = "unavailable"
    else:
        row["localized_morphology_measurement_status"] = "unavailable"
        row["localized_morphology_unavailable_reason"] = loc_status_out
    if native_metrics and current_metrics:
        row["native_complete_beats_delta_vs_current"] = native_metrics["complete_beats"] - current_metrics["complete_beats"]
        row["native_morphology_similarity_delta_vs_current"] = (
            native_metrics["mean_morphology_similarity"] - current_metrics["mean_morphology_similarity"]
            if native_metrics["mean_morphology_similarity"] is not None and current_metrics["mean_morphology_similarity"] is not None
            else None
        )
        row["native_mean_amplitude_delta_vs_current"] = (
            native_metrics["mean_anchor_amplitude"] - current_metrics["mean_anchor_amplitude"]
            if native_metrics["mean_anchor_amplitude"] is not None and current_metrics["mean_anchor_amplitude"] is not None
            else None
        )
        row["localized_mean_amplitude_delta_vs_current"] = (
            localized_metrics["mean_anchor_amplitude"] - current_metrics["mean_anchor_amplitude"]
            if localized_metrics and localized_metrics["mean_anchor_amplitude"] is not None and current_metrics["mean_anchor_amplitude"] is not None
            else None
        )
    return row, localized


def _fp_rows(result, detections, fp_indices, refs, eligible, fs, *, variant, span_id, record, channel, start, end, lead=None, gap_case=None, context_length=None, nstdb=None):
    outputs = np.asarray(detections, dtype=np.int64)
    eligible_samples = [int(refs[i]) for i in eligible]
    back = {int(x) for x in result.backsearch_fiducials}
    decision_map = defaultdict(list)
    for event in result.decisions:
        if "decision" in event and "sample_local" in event:
            decision_map[int(event["sample_local"])].append(event)
    rows=[]
    for fp_index in fp_indices:
        sample = int(outputs[fp_index])
        local = sample - start
        events = decision_map.get(local, [])
        accepted = next((e for e in events if e.get("accepted")), None)
        if accepted is None:
            accepted = next((e for e in events if e.get("decision") == "accepted"), {})
        previous = accepted.get("previous_qrs_local")
        next_qrs = next((int(x) for x in outputs if int(x) > sample), None)
        nearest = min((abs(sample - r) for r in eligible_samples), default=None)
        energy, threshold = accepted.get("energy"), accepted.get("threshold")
        ratio = float(energy / threshold) if energy is not None and threshold not in (None, 0) else None
        accepted_ordinal=accepted.get("decision_ordinal")
        rows.append({
            "variant":variant,"span_id":span_id,"record":record,"channel":channel,"lead":lead,
            "gap_case_id":gap_case,"context_length_samples":context_length,
            "nstdb_record":(nstdb or {}).get("record"),"nstdb_parent":(nstdb or {}).get("parent_record"),
            "nstdb_snr_db":(nstdb or {}).get("snr_db"),"nstdb_condition":(nstdb or {}).get("condition"),
            "sample_original":sample,"sample_local":local,"seconds":sample/fs,
            "distance_from_span_start_samples":sample-start,"distance_from_span_end_samples":end-1-sample,
            "learned_default_initialization":result.initialization,
            "detection_mechanism":"backsearch" if local in back else "normal_detection",
            "event_qrs_threshold":threshold,"mwi_amplitude":energy,
            "threshold_margin":energy-threshold if energy is not None and threshold is not None else None,
            "threshold_ratio":ratio,"rr_recent_samples":accepted.get("rr_recent_samples"),
            "detector_decision_ordinal":accepted_ordinal,
            "within_first_32_detector_decisions":accepted_ordinal is not None and int(accepted_ordinal)<32,
            "previous_accepted_qrs_original":start+int(previous) if previous is not None else None,
            "next_accepted_qrs_original":next_qrs,
            "nearest_eligible_reference_distance_samples":nearest,
            "decision_rejection_history":_json([e.get("decision") for e in events]),
            "unmatched_detection_has_no_assigned_true_beat_class":True,
        })
    return rows


def _run_one_variant(variant, *, learn, initial_state_ablation=False):
    """Run the sealed complete fixed matrix for one isolated XQRS variant."""
    check_seal()
    if initial_state_ablation:
        assert read(OUT / "xqrs-boundary-refractory-summary.json")["ablation_authorized"] is True
    slug=variant.lower().replace("-","_")
    fiducial_path=OUT/f"{slug}-fiducial-localization-analysis.csv.gz"
    if fiducial_path.exists():
        raise FileExistsError(fiducial_path)
    full_rows=[]; record_rows=[]; symbol_rows=[]; gap_rows=[]; boundary_rows=[]; context_rows=[]
    nstdb_rows=[]; learning_rows=[]; fp_rows=[]; backsearch_rows=[]; measurement_rows=[]; sentinel_rows=[]
    full_matches={}; full_data={}; cache={}
    inventory=[x for x in read(P2/"channel-inventory.json") if x["database"]=="mitdb"]
    assert len(inventory)==96
    frozen_full={(str(r["record"]),int(r["channel"])):r for r in _read_csv(ARCH/"architecture-native-full-results.csv") if r["architecture"]=="frozen_current"}
    prior_xqrs_full={(str(r["record"]),int(r["channel"])):r for r in _read_csv(ARCH/"architecture-native-full-results.csv") if r["architecture"]=="wfdb_xqrs_4_3_1_default" and r["mode"]=="native_qrs_fiducial"}
    frozen_gap={r["case_id"]:r for r in _read_csv(ARCH/"architecture-gap-results.csv") if r["architecture"]=="frozen_current" and r["mode"]=="native_project_output"}
    prior_xqrs_gap={r["case_id"]:r for r in _read_csv(ARCH/"architecture-gap-results.csv") if r["architecture"]=="wfdb_xqrs_4_3_1_default" and r["mode"]=="native_qrs_fiducial"}
    prior_xqrs_context={(str(r["record"]),int(r["channel"]),int(r["sample"]),int(r["span_start"]),int(r["span_end"])):r for r in _read_csv(ARCH/"architecture-context-results.csv") if r["architecture"]=="wfdb_xqrs_4_3_1_default" and r["mode"]=="native_qrs_fiducial"}
    frozen_nstdb={(str(r["record"]),int(r["channel"]),int(r["start"]),int(r["end"])):r for r in _read_csv(ARCH/"architecture-nstdb-results.csv") if r["architecture"]=="frozen_current" and r["mode"]=="native_project_output"}
    prior_xqrs_nstdb={(str(r["record"]),int(r["channel"]),int(r["start"]),int(r["end"])):r for r in _read_csv(ARCH/"architecture-nstdb-results.csv") if r["architecture"]=="wfdb_xqrs_4_3_1_default" and r["mode"]=="native_qrs_fiducial"}
    lead_lookup={(str(r["record"]),int(r["channel"])):r.get("lead") for r in inventory}
    misses=_read_csv(OUT.parent/"cycle2"/"below-threshold-reference-analysis.csv.gz")
    assert len(misses)==8920
    misses_by_key=defaultdict(list)
    for m in misses: misses_by_key[(str(m["record"]),int(m["channel"]))].append(m)

    # Full MIT-BIH matrix and 8,920-miss sentinel.
    for idx,item in enumerate(inventory,1):
        record=str(item["record"]); channel=int(item["channel"]); fs=float(item["fs"])
        recording,refs,symbols,flutter=architecture_run._record(("mitdb",record),cache)
        raw=np.asarray(recording.p_signal[:,channel],dtype=float)
        result=run_variant_span(
            raw,
            fs,
            units=recording.units[channel],
            learn=learn,
            initial_state_ablation=initial_state_ablation,
            focus_samples=[int(m["sample"]) for m in misses_by_key[(record, channel)]],
        )
        spans=[(0,len(raw))]
        values,matches,fp,eligible,metric_status=_metric_values(refs,result.fiducials,fs,spans,flutter,result.status)
        if variant=="XQRS-431-default-learn-true":
            prior=prior_xqrs_full[(record,channel)]
            if metric_status=="scored":
                assert (values["tp"],values["fp"],values["fn"])==tuple(int(prior[k]) for k in ("tp","fp","fn")), f"Faithful XQRS replay drift at {record}/{channel}"
        matches_by_ref=set(matches)
        full_matches[(record,channel)]=matches_by_ref
        full_data[(record,channel)]={"status":result.status,"fiducials":result.fiducials.copy(),"matches":matches_by_ref,"eligible":set(eligible),"metrics":values,"initialization":result.initialization,"backsearch":set(result.backsearch_fiducials)}
        frozen=frozen_full[(record,channel)]
        full_rows.append({**item,"variant":variant,"architecture":"wfdb_xqrs_4_3_1_default","mode":"native_qrs_fiducial","detector_status":result.status,"metric_status":metric_status,"eligible_references":len(eligible),"detections":len(result.fiducials) if result.status in OK else None,"initialization":result.initialization,"calibration_beats_located":len(result.learning_samples),"backsearch_count":len(result.backsearch_fiducials),"runtime_seconds":result.runtime_seconds,**values,"frozen_current_tp":int(frozen["tp"]),"frozen_current_fp":int(frozen["fp"]),"frozen_current_fn":int(frozen["fn"]),"delta_tp_vs_current":values.get("tp")-int(frozen["tp"]) if values.get("tp") is not None else None,"delta_fp_vs_current":values.get("fp")-int(frozen["fp"]) if values.get("fp") is not None else None,"delta_fn_vs_current":values.get("fn")-int(frozen["fn"]) if values.get("fn") is not None else None,"data_role":"exposed development; not clinical validation"})
        learning_rows.append(row_for_span(f"mitdb:{record}:{channel}:full",result,variant=variant,record=record,channel=channel,fs=fs,start=0,end=len(raw)))
        fp_rows.extend(_fp_rows(result,result.fiducials,fp,refs,eligible,fs,variant=variant,span_id=f"mitdb:{record}:{channel}:full",record=record,channel=channel,start=0,end=len(raw),lead=item.get("lead")))
        matched_samples={int(refs[ri])+int(offset) for ri,offset in matches.items()}
        backset={int(x) for x in result.backsearch_fiducials}
        for mechanism in ("normal_detection","backsearch"):
            samples={int(x) for x in result.fiducials if (int(x) in backset)==(mechanism=="backsearch")}
            backsearch_rows.append({"variant":variant,"scope":"full_mitdb_channel","record":record,"channel":channel,"mechanism":mechanism,"detections":len(samples),"matched_outputs":len(samples&matched_samples),"unmatched_outputs":len(samples-matched_samples),"backsearch_or_normal_classification":"based on WFDB backsearch_qrs_inds; unmatched outputs receive no beat class"})
        # Summarize the missed reference sentinel without redefining it.
        recovery=[]
        for m in misses_by_key[(record,channel)]:
            ri=int(m["reference_index"])
            recovery.append({"variant":variant,"record":record,"channel":channel,"reference_index":ri,"sample":int(m["sample"]),"symbol":m["symbol"],"recovered":ri in matches,"reason":"matched" if ri in matches else _miss_mechanism(result,int(m["sample"]),0,fs)})
        sentinel_rows.extend(recovery)
        matched_symbols=defaultdict(lambda:[0,0])
        for ri in eligible:
            sym=str(symbols[ri]); matched_symbols[sym][0]+=1; matched_symbols[sym][1]+=int(ri in matches)
        for sym,(den,num) in sorted(matched_symbols.items()):
            symbol_rows.append({"variant":variant,"record":record,"channel":channel,"symbol":sym,"eligible_references":den,"matched_references":num,"fn":den-num,"sensitivity":num/den if den else None,"false_positive_or_ppv_by_symbol":"not attributable from unmatched detections"})
        local,local_status=localize_extrema(raw,fs,result.fiducials) if result.status in OK else (np.array([],dtype=np.int64),f"not_attempted:{result.status}")
        append_fiducial_rows(fiducial_path,_fiducial_rows(result.fiducials,local,local_status,variant=variant,database="mitdb",record=record,channel=channel,lead=item.get("lead"),span_id=f"mitdb:{record}:{channel}:full",start=0,end=len(raw),fs=fs))
        measurement,_=_measurement_rows(f"mitdb:{record}:{channel}:full",raw,fs,result,variant=variant,record=record,channel=channel,start=0,end=len(raw))
        measurement["localized_status"] = local_status
        measurement_rows.append(measurement)
        if record=="104" and channel==0:
            missed_symbol=Counter(str(m["symbol"]) for m in misses_by_key[(record,channel)] if int(m["reference_index"]) not in matches)
            sentinel_rows.append({"record":"104","channel":0,"variant":variant,"sentinel_summary":True,"eligible_references":len(eligible),"tp":values.get("tp"),"fp":values.get("fp"),"fn":values.get("fn"),"below_threshold_misses_total":998,"below_threshold_misses_recovered":998-sum(missed_symbol.values()),"below_threshold_misses_remaining":sum(missed_symbol.values()),"remaining_misses_by_symbol":_json(missed_symbol),"initialization":result.initialization,"decision_counts":_json(result.final_state.get("decision_counts",{})),"timing":_json({k:v for k,v in values.items() if "offset_ms" in k})})
        if idx%4==0:
            gc.collect()
        print(
            f"{variant} full MIT-BIH {idx}/96 {record}/{channel}: "
            f"{result.status}, {len(result.fiducials)} detections, {result.runtime_seconds:.1f}s",
            flush=True,
        )
    # Per-record roll-up across channels. Channels remain separately reported above.
    for rec in sorted({str(x["record"]) for x in inventory}):
        rows=[x for x in full_rows if str(x["record"])==rec and x["metric_status"]=="scored"]
        if rows:
            tp=sum(int(x["tp"]) for x in rows); fp=sum(int(x["fp"]) for x in rows); fn=sum(int(x["fn"]) for x in rows)
            record_rows.append({"variant":variant,"record":rec,"channels":len(rows),"tp":tp,"fp":fp,"fn":fn,"sensitivity":tp/(tp+fn) if tp+fn else None,"ppv":tp/(tp+fp) if tp+fp else None,"f1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,"data_role":"exposed development"})

    # Exact 592 gap descendants; new independent instance at every observed span.
    cases=read(P2/"gap-manifest.json"); assert len(cases)==592
    boundary_pairs=_read_csv(C2/"boundary-failure-attribution.csv"); boundary_by_case=defaultdict(list)
    for row in boundary_pairs: boundary_by_case[row["representative_case"]].append(row)
    for cidx,case in enumerate(cases,1):
        rec=str(case["record"]); channel=int(case["channel"]); fs=float(case["fs"])
        recording,refs,symbols,flutter=architecture_run._record(("mitdb",rec),cache)
        raw=np.asarray(recording.p_signal[:,channel],dtype=float); spans=_spans(len(raw),case["gaps"])
        all_detected=[]; local_detected=[]; good_spans=[]; good_local_spans=[]; span_results=[]; span_contexts=[]; localization_statuses=[]
        for si,(start,end) in enumerate(spans):
            span_id=f"{case['case_id']}:span-{si}:{start}-{end}"
            local_raw=raw[start:end]
            focus_samples=[
                int(m["sample"]) - start
                for m in misses_by_key[(rec, channel)]
                if start <= int(m["sample"]) < end
            ]
            focus_samples.extend(
                int(item["sample"]) - start
                for item in boundary_by_case.get(case["case_id"], [])
                if start <= int(item["sample"]) < end
            )
            res=run_variant_span(
                local_raw,
                fs,
                units=recording.units[channel],
                learn=learn,
                initial_state_ablation=initial_state_ablation,
                focus_samples=focus_samples,
            )
            span_results.append(res); span_contexts.append((start,end,span_id))
            learning_rows.append(row_for_span(span_id,res,variant=variant,record=rec,channel=channel,fs=fs,start=start,end=end,context={"gap_case_id":case["case_id"],"span_index":si}))
            if res.status in OK:
                good_spans.append((start,end)); all_detected.extend((res.fiducials+start).tolist())
                local,loc_status=localize_extrema(local_raw,fs,res.fiducials)
                localization_statuses.append({"start":start,"end":end,"status":loc_status,"detections":len(local)})
                if loc_status.startswith("success"):
                    local_detected.extend((local+start).tolist())
                    good_local_spans.append((start,end))
                vals,_mt,fp,eligible,_=_metric_values(refs,res.fiducials+start,fs,[(start,end)],flutter,res.status)
                fp_rows.extend(_fp_rows(res,res.fiducials+start,fp,refs,{i for i in eligible},fs,variant=variant,span_id=span_id,record=rec,channel=channel,start=start,end=end,lead=lead_lookup.get((rec,channel)),gap_case=case["case_id"]))
            else:
                local=np.array([],dtype=np.int64)
                loc_status=f"not_attempted:{res.status}"
                localization_statuses.append({"start":start,"end":end,"status":loc_status,"detections":0})
            append_fiducial_rows(fiducial_path,_fiducial_rows(res.fiducials,local,loc_status,variant=variant,database="mitdb",record=rec,channel=channel,lead=lead_lookup.get((rec,channel)),span_id=span_id,start=start,end=end,fs=fs))
            measurement,_=_measurement_rows(span_id,local_raw,fs,res,variant=variant,record=rec,channel=channel,start=start,end=end)
            measurement_rows.append(measurement)
        all_detected=np.asarray(sorted(all_detected),dtype=np.int64); local_detected=np.asarray(sorted(local_detected),dtype=np.int64)
        vals,matches,fp,eligible,metric_status=_metric_values(refs,all_detected,fs,good_spans,flutter,"success" if good_spans else "insufficient_numerical_context")
        if variant=="XQRS-431-default-learn-true":
            prior=prior_xqrs_gap[case["case_id"]]
            assert (vals.get("tp"),vals.get("fp"),vals.get("fn"))==tuple(int(prior[k]) for k in ("tp","fp","fn")), f"Faithful gap replay drift at {case['case_id']}"
        observed_ref_indices={i for i,sample in enumerate(refs) if any(a<=int(sample)<b for a,b in spans) and not inside(np.asarray([sample]),flutter)[0]}
        observed_unprocessable=len(observed_ref_indices-set(eligible))
        base_full=full_data.get((rec,channel),{})
        lost=len((base_full.get("matches",set())&set(eligible))-set(matches)); gained=len(set(matches)-(base_full.get("matches",set())&set(eligible)))
        _lvals,lmatches,_lfp,lelig,lstatus=_metric_values(refs,local_detected,fs,good_local_spans,flutter,"success" if good_local_spans else "insufficient_numerical_context")
        common_eligible=set(eligible)&set(lelig)
        fgap=frozen_gap[case["case_id"]]
        gap_row={**case,"variant":variant,"detector_status":"success" if good_spans else "all_spans_unavailable","mode":"native_qrs_fiducial","processable_spans":len(good_spans),"unprocessable_spans":len(spans)-len(good_spans),"observed_unprocessable_references":observed_unprocessable,"initialization_by_span":_json([x.initialization for x in span_results]),"learning_successful_spans":sum(x.initialization=="learned" for x in span_results),"initialization_fallback_spans":sum(x.initialization=="default_fallback" for x in span_results),"span_statuses":_json([{"start":a,"end":b,"status":r.status,"initialization":r.initialization,"learned_beats":len(r.learning_samples),"initial_state":r.initial_state,"decision_counts":r.final_state.get("decision_counts",{})} for (a,b,_),r in zip(span_contexts,span_results,strict=True)]),"references_excluded_by_gaps":int(inside(refs,case["gaps"]).sum()),"lost_vs_own_full_record":lost,"gained_vs_own_full_record":gained,"metric_status":metric_status,"native_detection_count":len(all_detected),"localization_count":len(local_detected),"localization_statuses":_json(localization_statuses),"localized_metric_status":lstatus,"localized_lost_vs_native":len((set(matches)&common_eligible)-set(lmatches)),"localized_gained_vs_native":len((set(lmatches)&common_eligible)-set(matches)),"frozen_current_tp":int(fgap["tp"]),"frozen_current_fp":int(fgap["fp"]),"frozen_current_fn":int(fgap["fn"]),"delta_tp_vs_current":vals.get("tp")-int(fgap["tp"]) if vals.get("tp") is not None else None,"delta_fp_vs_current":vals.get("fp")-int(fgap["fp"]) if vals.get("fp") is not None else None,"delta_fn_vs_current":vals.get("fn")-int(fgap["fn"]) if vals.get("fn") is not None else None,"fresh_state_per_span":True,"cross_gap_state_or_samples":False,**vals}
        gap_rows.append(gap_row)
        matched_samples={int(refs[ri])+int(offset) for ri,offset in matches.items()}
        for mechanism in ("normal_detection","backsearch"):
            samples=set()
            for (start,end,_),res in zip(span_contexts,span_results,strict=True):
                back_local={int(x) for x in res.backsearch_fiducials}
                samples.update(start+int(x) for x in res.fiducials if (int(x) in back_local)==(mechanism=="backsearch"))
            backsearch_rows.append({"variant":variant,"scope":"gap_descendant","case_id":case["case_id"],"record":rec,"channel":channel,"mechanism":mechanism,"detections":len(samples),"matched_outputs":len(samples&matched_samples),"unmatched_outputs":len(samples-matched_samples),"backsearch_or_normal_classification":"based on WFDB backsearch_qrs_inds; descendants are paired, not independent subjects"})
        for sentinel in boundary_by_case.get(case["case_id"],[]):
            ri=int(sentinel["reference_index"]); sample=int(sentinel["sample"])
            reason="matched" if ri in matches else _miss_mechanism(span_results,sample,spans,fs)
            own=base_full.get("matches",set())
            target_span=next(((bounds,res) for bounds,res in zip(spans,span_results,strict=True) if bounds[0]<=sample<bounds[1]),(None,None))[1]
            boundary_rows.append({"variant":variant,"case_id":case["case_id"],"record":rec,"channel":channel,"reference_index":ri,"sample":sample,"symbol":sentinel["symbol"],"boundary_distance_samples":sentinel["new_boundary_distance_samples"],"reference_eligible":ri in eligible,"candidate_matched":ri in matches,"failure_reason":reason,"candidate_tp_in_case":vals.get("tp"),"candidate_fp_in_case":vals.get("fp"),"candidate_fn_in_case":vals.get("fn"),"frozen_current_case_tp":int(fgap["tp"]),"frozen_current_case_fp":int(fgap["fp"]),"frozen_current_case_fn":int(fgap["fn"]),"paired_uninterrupted_match":ri in own,"paired_uninterrupted_status":base_full.get("status"),"boundary_span_initialization":target_span.initialization if target_span else None,"boundary_span_learning_successful":target_span.initialization=="learned" if target_span else None,"boundary_span_calibration_beats":len(target_span.learning_samples) if target_span else None,"boundary_span_initial_state":_json(target_span.initial_state) if target_span else None,"data_role":"repeated gap descendant; not independent subject"})
        if case.get("family")=="short_span":
            for (start,end,span_id),res in zip(span_contexts,span_results,strict=True):
                if start<=int(case["anchor_sample"])<end:
                    sm,_,_,_,_=_metric_values(refs,res.fiducials+start,fs,[(start,end)],flutter,res.status)
                    gap_row["short_span_status"]={"case_id":case["case_id"],"span_start":start,"span_end":end,"span_samples":end-start,"span_seconds":(end-start)/fs,"filter_numerical_status":next((x["filter_status"] for x in measurement_rows if x["span_id"]==span_id),None),"learning_attempted":learn,"learning_successful":res.initialization=="learned","calibration_beats":len(res.learning_samples),"default_fallback":res.initialization=="default_fallback","detector_status":res.status,"native_output_count":len(res.fiducials) if res.status in OK else None,"localization_status":next((x for x in json.loads(gap_row["localization_statuses"]) if x["start"]==start),{}).get("status"),"morphology_complete_beats":next((json.loads(x["native_summary"]).get("complete_beats") for x in measurement_rows if x["span_id"]==span_id),None),"tp":sm.get("tp"),"fp":sm.get("fp"),"fn":sm.get("fn")}
        if cidx%24==0:
            gc.collect()
            print(f"{variant} gap descendants {cidx}/592",flush=True)

    # Same-side context surface; exact 11,880 frozen spans in original coordinates.
    context_inputs=_read_csv(C2/"short-span-context-results.csv"); assert len(context_inputs)==11880
    short_case_ids={x["case_id"] for x in cases if x.get("family")=="short_span"}
    context_fiducial_buffer=[]
    for idx,item in enumerate(context_inputs,1):
        rec=str(item["record"]); channel=int(item["channel"]); sample=int(item["sample"]); start=int(item["original_start"]); end=int(item["original_end"])
        recording,refs,symbols,flutter=architecture_run._record(("mitdb",rec),cache); fs=float(recording.fs)
        raw=np.asarray(recording.p_signal[:,channel],dtype=float); local_raw=raw[start:end]
        span_id=f"context:{rec}:{channel}:{sample}:{start}-{end}"
        result=run_variant_span(
            local_raw,
            fs,
            units=recording.units[channel],
            learn=learn,
            initial_state_ablation=initial_state_ablation,
            focus_samples=[sample - start],
        )
        det=result.fiducials+start if result.status in OK else np.array([],dtype=np.int64)
        vals,matches,fp,eligible,metric_status=_metric_values(refs,det,fs,[(start,end)] if result.status in OK else [],flutter,result.status)
        if variant=="XQRS-431-default-learn-true":
            prior=prior_xqrs_context[(rec,channel,sample,start,end)]
            assert (vals.get("tp"),vals.get("fp"),vals.get("fn"))==tuple(int(prior[k]) for k in ("tp","fp","fn")), f"Faithful context replay drift at {span_id}"
        matched_samples={int(refs[ri])+int(offset) for ri,offset in matches.items()}
        backset={int(x) for x in result.backsearch_fiducials}
        for mechanism in ("normal_detection","backsearch"):
            samples={int(x)+start for x in result.fiducials if (int(x) in backset)==(mechanism=="backsearch")}
            backsearch_rows.append({"variant":variant,"scope":"same_side_context","span_id":span_id,"record":rec,"channel":channel,"mechanism":mechanism,"detections":len(samples),"matched_outputs":len(samples&matched_samples),"unmatched_outputs":len(samples-matched_samples),"pre_context":item.get("pre_context"),"post_context":item.get("post_context")})
        target_idx=next((i for i,s in enumerate(refs) if int(s)==sample),None)
        local,loc_status=localize_extrema(local_raw,fs,result.fiducials) if result.status in OK else (np.array([],dtype=np.int64),f"not_attempted:{result.status}")
        loc_global=local+start
        context_fiducial_buffer.extend(_fiducial_rows(result.fiducials,local,loc_status,variant=variant,database="mitdb",record=rec,channel=channel,lead=lead_lookup.get((rec,channel)),span_id=span_id,start=start,end=end,fs=fs))
        local_vals,_,_,_,_=_metric_values(refs,loc_global,fs,[(start,end)] if loc_status.startswith("success") else [],flutter,loc_status)
        context_rows.append({**item,"variant":variant,"span_id":span_id,"detector_status":result.status,"metric_status":metric_status,"initialization":result.initialization,"learning_beats":len(result.learning_samples),"learning_successful":result.initialization=="learned","initial_state":_json(result.initial_state),"native_output_count":len(result.fiducials) if result.status in OK else None,"tp":vals.get("tp"),"fp":vals.get("fp"),"fn":vals.get("fn"),"target_reference_index":target_idx,"target_matched":target_idx in matches if target_idx is not None else False,"target_offset_samples":matches.get(target_idx) if target_idx is not None else None,"first_detection_original":start+int(result.fiducials[0]) if len(result.fiducials) else None,"first_detection_distance_from_span_start":int(result.fiducials[0]) if len(result.fiducials) else None,"first_detection_timing_ms":(int(result.fiducials[0])/fs*1000) if len(result.fiducials) else None,"localization_status":loc_status,"localized_count":len(local),"localization_available":loc_status.startswith("success"),"localized_tp":local_vals.get("tp"),"localized_fp":local_vals.get("fp"),"localized_fn":local_vals.get("fn"),"reference_labels_passed_to_inference":False,"opposite_side_samples_accessed":False})
        learning_rows.append(row_for_span(span_id,result,variant=variant,record=rec,channel=channel,fs=fs,start=start,end=end,context={"context_sample":sample,"context_case_id":item.get("case_id")}))
        fp_rows.extend(_fp_rows(result,det,fp,refs,eligible,fs,variant=variant,span_id=span_id,record=rec,channel=channel,start=start,end=end,lead=lead_lookup.get((rec,channel)),context_length=end-start))
        measurement,_=_measurement_rows(span_id,local_raw,fs,result,variant=variant,record=rec,channel=channel,start=start,end=end); measurement_rows.append(measurement)
        if item.get("case_id") in short_case_ids:
            measurement["short_span_context_case"] = item.get("case_id")
        if idx%600==0:
            append_fiducial_rows(fiducial_path,context_fiducial_buffer); context_fiducial_buffer=[]
            gc.collect()
            print(f"{variant} same-side context {idx}/11880",flush=True)
    append_fiducial_rows(fiducial_path,context_fiducial_buffer)

    # Fixed two-parent NSTDB schedule; one independent detector invocation per exposed channel.
    nstdb_inventory=[x for x in read(P2/"channel-inventory.json") if x["database"]=="nstdb"]
    intervals=read(P2/"nstdb-intervals.json"); assert len(nstdb_inventory)==24
    ncache={}
    for item in nstdb_inventory:
        rec=str(item["record"]); channel=int(item["channel"]); fs=float(item["fs"])
        key=("nstdb",rec)
        if key not in ncache: ncache[key]=read_known_record(*key)
        recording,refs,symbols,flutter=ncache[key]; raw=np.asarray(recording.p_signal[:,channel],dtype=float)
        span_id=f"nstdb:{rec}:{channel}:full"
        result=run_variant_span(raw,fs,units=recording.units[channel],learn=learn,initial_state_ablation=initial_state_ablation)
        native=result.fiducials if result.status in OK else np.array([],dtype=np.int64)
        local,loc_status=localize_extrema(raw,fs,native) if result.status in OK else (np.array([],dtype=np.int64),f"not_attempted:{result.status}")
        append_fiducial_rows(fiducial_path,_fiducial_rows(native,local,loc_status,variant=variant,database="nstdb",record=rec,channel=channel,lead=item.get("lead"),span_id=span_id,start=0,end=len(raw),fs=fs))
        learning_rows.append(row_for_span(span_id,result,variant=variant,record=rec,channel=channel,fs=fs,start=0,end=len(raw),context={"lead":item.get("lead")}))
        for interval in (x for x in intervals if str(x["record"])==rec):
            start,end=int(interval["start"]),int(interval["end"]); cond=[(start,end)]
            vals,matches,fp,eligible,status=_metric_values(refs,native,fs,cond,flutter,result.status)
            if variant=="XQRS-431-default-learn-true":
                prior=prior_xqrs_nstdb[(rec,channel,start,end)]
                assert (vals.get("tp"),vals.get("fp"),vals.get("fn"))==tuple(int(prior[k]) for k in ("tp","fp","fn")), f"Faithful NSTDB replay drift at {rec}/{channel}/{start}-{end}"
            matched_samples={int(refs[ri])+int(offset) for ri,offset in matches.items()}
            backset={int(x) for x in result.backsearch_fiducials}
            for mechanism in ("normal_detection","backsearch"):
                samples={int(x) for x in native if (int(x) in backset)==(mechanism=="backsearch") and start<=int(x)<end}
                backsearch_rows.append({"variant":variant,"scope":"nstdb_interval","record":rec,"channel":channel,"start":start,"end":end,"condition":interval["condition"],"snr_db":interval["snr_db"],"mechanism":mechanism,"detections":len(samples),"matched_outputs":len(samples&matched_samples),"unmatched_outputs":len(samples-matched_samples)})
            locvals,_,_,_,locstatus=_metric_values(refs,local,fs,cond,flutter,loc_status)
            frozen=frozen_nstdb[(rec,channel,start,end)]
            nstdb_rows.append({**interval,"variant":variant,"record":rec,"parent_record":interval["parent_record"],"channel":channel,"lead":item.get("lead"),"fs":fs,"detector_status":result.status,"initialization":result.initialization,"calibration_beats_located":len(result.learning_samples),"backsearch_count":len(result.backsearch_fiducials),"runtime_seconds":result.runtime_seconds,"metric_status":status,"evaluable_references":len(eligible),"detections":len(native),**vals,"frozen_current_tp":int(frozen["tp"]),"frozen_current_fp":int(frozen["fp"]),"frozen_current_fn":int(frozen["fn"]),"delta_tp_vs_current":vals.get("tp")-int(frozen["tp"]) if vals.get("tp") is not None else None,"delta_fp_vs_current":vals.get("fp")-int(frozen["fp"]) if vals.get("fp") is not None else None,"delta_fn_vs_current":vals.get("fn")-int(frozen["fn"]) if vals.get("fn") is not None else None,"localization_status":loc_status,"localized_metric_status":locstatus,"localized_tp":locvals.get("tp"),"localized_fp":locvals.get("fp"),"localized_fn":locvals.get("fn"),"condition_type":"clean" if "clean" in interval["condition"] else "noisy","data_role":"two-parent exposed development; not population validation"})
            fp_rows.extend(_fp_rows(result,native,fp,refs,eligible,fs,variant=variant,span_id=span_id,record=rec,channel=channel,start=0,end=len(raw),lead=item.get("lead"),nstdb=interval))
        measurement,_=_measurement_rows(span_id,raw,fs,result,variant=variant,record=rec,channel=channel,start=0,end=len(raw)); measurement_rows.append(measurement)
    # Save each evidence family as an immutable, variant-labeled output.
    write_csv(OUT/f"{slug}-candidate-full-results.csv",full_rows)
    write_csv(OUT/f"{slug}-candidate-record-results.csv",record_rows)
    write_csv(OUT/f"{slug}-candidate-symbol-results.csv",symbol_rows)
    write_csv(OUT/f"{slug}-candidate-gap-results.csv",gap_rows)
    write_csv(OUT/f"{slug}-candidate-boundary-results.csv",boundary_rows)
    write_csv(OUT/f"{slug}-candidate-context-results.csv",context_rows)
    write_csv(OUT/f"{slug}-candidate-nstdb-results.csv",nstdb_rows)
    write_csv(OUT/f"{slug}-false-positive-analysis.csv",fp_rows)
    write_csv(OUT/f"{slug}-learning-status-results.csv",learning_rows)
    write_csv(OUT/f"{slug}-downstream-measurement-analysis.csv",measurement_rows)
    write_csv(OUT/f"{slug}-backsearch-analysis.csv",backsearch_rows)
    write_csv(OUT/f"{slug}-dominant-miss-recovery.csv",sentinel_rows)
    miss_only=[x for x in sentinel_rows if not x.get("sentinel_summary")]
    boundary_tp=sum(bool(x["candidate_matched"]) for x in boundary_rows)
    boundary_eligible=sum(bool(x["reference_eligible"]) for x in boundary_rows)
    boundary_unique={x["case_id"]:x for x in boundary_rows}
    boundary_summary={"pairs":len(boundary_rows),"eligible":boundary_eligible,"unprocessable":len(boundary_rows)-boundary_eligible,"tp":boundary_tp,"fn":boundary_eligible-boundary_tp,"uninterrupted_paired_matches":sum(bool(x["paired_uninterrupted_match"]) for x in boundary_rows),"case_windows":len(boundary_unique),"fp_across_unique_case_windows":sum(int(x["candidate_fp_in_case"] or 0) for x in boundary_unique.values()),"initialization_counts":dict(Counter(x["boundary_span_initialization"] for x in boundary_rows))}
    init_counts=Counter((x["learned_or_default_initialization"],x["detector_status"]) for x in learning_rows)
    fp_origins=Counter(x["detection_mechanism"] for x in fp_rows)
    expected_nstdb_rows=_expected_nstdb_rows(nstdb_inventory,intervals)
    complete_matrix=len(full_rows)==96 and len(gap_rows)==592 and len(context_rows)==11880 and len(nstdb_rows)==expected_nstdb_rows
    summary={"status":"passed" if complete_matrix else "incomplete","variant":variant,"full_channels":len(full_rows),"records":len(record_rows),"gap_descendants":len(gap_rows),"boundary":boundary_summary,"context_rows":len(context_rows),"nstdb_rows":len(nstdb_rows),"expected_nstdb_rows":expected_nstdb_rows,"learning_invocations":len(learning_rows),"initialization_status_counts":{f"{k[0]}:{k[1]}":v for k,v in init_counts.items()},"false_positive_rows":len(fp_rows),"false_positive_by_detection_origin":dict(fp_origins),"measurement_rows":len(measurement_rows),"miss_sentinel_rows":len(miss_only),"miss_sentinel_recovered":sum(bool(x["recovered"]) for x in miss_only),"miss_sentinel_still_missed":sum(not bool(x["recovered"]) for x in miss_only),"miss_sentinel_unavailable":sum(str(x["reason"]).startswith("detector_status") for x in miss_only),"complete_matrix":complete_matrix,"candidate_lock":False}
    save(OUT/f"{slug}-matrix-complete.json",summary)
    print(json.dumps(summary,indent=2))


def _miss_mechanism(result, sample, spans, fs):
    """Return a transparent source-mechanism label near a frozen reference."""
    if isinstance(result,list):
        # Gap list; pair span positions by caller ordering.
        for (start,end),res in zip(spans,result,strict=True):
            if start<=sample<end:
                if res.status not in OK: return f"detector_status:{res.status}"
                local=sample-start
                decisions=[d for d in res.decisions if d.get("decision") and abs(int(d.get("sample_local",-10**9))-local)<=round(.150*fs)]
                counts=Counter(d["decision"] for d in decisions)
                if counts.get("refractory_rejection") and len(counts)==1: return "refractory_rejection"
                if counts.get("adaptive_threshold_rejection") and len(counts)==1: return "adaptive_threshold_rejection"
                return "no_native_fiducial_within_frozen_150ms_or_competing_decisions"
    else:
        if result.status not in OK: return f"detector_status:{result.status}"
        local=sample
        decisions=[d for d in result.decisions if d.get("decision") and abs(int(d.get("sample_local",-10**9))-local)<=round(.150*fs)]
        counts=Counter(d["decision"] for d in decisions)
        if counts.get("refractory_rejection") and len(counts)==1: return "refractory_rejection"
        if counts.get("adaptive_threshold_rejection") and len(counts)==1: return "adaptive_threshold_rejection"
    return "no_native_fiducial_within_frozen_150ms_or_competing_decisions"


def run_learn_false_matrix():
    return _run_one_variant("XQRS-431-default-learn-false-diagnostic",learn=False)


def run_initial_state_matrix():
    return _run_one_variant("xqrs_initial_state_ablation",learn=True,initial_state_ablation=True)


def run_faithful_audit_matrix():
    """Trace-only rerun to fill complete initialization provenance on all cases."""
    return _run_one_variant("XQRS-431-default-learn-true",learn=True)


def run_engineering():
    """Run only the sealed synthetic rate, scale, unit and short-span checks."""
    plan=check_seal()
    rows=[]
    for fs in (250,360,500):
        fs=float(fs); t=np.arange(round(20*fs),dtype=float)/fs
        pulse=sum((np.exp(-0.5*((t-s)/0.014)**2)-0.55*np.exp(-0.5*((t-s-0.025)/0.018)**2) for s in np.arange(1,19,1)),start=np.zeros_like(t))
        for multiplier in plan["other_diagnostics"][2]["multipliers"]:
            for learn in (True,False):
                result=run_xqrs(pulse*float(multiplier),fs,units="mV",learn=learn)
                rows.append({"test_family":"scale","sampling_rate_hz":fs,"amplitude_multiplier":multiplier,"learn":learn,"unit":"mV","status":result.status,"initialization":result.initialization,"calibration_beats_located":len(result.learning_samples),"initial_threshold":result.initial_state.get("threshold"),"initial_rr_samples":result.initial_state.get("rr_recent_samples"),"detection_count":len(result.fiducials),"backsearch_count":len(result.backsearch_fiducials),"runtime_seconds":result.runtime_seconds,"engineering_only":True,"unknown_unit_authorized":False})
        base=run_xqrs(pulse,fs,units="mV",learn=True)
        conversions=[
            ("mV",pulse,None,None),
            ("µV",pulse*1000.0,None,None),
            ("V",pulse*0.001,None,None),
            ("ADC counts",pulse/0.001+2048.0,0.001,2048.0),
        ]
        for units,signal_values,gain,offset in conversions:
            converted=run_xqrs(signal_values,fs,units=units,adc_mv_per_count=gain,adc_offset=offset,learn=True)
            rows.append({"test_family":"unit_conversion_equivalence","sampling_rate_hz":fs,"unit":units,"status":converted.status,"initialization":converted.initialization,"calibration_beats_located":len(converted.learning_samples),"output_count":len(converted.fiducials),"identical_to_mV_reference":converted.status==base.status and np.array_equal(converted.fiducials,base.fiducials),"explicit_adc_calibration":units!="ADC counts" or gain is not None,"engineering_only":True,"unknown_unit_authorized":False})
        unknown=run_xqrs(pulse,fs,units="Unknown",learn=True)
        rows.append({"test_family":"unknown_unit_gate","sampling_rate_hz":fs,"unit":"Unknown","status":unknown.status,"error_type":unknown.error_type,"error_message":unknown.error_message,"native_invocation_prevented":unknown.status=="missing_required_metadata","engineering_only":True,"unknown_unit_authorized":False})
        signals={
            "flat_finite":np.full(len(t),0.25),
            "near_flat_finite":0.25+1e-12*np.sin(2*np.pi*t),
            "extremely_low_amplitude":pulse*1e-10,
            "high_finite_amplitude":pulse*1e6,
        }
        for label,values in signals.items():
            result=run_xqrs(values,fs,units="mV",learn=True)
            rows.append({"test_family":"engineering_signal","sampling_rate_hz":fs,"signal_case":label,"unit":"mV","samples":len(values),"status":result.status,"initialization":result.initialization,"calibration_beats_located":len(result.learning_samples),"initial_threshold":result.initial_state.get("threshold"),"output_count":len(result.fiducials),"coordinate_bounds_valid":bool(np.all((result.fiducials>=0)&(result.fiducials<len(values)))),"error_type":result.error_type,"engineering_only":True})
        for n in (0,1,8,15,28,57):
            if n==0:
                values=np.array([],dtype=float)
            else:
                values=0.001*np.sin(2*np.pi*5*np.arange(n,dtype=float)/fs)
            result=run_xqrs(values,fs,units="mV",learn=True)
            rows.append({"test_family":"short_span","sampling_rate_hz":fs,"signal_case":"nonflat_short_span","samples":n,"unit":"mV","status":result.status,"initialization":result.initialization,"calibration_beats_located":len(result.learning_samples),"output_count":len(result.fiducials) if result.status in OK else None,"error_type":result.error_type,"error_message":result.error_message,"engineering_only":True,"no_context_cutoff_inferred":True})
    write_csv(OUT/"xqrs-unit-scale-diagnostic.csv",rows)
    summary={"status":"passed","rates_hz":[250,360,500],"rows":len(rows),"unit_conversion_identity_checks":sum(x.get("test_family")=="unit_conversion_equivalence" for x in rows),"unknown_unit_rejections":sum(x.get("test_family")=="unknown_unit_gate" and x.get("native_invocation_prevented") for x in rows),"unknown_unit_normalization":False,"parameter_search":False,"clinical_claim":False}
    save(OUT/"xqrs-engineering-complete.json",summary)
    print(json.dumps(summary,indent=2))


def make_summary_report():
    """Assemble final research artifacts after all permitted matrix runs exist."""
    check_seal()
    from research.priority2r_xqrs_integration.report import make_report

    result = make_report()
    print(json.dumps(result, indent=2))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=("boundary", "learn-false", "initial-state", "faithful-audit", "engineering", "report"))
    args=parser.parse_args()
    actions={"boundary":trace_boundary,"learn-false":run_learn_false_matrix,"initial-state":run_initial_state_matrix,"faithful-audit":run_faithful_audit_matrix,"engineering":run_engineering,"report":make_summary_report}
    actions[args.stage]()


if __name__ == "__main__":
    main()
