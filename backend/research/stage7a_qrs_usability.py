"""Run only Step 7A: raw validity verification, nine LOSO fits and one final fit.

From backend: .venv/Scripts/python.exe -u -m research.stage7a_qrs_usability
Existing outputs are never replaced by a second experiment.
"""

import hashlib
import json
import platform
import re
import tempfile
import time
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from threadpoolctl import threadpool_limits

from research.evaluate_challenge2017_on_butqdb import unchanged
from research.prepare_butqdb import annotation_streams, complete_windows, pack_record, sha256_file
from research.stage7a_model import (
    CONFIG,
    DEVELOPMENT,
    FEATURE_VERSION,
    FEATURES,
    ORDER,
    SKLEARN_VERSION,
    TEST,
    THRESHOLD,
    VALIDATION,
    eligible_mask,
    fit_stage_a,
    native_targets,
    score_features,
    stage0,
)

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "backend/research"
MODELS = BASE / "models"
REPORTS = BASE / "reports"
MODEL = MODELS / "stage7a-qrs-usability-logistic-research.json"
RESULT = BASE / "results/step7a-qrs-usability-results.json"
REPORT = ROOT / "docs/step7a-qrs-usability-baseline.md"
FEATURE_FILE = MODELS / "butqdb-sqi-v2-research.features.csv"
KEY = ["subject_id", "recording_id", "start_sample", "end_sample"]
FROZEN_HASHES = {
    "butqdb-sqi-v2-research.json": "a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794",
    "challenge2017-noise-sqi-v1.json": "9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a",
    "challenge2011-sqi-v2-research.json": "0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031",
}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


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


