"""Bounded record-separated evaluation of experimental ECG delineation on QTDB."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import wfdb

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from app.models import ConfirmedImport, ProcessingConfig
from app.processing.beats import segment_beats
from app.processing.delineation import MEASUREMENTS, delineate_region
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from app.processing.preprocessing import prepare_signal
from app.processing.validity import eligible_spans, prepared_validity, source_validity

DATABASE = "qtdb-1.0.0"
SAMPLE_RULE = "priority4-qtdb-subset-v1:{phase}:{record_name}"
SAMPLE_LIMITS = {"development": 16, "heldout": 12}
DATA_DIR = ROOT / "backend" / "research" / "datasets" / "priority4_qtdb_1.0.0"
PROTOCOL = ROOT / "docs" / "priority4" / "priority4-qt-delineation-protocol.md"
OUTPUT_DIR = ROOT / "docs" / "priority4"

LANDMARKS = (
    "p_onset",
    "p_peak",
    "p_offset",
    "qrs_onset",
    "qrs_offset",
    "t_onset",
    "t_peak",
    "t_offset",
)
ANNOTATION_LANDMARKS = {
    "p_onset": ("(", 0),
    "p_peak": ("p", None),
    "p_offset": (")", 0),
    "qrs_onset": ("(", 1),
    "qrs_offset": (")", 1),
    "t_onset": ("(", 2),
    "t_peak": ("t", None),
    "t_offset": (")", 2),
}
MEASUREMENT_LANDMARKS = {key: endpoints for key, endpoints in MEASUREMENTS.items()}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def split_for(record_name: str) -> str:
    digest = hashlib.sha256(f"{DATABASE}:{record_name}".encode()).digest()
    return "development" if digest[0] < 179 else "heldout"


def selected_records(records: list[str], phase: str) -> list[str]:
    members = [record for record in records if split_for(record) == phase]
    ranked = sorted(
        members,
        key=lambda record: hashlib.sha256(
            SAMPLE_RULE.format(phase=phase, record_name=record).encode()
        ).hexdigest(),
    )
    return ranked[: SAMPLE_LIMITS[phase]]


def verify_files(records: list[str]) -> dict:
    sums = {}
    for line in (DATA_DIR / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if len(fields) >= 2:
            sums[fields[-1].lstrip("*")] = fields[0].lower()
    verified, absent_q1c = 0, []
    for record in records:
        for suffix in (".hea", ".dat", ".q1c"):
            name = record + suffix
            path = DATA_DIR / name
            if not path.exists():
                if suffix == ".q1c":
                    absent_q1c.append(record)
                    continue
                raise FileNotFoundError(path)
            expected = sums.get(name)
            if expected is None or sha256(path).lower() != expected:
                raise ValueError(f"Missing or mismatched QTDB checksum: {name}")
            verified += 1
    return {
        "records": len(records),
        "verified_waveform_and_q1c_files": verified,
        "records_without_q1c": absent_q1c,
    }


def _new_reference_beat(onset: int, offset: int) -> dict:
    return {
        "qrs_onset": int(onset),
        "qrs_offset": int(offset),
        **{name: None for name in LANDMARKS if name not in ("qrs_onset", "qrs_offset")},
    }


def parse_q1c(annotation, channel: int) -> tuple[list[dict], int]:
    """Parse standard WFDB wave markers, joining P/T markers to nearest QRS by order."""
    rows = []
    for sample, symbol, num, ann_channel in zip(
        annotation.sample, annotation.symbol, annotation.num, annotation.chan, strict=True
    ):
        if int(ann_channel) != channel:
            continue
        rows.append((int(sample), str(symbol), int(num)))

    qrs = []
    pending_onset = None
    malformed_qrs_boundaries = 0
    for sample, symbol, num in rows:
        if num != 1:
            continue
        if symbol == "(":
            if pending_onset is not None:
                malformed_qrs_boundaries += 1
            pending_onset = sample
        elif symbol == ")":
            if pending_onset is None or sample <= pending_onset:
                malformed_qrs_boundaries += 1
                pending_onset = None
            else:
                qrs.append(_new_reference_beat(pending_onset, sample))
                pending_onset = None
    if pending_onset is not None:
        malformed_qrs_boundaries += 1
    qrs.sort(key=lambda beat: beat["qrs_onset"])

    for sample, symbol, num in rows:
        matched = [
            name
            for name, (expected_symbol, expected_num) in ANNOTATION_LANDMARKS.items()
            if symbol == expected_symbol and (expected_num is None or num == expected_num)
        ]
        if not matched or symbol in ("(", ")") and num == 1:
            continue
        for name in matched:
            if name in ("p_onset", "p_peak", "p_offset"):
                candidates = [beat for beat in qrs if beat["qrs_onset"] >= sample]
                beat = min(candidates, key=lambda item: item["qrs_onset"]) if candidates else None
            elif name in ("t_onset", "t_peak", "t_offset"):
                candidates = [beat for beat in qrs if beat["qrs_offset"] <= sample]
                beat = max(candidates, key=lambda item: item["qrs_offset"]) if candidates else None
            else:
                beat = next(
                    (item for item in qrs if item["qrs_onset"] == sample)
                    if name == "qrs_onset"
                    else (item for item in qrs if item["qrs_offset"] == sample),
                    None,
                )
            if beat is None:
                continue
            if beat[name] is None:
                beat[name] = sample
            elif beat[name] != sample:
                beat[name] = "ambiguous"

    for beat in qrs:
        for name in LANDMARKS:
            if beat[name] == "ambiguous":
                beat[name] = None
    return qrs, malformed_qrs_boundaries


def pair_beats(detections: list[dict], references: list[dict]) -> tuple[dict[int, int], dict]:
    """Pair R samples to containing QRS intervals; resolve duplicate/overlapping candidates."""
    proposals: dict[int, list[tuple[int, int]]] = defaultdict(list)
    outside_selected_scope = 0
    ambiguous_overlaps = 0
    duplicate_detections = 0
    tied_duplicate_detections = 0
    for detection_index, detection in enumerate(detections):
        sample = int(detection["sample_index"])
        candidate_ids = [
            ref_index
            for ref_index, reference in enumerate(references)
            if reference["qrs_onset"] <= sample <= reference["qrs_offset"]
        ]
        if not candidate_ids:
            outside_selected_scope += 1
            continue
        distances = {
            ref_index: abs(
                sample - (references[ref_index]["qrs_onset"] + references[ref_index]["qrs_offset"]) / 2
            )
            for ref_index in candidate_ids
        }
        best_distance = min(distances.values())
        best = [ref_index for ref_index, distance in distances.items() if distance == best_distance]
        if len(best) != 1:
            ambiguous_overlaps += 1
            continue
        ref_index = best[0]
        midpoint_distance = round(distances[ref_index] * 2)
        proposals[ref_index].append((detection_index, midpoint_distance))

    pairs = {}
    for ref_index, candidates in proposals.items():
        best_distance = min(distance for _, distance in candidates)
        winners = [detection_index for detection_index, distance in candidates if distance == best_distance]
        if len(winners) == 1:
            pairs[ref_index] = winners[0]
            duplicate_detections += len(candidates) - 1
        else:
            tied_duplicate_detections += len(winners)
            duplicate_detections += len(candidates) - len(winners)
    return pairs, {
        "reference_qrs_beats": len(references),
        "matched_beats": len(pairs),
        "unmatched_reference_beats": len(references) - len(pairs),
        "qualified_r_detections": len(detections),
        "detections_outside_selected_q1c_scope": outside_selected_scope,
        "duplicate_detections_inside_annotated_qrs": duplicate_detections,
        "tied_duplicate_detections_unmatched": tied_duplicate_detections,
        "ambiguous_overlapping_qrs_matches": ambiguous_overlaps,
    }


def _metric_counter() -> dict:
    return {
        "eligible_annotations": 0,
        "matched_reference_annotations": 0,
        "qualified_predictions": 0,
        "unavailable_predictions": 0,
        "unmatched_reference_annotations": 0,
        "absolute_errors_ms": [],
    }


def _add_landmark_metrics(
    counters: dict, detections: list[dict], references: list[dict], pairs: dict[int, int]
) -> None:
    for ref_index, reference in enumerate(references):
        for name in LANDMARKS:
            ref_sample = reference[name]
            if ref_sample is None:
                continue
            counter = counters[name]
            counter["eligible_annotations"] += 1
            if ref_index not in pairs:
                counter["unmatched_reference_annotations"] += 1
                continue
            counter["matched_reference_annotations"] += 1
            point = detections[pairs[ref_index]]["landmarks"][name]
            if point["status"] != "complete" or point["sample_index"] is None:
                counter["unavailable_predictions"] += 1
                continue
            counter["qualified_predictions"] += 1
            counter["absolute_errors_ms"].append(
                abs(int(point["sample_index"]) - int(ref_sample))
                / detections[pairs[ref_index]]["sampling_rate"]
                * 1000
            )


def _add_measurement_metrics(
    counters: dict, detections: list[dict], references: list[dict], pairs: dict[int, int], fs: float
) -> None:
    for ref_index, reference in enumerate(references):
        for name, (start_key, end_key) in MEASUREMENT_LANDMARKS.items():
            start, end = reference[start_key], reference[end_key]
            if start is None or end is None:
                continue
            counter = counters[name]
            if end <= start:
                counter["invalid_reference_intervals"] += 1
                continue
            counter["eligible_annotations"] += 1
            if ref_index not in pairs:
                counter["unmatched_reference_annotations"] += 1
                continue
            counter["matched_reference_annotations"] += 1
            measurement = detections[pairs[ref_index]]["measurements"][name]
            if measurement["status"] != "complete" or measurement["value_ms"] is None:
                counter["unavailable_predictions"] += 1
                continue
            counter["qualified_predictions"] += 1
            reference_ms = (end - start) / fs * 1000
            counter["absolute_errors_ms"].append(abs(float(measurement["value_ms"]) - reference_ms))


def _finalize_metrics(counters: dict, retain_errors: bool = False) -> dict:
    output = {}
    for name, counter in counters.items():
        errors = np.asarray(counter.pop("absolute_errors_ms"), dtype=float)
        eligible = counter["eligible_annotations"]
        output[name] = {
            **counter,
            "detection_coverage": counter["qualified_predictions"] / eligible if eligible else None,
            "median_absolute_error_ms": float(np.median(errors)) if len(errors) else None,
            "p95_absolute_error_ms": float(np.percentile(errors, 95)) if len(errors) else None,
            "timing_error_count": len(errors),
        }
        if retain_errors:
            output[name]["_errors_ms"] = errors.tolist()
    return output


def _qualified_inputs(raw: np.ndarray, fs: float, channel: str, config: ProcessingConfig):
    """Reproduce only the repository's existing qualified filter/beat path."""
    validity = prepared_validity(raw, source_validity(raw, channel=channel))
    spans = eligible_spans(validity, fs)
    stages = {name: np.full(len(raw), np.nan, dtype=float) for name in ("baseline", "bandpass", "filtered")}
    beats = []
    all_valid = all(interval.state == "observed" for interval in validity.intervals)
    for span in spans:
        try:
            if all_valid:
                prepared, _ = prepare_signal(raw, fs)
                local_stages, _ = filter_signal(prepared, fs, config)
                peaks, _ = detect_r_peaks(local_stages["filtered"], fs)
                local_beats, _, _, _ = segment_beats(local_stages["filtered"], peaks, fs)
            else:
                local_raw = raw[span.start : span.end]
                local_stages, _ = filter_signal(local_raw, fs, config)
                peaks, _ = detect_r_peaks(local_stages["filtered"], fs)
                local_beats, _, _, _ = segment_beats(local_stages["filtered"], peaks, fs)
        except ValueError as exc:
            if "padlen" not in str(exc):
                raise
            span.status = "unavailable"
            span.reasons = ["insufficient_filter_context"]
            span.detail = str(exc)
            continue
        for name, target in stages.items():
            target[span.start : span.end] = local_stages[name]
        for beat in local_beats:
            beat.index = len(beats) + 1
            beat.sample += span.start
            beat.timestamp = beat.sample / fs
            beat.channel = validity.channel
            beat.span_id = span.id
            beats.append(beat)
    return (
        validity,
        spans,
        beats,
        {
            "raw": raw,
            "qualified_baseline": stages["baseline"],
            "qualified_bandpass": stages["bandpass"],
            "qualified_filtered": stages["filtered"],
        },
    )


