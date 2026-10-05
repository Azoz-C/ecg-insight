"""Frozen count aggregation and cluster bootstrap with generic cluster labels."""
from pathlib import Path

import numpy as np

from research.priority2.evaluation import metrics
from research.validation_v3.contract import file_hash as sha

ROOT = Path(__file__).resolve().parents[3]

def count_metrics(counts: dict) -> dict:
    return {key: metrics(*[counts[k] for k in ("tp", "fp", "fn")])[key]
            for key in ("tp", "fp", "fn", "sensitivity", "ppv", "f1")}

def bootstrap(patient_counts: dict, protocol_hash: str) -> dict:
    patients = sorted(patient_counts)
    seed = int(protocol_hash[:16], 16)
    if not patients:
        return {"patient_ids": [], "patient_count": 0, "seed": seed,
                "seed_derivation": "int(protocol_sha256[:16],16)", "replicates": 10000,
                "resampling_unit": "protocol-declared cluster; all records/channels retained per draw",
                "estimate": {k: {"delta": None, "ci95": [None, None], "finite_replicates": 0}
                             for k in ("sensitivity", "ppv", "f1")},
                "replicate_deltas": {k: [] for k in ("sensitivity", "ppv", "f1")},
                "implementation_sha256": sha(ROOT / "backend/research/validation_v3/statistics.py")}
    rng = np.random.default_rng(seed)
    arrays = {algo: np.asarray([[patient_counts[p][algo][k] for k in ("tp", "fp", "fn")]
                                for p in patients], dtype=np.int64) for algo in ("current", "c03")}
    indices = rng.integers(0, len(patients), size=(10000, len(patients)))
    totals = {algo: arr[indices].sum(axis=1) for algo, arr in arrays.items()}
    def measure(x: np.ndarray, key: str) -> np.ndarray:
        tp, fp, fn = x[:, 0], x[:, 1], x[:, 2]
        den = {"sensitivity": tp + fn, "ppv": tp + fp, "f1": 2 * tp + fp + fn}[key]
        num = 2 * tp if key == "f1" else tp
        return np.divide(num, den, out=np.full(len(tp), np.nan), where=den != 0)
    estimates, replicates = {}, {}
    for key in ("sensitivity", "ppv", "f1"):
        c = measure(totals["c03"], key)
        b = measure(totals["current"], key)
        delta = c - b
        pooled = {algo: count_metrics(dict(zip(("tp", "fp", "fn"), arrays[algo].sum(axis=0))))
                  for algo in arrays}
        point = (pooled["c03"][key] - pooled["current"][key]
                 if pooled["c03"][key] is not None and pooled["current"][key] is not None else None)
        finite = delta[np.isfinite(delta)]
        ci = [float(x) for x in np.percentile(finite, [2.5, 97.5])] if len(finite) == 10000 else [None, None]
        estimates[key] = {"delta": point, "ci95": ci, "finite_replicates": len(finite)}
        replicates[key] = [float(x) if np.isfinite(x) else None for x in delta]
    return {"patient_ids": patients, "patient_count": len(patients), "seed": seed,
            "seed_derivation": "int(protocol_sha256[:16],16)", "replicates": 10000,
            "resampling_unit": "protocol-declared cluster; all records/channels retained per draw",
            "estimate": estimates, "replicate_deltas": replicates,
            "implementation_sha256": sha(ROOT / "backend/research/validation_v3/statistics.py")}
