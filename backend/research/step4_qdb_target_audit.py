"""Step 4: descriptive target audit using frozen features and cached peaks only.

Run from backend: python -m research.step4_qdb_target_audit
Only step4-* reports may be created; an existing completed output is never replaced.
No SQI-pipeline extraction, detector inference, fitting, calibration, or runtime edits.
"""

import hashlib
import json
import os
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wasserstein_distance

from app.quality.bsqi import match_beats
from research.prepare_butqdb import annotation_streams, merge_same_class
from research.step3_qdb_failure_analysis import (
    MODEL,
    REPORTS,
    ROOT,
    clean,
    digest,
    feature_space,
    load_source,
    read,
    require,
    softmax,
    stats,
)

PREFIX = "step4-"
SEED = "step4-target-audit-v1"
FEATURES_EXTRA = ["low_template_correlation_fraction"]


def write_json(name, value):
    require(name.startswith(PREFIX), "Step-4 output required")
    with (REPORTS / name).open("x", encoding="utf-8") as f:
        f.write(json.dumps(clean(value), indent=2, allow_nan=False) + "\n")


def write_csv(name, frame):
    require(name.startswith(PREFIX), "Step-4 output required")
    frame.to_csv(REPORTS / name, index=False, mode="x", float_format="%.17g")


def stable_key(value):
    return hashlib.sha256(f"{SEED}|{value}".encode()).hexdigest()


def balanced_weights(frame, feature):
    """Equal mass to each subject with a finite observation; disclose missing subjects."""
    valid = frame[np.isfinite(frame[feature])]
    if valid.empty:
        return valid, np.array([])
    counts = valid.groupby("subject_id")[feature].transform("size").to_numpy()
    return valid, 1.0 / (valid.subject_id.nunique() * counts)


def weighted_quantiles(values, weights, quantiles=(0.25, 0.5, 0.75)):
    """Inverse weighted empirical CDF; ties combined. No median-of-medians shortcut."""
    values, weights = np.asarray(values, float), np.asarray(weights, float)
    keep = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not keep.any():
        return np.full(len(quantiles), np.nan)
    values, weights = values[keep], weights[keep]
    unique, indices = np.unique(values, return_inverse=True)
    # Extended accumulation and a machine-roundoff boundary allowance keep a
    # mathematically exact CDF boundary invariant to duplicating a subject's rows.
    mass = np.zeros(len(unique), dtype=np.longdouble)
    np.add.at(mass, indices, weights.astype(np.longdouble))
    cumulative = np.cumsum(mass) / mass.sum()
    targets = np.asarray(quantiles, dtype=np.longdouble) - 8 * np.finfo(float).eps
    return unique[np.minimum(np.searchsorted(cumulative, targets, side="left"), len(unique) - 1)]


def spaced(frame, count):
    ordered = frame.sort_values(["recording_id", "start_sample"])
    indices = np.linspace(0, len(ordered) - 1, min(count, len(ordered)), dtype=int)
    return ordered.iloc[indices].copy()


def select_native(source):
    selected, pairs = [], []
    for subject, group in source.groupby("subject_id", sort=True):
        c3 = spaced(group[group.quality_class == 3], 15)
        if c3.empty:
            continue
        selected.extend(c3.assign(selection_role="C3 temporal spread", matched_c3_id="").to_dict("records"))
        for cls, anchors in ((2, c3), (1, spaced(c3, 3))):
            candidates = group[group.quality_class == cls].copy()
            for _, anchor in anchors.iterrows():
                if candidates.empty:
                    break
                ranked = candidates.assign(
                    different_record=candidates.recording_id != anchor.recording_id,
                    time_gap_samples=(candidates.start_sample - anchor.start_sample).abs(),
                ).sort_values(["different_record", "time_gap_samples", "recording_id", "start_sample"])
                row = ranked.iloc[0]
                candidates = candidates.drop(row.name)
                item = group.loc[row.name].to_dict()
                item.update(selection_role=f"nearest unused C{cls}", matched_c3_id=anchor.native_id)
                selected.append(item)
                pairs.append(
                    {
                        "subject_id": subject,
                        "class": cls,
                        "c3_id": anchor.native_id,
                        "matched_id": item["native_id"],
                        "same_record": not row.different_record,
                        "start_gap_seconds": row.time_gap_samples / anchor.sampling_rate,
                    }
                )
    return pd.DataFrame(selected), pd.DataFrame(pairs)


