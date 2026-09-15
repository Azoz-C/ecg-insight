from fractions import Fraction

import numpy as np
from scipy.signal import resample_poly


def resample_for_model(samples: np.ndarray, source_fs: float, target_fs: float) -> np.ndarray:
    """Anti-aliased rational resampling. Model-specific normalization belongs to the model adapter."""
    if source_fs <= 0 or target_fs <= 0:
        raise ValueError("Sampling rates must be positive.")
    ratio = Fraction(target_fs / source_fs).limit_denominator(10000)
    return resample_poly(samples, ratio.numerator, ratio.denominator)