def _run_channel(record_name: str, channel: int, record, annotation, method="dwt", include_beat_details=False) -> dict:
    fs = float(record.fs)
    lead = (
        str(record.sig_name[channel])
        if record.sig_name and channel < len(record.sig_name)
        else f"channel_{channel}"
    )
    references, malformed = parse_q1c(annotation, channel)
    if not references:
        return {
            "record": record_name,
            "channel_index": channel,
            "lead": lead,
            "sampling_rate": fs,
            "status": "no_q1c_qrs_intervals",
            "qrs_annotation_errors": malformed,
        }

    raw = np.asarray(record.p_signal[:, channel], dtype=float)
    config = ProcessingConfig()
    validity, spans, beats, arrays = _qualified_inputs(raw, fs, lead, config)
    analysis = SimpleNamespace(
        summary=SimpleNamespace(
            sampling_rate=fs,
            duration=(len(raw) - 1) / fs,
            samples=len(raw),
        ),
        data_validity=validity,
        qualified=SimpleNamespace(spans=spans, beats=beats),
        revision=f"{record_name}:{channel}:{fs}",
    )
    analysis.import_configuration = ConfirmedImport(
        source_validity=source_validity(raw, channel=lead),
        selected_signal_column=lead,
        selected_time_column=None,
        sampling_rate=fs,
        sampling_rate_source="file_metadata",
        signal_units=(record.units[channel] if record.units and channel < len(record.units) else "mV"),
        time_units=None,
        duration=analysis.summary.duration,
    )
    region_start = max(0.0, np.nextafter(min(beat["qrs_onset"] for beat in references) / fs, -np.inf))
    region_end = min(
        analysis.summary.duration,
        np.nextafter(max(beat["qrs_offset"] for beat in references) / fs, np.inf),
    )
    result = delineate_region(record_name, analysis, arrays, region_start, region_end, method=method)
    delineated = {beat["beat_index"]: beat for beat in result["beats"]}
    detections = []
    for beat in beats:
        detection = delineated.get(beat.index, {"beat_index": beat.index, "sample_index": beat.sample})
        detection["sampling_rate"] = fs
        detections.append(detection)
    pairs, pair_counts = pair_beats(detections, references)
    counters = {name: _metric_counter() for name in LANDMARKS}
    counters.update({name: {**_metric_counter(), "invalid_reference_intervals": 0} for name in MEASUREMENTS})
    _add_landmark_metrics(counters, detections, references, pairs)
    _add_measurement_metrics(counters, detections, references, pairs, fs)
    output = {
        "record": record_name,
        "channel_index": channel,
        "lead": lead,
        "sampling_rate": fs,
        "status": "evaluated",
        "qrs_annotation_errors": malformed,
        "r_peak_pairing": pair_counts,
        "qualified_span_count": len(analysis.qualified.spans),
        "excluded_samples": result["coverage"]["excluded_samples"],
        "excluded_sample_reasons": result["reasons"],
        "metrics": _finalize_metrics(counters, retain_errors=True),
        "method_version": result["method_version"],
    }
    if include_beat_details:
        details = []
        landmark_unavailable_reasons = Counter()
        measurement_unavailable_reasons = Counter()
        for ref_index, reference in enumerate(references):
            detection_index = pairs.get(ref_index)
            detection = detections[detection_index] if detection_index is not None else None
            predicted = detection or {}
            landmark_details = {}
            for name in LANDMARKS:
                ref_sample = reference[name]
                point = predicted.get("landmarks", {}).get(name, {})
                pred_sample = point.get("sample_index")
                pred_status = point.get("status", "unavailable")
                pred_reason = point.get("reason", "reference_beat_unmatched" if detection is None else None)
                signed_error_ms = (
                    (int(pred_sample) - int(ref_sample)) / fs * 1000
                    if ref_sample is not None and pred_status == "complete" and pred_sample is not None
                    else None
                )
                landmark_details[name] = {
                    "reference_sample": ref_sample,
                    "prediction_sample": pred_sample,
                    "prediction_status": pred_status,
                    "prediction_reason": pred_reason,
                    "signed_error_ms": signed_error_ms,
                }
                if ref_sample is not None and signed_error_ms is None:
                    landmark_unavailable_reasons[pred_reason or "unavailable_reason_missing"] += 1

            measurement_details = {}
            for name, (start_key, end_key) in MEASUREMENT_LANDMARKS.items():
                start, end = reference[start_key], reference[end_key]
                if start is None or end is None or end <= start:
                    continue
                measurement = predicted.get("measurements", {}).get(name, {})
                value_ms = measurement.get("value_ms")
                status = measurement.get("status", "unavailable")
                reference_ms = (end - start) / fs * 1000
                error_ms = (
                    float(value_ms) - reference_ms
                    if status == "complete" and value_ms is not None
                    else None
                )
                measurement_details[name] = {
                    "reference_ms": reference_ms,
                    "prediction_ms": value_ms,
                    "prediction_status": status,
                    "prediction_reasons": measurement.get(
                        "reasons", ["reference_beat_unmatched"] if detection is None else []
                    ),
                    "signed_error_ms": error_ms,
                }
                if error_ms is None:
                    reasons = measurement.get("reasons", ["reference_beat_unmatched"])
                    measurement_unavailable_reasons.update(reasons or ["unavailable_reason_missing"])

            details.append(
                {
                    "reference_beat_index": ref_index,
                    "reference_qrs_onset": reference["qrs_onset"],
                    "reference_qrs_offset": reference["qrs_offset"],
                    "predicted_r_sample": predicted.get("sample_index"),
                    "r_peak_pair_matched": detection is not None,
                    "landmarks": landmark_details,
                    "measurements": measurement_details,
                }
            )
        output["diagnostics"] = {
            "landmark_unavailable_reasons": dict(sorted(landmark_unavailable_reasons.items())),
            "measurement_unavailable_reasons": dict(sorted(measurement_unavailable_reasons.items())),
        }
        output["beat_details"] = details
    return output


