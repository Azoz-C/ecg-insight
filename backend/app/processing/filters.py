import numpy as np
from scipy import signal

from app.models import ProcessingConfig


def filter_signal(raw: np.ndarray, fs: float, config: ProcessingConfig):
    nyquist = fs / 2
    if config.bandpass_enabled and config.highcut >= nyquist:
        raise ValueError("The low-pass cutoff must be below the Nyquist frequency (sampling rate / 2).")
    if config.notch_enabled and config.notch_frequency >= nyquist:
        raise ValueError("Notch frequency must be below the Nyquist frequency.")
    coefficients: dict[str, list] = {}
    baseline = raw.copy()
    if config.baseline_removal:
        sos = signal.butter(2, 0.5, btype="highpass", fs=fs, output="sos")
        baseline = signal.sosfiltfilt(sos, baseline)
        coefficients["baseline_sos"] = sos.tolist()
    bandpass = baseline.copy()
    if config.bandpass_enabled:
        # A bandpass design has 2N poles; forward/backward application squares its magnitude response.
        sos = signal.butter(
            config.filter_order, [config.lowcut, config.highcut], btype="bandpass", fs=fs, output="sos"
        )
        bandpass = signal.sosfiltfilt(sos, bandpass)
        coefficients["bandpass_sos"] = sos.tolist()
    filtered = bandpass.copy()
    if config.notch_enabled:
        b, a = signal.iirnotch(config.notch_frequency, Q=30, fs=fs)
        filtered = signal.filtfilt(b, a, filtered)
        coefficients["notch_b"] = b.tolist()
        coefficients["notch_a"] = a.tolist()
    return {"baseline": baseline, "bandpass": bandpass, "filtered": filtered}, coefficients
