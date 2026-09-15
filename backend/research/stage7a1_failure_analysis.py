"""Frozen Step-7A failure analysis: no fitting, SQIs, waveform decoding or tuning.

Run from backend: python -m research.stage7a1_failure_analysis
Only the new analysis JSON is written; its companion report interprets it.
All examples and metrics come from
saved predictions, frozen coefficients, the feature cache and small annotations.
"""

import hashlib
import json
import math
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.special import expit

from research.prepare_butqdb import annotation_streams, merge_same_class
from research.stage7a_model import DEVELOPMENT, FEATURES, ORDER, TEST, VALIDATION
from research.stage7a_qrs_usability import (
    BASE,
    FEATURE_FILE,
    FROZEN_HASHES,
    MODEL,
    ROOT,
    clean,
    read,
    sha256_file,
    unchanged,
)

SOURCE = BASE / "results/step7a-qrs-usability-results.json"
SOURCE_REPORT = ROOT / "docs/step7a-qrs-usability-baseline.md"
OUTPUT = BASE / "results/step7a1-stage-a-failure-analysis.json"
REPORT = ROOT / "docs/step7a1-stage-a-failure-analysis.md"
KEY = ["subject_id", "recording_id", "start_sample", "end_sample", "quality_class"]


def distribution(values):
    a = np.asarray(values, dtype=float)
    finite = a[np.isfinite(a)]
    result = {"count": len(a), "finite_count": len(finite), "missing_count": len(a) - len(finite)}
    q = [0, 0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99, 1]
    names = ["min", "p01", "p05", "p10", "q25", "median", "q75", "p90", "p95", "p99", "max"]
    result.update(
        dict(zip(names, np.quantile(finite, q).tolist() if len(finite) else [None] * len(q), strict=True))
    )
    result["iqr"] = result["q75"] - result["q25"] if len(finite) else None
    return result


def annotations_for_c3(frame, source):
    """Read small existing consensus CSVs only; never open an ECG payload."""
    audit = read(BASE / "reports/butqdb-label-audit.json")
    records = {r["recording_id"]: r for r in audit["records"]}
    out = frame.copy()
    for name in [
        "transition_grid_adjacent",
        "transition_literal_touch",
        "nearest_transition_seconds",
        "transition_types",
    ]:
        out[name] = pd.Series([None] * len(out), index=out.index, dtype=object)
    accesses = []
    with zipfile.ZipFile(audit["archive"]) as archive:
        prefix = audit["schema_evidence"]["reader_member"].rsplit("/", 1)[0]
        checksum_member = prefix + "/SHA256SUMS.txt"
        checksum_bytes = archive.read(checksum_member)
        checksums = {
            line.split(maxsplit=1)[1].lstrip("*").removeprefix("./"): line.split(maxsplit=1)[0]
            for line in checksum_bytes.decode().splitlines()
            if line.strip()
        }
        accesses.append(
            {"member": checksum_member, "bytes": len(checksum_bytes), "kind": "checksum manifest"}
        )
        for rid in sorted(frame.loc[frame.quality_class.eq(3), "recording_id"].unique()):
            record = records[rid]
            member = record["dat_member"].replace("_ECG.dat", "_ANN.csv")
            raw = archive.read(member)
            digest = hashlib.sha256(raw).hexdigest()
            assert digest == checksums[member.removeprefix(prefix + "/")]
            intervals = merge_same_class(annotation_streams(raw, record["sample_count"])[3])
            starts = np.array([a for a, _, _ in intervals])
            accesses.append(
                {"member": member, "bytes": len(raw), "sha256": digest, "kind": "existing annotation"}
            )
            rows = frame[frame.recording_id.eq(rid) & frame.quality_class.eq(3)]
            for index, row in rows.iterrows():
                position = int(np.searchsorted(starts, row.start_sample, side="right")) - 1
                a, b, cls = intervals[position]
                assert cls == 3 and a <= row.start_sample < row.end_sample <= b
                previous = intervals[position - 1][2] if position else None
                following = intervals[position + 1][2] if position + 1 < len(intervals) else None
                left, right = previous in (1, 2), following in (1, 2)
                adjacent = (left and row.start_sample == math.ceil(a / 10000) * 10000) or (
                    right and row.end_sample == b // 10000 * 10000
                )
                touch = (left and row.start_sample == a) or (right and row.end_sample == b)
                distances = ([float(row.start_sample - a) / 1000] if left else []) + (
                    [float(b - row.end_sample) / 1000] if right else []
                )
                types = ([f"C{previous}->C3"] if left else []) + ([f"C3->C{following}"] if right else [])
                out.loc[index, "transition_grid_adjacent"] = bool(adjacent)
                out.loc[index, "transition_literal_touch"] = bool(touch)
                out.loc[index, "nearest_transition_seconds"] = min(distances) if distances else None
                out.loc[index, "transition_types"] = ";".join(types)
    assert source["verification"]["raw_windows_checked"] == len(frame)
    return out, accesses


