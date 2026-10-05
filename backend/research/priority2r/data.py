"""Closed development-data allowlist and a span-only research adapter."""

import numpy as np

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from research.priority2.evaluation import score as frozen_score  # noqa: F401 -- canonical comparator export
from research.priority2.run import read_record
from research.priority2r.phase1 import DOCS, read
from research.priority2r.trace import trace_detector


def read_known_record(database, record):
    inventory = read(DOCS / "channel-inventory.json")
    allowed = {(row["database"], row["record"]) for row in inventory}
    if database not in {"mitdb", "nstdb"} or (database, record) not in allowed:
        raise ValueError("Validation quarantine: requested record is outside frozen development inventory")
    return read_record(database, record)


def observed_traces(raw, fs, spans, config=None):
    """Filter/detect each supplied observed span independently, preserving coordinates.

    Spans are supplied from frozen Priority #1 validity, never inferred from quality.
    The inference API has no reference, record identity or diagnostic-oracle argument.
    """
    previous_end = 0
    traces, unavailable = [], []
    for start, end in spans:
        if not 0 <= previous_end <= start < end <= len(raw):
            raise ValueError("Invalid observed-span coordinates")
        previous_end = end
        local = np.asarray(raw[start:end], dtype=float)
        if not np.isfinite(local).all():
            raise ValueError("Observed span contains excluded/nonfinite samples")
        try:
            stages, _ = filter_signal(local, fs, ProcessingConfig())
            traces.append(trace_detector(stages["filtered"], fs, offset=int(start), config=config))
        except ValueError as exc:
            if "padlen" not in str(exc):
                raise
            unavailable.append({"start": start, "end": end, "reason": "insufficient_filter_context"})
    return traces, unavailable
