"""Bounded-memory trace comparison for the Phase 4R execution harness."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterator

import numpy as np

from research.priority2.evaluation import TOLERANCE_SECONDS


def _decision_token(event: dict) -> bytes:
    decision = event.get("decision")
    accepted = event.get("accepted")
    decision_text = "" if decision is None else str(decision)
    accepted_text = "n" if accepted is None else "1" if accepted else "0"
    return (decision_text + "\x1f" + accepted_text + "\n").encode("utf-8")


class DecisionFingerprinter:
    """Keep one count and digest per distinct candidate sample, never per event."""

    def __init__(self) -> None:
        self._rows: dict[int, tuple[int, hashlib._Hash]] = {}
        self.event_count = 0

    def add(self, event: dict) -> None:
        if "sample_local" not in event:
            return
        sample = int(event["sample_local"])
        row = self._rows.get(sample)
        if row is None:
            digest = hashlib.sha256()
            count = 0
        else:
            count, digest = row
        digest.update(_decision_token(event))
        self._rows[sample] = (count + 1, digest)
        self.event_count += 1

    def fingerprints(self) -> dict[int, tuple[int, str]]:
        return {sample: (count, digest.hexdigest())
                for sample, (count, digest) in self._rows.items()}


def differing_samples(
    c03: dict[int, tuple[int, str]], faithful: dict[int, tuple[int, str]]
) -> set[int]:
    return {
        sample for sample in c03.keys() | faithful.keys()
        if c03.get(sample, (0, "")) != faithful.get(sample, (0, ""))
    }


def capture_selected_events(
    events: dict[int, list[dict]],
    selected: set[int],
    *,
    span_index: int,
    start: int,
    end: int,
) -> tuple[DecisionFingerprinter, int]:
    """Return a sink and mutable sequence counter for an exact selective replay."""
    fingerprinter = DecisionFingerprinter()
    sequence = 0

    def sink(event: dict) -> None:
        nonlocal sequence
        fingerprinter.add(event)
        if "sample_local" not in event:
            return
        sample = int(event["sample_local"])
        if sample in selected:
            events.setdefault(sample, []).append({
                **event,
                "sample_global": start + sample,
                "span_start": start,
                "span_end": end,
                "span_index": span_index,
                "decision_sequence": sequence,
            })
        sequence += 1

    return fingerprinter, sink


def changed_decision_rows(
    c03: dict,
    faithful: dict,
    c_score: dict,
    f_score: dict,
    refs: np.ndarray,
    fs: float,
    identity: dict,
    changed_samples_by_span: dict[int, set[int]],
    c_events_by_span: dict[int, dict[int, list[dict]]],
    f_events_by_span: dict[int, dict[int, list[dict]]],
    ref_period_seconds: float = 0.2,
) -> Iterator[dict]:
    """Yield the frozen Phase 4 changed-decision rows from selected trace groups."""
    ce: dict[tuple[int, int], list[dict]] = defaultdict(list)
    fe: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for span_index, selected in changed_samples_by_span.items():
        for sample in selected:
            ce[(span_index, sample)].extend(
                event for event in c_events_by_span.get(span_index, {}).get(sample, [])
                if "accepted" in event
            )
            fe[(span_index, sample)].extend(
                event for event in f_events_by_span.get(span_index, {}).get(sample, [])
                if "accepted" in event
            )

    direct: list[tuple[int, int]] = []
    for key in set(ce) & set(fe):
        for c, f in zip(ce[key], fe[key]):
            if (
                c.get("initial_state_ablation") and c.get("accepted")
                and not f.get("accepted")
                and f.get("decision") == "refractory_rejection"
                and c["energy"] > c["threshold"]
            ):
                direct.append(key)
    anchors = sorted(direct)
    anchor_orders = {
        key: min(
            d["decision_sequence"] for d in ce[key]
            if d.get("initial_state_ablation") and d.get("accepted")
        )
        for key in anchors
    }
    c_only = set(c03["detections"]) - set(faithful["detections"])
    f_only = set(faithful["detections"]) - set(c03["detections"])
    c_match_samples = {
        int(refs[int(i)] + offset) for i, offset in c_score["matches"].items()
    }
    f_match_samples = {
        int(refs[int(i)] + offset) for i, offset in f_score["matches"].items()
    }
    c_fp_samples = set(c_score["fp_samples"])
    f_fp_samples = set(f_score["fp_samples"])
    keys = sorted(
        key for key in set(ce) | set(fe)
        if [(d.get("decision"), d.get("accepted")) for d in ce.get(key, [])]
        != [(d.get("decision"), d.get("accepted")) for d in fe.get(key, [])]
    )
    yielded = False
    for span_index, sample in keys:
        c = ce.get((span_index, sample), [])
        f = fe.get((span_index, sample), [])
        sample_events = c + f
        nearest_index = int(np.argmin(np.abs(refs - sample))) if len(refs) else None
        nearest = int(refs[nearest_index]) if nearest_index is not None else None
        c_reference_matched = nearest_index is not None and str(nearest_index) in c_score["matches"]
        f_reference_matched = nearest_index is not None and str(nearest_index) in f_score["matches"]
        relevant_anchors = [anchor for anchor in anchors if anchor[0] == span_index]
        anchor = min(relevant_anchors, key=anchor_orders.get) if relevant_anchors else None
        direct_here = (span_index, sample) in direct
        change_order = min(d["decision_sequence"] for d in sample_events)
        lineage = (
            "direct_first_qrs_correction" if direct_here else
            "downstream_state_propagation"
            if anchor and change_order >= anchor_orders[anchor] else
            "unexplained"
        )
        yielded = True
        yield {
            **identity,
            "span_index": span_index,
            "candidate_sample": sample,
            "candidate_time_seconds": sample / fs,
            "nearest_reference_sample": nearest,
            "reference_distance_ms": None if nearest is None else (sample - nearest) * 1000 / fs,
            "within_150ms_reference": nearest is not None
            and abs(sample - nearest) <= TOLERANCE_SECONDS * fs,
            "nearest_reference_c03_matched": c_reference_matched,
            "nearest_reference_faithful_matched": f_reference_matched,
            "nearest_reference_eligible": nearest_index in c_score["eligible_reference_indices"]
            if nearest_index is not None else False,
            "nearest_reference_consequence": (
                "faithful_FN_to_C03_TP" if c_reference_matched and not f_reference_matched else
                "C03_FN_from_faithful_TP" if f_reference_matched and not c_reference_matched else
                "both_matched" if c_reference_matched and f_reference_matched else
                "both_unmatched"
            ),
            "prior_accepted_same_span_qrs": any(
                x < sample and x >= sample_events[0]["span_start"] for x in c03["detections"]
            ),
            "initial_last_qrs_ind": c03["initial_states"][span_index].get("last_qrs_sample"),
            "faithful_previous_qrs_local": f[0].get("previous_qrs_local") if f else None,
            "c03_previous_qrs_local": c[0].get("previous_qrs_local") if c else None,
            "faithful_refractory_ok": None if not f else
            sample - f[0]["span_start"] - f[0]["previous_qrs_local"]
            > int(ref_period_seconds * fs),
            "faithful_threshold_ok": None if not f else f[0]["energy"] > f[0]["threshold"],
            "c03_threshold_ok": None if not c else c[0]["energy"] > c[0]["threshold"],
            "faithful_events": f,
            "c03_events": c,
            "faithful_output": sample in faithful["detections"],
            "c03_output": sample in c03["detections"],
            "c03_only_output": sample in c_only,
            "faithful_only_output": sample in f_only,
            "c03_output_consequence": "TP" if sample in c_match_samples else
            "FP" if sample in c_fp_samples else None,
            "faithful_output_consequence": "TP" if sample in f_match_samples else
            "FP" if sample in f_fp_samples else None,
            "lineage": lineage,
            "direct_anchor_sample": anchor[1] if anchor else None,
        }
    if (c_only or f_only) and not yielded:
        yield {
            **identity, "lineage": "unexplained",
            "reason": "output difference without decision trace",
            "c03_only_outputs": sorted(c_only),
            "faithful_only_outputs": sorted(f_only),
        }


def canonical_event_digest(events: list[dict]) -> str:
    digest = hashlib.sha256()
    for event in events:
        digest.update(json.dumps(
            event, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()
