"""One frozen, recording-origin BUT-QDB runtime evaluation. No fitting or runtime edits.

Run from backend: .venv/Scripts/python.exe -m research.validate_label_blind_runtime
Writes one JSON result and one Markdown report; uses temporary ECG bytes only.
"""

import builtins
import hashlib
import json
import os
import tempfile
import time
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from unittest.mock import patch

# Bound numerical-library oversubscription in the four extraction workers.
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from app.models import Quality, QualityConfig, QualityFeature
from app.quality import features as feature_module
from app.quality import research_runtime as runtime
from app.quality.features import FEATURE_NAMES, extract_features
from app.quality.inference import frozen_probabilities, research_model_state
from research.challenge2017_data import aggregate_windows, window_ranges
from research.evaluate_challenge2017_on_butqdb import unchanged
from research.prepare_butqdb import annotation_streams, merge_same_class, sha256_file

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "backend/research"
REPORTS = BASE / "reports"
MODELS = BASE / "models"
RESULT = BASE / "results/step2-label-blind-runtime-validation.json"
REPORT = ROOT / "docs/step2-label-blind-runtime-validation.md"
SUBJECTS = {"104", "111", "115"}
THRESHOLD = 0.09927344557931661
KEY = ["subject_id", "recording_id", "start_sample", "end_sample"]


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


def numeric_features(raw, fs, config):
    values = extract_features(raw, fs, config)
    return [values[k].value if values[k].available else None for k in FEATURE_NAMES]


def feature_batch(task):
    """Only missing fixed-grid feature windows; no labels or model outputs passed."""
    path, windows, fs, gain, baseline, config = task
    data = np.memmap(path, dtype="<i2", mode="r")
    rows = []
    for start, end in windows:
        digital = data[start:end]
        raw = (digital.astype(np.float64) - baseline) / gain
        raw[digital == -32768] = np.nan
        rows.append(
            (start, end, bool(np.isfinite(raw).all()), numeric_features(raw, fs, QualityConfig(**config)))
        )
    return rows


def freeze_grid(records, qdb):
    """Run the actual region loop with inference disabled, before labels/results are joined.

    Only the expensive native-QDB loop is suppressed. The region-construction
    loop executes unchanged for every real header length, using a zero-stride
    shape fixture rather than decoding or allocating a whole float waveform.
    """
    grid = {}
    for record in records:
        fs, n = record["sampling_rate"], record["sample_count"]
        width = round(qdb["metadata"]["quality_config"]["window_seconds"] * fs)
        assert width == round(10 * fs)

        def skip_native_loop(start, end, step, width=width):
            return () if step == width else builtins.range(start, end, step)

        with (
            patch.object(runtime, "range", skip_native_loop, create=True),
            patch.object(runtime, "research_model_state", lambda name: qdb if name == "qdb" else None),
        ):
            actual = runtime.attach_research_quality(Quality(), np.broadcast_to(np.array(0.0), (n,)), fs)
        expected = [(a, min(a + 3 * width, n)) for a in range(0, n, 3 * width)]
        observed = [(round(r.start * fs), round(r.end * fs)) for r in actual.severe_noise_regions]
        assert observed == expected
        assert expected[0][0] == 0 and expected[-1][1] == n
        assert all(b == c for (_, b), (c, _) in pairwise(expected))
        grid[record["recording_id"]] = expected
    encoded = json.dumps(grid, sort_keys=True, separators=(",", ":")).encode()
    return grid, {
        "method": "actual Step-1 region loop; QDB loop and inference suppressed only in evaluation process",
        "all_boundaries_equal": True,
        "labels_or_predictions_used": False,
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "frozen_before_inference_utc": datetime.now(UTC).isoformat(),
    }


def physical_slice(path, start, end, gain, baseline):
    data = np.memmap(path, dtype="<i2", mode="r")
    digital = data[start:end]
    raw = (digital.astype(np.float64) - baseline) / gain
    raw[digital == -32768] = np.nan
    return raw


