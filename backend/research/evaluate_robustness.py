"""Independent NSTDB and MIT-BIH arrhythmia stress checks; no quality labels are invented."""

import argparse
import json
from pathlib import Path

import numpy as np
import wfdb
from scipy.stats import spearmanr

from app.models import QualityConfig
from app.quality.features import recording_quality


def summarize(raw, fs):
    quality = recording_quality(raw, fs, config=QualityConfig())
    return {
        "features": {k: v.value for k, v in quality.features.items()},
        "window_features": [{k: v.value for k, v in w.features.items()} for w in quality.windows],
        "quality_probability": quality.quality_probability,
        "model_status": quality.model_status,
    }


def stress(root, output, seconds=120):
    record = wfdb.rdrecord(
        str(root / "mitdb" / "118"), sampfrom=108000, sampto=108000 + seconds * 360, channels=[0]
    )
    clean = record.p_signal[:, 0]
    fs = record.fs
    result = {
        "database": "MIT-BIH Noise Stress Test Database v1.0.0 + MIT-BIH Arrhythmia v1.0.0",
        "clean_record": "118",
        "lead": record.sig_name[0],
        "seconds": seconds,
        "sampling_rate": fs,
        "official_electrode_motion": {},
        "controlled_noise_mixtures": {},
        "trend_statistics": {},
        "arrhythmia_stress": {},
    }
    result["official_electrode_motion"]["clean"] = summarize(clean, fs)
    for suffix, snr in (("24", 24), ("06", 6), ("00", 0), ("_6", -6)):
        noisy = wfdb.rdrecord(
            str(root / "nstdb" / f"118e{suffix}"),
            sampfrom=108000,
            sampto=108000 + seconds * 360,
            channels=[0],
        )
        result["official_electrode_motion"][str(snr)] = summarize(noisy.p_signal[:, 0], noisy.fs)
    for noise_name in ("bw", "ma", "em"):
        noise_record = wfdb.rdrecord(str(root / "nstdb" / noise_name), sampto=len(clean), channels=[0])
        if noise_record.fs != fs:
            raise ValueError("Noise and signal sampling rates must match.")
        noise = noise_record.p_signal[:, 0]
        noise = noise - noise.mean()
        signal_rms = np.sqrt(np.mean((clean - clean.mean()) ** 2))
        noise_rms = np.sqrt(np.mean(noise**2))
        levels = {"clean": summarize(clean, fs)}
        for snr in (24, 6, 0, -6):
            scale = signal_rms / (noise_rms * 10 ** (snr / 20))
            levels[str(snr)] = summarize(clean + scale * noise, fs)
        result["controlled_noise_mixtures"][noise_name] = levels
        trends = {}
        for feature_name in (
            "baseline_wander_ratio",
            "detector_agreement_sqi",
            "spectral_sqi",
            "template_correlation_median",
        ):
            rho = []
            for index in range(len(levels["clean"]["window_features"])):
                values = [v["window_features"][index][feature_name] for v in levels.values()]
                if all(v is not None for v in values) and np.std(values) > 0:
                    rho.append(float(spearmanr([40, 24, 6, 0, -6], values).statistic))
            trends[feature_name] = {
                "paired_windows": len(rho),
                "median_spearman_vs_snr": float(np.median(rho)) if rho else None,
                "fraction_positive": float(np.mean(np.array(rho) > 0)) if rho else None,
                "interpretation": "Higher detector agreement/template consistency often tracks SNR; baseline ratios are expected to increase as baseline-noise SNR falls. Individual metrics are not universal quality orderings.",
            }
        result["trend_statistics"][noise_name] = trends
    for rid in ("118", "119"):
        # Published beat annotations stratify morphology/rhythm; they are NOT acceptability labels.
        rec = wfdb.rdrecord(str(root / "mitdb" / rid), sampto=seconds * 360, channels=[0])
        ann = wfdb.rdann(str(root / "mitdb" / rid), "atr", sampto=seconds * 360)
        symbols, counts = np.unique(ann.symbol, return_counts=True)
        result["arrhythmia_stress"][rid] = {
            "annotation_counts": dict(zip(symbols.tolist(), counts.tolist(), strict=True)),
            "input_sqi": summarize(rec.p_signal[:, 0], rec.fs),
            "interpretation": "Arrhythmia annotations are not noise/quality labels; no rhythm penalty or acceptability target was applied.",
        }
    result["limitations"] = [
        "No quality classifier was trained for this experiment. No probability monotonicity or clinical validation is claimed.",
        "Controlled mixtures use centered whole-interval RMS scaling; this differs from NSTDB's original nst calibration. Official mixtures are reported separately.",
        "Small subset, one lead and limited durations; detector errors can persist even in clean unusual rhythms. Trend statistics are descriptive, not certification.",
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(result["trend_statistics"], indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--seconds", type=int, default=120, choices=range(10, 121))
    args = p.parse_args()
    stress(args.root, args.output, args.seconds)