def native_summary(source, audit, features):
    rows = []
    for (subject, cls), group in source.groupby(["subject_id", "quality_class"]):
        if not (source[(source.subject_id == subject)].quality_class == 3).any():
            continue
        duration = sum(
            r["class_samples"].get(str(cls), 0) / r["sampling_rate"]
            for r in audit["records"]
            if r["subject_id"] == subject
        )
        for feature in features + ["p1", "p2", "p3", "margin23", "template_median_minus_mean"]:
            rows.append(
                {
                    "subject_id": subject,
                    "native_class": cls,
                    "partition": group.partition.iloc[0],
                    "windows": len(group),
                    "retained_seconds": len(group) * 10,
                    "annotated_seconds": duration,
                    "feature": feature,
                    "missing_fraction": group[feature].isna().mean(),
                    **stats(group[feature]),
                    "predicted_class1_fraction": (group.qdb_class == 1).mean(),
                    "predicted_class2_fraction": (group.qdb_class == 2).mean(),
                    "predicted_class3_fraction": (group.qdb_class == 3).mean(),
                }
            )
    return pd.DataFrame(rows)


def reference_table(source, features):
    rows = []
    for cls in (1, 2, 3):
        frame = source[source.quality_class == cls]
        for exclude105 in (False, True):
            data = frame[frame.subject_id != "105"] if exclude105 else frame
            for feature in features:
                valid, weights = balanced_weights(data, feature)
                x = valid[feature].to_numpy()
                ww = weighted_quantiles(x, np.ones(len(x)))
                sb = weighted_quantiles(x, weights)
                rows.append(
                    {
                        "native_class": cls,
                        "exclude105": exclude105,
                        "feature": feature,
                        "subjects_total": data.subject_id.nunique(),
                        "subjects_with_finite_values": valid.subject_id.nunique(),
                        "finite_windows": len(x),
                        **{f"window_{k}": v for k, v in zip(("q25", "median", "q75"), ww)},
                        **{f"balanced_{k}": v for k, v in zip(("q25", "median", "q75"), sb)},
                        "median_shift": sb[1] - ww[1],
                        "window_mean": np.mean(x) if len(x) else np.nan,
                        "balanced_mean": np.average(x, weights=weights) if len(x) else np.nan,
                        "subject105_weight": weights[valid.subject_id == "105"].sum() if len(x) else np.nan,
                    }
                )
    return pd.DataFrame(rows)