def region_parity(raw, fs, start, cache, challenge, expected):
    """Actual website aggregator/inference on cached features for a region.

    Feature-provider injection avoids a second extraction. No application file is changed.
    QDB is disabled only in this secondary-path parity check; its saved results are retained.
    """

    class IndexedSignal:
        def __len__(self):
            return len(raw)

        def __getitem__(self, key):
            return raw[key]

    # Resolve slices by their memory offsets so the unchanged runtime can ask
    # for its native windows as well as its distinct short-tail partitions.
    def from_cache(values, rate, config):
        offset = (values.ctypes.data - raw.ctypes.data) // raw.itemsize
        key = (start + offset, start + offset + len(values))
        if key in cache:
            numbers = cache[key][1]
            return {
                k: QualityFeature(value=v, available=v is not None, method="Verified compatible cached SQI")
                for k, v in zip(FEATURE_NAMES, numbers, strict=True)
            }
        # Unscored native QDB subwindows in a tail are not Challenge inputs.
        return {
            k: QualityFeature(value=None, available=False, method="Unscored QDB parity placeholder")
            for k in FEATURE_NAMES
        }

    with (
        patch.object(
            runtime, "research_model_state", lambda name: challenge if name == "challenge2017" else None
        ),
        patch.object(feature_module, "extract_features", from_cache),
    ):
        result = runtime.attach_research_quality(Quality(), IndexedSignal(), fs)
    assert len(result.severe_noise_regions) == 1
    value = result.severe_noise_regions[0].probability
    assert (value is None) == (expected is None)
    error = abs(value - expected) if value is not None else 0.0
    assert error <= 1e-13, (value, expected)
    return error


def ratio(a, b):
    return a / b if b else None


def metrics(rows, truth, flag, probability=None):
    valid = [r for r in rows if r[flag] is not None]
    y = np.array([r[truth] == 3 for r in valid], dtype=bool)
    f = np.array([r[flag] for r in valid], dtype=bool)
    tp, fn, fp, tn = (int((y & f).sum()), int((y & ~f).sum()), int((~y & f).sum()), int((~y & ~f).sum()))
    sensitivity, specificity = ratio(tp, tp + fn), ratio(tn, tn + fp)
    result = {
        "eligible": len(rows),
        "available": len(valid),
        "unavailable": len(rows) - len(valid),
        "confusion": {"tp": tp, "fn": fn, "fp": fp, "tn": tn},
        "sensitivity": sensitivity,
        "specificity": specificity,
        "precision": ratio(tp, tp + fp),
        "npv": ratio(tn, tn + fn),
        "balanced_accuracy": (sensitivity + specificity) / 2
        if sensitivity is not None and specificity is not None
        else None,
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "c3_prevalence": ratio(int(y.sum()), len(y)),
    }
    if probability:
        scores = [r[probability] for r in valid]
        both = len(np.unique(y)) == 2
        result.update(
            auroc=float(roc_auc_score(y, scores)) if both else None,
            c3_auprc=float(average_precision_score(y, scores)) if both else None,
            auprc_definition="non-interpolated average precision",
        )
    return result


def class_rates(rows, truth="true_class", flag="noise_flag"):
    return {
        str(c): {
            "total": len(group := [r for r in rows if r[truth] == c]),
            "flagged": sum(r[flag] is True for r in group),
            "unavailable": sum(r[flag] is None for r in group),
            "flagged_fraction_all": ratio(sum(r[flag] is True for r in group), len(group)),
        }
        for c in (1, 2, 3)
    }


def accounting(windows):
    positives = [w for w in windows if w["true_class"] == 3]
    misses = [w for w in positives if w["qdb_predicted_class"] != 3]
    rescue = sum(w["noise_flag"] is True for w in misses)
    return {
        "total_qdb_c3_misses": len(misses),
        "receiving_warning": rescue,
        "not_receiving_warning": len(misses) - rescue,
        "unavailable_within_misses": sum(w["noise_flag"] is None for w in misses),
        "rescue_fraction": ratio(rescue, len(misses)),
        "contingency": {
            "qdb_catches_and_challenge_warns": sum(
                w["qdb_predicted_class"] == 3 and w["noise_flag"] is True for w in positives
            ),
            "qdb_catches_only": sum(
                w["qdb_predicted_class"] == 3 and w["noise_flag"] is not True for w in positives
            ),
            "challenge_warns_on_qdb_miss": rescue,
            "neither": sum(w["qdb_predicted_class"] != 3 and w["noise_flag"] is not True for w in positives),
        },
        "staged_by_true_class": {
            str(c): dict(Counter(w["review_status"] for w in windows if w["true_class"] == c))
            for c in (1, 2, 3)
        },
        "meaning": "warning coverage only; requires_review is never a predicted C3; unavailable supplies no warning in operational contingency",
    }


