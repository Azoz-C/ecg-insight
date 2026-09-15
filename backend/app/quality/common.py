import numpy as np

from app.models import QualityFeature

FEATURE_VERSION = "ecg-sqi-v2.0"


def feature(value, method, notes=(), components=None):
    valid = value is not None and np.isfinite(value)
    return QualityFeature(
        value=float(value) if valid else None,
        available=bool(valid),
        method=method,
        notes=list(notes),
        components=components or {},
    )


def runs(mask):
    changes = np.diff(np.r_[False, mask, False].astype(int))
    return list(zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1), strict=True))