def within_subject(source, selected, features, model):
    rows = []
    for scope, frame in (("all_retained", source), ("matched_audit", selected)):
        for subject, group in frame.groupby("subject_id"):
            c2, c3 = group[group.quality_class == 2], group[group.quality_class == 3]
            if c2.empty or c3.empty:
                continue
            for feature in features:
                s2, s3 = stats(c2[feature]), stats(c3[feature])
                delta = s3["median"] - s2["median"] if s2["n"] and s3["n"] else np.nan
                paired = []
                if scope == "matched_audit":
                    c3_index = c3.set_index("native_id")
                    for _, r in c2.iterrows():
                        paired.append(c3_index.loc[r.matched_c3_id, feature] - r[feature])
                rows.append(
                    {
                        "scope": scope,
                        "subject_id": subject,
                        "feature": feature,
                        **{f"c2_{k}": v for k, v in s2.items()},
                        **{f"c3_{k}": v for k, v in s3.items()},
                        "c3_minus_c2_median": delta,
                        "median_of_paired_differences": stats(paired)["median"],
                    }
                )
    within = pd.DataFrame(rows)
    co = np.asarray(model["coefficients"])[1] - np.asarray(model["coefficients"])[2]
    direction = []
    for (scope, feature), group in within.groupby(["scope", "feature"], sort=True):
        index = model["feature_list"].index(feature) if feature in model["feature_list"] else None
        coefficient = co[index] if index is not None else np.nan
        valid = group[np.isfinite(group.c3_minus_c2_median)]
        delta = valid.c3_minus_c2_median
        supporting = valid[delta * coefficient < 0].subject_id.tolist()
        opposing = valid[delta * coefficient > 0].subject_id.tolist()
        direction.append(
            {
                "scope": scope,
                "feature": feature,
                "model_c2_minus_c3_coefficient": coefficient,
                "expected_toward_c3": "decrease"
                if coefficient > 0
                else "increase"
                if coefficient < 0
                else "unavailable",
                "subjects_increasing": int((delta > 0).sum()),
                "subjects_decreasing": int((delta < 0).sum()),
                "subjects_tied": int((delta == 0).sum()),
                "subjects_evaluable": len(valid),
                "subjects_supporting": ";".join(supporting),
                "subjects_opposing": ";".join(opposing),
                "supporting_count": len(supporting),
                "opposing_count": len(opposing),
                "median_within_subject_difference": delta.median(),
                "non105_median_difference": valid.loc[
                    valid.subject_id != "105", "c3_minus_c2_median"
                ].median(),
                "subject_specific_differences": json.dumps(
                    clean(dict(zip(group.subject_id, group.c3_minus_c2_median)))
                ),
                "interpretation": "No finite values"
                if valid.empty
                else f"{len(supporting)} support / {len(opposing)} oppose conditional coefficient; descriptive, correlated SQIs.",
            }
        )
    return within, pd.DataFrame(direction)


def phenotype_distances(source, features, model):
    c3 = source[source.quality_class == 3]
    ref = c3[c3.subject_id == "105"]
    rows = []
    for subject, group in c3.groupby("subject_id"):
        for feature in features:
            x, y = group[feature].dropna(), ref[feature].dropna()
            scale = (
                model["scales"][model["feature_list"].index(feature)]
                if feature in model["feature_list"]
                else np.nan
            )
            rows.append(
                {
                    "subject_id": subject,
                    "feature": feature,
                    "windows": len(group),
                    "median_minus_105": x.median() - y.median(),
                    "wasserstein_raw": wasserstein_distance(x, y) if len(x) and len(y) else np.nan,
                    "wasserstein_frozen_training_sd": wasserstein_distance(x, y) / scale
                    if len(x) and len(y)
                    else np.nan,
                    "missing_fraction_minus_105": group[feature].isna().mean() - ref[feature].isna().mean(),
                }
            )
    return pd.DataFrame(rows)


def rescore_peaks(reference, detected, fs, window_index=0, seconds=10):
    """Slice full cached peaks; score [start+.25,end-.25), then existing +/-150 ms match."""
    start = round(window_index * seconds * fs)
    width = round(seconds * fs)

    def interior(values):
        local = np.unique(np.asarray(values, int)) - start
        return local[(local >= 0.25 * fs) & (local < width - 0.25 * fs)]

    ref, det = interior(reference), interior(detected)
    _, tp = match_beats(ref, det, fs, tolerance_seconds=0.15)
    fp, fn = len(det) - tp, len(ref) - tp
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "sensitivity": tp / (tp + fn) if tp + fn else np.nan,
        "ppv": tp / (tp + fp) if tp + fp else np.nan,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else np.nan,
    }


