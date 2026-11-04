"""The v2 input guard is a synthetic software contract, not accuracy evidence."""

import numpy as np
import pytest

from research.priority6cr.qrs import refine_qrs as refine_qrs_v1
from research.priority6cr.qrs_v2 import refine_qrs as refine_qrs_v2


def inputs():
    signal = np.zeros(1000)
    signal[380:401] = np.linspace(0, 1, 21)
    signal[400:426] = np.linspace(1, 0, 26)
    return signal, {
        "fs": 500,
        "r": 400,
        "onset": 370,
        "offset": 435,
        "span": (0, len(signal)),
        "observed": np.ones(len(signal), dtype=bool),
    }


@pytest.mark.parametrize("imaginary", [0.0, 1.0])
def test_complex_waveform_rejected_even_if_imaginary_part_is_zero(imaginary):
    waveform, kwargs = inputs()
    waveform = waveform.astype(complex) + imaginary * 1j
    with pytest.raises(ValueError, match="real_numeric_signal_required"):
        refine_qrs_v2(waveform, **kwargs)


@pytest.mark.parametrize("waveform", [np.ones(1000, dtype=bool), np.array(["1"] * 1000), np.ones((2, 500))])
def test_non_real_numeric_or_nonvector_waveform_is_rejected(waveform):
    _, kwargs = inputs()
    with pytest.raises(ValueError, match="real_numeric_signal_required"):
        refine_qrs_v2(waveform, **kwargs)


@pytest.mark.parametrize("dtype", [np.float32, np.float64, np.int16])
def test_real_input_produces_exact_v1_result(dtype):
    waveform, kwargs = inputs()
    waveform = waveform.astype(dtype)
    assert refine_qrs_v2(waveform, **kwargs) == refine_qrs_v1(waveform, **kwargs)
