import json
import re

from app.models import AssistantContext, AssistantRequest, Region
from app.processing.pipeline import analyze_segment
from app.storage import RecordRow, read_analysis, read_arrays

TIME_RANGE = re.compile(
    r"(?<![\w.\-−])(?:(?P<prefix>from|between)\s+)?(?P<start>[-−]?\d+(?:\.\d+)?)\s*"
    r"(?:seconds?\b\s*|s\b\s*)?(?P<separator>\bto\b|\band\b|[-–—])\s*"
    r"(?P<end>[-−]?\d+(?:\.\d+)?)\s*(?:seconds?|s)\b",
    re.IGNORECASE,
)


class ContextBudgetExceeded(ValueError):
    pass


def enforce_context_budget(context, limit=30000):
    """Keep selected evidence intact; fail closed if that minimum cannot fit."""
    data = context.model_dump(mode="json")

    def fits():
        return len(json.dumps(data, allow_nan=False)) < limit

    if fits():
        return context
    data["context_limits"] += " Recording summaries were reduced to preserve selected evidence."
    for key in ("qdb_window_results", "severe_noise_regions"):
        data["signal_quality"][key] = []
        if key == "qdb_window_results":
            data["signal_quality"]["windows_in_context"] = 0
        if fits():
            return AssistantContext.model_validate(data)
    for key in ("relevant_events", "morphology_metrics", "classifier_results", "rhythm_metrics"):
        data[key] = [] if key == "relevant_events" else {}
        if fits():
            return AssistantContext.model_validate(data)
    raise ContextBudgetExceeded("Selected evidence and essential limitations exceed the context budget.")


def quality_context(quality, origin=0):
    q = quality.model_dump() if hasattr(quality, "model_dump") else quality

    def compact_features(features):
        return {name: {"value": f["value"], "available": f["available"]} for name, f in features.items()}

    separate_keys = (
        "qdb_quality_class",
        "qdb_class_probabilities",
        "qdb_status",
        "challenge2017_noise_probability",
        "challenge2017_noise_threshold",
        "challenge2017_noise_flag",
        "severe_noise_status",
        "combined_review_status",
    )
    staged_windows = q.get("qdb_windows", [])
    regions = q.get("severe_noise_regions", [])

    def separate_result(value):
        return {
            **{key: value.get(key) for key in separate_keys},
            "validity": value.get("validity"),
            "assessment_status": value.get("assessment_status"),
            "assessment_reasons": value.get("assessment_reasons", []),
        }

    return {
        **separate_result(q),
        "schema_version": q.get("schema_version"),
        "provenance_status": q.get("provenance_status"),
        "assessment_coverage_fraction": q.get("assessment_coverage_fraction", 0),
        "stage_a": q.get("stage_a"),
        "region_start": origin + regions[0]["start"] if len(regions) == 1 else None,
        "region_end": origin + regions[0]["end"] if len(regions) == 1 else None,
        "research_status": q.get("research_status", "Research / Experimental"),
        "qdb_window_results": [
            {
                "start": origin + w["start"],
                "end": origin + w["end"],
                **separate_result(w),
                "features": compact_features(w["features"]),
                "region_start": origin + w["severe_noise_region_start"]
                if w.get("severe_noise_region_start") is not None
                else None,
                "region_end": origin + w["severe_noise_region_end"]
                if w.get("severe_noise_region_end") is not None
                else None,
            }
            for w in staged_windows[:20]
        ],
        "severe_noise_regions": [
            {**r, "start": origin + r["start"], "end": origin + r["end"]}
            for r in sorted(regions, key=lambda r: (r["flagged"] is not True, r["start"]))[:20]
        ],
        "severe_noise_analyzed_regions": q.get("severe_noise_analyzed_regions", 0),
        "severe_noise_flagged_regions": q.get("severe_noise_flagged_regions", 0),
        "staged_output_limits": "At most 20 QDB windows and 20 severe-noise regions (flagged first); overall counts include all regions. Region probabilities are contextual to the stated interval, not independent per-window predictions.",
        "quality_probability": q["quality_probability"],
        "classification": q["classification"],
        "model_status": q["model_status"],
        "assessment": q["assessment"],
        "feature_version": q["feature_version"],
        "features": compact_features(q["features"]),
        "config": q["config"],
        "amplitude_check_available": q["amplitude_check_available"],
        "total_windows": len(staged_windows),
        "windows_in_context": min(20, len(staged_windows)),
        "limitations": "Research / Experimental. QDB native class and Challenge noise probability are separate outputs. Challenge ~ is not identical to QDB Class 3; a severe-noise warning NEVER changes the QDB class. No combined probability, universal score or clinical confidence. Short-region estimates are limited/outside the primary duration domain; no flag does not guarantee quality. External severe-noise evidence came from one QDB subject, with many false warnings.",
        "model_metadata": q["model_metadata"],
    }