def load_cached_peaks(audit):
    meta = {s["segment_id"]: s for s in audit["segments"]}
    rows, predictions = [], {}
    inputs = np.load(REPORTS / "step2-noise-stress-input-cache.npz")
    run = read(REPORTS / "step2-noise-stress-run.json")
    require(
        digest(REPORTS / "step2-noise-stress-predictions.jsonl") == run["predictions_sha256"],
        "Step-2 prediction hash",
    )
    for line in (REPORTS / "step2-noise-stress-predictions.jsonl").open(encoding="utf-8"):
        p = json.loads(line)
        if p["noise_type"] != "original" and not (p["noise_type"] in ("ma", "em") and p["snr_db"] == -6):
            continue
        sid, noise = p["segment_id"], p["noise_type"]
        s = meta[sid]
        require(
            s["subject_id"] == p["subject_id"] and s["record_id"] == p["record_id"], "Wrong stress identity"
        )
        peaks = p["rpeak"]
        require(
            np.array_equal(inputs[sid + "_refs"], peaks["reference_full_segment"]), "Changed beat references"
        )
        check30 = rescore_peaks(
            peaks["reference_full_segment"], peaks["detected_full_segment"], s["sampling_rate"], seconds=30
        )
        require(
            all(np.isclose(check30[k], peaks[k], equal_nan=True) for k in check30),
            "30-second cache rescore mismatch",
        )
        predictions[(sid, noise)] = p
        for i, w in enumerate(p["qdb_native_windows"]):
            require(w["start"] == 10 * i and w["end"] == 10 * (i + 1), "Wrong native boundaries")
            metric = rescore_peaks(
                peaks["reference_full_segment"], peaks["detected_full_segment"], s["sampling_rate"], i
            )
            agreement = w["features"]["detector_agreement_sqi"]["components"]
            rows.append(
                {
                    "subject_id": p["subject_id"],
                    "record_id": p["record_id"],
                    "segment_id": sid,
                    "noise_type": noise,
                    "snr_db": p["snr_db"],
                    "window_index": i,
                    "window_id": f"{sid}:{i}",
                    "stress_id": f"{sid}:{i}:{noise}",
                    "sampling_rate": s["sampling_rate"],
                    "window_start_seconds": i * 10,
                    "source_start_sample": s["start_sample"] + i * round(10 * s["sampling_rate"]),
                    "qdb_class": w["qdb_quality_class"],
                    "native_qdb_label": None,
                    **{f"p{c}": w["qdb_class_probabilities"][f"class_{c}"] for c in (1, 2, 3)},
                    "challenge_probability_30s": p["metrics"]["challenge_probability"],
                    "challenge_warning_30s": p["metrics"]["challenge_warning"],
                    "cached_f1_30s": peaks["f1"],
                    **metric,
                    **{k: v["value"] if v["available"] else np.nan for k, v in w["features"].items()},
                    **{k: agreement.get(k) for k in ("n_detector_a", "n_detector_b", "n_matched")},
                }
            )
    inputs.close()
    frame = pd.DataFrame(rows)
    require(len(frame) == 1296 and len(predictions) == 432, "Incomplete selected cache")
    original = frame[frame.noise_type == "original"][["window_id", "f1", "sensitivity", "ppv"]]
    severe = frame[frame.noise_type != "original"].merge(
        original, on="window_id", suffixes=("", "_original"), validate="many_to_one"
    )
    severe["f1_change_from_original"] = severe.f1 - severe.f1_original
    return frame, severe, predictions


def select_severe(severe):
    # Sampling strata describe this application's outcome only. They are NOT QDB labels.
    failure = ((severe.sensitivity <= 0.70) | (severe.ppv <= 0.70)) & (
        severe.f1_change_from_original <= -0.15
    )
    control = (severe.sensitivity >= 0.90) & (severe.ppv >= 0.90) & (severe.f1_change_from_original >= -0.05)
    selections, coverage = [], []
    for label, mask in (("objective_failure", failure), ("successful_control", control)):
        for noise in ("ma", "em"):
            eligible = severe[mask & (severe.noise_type == noise)].copy()
            eligible["selection_hash"] = eligible.stress_id.map(stable_key)
            candidates = eligible.sort_values("selection_hash").drop_duplicates("subject_id")
            chosen = candidates.head(10).assign(subset=label)
            selections.append(chosen)
            coverage.append(
                {
                    "noise_type": noise,
                    "subset": label,
                    "eligible_windows": len(eligible),
                    "eligible_subjects": eligible.subject_id.nunique(),
                    "selected_windows": len(chosen),
                }
            )
    selected = pd.concat(selections, ignore_index=True)
    require(not selected.stress_id.duplicated().any(), "Repeated severe case")
    return selected, coverage


