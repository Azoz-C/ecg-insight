"""Reference-selected, same-side, asymmetric truncation diagnostics."""

import argparse
import csv
import gzip
import hashlib

import numpy as np

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from research.priority2.evaluation import score
from research.priority2r.attribution import ReferenceAttributor
from research.priority2r.data import read_known_record
from research.priority2r.trace import trace_detector
from research.priority2r_cycle2.design import CONTEXTS
from research.priority2r_cycle2.freeze import DOCS
from research.priority2r_phase3.common import ROOT, csv_write, digest, read, save

BASE = ROOT / "backend/research/results/priority2r/phase2/baseline"


def select():
    selected = {}
    for path in sorted(BASE.glob("*-references.csv.gz")):
        with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["evaluable"] != "True":
                    continue
                identity = (row["record"], int(row["channel"]), row["symbol"])
                key = (row["record"], int(row["channel"]), row["symbol"], int(row["sample"]))
                rank = hashlib.sha256("|".join(map(str, key)).encode()).hexdigest()
                if identity not in selected or rank < selected[identity][0]:
                    selected[identity] = (rank, row)
    return [value[1] for _, value in sorted(selected.items())]


def run(details_only=False):
    assert (
        digest(DOCS / "cycle2-experiment-plan.json") == read(DOCS / "cycle2-experiment-seal.json")["sha256"]
    )
    chosen = select()
    rows, selection_rows, detector_details = [], [], []
    cache, array_cache = {}, {}
    for pick in chosen:
        record, channel, fs = pick["record"], int(pick["channel"]), float(pick["fs"])
        sample, symbol = int(pick["sample"]), pick["symbol"]
        selection_rows.append(
            {
                "record": record,
                "channel": channel,
                "symbol": symbol,
                "sample": sample,
                "selection_sha256": hashlib.sha256(
                    f"{record}|{channel}|{symbol}|{sample}".encode()
                ).hexdigest(),
            }
        )
        if record not in cache:
            cache[record] = read_known_record("mitdb", record)
        data, refs, _symbols, flutter = cache[record]
        raw = np.asarray(data.p_signal[:, channel], dtype=float)
        n = len(raw)
        cache_key = (record, channel)
        if cache_key not in array_cache:
            with np.load(BASE / f"{record}-{channel}-arrays.npz") as archived:
                array_cache[cache_key] = (
                    archived["display_filtered"].copy(),
                    archived["qrs"].copy(),
                    archived["energy"].copy(),
                )
        full_display, full_qrs, full_energy = array_cache[cache_key]
        for pre in CONTEXTS:
            for post in CONTEXTS:
                start, end = max(0, sample - pre), min(n, sample + post + 1)
                actual_pre, actual_post = sample - start, end - sample - 1
                base_row = {
                    "record": record,
                    "channel": channel,
                    "lead": pick["lead"],
                    "symbol": symbol,
                    "sample": sample,
                    "requested_pre_samples": pre,
                    "requested_post_samples": post,
                    "actual_pre_samples": actual_pre,
                    "actual_post_samples": actual_post,
                    "total_samples": end - start,
                    "original_start": start,
                    "original_end": end,
                    "span_id": f"{start}:{end}",
                    "data_role": "MIT-BIH exposed development",
                }
                segment = raw[start:end]
                try:
                    stages, _ = filter_signal(segment, fs, ProcessingConfig())
                except ValueError as exc:
                    if "padlen" not in str(exc):
                        raise
                    rows.append(
                        {
                            **base_row,
                            "filter_processable": False,
                            "detector_available": False,
                            "unavailable_reason": "insufficient_filter_context",
                        }
                    )
                    continue
                trace = trace_detector(stages["filtered"], fs, offset=start)
                result, matches, _fp, _eligible = score(
                    refs, trace.final_original, fs, [(start, end)], flutter
                )
                target_index = int(pick["reference_index"])
                target_matched = target_index in matches
                attribution = ReferenceAttributor(trace).reference(sample, matches.get(target_index))
                ref_local = sample - start
                local_candidates = trace.candidate_rows()
                near_candidates = [
                    x
                    for x in local_candidates
                    if abs(int(x["candidate_local"]) - ref_local) <= round(0.15 * fs)
                ]
                detector_details.append(
                    {
                        **base_row,
                        "raw_local_maxima_within_150ms": len(near_candidates),
                        "distance_kept_local_maxima_within_150ms": sum(
                            bool(x["distance_kept"]) for x in near_candidates
                        ),
                        "above_threshold_local_maxima_within_150ms": sum(
                            bool(x["above_threshold"]) and bool(x["distance_kept"]) for x in near_candidates
                        ),
                        "nearest_candidate_sample": attribution["evidence_candidate_original"],
                        "nearest_candidate_energy": attribution["candidate_energy"],
                        "nearest_candidate_threshold": attribution["candidate_threshold"],
                        "nearest_candidate_energy_threshold_ratio": attribution["energy_threshold_ratio"],
                        "refined_peak_sample": attribution["refined_sample"],
                        "refinement_shift_samples": attribution["refinement_shift_samples"],
                        "actual_decision": attribution["actual_decision"],
                        "endpoint_condition": attribution.get("endpoint_condition"),
                        "target_matched": target_matched,
                        "timing_offset_samples": matches.get(target_index),
                        "timing_offset_ms": matches.get(target_index) * 1000 / fs if target_matched else None,
                        "returned_detections_within_150ms": int(
                            np.sum(np.abs(trace.final_original - sample) <= 0.15 * fs)
                        ),
                        "reference_labels_passed_to_detector": False,
                        "opposite_span_samples_read": False,
                    }
                )
                display_delta = stages["filtered"] - full_display[start:end]
                qrs_delta = trace.arrays["qrs"] - full_qrs[start:end]
                energy_delta = trace.arrays["energy"] - full_energy[start:end]
                b = next((x for x in trace.blocks if x["start_local"] <= ref_local < x["end_local"]), None)
                qlo, qhi = (
                    max(0, ref_local - round(0.1 * fs)),
                    min(len(segment), ref_local + round(0.1 * fs) + 1),
                )
                elo, ehi = (
                    max(0, ref_local - round(0.25 * fs)),
                    min(len(segment), ref_local + round(0.25 * fs) + 1),
                )
                rows.append(
                    {
                        **base_row,
                        "filter_processable": True,
                        "detector_available": True,
                        "unavailable_reason": None,
                        "target_matched": target_matched,
                        "target_offset_samples": matches.get(target_index),
                        "tp": result["tp"],
                        "fp": result["fp"],
                        "fn": result["fn"],
                        "target_stage": attribution["stage"],
                        "target_nearest_energy_max_250ms": float(
                            np.max(
                                trace.arrays["energy"][
                                    max(0, ref_local - round(0.25 * fs)) : min(
                                        len(segment), ref_local + round(0.25 * fs) + 1
                                    )
                                ]
                            )
                        ),
                        "target_local_candidate_energy": attribution["candidate_energy"],
                        "target_threshold": attribution["candidate_threshold"],
                        "threshold_support_start": b["support_start_original"] if b else None,
                        "threshold_support_end": b["support_end_original"] if b else None,
                        "threshold_support_samples": b["support_samples"] if b else None,
                        "threshold_support_duration_seconds": b["support_samples"] / fs if b else None,
                        "display_filter_abs_delta_at_reference": float(abs(display_delta[ref_local])),
                        "display_filter_abs_delta_window_max": float(np.max(np.abs(display_delta[qlo:qhi]))),
                        "detector_qrs_abs_delta_at_reference": float(abs(qrs_delta[ref_local])),
                        "detector_qrs_abs_delta_window_max": float(np.max(np.abs(qrs_delta[qlo:qhi]))),
                        "energy_abs_delta_at_reference": float(abs(energy_delta[ref_local])),
                        "energy_abs_delta_window_max": float(np.max(np.abs(energy_delta[elo:ehi]))),
                        "baseline_full_record_matched": None,
                        "opposite_side_data_accessed": False,
                        "oracle_input_to_inference": False,
                    }
                )
    csv_write(DOCS / "boundary-context-detector-details.csv", detector_details)
    if details_only:
        print({"detector_detail_rows": len(detector_details)}, flush=True)
        return
    csv_write(DOCS / "boundary-context-selection.csv", selection_rows)
    csv_write(DOCS / "boundary-context-results.csv", rows)
    summary = {
        "status": "passed",
        "selected_reference_strata": len(chosen),
        "context_pairs_per_stratum": len(CONTEXTS) ** 2,
        "rows": len(rows),
        "context_lengths_samples": list(CONTEXTS),
        "sampling": "Lowest SHA-256 of record/channel/symbol/original sample per eligible stratum",
        "outcome_blind_selection": True,
        "annotation_labels_not_passed_to_filter_or_detector": True,
        "same_side_only": True,
        "opposite_side_oracle_used": False,
        "parameters_tuned": False,
        "data_role": "Exposed development; no population or safety inference",
    }
    save(DOCS / "boundary-context-complete.json", summary)
    print(summary, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--details-only", action="store_true")
    run(parser.parse_args().details_only)
