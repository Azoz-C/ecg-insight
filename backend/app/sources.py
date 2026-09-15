from typing import Protocol

import numpy as np


class ECGDataSource(Protocol):
    def read(self) -> tuple[np.ndarray, float]: ...


class UploadedFileSource:
    def __init__(self, values: np.ndarray, fs: float):
        self.values, self.fs = values, fs

    def read(self) -> tuple[np.ndarray, float]:
        return self.values.copy(), self.fs


class SyntheticSource:
    def __init__(self, duration=60.0, fs=250.0, bpm=72.0, demo=True, seed=42):
        self.duration, self.fs, self.bpm, self.demo, self.seed = duration, fs, bpm, demo, seed

    def read(self) -> tuple[np.ndarray, float]:
        t = np.arange(0, self.duration, 1 / self.fs)
        ecg = np.zeros_like(t)
        rng = np.random.default_rng(self.seed)
        beat = 0.7
        while beat < self.duration - 0.5:
            for amplitude, center, width in [
                (0.12, -0.18, 0.035),
                (-0.16, -0.04, 0.012),
                (1.05, 0, 0.012),
                (-0.24, 0.035, 0.014),
                (0.28, 0.24, 0.06),
            ]:
                ecg += amplitude * np.exp(-0.5 * ((t - beat - center) / width) ** 2)
            interval = 60 / self.bpm
            if self.demo:
                interval += 0.035 * np.sin(beat * 0.7)
                if 23 < beat < 24:
                    interval *= 1.65
                if 41 < beat < 42:
                    interval *= 0.68
            beat += interval
        ecg += 0.045 * np.sin(2 * np.pi * 0.22 * t) + rng.normal(0, 0.008, len(t))
        if self.demo:
            ecg += 0.018 * np.sin(2 * np.pi * 50 * t)
            mask = (t > 43) & (t < 47)
            ecg[mask] += rng.normal(0, 0.12, int(mask.sum()))
        return ecg, self.fs


class FutureBluetoothSource:
    def read(self) -> tuple[np.ndarray, float]:
        raise NotImplementedError("Live ECG acquisition support is under development.")