def compare_stress(selected, source, features, model):
    rows, distances = [], []
    for _, case in selected.iterrows():
        for cls in (1, 2, 3):
            for scope in ("all_subjects", "non105"):
                reference = source[source.quality_class == cls]
                if scope == "non105":
                    reference = reference[reference.subject_id != "105"]
                for feature in features:
                    valid, weights = balanced_weights(reference, feature)
                    value = case[feature]
                    pct = (
                        float(
                            weights[valid[feature] < value].sum()
                            + 0.5 * weights[valid[feature] == value].sum()
                        )
                        if np.isfinite(value) and len(valid)
                        else np.nan
                    )
                    rows.append(
                        {
                            "stress_id": case.stress_id,
                            "subject_id": case.subject_id,
                            "noise_type": case.noise_type,
                            "subset": case.subset,
                            "reference_class": cls,
                            "reference_scope": scope,
                            "feature": feature,
                            "value": value,
                            "subject_balanced_midrank_percentile": 100 * pct,
                        }
                    )
    # A descriptive geometry only: imputed frozen-standardized base SQIs, equal-subject mean centroid.
    _, source_z, _, _ = feature_space(source, model)
    _, stress_z, _, _ = feature_space(selected, model)
    n = len(model["feature_list"])
    zframe = pd.DataFrame(source_z[:, :n], columns=model["feature_list"], index=source.index)
    for cls in (1, 2, 3):
        for scope in ("all_subjects", "non105"):
            ref = source[
                (source.quality_class == cls) & ((source.subject_id != "105") if scope == "non105" else True)
            ]
            by_subject = zframe.loc[ref.index].assign(subject_id=ref.subject_id).groupby("subject_id").mean()
            centroid = by_subject.mean().to_numpy()
            for i, (_, case) in enumerate(selected.iterrows()):
                distances.append(
                    {
                        "stress_id": case.stress_id,
                        "noise_type": case.noise_type,
                        "subset": case.subset,
                        "reference": f"C{cls}_{scope}_balanced_centroid",
                        "rms_frozen_standardized_distance": np.sqrt(
                            np.mean((stress_z[i, :n] - centroid) ** 2)
                        ),
                    }
                )
    c3 = source[source.quality_class == 3]
    for subject, ref in c3.groupby("subject_id"):
        centroid = zframe.loc[ref.index].median().to_numpy()
        for i, (_, case) in enumerate(selected.iterrows()):
            distances.append(
                {
                    "stress_id": case.stress_id,
                    "noise_type": case.noise_type,
                    "subset": case.subset,
                    "reference": f"C3_subject_{subject}_median",
                    "rms_frozen_standardized_distance": np.sqrt(np.mean((stress_z[i, :n] - centroid) ** 2)),
                }
            )
    return pd.DataFrame(rows), pd.DataFrame(distances)