def evaluate(regions, saved):
    region_map = {(r["recording_id"], r["start_sample"]): r for r in regions}
    windows = []
    for row in saved.to_dict("records"):
        width = round(10 * row["sampling_rate"])
        start = row["start_sample"] // (3 * width) * (3 * width)
        region = region_map[(row["recording_id"], start)]
        assert region["start_sample"] <= row["start_sample"] < row["end_sample"] <= region["end_sample"]
        windows.append(
            {
                "recording_id": row["recording_id"],
                "subject_id": row["subject_id"],
                "start_sample": row["start_sample"],
                "end_sample": row["end_sample"],
                "true_class": row["quality_class"],
                "qdb_predicted_class": row["predicted_class"],
                "qdb_probabilities": [row[f"class_{c}_probability"] for c in (1, 2, 3)],
                "region_index": region["index"],
                "noise_flag": region["noise_flag"],
                "noise_probability": region["noise_probability"],
                "review_status": runtime.staged_review(row["predicted_class"], region["noise_flag"]),
            }
        )
    assert len(windows) == 7898 and sum(w["true_class"] == 3 for w in windows) == 244
    homogeneous = [r for r in regions if r["kind"] in ("C1_homogeneous", "C2_homogeneous", "C3_homogeneous")]
    tails = [r for r in regions if r["short_tail"]]
    per_subject = {}
    for subject in sorted(SUBJECTS):
        part = [w for w in windows if w["subject_id"] == subject]
        positive = [w for w in part if w["true_class"] == 3]
        per_subject[subject] = {
            "window_counts_and_warning_rates": class_rates(part),
            "flagged_windows": sum(w["noise_flag"] is True for w in part),
            "qdb_c3_recall": ratio(sum(w["qdb_predicted_class"] == 3 for w in positive), len(positive)),
            "challenge_c3_warning_recall": ratio(
                sum(w["noise_flag"] is True for w in positive), len(positive)
            ),
            "rescue": accounting(part),
            "c3_note": "C3 metrics unavailable — no positive examples"
            if not positive
            else "All benchmark C3 positives are in subject 111",
        }
    rescue = accounting(windows)
    assert rescue["total_qdb_c3_misses"] == 231
    assert sum(rescue["contingency"].values()) == 244
    return windows, {
        "region_counts": dict(Counter(r["kind"] for r in regions)),
        "total_regions": len(regions),
        "full_regions": len(regions) - len(tails),
        "short_tail_regions": len(tails),
        "view_a": {
            "metric_label": "cross-dataset severe-noise proxy evaluation; strict homogeneous full regions",
            "metrics": metrics(homogeneous, "true_class", "noise_flag", "noise_probability"),
            "class_false_warning_rates": class_rates(homogeneous),
            "mixed_subtypes": dict(Counter(r["label_coverage"] for r in regions if r["kind"] == "mixed")),
        },
        "view_b": {
            "metric_label": "runtime severe-noise warning behavior — cross-dataset severe-noise proxy evaluation",
            "metrics": metrics(windows, "true_class", "noise_flag"),
            "class_warning_rates": class_rates(windows),
        },
        "qdb_miss_rescue": rescue,
        "per_subject": per_subject,
        "short_tails": {
            "count": len(tails),
            "durations_seconds": [r["duration"] for r in tails],
            "flagged": sum(r["noise_flag"] is True for r in tails),
            "unavailable": sum(r["noise_flag"] is None for r in tails),
            "regions": tails,
            "metrics_policy": "counts only; excluded from main View-A metrics; eligible 10-second windows retained in View B",
        },
    }


def percentage(value):
    return "unavailable" if value is None else f"{100 * value:.2f}%"


