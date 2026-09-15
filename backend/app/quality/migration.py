from uuid import uuid4

from app.models import Event
from app.quality.features import recording_quality


def replace_quality(analysis, raw, config=None):
    analysis.quality = recording_quality(raw, analysis.summary.sampling_rate, config=config)
    analysis.summary.quality_score = analysis.quality.score
    analysis.summary.quality_label = analysis.quality.label
    analysis.events = [e for e in analysis.events if e.type not in ("Signal noise", "Quality model review")]
    for window in analysis.quality.windows:
        if window.classification == "requires_review":
            analysis.events.append(
                Event(
                    id=str(uuid4()),
                    type="Quality model review",
                    start_time=window.start,
                    end_time=window.end,
                    severity="review",
                    confidence="calibrated_research",
                    description="Technical acceptability review under the model's validation criteria; not medical reliability.",
                    measurements={"quality_probability": window.quality_probability},
                )
            )
    analysis.events.sort(key=lambda e: e.start_time)
    analysis.summary.flags = len(analysis.events)
    analysis.warnings = [
        w
        for w in analysis.warnings
        if not w.startswith(("Signal quality is poor", "The ECG signal appears clipped"))
    ]
    analysis.revision = str(uuid4())
    return analysis
