"""Unmodified WFDB 4.3.1 detectors with additive, outcome-blind instrumentation."""

import sys
import time
from dataclasses import dataclass, field

import numpy as np
from wfdb import io, processing

from app.models import ProcessingConfig
from app.processing.filters import filter_signal


@dataclass
class Detection:
    architecture: str
    status: str
    fiducials: np.ndarray = field(default_factory=lambda: np.array([], dtype=np.int64))
    runtime_seconds: float = 0.0
    error_type: str | None = None
    error_message: str | None = None
    initialization: str = "not_applicable"
    learning_samples: list[int] = field(default_factory=list)
    init_context_samples: int | None = None
    initial_state: dict = field(default_factory=dict)
    final_state: dict = field(default_factory=dict)
    local_maxima: int | None = None
    decisions: list[dict] = field(default_factory=list)
    backsearch_fiducials: list[int] = field(default_factory=list)
    adc: dict = field(default_factory=dict)

    def summary(self):
        return {
            "architecture": self.architecture,
            "status": self.status,
            "runtime_seconds": self.runtime_seconds,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "initialization": self.initialization,
            "learning_samples": self.learning_samples,
            "init_context_samples": self.init_context_samples,
            "initial_state": self.initial_state,
            "final_state": self.final_state,
            "local_maxima": self.local_maxima,
            "backsearch_fiducial_count": len(self.backsearch_fiducials),
            "backsearch_fiducials": self.backsearch_fiducials,
            "adc": self.adc,
            "detections": len(self.fiducials),
        }


class DecisionEventAggregator:
    """Losslessly summarize repeated per-peak decisions and threshold state."""

    def __init__(self):
        self._events = {}

    def add(self, event):
        sample = int(event.get("sample_local", -1))
        if "decision" in event:
            key = ("decision", sample)
            row = self._events.setdefault(
                key,
                {
                    "sample_local": sample,
                    "event_type": "peak_decision_summary",
                    "decision_counts_by_reason": {},
                    "attempt_count": 0,
                    "backsearch_attempts": 0,
                    "accepted_any": False,
                },
            )
            reason = str(event["decision"])
            counts = row["decision_counts_by_reason"]
            counts[reason] = counts.get(reason, 0) + 1
            row["attempt_count"] += 1
            row["backsearch_attempts"] += int(bool(event.get("backsearch")))
            row["accepted_any"] |= bool(event.get("accepted"))
            threshold, energy = float(event["threshold"]), float(event["energy"])
            if "first_threshold" not in row:
                row["first_threshold"] = threshold
                row["first_energy"] = energy
                row["min_threshold"] = threshold
                row["max_threshold"] = threshold
            row["last_threshold"] = threshold
            row["min_threshold"] = min(row["min_threshold"], threshold)
            row["max_threshold"] = max(row["max_threshold"], threshold)
            row["last_energy"] = energy
            row["previous_qrs_local"] = int(event["previous_qrs_local"])
            row["last_attempt_backsearch"] = bool(event.get("backsearch"))
            return

        update = event.get("state_update")
        if update:
            key = ("state_update", sample, str(update))
            row = self._events.setdefault(
                key,
                {
                    "sample_local": sample,
                    "event_type": "state_update_summary",
                    "state_update": str(update),
                    "update_count": 0,
                },
            )
            before = tuple(float(x) for x in event["before"])
            after = tuple(float(x) for x in event["after"])
            if "first_before" not in row:
                row["first_before"] = before
                row["min_threshold"] = before[2]
                row["max_threshold"] = before[2]
            row["update_count"] += 1
            row["last_after"] = after
            row["min_threshold"] = min(row["min_threshold"], before[2], after[2])
            row["max_threshold"] = max(row["max_threshold"], before[2], after[2])

    def events(self):
        result = []
        for row in self._events.values():
            item = dict(row)
            if item["event_type"] == "peak_decision_summary":
                reasons = item["decision_counts_by_reason"]
                item["decision"] = next(iter(reasons)) if len(reasons) == 1 else "mixed_attempts"
            result.append(item)
        return result