def enrich(frame, features, source):
    states = {"loso:" + fold["held_out_subject"]: fold["fit"] for fold in source["loso_folds"]}
    states["final"] = source["final_fit"]
    frame["model_key"] = ["loso:" + s if s in DEVELOPMENT else "final" for s in frame.subject_id]
    for column in ["logit", "intercept", "absolute_margin"] + ["contribution:" + k for k in ORDER]:
        frame[column] = np.nan
    for name in FEATURES:
        frame["support:" + name] = "not_scored"
        frame["outside_p01_p99:" + name] = False
        frame["outside_p05_p95:" + name] = False
    supports, errors = {}, []
    for key, state in states.items():
        assert state["feature_order"] == list(ORDER) and state["threshold"] == 0.5
        training = features[features.subject_id.isin(state["training_subjects"])]
        assert set(training.subject_id) <= set(DEVELOPMENT)
        supports[key] = {name: distribution(training[name]) for name in FEATURES}
        use = frame.model_key.eq(key) & frame.p_qrs_unreliable.notna()
        held = frame.loc[use]
        x = held[list(FEATURES)].to_numpy(float)
        missing = np.isnan(x)
        transformed = np.column_stack(
            [np.where(missing, state["imputation_medians"], x), missing.astype(float)]
        )
        terms = transformed * np.array(state["coefficients"])
        logits = terms.sum(axis=1) + state["intercept"]
        error = np.max(np.abs(expit(logits) - held.p_qrs_unreliable.to_numpy())) if len(held) else 0.0
        assert error < 1e-13
        errors.append(float(error))
        frame.loc[use, "logit"] = logits
        frame.loc[use, "absolute_margin"] = np.abs(logits)
        frame.loc[use, "intercept"] = state["intercept"]
        for j, name in enumerate(ORDER):
            frame.loc[use, "contribution:" + name] = terms[:, j]
        for j, name in enumerate(FEATURES):
            limits = supports[key][name]
            values = x[:, j]
            status = np.full(len(values), "inside", dtype=object)
            status[values < limits["min"]] = "below_min"
            status[values > limits["max"]] = "above_max"
            status[missing[:, j]] = "missing"
            frame.loc[use, "support:" + name] = status
            frame.loc[use, "outside_p01_p99:" + name] = (values < limits["p01"]) | (values > limits["p99"])
            frame.loc[use, "outside_p05_p95:" + name] = (values < limits["p05"]) | (values > limits["p95"])
    return frame, states, supports, max(errors)


def runs(group):
    items = []
    for rid, rows in group.groupby("recording_id", sort=True):
        for row in rows.sort_values("start_sample").itertuples():
            if items and items[-1]["recording_id"] == rid and items[-1]["end_sample"] == row.start_sample:
                items[-1]["end_sample"] = row.end_sample
                items[-1]["windows"] += 1
            else:
                items.append(
                    {
                        "recording_id": rid,
                        "start_sample": row.start_sample,
                        "end_sample": row.end_sample,
                        "windows": 1,
                    }
                )
    for item in items:
        item.update(start_seconds=item["start_sample"] / 1000, end_seconds=item["end_sample"] / 1000)
    lengths = [r["windows"] for r in items]
    return {
        "error_windows": len(group),
        "run_count": len(items),
        "isolated_runs": sum(v == 1 for v in lengths),
        "longest_run_windows": max(lengths) if lengths else 0,
        "median_run_windows": float(np.median(lengths)) if lengths else None,
        "major_clusters": sorted(items, key=lambda r: (-r["windows"], r["recording_id"], r["start_sample"]))[
            :3
        ],
        "all_runs": items,
    }