def acquisition_metadata(audit, step2):
    rows, intervals, headers = [], {}, {}
    with zipfile.ZipFile(audit["archive"]) as archive:
        root = audit["schema_evidence"]["reader_member"].rsplit("/", 1)[0]
        sums = {
            p.lstrip("*"): h
            for h, p in (
                line.split(maxsplit=1)
                for line in archive.read(root + "/SHA256SUMS.txt").decode().splitlines()
            )
        }
        for record in audit["records"]:
            rid = record["recording_id"]
            header_name = record["dat_member"].replace(".dat", ".hea")
            ann_name = record["dat_member"].replace("_ECG.dat", "_ANN.csv")
            for name in (header_name, ann_name):
                require(
                    hashlib.sha256(archive.read(name)).hexdigest() == sums[name[len(root) + 1 :]],
                    "QDB metadata SHA256 mismatch",
                )
            header = archive.read(header_name).decode()
            fields = header.splitlines()[1].split()
            match = re.fullmatch(r"([\d.]+)\((-?\d+)\)/(\w+)", fields[2])
            require(match is not None, "Unsupported QDB gain schema")
            gain, baseline, unit = float(match[1]), int(match[2]), match[3]
            headers[rid] = {"raw_header": header, "gain": gain, "baseline": baseline, "units": unit}
            intervals[rid] = merge_same_class(
                annotation_streams(archive.read(ann_name), record["sample_count"])[3]
            )
            rows.append(
                {
                    "dataset": "BUT_QDB",
                    "record_id": rid,
                    "subject_id": record["subject_id"],
                    "sampling_rate": record["sampling_rate"],
                    "wfdb_format": fields[1],
                    "header_adc_resolution_field": int(fields[3]),
                    "adc_bits_established": None,
                    "gain_counts_per_unit": gain,
                    "units": unit,
                    "baseline_counts": baseline,
                    "encoded_step_mv": 0.001 / gain,
                    "raw_header": header,
                    "interpretation": "Format 16 stores integers; header resolution 0 leaves physical ADC bits unspecified. Gain gives encoded step, not effective ADC precision.",
                }
            )
        local_docs = {
            "archive_has_label_definition_prose": False,
            "local_reader": audit["schema_evidence"],
            "local_annotators_file": archive.read(root + "/ANNOTATORS").decode(),
            "local_repository_class_meanings": "docs/BUT_QDB_RESEARCH.md: Annotation provenance table",
            "limitation": "Archive reader establishes layout, not full labeling instructions. No local clinical adjudication manual found.",
            "official_supplement_url": "https://physionet.org/content/butqdb/1.0.0/",
            "official_c3_exact_quote": "QRS complexes cannot be detected reliably and the signal is unsuitable for any analysis.",
            "class1_meaning_paraphrase": "P, T and QRS forms and their boundaries are sufficiently clear for reliable measurement.",
            "class2_meaning_paraphrase": "Noise prevents reliable detailed fiducial measurements, while QRS detection remains reliable.",
            "official_supplement_checked": "2026-09-13",
            "official_method_paraphrase": "The public source explicitly identifies three experts plus consensus, a Faros 180 device, and 1000 Hz ECG. This supplements incomplete local methodology; it does not describe our proposed review form.",
        }
    for record in step2["mitdb"]:
        ch = record["channel_index"]
        fields = record["raw_header"].splitlines()[ch + 1].split()
        rows.append(
            {
                "dataset": "MIT_BIH",
                "record_id": record["record_id"],
                "subject_id": record["subject_id"],
                "sampling_rate": record["sampling_rate"],
                "wfdb_format": record["format"][ch],
                "header_adc_resolution_field": int(fields[3]),
                "adc_bits_established": int(fields[3]),
                "gain_counts_per_unit": record["wfdb_adc_gain"][ch],
                "units": record["wfdb_units"][ch],
                "baseline_counts": record["baseline"][ch],
                "encoded_step_mv": 1 / record["wfdb_adc_gain"][ch],
                "raw_header": record["raw_header"],
                "interpretation": "Selected lead; mV default corroborated in bundled intro.htm; 11-bit header resolution.",
            }
        )
    return pd.DataFrame(rows), intervals, headers, local_docs


def verify_native_labels(source, intervals):
    checked = 0
    for rid, group in source.groupby("recording_id"):
        regions = np.asarray(intervals[rid])
        starts = group.start_sample.to_numpy()
        idx = np.searchsorted(regions[:, 0], starts, side="right") - 1
        require((idx >= 0).all(), "Window outside consensus")
        require((group.end_sample.to_numpy() <= regions[idx, 1]).all(), "Window crosses consensus boundary")
        require(
            np.array_equal(group.quality_class.to_numpy(), regions[idx, 2]), "Native consensus label changed"
        )
        checked += len(group)
    return checked


def preservation_check():
    before = read(REPORTS / "step4-qdb-preservation-before.json")
    after = {name: digest(ROOT / name) for name in before}
    changed = [name for name in before if before[name] != after[name]]
    require(not changed, f"Protected artifacts changed: {changed}")
    return {
        "protected_files": len(before),
        "changed": changed,
        "all_hashes_unchanged": True,
        "before_manifest_sha256": digest(REPORTS / "step4-qdb-preservation-before.json"),
        "after": after,
    }


def capture_preservation():
    """Snapshot existing protected files on a fresh run; exclude only Step-4 work and caches."""
    target = REPORTS / "step4-qdb-preservation-before.json"
    if target.exists():
        return
    skip = {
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
    before = {}
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in skip and not d.startswith("step4-"))
        for name in sorted(files):
            if name.startswith(("step4-", "step4_", "test_step4")) or name.endswith(".pyc"):
                continue
            path = Path(folder) / name
            before[path.relative_to(ROOT).as_posix()] = digest(path)
    write_json(target.name, before)