class AuditedXQRS(processing.XQRS):
    """Subclass the pinned source to observe calls without changing decisions."""

    def __init__(self, sig, fs, *, decision_sink=None, capture_decisions=True, decision_samples=(), decision_radius=0):
        self._init_snapshots = []
        self._decision_sink = decision_sink
        self._capture_decisions = capture_decisions
        self._decision_samples = tuple(int(x) for x in decision_samples)
        self._decision_radius = int(decision_radius)
        self._focused_aggregator = DecisionEventAggregator()
        super().__init__(sig=sig, fs=fs, conf=None)
        self._attempt_counts = {}
        self._threshold_trace = []
        self._calibration_locals = []

    def _record_decision(self, event):
        if self._decision_sink is not None:
            self._decision_sink(event)
        sample = event.get("sample_local")
        focused = not self._decision_samples or (
            sample is not None
            and any(abs(int(sample) - target) <= self._decision_radius for target in self._decision_samples)
        )
        if self._capture_decisions and focused:
            if self._decision_samples:
                self._focused_aggregator.add(event)
            else:
                self._threshold_trace.append(event)

    def _set_init_params(self, qrs_amp_recent, noise_amp_recent, rr_recent, last_qrs_ind):
        result = super()._set_init_params(
            qrs_amp_recent=qrs_amp_recent,
            noise_amp_recent=noise_amp_recent,
            rr_recent=rr_recent,
            last_qrs_ind=last_qrs_ind,
        )
        self._init_snapshots.append(
            {
                "qrs_amp": float(self.qrs_amp_recent),
                "noise_amp": float(self.noise_amp_recent),
                "threshold": float(self.qrs_thr),
                "rr_recent_samples": float(self.rr_recent),
                "last_qrs_sample": int(self.last_qrs_ind),
            }
        )
        return result

    def _learn_init_params(self, n_calib_beats=8):
        target = processing.XQRS._learn_init_params.__code__
        captured = {}

        def local_trace(frame, event, arg):
            if event == "return":
                captured.update(
                    {
                        "qrs_inds": [int(x) for x in frame.f_locals.get("qrs_inds", [])],
                        "qrs_amps": [float(x) for x in frame.f_locals.get("qrs_amps", [])],
                        "noise_amps": [float(x) for x in frame.f_locals.get("noise_amps", [])],
                    }
                )
            return local_trace

        def global_trace(frame, event, arg):
            if event == "call" and frame.f_code is target:
                return local_trace
            return None

        previous_trace = sys.gettrace()
        sys.settrace(global_trace)
        try:
            super()._learn_init_params(n_calib_beats=n_calib_beats)
        finally:
            sys.settrace(previous_trace)
        self._calibration_locals = captured.get("qrs_inds", [])

    def _is_qrs(self, peak_num, backsearch=False):
        sample = int(self.peak_inds_i[peak_num])
        previous = int(self.last_qrs_ind)
        value = float(self.sig_i[sample])
        threshold = float(self.qrs_thr / 2 if backsearch else self.qrs_thr)
        refractory_ok = sample - previous > self.ref_period
        threshold_ok = value > threshold
        twave = False
        if refractory_ok and threshold_ok and sample - previous < self.t_inspect_period:
            twave = bool(self._is_twave(peak_num))
        accepted = super()._is_qrs(peak_num=peak_num, backsearch=backsearch)
        if not refractory_ok:
            reason = "refractory_rejection"
        elif not threshold_ok:
            reason = "adaptive_threshold_rejection"
        elif twave:
            reason = "t_wave_rejection"
        else:
            reason = "accepted"
        self._attempt_counts[reason] = self._attempt_counts.get(reason, 0) + 1
        self._record_decision(
            {
                "sample_local": sample,
                "backsearch": bool(backsearch),
                "energy": value,
                "threshold": threshold,
                "previous_qrs_local": previous,
                "rr_recent_samples": float(self.rr_recent),
                "decision": reason,
                "accepted": bool(accepted),
            }
        )
        return accepted

    def _update_qrs(self, peak_num, backsearch=False):
        sample = int(self.peak_inds_i[peak_num])
        before = (float(self.qrs_amp_recent), float(self.noise_amp_recent), float(self.qrs_thr), float(self.rr_recent))
        result = super()._update_qrs(peak_num=peak_num, backsearch=backsearch)
        self._record_decision(
            {
                "sample_local": sample,
                "state_update": "qrs_backsearch" if backsearch else "qrs_primary",
                "before": before,
                "after": (float(self.qrs_amp_recent), float(self.noise_amp_recent), float(self.qrs_thr), float(self.rr_recent)),
            }
        )
        return result

    def _update_noise(self, peak_num):
        sample = int(self.peak_inds_i[peak_num])
        before = (float(self.qrs_amp_recent), float(self.noise_amp_recent), float(self.qrs_thr), float(self.rr_recent))
        result = super()._update_noise(peak_num=peak_num)
        self._record_decision(
            {
                "sample_local": sample,
                "state_update": "noise",
                "before": before,
                "after": (float(self.qrs_amp_recent), float(self.noise_amp_recent), float(self.qrs_thr), float(self.rr_recent)),
            }
        )
        return result


