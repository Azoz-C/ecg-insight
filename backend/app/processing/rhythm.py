from uuid import uuid4

from app.models import Beat, Event, Quality, RhythmMetrics


def detect_events(beats: list[Beat], rhythm: RhythmMetrics, quality: Quality) -> list[Event]:
    events: list[Event] = []

    def add(kind, start, end, description, measurements, severity="review"):
        events.append(
            Event(
                id=str(uuid4()),
                type=kind,
                start_time=start,
                end_time=end,
                severity=severity,
                confidence="heuristic",
                description=description,
                measurements=measurements,
            )
        )

    for beat in beats:
        rr = beat.previous_rr
        if rr is not None and rhythm.median_rr:
            ratio = rr / rhythm.median_rr
            if ratio < 0.75 or ratio > 1.25 or rr < 250 or rr > 2500:
                kind = "Long RR interval" if ratio > 1 else "Short RR interval"
                beat.flags.append(kind)
                add(
                    kind,
                    max(0, beat.timestamp - rr / 1000),
                    beat.timestamp,
                    "RR interval differs from the recording median; requires review. Missed or extra detections are possible.",
                    {"rr_ms": rr, "median_rr_ms": rhythm.median_rr, "ratio": ratio, "beat_index": beat.index},
                )
        if beat.morphology_similarity is not None and beat.morphology_similarity < 0.8:
            beat.flags.append("Unusual morphology")
            add(
                "Unusual morphology",
                max(0, beat.timestamp - 0.25),
                beat.timestamp + 0.45,
                "Beat shape has reduced correlation with the mean template. This is not a beat classification.",
                {"correlation": beat.morphology_similarity, "beat_index": beat.index},
            )
    if rhythm.cv is not None and rhythm.cv > 0.12 and beats:
        add(
            "Irregular RR pattern",
            beats[0].timestamp,
            beats[-1].timestamp,
            "RR coefficient of variation exceeds the research threshold of 0.12. Timing variation does not establish a disease.",
            {"cv": rhythm.cv},
        )
    if rhythm.mean_hr is not None and beats and (rhythm.mean_hr < 60 or rhythm.mean_hr > 100):
        add(
            "Possible bradycardic rate" if rhythm.mean_hr < 60 else "Possible tachycardic rate",
            beats[0].timestamp,
            beats[-1].timestamp,
            "Mean detected rate is outside 60–100 BPM, a contextual adult resting-rate reference, not a diagnosis.",
            {"mean_hr": rhythm.mean_hr},
            "info",
        )
    for window in quality.windows:
        if window.classification == "requires_review":
            add(
                "Quality model review",
                window.start,
                window.end,
                "Calibrated window model suggests technical-quality review within its validation domain.",
                {"quality_probability": window.quality_probability},
                "warning",
            )
    return sorted(events, key=lambda event: event.start_time)