def write(path, value, exclusive=False):
    path.parent.mkdir(exist_ok=True)
    with path.open("x" if exclusive else "w", encoding="utf-8") as stream:
        json.dump(clean(value), stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def protected_files():
    paths = [MODELS / name for name in FROZEN_HASHES]
    paths += [FEATURE_FILE, FEATURE_FILE.with_suffix(".metadata.json")]
    paths += list((ROOT / "backend/app").rglob("*.py"))
    paths += list((ROOT / "backend/research").glob("*.py"))
    paths += list((ROOT / "backend/tests").glob("*.py"))
    paths += [
        p
        for p in REPORTS.iterdir()
        if p.is_file() and (p.name.startswith("step") or p.name.startswith("butqdb-"))
    ]
    paths += list((BASE / "results").glob("*.json"))
    paths += list((ROOT / "docs").glob("*.md"))
    paths += [
        p
        for directory in ["frontend/app", "frontend/components", "frontend/lib", "frontend/types"]
        for p in (ROOT / directory).rglob("*")
        if p.suffix in (".ts", ".tsx", ".css")
    ]
    return {str(p): sha256_file(p) for p in sorted(set(paths)) if p not in (MODEL, RESULT, REPORT)}


def verify_partition_cache(frame, subjects):
    part = frame[frame.subject_id.isin(subjects)].copy()
    if set(part.subject_id) != set(subjects) or part.duplicated(KEY).any():
        raise ValueError("Missing subject or duplicate native window key")
    if set(part.dataset_source) != {"BUT_QDB"} or set(part.feature_version) != {FEATURE_VERSION}:
        raise ValueError("Unexpected source or feature version")
    native_targets(part.quality_class)
    if not part.input_finite.eq(True).all():
        raise ValueError("Original cache reports unsupported nonfinite input")
    return part.sort_values(KEY)


def header_calibration(signal):
    match = re.fullmatch(r"([0-9.eE+-]+)\((-?\d+)\)/uV", signal[2])
    if signal[1] != "16" or match is None:
        raise ValueError("Unsupported raw numeric representation or acquisition conversion")
    gain, baseline = float(match[1]), int(match[2])
    if not np.isfinite(gain) or gain <= 0:
        raise ValueError("Invalid acquisition gain")
    return gain, baseline


def waveform_identity(raw, gain, baseline):
    # This conversion is for identity only, after Stage 0 has inspected raw equality.
    physical = (raw.astype("<f8") - baseline) / gain
    physical[raw == -32768] = np.nan
    physical[physical == 0] = 0.0
    return hashlib.sha256(physical.tobytes()).hexdigest()


def verify_raw_partition(frame, records, archive_path, scratch, lineage):
    """Reuse packed-window decoding, but calculate only validity and identities.

    Header and supplied consensus must reproduce the cache exactly. Waveform
    equality is checked on format-16 samples before affine conversion. Identity
    checks then use canonical float64 physical samples with each original
    header's gain/baseline. Constants never establish patient identity.
    """
    checked = frame.copy()
    source_checks = []
    with zipfile.ZipFile(archive_path) as archive:
        for record in records:
            rid = record["recording_id"]
            native = checked[checked.recording_id.eq(rid)].sort_values("start_sample")
            if native.empty:
                raise ValueError(f"No eligible cache rows for {rid}")
            if set(native.subject_id) != {record["subject_id"]}:
                raise ValueError("Recording ancestry conflicts with cached subject IDs")
            header = archive.read(record["dat_member"].replace(".dat", ".hea")).decode().splitlines()
            first, signal = header[0].split(), header[1].split()
            if first[1:4] != ["1", "1000", str(record["sample_count"])]:
                raise ValueError("Unsupported native header/timebase")
            gain, baseline = header_calibration(signal)
            streams = annotation_streams(
                archive.read(record["dat_member"].replace("_ECG.dat", "_ANN.csv")), record["sample_count"]
            )
            expected = complete_windows(streams[3], 10000)
            actual = list(
                native[["start_sample", "end_sample", "quality_class"]].itertuples(index=False, name=None)
            )
            if actual != expected:
                raise ValueError(f"Cache does not reproduce unambiguous supplied native labels: {rid}")
            if not np.array_equal(native.start_time.to_numpy() * 1000, native.start_sample.to_numpy()):
                raise ValueError("Inconsistent cached start timestamps")
            if not np.array_equal(native.end_time.to_numpy() * 1000, native.end_sample.to_numpy()):
                raise ValueError("Inconsistent cached end timestamps")
            if not native.sampling_rate.eq(1000).all():
                raise ValueError("Cache sampling-rate mismatch")
            packed, retained = pack_record(
                archive, {**record, "header": header, "windows": expected}, scratch
            )
            data = np.memmap(packed.with_suffix(".dat"), dtype="<i2", mode="r", shape=(len(native), 10000))
            for index, (row_index, row) in enumerate(native.iterrows()):
                raw = data[index]
                validity = stage0(raw, 1000, missing_sentinel=-32768)
                for key, value in validity.items():
                    checked.loc[row_index, key] = value
                digest = waveform_identity(raw, gain, baseline)
                checked.loc[row_index, "waveform_sha256"] = digest
                checked.loc[row_index, "label_eligible"] = True
                if validity["stage0_status"] == "available":
                    previous = lineage.setdefault(digest, {"subject": row.subject_id, "occurrences": 0})
                    if previous["subject"] != row.subject_id:
                        raise ValueError(
                            "Exact variable waveform shared by distinct subjects; blocked before scoring"
                        )
                    previous["occurrences"] += 1
            del raw, data
            source_checks.append(
                {
                    "recording_id": rid,
                    "subject_id": record["subject_id"],
                    "native_windows_checked": len(native),
                    "label_eligible_windows": len(expected),
                    "full_native_grid_windows": record["sample_count"] // 10000,
                    "label_ineligible_full_windows": record["sample_count"] // 10000 - len(expected),
                    "actual_tail_seconds": record["sample_count"] % 10000 / 1000,
                    "original_dat_sha256": record["expected_dat_sha256"],
                    "packed_bytes": retained,
                    "header": header[:2],
                    "cache_labels_times_and_raw_crc_sha_verified": True,
                }
            )
            print(
                json.dumps(
                    {
                        "phase": "stage0_raw_verified",
                        "recording_id": rid,
                        "windows": len(native),
                        "exclusions": int(checked.loc[native.index, "stage0_status"].ne("available").sum()),
                    }
                ),
                flush=True,
            )
    return checked, source_checks


def apply_model(state, frame):
    output = frame.copy()
    output["p_qrs_unreliable"] = np.nan
    output["stage_a_status"] = "stage0_not_available"
    output["missing_pattern"] = "not_run"
    use = eligible_mask(output)
    if use.any():
        p, reasons, patterns = score_features(state, output.loc[use])
        output.loc[use, "p_qrs_unreliable"] = p
        output.loc[use, "stage_a_status"] = reasons
        output.loc[use, "missing_pattern"] = patterns
    return output


def metric_set(frame):
    all_y = native_targets(frame.quality_class)
    valid = frame.p_qrs_unreliable.notna()
    scored = frame.loc[valid]
    y = native_targets(scored.quality_class)
    p = scored.p_qrs_unreliable.to_numpy(float)
    predicted = p >= THRESHOLD
    tp, fn = int(((y == 1) & predicted).sum()), int(((y == 1) & ~predicted).sum())
    fp, tn = int(((y == 0) & predicted).sum()), int(((y == 0) & ~predicted).sum())
    sensitivity, specificity = ratio(tp, tp + fn), ratio(tn, tn + fp)
    both = set(y) == {0, 1}
    return {
        "native_windows": len(frame),
        "native_usable": int((all_y == 0).sum()),
        "native_unreliable": int((all_y == 1).sum()),
        "stage0_available": int(frame.stage0_status.eq("available").sum()),
        "scored_windows": len(scored),
        "coverage": ratio(len(scored), len(frame)),
        "unscored_usable": int(((all_y == 0) & ~valid.to_numpy()).sum()),
        "unscored_unreliable": int(((all_y == 1) & ~valid.to_numpy()).sum()),
        "confusion": {"tp": tp, "fn": fn, "fp": fp, "tn": tn},
        "sensitivity": sensitivity,
        "specificity": specificity,
        "balanced_accuracy": (sensitivity + specificity) / 2
        if sensitivity is not None and specificity is not None
        else None,
        "precision": ratio(tp, tp + fp),
        "npv": ratio(tn, tn + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "auroc": float(roc_auc_score(y, p)) if both else None,
        "average_precision": float(average_precision_score(y, p)) if both else None,
        "brier_score": float(brier_score_loss(y, p)) if len(y) else None,
        "log_loss": float(log_loss(y, p, labels=[0, 1])) if len(y) else None,
        "c3_called_usable": fn,
        "c3_called_usable_fraction_scored_c3": ratio(fn, tp + fn),
        "c3_called_usable_fraction_all_native_c3": ratio(fn, int((all_y == 1).sum())),
        "stage_a_unreliable_recall_all_native_c3": ratio(tp, int((all_y == 1).sum())),
        "rank_metrics_note": "unavailable without both classes; threshold metrics conditional on scored windows; all-input coverage retained",
    }


def population_summary(frame):
    metric = metric_set(frame)
    strata = {pattern: metric_set(group) for pattern, group in frame.groupby("missing_pattern", sort=True)}
    calibration = []
    scored = frame[frame.p_qrs_unreliable.notna()]
    for i in range(10):
        group = scored[
            (scored.p_qrs_unreliable >= i / 10)
            & ((scored.p_qrs_unreliable < (i + 1) / 10) if i < 9 else (scored.p_qrs_unreliable <= 1))
        ]
        calibration.append(
            {
                "lower": i / 10,
                "upper": (i + 1) / 10,
                "count": len(group),
                "mean_probability": float(group.p_qrs_unreliable.mean()) if len(group) else None,
                "observed_c3_fraction": float(group.quality_class.eq(3).mean()) if len(group) else None,
            }
        )
    return {
        "metrics": metric,
        "per_subject": {str(s): metric_set(g) for s, g in frame.groupby("subject_id", sort=True)},
        "stage0_status_counts": dict(Counter(frame.stage0_status)),
        "stage0_reason_counts": dict(Counter(frame.reason)),
        "stage0_exclusions_by_subject_and_native_class": [
            {"subject_id": str(s), "quality_class": int(c), "reason": str(reason), "windows": len(g)}
            for (s, c, reason), g in frame[frame.stage0_status.ne("available")].groupby(
                ["subject_id", "quality_class", "reason"]
            )
        ],
        "stage_a_status_counts": dict(Counter(frame.stage_a_status)),
        "missingness_strata": strata,
        "calibration_table": calibration,
    }


def percent(value):
    return "unavailable" if value is None else f"{100 * value:.2f}%"


def number(value):
    return "unavailable" if value is None else f"{value:.4f}"


def render_report(result):
    pop = result["populations"]
    final = result["final_fit"]
    lines = [
        "# Step 7A — Stage 0 and QRS-usability logistic baseline",
        "",
        "**Research / Experimental; not deployed.** Native BUT-QDB C3 is QRS unreliable (positive); C1/C2 are usable (negative). No Stage B, frozen-QDB replacement, Challenge changes or external-data fitting. This is exploratory work on known/exposed benchmarks; no certified untouched final source exists.",
        "",
        "## Locked experiment",
        "",
        f"Nine development subjects: {', '.join(DEVELOPMENT)}. Each LOSO model uses the other eight subjects only; the final model uses all nine. Validation {', '.join(VALIDATION)} and test {', '.join(TEST)} remain fit-excluded and are evaluated only after the final model is saved and hashed.",
        "",
        f"Predictor order: `{', '.join(ORDER)}`. `template_correlation_mean` is the existing cache name for template-mean correlation. Existing Welch spectral ratio, XQRS/GQRS agreement and retained-template mean are reused verbatim. No other predictors. Numeric ranges remain [0,1], [0,1], [-1,1]; binary missing flags are unstandardized. No clamping or z-score scaling.",
        "",
        f"One L2 logistic configuration: scikit-learn **{SKLEARN_VERSION}**, `C=1`, `solver=lbfgs`, `l1_ratio=0` (L2 in this version), `tol=1e-8`, `max_iter=1000`, intercept enabled/unpenalized, seed 20260914, `class_weight=None`. Objective: weighted sum of logistic losses + ||beta||²/(2C). No search. Descriptive threshold **0.5**, explicitly requested for this run; Step 6 specified no threshold. No calibration fit: these are **uncalibrated baseline probabilities** under class-and-subject weighting, not deployment risk.",
        "",
        "## Stage 0 and inclusion",
        "",
        "Raw exact equality is checked before affine conversion, normalization, filtering or imputation. Empty/zero-finite input is signal_invalid/no_information; fully finite constant input is signal_invalid/constant_no_information. Unreadable/invalid timebase, partial missingness and unsupported duration are cannot_evaluate with separate reasons. Native format-16 missing sentinels are recognized before scaling. Near-flat variable data, plateaus/clipping and noisy variable ECG are not automatically rejected. Invalid input/timebase takes precedence; partial missingness takes precedence over constancy of its finite subset. Supported duration is exactly round(10×fs) samples, allowing only sample rounding, not a tunable duration band.",
        "",
        "| Population | Cached native windows | Stage-0 available | Stage-0 exclusions | Stage-A scored |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, value in pop.items():
        m = value["metrics"]
        lines.append(
            f"| {name} | {m['native_windows']} | {m['stage0_available']} | {m['native_windows'] - m['stage0_available']} | {m['scored_windows']} |"
        )
    lines += [
        "",
        "Stage-0 reasons: "
        + json.dumps({k: v["stage0_reason_counts"] for k, v in pop.items()})
        + ". Exclusions remain in all-input counts; no learned probability is supplied after a gate failure. Source-label conflicts, if any, remain explicit rather than changing labels.",
        "",
        f"Reused {sum(v['metrics']['native_windows'] for v in pop.values()):,} cached SQI rows; **no SQI recomputation**. Read only BUT-QDB raw members to verify validity, exact waveform identities and cached label/time provenance, using the existing packed-window utility. Unambiguous supplied fourth-stream consensus windows exactly reproduce the cache. Mixed/unannotated windows and true recording tails are outside this native training population; {sum(v['label_ineligible_full_windows'] for v in result['raw_source_checks']):,} full native-grid windows were excluded by that retained label-eligibility rule. Temporary waveform files were removed.",
        "",
        "## Development target support and weighting",
        "",
        "| Subject | C1+C2 usable | C3 unreliable | Share of development C3 | Final-fit weight mass fraction |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for subject, m in pop["development_oof"]["per_subject"].items():
        mass = final["weighting"]["per_subject"].get(subject, {}).get("weight_mass_fraction")
        lines.append(
            f"| {subject} | {m['native_usable']} | {m['native_unreliable']} | {percent(ratio(m['native_unreliable'], pop['development_oof']['metrics']['native_unreliable']))} | {percent(mass)} |"
        )
    w = final["weighting"]
    lines += [
        "",
        f"Weights are `1/(2*S_y*n_subject_y)`, normalized to mean one independently in each fit. Final fit contributing subjects: {w['contributing_subjects']}; target weight masses: {w['class_weight_mass']}; effective weighted sample size **{w['effective_weighted_sample_size']:.2f}**. The JSON retains raw counts, contributing subjects, full per-subject/class weight masses, medians, missing patterns and coefficients for every fold. No automatic class balancing, oversampling or duplicated training rows. Weighting creates no new independent subjects; subject 113's two C3 windows receive substantial leverage.",
        "",
        "## Performance",
        "",
        "AUROC and AUPRC/AP are primary discrimination measures. The other decisions use only 0.5. All metrics are unweighted evaluation summaries; training weights are not used to disguise observed benchmark prevalence. Undefined values remain unavailable.",
        "",
        "| Metric | Development LOSO pooled | Original validation | Original test |",
        "| --- | ---: | ---: | ---: |",
    ]
    for key in [
        "native_usable",
        "native_unreliable",
        "auroc",
        "average_precision",
        "sensitivity",
        "specificity",
        "balanced_accuracy",
        "precision",
        "npv",
        "f1",
        "brier_score",
        "log_loss",
        "c3_called_usable",
        "c3_called_usable_fraction_all_native_c3",
        "coverage",
    ]:
        values = [pop[k]["metrics"][key] for k in ("development_oof", "validation", "test")]
        format_value = (
            str
            if key in ("native_usable", "native_unreliable", "c3_called_usable")
            else number
            if key in ("auroc", "average_precision", "brier_score", "log_loss")
            else percent
        )
        lines.append(f"| {key} | " + " | ".join(format_value(v) for v in values) + " |")
    lines += ["", "Confusion entries are TP / FN / FP / TN:", ""]
    for name, value in pop.items():
        c = value["metrics"]["confusion"]
        lines.append(f"- {name}: **{c['tp']} / {c['fn']} / {c['fp']} / {c['tn']}**.")
    lines += [
        "",
        "| Population / held-out subject | Usable | C3 | Sensitivity | Specificity | AUROC | AUPRC/AP | C3 called usable |",
        "| --- | ---: | ---: | --- | --- | --- | --- | ---: |",
    ]
    for name, value in pop.items():
        for subject, m in value["per_subject"].items():
            lines.append(
                f"| {name} / {subject} | {m['native_usable']} | {m['native_unreliable']} | {percent(m['sensitivity'])} | {percent(m['specificity'])} | {number(m['auroc'])} | {number(m['average_precision'])} | {m['c3_called_usable']} |"
            )
    lines += [
        "",
        "LOSO subjects without C3: "
        + ", ".join(s for s, m in pop["development_oof"]["per_subject"].items() if not m["native_unreliable"])
        + ". Their C3 sensitivity and ranking metrics are unavailable, never zero or averaged as defined estimates. All original test C3 examples are from subject 111.",
        "",
        "## Missingness and calibration",
        "",
        "Finite medians are learned from each training partition only. All-missing training features fail explicitly. Unseen combinations, all-core-missing evidence and unsupported finite ranges abstain rather than supplying a confident label; raw cache values remain unchanged. Missing reason subtypes were not recorded by the original cache and are not invented retrospectively. A missing template or detector is not a C3 target.",
        "",
        "Stage-A status counts: "
        + json.dumps({k: v["stage_a_status_counts"] for k, v in pop.items()})
        + ". Missing-pattern bits follow spectral/agreement/template order. Pattern-specific metrics, abstention coverage and fixed ten-bin calibration tables are retained in the JSON.",
        "",
        "| Population / probability bin | Count | Mean probability | Observed C3 fraction |",
        "| --- | ---: | --- | --- |",
    ]
    for name, value in pop.items():
        for row in value["calibration_table"]:
            if row["count"]:
                lines.append(
                    f"| {name} / {row['lower']:.1f}–{row['upper']:.1f} | {row['count']} | {number(row['mean_probability'])} | {number(row['observed_c3_fraction'])} |"
                )
    lines += [
        "",
        "## Integrity and progression",
        "",
        "The exact protocol and file hashes were saved before fitting. Each LOSO fit excludes its held-out subject from weighting, medians, coefficients and missing-pattern support; validation/test/external subjects never enter those operations. There is no fitted scaling, calibration or threshold selection. Exact nonconstant waveform hashes cannot cross subjects; record ancestry and subject grouping are preserved. All frozen models, Stage-1 runtime, importer, filtering, R-peak code, frontend and prior research artifacts passed before/after SHA-256 checks.",
        "",
        "| Frozen model | Unchanged SHA-256 |",
        "| --- | --- |",
    ]
    lines += [f"| {name} | `{digest}` |" for name, digest in FROZEN_HASHES.items()]
    decision = result.get(
        "decision", {"recommendation": "Pending interpretation of the frozen results", "rationale": ""}
    )
    lines += [
        "",
        f"**{decision['recommendation']}**. {decision['rationale']}",
        "",
        "Limitations: five development subjects contribute C3; thousands of adjacent windows are not thousands of independent people. Source splits and earlier SQI design are already exposed; the native usability target has no new clinical adjudication. Class-and-subject weighting changes the loss prior and does not yield deployment-calibrated risk. There is no external/generalization or clinical claim.",
        "",
        "Artifacts: `backend/research/models/stage7a-qrs-usability-logistic-research.json` and `backend/research/results/step7a-qrs-usability-results.json`. The result uses column-defined per-window rows linked to the immutable feature cache, and retains fold models and weighting/preprocessing audits. Run `python -m research.stage7a_qrs_usability` from backend in a fresh workspace copy without these outputs to reproduce numeric results; the final progression judgment is authored after the result is frozen.",
        "",
        "**Stopped at Step 7A. No Stage B, frozen-model replacement, Challenge modification or deployment.**",
        "",
    ]
    return "\n".join(lines)


def main():
    prior = read(RESULT) if RESULT.exists() else None
    restart_preflight = (
        prior is not None
        and prior.get("status") == "preflight_failed_before_any_fit"
        and prior.get("preflight_failure", {}).get("fits_run") == 0
        and prior["protocol"]["logistic_config"] == CONFIG
    )
    if MODEL.exists() or REPORT.exists() or (prior is not None and not restart_preflight):
        raise FileExistsError("Refuse to overwrite a completed/locked Stage-7A experiment")
    started = time.perf_counter()
    protected = protected_files()
    unchanged({str(MODELS / name): digest for name, digest in FROZEN_HASHES.items()})
    meta = read(FEATURE_FILE.with_suffix(".metadata.json"))
    audit = read(REPORTS / "butqdb-label-audit.json")
    split = read(REPORTS / "butqdb-split-audit.json")
    plan = read(REPORTS / "step6-holdout-plan.json")
    design = read(REPORTS / "step6-retraining-design.json")
    assert sha256_file(FEATURE_FILE) == meta["feature_file_sha256"]
    assert sha256_file(REPORTS / "butqdb-label-audit.json") == meta["label_audit_sha256"]
    assert meta["feature_version"] == FEATURE_VERSION and sklearn.__version__ == SKLEARN_VERSION
    assert design["first_learned_model"]["features"] == list(FEATURES)
    assert plan["development_training_subjects"] == list(DEVELOPMENT) and plan["thresholds"] is None
    for name, subjects in [("train", DEVELOPMENT), ("validation", VALIDATION), ("test", TEST)]:
        assert split["partitions"][name]["subjects"] == list(subjects)
    assert not (set(DEVELOPMENT) & (set(VALIDATION) | set(TEST))) and not (set(VALIDATION) & set(TEST))
    protocol = {
        "locked_before_fit_utc": datetime.now(UTC).isoformat(),
        "scope": "Step 7A only; native BUT-QDB",
        "features": list(FEATURES),
        "feature_order": list(ORDER),
        "feature_version": FEATURE_VERSION,
        "logistic_config": CONFIG,
        "penalty": "L2",
        "threshold": THRESHOLD,
        "calibration": "none",
        "threshold_authority": "Step-7A user explicitly specifies descriptive 0.5; Step-6 rule is null",
        "preprocessing": "natural ranges; training-only finite medians; unstandardized explicit flags",
        "unsupported_evidence": "fail all-missing/out-of-range fit columns; abstain on unseen score patterns or all core missing",
        "development_subjects": DEVELOPMENT,
        "validation_subjects": VALIDATION,
        "test_subjects": TEST,
        "folds": plan["development_folds"],
        "future_final": "NO_CERTIFIED_UNTOUCHED_FINAL_TEST_AVAILABLE",
        "software": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "sklearn": sklearn.__version__,
        },
        "protected_sha256": {Path(k).relative_to(ROOT).as_posix(): v for k, v in protected.items()},
        "waveform_policy": "native int16 equality before affine conversion; known -32768 missing sentinel; no SQI recomputation",
        "source_labels": "supplied fourth BUT-QDB consensus stream, unambiguous complete native 10-second windows only",
        "no_external_fit_or_calibration": True,
        "no_hyperparameter_or_threshold_search": True,
        "preflight_correction": prior["preflight_failure"] if restart_preflight else None,
    }
    write(RESULT, {"status": "locked_before_fit", "protocol": protocol}, exclusive=not restart_preflight)
    print(
        json.dumps({"phase": "protocol_locked", "config": CONFIG, "protected_files": len(protected)}),
        flush=True,
    )
    frame = pd.read_csv(
        FEATURE_FILE, dtype={"subject_id": str, "recording_id": str}, float_precision="round_trip"
    )
    frame["cache_row"] = np.arange(len(frame))
    assert len(frame) == meta["row_count"] == 31557
    assert set(frame.subject_id) == set(DEVELOPMENT + VALIDATION + TEST)
    ancestry = {r["recording_id"]: r["subject_id"] for r in audit["records"]}
    assert frame.recording_id.map(ancestry).equals(frame.subject_id)
    assert frame.groupby("recording_id").subject_id.nunique().eq(1).all()
    for column in [
        "stage0_status",
        "reason",
        "finite_fraction",
        "is_exact_constant",
        "duration_seconds",
        "waveform_sha256",
        "label_eligible",
    ]:
        frame[column] = pd.Series([None] * len(frame), dtype=object)
    scratch_root = ROOT / "backend/.runtime"
    scratch_root.mkdir(exist_ok=True)
    lineage, source_checks, folds, predictions = {}, [], [], []
    with (
        tempfile.TemporaryDirectory(prefix="stage7a-", dir=scratch_root) as scratch,
        threadpool_limits(limits=1),
    ):
        assert (
            Path(scratch).resolve().is_relative_to(scratch_root.resolve())
            and Path(scratch).resolve() != scratch_root.resolve()
        )
        dev = verify_partition_cache(frame, DEVELOPMENT)
        dev, checks = verify_raw_partition(
            dev,
            [r for r in audit["records"] if r["subject_id"] in DEVELOPMENT],
            audit["archive"],
            scratch,
            lineage,
        )
        source_checks.extend(checks)
        for fold in plan["development_folds"]:
            subject = fold["held_out_subject"]
            training = dev[dev.subject_id.isin(fold["training_subjects"])]
            training = training.loc[eligible_mask(training)]
            assert set(training.subject_id) == set(DEVELOPMENT) - {subject}
            state = fit_stage_a(training, [subject])
            held = dev[dev.subject_id.eq(subject)]
            scored = apply_model(state, held)
            predictions.append(scored)
            folds.append(
                {
                    "held_out_subject": subject,
                    "training_cache_rows_sha256": hashlib.sha256(
                        training.cache_row.to_numpy(dtype="<i8").tobytes()
                    ).hexdigest(),
                    "fit": state,
                    "held_out_metrics": metric_set(scored),
                    "zero_subject_leakage": True,
                }
            )
            print(
                json.dumps(
                    {"phase": "loso_complete", "held_out_subject": subject, "iterations": state["iterations"]}
                ),
                flush=True,
            )
        oof = pd.concat(predictions).sort_index()
        assert oof.index.is_unique and set(oof.index) == set(dev.index)
        final = fit_stage_a(dev.loc[eligible_mask(dev)])
        final["locked_before_benchmarks_utc"] = datetime.now(UTC).isoformat()
        final["feature_file_sha256"] = meta["feature_file_sha256"]
        final["quality_config"] = meta["quality_config"]
        final["protocol_sha256"] = hashlib.sha256(
            json.dumps(clean(protocol), sort_keys=True).encode()
        ).hexdigest()
        write(MODEL, final, exclusive=True)
        model_hash = sha256_file(MODEL)
        print(
            json.dumps({"phase": "final_model_locked_before_benchmarks", "model_sha256": model_hash}),
            flush=True,
        )
        populations = {"development_oof": population_summary(oof)}
        all_predictions = [oof]
        for name, subjects in [("validation", VALIDATION), ("test", TEST)]:
            part = verify_partition_cache(frame, subjects)
            part, checks = verify_raw_partition(
                part,
                [r for r in audit["records"] if r["subject_id"] in subjects],
                audit["archive"],
                scratch,
                lineage,
            )
            source_checks.extend(checks)
            scored = apply_model(final, part)
            populations[name] = population_summary(scored)
            all_predictions.append(scored)
    combined = pd.concat(all_predictions).sort_index()
    assert len(combined) == len(frame) and combined.index.is_unique
    unchanged(protected)
    assert sha256_file(MODEL) == model_hash
    columns = [
        "cache_row",
        "subject_id",
        "recording_id",
        "start_sample",
        "end_sample",
        "quality_class",
        "stage0_status",
        "reason",
        "finite_fraction",
        "is_exact_constant",
        "duration_seconds",
        "waveform_sha256",
        "stage_a_status",
        "missing_pattern",
        "p_qrs_unreliable",
    ]
    result = {
        "status": "complete_numeric_evaluation",
        "protocol": protocol,
        "populations": populations,
        "loso_folds": folds,
        "final_fit": final,
        "model_sha256": model_hash,
        "raw_source_checks": source_checks,
        "raw_feature_audit": "Original cache values retained without modification; per-window cache_row and identity keys link to hashed CSV; no clamping or overwritten NaNs",
        "waveform_lineage": {
            "cross_subject_variable_duplicates": 0,
            "same_subject_duplicate_occurrences": sum(v["occurrences"] - 1 for v in lineage.values()),
            "unique_available_waveforms": len(lineage),
        },
        "verification": {
            "all_protected_hashes_unchanged": True,
            "frozen_model_hashes": FROZEN_HASHES,
            "fit_count": 10,
            "no_external_fit": True,
            "subject_overlap_in_any_fit": False,
            "temporary_waveforms_removed": True,
            "sqis_recomputed": 0,
            "raw_windows_checked": len(combined),
        },
        "window_columns": columns,
        "window_rows": combined[columns].to_numpy().tolist(),
        "elapsed_seconds": time.perf_counter() - started,
    }
    write(RESULT, result)
    REPORT.write_text(render_report(clean(result)), encoding="utf-8")
    print(
        json.dumps(
            {
                "phase": "complete",
                "metrics": {k: v["metrics"] for k, v in populations.items()},
                "per_subject_development": populations["development_oof"]["per_subject"],
                "final_weighting": final["weighting"],
                "elapsed_seconds": result["elapsed_seconds"],
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