def cohort_summary(group):
    terms = {name: distribution(group["contribution:" + name]) for name in ORDER}
    any_outside = group[["support:" + name for name in FEATURES]].isin(["below_min", "above_max"]).any(axis=1)
    complete = group[["support:" + name for name in FEATURES]].eq("inside").all(axis=1)
    return {
        "count": len(group),
        "cache_rows": group.index.tolist(),
        "subjects": dict(Counter(group.subject_id)),
        "native_classes": dict(Counter(group.quality_class)),
        "models": dict(Counter(group.model_key)),
        "features": {name: distribution(group[name]) for name in FEATURES},
        "logit": distribution(group.logit),
        "probability": distribution(group.p_qrs_unreliable),
        "absolute_margin": distribution(group.absolute_margin),
        "intercept": distribution(group.intercept),
        "contributions": terms,
        "contribution_ranking_by_absolute_median": sorted(
            ORDER, key=lambda k: abs(terms[k]["median"] or 0), reverse=True
        ),
        "missing_patterns": dict(Counter(group.missing_pattern)),
        "missingness_strata": {
            pattern: {
                "count": len(part),
                "subjects": dict(Counter(part.subject_id)),
                "native_classes": dict(Counter(part.quality_class)),
                "probability": distribution(part.p_qrs_unreliable),
                "logit": distribution(part.logit),
                "contributions": {name: distribution(part["contribution:" + name]) for name in ORDER},
            }
            for pattern, part in group.groupby("missing_pattern", sort=True)
        },
        "support": {
            "any_range_exceedance": int(any_outside.sum()),
            "no_range_exceedance": int((~any_outside).sum()),
            "all_three_present_and_inside": int(complete.sum()),
            "per_feature": {name: dict(Counter(group["support:" + name])) for name in FEATURES},
            "outside_p01_p99": {name: int(group["outside_p01_p99:" + name].sum()) for name in FEATURES},
            "outside_p05_p95": {name: int(group["outside_p05_p95:" + name].sum()) for name in FEATURES},
        },
        "transition": {
            "applicable_c3": int(group.quality_class.eq(3).sum()),
            "grid_adjacent": int(group.transition_grid_adjacent.eq(True).sum()),
            "literal_touch": int(group.transition_literal_touch.eq(True).sum()),
            "nearest_transition_seconds": distribution(group.nearest_transition_seconds),
        },
        "temporal": {str(s): runs(g) for s, g in group.groupby("subject_id", sort=True)},
    }


def define_cohorts(frame):
    dev = frame.subject_id.isin(DEVELOPMENT)
    test = frame.subject_id.isin(TEST)
    c3 = frame.quality_class.eq(3)
    yes, no = frame.p_qrs_unreliable.ge(0.5), frame.p_qrs_unreliable.lt(0.5)
    masks = {
        "A_dev_false_usable": dev & c3 & no,
        "B_dev_correct_c3": dev & c3 & yes,
        "C_124_false_unreliable": frame.subject_id.eq("124") & ~c3 & yes,
        "C_124_correct_usable": frame.subject_id.eq("124") & ~c3 & no,
        "D_111_false_usable": test & c3 & no,
        "E_111_correct_c3": test & c3 & yes,
        "F_test_false_unreliable": test & ~c3 & yes,
        "F_test_correct_usable": test & ~c3 & no,
    }
    for subject in ("100", "105", "114"):
        masks[subject + "_false_usable"] = masks["A_dev_false_usable"] & frame.subject_id.eq(subject)
        masks[subject + "_correct_c3"] = masks["B_dev_correct_c3"] & frame.subject_id.eq(subject)
    expected = {
        "A_dev_false_usable": 62,
        "B_dev_correct_c3": 4798,
        "C_124_false_unreliable": 73,
        "C_124_correct_usable": 121,
        "D_111_false_usable": 23,
        "E_111_correct_c3": 220,
        "F_test_false_unreliable": 652,
        "F_test_correct_usable": 7001,
    }
    for key, count in expected.items():
        assert int(masks[key].sum()) == count
    return {key: frame.loc[mask] for key, mask in masks.items()}