def _error_status(exc):
    message = str(exc)
    lower = message.lower()
    if any(token in lower for token in ("length of the input", "padlen", "too short", "signal length")):
        return "insufficient_numerical_context"
    if any(token in lower for token in ("critical frequencies", "nyquist", "sampling rate is too low")):
        return "unsupported_sampling_rate"
    if any(token in lower for token in ("adc_gain", "adc_zero", "required metadata")):
        return "missing_required_metadata"
    return "algorithm_exception"


def detect_xqrs(raw, fs, *, decision_sink=None, capture_decisions=True, decision_samples=(), decision_radius=0):
    result = Detection(architecture="wfdb_xqrs_4_3_1_default", status="not_run")
    values = np.asarray(raw, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all():
        result.status, result.error_type = "algorithm_exception", "InvalidObservedSpan"
        result.error_message = "XQRS input must be one finite one-dimensional observed span."
        return result
    if fs <= 40:
        result.status, result.error_type = "unsupported_sampling_rate", "UnsupportedSamplingRate"
        result.error_message = "The pinned default 5–20 Hz bandpass requires fs greater than 40 Hz."
        return result
    if len(values) and np.ptp(values) == 0:
        result.status = "success_zero_detections"
        result.initialization = "not_attempted_flat_signal"
        return result
    try:
        start = time.perf_counter()
        detector = AuditedXQRS(
            values, fs,
            decision_sink=decision_sink,
            capture_decisions=capture_decisions,
            decision_samples=decision_samples,
            decision_radius=decision_radius,
        )
        detector.detect(learn=True, verbose=False)
        result.runtime_seconds = time.perf_counter() - start
        result.fiducials = np.asarray(detector.qrs_inds, dtype=np.int64)
        result.status = "success" if len(result.fiducials) else "success_zero_detections"
        result.initialization = "learned" if getattr(detector, "learned_init_params", False) else "default_fallback"
        result.learning_samples = list(detector._calibration_locals)
        result.init_context_samples = result.learning_samples[-1] + 1 if len(result.learning_samples) >= 8 else None
        result.local_maxima = int(getattr(detector, "n_peaks_i", 0))
        result.decisions = detector._threshold_trace + detector._focused_aggregator.events()
        result.backsearch_fiducials = [int(x) for x in detector.backsearch_qrs_inds]
        result.initial_state = detector._init_snapshots[0] if detector._init_snapshots else {}
        result.final_state = {
            "qrs_amp": float(detector.qrs_amp_recent),
            "noise_amp": float(detector.noise_amp_recent),
            "threshold": float(detector.qrs_thr),
            "rr_recent_samples": float(detector.rr_recent),
            "decision_counts": detector._attempt_counts,
        }
    except Exception as exc:  # noqa: BLE001 -- structured research status required for all failures
        result.runtime_seconds = time.perf_counter() - locals().get("start", time.perf_counter())
        result.status = _error_status(exc)
        result.error_type, result.error_message = type(exc).__name__, str(exc)
    return result


def detect_gqrs(raw, fs):
    result = Detection(architecture="wfdb_gqrs_4_3_1_default", status="not_run")
    values = np.asarray(raw, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all():
        result.status, result.error_type = "algorithm_exception", "InvalidObservedSpan"
        result.error_message = "GQRS physical input must be one finite one-dimensional observed span."
        return result
    if fs <= 50:
        result.status, result.error_type = "unsupported_sampling_rate", "UnsupportedSamplingRate"
        result.error_message = "WFDB documents gqrs_detect as unsupported for fs <= 50 Hz."
        return result
    if len(values) and np.ptp(values) == 0:
        # Retain native behavior; the installed function may emit a successful empty result or error.
        pass
    try:
        start = time.perf_counter()
        result.fiducials = np.asarray(processing.gqrs_detect(sig=values, fs=fs), dtype=np.int64)
        result.runtime_seconds = time.perf_counter() - start
        result.status = "success" if len(result.fiducials) else "success_zero_detections"
        result.initialization = "native_internal_learning; details not exposed by wrapper"

        # Reproduce only WFDB's documented 24-bit physical-input quantization to
        # record the effective calibration; detections above use gqrs_detect(sig=).
        record = io.Record(p_signal=values.reshape((-1, 1)), fmt=["24"])
        record.set_d_features(do_adc=True)
        result.adc = {"mode": "WFDB physical-input auto ADC", "bits": 24, "gain": float(record.adc_gain[0]), "zero": 0}
        result.final_state = {"traceability": "gqrs_detect returns QRS annotation samples only; threshold/state histories are not exposed by the official wrapper."}
    except Exception as exc:  # noqa: BLE001 -- structured research status required for all failures
        result.runtime_seconds = time.perf_counter() - locals().get("start", time.perf_counter())
        result.status = _error_status(exc)
        result.error_type, result.error_message = type(exc).__name__, str(exc)
        if "adc_gain" in str(exc).lower() or "adc_zero" in str(exc).lower():
            result.status = "missing_required_metadata"
    return result


def detect(architecture, raw, fs):
    return detect_with_units(architecture, raw, fs, units="mV")


def detect_with_units(
    architecture,
    raw,
    fs,
    *,
    units,
    adc_mv_per_count=None,
    adc_offset=0.0,
    decision_sink=None,
    capture_decisions=True,
    decision_samples=(),
    decision_radius=0,
):
    """Enforce the established physical-mV input contract before native calls."""
    values = np.asarray(raw, dtype=float)
    if units == "mV":
        calibrated = values
    elif units == "µV":
        calibrated = values * 0.001
    elif units == "V":
        calibrated = values * 1000.0
    elif units == "ADC counts" and adc_mv_per_count is not None:
        calibrated = (values - float(adc_offset)) * float(adc_mv_per_count)
    else:
        result = Detection(architecture=architecture, status="missing_required_metadata")
        result.error_type = "MissingPhysicalCalibration"
        result.error_message = f"Cannot provide calibrated mV to this architecture from units={units!r}."
        return result
    if architecture == "wfdb_xqrs_4_3_1_default":
        return detect_xqrs(
            calibrated,
            fs,
            decision_sink=decision_sink,
            capture_decisions=capture_decisions,
            decision_samples=decision_samples,
            decision_radius=decision_radius,
        )
    if architecture == "wfdb_gqrs_4_3_1_default":
        return detect_gqrs(calibrated, fs)
    raise ValueError(f"Architecture is not in the sealed set: {architecture}")


def localize_extrema(raw, fs, native_fiducials):
    """Apply only the frozen detector's display-waveform extremum localization."""
    values = np.asarray(raw, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all():
        return np.array([], dtype=np.int64), "invalid_observed_span"
    try:
        stages, _ = filter_signal(values, fs, ProcessingConfig())
    except ValueError as exc:
        if "padlen" in str(exc).lower() or "length" in str(exc).lower():
            return np.array([], dtype=np.int64), "insufficient_numerical_context"
        raise
    display = np.asarray(stages["filtered"], dtype=float)
    radius = max(1, round(0.10 * fs))
    baseline_radius = round(0.30 * fs)
    localized = []
    for candidate in np.asarray(native_fiducials, dtype=int):
        lo, hi = max(0, int(candidate) - radius), min(len(display), int(candidate) + radius + 1)
        base_lo = max(0, int(candidate) - baseline_radius)
        base_hi = min(len(display), int(candidate) + baseline_radius)
        if hi <= lo or base_hi <= base_lo:
            return np.array([], dtype=np.int64), "insufficient_numerical_context"
        baseline = float(np.median(display[base_lo:base_hi]))
        peak = lo + int(np.argmax(np.abs(display[lo:hi] - baseline)))
        localized.append(peak)
    return np.asarray(localized, dtype=np.int64), "success" if localized else "success_zero_detections"


def decision_counts(result: Detection):
    if result.architecture != "wfdb_xqrs_4_3_1_default":
        return {"internal_failure_stage_exposed": False, "final_status": result.status}
    counts = {}
    for item in result.decisions:
        if "decision" in item:
            counts[item["decision"]] = counts.get(item["decision"], 0) + 1
    return {"internal_failure_stage_exposed": True, **counts}


def details(result: Detection):
    return result.summary() | {"decision_counts": decision_counts(result)}


def trace_json(result: Detection):
    return {
        "summary": details(result),
        "native_fiducials": result.fiducials.tolist(),
        "threshold_decisions": result.decisions,
    }
