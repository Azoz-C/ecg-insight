"""Cache-only Step 3 diagnostics. Run from backend: python -m research.step3_qdb_failure_analysis.

No fitting, feature extraction, detector execution, or changes to earlier artifacts.
Only step3-* outputs may be written. Inference discrepancies abort the analysis.
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
REPORTS = BASE / "reports"
MODEL = BASE / "models/butqdb-sqi-v2-research.json"
SOURCE = BASE / "models/butqdb-sqi-v2-research.features.csv"
CACHE = REPORTS / "step2-noise-stress-predictions.jsonl"
SNRS = (24, 18, 12, 6, 0, -6)
ARTIFACTS = ("bw", "ma", "em")
CONDITIONS = ["original"] + [f"{n}_{s}" for n in ARTIFACTS for s in SNRS]
TOLERANCE = 1e-12


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean(v) for v in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    return value


def output(name):
    require(name.startswith("step3-"), "Only Step-3 outputs are allowed.")
    return REPORTS / name


def save_json(name, value):
    output(name).write_text(json.dumps(clean(value), indent=2, allow_nan=False) + "\n", encoding="utf-8")


def save_csv(name, frame):
    frame.to_csv(output(name), index=False, float_format="%.17g")


def protected_hashes():
    skipped = {
        ".git",
        ".venv",
        "node_modules",
        ".next",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".runtime",
        "training",
        "training2",
        "training3",
        "training4",
    }
    paths = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in skipped)
        for name in sorted(files):
            if not name.startswith(("step3-", "step3_", "test_step3")) and not name.endswith(".pyc"):
                paths.append(Path(folder) / name)
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}


def manual_inference(row, model):
    """Independent scalar implementation: no runtime/training transform or softmax helper."""
    values, missing = [], []
    for name, median in zip(model["feature_list"], model["imputation_medians"], strict=True):
        value = row.get(name)
        absent = value is None or not math.isfinite(float(value))
        values.append(float(median if absent else value))
        missing.append(float(absent))
    expanded = values + missing
    z = [(v - mean) / scale for v, mean, scale in zip(expanded, model["means"], model["scales"], strict=True)]
    logits = [
        math.fsum(a * b for a, b in zip(z, co, strict=True)) + intercept
        for co, intercept in zip(model["coefficients"], model["intercepts"], strict=True)
    ]
    scaled = [v / model["temperature"] for v in logits]
    exponentials = [math.exp(v - max(scaled)) for v in scaled]
    probabilities = [v / math.fsum(exponentials) for v in exponentials]
    return np.asarray(z), np.asarray(logits), np.asarray(probabilities)


def feature_space(frame, model):
    x = frame[model["feature_list"]].to_numpy(float)
    missing = ~np.isfinite(x)
    expanded = np.concatenate((np.where(missing, model["imputation_medians"], x), missing), axis=1)
    z = (expanded - model["means"]) / model["scales"]
    contributions = z[:, None, :] * np.asarray(model["coefficients"])[None, :, :]
    logits = contributions.sum(axis=2) + model["intercepts"]
    return expanded, z, contributions, logits


def softmax(logits, temperature=1.0):
    scaled = logits / temperature
    e = np.exp(scaled - scaled.max(axis=1, keepdims=True))
    return e / e.sum(axis=1, keepdims=True)


def load_step2(path=CACHE):
    rows, segments = [], []
    with Path(path).open(encoding="utf-8") as stream:
        for line in stream:
            p = json.loads(line)
            condition = "original" if p["noise_type"] == "original" else f"{p['noise_type']}_{p['snr_db']}"
            meta = {k: p[k] for k in ("segment_id", "subject_id", "record_id", "noise_type", "snr_db")}
            meta["condition"] = condition
            segments.append(
                meta
                | {
                    k: p["metrics"][k]
                    for k in ("f1", "sensitivity", "ppv", "challenge_probability", "challenge_warning")
                }
            )
            for i, w in enumerate(p["qdb_native_windows"]):
                require(w["start"] == i * 10 and w["end"] == (i + 1) * 10, "Non-native window.")
                rows.append(
                    meta
                    | {
                        "window_index": i,
                        "window_id": f"{p['segment_id']}:{i}",
                        "window_start_seconds": w["start"],
                        "qdb_class": w["qdb_quality_class"],
                    }
                    | {f"p{c}": w["qdb_class_probabilities"][f"class_{c}"] for c in (1, 2, 3)}
                    | {k: f["value"] if f["available"] else np.nan for k, f in w["features"].items()}
                )
    windows = pd.DataFrame(rows).sort_values(["condition", "window_id"]).reset_index(drop=True)
    segments = pd.DataFrame(segments).sort_values(["condition", "segment_id"]).reset_index(drop=True)
    require(not windows.duplicated(["condition", "window_id"]).any(), "Duplicate cached window.")
    require(not segments.duplicated(["condition", "segment_id"]).any(), "Duplicate cached segment.")
    require(len(segments) == 2736 and len(windows) == 8208, "Incomplete Step-2 cache.")
    require(set(windows.condition) == set(CONDITIONS), "Wrong Step-2 conditions.")
    originals = set(windows.loc[windows.condition == "original", "window_id"])
    require(len(originals) == 432 and windows.subject_id.nunique() == 47, "Wrong independent coverage.")
    for _, group in windows.groupby("condition"):
        require(set(group.window_id) == originals, "Unpaired Step-2 coverage.")
    require(segments.record_id.nunique() == 48, "Wrong recording coverage.")
    return windows, segments


def load_source(model):
    require(digest(SOURCE) == model["metadata"]["feature_file_sha256"], "Source feature hash mismatch.")
    meta = read(SOURCE.with_suffix(".metadata.json"))
    require(digest(SOURCE) == meta["feature_file_sha256"], "Source metadata mismatch.")
    audit = read(REPORTS / "butqdb-label-audit.json")
    require(
        digest(REPORTS / "butqdb-label-audit.json") == model["metadata"]["label_audit_sha256"],
        "Label provenance changed.",
    )
    split = read(REPORTS / "butqdb-split-audit.json")
    require(split == model["metadata"]["split_audit"], "Frozen split mismatch.")
    frame = pd.read_csv(SOURCE, dtype={"subject_id": str, "recording_id": str}, float_precision="round_trip")
    require(len(frame) == meta["row_count"] and frame.input_finite.all(), "Unexpected source exclusions.")
    require(
        set(frame.dataset_source) == {"BUT_QDB"} and set(frame.quality_class) == {1, 2, 3},
        "Incorrect source labels/dataset.",
    )
    require((frame.end_sample - frame.start_sample == 10000).all(), "Wrong source window duration.")
    require(not frame.duplicated(["recording_id", "start_sample"]).any(), "Duplicate source window.")
    mapping = {}
    for partition, info in split["partitions"].items():
        for subject in info["subjects"]:
            require(subject not in mapping, "Source subject leakage.")
            mapping[subject] = partition
    frame["partition"] = frame.subject_id.map(mapping)
    require(frame.partition.notna().all(), "Unmapped source subject.")
    for partition, info in split["partitions"].items():
        group = frame[frame.partition == partition]
        require(len(group) == info["window_count"], "Partition row mismatch.")
        require(
            {str(c): int((group.quality_class == c).sum()) for c in (1, 2, 3)} == info["class_distribution"],
            "Partition class mismatch.",
        )
    for record in audit["records"]:
        group = frame[frame.recording_id == record["recording_id"]]
        for c in (1, 2, 3):
            require(
                int((group.quality_class == c).sum()) == record["class_window_counts"].get(str(c), 0),
                "Source labels disagree with original record audit.",
            )
    return frame, split, audit


def parity_gate(windows, source, model):
    from app.quality.inference import frozen_probabilities, research_model_state

    runtime = research_model_state("qdb")
    require(runtime == model, "Runtime artifact differs from directly read JSON.")
    require(model["classes"] == [1, 2, 3] and model["temperature"] > 0, "Invalid model schema.")
    expanded_names = model["feature_list"] + [f"{n}__missing" for n in model["feature_list"]]
    require(
        np.asarray(model["coefficients"]).shape == (3, len(expanded_names)), "Feature order/size mismatch."
    )
    selected = []
    for condition in ("original", "ma_-6", "em_-6", "bw_-6"):
        group = windows[windows.condition == condition]
        for i in (0, len(group) // 2, len(group) - 1):
            row = group.iloc[i]
            selected.append((condition, row.window_id, row, row[["p1", "p2", "p3"]].to_numpy(float)))
    for c in (1, 2, 3):
        group = source[source.quality_class == c].sort_values(["recording_id", "start_sample"])
        for i in (0, len(group) // 2, len(group) - 1):
            row = group.iloc[i]
            selected.append((f"native_class_{c}", f"{row.recording_id}:{row.start_sample}", row, None))
    # Validate every imputation/indicator position, including absent keys and nonfinite input.
    seed = windows[windows.condition == "original"].iloc[0].to_dict()
    for i, name in enumerate(model["feature_list"]):
        row = dict(seed)
        row[name] = (None, float("nan"), float("inf"))[i % 3]
        if i % 4 == 0:
            row.pop(name)
        selected.append(("synthetic_missingness_probe", name, row, None))
    results = []
    for group, identity, row, cached in selected:
        row = dict(row)
        z, logits, p = manual_inference(row, model)
        actual = frozen_probabilities(runtime, [row])[0]
        _, vector_z, _, vector_logits = feature_space(
            pd.DataFrame([row]).reindex(columns=model["feature_list"]), model
        )
        errors = {
            "runtime_probability_error": float(np.max(np.abs(p - actual))),
            "standardization_error": float(np.max(np.abs(z - vector_z[0]))),
            "raw_logit_error": float(np.max(np.abs(logits - vector_logits[0]))),
        }
        if cached is not None:
            errors["cached_probability_error"] = float(np.max(np.abs(p - cached)))
        require(
            max(errors.values()) < TOLERANCE, f"STOP: inference discrepancy at {group}/{identity}: {errors}"
        )
        require(int(p.argmax()) == int(actual.argmax()), "STOP: argmax discrepancy.")
        results.append({"group": group, "sample": identity, **errors})
    return {
        "passed": True,
        "absolute_tolerance": TOLERANCE,
        "relative_tolerance": 0,
        "runtime_calls": len(results),
        "representative_samples_and_probes": results,
        "feature_order": expanded_names,
        "max_error": max(max(v for k, v in row.items() if k.endswith("error")) for row in results),
        "exact_json_state_equality": True,
        "scope": "Cached native features through the actual application frozen inference; no waveform extraction replay.",
    }


def stats(values):
    values = np.asarray(values, float)
    values = values[np.isfinite(values)]
    if len(values) == 0:
        return {"n": 0, "median": None, "q25": None, "q75": None, "min": None, "max": None}
    return {
        "n": len(values),
        "median": float(np.median(values)),
        "q25": float(np.quantile(values, 0.25)),
        "q75": float(np.quantile(values, 0.75)),
        "min": float(values.min()),
        "max": float(values.max()),
    }


def rho(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    valid = np.isfinite(x) & np.isfinite(y)
    if valid.sum() < 3 or np.unique(x[valid]).size < 2 or np.unique(y[valid]).size < 2:
        return np.nan
    return float(spearmanr(x[valid], y[valid]).statistic)


def transitions(windows):
    original = windows[windows.condition == "original"][["window_id", "qdb_class"]]
    paired = windows[windows.condition != "original"].merge(
        original, on="window_id", suffixes=("", "_original"), validate="many_to_one"
    )
    rows = []
    for condition, group in paired.groupby("condition"):
        for a in (1, 2, 3):
            for b in (1, 2, 3):
                event = (group.qdb_class_original == a) & (group.qdb_class == b)
                subject_rates = group.assign(event=event).groupby("subject_id").event.mean()
                denominator = int((group.qdb_class_original == a).sum())
                rows.append(
                    {
                        "condition": condition,
                        "noise_type": group.noise_type.iloc[0],
                        "snr_db": group.snr_db.iloc[0],
                        "original_class": a,
                        "stressed_class": b,
                        "count": int(event.sum()),
                        "windows": len(group),
                        "original_class_windows": denominator,
                        "fraction_all_windows": float(event.mean()),
                        "fraction_given_original_class": float(event.sum() / denominator)
                        if denominator
                        else np.nan,
                        "subject_equal_weight_fraction": float(subject_rates.mean()),
                    }
                )
    result = pd.DataFrame(rows)
    require((result.groupby("condition")["count"].sum() == 432).all(), "Transition counting mismatch.")
    return result


def coefficients_table(model):
    names = model["feature_list"]
    expanded = names + [f"{n}__missing" for n in names]
    co = np.asarray(model["coefficients"])
    return pd.DataFrame(
        {
            "feature_index": range(len(expanded)),
            "feature": expanded,
            "kind": ["SQI"] * len(names) + ["missing_indicator"] * len(names),
            "imputation_median": model["imputation_medians"] + [np.nan] * len(names),
            "scaler_mean": model["means"],
            "scaler_std": model["scales"],
            "class1_coefficient": co[0],
            "class2_coefficient": co[1],
            "class3_coefficient": co[2],
            "class2_minus_class3_coefficient": co[1] - co[2],
        }
    )


def augment_windows(windows, model):
    expanded, z, contributions, logits = feature_space(windows, model)
    p = softmax(logits, model["temperature"])
    cached = windows[["p1", "p2", "p3"]].to_numpy(float)
    error = float(np.max(np.abs(p - cached)))
    require(error < TOLERANCE, f"STOP: full-cache probability discrepancy {error}")
    require(np.array_equal(p.argmax(axis=1) + 1, windows.qdb_class), "STOP: cached class discrepancy.")
    raw_p = softmax(logits)
    require(np.array_equal(raw_p.argmax(axis=1), p.argmax(axis=1)), "Calibration argmax changed.")
    delta_co = np.asarray(model["coefficients"])[1] - np.asarray(model["coefficients"])[2]
    margin_contributions = z * delta_co
    intercept_margin = model["intercepts"][1] - model["intercepts"][2]
    margin_error = float(
        np.max(np.abs(margin_contributions.sum(axis=1) + intercept_margin - (logits[:, 1] - logits[:, 2])))
    )
    matrix_error = float(
        np.max(np.abs(logits - (z @ np.asarray(model["coefficients"]).T + model["intercepts"])))
    )
    require(max(margin_error, matrix_error) < TOLERANCE, "Contribution reconstruction mismatch.")
    frame = windows.copy()
    for c in (1, 2, 3):
        frame[f"logit{c}"] = logits[:, c - 1]
        frame[f"raw_p{c}"] = raw_p[:, c - 1]
        frame[f"class{c}_fraction"] = (frame.qdb_class == c).astype(float)
    frame["margin23"] = logits[:, 1] - logits[:, 2]
    frame["missing_feature_fraction"] = expanded[:, len(model["feature_list"]) :].mean(axis=1)
    return (
        frame,
        expanded,
        z,
        contributions,
        margin_contributions,
        {
            "all_8208_cached_probabilities_max_error": error,
            "class_argmax_match": True,
            "logit_reconstruction_max_error": matrix_error,
            "margin_reconstruction_max_error": margin_error,
            "temperature_argmax_changed_windows": 0,
            "full_cache_runtime_calls": 0,
        },
    )


def feature_analyses(windows, expanded, z, margin_contributions, coefficients):
    names = coefficients.feature.tolist()
    grouping = ["subject_id", "condition"]
    raw = pd.DataFrame(expanded, columns=names).assign(
        subject_id=windows.subject_id, condition=windows.condition
    )
    # Base medians retain missing values; indicator columns explicitly count unavailability.
    base_names = coefficients.loc[coefficients.kind == "SQI", "feature"].tolist()
    raw[base_names] = windows[base_names]
    standardized = pd.DataFrame(z, columns=names).assign(
        subject_id=windows.subject_id, condition=windows.condition
    )
    contribution_frame = pd.DataFrame(margin_contributions, columns=names).assign(
        subject_id=windows.subject_id, condition=windows.condition
    )
    subject_raw = raw.groupby(grouping)[names].median()
    subject_z = standardized.groupby(grouping)[names].median()
    subject_contributions = contribution_frame.groupby(grouping)[names].mean()
    rows, trend_rows, ranking_rows = [], [], []
    for noise in ARTIFACTS:
        conditions = ["original"] + [f"{noise}_{snr}" for snr in SNRS]
        for j, name in enumerate(names):
            delta_co = coefficients.iloc[j].class2_minus_class3_coefficient
            trends = []
            for subject in sorted(windows.subject_id.unique()):
                trajectory = subject_z.loc[subject].reindex(conditions)[name].to_numpy(float)
                trend = rho(range(7), trajectory)
                change = trajectory[-1] - trajectory[0]
                trends.append(trend)
                trend_rows.append(
                    {
                        "subject_id": subject,
                        "noise_type": noise,
                        "feature": name,
                        "worsening_snr_spearman": trend,
                        "standardized_change_original_to_minus6": change,
                        "implied_margin_change": change * delta_co,
                    }
                )
            for rank, condition in enumerate(conditions):
                r = stats(subject_raw.xs(condition, level="condition")[name])
                s = stats(subject_z.xs(condition, level="condition")[name])
                rows.append(
                    {
                        "noise_type": noise,
                        "condition": condition,
                        "severity_rank": rank,
                        "snr_db": None if rank == 0 else SNRS[rank - 1],
                        "feature": name,
                        "subject_median": r["median"],
                        "subject_q25": r["q25"],
                        "subject_q75": r["q75"],
                        "standardized_subject_median": s["median"],
                        "standardized_subject_q25": s["q25"],
                        "standardized_subject_q75": s["q75"],
                        "subjects_with_values": r["n"],
                        "within_subject_worsening_rho_median": stats(trends)["median"],
                        "within_subject_worsening_rho_q25": stats(trends)["q25"],
                        "within_subject_worsening_rho_q75": stats(trends)["q75"],
                        "coefficient23": delta_co,
                        "increasing_feature_favors": "Class 2"
                        if delta_co > 0
                        else "Class 3"
                        if delta_co < 0
                        else "neither",
                    }
                )
            severe = subject_contributions.xs(f"{noise}_-6", level="condition")[name]
            change = severe - subject_contributions.xs("original", level="condition")[name]
            ranking_rows.append(
                dict(
                    noise_type=noise,
                    feature=name,
                    coefficient23=delta_co,
                    **{f"contribution_{k}": v for k, v in stats(severe).items()},
                    **{f"paired_change_{k}": v for k, v in stats(change).items()},
                )
            )
    return pd.DataFrame(rows), pd.DataFrame(trend_rows), pd.DataFrame(ranking_rows)


def probability_trajectories(windows):
    metrics = [f"{prefix}{c}" for prefix in ("p", "raw_p", "logit") for c in (1, 2, 3)]
    metrics += ["margin23"] + [f"class{c}_fraction" for c in (1, 2, 3)]
    subject = windows.groupby(["subject_id", "condition"])[metrics].mean().reset_index()
    rows = []
    for condition in CONDITIONS:
        w = windows[windows.condition == condition]
        s = subject[subject.condition == condition]
        row = {
            "condition": condition,
            "noise_type": w.noise_type.iloc[0],
            "snr_db": w.snr_db.iloc[0],
            "windows": len(w),
            "subjects": len(s),
        }
        for metric in metrics:
            row[f"{metric}_window_median"] = float(w[metric].median())
            row[f"{metric}_subject_mean_median"] = float(s[metric].median())
            row[f"{metric}_subject_mean_q25"] = float(s[metric].quantile(0.25))
            row[f"{metric}_subject_mean_q75"] = float(s[metric].quantile(0.75))
            row[f"{metric}_subject_equal_mean"] = float(s[metric].mean())
        rows.append(row)
    return pd.DataFrame(rows), subject


def source_comparisons(source, windows, source_z, stress_z, model):
    names = model["feature_list"] + [f"{n}__missing" for n in model["feature_list"]]
    source_raw = np.column_stack(
        (
            source[model["feature_list"]].to_numpy(float),
            ~np.isfinite(source[model["feature_list"]].to_numpy(float)),
        )
    )
    stress_raw = np.column_stack(
        (
            windows[model["feature_list"]].to_numpy(float),
            ~np.isfinite(windows[model["feature_list"]].to_numpy(float)),
        )
    )
    rows, distance_rows = [], []
    diagnostics = windows[
        ["condition", "subject_id", "record_id", "segment_id", "window_id", "qdb_class"]
    ].copy()
    for reference in ("train", "validation", "test", "all"):
        mask = (
            np.ones(len(source), bool) if reference == "all" else (source.partition == reference).to_numpy()
        )
        for c in (1, 2, 3):
            selected = mask & (source.quality_class == c).to_numpy()
            for j, name in enumerate(names):
                values = source_raw[selected, j]
                finite = values[np.isfinite(values)]
                summaries = stats(values)
                subject_medians = (
                    pd.DataFrame({"subject": source.loc[selected, "subject_id"].to_numpy(), "value": values})
                    .groupby("subject")
                    .value.median()
                )
                quantiles = np.quantile(finite, [0.01, 0.25, 0.75, 0.99]) if len(finite) else [np.nan] * 4
                rows.append(
                    dict(
                        reference_partition=reference,
                        source_class=c,
                        population=f"QDB Class {c}",
                        feature=name,
                        **summaries,
                        p01=quantiles[0],
                        p99=quantiles[-1],
                        standardized_median=stats(source_z[selected, j])["median"],
                        missing_fraction=float((~np.isfinite(values)).mean()),
                        subject_median_of_medians=stats(subject_medians)["median"],
                        subjects_with_class=len(subject_medians),
                    )
                )
                for condition in ("original", "ma_-6", "em_-6", "bw_-6"):
                    chosen = windows.condition == condition
                    stress = stress_raw[chosen, j]
                    sfinite = stress[np.isfinite(stress)]
                    summary = stats(stress)
                    mid = summary["median"]
                    percentile = (
                        (100 * (np.mean(finite < mid) + 0.5 * np.mean(finite == mid)))
                        if len(finite) and mid is not None
                        else np.nan
                    )
                    rows.append(
                        dict(
                            reference_partition=reference,
                            source_class=c,
                            population=condition,
                            feature=name,
                            **summary,
                            standardized_median=stats(stress_z[chosen, j])["median"],
                            missing_fraction=float((~np.isfinite(stress)).mean()),
                            source_class_midrank_percentile_of_stress_median=percentile,
                            fraction_in_source_class_IQR=float(
                                np.mean((sfinite >= quantiles[1]) & (sfinite <= quantiles[2]))
                            ),
                            fraction_in_source_class_p01_p99=float(
                                np.mean((sfinite >= quantiles[0]) & (sfinite <= quantiles[3]))
                            ),
                            fraction_beyond_source_class_observed_range=float(
                                np.mean((sfinite < finite.min()) | (sfinite > finite.max()))
                            )
                            if len(finite)
                            else np.nan,
                        )
                    )
        # Frozen training space, two transparent descriptive centroids; no new predictor.
        if reference in ("train", "all"):
            for weighting in ("window", "subject"):
                centers = []
                for c in (1, 2, 3):
                    selected = mask & (source.quality_class == c).to_numpy()
                    values = source_z[selected]
                    if weighting == "subject":
                        values = (
                            pd.DataFrame(values)
                            .assign(subject=source.loc[selected, "subject_id"].to_numpy())
                            .groupby("subject")
                            .mean()
                            .to_numpy()
                        )
                    centers.append(values.mean(axis=0))
                distances = np.linalg.norm(stress_z[:, None, :] - np.asarray(centers)[None, :, :], axis=2)
                for c in (1, 2, 3):
                    diagnostics[f"distance_{reference}_{weighting}_class{c}"] = distances[:, c - 1]
                for condition in CONDITIONS:
                    selected = windows.condition == condition
                    group = pd.DataFrame(distances[selected], columns=["d1", "d2", "d3"])
                    group["subject_id"] = windows.loc[selected, "subject_id"].to_numpy()
                    group["closer2than3"] = group.d2 < group.d3
                    group["nearest_class"] = distances[selected].argmin(axis=1) + 1
                    subject = group.groupby("subject_id")[["d1", "d2", "d3", "closer2than3"]].mean()
                    distance_rows.append(
                        dict(
                            reference_partition=reference,
                            centroid_weighting=weighting,
                            condition=condition,
                            fraction_windows_closer2than3=float(group.closer2than3.mean()),
                            subject_equal_fraction_closer2than3=float(subject.closer2than3.mean()),
                            **{f"d{c}_subject_median": float(subject[f"d{c}"].median()) for c in (1, 2, 3)},
                        )
                    )
    # Training-only percentile reference is primary; all-source reference is descriptive sensitivity.
    ood_rows, ood_features, ranges = [], [], []
    for reference in ("train", "all"):
        selected = (
            np.ones(len(source), bool) if reference == "all" else (source.partition == "train").to_numpy()
        )
        lower, upper = np.quantile(source_z[selected], [0.01, 0.99], axis=0)
        minimum, maximum = source_z[selected].min(axis=0), source_z[selected].max(axis=0)
        outside = (stress_z < lower) | (stress_z > upper)
        beyond = (stress_z < minimum) | (stress_z > maximum)
        diagnostics[f"ood_{reference}_count"] = outside.sum(axis=1)
        diagnostics[f"ood_{reference}_fraction"] = outside.mean(axis=1)
        diagnostics[f"ood_{reference}_base_count"] = outside[:, : len(model["feature_list"])].sum(axis=1)
        for j, name in enumerate(names):
            ranges.append(
                {
                    "reference_partition": reference,
                    "feature": name,
                    "z_p01": lower[j],
                    "z_p99": upper[j],
                    "z_min": minimum[j],
                    "z_max": maximum[j],
                }
            )
            diagnostics[f"ood_{reference}_{name}"] = outside[:, j]
        for condition in CONDITIONS:
            chosen = windows.condition == condition
            group = diagnostics[chosen].groupby("subject_id")[f"ood_{reference}_count"].mean()
            ood_rows.append(
                {
                    "reference_partition": reference,
                    "condition": condition,
                    "feature_count": len(names),
                    "base_feature_count": len(model["feature_list"]),
                    "window_count_median": float(np.median(outside[chosen].sum(axis=1))),
                    "window_count_q25": float(np.quantile(outside[chosen].sum(axis=1), 0.25)),
                    "window_count_q75": float(np.quantile(outside[chosen].sum(axis=1), 0.75)),
                    "window_mean_count": float(outside[chosen].sum(axis=1).mean()),
                    "window_mean_fraction": float(outside[chosen].mean()),
                    "subject_equal_mean_count": float(group.mean()),
                    "subject_median_count": float(group.median()),
                    "fraction_windows_any_ood": float(outside[chosen].any(axis=1).mean()),
                    "fraction_windows_beyond_observed_range": float(beyond[chosen].any(axis=1).mean()),
                }
            )
            for j, name in enumerate(names):
                subject_rate = (
                    pd.DataFrame(
                        {"subject": windows.loc[chosen, "subject_id"].to_numpy(), "ood": outside[chosen, j]}
                    )
                    .groupby("subject")
                    .ood.mean()
                )
                ood_features.append(
                    {
                        "reference_partition": reference,
                        "condition": condition,
                        "feature": name,
                        "outside_fraction": float(outside[chosen, j].mean()),
                        "below_fraction": float((stress_z[chosen, j] < lower[j]).mean()),
                        "above_fraction": float((stress_z[chosen, j] > upper[j]).mean()),
                        "beyond_observed_fraction": float(beyond[chosen, j].mean()),
                        "subject_equal_outside_fraction": float(subject_rate.mean()),
                    }
                )
    return (
        pd.DataFrame(rows),
        pd.DataFrame(distance_rows),
        diagnostics,
        pd.DataFrame(ood_rows),
        pd.DataFrame(ood_features),
        pd.DataFrame(ranges),
    )


def source_concentration(source, audit):
    rows = []
    for subject, group in source.groupby("subject_id"):
        original = [r for r in audit["records"] if r["subject_id"] == subject]
        rows.append(
            {
                "subject_id": subject,
                "partition": group.partition.iloc[0],
                "total_windows": len(group),
                "class1_windows": int((group.quality_class == 1).sum()),
                "class2_windows": int((group.quality_class == 2).sum()),
                "class3_windows": int((group.quality_class == 3).sum()),
                "class3_annotated_seconds": sum(
                    r["class_samples"].get("3", 0) / r["sampling_rate"] for r in original
                ),
            }
        )
    frame = pd.DataFrame(rows).sort_values(["class3_windows", "subject_id"], ascending=[False, True])
    frame["fraction_all_class3_windows"] = frame.class3_windows / frame.class3_windows.sum()
    frame["cumulative_fraction_class3_windows"] = frame.fraction_all_class3_windows.cumsum()
    summaries = {}
    for partition in ("all", "train", "validation", "test"):
        g = frame if partition == "all" else frame[frame.partition == partition]
        summaries[partition] = {
            "subjects": len(g),
            "subjects_with_class3": int((g.class3_windows > 0).sum()),
            "class3_windows": int(g.class3_windows.sum()),
            "top_subject": g.iloc[0].subject_id,
            "top1_fraction": float(g.iloc[0].class3_windows / g.class3_windows.sum()),
            "top2_fraction": float(g.head(2).class3_windows.sum() / g.class3_windows.sum()),
            "top3_fraction": float(g.head(3).class3_windows.sum() / g.class3_windows.sum()),
        }
    summaries["all_annotations"] = {
        "subjects_with_class3": int((frame.class3_annotated_seconds > 0).sum()),
        "class3_seconds": float(frame.class3_annotated_seconds.sum()),
        "top1_fraction": float(frame.class3_annotated_seconds.max() / frame.class3_annotated_seconds.sum()),
    }
    return frame, summaries


def missingness_analysis(windows, source, expanded, model):
    names = model["feature_list"]
    co = np.asarray(model["coefficients"])
    rows = []
    for condition in CONDITIONS:
        chosen = windows.condition == condition
        for j, name in enumerate(names):
            missing = expanded[chosen, len(names) + j]
            rates = (
                pd.DataFrame({"subject": windows.loc[chosen, "subject_id"].to_numpy(), "missing": missing})
                .groupby("subject")
                .missing.mean()
            )
            rows.append(
                {
                    "condition": condition,
                    "feature": name,
                    "missing_count": int(missing.sum()),
                    "windows": len(missing),
                    "missing_fraction": float(missing.mean()),
                    "subject_equal_missing_fraction": float(rates.mean()),
                    "indicator_coefficient23": float(co[1, len(names) + j] - co[2, len(names) + j]),
                    "indicator_activation_margin_change": float(
                        (co[1, len(names) + j] - co[2, len(names) + j]) / model["scales"][len(names) + j]
                    ),
                    "source_all_missing_fraction": float(source[name].isna().mean()),
                    "source_train_missing_fraction": float(
                        source.loc[source.partition == "train", name].isna().mean()
                    ),
                }
            )
    return pd.DataFrame(rows)


def subject_and_detector(windows, segments, subjects):
    metrics = ["p1", "p2", "p3", "margin23", "logit1", "logit2", "logit3"] + [
        f"class{c}_fraction" for c in (1, 2, 3)
    ]
    segment_qdb = windows.groupby(["condition", "segment_id"])[metrics].mean().reset_index()
    joined = segments.merge(segment_qdb, on=["condition", "segment_id"], validate="one_to_one")
    # Detector metrics are cached 30-second metrics. Aggregate the three probabilities/logits,
    # never manufacture a 30-second class and never replicate F1 as independent window evidence.
    detector_subject = (
        joined.groupby(["subject_id", "condition"])[
            ["f1", "sensitivity", "ppv", "challenge_probability", "challenge_warning"]
        ]
        .mean()
        .reset_index()
    )
    subject = subjects.merge(detector_subject, on=["subject_id", "condition"], validate="one_to_one")
    original = subject[subject.condition == "original"].set_index("subject_id")
    summary, distributions = {}, []
    relationship_rows = []
    for noise in ARTIFACTS:
        severe = subject[subject.condition == f"{noise}_-6"].set_index("subject_id")
        delta = (
            severe[metrics + ["f1", "sensitivity", "ppv"]] - original[metrics + ["f1", "sensitivity", "ppv"]]
        )
        summary[noise] = {
            "subjects": len(severe),
            "percent_mean_p2_increases": 100 * float((delta.p2 > 0).mean()),
            "percent_mean_p3_increases": 100 * float((delta.p3 > 0).mean()),
            "percent_mean_p3_decreases": 100 * float((delta.p3 < 0).mean()),
            "percent_mean_p3_unchanged": 100 * float((delta.p3 == 0).mean()),
            "percent_predominantly_class2": 100 * float((severe.class2_fraction > 0.5).mean()),
            "predominantly_definition": "More than half of native windows are Class 2; no segment class.",
            "delta_distributions": {m: stats(delta[m]) for m in delta},
            "endpoint_distributions": {m: stats(severe[m]) for m in metrics + ["f1", "sensitivity", "ppv"]},
        }
        for identity, row in delta.iterrows():
            distributions.append(
                dict(subject_id=identity, noise_type=noise, **{f"delta_{k}": v for k, v in row.items()})
            )
        for subject_id in sorted(subject.subject_id.unique()):
            group = subject[subject.subject_id == subject_id].set_index("condition")
            conditions = ["original"] + [f"{noise}_{s}" for s in SNRS]
            group = group.reindex(conditions)
            for metric in ("p1", "p2", "p3", "margin23"):
                for objective in ("f1", "sensitivity", "ppv"):
                    relationship_rows.append(
                        {
                            "subject_id": subject_id,
                            "noise_type": noise,
                            "qdb_metric": metric,
                            "detector_metric": objective,
                            "points": 7,
                            "within_subject_spearman": rho(group[metric], group[objective]),
                            "delta_qdb": float(group[metric].iloc[-1] - group[metric].iloc[0]),
                            "delta_detector": float(group[objective].iloc[-1] - group[objective].iloc[0]),
                        }
                    )
    relations = pd.DataFrame(relationship_rows)
    aggregate = []
    for (noise, qdb, detector), group in relations.groupby(["noise_type", "qdb_metric", "detector_metric"]):
        aggregate.append(
            dict(
                noise_type=noise,
                qdb_metric=qdb,
                detector_metric=detector,
                **stats(group.within_subject_spearman),
                interpretation="Spearman across seven subject-mean conditions; constant trajectories undefined.",
            )
        )
    return joined, subject, pd.DataFrame(distributions), summary, relations, pd.DataFrame(aggregate)


def review_cases(joined, windows, margin_contributions, model):
    names = model["feature_list"] + [f"{n}__missing" for n in model["feature_list"]]
    rows, selected = [], []
    for noise in ARTIFACTS:
        group = joined[joined.condition == f"{noise}_-6"].sort_values(
            ["f1", "subject_id", "record_id", "segment_id"], kind="stable"
        )
        chosen = (
            group.iloc[np.linspace(0, len(group) - 1, 5).round().astype(int)]
            if noise == "bw"
            else group.head(10)
        )
        for rank, (_, segment) in enumerate(chosen.iterrows(), 1):
            selection = (
                "F1-order quantiles (0,25,50,75,100%)"
                if noise == "bw"
                else "lowest F1; ties subject/record/segment"
            )
            selected.append(dict(case_rank=rank, selection=selection, **segment.to_dict()))
            native = windows[
                (windows.condition == segment.condition) & (windows.segment_id == segment.segment_id)
            ]
            for ix, w in native.iterrows():
                ranked = sorted(
                    zip(names, margin_contributions[ix], strict=True), key=lambda x: x[1], reverse=True
                )
                positive = [(n, float(v)) for n, v in ranked if v > 0][:4]
                negative = [(n, float(v)) for n, v in reversed(ranked) if v < 0][:4]
                rows.append(
                    dict(
                        noise_type=noise,
                        case_rank=rank,
                        selection=selection,
                        subject_id=w.subject_id,
                        record_id=w.record_id,
                        segment_id=w.segment_id,
                        window_index=int(w.window_index),
                        window_start_seconds=w.window_start_seconds,
                        parent_segment_f1=segment.f1,
                        parent_segment_sensitivity=segment.sensitivity,
                        parent_segment_ppv=segment.ppv,
                        challenge_probability=segment.challenge_probability,
                        challenge_flag=bool(segment.challenge_warning),
                        qdb_class=int(w.qdb_class),
                        p1=w.p1,
                        p2=w.p2,
                        p3=w.p3,
                        margin23=w.margin23,
                        intercept_margin=model["intercepts"][1] - model["intercepts"][2],
                        top_toward_class2=json.dumps(positive),
                        top_toward_class3=json.dumps(negative),
                        **{name: w[name] for name in model["feature_list"]},
                    )
                )
    return pd.DataFrame(rows), pd.DataFrame(selected)


def export_contributions(windows, z, contributions, margin_contributions, model):
    names = model["feature_list"] + [f"{n}__missing" for n in model["feature_list"]] + ["INTERCEPT"]
    n = len(names)
    c = np.concatenate(
        (
            contributions,
            np.broadcast_to(np.asarray(model["intercepts"])[None, :, None], (len(windows), 3, 1)),
        ),
        axis=2,
    )
    margin = np.column_stack(
        (margin_contributions, np.full(len(windows), model["intercepts"][1] - model["intercepts"][2]))
    )
    frame = windows.loc[
        windows.index.repeat(n), ["condition", "subject_id", "record_id", "segment_id", "window_id"]
    ].reset_index(drop=True)
    frame["feature"] = np.tile(names, len(windows))
    frame["standardized_value"] = np.column_stack((z, np.ones(len(windows)))).ravel()
    for i in range(3):
        frame[f"class{i + 1}_contribution"] = c[:, i, :].ravel()
    frame["class2_minus_class3_contribution"] = margin.ravel()
    save_csv("step3-qdb-logit-contributions.csv", frame)


def analyze():
    model = read(MODEL)
    windows, segments = load_step2()
    require(
        digest(CACHE) == read(REPORTS / "step2-noise-stress-run.json")["predictions_sha256"],
        "Step-2 prediction hash mismatch.",
    )
    source, split, audit = load_source(model)
    # This gate precedes all scientific calculations and all analysis output.
    parity = parity_gate(windows, source, model)
    save_json("step3-qdb-runtime-parity.json", parity)
    print(f"Runtime parity passed: maximum error {parity['max_error']:.3g}", flush=True)
    coefficients = coefficients_table(model)
    windows, expanded, z, contributions, margin_contributions, checks = augment_windows(windows, model)
    source_expanded, source_z, _, _ = feature_space(source, model)
    require(len(source_expanded) == 31557, "Source coverage changed.")
    class_transitions = transitions(windows)
    feature_trajectories, feature_trends, rankings = feature_analyses(
        windows, expanded, z, margin_contributions, coefficients
    )
    probability, subjects = probability_trajectories(windows)
    comparison, distance, diagnostics, ood, ood_features, ranges = source_comparisons(
        source, windows, source_z, z, model
    )
    concentration, concentration_summary = source_concentration(source, audit)
    missingness = missingness_analysis(windows, source, expanded, model)
    joined, subjects, subject_changes, subject_summary, relations, relation_summary = subject_and_detector(
        windows, segments, subjects
    )
    cases, case_segments = review_cases(joined, windows, margin_contributions, model)
    diagnostics = diagnostics.merge(
        windows[
            [
                "condition",
                "window_id",
                "p1",
                "p2",
                "p3",
                "raw_p1",
                "raw_p2",
                "raw_p3",
                "logit1",
                "logit2",
                "logit3",
                "margin23",
                "missing_feature_fraction",
            ]
        ],
        on=["condition", "window_id"],
        validate="one_to_one",
    )
    files = {
        "coefficients": coefficients,
        "class-transitions": class_transitions,
        "feature-trajectories": feature_trajectories,
        "feature-subject-trends": feature_trends,
        "contribution-ranking": rankings,
        "probability-trajectories": probability,
        "source-vs-stress": comparison,
        "centroid-distances": distance,
        "window-diagnostics": diagnostics,
        "ood-summary": ood,
        "ood-features": ood_features,
        "source-ranges": ranges,
        "source-class3-concentration": concentration,
        "missingness": missingness,
        "segment-detector-relationships": joined,
        "subject-summary": subjects,
        "subject-changes": subject_changes,
        "within-subject-detector-relationships": relations,
        "detector-relationship-summary": relation_summary,
        "case-review": cases,
        "case-segments": case_segments,
    }
    for name, frame in files.items():
        save_csv(f"step3-qdb-{name}.csv", frame)
    export_contributions(windows, z, contributions, margin_contributions, model)
    result = {
        "step": 3,
        "purpose": "Descriptive/explanatory audit of a frozen classifier; not model selection or validation of changes.",
        "inputs": {"step2_prediction_sha256": digest(CACHE), "source_feature_sha256": digest(SOURCE)},
        "coverage": {
            "subjects": 47,
            "recordings": 48,
            "original_segments": 144,
            "noisy_segments": 2592,
            "original_native_windows": 432,
            "noisy_native_windows": 7776,
            "source_windows": len(source),
        },
        "method": {
            "feature_order": coefficients.feature.tolist(),
            "native_unit": "10 seconds",
            "probability_summary": "Both pooled-window medians and median/IQR of subject means; population means equally weight 47 subjects.",
            "feature_summary": "Median within each subject/condition, then median and IQR across subjects; seven-condition Spearman with worsening rank 0..6.",
            "contribution_summary": "Mean native-window contribution within each subject, then median/IQR across subjects. Medians need not sum; exact per-window terms do sum.",
            "contribution_reference": "Centered frozen training feature space; intercept separate. Positive contributions favor Class 2 against 3, not necessarily against 1.",
            "source_summary": "Pooled source windows by native label AND frozen partition, plus equal-subject median of medians. Descriptive only; training rows are not held-out evidence.",
            "source_percentile": "100 * (fraction strictly below stress median + half fraction tied), among finite source class values.",
            "ood": "Strictly outside training 1st–99th standardized percentiles, numpy linear quantile. All-source sensitivity also shown; no fitted OOD model. Includes all 24 frozen dimensions, of which 12 are indicators; base-only counts also exported. Degenerate ranges remain strict ranges.",
            "distance": "Euclidean norm in all 24 frozen standardized/imputed dimensions; training-only and all-source class means, with window and equal-subject weighting. Correlated SQIs and rare indicators can distort Euclidean distances; proximity is not a classifier or proof of semantic equivalence.",
            "detector_unit": "Cached 30-second F1/sensitivity/PPV joined once to means of three native-window probabilities/logits and class fractions. No 30-second class; no repeated F1 as independent windows.",
            "detector_relationships": "Within each subject, Spearman across original + six SNR subject means, then median/IQR across subjects. Constant series undefined. Shared SNR response is descriptive, not causal.",
            "case_selection": "10 lowest-F1 segments each for ma/em at -6 dB; five F1-order quantiles for bw. Stable F1/subject/record/segment tie-breaking; all 3 native windows reported per case. Cached tabular review, no new waveform inference.",
            "source_class3_scope": "All 31,557 eligible source windows and all annotated Class-3 seconds from original audit; unannotated signal has no assigned label.",
        },
        "runtime_parity": parity,
        "full_cache_checks": checks,
        "model_audit": {
            "base_feature_count": len(model["feature_list"]),
            "input_count": len(coefficients),
            "base_features": model["feature_list"],
            "coefficients": coefficients.to_dict("records"),
            "intercepts": model["intercepts"],
            "intercept_margin23": model["intercepts"][1] - model["intercepts"][2],
            "temperature": model["temperature"],
            "split_class_counts": split["partitions"],
            "regularization": {
                k: model["metadata"]["model_selection"][k]
                for k in (
                    "classifier",
                    "class_weight",
                    "selected_C",
                    "oversampling",
                    "final_training_class_weights",
                )
            },
        },
        "probability_trajectories": probability.to_dict("records"),
        "severe_contribution_rankings": rankings.to_dict("records"),
        "subject_summary": subject_summary,
        "source_class3_concentration": concentration_summary,
        "ood_summary": ood.to_dict("records"),
        "centroid_distances": distance.to_dict("records"),
        "detector_relationships": relation_summary.to_dict("records"),
        "native_test_class3": model["metadata"]["test_metrics"]["per_class"]["3"],
        "native_test_confusion_matrix": model["metadata"]["test_metrics"][
            "confusion_matrix_rows_true_columns_predicted"
        ],
        "cached_features_only": True,
        "new_waveform_inference_calls": 0,
        "new_feature_extraction_calls": 0,
        "new_detector_calls": 0,
        "source_dataset_reextraction": False,
        "preservation": "No model retraining, recalibration, threshold, runtime, frontend, Step-1, or Step-2 modifications.",
        "sources": [
            "https://physionet.org/content/butqdb/1.0.0/",
            "https://physionet.org/content/nstdb/1.0.0/",
        ],
        "artifacts": [f"step3-qdb-{name}.csv" for name in files] + ["step3-qdb-logit-contributions.csv"],
    }
    save_json("step3-qdb-failure-analysis.json", result)
    return result


def verify():
    """Check preservation and finalized outputs without rerunning the analysis."""
    before = read(output("step3-qdb-preservation-before.json"))
    result = read(output("step3-qdb-failure-analysis.json"))
    after = {p: digest(ROOT / p) for p in before}
    require(before == after, "Protected file changed during Step 3.")
    historical = read(REPORTS / "step2-noise-stress-verification.json")
    expected = {f"backend/{p}": h for p, h in historical["protected_sha256_after"].items()}
    expected.update({f"backend/research/reports/{p}": h for p, h in historical["artifact_sha256"].items()})
    expected.update(
        {
            f"backend/{'tests' if p.startswith('test_') else 'research'}/{p}": h
            for p, h in historical["step2_implementation_sha256"].items()
        }
    )
    require(
        all(after.get(p) == h for p, h in expected.items()), "Historical Step-2 frozen manifest mismatch."
    )
    require(result["runtime_parity"]["passed"], "Analysis parity did not pass.")
    artifacts = {
        p.name: digest(p)
        for p in sorted(REPORTS.glob("step3-*"))
        if p.name not in ("step3-qdb-verification.json", "step3-qdb-preservation-before.json")
    }
    implementation = {
        p.relative_to(ROOT).as_posix(): digest(p)
        for p in [
            Path(__file__),
            BASE / "step3_qdb_failure_report.py",
            BASE.parent / "tests/test_step3_qdb_failure_analysis.py",
        ]
    }
    verification = {
        "passed": True,
        "runtime_parity": result["runtime_parity"],
        "checks": result["full_cache_checks"],
        "protected_file_count": len(before),
        "protected_sha256_before": before,
        "protected_sha256_after": after,
        "historical_step2_frozen_manifest_matches": True,
        "model_hashes_unchanged": {
            p: v
            for p, v in after.items()
            if p.endswith(
                (
                    "models/butqdb-sqi-v2-research.json",
                    "models/challenge2017-noise-sqi-v1.json",
                    "models/challenge2011-sqi-v2-research.json",
                )
            )
        },
        "source_labels_verified_against_audit_and_frozen_splits": True,
        "class_transition_counts_each_condition": 432,
        "all_frozen_hashes_unchanged": True,
        "no_retraining_recalibration_threshold_runtime_frontend_step1_step2_changes": True,
        "step3_output_sha256": artifacts,
        "step3_implementation_sha256": implementation,
        "targeted_tests": result.get("targeted_tests"),
    }
    save_json("step3-qdb-verification.json", verification)
    return verification


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Check finalized outputs and preservation without inference.",
    )
    if parser.parse_args().verify_only:
        print(json.dumps({"verified": verify()["passed"]}), flush=True)
        return
    manifest_path = output("step3-qdb-preservation-before.json")
    if manifest_path.exists():
        before = read(manifest_path)
        require(
            all((ROOT / p).is_file() and digest(ROOT / p) == v for p, v in before.items()),
            "Protected files differ from Step-3 initial manifest.",
        )
    else:
        before = protected_hashes()
        save_json("step3-qdb-preservation-before.json", before)
    try:
        result = analyze()
    except Exception as error:
        save_json(
            "step3-qdb-verification.json",
            {"passed": False, "stopped": True, "error": str(error), "preservation_before": before},
        )
        raise
    from research.step3_qdb_failure_report import render

    render()
    verify()
    print(
        json.dumps(
            {
                "analysis_complete": True,
                "all_frozen_hashes_unchanged": True,
                "subject_summary": {
                    k: {n: v for n, v in g.items() if not isinstance(v, dict)}
                    for k, g in result["subject_summary"].items()
                },
                "source_class3_concentration": result["source_class3_concentration"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