def probability_analysis(frame, source):
    output = {}
    for name, subjects in [("development_oof", DEVELOPMENT), ("validation", VALIDATION), ("test", TEST)]:
        part = frame[frame.subject_id.isin(subjects)]
        bins = []
        for old in source["populations"][name]["calibration_table"]:
            selected = part[
                part.p_qrs_unreliable.ge(old["lower"])
                & (
                    part.p_qrs_unreliable.lt(old["upper"])
                    if old["upper"] < 1
                    else part.p_qrs_unreliable.le(1)
                )
            ]
            assert len(selected) == old["count"]
            bins.append(
                {
                    **old,
                    "usable_count": int(selected.quality_class.ne(3).sum()),
                    "c3_count": int(selected.quality_class.eq(3).sum()),
                    "missing_patterns_by_target": {
                        target: dict(Counter(selected.loc[mask, "missing_pattern"]))
                        for target, mask in [
                            ("usable", selected.quality_class.ne(3)),
                            ("c3", selected.quality_class.eq(3)),
                        ]
                    },
                }
            )
        output[name] = {
            "native_count": len(part),
            "native_c3_prevalence": float(part.quality_class.eq(3).mean()),
            "overall": distribution(part.p_qrs_unreliable),
            "by_target": {
                key: distribution(part.loc[mask, "p_qrs_unreliable"])
                for key, mask in [("usable", part.quality_class.ne(3)), ("c3", part.quality_class.eq(3))]
            },
            "by_native_class": {
                str(c): distribution(part.loc[part.quality_class.eq(c), "p_qrs_unreliable"])
                for c in (1, 2, 3)
            },
            "fixed_bins_reused": bins,
            "saved_metrics": source["populations"][name]["metrics"],
        }
    return output


def training_missingness_support(frame, states):
    result = {}
    for key, state in states.items():
        training = frame[frame.subject_id.isin(state["training_subjects"])].copy()
        weights = state["weighting"]["per_subject"]
        training["saved_weight"] = [
            weights[row.subject_id]["weight_mass"][str(int(row.quality_class == 3))]
            / weights[row.subject_id]["raw_counts"][str(int(row.quality_class == 3))]
            for row in training.itertuples()
        ]
        result[key] = {
            pattern: {
                target: {
                    "count": len(part),
                    "subjects": dict(Counter(part.subject_id)),
                    "saved_training_weight_mass": float(part.saved_weight.sum()),
                }
                for target, part in [
                    ("usable", group[group.quality_class.ne(3)]),
                    ("c3", group[group.quality_class.eq(3)]),
                ]
            }
            for pattern, group in training.groupby("missing_pattern", sort=True)
        }
    return result


def coefficient_analysis(source):
    rows = [
        {
            "held_out": fold["held_out_subject"],
            "coefficients": fold["fit"]["coefficients"],
            "intercept": fold["fit"]["intercept"],
            "missing_patterns": fold["fit"]["missing_pattern_counts"],
            "coefficient_l2_norm": float(np.linalg.norm(fold["fit"]["coefficients"])),
        }
        for fold in source["loso_folds"]
    ]
    matrix = np.array([row["coefficients"] for row in rows])
    summary = {
        name: {
            **distribution(matrix[:, j]),
            "sign_counts": {
                "negative": int((matrix[:, j] < 0).sum()),
                "zero": int((matrix[:, j] == 0).sum()),
                "positive": int((matrix[:, j] > 0).sum()),
            },
        }
        for j, name in enumerate(ORDER)
    }
    focus = {}
    for subject in ("100", "105", "114", "124"):
        index = next(i for i, row in enumerate(rows) if row["held_out"] == subject)
        others = np.delete(matrix, index, axis=0)
        focus[subject] = {
            "coefficient_minus_other_fold_median": dict(
                zip(ORDER, (matrix[index] - np.median(others, axis=0)).tolist(), strict=True)
            ),
            "row": rows[index],
        }
    weights = source["final_fit"]["weighting"]
    c3_support = {}
    denominator = weights["class_weight_mass"]["1"]
    sum_squares = 0.0
    for subject, item in weights["per_subject"].items():
        count, mass = item["raw_counts"]["1"], item["weight_mass"]["1"]
        if count:
            c3_support[subject] = {
                "raw_c3": count,
                "raw_share": count / 4860,
                "c3_weight_mass": mass,
                "weighted_c3_share": mass / denominator,
                "per_window_weight": mass / count,
                "total_fit_weight_share": item["weight_mass_fraction"],
            }
            sum_squares += mass * mass / count
    return {
        "coefficient_order": list(ORDER),
        "folds": rows,
        "summary": summary,
        "focus": focus,
        "intercept": distribution([r["intercept"] for r in rows]),
        "final": source["final_fit"],
        "c3_support": c3_support,
        "c3_weighted_ess": denominator**2 / sum_squares,
        "whole_fit_weighted_ess": weights["effective_weighted_sample_size"],
        "exclude105_metrics_on105": source["populations"]["development_oof"]["per_subject"]["105"],
    }


