"""Paired development case accounting using the unchanged Priority #2 comparator."""

import numpy as np

from research.priority2.evaluation import boundary_distance, inside
from research.priority2r.attribution import ReferenceAttributor
from research.priority2r.data import frozen_score


def evaluate(
    traces,
    refs,
    symbols,
    fs,
    flutter,
    spans,
    *,
    context,
    gaps=(),
    frozen_matches=None,
    full_matches=None,
    full_filtered=None,
    real_traces=None,
    full_reference_detail=False,
):
    available = [(trace.offset, trace.offset + len(trace.ecg)) for trace in traces]
    peaks = np.concatenate([trace.final_original for trace in traces]) if traces else np.array([], dtype=int)
    metrics, matches, fp_indices, eligible = frozen_score(refs, peaks, fs, available, flutter)
    frozen_matches = matches if frozen_matches is None else frozen_matches
    full_matches = frozen_matches if full_matches is None else full_matches
    by_span = {trace.offset: ReferenceAttributor(trace) for trace in traces}
    real_by_span = {trace.offset: trace for trace in (real_traces or traces)}
    real_events = {
        offset: {event["candidate_local"]: event for event in trace.refinements}
        for offset, trace in real_by_span.items()
    }
    distance = boundary_distance(refs, gaps) if gaps else np.minimum(refs, context["samples"] - 1 - refs)
    excluded, vf = inside(refs, gaps), inside(refs, flutter)
    span_by_ref = {
        i: span for span in spans for i in np.flatnonzero((refs >= span["start"]) & (refs < span["end"]))
    }
    ref_rows, detection_rows = [], []
    for i, sample in enumerate(refs):
        span = span_by_ref.get(i)
        attr = by_span.get(span["start"]) if span else None
        row = {
            **context,
            "reference_index": i,
            "sample": int(sample),
            "symbol": str(symbols[i]),
            "span_id": span["id"] if span else None,
            "evaluable": i in eligible,
            "excluded": bool(excluded[i]),
            "observed": span is not None,
            "processable": attr is not None,
            "flutter_excluded": bool(vf[i]),
            "new_boundary_distance_samples": int(distance[i]),
            "new_boundary_distance_seconds": float(distance[i] / fs),
            "frozen_matched": i in frozen_matches,
            "full_record_matched": i in full_matches,
            "matched": i in matches,
            "offset_samples": matches.get(i),
            "frozen_offset_samples": frozen_matches.get(i),
            "full_offset_samples": full_matches.get(i),
        }
        if i in eligible:
            detail = attr.reference(int(sample), matches.get(i))
            if full_reference_detail or i not in matches:
                row.update(detail)
            else:
                row["stage"] = "matched"
                event = attr.final_by_peak[int(sample + matches[i] - attr.trace.offset)]
                row.update(
                    {
                        "evidence_candidate_local": event["candidate_local"],
                        "evidence_candidate_original": event["candidate_original"],
                        "candidate_energy": event["energy"],
                        "candidate_threshold": event["threshold"],
                        "refinement_shift_samples": event["displacement_samples"],
                        "refinement_median": event["local_median"],
                        "actual_decision": event["decision"],
                    }
                )
            local = int(sample - attr.trace.offset)
            real = real_by_span[attr.trace.offset]
            row["frozen_threshold_at_reference"] = (
                float(real.arrays["thresholds"][local]) if "thresholds" in real.arrays else None
            )
            row["variant_threshold_at_reference"] = (
                float(attr.trace.arrays["thresholds"][local]) if "thresholds" in attr.trace.arrays else None
            )
            row["previous_reference_samples"] = (
                int(sample - refs[i - 1]) if i - 1 in eligible and span_by_ref.get(i - 1) == span else None
            )
            row["next_reference_samples"] = (
                int(refs[i + 1] - sample) if i + 1 in eligible and span_by_ref.get(i + 1) == span else None
            )
            if i in matches:
                detected = int(sample + matches[i])
                row["detection_sample"] = detected
                row["real_span_display_minus_full_at_detection"] = (
                    float(real.ecg[detected - real.offset] - full_filtered[detected])
                    if full_filtered is not None
                    else None
                )
                candidate = row["evidence_candidate_local"]
                original_event = real_events[real.offset].get(candidate)
                row["candidate_was_frozen_endpoint_rejected"] = bool(
                    original_event and original_event["decision"] == "endpoint_rejection"
                )
                row["frozen_refinement_median"] = original_event["local_median"] if original_event else None
        else:
            row["stage"] = (
                "gap_excluded"
                if excluded[i]
                else "observed_unprocessable"
                if attr is None
                else "flutter_excluded"
            )
        ref_rows.append(row)
    false_set = set(fp_indices)
    for i, peak in enumerate(peaks):
        span = next(span for span in spans if span["start"] <= peak < span["end"])
        attr = by_span[span["start"]]
        event = attr.final_by_peak[int(peak - span["start"])]
        d = (
            int(boundary_distance(np.array([peak]), gaps)[0])
            if gaps
            else min(int(peak), context["samples"] - 1 - int(peak))
        )
        detection_rows.append(
            {
                **context,
                "sample": int(peak),
                "span_id": span["id"],
                "false_positive": i in false_set,
                "flutter_excluded": bool(inside(np.array([peak]), flutter)[0]),
                "new_boundary_distance_samples": d,
                "new_boundary_distance_seconds": d / fs,
                "candidate_local": event["candidate_local"],
                "candidate_original": event["candidate_original"],
                "candidate_energy": event["energy"],
                "threshold": event["threshold"],
                "refinement_shift_samples": event["displacement_samples"],
                "refinement_median": event["local_median"],
                "decision": event["decision"],
                "true_reference_symbol": None,
                "symbol_reason": "unavailable_for_unmatched_detection"
                if i in false_set
                else "see_reference_match",
            }
        )
    summary = {
        **context,
        **metrics,
        "evaluable_references": len(eligible),
        "excluded_references": int(excluded.sum()),
        "unavailable_observed_references": sum(row["stage"] == "observed_unprocessable" for row in ref_rows),
        "flutter_references": sum(row["stage"] == "flutter_excluded" for row in ref_rows),
        "observed_samples": sum(span["end"] - span["start"] for span in spans),
        "processable_samples": sum(b - a for a, b in available),
        "unavailable_observed_samples": sum(
            span["end"] - span["start"] for span in spans if span["start"] not in by_span
        ),
        "lost_matches": sum(i in frozen_matches and i not in matches for i in eligible),
        "gained_matches": sum(i not in frozen_matches and i in matches for i in eligible),
        "shifted_matches": sum(
            i in matches and i in frozen_matches and matches[i] != frozen_matches[i] for i in eligible
        ),
        "lost_vs_full_record": sum(i in full_matches and i not in matches for i in eligible),
        "gained_vs_full_record": sum(i not in full_matches and i in matches for i in eligible),
        "candidate_suppression_events": sum(int((trace.suppressors >= 0).sum()) for trace in traces),
        "endpoint_rejection_events": sum(
            event["decision"] == "endpoint_rejection" for trace in traces for event in trace.refinements
        ),
        "refined_competition_events": sum(
            event["decision"] in {"replace_previous", "competition_rejected"}
            for trace in traces
            for event in trace.refinements
        ),
    }
    assert len(refs) == summary["excluded_references"] + summary["unavailable_observed_references"] + summary[
        "flutter_references"
    ] + len(eligible)
    assert sum(row["evaluable"] and not row["matched"] for row in ref_rows) == metrics["fn"]
    return summary, ref_rows, detection_rows, matches, peaks