def main():
    require(
        not (REPORTS / "step4-qdb-target-audit.json").exists(), "Step 4 already exists; refusing overwrite"
    )
    capture_preservation()
    model = read(MODEL)
    source, split, audit = load_source(model)
    features = model["feature_list"] + FEATURES_EXTRA
    source["native_id"] = source.recording_id + ":" + source.start_sample.astype(str)
    _, _, _, logits = feature_space(source, model)
    p = softmax(logits, model["temperature"])
    for i in range(3):
        source[f"p{i + 1}"] = p[:, i]
    source["qdb_class"] = p.argmax(axis=1) + 1
    source["margin23"] = logits[:, 1] - logits[:, 2]
    source["template_median_minus_mean"] = (
        source.template_correlation_median - source.template_correlation_mean
    )
    selected, pairs = select_native(source)
    require(
        select_native(source.sample(frac=1, random_state=4))[0].native_id.tolist()
        == selected.native_id.tolist(),
        "Selection depends on input order",
    )
    selected["class_subject_weight"] = (
        1 / selected.groupby(["quality_class", "subject_id"]).native_id.transform("size") / 7
    )
    mass = selected[selected.quality_class == 3].groupby("subject_id").class_subject_weight.sum()
    require(np.allclose(mass, 1 / 7) and len(mass) == 7, "Unbalanced native audit")
    step2 = read(REPORTS / "step2-noise-stress-dataset-audit.json")
    cache_manifest = read(REPORTS / "step2-noise-stress-input-cache-manifest.json")
    require(
        digest(REPORTS / "step2-noise-stress-input-cache.npz") == cache_manifest["sha256"],
        "Input cache hash mismatch",
    )
    require(
        digest(REPORTS / "step2-noise-stress-dataset-audit.json") == cache_manifest["audit_sha256"],
        "Dataset metadata mismatch",
    )
    acquisition, intervals, headers, documentation = acquisition_metadata(audit, step2)
    checked = verify_native_labels(source, intervals)
    summary = native_summary(source, audit, features)
    reference = reference_table(source, features)
    within, direction = within_subject(source, selected, features, model)
    phenotypes = phenotype_distances(source, features, model)
    cached, severe, predictions = load_cached_peaks(step2)
    selected_stress, coverage = select_severe(severe)
    require(
        select_severe(severe.sample(frac=1, random_state=5))[0].stress_id.tolist()
        == selected_stress.stress_id.tolist(),
        "Stress selection not deterministic",
    )
    percentiles, distances = compare_stress(selected_stress, source, features, model)
    _, stress_z, stress_contrib, stress_logits = feature_space(selected_stress, model)
    require(
        np.max(
            np.abs(
                softmax(stress_logits, model["temperature"]) - selected_stress[["p1", "p2", "p3"]].to_numpy()
            )
        )
        < 1e-12,
        "Frozen stress probability parity failed",
    )
    coefficients = pd.read_csv(REPORTS / "step3-qdb-coefficients.csv", float_precision="round_trip")
    names = coefficients.feature.tolist()
    # Reuse Step-3 contributions instead of writing a second full-cache contribution analysis.
    needed = {(f"{r.noise_type}_-6", r.window_id) for _, r in selected_stress.iterrows()}
    contribution_parts = []
    for chunk in pd.read_csv(
        REPORTS / "step3-qdb-logit-contributions.csv", chunksize=25000, float_precision="round_trip"
    ):
        contribution_parts.append(
            chunk[[((c, w) in needed) for c, w in zip(chunk.condition, chunk.window_id)]]
        )
    reused_contributions = pd.concat(contribution_parts, ignore_index=True)
    require(
        len(reused_contributions) == len(selected_stress) * (len(names) + 1),
        "Incomplete reused contributions",
    )
    require(
        not reused_contributions.duplicated(["condition", "window_id", "feature"]).any(),
        "Duplicate contributions",
    )
    for i, (_, row) in enumerate(selected_stress.iterrows()):
        parts = reused_contributions[
            (reused_contributions.condition == f"{row.noise_type}_-6")
            & (reused_contributions.window_id == row.window_id)
        ].set_index("feature")
        require(
            np.allclose(parts.loc[names, "standardized_value"], stress_z[i], rtol=0, atol=1e-12),
            "Cached standardized values differ",
        )
        for cls in range(3):
            require(
                np.allclose(
                    parts.loc[names, f"class{cls + 1}_contribution"],
                    stress_contrib[i, cls],
                    rtol=0,
                    atol=1e-12,
                ),
                "Cached contributions differ",
            )
            require(
                abs(parts[f"class{cls + 1}_contribution"].sum() - stress_logits[i, cls]) < 1e-12,
                "Cached logit sum differs",
            )
    tables = {
        "native-audit-windows": selected,
        "native-matching": pairs,
        "subject-class3-summary": summary[summary.native_class == 3],
        "subject-all-class-summary": summary,
        "within-subject-c2-c3": within,
        "feature-direction-consistency": direction,
        "subject-balanced-reference": reference,
        "subject-phenotype-distances": phenotypes,
        "step2-native-beat-metrics": cached,
        "step2-severe-audit-windows": selected_stress,
        "step2-severe-comparison": percentiles,
        "step2-phenotype-distances": distances,
        "detector-reference-comparison": severe,
        "acquisition-audit": acquisition,
        "selected-logit-contributions": reused_contributions,
    }
    for name, frame in tables.items():
        write_csv(f"step4-qdb-{name}.csv", frame)
    print(
        f"Tables: {len(selected)} native selected; {len(selected_stress)} severe selected; 1296 cached-peak windows rescored",
        flush=True,
    )
    from research.step4_qdb_review_packet import build_packet

    packet = build_packet(selected, selected_stress, pairs, audit, headers, step2, predictions)
    from research.step4_qdb_target_report import build_report

    result = build_report(
        source,
        selected,
        selected_stress,
        severe,
        summary,
        within,
        direction,
        reference,
        phenotypes,
        distances,
        coverage,
        acquisition,
        documentation,
        model,
        split,
        packet,
    )
    write_json("step4-qdb-target-audit.json", result)
    print("Checking all protected before/after hashes", flush=True)
    preservation = preservation_check()
    write_json("step4-qdb-preservation-after.json", preservation.pop("after"))
    write_json(
        "step4-qdb-verification.json",
        {
            "passed": True,
            "native_consensus_windows_checked": checked,
            "native_selection_invariant_to_input_order": True,
            "stress_selection_invariant_to_input_order": True,
            "balanced_subject_mass": mass.to_dict(),
            "subject105_raw_selected_c3_fraction": (
                selected[selected.quality_class == 3].subject_id == "105"
            ).mean(),
            "all_432_cached_30s_metrics_reproduced": True,
            "native_10s_windows_rescored": len(cached),
            "beat_rule": "+/-150 ms existing maximum-cardinality match; both peak lists independently restricted to [window start+0.25, window end-0.25). No cross-window matches; sums need not reproduce 30s counts.",
            "inference_context": "Application detected peaks came from original 30s inference; no claim of independent 10s detector execution.",
            "cache_reference_identity_checked": True,
            "selected_frozen_probability_parity": True,
            "no_detector_inference": True,
            "no_model_training": True,
            "no_sqi_pipeline_extraction": True,
            "primary_sqi_values_reused": True,
            "review_waveform_psd_diagnostics": 24,
            "no_recalibration": True,
            "no_threshold_changes": True,
            "no_runtime_frontend_or_step1_2_3_changes": True,
            "packet": packet,
            "preservation": preservation,
            "source_archive_scope": "Only headers/annotations and selected waveform intervals read. Original published archive hash retained as provenance; no redundant whole-archive hash or full waveform extraction.",
            "input_file_sha256": {
                "native_features": model["metadata"]["feature_file_sha256"],
                "step2_inputs": cache_manifest["sha256"],
                "step3_coefficients": digest(REPORTS / "step3-qdb-coefficients.csv"),
            },
        },
    )
    print("Step 4 complete; Step 5 not started", flush=True)


if __name__ == "__main__":
    main()