def build_context(row: RecordRow, request: AssistantRequest) -> AssistantContext:
    analysis = read_analysis(row)
    qualified = analysis.qualified
    # Context is a deliberate schema migration: original values never enter it.
    analysis = analysis.model_copy(
        update={
            "summary": qualified.summary,
            "rhythm": qualified.rhythm,
            "beats": qualified.beats,
            "events": qualified.events,
            "morphology": qualified.morphology,
        }
    )
    prior = {}
    prior_scope = {}
    for turn in reversed(row.conversation):
        refs = turn.get("references", {})
        response = turn.get("response", {})
        if refs.get("revision") != analysis.revision or refs.get("measurement_schema_version") != 2:
            continue
        if response.get("provider") in ("greeting", "safety", "error", "none"):
            continue
        if response.get("answer_kind") in ("conversation", "education", "clarification"):
            continue
        prior = refs
        prior_scope = (response.get("evidence_provenance") or {}).get("scope") or {}
        break
    beat_match = re.search(r"\bbeat\s+(\d+)\b", request.message, re.IGNORECASE)
    index = int(beat_match.group(1)) if beat_match else request.beat_index
    if index is None and re.search(
        r"differs most|most different|least similar", request.message, re.IGNORECASE
    ):
        candidates = [b for b in analysis.beats if b.morphology_similarity is not None]
        if candidates:
            index = min(candidates, key=lambda b: b.morphology_similarity).index
    if index is None and re.search(r"\b(it|that beat|previous beat)\b", request.message, re.IGNORECASE):
        index = prior.get("beat_index")
    selected_beat = next((b for b in analysis.beats if b.index == index), None)
    if index is not None and selected_beat is None:
        raise ValueError("That beat index is outside this recording.")
    ranges = list(
        dict.fromkeys(
            (float(match["start"].replace("−", "-")), float(match["end"].replace("−", "-")))
            for match in TIME_RANGE.finditer(request.message)
            if match["separator"].lower() != "and" or (match["prefix"] or "").lower() == "between"
        )
    )
    region = request.segment
    compare_regions = (request.compare.a, request.compare.b) if request.compare else None
    if len(ranges) == 1 and not compare_regions:
        region = Region(start=ranges[0][0], end=ranges[0][1])
    elif len(ranges) == 2:
        compare_regions = tuple(Region(start=start, end=end) for start, end in ranges)
        region = None
    elif (
        not ranges
        and compare_regions is None
        and prior_scope.get("kind") == "segment_comparison"
        and re.search(
            r"\b(?:(?:those|these|the) two (?:segments|regions|sections)|"
            r"(?:both|either|neither) (?:segments|regions|sections)|segment [ab])\b",
            request.message,
            re.IGNORECASE,
        )
    ):
        compare_regions = tuple(Region(**prior_scope["segments"][key]) for key in ("a", "b"))
        region = None
    if region is None and not compare_regions and re.search(
        r"most noise|noisiest|lowest quality", request.message, re.IGNORECASE
    ):
        scored = [r for r in analysis.quality.severe_noise_regions if r.probability is not None]
        if scored:
            worst = max(scored, key=lambda r: r.probability)
            region = Region(start=worst.start, end=min(worst.end, analysis.summary.duration))
    time_match = re.search(
        r"(?:around|at)\s+(\d+(?:\.\d+)?)\s*(?:s\b|seconds?)", request.message, re.IGNORECASE
    )
    if time_match and region is None and not compare_regions:
        center = float(time_match.group(1))
        if center > analysis.summary.duration:
            raise ValueError("That timestamp is outside this recording.")
        region = Region(start=max(0, center - 2), end=min(analysis.summary.duration, center + 2))
    if (
        region is None
        and not compare_regions
        and selected_beat is None
        and re.search(
            r"\b((?:this|that|the) (?:(?:earlier|previous) )?(?:section|segment|region)|"
            r"compare it|compare with|rest of the recording)\b",
            request.message,
            re.IGNORECASE,
        )
        and prior.get("segment")
    ):
        region = Region(**prior["segment"])
    arrays = read_arrays(row) if region or compare_regions else None
    segment = analyze_segment(analysis, arrays, region, row.units) if region else None
    comparison = None
    if compare_regions:
        comparison = {
            key: analyze_segment(analysis, arrays, selection, row.units).model_dump()
            for key, selection in zip(("a", "b"), compare_regions, strict=True)
        }
    elif beat_match and prior.get("beat_index") and prior["beat_index"] != index:
        previous = next((b for b in analysis.beats if b.index == prior["beat_index"]), None)
        comparison = {
            "previous_beat": previous.model_dump() if previous else None,
            "current_beat": selected_beat.model_dump(),
        }
    events = (
        segment.qualified.events
        if segment
        else [
            e
            for e in analysis.events
            if selected_beat is None or e.start_time <= selected_beat.timestamp <= e.end_time
        ]
    )

    def bounded_segment(value):
        if value is None:
            return None
        result = value.model_dump() if hasattr(value, "model_dump") else value.copy()
        q = result.pop("qualified")
        result.update(
            {
                "beats": q["summary"]["beats"],
                "rhythm": q["rhythm"],
                "events": q["events"],
                "r_peaks": [b["timestamp"] for b in q["beats"]],
                "morphology_similarity": q["morphology_similarity"],
                "mean_r_amplitude": q["mean_r_amplitude"],
                "interpretation": q["interpretation"],
                "data_coverage": q["coverage"],
                "measurement_status": q["measurement_status"],
                "rr_exclusions": q["rr_exclusions"],
            }
        )
        result["r_peaks"] = result["r_peaks"][:100]
        result["events"] = result["events"][:20]
        result["quality"] = quality_context(result["quality"], origin=result["start"])
        for key in ("rr_ms", "rr_times", "rr_valid", "instantaneous_hr"):
            result["rhythm"][key] = result["rhythm"][key][:100]
        return result

    if comparison and "a" in comparison:
        comparison = {key: bounded_segment(value) for key, value in comparison.items()}
    rhythm = analysis.rhythm.model_dump(exclude={"rr_ms", "rr_times", "rr_valid", "instantaneous_hr"})
    return enforce_context_budget(
        AssistantContext(
            data_coverage=qualified.coverage,
            measurement_status=qualified.measurement_status,
            rr_exclusions=qualified.rr_exclusions,
            recording_id=row.id,
            revision=analysis.revision,
            recording_summary=analysis.summary,
            units=row.units,
            processing_config=analysis.processing_config,
            signal_quality=quality_context(analysis.quality),
            rhythm_metrics=rhythm,
            selected_segment=bounded_segment(segment),
            selected_beat=selected_beat,
            comparison=comparison,
            relevant_events=events[:20],
            morphology_metrics=analysis.morphology,
            classifier_results=analysis.classifier,
            context_limits="Only validity-qualified measurements are evidence. Null/unavailable never falls back to original values. Data coverage is sample availability, not ECG quality. RR never crosses excluded data. Disjoint variability is unavailable. At most 20 relevant events and 100 selected RR intervals/peaks. No raw waveform, filenames, or patient identifiers are sent.",
        )
    )