def aggregate_channels(rows: list[dict]) -> dict:
    groups = {"overall": [], "by_lead_and_sampling_rate": {}}
    for row in rows:
        if row["status"] != "evaluated":
            continue
        groups["overall"].append(row)
        key = f"{row['lead']}@{row['sampling_rate']:g}Hz"
        groups["by_lead_and_sampling_rate"].setdefault(key, []).append(row)

    def summarize(items: list[dict]) -> dict:
        summaries = {}
        metric_names = [*LANDMARKS, *MEASUREMENTS]
        for metric in metric_names:
            counters = _metric_counter()
            counters["invalid_reference_intervals"] = 0
            for row in items:
                values = row["metrics"][metric]
                for key in (
                    "eligible_annotations",
                    "matched_reference_annotations",
                    "qualified_predictions",
                    "unavailable_predictions",
                    "unmatched_reference_annotations",
                ):
                    counters[key] += values[key]
                counters["invalid_reference_intervals"] += values.get("invalid_reference_intervals", 0)
                # Pool beat-level errors so the pooled median/p95 are not averages of summaries.
                counters["absolute_errors_ms"].extend(values.get("_errors_ms", []))
            summaries[metric] = _finalize_metrics({metric: counters})[metric]
        return {
            "channels": len(items),
            "records": sorted({row["record"] for row in items}),
            "metrics": summaries,
        }

    output = {"overall": summarize(groups["overall"]), "by_lead_and_sampling_rate": {}}
    for key, values in groups["by_lead_and_sampling_rate"].items():
        output["by_lead_and_sampling_rate"][key] = summarize(values)
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("development", "heldout", "independent"), required=True)
    parser.add_argument(
        "--method",
        choices=(
            "dwt",
            "cwt",
            "prominence",
            "dwt_cwt_onset",
            "dwt_cwt_agreement",
            "dwt_prominence_guarded",
        ),
        default="dwt",
    )
    parser.add_argument("--record-manifest", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--beat-details", action="store_true")
    args = parser.parse_args()

    records = [line.strip() for line in (DATA_DIR / "RECORDS").read_text().splitlines() if line.strip()]
    sampling_rate_counts = Counter(str(wfdb.rdheader(str(DATA_DIR / record)).fs) for record in records)
    dev_records = [record for record in records if split_for(record) == "development"]
    heldout_records = [record for record in records if split_for(record) == "heldout"]
    record_manifest = None
    if args.phase == "independent":
        if args.record_manifest is None:
            parser.error("--phase independent requires --record-manifest")
        manifest_path = args.record_manifest
        if not manifest_path.is_absolute():
            manifest_path = ROOT / manifest_path
        record_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        selected = list(record_manifest.get("independent_records", []))
        if not selected or len(selected) != len(set(selected)):
            parser.error("Independent record manifest must contain unique independent_records")
        if not set(selected) <= set(records):
            parser.error("Independent record manifest names a record outside the QTDB inventory")
    else:
        if args.record_manifest is not None:
            parser.error("--record-manifest is only valid with --phase independent")
        selected = selected_records(records, args.phase)
    file_audit = verify_files(selected)
    output_path = args.output if args.output is not None else OUTPUT_DIR / f"priority4-qtdb-{args.phase}-2026-11-03.json"
    if not output_path.is_absolute():
        output_path = ROOT / output_path
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing evaluation evidence: {output_path}")

    channel_rows, errors = [], []
    started = time.perf_counter()
    for index, record_name in enumerate(selected, start=1):
        started_record = time.perf_counter()
        try:
            header = wfdb.rdheader(str(DATA_DIR / record_name))
            annotation_path = DATA_DIR / f"{record_name}.q1c"
            if not annotation_path.exists():
                errors.append({"record": record_name, "reason": "q1c_unavailable"})
                print(f"{index}/{len(selected)} {record_name}: q1c unavailable", flush=True)
                continue
            signal_record = wfdb.rdrecord(str(DATA_DIR / record_name), physical=True)
            annotation = wfdb.rdann(str(annotation_path.with_suffix("")), "q1c")
            channels = sorted({int(channel) for channel in annotation.chan})
            for channel in channels:
                if channel < 0 or channel >= signal_record.p_signal.shape[1]:
                    errors.append(
                        {"record": record_name, "channel": channel, "reason": "q1c_channel_out_of_range"}
                    )
                    continue
                channel_rows.append(
                    _run_channel(
                        record_name,
                        channel,
                        signal_record,
                        annotation,
                        method=args.method,
                        include_beat_details=args.beat_details,
                    )
                )
            elapsed = time.perf_counter() - started_record
            print(
                f"{index}/{len(selected)} {record_name}: {header.fs:g} Hz, {channels} annotated lead(s), {elapsed:.1f}s",
                flush=True,
            )
        except Exception as exc:  # Keep one malformed record from hiding bounded outcomes.  # noqa: BLE001
            errors.append({"record": record_name, "reason": f"{type(exc).__name__}: {exc}"})
            print(f"{index}/{len(selected)} {record_name}: processing error {type(exc).__name__}", flush=True)

    summary = aggregate_channels(channel_rows)
    for row in channel_rows:
        for metric in row.get("metrics", {}).values():
            metric.pop("_errors_ms", None)
    report = {
        "priority": 4,
        "phase": args.phase,
        "dataset": DATABASE,
        "dataset_source": "https://physionet.org/content/qtdb/1.0.0/",
        "dataset_metadata": {
            "record_count": len(records),
            "q1c_record_count": len(list(DATA_DIR.glob("*.q1c"))),
            "sampling_rate_counts_hz": dict(sorted(sampling_rate_counts.items())),
        },
        "annotation_source": ".q1c annotator 1, second-pass manual annotations for selected beats",
        "split_rule": "SHA256('qtdb-1.0.0:' + canonical_record_name), first digest byte < 179 => development; otherwise heldout",
        "development_records": dev_records,
        "heldout_records": heldout_records,
        "selection_rule": {
            "hash_input": SAMPLE_RULE if record_manifest is None else None,
            "limits": SAMPLE_LIMITS if record_manifest is None else None,
            "selected_records": selected,
            "independent_manifest": str(args.record_manifest) if record_manifest is not None else None,
        },
        "evaluated_records": selected,
        "file_integrity": file_audit,
        "analysis": {
            "method": f"NeuroKit2 ecg_delineate(method='{args.method}'), package pin and method defaults unchanged",
            "r_peaks": "repository preprocessing/filter, production Pan-Tompkins detector, and qualified-span path; no alternate detector",
            "sample_rate_and_lead": "WFDB header sampling rate and q1c annotation channel; no external resampling or lead combination; NeuroKit2 DWT uses its documented internal resampling",
            "reference_to_prediction_matching": "each qualified R sample must lie inclusively within a same-channel q1c QRS onset/offset; overlapping intervals use nearest midpoint; equal ties remain unmatched; duplicate detections per QRS are reduced to the unique nearest midpoint",
            "landmark_association": "P annotations attach to the next q1c QRS onset; T annotations attach to the previous q1c QRS offset; only explicit annotations are eligible",
            "processing_scope": "delineation is restricted to the inclusive selected-q1c QRS time range, with the implementation's one same-span neighboring qualified R beat on each side and validity-span context",
            "selected_beat_scope": "q1c is sparse; qualified detections outside its annotated selected-beat intervals are reported as outside reference scope and are not scored as false positives",
            "excluded_data": "source-invalid, interpolated, missing, unknown, and disjoint spans remain excluded by existing validity contracts",
            "timing_error": "absolute sample-grid timing error divided by original sampling rate; median and 95th percentile are descriptive only",
            "thresholds": (
                "no accuracy threshold; final evaluation uses the separately frozen zero-degradation, "
                "record-cluster non-inferiority criteria"
                if args.phase == "independent"
                else "none defined or evaluated"
            ),
        },
        "method_version": sorted(
            {row.get("method_version") for row in channel_rows if row.get("method_version")}
        ),
        "channel_results": channel_rows,
        "summary": summary,
        "processing_errors": errors,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "source_sha256": {
            str(path.relative_to(ROOT)): sha256(path)
            for path in (
                ROOT / "backend" / "app" / "processing" / "delineation.py",
                ROOT / "backend" / "app" / "processing" / "pipeline.py",
                ROOT / "backend" / "app" / "processing" / "qualified.py",
                ROOT / "backend" / "app" / "processing" / "peaks.py",
                Path(__file__).resolve(),
                PROTOCOL,
                ROOT / "docs" / "priority4" / "priority4-qt-delineation-protocol-addendum.md",
                *([manifest_path] if record_manifest is not None else []),
            )
        },
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"saved {output_path.relative_to(ROOT)}", flush=True)
    print(
        f"processed channels: {len(channel_rows)}; errors: {len(errors)}; {report['elapsed_seconds']:.1f}s",
        flush=True,
    )


if __name__ == "__main__":
    main()