def render(result):
    summary = result["summary"]
    a, b, rescue = summary["view_a"], summary["view_b"], summary["qdb_miss_rescue"]
    ac, bc = a["metrics"]["confusion"], b["metrics"]["confusion"]
    counts = summary["region_counts"]
    old = result["previous_comparison"]
    lines = [
        "# Step 2 — Label-blind frozen runtime validation",
        "",
        "**Evaluation only.** Fixed BUT-QDB test subjects: **104, 111, 115**. This is a known, previously exposed benchmark, not an untouched final test. Challenge warnings remain separate from native QDB classes; all metrics below are cross-dataset severe-noise proxy evaluation, not a new classifier or evidence that Challenge `~` equals QDB C3.",
        "",
        f"Created **{summary['total_regions']:,}** fixed recording-origin regions: **{summary['full_regions']:,} full 30-second regions** and **{summary['short_tail_regions']} actual short tails**. Every region was accounted for and attempted when the frozen runtime supports its duration/finite input. No boundary depends on labels or predictions. The complete Step-1 region loop was checked against every header-derived boundary before inference.",
        "",
        "## Region population",
        "",
        "| Category | Regions |",
        "| --- | ---: |",
    ]
    lines += [
        f"| {kind} | {counts.get(kind, 0)} |"
        for kind in [
            "C1_homogeneous",
            "C2_homogeneous",
            "C3_homogeneous",
            "mixed",
            "unannotated",
            "incomplete_labels",
            "short_tail",
        ]
    ]
    lines += [
        "",
        "Strict homogeneous regions require all three existing, eligible native 10-second labels to be present and identical. Regions spanning different C1/C2/C3 consensus classes are mixed, including transitions inside a 10-second window that made that window ineligible for the original cache, and regions also containing Class 0. Mixed subtypes: "
        + json.dumps(a["mixed_subtypes"])
        + ". Regions with Class-0/unavailable truth cannot enter homogeneous metrics; none is silently treated as negative. All mixed, unannotated and incomplete-label regions remain in the region output and their eligible windows remain in View B. No majority vote was used.",
        "",
        "## View A — Strict homogeneous full regions",
        "",
        f"At the sole frozen threshold **{THRESHOLD}**: **C3 recall {percentage(a['metrics']['sensitivity'])}**, specificity **{percentage(a['metrics']['specificity'])}**, precision **{percentage(a['metrics']['precision'])}**.",
        "",
        "| Native region truth | Challenge warns | No warning |",
        "| --- | ---: | ---: |",
        f"| C3 | {ac['tp']} (TP) | {ac['fn']} (FN) |",
        f"| C1/C2 | {ac['fp']} (FP) | {ac['tn']} (TN) |",
        "",
        "| Metric | Result |",
        "| --- | ---: |",
    ]
    lines += [
        f"| {name} | {percentage(a['metrics'][name]) if name not in ('auroc', 'c3_auprc') else a['metrics'][name]} |"
        for name in ["npv", "balanced_accuracy", "f1", "auroc", "c3_auprc", "c3_prevalence"]
    ]
    for cls in ("1", "2"):
        item = a["class_false_warning_rates"][cls]
        lines.append(
            f"| C{cls} false-warning rate | {item['flagged']}/{item['total']} = {percentage(item['flagged_fraction_all'])} |"
        )
    lines += [
        "",
        "AUPRC is non-interpolated average precision. Rank metrics use these same frozen probabilities, without searching or selecting another threshold. Unavailable homogeneous inference: "
        + str(a["metrics"]["unavailable"])
        + ".",
        "",
        "## View B — Every eligible native 10-second window",
        "",
        "Each of the **7,898** saved windows inherits its containing fixed region's warning. Original QDB labels, predicted classes and probabilities are retained unchanged. Region-level warnings are contextual, not independent window predictions.",
        "",
        "| Native truth | Flagged / total | Warning recall or false-warning rate |",
        "| --- | ---: | ---: |",
    ]
    for cls, item in b["class_warning_rates"].items():
        lines.append(
            f"| C{cls} | {item['flagged']}/{item['total']} | {percentage(item['flagged_fraction_all'])} |"
        )
    lines += [
        "",
        f"C3-versus-C1/C2 confusion: **TP {bc['tp']}, FN {bc['fn']}, FP {bc['fp']}, TN {bc['tn']}**. Recall {percentage(b['metrics']['sensitivity'])}; specificity {percentage(b['metrics']['specificity'])}; precision {percentage(b['metrics']['precision'])}; balanced accuracy {percentage(b['metrics']['balanced_accuracy'])}. Unavailable inherited warnings: {b['metrics']['unavailable']}. Undefined values are reported unavailable, not averaged.",
        "",
        "## QDB misses, warning coverage and staged statuses",
        "",
        f"QDB correctly predicts C3 for **13/244** native C3 windows and misses **231**. Challenge warns on **{rescue['receiving_warning']}/231 = {percentage(rescue['rescue_fraction'])}** of those misses; **{rescue['not_receiving_warning']}** receive no warning. Of these, {rescue['unavailable_within_misses']} have unavailable secondary inference. This is warning coverage, not relabeling or corrected QDB predictions.",
        "",
        "| True-C3 contingency | Windows |",
        "| --- | ---: |",
    ]
    lines += [f"| {key} | {value} |" for key, value in rescue["contingency"].items()]
    lines += [
        "",
        "| Native truth | no_additional_warning | requires_review | poor_quality (QDB predicts C3) | unavailable |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for cls, values in rescue["staged_by_true_class"].items():
        lines.append(
            f"| C{cls} | "
            + " | ".join(
                str(values.get(k, 0))
                for k in ["no_additional_warning", "requires_review", "poor_quality", "unavailable"]
            )
            + " |"
        )
    lines += [
        "",
        "For true C3, `poor_quality` is a direct QDB catch; `requires_review` is a QDB miss with an additional warning; `no_additional_warning` is missed by both. An unavailable secondary result is kept explicit and supplies no operational warning. `requires_review` never becomes predicted C3.",
        "",
        "## Subject results",
        "",
        "| Subject | C1 / C2 / C3 windows | Flagged windows | QDB C3 recall | Challenge C3 recall | C1 false warning | C2 false warning | Rescued QDB misses |",
        "| --- | --- | ---: | --- | --- | --- | --- | --- |",
    ]
    for subject, value in summary["per_subject"].items():
        rates = value["window_counts_and_warning_rates"]
        lines.append(
            f"| {subject} | "
            + " / ".join(str(rates[str(c)]["total"]) for c in (1, 2, 3))
            + f" | {value['flagged_windows']} | {percentage(value['qdb_c3_recall'])} | {percentage(value['challenge_c3_warning_recall'])} | {percentage(rates['1']['flagged_fraction_all'])} | {percentage(rates['2']['flagged_fraction_all'])} | {value['rescue']['receiving_warning']}/{value['rescue']['total_qdb_c3_misses']} |"
        )
    lines += [
        "",
        "**Subjects 104 and 115: C3 metrics unavailable — no positive examples. All 244 native C3 positives remain concentrated in subject 111.** No undefined recall is averaged. Repeated windows/regions from one subject are not independent clinical validation samples; no independence-based confidence intervals are asserted.",
        "",
        "## Actual short tails",
        "",
        "| Recording | Start–end (s) | Duration | Probability | Flag / status | Eligible C1/C2/C3 windows | Native consensus seconds C0/C1/C2/C3 |",
        "| --- | --- | ---: | --- | --- | --- | --- |",
    ]
    for region in summary["short_tails"]["regions"]:
        lines.append(
            f"| {region['recording_id']} | {region['region_start']}–{region['region_end']} | {region['duration']} | {region['noise_probability']} | {region['noise_flag']} / {region['status']} | {region['native_window_counts']} | {region['consensus_seconds']} |"
        )
    lines += [
        "",
        f"Tail durations: {summary['short_tails']['durations_seconds']} seconds; {summary['short_tails']['flagged']} flagged, {summary['short_tails']['unavailable']} unavailable. Counts only: three tails cannot support a separate performance claim. Frozen equal 5–10-second partitions are retained (a 15-second tail uses two 7.5-second windows, not a cached 10-second window plus a fabricated remainder). Tails are excluded from View A; their eligible native windows remain in View B.",
        "",
        "## Comparison with prior label-informed homogeneous segments",
        "",
        f"Old View-A-like result: **59/61 C3 = 96.72% recall**, **89.10% specificity**. New fixed-grid View A: **{percentage(a['metrics']['sensitivity'])} recall**, **{percentage(a['metrics']['specificity'])} specificity**. Changes: {old['recall_change_percentage_points']:+.2f} and {old['specificity_change_percentage_points']:+.2f} percentage points respectively. {old['interpretation']}",
        "",
        f"Old all-miss warning coverage was **169/231 = 73.16%**; new coverage is **{rescue['receiving_warning']}/231 = {percentage(rescue['rescue_fraction'])}** ({old['rescue_change_percentage_points']:+.2f} percentage points). The old primary regions covered only 175 of 231 QDB misses; the new accounting includes every eligible window. Different region populations and coverage prevent interpreting this as a causal model improvement/degradation. Old boundaries were ground-truth homogeneous; new boundaries are fixed and label-blind. No tuning followed these results.",
        "",
        "## Reuse, runtime equivalence and integrity",
        "",
        f"Reused **{result['compute']['reused_sqi_windows']:,}** exactly aligned cached QDB SQI windows. Computed **{result['compute']['new_sqi_windows']:,}** missing Challenge input windows, including unannotated/transition context and nonmatching tails, using the unchanged extractor. The full three recording payloads were streamed once and checked against retained published SHA-256 values; only temporary format-16 bytes were written. No unrelated dataset was accessed. {result['compute']['cache_parity_windows']} cached-window spot checks passed (maximum finite difference {result['compute']['cache_parity_max_error']:.3g}); {result['compute']['runtime_parity_regions']} actual-runtime cached-feature region checks passed (maximum probability difference {result['compute']['runtime_parity_max_error']:.3g}).",
        "",
        "The sole cache configuration difference is mains frequency. Challenge retains no powerline aggregate; its unavailable mains feature is restored to None, while all retained SQIs are unchanged. Frozen feature order, aggregation, missing indicators, imputation, scaling and calibration use the website helpers. QDB probabilities come directly from the frozen saved prediction table, with no new overall class.",
        "",
        "All protected runtime, UI, model and input hashes matched before/after. Frozen model hashes:",
        "",
        "| Model | SHA-256 |",
        "| --- | --- |",
    ]
    lines += [f"| {Path(path).name} | `{value}` |" for path, value in result["model_sha256"].items()]
    lines += [
        "",
        "The compact [machine-readable result](../backend/research/results/step2-label-blind-runtime-validation.json) retains all region boundaries/probabilities/flags and every eligible window's original label/class/probabilities, inherited warning and staged status using column-defined rows. Reproduce with `.venv/Scripts/python.exe -m research.validate_label_blind_runtime` from backend in a fresh output location; existing outputs are never overwritten.",
        "",
        "**No retraining, recalibration, threshold search/change, coefficient/feature/runtime/UI/assistant changes, deployment or old experiment rerun. Stop after this evaluation; no Step 3 or retraining.**",
        "",
    ]
    return "\n".join(lines)


def main():
    assert not RESULT.exists() and not REPORT.exists(), "Refuse to overwrite completed outputs"
    started = time.perf_counter()
    model_paths = [
        MODELS / name
        for name in [
            "butqdb-sqi-v2-research.json",
            "challenge2017-noise-sqi-v1.json",
            "challenge2011-sqi-v2-research.json",
        ]
    ]
    source_paths = [
        MODELS / "butqdb-sqi-v2-research.features.csv",
        MODELS / "butqdb-sqi-v2-research.features.metadata.json",
        REPORTS / "butqdb-label-audit.json",
        REPORTS / "butqdb-split-audit.json",
        REPORTS / "butqdb-sqi-v2-test-predictions.csv",
        BASE / "challenge2017_data.py",
        Path(__file__),
    ]
    protected_paths = model_paths + source_paths + list((ROOT / "backend/app").rglob("*.py"))
    protected_paths += [
        p
        for folder in ["frontend/components", "frontend/lib", "frontend/types", "frontend/app"]
        for p in (ROOT / folder).rglob("*")
        if p.suffix in (".ts", ".tsx", ".css")
    ]
    protected = {str(p): sha256_file(p) for p in protected_paths}
    qdb, challenge = research_model_state("qdb"), research_model_state("challenge2017")
    assert qdb is not None and challenge is not None and challenge["decision_threshold"] == THRESHOLD
    split = read(REPORTS / "butqdb-split-audit.json")
    assert set(split["partitions"]["test"]["subjects"]) == SUBJECTS
    assert all(
        not SUBJECTS.intersection(split["partitions"][part]["subjects"]) for part in ("train", "validation")
    )
    audit = read(REPORTS / "butqdb-label-audit.json")
    records = [r for r in audit["records"] if r["subject_id"] in SUBJECTS]
    grid, grid_verification = freeze_grid(records, qdb)
    print(
        json.dumps(
            {
                "phase": "grid_frozen_before_inference",
                "regions": sum(map(len, grid.values())),
                **grid_verification,
            }
        ),
        flush=True,
    )
    meta = read(MODELS / "butqdb-sqi-v2-research.features.metadata.json")
    assert sha256_file(source_paths[0]) == meta["feature_file_sha256"]
    assert meta["feature_version"] == challenge["feature_version"]
    assert not any(name.startswith("powerline_ratio_") for name in challenge["feature_list"])
    cc = challenge["metadata"]["quality_config"]
    assert {k: v for k, v in meta["quality_config"].items() if k != "powerline_frequency"} == {
        k: v for k, v in cc.items() if k != "powerline_frequency"
    }
    held = pd.read_csv(
        source_paths[0], dtype={"subject_id": str, "recording_id": str}, float_precision="round_trip"
    )
    held = held[held.subject_id.isin(SUBJECTS)].sort_values(KEY).reset_index(drop=True)
    saved = (
        pd.read_csv(
            REPORTS / "butqdb-sqi-v2-test-predictions.csv",
            dtype={"subject_id": str, "recording_id": str},
            float_precision="round_trip",
        )
        .sort_values(KEY)
        .reset_index(drop=True)
    )
    assert len(held) == len(saved) == 7898
    assert held[KEY + ["quality_class"]].equals(saved[KEY + ["quality_class"]])
    assert not held.duplicated(KEY).any() and held.input_finite.all()
    regions, total_new, total_reused = [], 0, 0
    cache_errors, runtime_errors, source_checks = [], [], []
    scratch_root = ROOT / "backend/.runtime"
    scratch_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="label-blind-runtime-", dir=scratch_root) as scratch:
        scratch_path = Path(scratch).resolve()
        assert scratch_path.is_relative_to(scratch_root.resolve()) and scratch_path != scratch_root.resolve()
        with zipfile.ZipFile(audit["archive"]) as archive, ProcessPoolExecutor(max_workers=4) as pool:
            for record in records:
                rid, fs, count = record["recording_id"], record["sampling_rate"], record["sample_count"]
                native = held[held.recording_id.eq(rid)]
                labels = {
                    (int(r.start_sample), int(r.end_sample)): int(r.quality_class)
                    for r in native.itertuples()
                }
                cache = {
                    (int(row.start_sample), int(row.end_sample)): (
                        True,
                        [
                            float(getattr(row, k)) if pd.notna(getattr(row, k)) else None
                            for k in FEATURE_NAMES
                        ],
                    )
                    for row in native.itertuples()
                }
                for _, numbers in cache.values():
                    numbers[FEATURE_NAMES.index("powerline_ratio")] = None
                needed = sorted(
                    {
                        (a + left, a + right)
                        for a, b in grid[rid]
                        if (b - a) / fs >= 5
                        for left, right in window_ranges(b - a, fs)
                    }
                )
                missing = [key for key in needed if key not in cache]
                reused = len(needed) - len(missing)
                total_reused += reused
                total_new += len(missing)
                print(
                    json.dumps(
                        {
                            "phase": "record",
                            "recording_id": rid,
                            "regions": len(grid[rid]),
                            "reused_windows": reused,
                            "missing_windows": len(missing),
                        }
                    ),
                    flush=True,
                )
                header = archive.read(record["dat_member"].replace(".dat", ".hea")).decode().splitlines()
                assert header[0].split()[1:4] == ["1", "1000", str(count)]
                signal = header[1].split()
                assert signal[1] == "16" and signal[2] == "0.99998(0)/uV"
                gain, baseline = 0.99998, 0
                path = scratch_path / f"{rid}.dat"
                dig = hashlib.sha256()
                with archive.open(record["dat_member"]) as source, path.open("xb") as target:
                    while chunk := source.read(1024 * 1024):
                        dig.update(chunk)
                        target.write(chunk)
                assert path.stat().st_size == count * 2 and dig.hexdigest() == record["expected_dat_sha256"]
                source_checks.append(
                    {"recording_id": rid, "dat_sha256": dig.hexdigest(), "header": header[:2]}
                )
                streams = annotation_streams(
                    archive.read(record["dat_member"].replace("_ECG.dat", "_ANN.csv")), count
                )
                intervals = merge_same_class(streams[3])
                # One aligned cached input per recording confirms physical conversion and extraction compatibility.
                first = next(iter(cache))
                spot = numeric_features(physical_slice(path, *first, gain, baseline), fs, QualityConfig(**cc))
                old = cache[first][1]
                assert [v is None for v in spot] == [v is None for v in old]
                error = max(abs(a - b) for a, b in zip(spot, old) if a is not None)
                assert error < 1e-12, (rid, error)
                cache_errors.append(error)
                tasks = [
                    (str(path), missing[i : i + 32], fs, gain, baseline, cc)
                    for i in range(0, len(missing), 32)
                ]
                completed, last_progress = 0, time.perf_counter()
                for batch in pool.map(feature_batch, tasks, chunksize=1):
                    for a, b, finite, values in batch:
                        cache[(a, b)] = (finite, values)
                    completed += len(batch)
                    if time.perf_counter() - last_progress >= 20 or completed == len(missing):
                        print(
                            json.dumps(
                                {
                                    "phase": "missing_sqi_progress",
                                    "recording_id": rid,
                                    "completed": completed,
                                    "total": len(missing),
                                    "elapsed_seconds": round(time.perf_counter() - started),
                                }
                            ),
                            flush=True,
                        )
                        last_progress = time.perf_counter()
                assert all(key in cache for key in needed)
                interval_index = 0
                for index, (start, end) in enumerate(grid[rid]):
                    duration, tail = (end - start) / fs, end - start < round(30 * fs)
                    native_counts = Counter(
                        labels[(a, a + 10000)]
                        for a in range(start, end - 10000 + 1, 10000)
                        if (a, a + 10000) in labels
                    )
                    while intervals[interval_index][1] <= start:
                        interval_index += 1
                    seconds = Counter()
                    j = interval_index
                    while j < len(intervals) and intervals[j][0] < end:
                        a, b, cls = intervals[j]
                        seconds[cls] += (min(b, end) - max(a, start)) / fs
                        j += 1
                    assert abs(sum(seconds.values()) - duration) < 1e-8
                    classes = {k for k, v in seconds.items() if k in (1, 2, 3) and v > 0}
                    complete = sum(native_counts.values()) == 3 and not tail
                    if tail:
                        kind, truth = "short_tail", None
                    elif complete and len(native_counts) == 1:
                        truth = next(iter(native_counts))
                        kind = f"C{truth}_homogeneous"
                        assert classes == {truth} and not seconds[0]
                    elif len(classes) > 1:
                        kind, truth = "mixed", None
                    elif not classes:
                        kind, truth = "unannotated", None
                    else:
                        kind, truth = "incomplete_labels", None
                    probability, flag, status = None, None, "unavailable"
                    if duration >= 5:
                        members = [cache[(start + a, start + b)] for a, b in window_ranges(end - start, fs)]
                        if all(finite for finite, _ in members):
                            aggregated = aggregate_windows(
                                [dict(zip(FEATURE_NAMES, values, strict=True)) for _, values in members]
                            )
                            probability = float(frozen_probabilities(challenge, [aggregated])[0])
                            flag = probability >= THRESHOLD
                            status = "limited_duration" if tail else "available"
                    region = {
                        "index": len(regions),
                        "recording_id": rid,
                        "subject_id": record["subject_id"],
                        "start_sample": start,
                        "end_sample": end,
                        "region_start": start / fs,
                        "region_end": end / fs,
                        "duration": duration,
                        "short_tail": tail,
                        "noise_probability": probability,
                        "noise_flag": flag,
                        "status": status,
                        "kind": kind,
                        "true_class": truth,
                        "label_coverage": "three_eligible_windows"
                        if complete
                        else "contains_ineligible_or_unlabeled_windows",
                        "native_window_counts": {str(c): native_counts[c] for c in (1, 2, 3)},
                        "consensus_seconds": {str(c): seconds[c] for c in (0, 1, 2, 3)},
                    }
                    regions.append(region)
                    if index in (0, len(grid[rid]) - 1):
                        raw = physical_slice(path, start, end, gain, baseline)
                        runtime_errors.append(region_parity(raw, fs, start, cache, challenge, probability))
                print(
                    json.dumps(
                        {"phase": "record_inference_complete", "recording_id": rid, "regions": len(grid[rid])}
                    ),
                    flush=True,
                )
    # All region probabilities are now frozen; primary outcome calculations start here.
    windows, summary = evaluate(regions, saved)
    old_recall, old_specificity, old_rescue = 59 / 61, 0.8910, 169 / 231
    new_recall = summary["view_a"]["metrics"]["sensitivity"]
    new_specificity = summary["view_a"]["metrics"]["specificity"]
    assert new_recall is not None and new_specificity is not None
    # Descriptive interpretation is authored from the actual differences; no decision thresholds are selected.
    comparison = {
        "previous_recall": old_recall,
        "previous_specificity_rounded": old_specificity,
        "previous_rescue_fraction": old_rescue,
        "recall_change_percentage_points": 100 * (new_recall - old_recall),
        "specificity_change_percentage_points": 100 * (new_specificity - old_specificity),
        "rescue_change_percentage_points": 100 * (summary["qdb_miss_rescue"]["rescue_fraction"] - old_rescue),
        "interpretation": "Assess the reported recall and specificity differences separately; no pooled score or alternative operating point is introduced.",
    }
    unchanged(protected)
    result = {
        "evaluation": "frozen Step-1 label-blind runtime",
        "threshold": THRESHOLD,
        "test_subjects": sorted(SUBJECTS),
        "benchmark_status": "known benchmark; not untouched final test",
        "grid_verification": grid_verification,
        "summary": summary,
        "previous_comparison": comparison,
        "compute": {
            "reused_sqi_windows": total_reused,
            "new_sqi_windows": total_new,
            "cache_parity_windows": len(cache_errors),
            "cache_parity_max_error": max(cache_errors),
            "runtime_parity_regions": len(runtime_errors),
            "runtime_parity_max_error": max(runtime_errors),
            "workers": 4,
            "elapsed_seconds": time.perf_counter() - started,
            "temporary_waveform_files_removed": True,
        },
        "source_checks": source_checks,
        "model_sha256": {p.relative_to(ROOT).as_posix(): protected[str(p)] for p in model_paths},
        "protected_sha256": {Path(k).relative_to(ROOT).as_posix(): v for k, v in protected.items()},
        "all_protected_hashes_unchanged": True,
        "no_retraining_recalibration_threshold_feature_runtime_ui_changes": True,
        "region_columns": [
            "index",
            "recording_id",
            "region_start",
            "region_end",
            "duration",
            "noise_probability",
            "noise_flag",
            "status",
            "kind",
            "native_window_counts",
            "consensus_seconds",
        ],
        "window_columns": [
            "recording_id",
            "start_sample",
            "end_sample",
            "true_class",
            "qdb_predicted_class",
            "qdb_probabilities",
            "region_index",
            "noise_flag",
            "review_status",
        ],
    }
    result["region_rows"] = [[r[k] for k in result["region_columns"]] for r in regions]
    result["window_rows"] = [[w[k] for k in result["window_columns"]] for w in windows]
    result = clean(result)
    RESULT.parent.mkdir(exist_ok=True)
    with RESULT.open("x", encoding="utf-8") as f:
        json.dump(result, f, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    with REPORT.open("x", encoding="utf-8") as f:
        f.write(render(result))
    print(
        json.dumps({"phase": "complete", "summary": summary, "compute": result["compute"]}, indent=2),
        flush=True,
    )


if __name__ == "__main__":
    main()