def main():
    assert not OUTPUT.exists() and not REPORT.exists(), "Refuse to overwrite an analysis"
    source = read(SOURCE)
    protected = {str(ROOT / k): v for k, v in source["protocol"]["protected_sha256"].items()}
    protected.update({str(p): sha256_file(p) for p in (SOURCE, SOURCE_REPORT, MODEL, Path(__file__))})
    unchanged(protected)
    assert sha256_file(MODEL) == source["model_sha256"]
    unchanged({str(BASE / "models" / name): value for name, value in FROZEN_HASHES.items()})
    features = pd.read_csv(
        FEATURE_FILE, dtype={"subject_id": str, "recording_id": str}, float_precision="round_trip"
    )
    frame = (
        pd.DataFrame(source["window_rows"], columns=source["window_columns"])
        .set_index("cache_row")
        .sort_index()
    )
    assert frame.index.tolist() == list(range(len(features))) and len(frame) == 31557
    for column in KEY:
        assert frame[column].tolist() == features[column].tolist()
    for column in FEATURES:
        frame[column] = features[column].to_numpy()
    frame["start_seconds"], frame["end_seconds"] = frame.start_sample / 1000, frame.end_sample / 1000
    with (
        patch(
            "sklearn.linear_model.LogisticRegression.fit",
            side_effect=RuntimeError("Fitting forbidden in Step 7A.1"),
        ),
        patch(
            "app.quality.features.extract_features",
            side_effect=RuntimeError("SQI recomputation forbidden in Step 7A.1"),
        ),
    ):
        frame, states, supports, parity = enrich(frame, features, source)
        missing_support = training_missingness_support(frame, states)
        frame, accesses = annotations_for_c3(frame, source)
        groups = define_cohorts(frame)
        cohorts = {key: cohort_summary(group) for key, group in groups.items()}
        comparisons = [
            ("100_false_usable", "100_correct_c3"),
            ("114_false_usable", "114_correct_c3"),
            ("D_111_false_usable", "E_111_correct_c3"),
            ("C_124_false_unreliable", "C_124_correct_usable"),
            ("A_dev_false_usable", "B_dev_correct_c3"),
            ("F_test_false_unreliable", "F_test_correct_usable"),
            ("105_false_usable", "105_correct_c3"),
        ]
        contrasts = []
        for error, correct in comparisons:
            contrasts.append(
                {
                    "error": error,
                    "correct": correct,
                    "median_contribution_difference": {
                        name: cohorts[error]["contributions"][name]["median"]
                        - cohorts[correct]["contributions"][name]["median"]
                        for name in ORDER
                    },
                    "median_logit_difference": cohorts[error]["logit"]["median"]
                    - cohorts[correct]["logit"]["median"],
                }
            )
        subject_features = {
            s: {
                target: {name: distribution(group[name]) for name in FEATURES}
                for target, group in [
                    ("usable", frame[frame.subject_id.eq(s) & frame.quality_class.ne(3)]),
                    ("c3", frame[frame.subject_id.eq(s) & frame.quality_class.eq(3)]),
                ]
            }
            for s in ("100", "105", "113", "114", "124", "111")
        }
        # Same-subject usable distributions let readers assess feature overlap;
        # no classifier, nearest-neighbor rule or new predictor is introduced.
        overlap = {}
        for subject, error_key in [
            ("100", "100_false_usable"),
            ("114", "114_false_usable"),
            ("111", "D_111_false_usable"),
        ]:
            overlap[subject] = {}
            for name in FEATURES:
                a, b = cohorts[error_key]["features"][name], subject_features[subject]["usable"][name]
                overlap[subject][name] = {
                    "error_iqr": [a["q25"], a["q75"]],
                    "same_subject_usable_iqr": [b["q25"], b["q75"]],
                    "iqr_intersects": bool(max(a["q25"], b["q25"]) <= min(a["q75"], b["q75"]))
                    if a["q25"] is not None and b["q25"] is not None
                    else None,
                }
        probability = probability_analysis(frame, source)
        coefficients = coefficient_analysis(source)
    errors = pd.concat(
        [
            groups[k]
            for k in [
                "A_dev_false_usable",
                "C_124_false_unreliable",
                "D_111_false_usable",
                "F_test_false_unreliable",
            ]
        ]
    ).sort_index()
    assert errors.index.is_unique and len(errors) == 810
    error_columns = [
        "subject_id",
        "recording_id",
        "start_sample",
        "end_sample",
        "quality_class",
        "model_key",
        "p_qrs_unreliable",
        "logit",
        "absolute_margin",
        "intercept",
        "missing_pattern",
    ]
    error_columns += (
        list(FEATURES) + ["contribution:" + k for k in ORDER] + ["support:" + k for k in FEATURES]
    )
    error_columns += ["outside_p01_p99:" + k for k in FEATURES] + ["outside_p05_p95:" + k for k in FEATURES]
    error_columns += [
        "transition_grid_adjacent",
        "transition_literal_touch",
        "nearest_transition_seconds",
        "transition_types",
    ]
    counts = {}
    for name, subjects in [("development_oof", DEVELOPMENT), ("validation", VALIDATION), ("test", TEST)]:
        counts[name] = {}
        for subject in subjects:
            group = frame[frame.subject_id.eq(subject)]
            counts[name][subject] = {
                "c3_false_usable": int((group.quality_class.eq(3) & group.p_qrs_unreliable.lt(0.5)).sum()),
                "false_unreliable_by_native_class": {
                    str(c): int((group.quality_class.eq(c) & group.p_qrs_unreliable.ge(0.5)).sum())
                    for c in (1, 2)
                },
                "abstentions": int(group.p_qrs_unreliable.isna().sum()),
            }
    unchanged(protected)
    result = {
        "analysis": "Step 7A.1; frozen failure analysis only",
        "created_utc": datetime.now(UTC).isoformat(),
        "threshold": 0.5,
        "cohort_counts_by_subject": counts,
        "cohorts": cohorts,
        "comparisons": contrasts,
        "subject_target_feature_distributions": subject_features,
        "marginal_iqr_overlap": overlap,
        "relevant_training_support": supports,
        "training_missingness_support": missing_support,
        "coefficient_stability_and_subject105": coefficients,
        "probability_analysis": probability,
        "abstentions": frame[frame.p_qrs_unreliable.isna()][
            KEY + list(FEATURES) + ["stage_a_status", "missing_pattern"]
        ].to_dict("records"),
        "transition_method": "First/last complete 10-second window in a merged C3 run touching a C1/C2 run; boundary may fall in an adjacent ineligible native window. Literal sample-boundary touch counted separately. Class-0/record-end edges are not C1/C2 transitions. No relabeling or segmentation change.",
        "margin_method": "Absolute frozen linear logit; threshold 0.5 is logit zero. Descriptive quantiles only, no new threshold or confidence calibration.",
        "contribution_method": "Relevant held-out LOSO model for each development row; final frozen model only for validation/test. Sum beta*x plus intercept verified against saved probabilities. Medians of terms need not sum to median total; attribution is algebraic, not causal.",
        "support_caution": "Inside marginal min/max does not prove in-distribution behavior or joint/conditional support. Missing values are not treated as inside range. Quantile tails are descriptive, never an OOD gate.",
        "annotation_access": accesses,
        "raw_trace_review": {
            "performed": False,
            "waveform_windows_decoded": 0,
            "status": "Decision after cached analysis; no raw inspection has occurred",
        },
        "acquisition_headers_reused": [
            v for v in source["raw_source_checks"] if v["subject_id"] in ("100", "105", "114", "124", "111")
        ],
        "error_row_columns": ["cache_row"] + error_columns,
        "error_rows": [[int(i)] + row.tolist() for i, row in errors[error_columns].iterrows()],
        "verification": {
            "saved_probability_max_error": parity,
            "all_cohort_counts_asserted": True,
            "four_frozen_model_hashes": {**FROZEN_HASHES, MODEL.name: source["model_sha256"]},
            "protected_sha256": {Path(k).relative_to(ROOT).as_posix(): v for k, v in protected.items()},
            "all_protected_hashes_unchanged": True,
            "fits_run": 0,
            "sqis_recomputed": 0,
            "thresholds_changed": 0,
            "raw_waveforms_decoded": 0,
            "runtime_or_ui_changes": False,
        },
    }
    OUTPUT.parent.mkdir(exist_ok=True)
    with OUTPUT.open("x", encoding="utf-8") as stream:
        json.dump(clean(result), stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(
        json.dumps(
            clean(
                {
                    "status": "numeric_analysis_complete",
                    "counts": counts,
                    "cohorts": {
                        k: {
                            "n": v["count"],
                            "feature_medians": {n: s["median"] for n, s in v["features"].items()},
                            "logit": v["logit"],
                            "probability_median": v["probability"]["median"],
                            "contribution_medians": {n: s["median"] for n, s in v["contributions"].items()},
                            "range_exceedance": v["support"]["any_range_exceedance"],
                            "missing": v["missing_patterns"],
                            "transition_adjacent": v["transition"]["grid_adjacent"],
                        }
                        for k, v in cohorts.items()
                    },
                    "parity": parity,
                }
            ),
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
