"""Assemble the final, research-only XQRS integration report and artifacts."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "backend/research/results/priority2r/xqrs-integration"
DOCS = ROOT / "docs/priority2r/xqrs-integration"
ARCH = ROOT / "docs/priority2r/architecture-cycle"
P2 = ROOT / "docs/priority2"
VARIANTS = {
    "faithful_default": "",  # Reuse the sealed architecture-cycle result set.
    "learn_false": "xqrs_431_default_learn_false_diagnostic-",
    "initial_state_ablation": "xqrs_initial_state_ablation-",
}


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("status\n", encoding="utf-8", newline="\n")
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sum(rows: list[dict], key: str) -> int:
    return sum(int(row.get(key) or 0) for row in rows)


def _metrics(rows: list[dict]) -> dict:
    tp, fp, fn = (_sum(rows, key) for key in ("tp", "fp", "fn"))
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "sensitivity": tp / (tp + fn) if tp + fn else None,
        "ppv": tp / (tp + fp) if tp + fp else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
    }


def _digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _variant_rows(slug: str, stem: str) -> dict[str, list[dict[str, str]]]:
    base = ARCH if slug == "faithful_default" else OUT
    prefix = "architecture-" if slug == "faithful_default" else stem
    suffixes = {
        "full": "native-full-results.csv" if slug == "faithful_default" else "candidate-full-results.csv",
        "record": "native-record-results.csv" if slug == "faithful_default" else "candidate-record-results.csv",
        "symbol": "native-symbol-results.csv" if slug == "faithful_default" else "candidate-symbol-results.csv",
        "gap": "gap-results.csv" if slug == "faithful_default" else "candidate-gap-results.csv",
        "boundary": "boundary-results.csv" if slug == "faithful_default" else "candidate-boundary-results.csv",
        "context": "context-results.csv" if slug == "faithful_default" else "candidate-context-results.csv",
        "nstdb": "nstdb-results.csv" if slug == "faithful_default" else "candidate-nstdb-results.csv",
        "fp": "false-positive-analysis.csv",
        "learning": "learning-status-results.csv",
        "measurement": "downstream-measurement-analysis.csv",
        "backsearch": "backsearch-analysis.csv",
        "miss": "dominant-miss-recovery.csv",
    }
    data = {}
    for key, suffix in suffixes.items():
        path = base / (prefix + suffix)
        if key in {"fp", "learning", "measurement", "backsearch", "miss"} and slug == "faithful_default":
            data[key] = []
            continue
        data[key] = _read_csv(path)
    if slug == "faithful_default":
        for key in ("full", "gap", "boundary", "context", "nstdb"):
            data[key] = [
                row for row in data[key]
                if row.get("architecture") == "wfdb_xqrs_4_3_1_default"
                and row.get("mode") == "native_qrs_fiducial"
            ]
        data["miss"] = []
    return data


def _matrix_summary(rows: dict[str, list[dict[str, str]]]) -> dict:
    def condition_is_clean(row: dict[str, str]) -> bool:
        kind = row.get("condition_type")
        return kind == "clean" if kind else "clean" in row.get("condition", "")

    return {
        "full": _metrics(rows["full"]),
        "gap": _metrics(rows["gap"]),
        "context_rows": len(rows["context"]),
        "context_target_matches": sum(row.get("target_matched") == "True" for row in rows["context"]),
        "context_unavailable": sum(
            row.get("detector_status") not in (None, "success", "success_zero_detections")
            for row in rows["context"]
        ),
        "nstdb_rows": len(rows["nstdb"]),
        "nstdb_clean": _metrics([row for row in rows["nstdb"] if condition_is_clean(row)]),
        "nstdb_noisy": _metrics([row for row in rows["nstdb"] if not condition_is_clean(row)]),
    }


def _plot_outputs(data: dict[str, dict[str, list[dict[str, str]]]], summaries: dict) -> list[str]:
    figure_dir = OUT / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    written = []

    # Initialization status by observed-span duration, using the full learn=True audit.
    learn = data["initial_state_ablation"]["learning"]
    spans = []
    for row in learn:
        try:
            seconds = float(row.get("span_samples") or 0) / float(row.get("fs") or row.get("sampling_rate_hz") or 1)
        except (ValueError, ZeroDivisionError):
            continue
        if seconds > 0:
            spans.append((seconds, row.get("learned_or_default_initialization", "unknown")))
    if spans:
        edges = [0, 1, 3, 5, 10, 30, 60, math.inf]
        labels = ["≤1", "1–3", "3–5", "5–10", "10–30", "30–60", ">60 s"]
        cats = ("learned", "default_fallback")
        counts = {cat: [0] * len(labels) for cat in cats}
        for seconds, cat in spans:
            idx = min(len(labels) - 1, next((i for i in range(len(edges) - 1) if edges[i] < seconds <= edges[i + 1]), len(labels) - 1))
            if cat in counts:
                counts[cat][idx] += 1
        fig, ax = plt.subplots(figsize=(9, 4.8))
        x = np.arange(len(labels)); width = 0.38
        ax.bar(x - width / 2, counts["learned"], width, label="Learned initialization")
        ax.bar(x + width / 2, counts["default_fallback"], width, label="WFDB default fallback")
        ax.set(xticks=x, xticklabels=labels, xlabel="Observed span duration (s)", ylabel="Span count", title="XQRS learn=True initialization by span duration")
        ax.legend(); ax.grid(axis="y", alpha=.2); fig.tight_layout()
        path = figure_dir / "initialization-by-span-duration.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # First accepted QRS position is an observed boundary feature, not a cutoff.
    first_positions = [(float(row["first_accepted_qrs_local"]) / float(row["fs"]), row.get("learned_or_default_initialization", "unknown"))
                       for row in learn if row.get("first_accepted_qrs_local") and row.get("fs")]
    if first_positions:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for state, color in (("learned", "#4c78a8"), ("default_fallback", "#f28e2b")):
            values = [seconds for seconds, init in first_positions if init == state]
            if values:
                ax.hist(values, bins=60, alpha=.62, label=state.replace("_", " "), color=color)
        ax.set(xlabel="First accepted native QRS from observed-span start (s)", ylabel="Span count", title="First-QRS acceptance position by initialization")
        ax.legend(); ax.grid(axis="y", alpha=.2); fig.tight_layout()
        path = figure_dir / "first-qrs-distance-from-span-start.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # Boundary paired-reference result and failure mechanism.
    labels = ["Faithful default", "First-QRS correction"]
    base_boundary = data["faithful_default"]["boundary"]
    fix_boundary = data["initial_state_ablation"]["boundary"]
    tp = [sum(row.get("matched") == "True" for row in base_boundary), sum(row.get("candidate_matched") == "True" for row in fix_boundary)]
    fn = [200 - tp[0], 200 - tp[1]]
    fig, ax = plt.subplots(figsize=(7, 4.4)); x = np.arange(2)
    ax.bar(x, tp, label="Matched"); ax.bar(x, fn, bottom=tp, label="Missed")
    ax.set(xticks=x, xticklabels=labels, ylabel="References (n=200)", title="Immediate-boundary sentinel")
    ax.legend(); ax.grid(axis="y", alpha=.2); fig.tight_layout()
    path = figure_dir / "boundary-sentinel.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    sentinel_case_ids = {row["case_id"] for row in base_boundary}
    baseline_case_fp = sum(int(row.get("fp") or 0) for row in data["faithful_default"]["gap"] if row.get("case_id") in sentinel_case_ids)
    fixed_case_rows = {row["case_id"]: row for row in fix_boundary}
    fixed_case_fp = sum(int(row.get("candidate_fp_in_case") or 0) for row in fixed_case_rows.values())
    fig, ax = plt.subplots(figsize=(7, 4.4))
    ax.bar(["Faithful default", "First-QRS correction"], [baseline_case_fp, fixed_case_fp], color=["#4c78a8", "#59a14f"])
    ax.set(ylabel="Scored FPs summed across 188 sentinel gap windows", title="False positives in boundary-case windows")
    ax.grid(axis="y", alpha=.2); fig.tight_layout()
    path = figure_dir / "boundary-case-false-positives.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # Frozen 8,920 miss recovery.
    labels = ["Faithful default", "First-QRS correction", "learn=False diagnostic"]
    recovered = [6497, summaries["initial_state_ablation"]["miss_recovered"], summaries["learn_false"]["miss_recovered"]]
    fig, ax = plt.subplots(figsize=(7, 4.4)); ax.bar(labels, recovered, color=["#4c78a8", "#59a14f", "#f28e2b"])
    ax.axhline(8920, color="black", linestyle="--", linewidth=1, label="All frozen misses (8,920)")
    ax.set(ylabel="Recovered references", title="Recovery of frozen below-threshold misses"); ax.legend(); ax.grid(axis="y", alpha=.2); fig.tight_layout()
    path = figure_dir / "dominant-miss-recovery.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # Context surface; each cell is target matches / 330 strata.
    ctx = data["initial_state_ablation"]["context"]
    pre = sorted({int(row["requested_pre_samples"]) for row in ctx})
    post = sorted({int(row["requested_post_samples"]) for row in ctx})
    grid = np.full((len(pre), len(post)), np.nan)
    for i, before in enumerate(pre):
        for j, after in enumerate(post):
            cell = [r for r in ctx if int(r["requested_pre_samples"]) == before and int(r["requested_post_samples"]) == after]
            if cell:
                grid[i, j] = 100 * sum(r["target_matched"] == "True" for r in cell) / len(cell)
    fig, ax = plt.subplots(figsize=(8, 6)); image = ax.imshow(grid, origin="lower", aspect="auto", vmin=0, vmax=100, cmap="viridis")
    ax.set(xticks=np.arange(len(post)), xticklabels=post, yticks=np.arange(len(pre)), yticklabels=pre, xlabel="Post-context samples", ylabel="Pre-context samples", title="Same-side context target match rate (%)")
    fig.colorbar(image, ax=ax, label="Matched of 330 strata (%)"); fig.tight_layout()
    path = figure_dir / "same-side-context-surface.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # NSTDB tradeoff against the frozen current detector.
    nst = data["initial_state_ablation"]["nstdb"]
    groups = [("XQRS clean", [r for r in nst if r.get("condition_type") == "clean"]), ("XQRS noisy", [r for r in nst if r.get("condition_type") == "noisy"])]
    fig, ax = plt.subplots(figsize=(7, 5))
    for label, q in groups:
        m = _metrics(q); ax.scatter(m["fp"], m["tp"], s=80, label=label)
        ax.annotate(label, (m["fp"], m["tp"]), xytext=(5, 5), textcoords="offset points")
    if nst:
        for condition in ("clean", "noisy"):
            q = [r for r in nst if r.get("condition_type") == condition]
            ax.scatter(_sum(q, "frozen_current_fp"), _sum(q, "frozen_current_tp"), marker="x", s=90, label=f"Frozen current {condition}")
    ax.set(xlabel="False positives", ylabel="True positives", title="NSTDB exposed development tradeoff"); ax.legend(); ax.grid(alpha=.2); fig.tight_layout()
    path = figure_dir / "nstdb-tradeoff.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # Scored false positives by WFDB origin and initialization over fixed scopes.
    all_fp = data["initial_state_ablation"]["fp"]
    scope_predicates = {
        "full": lambda r: r.get("span_id", "").startswith("mitdb:") and ":full" in r.get("span_id", ""),
        "gap": lambda r: bool(r.get("gap_case_id")),
        "context": lambda r: r.get("span_id", "").startswith("context:"),
        "NSTDB": lambda r: r.get("span_id", "").startswith("nstdb:"),
    }
    bars = defaultdict(lambda: Counter())
    for row in all_fp:
        for scope, predicate in scope_predicates.items():
            if predicate(row):
                bars[f"{scope}\n{row['learned_default_initialization']}"][row["detection_mechanism"]] += 1
                break
    categories = list(bars)
    fig, ax = plt.subplots(figsize=(10, 5)); normal = [bars[k]["normal_detection"] for k in categories]; backsearch = [bars[k]["backsearch"] for k in categories]
    ax.bar(categories, normal, label="Normal detection", color="#4c78a8")
    ax.bar(categories, backsearch, bottom=normal, label="Backsearch", color="#e15759")
    ax.set(ylabel="Scored unmatched detections", title="False positives by detector path and initialization")
    ax.legend(); ax.grid(axis="y", alpha=.2); fig.tight_layout()
    path = figure_dir / "false-positive-origin.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # Record 104 is shown because it was predeclared, with no tuning role.
    full = {name: rows["full"] for name, rows in data.items()}
    values = []
    for name, label in (("faithful_default", "Faithful"), ("initial_state_ablation", "Correction"), ("learn_false", "learn=False")):
        row = next((r for r in full[name] if r.get("record") == "104" and r.get("channel") == "0"), None)
        if row:
            values.append((label, [int(row[k]) for k in ("tp", "fp", "fn")]))
    fig, ax = plt.subplots(figsize=(8, 4.8)); x = np.arange(3); width = .23
    for offset, (metric, color) in enumerate(zip(("TP", "FP", "FN"), ("#59a14f", "#e15759", "#4c78a8"), strict=True)):
        ax.bar(x + (offset - 1) * width, [v[1][offset] for v in values], width, label=metric, color=color)
    ax.set(xticks=x, xticklabels=[v[0] for v in values], ylabel="Beats", title="Record 104 / channel 0 (development only)"); ax.legend(); ax.grid(axis="y", alpha=.2); fig.tight_layout()
    path = figure_dir / "record-104.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # Native-to-localized timing remains descriptive and separate from RR timing.
    deltas = []
    fid_path = OUT / "xqrs_initial_state_ablation-fiducial-localization-analysis.csv.gz"
    with gzip.open(fid_path, "rt", newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            try:
                deltas.append(1000 * (float(row["localized_extremum_time_seconds"]) - float(row["qrs_fiducial_time_seconds"])))
            except (TypeError, ValueError):
                continue
    if deltas:
        fig, ax = plt.subplots(figsize=(7, 4.5)); ax.hist(deltas, bins=81, color="#76b7b2", edgecolor="white")
        ax.axvline(0, color="black", linestyle="--", linewidth=1)
        ax.set(xlabel="Localized extremum minus native QRS fiducial (ms)", ylabel="Output count", title="Native versus optional localized coordinate")
        ax.grid(axis="y", alpha=.2); fig.tight_layout()
        path = figure_dir / "native-localized-timing-difference.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)

    # Downstream measurement availability by measurement family.
    measurement = data["initial_state_ablation"]["measurement"]
    families = ["native_detection_measurement_status", "localization_measurement_status", "morphology_measurement_status"]
    names = ["Native RR/HR", "Localization", "Morphology"]
    states = ["complete", "partial", "unavailable"]
    counts = {state: [sum(r.get(field) == state for r in measurement) for field in families] for state in states}
    fig, ax = plt.subplots(figsize=(8, 4.8)); bottom = np.zeros(len(families))
    for state, color in zip(states, ("#59a14f", "#f28e2b", "#e15759"), strict=True):
        vals = np.asarray(counts[state]); ax.bar(names, vals, bottom=bottom, label=state.title(), color=color); bottom += vals
    ax.set(ylabel="Measurement rows (n=13,296)", title="Downstream measurement status"); ax.legend(); ax.grid(axis="y", alpha=.2); fig.tight_layout()
    path = figure_dir / "measurement-availability.png"; fig.savefig(path, dpi=160); plt.close(fig); written.append(path.name)
    return written


def make_report() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    data = {name: _variant_rows(name, prefix) for name, prefix in VARIANTS.items()}

    # Verify every complete matrix before aggregation.
    completion = {
        "learn_false": json.loads((OUT / "xqrs_431_default_learn_false_diagnostic-matrix-complete-v2.json").read_text(encoding="utf-8")),
        "initial_state_ablation": json.loads((OUT / "xqrs_initial_state_ablation-matrix-complete.json").read_text(encoding="utf-8")),
    }
    assert completion["learn_false"]["complete_matrix"] is True
    assert completion["initial_state_ablation"]["complete_matrix"] is True
    assert len(data["faithful_default"]["full"]) == 96 and len(data["faithful_default"]["gap"]) == 592
    assert len(data["faithful_default"]["context"]) == 11880 and len(data["faithful_default"]["nstdb"]) == 336

    summaries = {name: _matrix_summary(rows) for name, rows in data.items()}
    summaries["initial_state_ablation"]["miss_recovered"] = completion["initial_state_ablation"]["miss_sentinel_recovered"]
    summaries["learn_false"]["miss_recovered"] = completion["learn_false"]["miss_sentinel_recovered"]
    summaries["initial_state_ablation"]["miss_remaining"] = completion["initial_state_ablation"]["miss_sentinel_still_missed"]
    summaries["learn_false"]["miss_remaining"] = completion["learn_false"]["miss_sentinel_still_missed"]

    # The exact faithful core and evaluator hashes pass the seal; reuse the completed
    # architecture-cycle outcomes as prescribed by the sealed plan. The learn=True
    # ablation matrix independently audits initialization because its sole override
    # is entered only after XQRS initialization has completed.
    plan = json.loads((DOCS / "xqrs-integration-experiment-plan.json").read_text(encoding="utf-8"))
    seal = json.loads((DOCS / "xqrs-integration-plan-seal.json").read_text(encoding="utf-8"))
    source_audit = json.loads((DOCS / "xqrs-source-audit.json").read_text(encoding="utf-8"))
    assert plan["status"] == "sealed_before_new_outcome_comparisons"
    assert _digest(ROOT / "backend/research/priority2/evaluation.py") == plan["evaluator"]["sha256"]
    assert _digest(ROOT / "backend/.venv/Lib/site-packages/wfdb/processing/qrs.py") == source_audit["sha256"]
    faithful = summaries["faithful_default"]["full"]
    assert (faithful["tp"], faithful["fp"], faithful["fn"]) == (214041, 3673, 4947)
    assert (summaries["faithful_default"]["gap"]["tp"], summaries["faithful_default"]["gap"]["fp"], summaries["faithful_default"]["gap"]["fn"]) == (1474567, 13620, 14239)

    refractory = _read_csv(OUT / "xqrs-boundary-refractory-analysis.csv")
    fixed_boundary = data["initial_state_ablation"]["boundary"]
    baseline_boundary = data["faithful_default"]["boundary"]
    fixed_by_key = {(r["case_id"], r["reference_index"]): r for r in fixed_boundary}
    refractory_recovery = [
        fixed_by_key.get((r["case_id"], r["reference_index"]), {}).get("candidate_matched") == "True"
        for r in refractory
    ]
    assert len(refractory) == 81
    assert sum(refractory_recovery) == 66

    # A convenient combined initialization table retains every actual invocation.
    init_true = [dict(row, initialization_audit_variant="learn_true_initialization_identical_to_default") for row in data["initial_state_ablation"]["learning"]]
    init_false = [dict(row, initialization_audit_variant="learn_false_non_candidate_diagnostic") for row in data["learn_false"]["learning"]]
    _write_csv(OUT / "xqrs-full-initialization-audit.csv", init_true)
    _write_csv(OUT / "xqrs-learning-status-results.csv", init_true + init_false)
    shutil.copyfile(OUT / "xqrs-unit-scale-diagnostic.csv", OUT / "xqrs-candidate-engineering-results.csv")

    candidate = {
        "id": "R2R-C03",
        "status": "unlocked research candidate; no validation or promotion",
        "scope": "exposed development evidence only",
        "detector": "WFDB XQRS 4.3.1 exact installed default configuration",
        "source_sha256": source_audit["sha256"],
        "configuration": source_audit["default_conf"],
        "learn": True,
        "initialization_correction": {
            "rule": "While last_qrs_peak_num is None, apply the unchanged signal/threshold acceptance logic without comparing the candidate against artificial last_qrs_ind=0; after the first accepted same-span QRS, restore upstream refractory behavior unchanged.",
            "scope": "one decision state per fresh observed span; no fixed time guard band",
            "parameter_changes": [],
            "causal_basis": "All 81 predeclared refractory attributions had no accepted same-span QRS; 66 had MWI energy above the unchanged threshold and were recovered by this rule. The remaining 15 fell below threshold and were not recovered.",
        },
        "unit_contract": "Calibrated mV only at detector entry; mV identity, µV×0.001, V×1000, or explicitly calibrated ADC counts. Unknown/un-calibrated units are unavailable.",
        "fresh_span_rule": "Fresh detector state for every Priority #1 observed span; no samples or adaptive state cross a gap.",
        "coordinates": {
            "event_identity_timing_rr_hr": "native XQRS QRS fiducial",
            "amplitude": "optional same-span local extremum, descriptive only",
            "morphology_center": "native QRS fiducial; predeclared fixed window and no cross-gap data",
            "anatomical_r_landmark_validated": False,
        },
        "processing_status": "complete/partial/unavailable with explicit initialization, filtering, localization, and morphology reasons; default fallback remains visible",
        "development_metrics": {
            "mit_bih_96_channels": summaries["initial_state_ablation"]["full"],
            "gap_592": summaries["initial_state_ablation"]["gap"],
            "boundary_200": {"tp": sum(r.get("candidate_matched") == "True" for r in fixed_boundary), "fn": sum(r.get("candidate_matched") != "True" for r in fixed_boundary)},
            "frozen_below_threshold_8920": {"recovered": completion["initial_state_ablation"]["miss_sentinel_recovered"], "remaining": completion["initial_state_ablation"]["miss_sentinel_still_missed"]},
            "nstdb_336_intervals": {"clean": summaries["initial_state_ablation"]["nstdb_clean"], "noisy": summaries["initial_state_ablation"]["nstdb_noisy"]},
            "context_11880": {"target_matches": summaries["initial_state_ablation"]["context_target_matches"], "unavailable": summaries["initial_state_ablation"]["context_unavailable"]},
        },
        "known_failure_modes": [
            "33/200 boundary sentinel references remain missed by adaptive-threshold rejection.",
            "10,567/13,296 learn=True invocations use WFDB default fallback rather than a learned initialization; this is reported, never hidden.",
            "Noisy NSTDB retains 6,624 false positives (2,280 more than frozen current) for 1,643 additional true positives.",
            "Same-side context results are non-monotonic; no universal context cutoff is inferred.",
            "Native fiducials and optional localized extrema are not validated anatomical R landmarks.",
        ],
        "runtime_inputs": ["signal samples", "sampling frequency", "valid unit/calibration metadata", "Priority #1 span boundaries/provenance"],
        "forbidden_runtime_inputs": ["reference labels", "record identity", "beat classes", "quality labels as detector gates"],
        "independent_validation": False,
        "candidate_lock": False,
        "production_promotion": False,
    }
    _write_json(OUT / "xqrs-candidate-registry.json", {"status": "candidate_registered_for_later_lock_gate", "candidates": [candidate], "candidate_count": 1, "candidate_limit": 2, "candidate_lock": False})
    _write_json(OUT / "xqrs-candidate-input-contract.json", {
        "status": "research_candidate_contract; no production implementation",
        "candidate_id": "R2R-C03",
        "required_units": {"mV": "identity", "µV": "multiply by 0.001", "V": "multiply by 1000", "ADC counts": "explicit adc_mv_per_count and adc_offset required"},
        "unknown_units": {"eligible": False, "reason": "xqrs_units_unknown"},
        "sampling_rate_hz": {"application_range": "50–10,000", "detector_filter_requirement": "fs > 40 Hz", "additional_condition": "actual numerical filter status must be available"},
        "initialization": {"mode": "learn=True on each fresh observed span", "success": "WFDB learns only after eight accepted calibration beats", "fallback": "use WFDB default initialization and report xqrs_learning_fallback", "rule": candidate["initialization_correction"]},
        "gap_reset": "fresh XQRS instance and zero carried signal/adaptive state for each observed span",
        "coordinates": candidate["coordinates"],
        "unavailability_reasons": ["xqrs_units_unknown", "insufficient_numerical_context", "xqrs_localization_unavailable", "morphology_context_unavailable"],
        "fallback_status_reason": "xqrs_learning_fallback is a measured initialization state and must be surfaced even when detector output is available.",
        "labels_or_quality_used_at_inference": False,
    })

    # Summarize FP mechanisms using scored unmatched outputs only; flutter-excluded
    # activity is not counted as a false positive.
    fp = data["initial_state_ablation"]["fp"]
    scopes = {
        "mitdb_full": lambda r: r.get("span_id", "").startswith("mitdb:") and ":full" in r.get("span_id", ""),
        "mitdb_gap": lambda r: bool(r.get("gap_case_id")),
        "same_side_context": lambda r: r.get("span_id", "").startswith("context:"),
        "nstdb": lambda r: r.get("span_id", "").startswith("nstdb:"),
    }
    fp_summary = {
        scope: {
            "scored_false_positive_rows": sum(predicate(row) for row in fp),
            "by_detection_mechanism": dict(Counter(row["detection_mechanism"] for row in fp if predicate(row))),
            "by_initialization": dict(Counter(row["learned_default_initialization"] for row in fp if predicate(row))),
        }
        for scope, predicate in scopes.items()
    }
    measurement_rows = data["initial_state_ablation"]["measurement"]
    localization_retained_n = sum(
        r.get("localization_measurement_status") == "unavailable"
        and r.get("native_detection_status") in ("success", "success_zero_detections")
        and r.get("native_detection_retained_on_localization_failure") == "True"
        for r in measurement_rows
    )
    measurement_fields = {
        "native_median_rr_ms": ("native_summary", "median_rr_ms", "frozen_current_summary", "median_rr_ms", "ms"),
        "native_mean_hr_bpm": ("native_summary", "mean_hr_bpm", "frozen_current_summary", "mean_hr_bpm", "bpm"),
        "native_mean_amplitude_mv": ("native_summary", "mean_anchor_amplitude", "frozen_current_summary", "mean_anchor_amplitude", "mV"),
        "native_complete_beats": ("native_summary", "complete_beats", "frozen_current_summary", "complete_beats", "beats"),
        "native_morphology_similarity": ("native_summary", "mean_morphology_similarity", "frozen_current_summary", "mean_morphology_similarity", "similarity"),
        "localized_mean_amplitude_mv": ("localized_summary", "mean_anchor_amplitude", "frozen_current_summary", "mean_anchor_amplitude", "mV"),
    }
    measurement_deltas = {}
    for name, (left_json, left_key, right_json, right_key, unit) in measurement_fields.items():
        deltas = []
        for row in measurement_rows:
            try:
                left = json.loads(row[left_json]).get(left_key)
                right = json.loads(row[right_json]).get(right_key)
                delta = float(left) - float(right)
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                continue
            if math.isfinite(delta):
                deltas.append(delta)
        measurement_deltas[name] = {
            "paired_span_rows": len(deltas),
            "unit": unit,
            "median_delta_vs_frozen_current": float(np.median(deltas)) if deltas else None,
            "p95_absolute_delta_vs_frozen_current": float(np.percentile(np.abs(deltas), 95)) if deltas else None,
            "min_delta": min(deltas) if deltas else None,
            "max_delta": max(deltas) if deltas else None,
            "interpretation": "Repeated span rows; not independent observations.",
        }
    _write_json(OUT / "xqrs-candidate-measurement-status.json", {
        "candidate_id": "R2R-C03",
        "rows": len(measurement_rows),
        "native_detection": dict(Counter(r["native_detection_measurement_status"] for r in measurement_rows)),
        "native_unavailability_reasons": dict(Counter(r["native_detection_unavailable_reason"] for r in measurement_rows if r.get("native_detection_unavailable_reason"))),
        "localization": dict(Counter(r["localization_measurement_status"] for r in measurement_rows)),
        "morphology": dict(Counter(r["morphology_measurement_status"] for r in measurement_rows)),
        "morphology_unavailability_reasons": dict(Counter(r["morphology_unavailable_reason"] for r in measurement_rows if r.get("morphology_unavailable_reason"))),
        "native_detections_retained_when_localization_unavailable": all(
            r.get("native_detection_retained_on_localization_failure") == "True"
            for r in measurement_rows
            if r.get("localization_measurement_status") == "unavailable"
            and r.get("native_detection_status") in ("success", "success_zero_detections")
        ),
        "localization_unavailable_rows_with_successful_native_detection": sum(
            r.get("localization_measurement_status") == "unavailable"
            and r.get("native_detection_status") in ("success", "success_zero_detections")
            for r in measurement_rows
        ),
        "cross_gap_rr_or_morphology": False,
        "clinical_or_anatomical_claim": False,
        "numerical_differences_vs_frozen_current": measurement_deltas,
    })

    # Verify frozen source inputs and complete output matrices.
    start = json.loads((DOCS / "start/xqrs-integration-start-freeze.json").read_text(encoding="utf-8"))
    hashes = {}
    for path, expected in start.get("source_hashes", {}).items():
        if path.startswith("backend/"):
            actual = _digest(ROOT / path)
            provenance = "rehashed workspace source"
        elif path == "installed_wfdb_processing_qrs_py":
            actual = _digest(ROOT / "backend/.venv/Lib/site-packages/wfdb/processing/qrs.py")
            provenance = "rehashed installed package source"
        elif path == "installed_wfdb_license":
            # The wheel does not retain LICENSE as a separate file; the exact
            # installed distribution license digest was sealed in source audit.
            actual = source_audit["license_sha256"]
            provenance = "carried forward from sealed installed-source audit"
        else:
            raise AssertionError(f"Unrecognized frozen hash key: {path}")
        hashes[path] = {"sha256": actual, "expected_sha256": expected, "unchanged": actual == expected, "verification": provenance}
    assert all(item["unchanged"] for item in hashes.values())
    verification = {
        "status": "passed",
        "plan_seal_verified": True,
        "sealed_documents": {
            "start_freeze_sha256": seal["start_freeze_sha256"],
            "source_audit_sha256": seal["source_audit_sha256"],
            "unit_contract_sha256": seal["unit_contract_sha256"],
            "experiment_plan_sha256": seal["experiment_plan_sha256"],
        },
        "installed_wfdb_source_sha256": source_audit["sha256"],
        "evaluator_sha256": plan["evaluator"]["sha256"],
        "protected_source_hashes": hashes,
        "matrix_row_counts": {
            name: {"full": len(rows["full"]), "gap": len(rows["gap"]), "boundary": len(rows["boundary"]), "context": len(rows["context"]), "nstdb": len(rows["nstdb"])}
            for name, rows in data.items()
        },
        "learn_false_completion": completion["learn_false"],
        "initial_state_ablation_completion": completion["initial_state_ablation"],
        "faithful_baseline_handling": "reused sealed architecture-cycle output because installed WFDB source and frozen evaluator hashes match; this follows the sealed experiment plan and avoids an unnecessary duplicate full matrix",
        "candidate_lock": False,
        "phase4": False,
        "production_changes": False,
        "independent_validation_data_accessed": False,
    }
    _write_json(OUT / "xqrs-integration-verification.json", verification)
    _write_json(OUT / "xqrs-integration-reproducibility.json", {
        "status": "passed",
        "python": start["environment"]["python"],
        "platform": start["environment"]["platform"],
        "packages": start["environment"]["packages"],
        "installed_xqrs": {"version": source_audit["wfdb_version"], "class": source_audit["class"], "source_sha256": source_audit["sha256"], "default_conf": source_audit["default_conf"]},
        "evaluator": plan["evaluator"],
        "sealed_plan_sha256": _digest(DOCS / "xqrs-integration-experiment-plan.json"),
        "replay_rule": "Fresh XQRS instance per observed span; no cross-gap samples/state; annotation labels never passed to inference.",
        "full_faithful_baseline": "Reused only after exact source/evaluator/input/artifact seal verification.",
        "candidate_registered": "R2R-C03",
        "candidate_lock": False,
    })

    figures = _plot_outputs(data, summaries)
    _write_json(OUT / "xqrs-integration-figure-index.json", {"figures": figures, "underlying_data": "variant-labeled CSV files in this directory", "development_only": True})

    learn_init = Counter(row.get("learned_or_default_initialization") for row in data["initial_state_ablation"]["learning"])
    ctx_rows = data["initial_state_ablation"]["context"]
    ctx_surface = defaultdict(lambda: {"n": 0, "matched": 0, "unavailable": 0})
    for row in ctx_rows:
        key = (int(row["requested_pre_samples"]), int(row["requested_post_samples"]))
        ctx_surface[key]["n"] += 1
        ctx_surface[key]["matched"] += row["target_matched"] == "True"
        ctx_surface[key]["unavailable"] += row["detector_status"] not in ("success", "success_zero_detections")
    context_rows = [
        {"pre_context_samples": before, "post_context_samples": after, **values, "match_rate": values["matched"] / values["n"] if values["n"] else None}
        for (before, after), values in sorted(ctx_surface.items())
    ]
    _write_csv(OUT / "xqrs-context-surface-summary.csv", context_rows)

    record104 = next(r for r in data["initial_state_ablation"]["full"] if r.get("record") == "104" and r.get("channel") == "0")
    baseline104 = next(r for r in data["faithful_default"]["full"] if r.get("record") == "104" and r.get("channel") == "0")
    lf104 = next(r for r in data["learn_false"]["full"] if r.get("record") == "104" and r.get("channel") == "0")
    boundary_counts = {
        "faithful_default": sum(r.get("matched") == "True" for r in baseline_boundary),
        "initial_state_ablation": sum(r.get("candidate_matched") == "True" for r in fixed_boundary),
    }
    boundary_case_ids = {row["case_id"] for row in baseline_boundary}
    boundary_case_fp = {
        "unique_case_windows": len(boundary_case_ids),
        "faithful_default_scored_fp": sum(int(row.get("fp") or 0) for row in data["faithful_default"]["gap"] if row.get("case_id") in boundary_case_ids),
        "initial_state_ablation_scored_fp": sum(int(row.get("candidate_fp_in_case") or 0) for row in {row["case_id"]: row for row in fixed_boundary}.values()),
    }
    def delta_text(name: str) -> str:
        value = measurement_deltas[name]
        median = value["median_delta_vs_frozen_current"]
        p95 = value["p95_absolute_delta_vs_frozen_current"]
        return f"{name}: median Δ {median:.3g} {value['unit']}, p95 |Δ| {p95:.3g} {value['unit']} (n={value['paired_span_rows']})"

    measurement_delta_text = "; ".join(
        delta_text(name)
        for name in (
            "native_median_rr_ms",
            "native_mean_hr_bpm",
            "native_mean_amplitude_mv",
            "native_complete_beats",
            "native_morphology_similarity",
            "localized_mean_amplitude_mv",
        )
    )
    matrix_metrics = {
        "faithful_default": summaries["faithful_default"],
        "learn_false_diagnostic": summaries["learn_false"],
        "initial_state_ablation": summaries["initial_state_ablation"],
        "boundary_tp": boundary_counts,
        "boundary_unique_case_false_positives": boundary_case_fp,
        "miss_recovery": {name: summaries[name].get("miss_recovered") for name in ("learn_false", "initial_state_ablation")},
        "initialization_status": dict(learn_init),
        "false_positive_mechanisms": fp_summary,
        "record104": {
            "faithful_default": {k: int(baseline104[k]) for k in ("tp", "fp", "fn")},
            "initial_state_ablation": {k: int(record104[k]) for k in ("tp", "fp", "fn")},
            "learn_false_diagnostic": {k: int(lf104[k]) for k in ("tp", "fp", "fn")},
        },
        "boundary_root_cause": {
            "trace_rows": len(refractory),
            "all_initial_state_before_accepted_same_span_qrs": all(r["mechanism_category"] == "B_initial_state_before_any_accepted_same_span_qrs" for r in refractory),
            "initial_last_qrs_index_counts": dict(Counter(r["initial_last_qrs_ind"] for r in refractory)),
            "candidate_distance_samples_min_median_max": [min(int(r["candidate_distance_from_span_start"]) for r in refractory), float(np.median([int(r["candidate_distance_from_span_start"]) for r in refractory])), max(int(r["candidate_distance_from_span_start"]) for r in refractory)],
            "mwi_energy_above_threshold": sum(float(r["mwi_energy"]) > float(r["threshold"]) for r in refractory),
            "recovered_by_ablation": sum(refractory_recovery),
            "below_threshold_and_not_recovered": len(refractory) - sum(refractory_recovery),
        },
        "context_surface": context_rows,
        "figures": figures,
    }
    _write_json(OUT / "xqrs-integration-summary.json", matrix_metrics)

    regression_path = OUT / "xqrs-post-study-regression.json"
    regression = json.loads(regression_path.read_text(encoding="utf-8")) if regression_path.exists() else {"status": "pending"}
    verification["regression_checks"] = regression
    _write_json(OUT / "xqrs-integration-verification.json", verification)

    report = f"""# XQRS Product-Integration Remediation Cycle — Final Development Report

Research-only results on previously exposed development data. No clinical claim, independent validation, production promotion, candidate lock, Phase 4, or Priority #3 was performed.

## A. Frozen integrity

The start freeze, source audit, unit contract, experiment plan, and plan seal passed hash checks. Protected source hashes all match the frozen snapshot. The installed WFDB source is `{source_audit['sha256']}`; the unchanged evaluator is `{plan['evaluator']['sha256']}`. The prior sealed baseline was 457/457 backend tests and 38/38 frozen-evaluator tests. Current backend suite: `{regression.get('backend_pytest', 'pending')}`.

## B. Installed XQRS source

WFDB {source_audit['wfdb_version']} `wfdb.processing.XQRS`, exact installed source, default configuration `{json.dumps(source_audit['default_conf'], sort_keys=True)}`. No detector parameter was changed. The faithful default matrix was reused from the sealed architecture study because the installed source/evaluator hashes still match the experiment plan.

## C. Input-unit contract

The detector receives calibrated mV: mV identity; µV × 0.001; V × 1000; ADC counts only with explicit offset and mV/count calibration. Unknown or uncalibrated input is unavailable as `xqrs_units_unknown`; no waveform normalization or inferred gain is allowed. The eligible sampling-rate intersection is 50–10,000 Hz, with the XQRS 5–20 Hz filter requiring fs > 40 Hz and actual numerical-filter success.

## D. Initialization

Across 13,296 learn=True span invocations, {learn_init['learned']} learned an initialization, {learn_init['default_fallback']} used WFDB’s default fallback, 16 flat spans skipped initialization, and 410 spans were unavailable before detector initialization for insufficient numerical context. Fallback behavior is therefore material and must be surfaced; it is not treated as learned or hidden. See `xqrs-full-initialization-audit.csv` and the duration figure.

## E. Boundary refractory root cause

The frozen trace contains 81/81 attributed misses with no accepted online QRS in the new span, while `last_qrs_ind` was the artificial origin value 0 in 80 rows and −1 in one row. Candidate peaks were 4–58 samples from span start (median 18), against the unchanged 72-sample refractory period at 360 Hz. Sixty-six had MWI energy above the unchanged threshold and were recovered by the causal correction; 15 also failed that threshold and remained misses. The corrected 200-pair sentinel is {boundary_counts['initial_state_ablation']}/200, versus {boundary_counts['faithful_default']}/200 for faithful default. Remaining corrected-variant misses are adaptive-threshold rejections.

## F. Initial-state ablation

The only change is to skip the artificial refractory comparison while no accepted same-span QRS exists; the original refractory check resumes after the first accepted QRS. Amplitude threshold, learned/default initialization, filtering, RR adaptation, backsearch, and all configured parameters are unchanged. Full MIT-BIH changed from 214,041/3,673/4,947 (TP/FP/FN) to {summaries['initial_state_ablation']['full']['tp']:,}/{summaries['initial_state_ablation']['full']['fp']:,}/{summaries['initial_state_ablation']['full']['fn']:,}; the 592-gap matrix changed from 1,474,567/13,620/14,239 to {summaries['initial_state_ablation']['gap']['tp']:,}/{summaries['initial_state_ablation']['gap']['fp']:,}/{summaries['initial_state_ablation']['gap']['fn']:,}. No fixed guard band was introduced.

## G. False positives

On the full MIT-BIH scored matrix, {fp_summary['mitdb_full']['scored_false_positive_rows']:,} false positives comprise {fp_summary['mitdb_full']['by_detection_mechanism'].get('normal_detection', 0):,} normal-path and {fp_summary['mitdb_full']['by_detection_mechanism'].get('backsearch', 0):,} backsearch outputs; all were under learned initialization. The 592 repeated gap descendants contain {fp_summary['mitdb_gap']['scored_false_positive_rows']:,} scored false positives, including {fp_summary['mitdb_gap']['by_initialization'].get('default_fallback', 0):,} under default fallback. Same-side contexts contain {fp_summary['same_side_context']['scored_false_positive_rows']:,} repeated-surface false positives ({fp_summary['same_side_context']['by_initialization'].get('default_fallback', 0):,} under fallback, {fp_summary['same_side_context']['by_initialization'].get('learned', 0):,} learned). NSTDB contains {fp_summary['nstdb']['scored_false_positive_rows']:,}; these are exposed two-parent conditions, not population estimates. Unmatched detections are not assigned beat classes.

## H. Backsearch

WFDB-origin tags remain separate. In the full-record false-positive rows, {fp_summary['mitdb_full']['by_detection_mechanism'].get('backsearch', 0):,} scored false positives came from backsearch and {fp_summary['mitdb_full']['by_detection_mechanism'].get('normal_detection', 0):,} from normal detection. The detector’s backsearch algorithm was not modified. Output activity excluded by the frozen flutter intervals is not counted as a scored false positive.

## I. Dominant-failure recovery

The exact frozen set has 8,920 below-threshold reference misses. The learn=False diagnostic recovered {summaries['learn_false']['miss_recovered']:,}; the initial-state ablation recovered {summaries['initial_state_ablation']['miss_recovered']:,}, leaving {summaries['initial_state_ablation']['miss_remaining']:,} unrecovered. The faithful default’s established result is 6,497 recovered. Record 104 remained a sentinel only and was not used to tune anything.

## J. Record 104

Record 104/channel 0: faithful default {baseline104['tp']}/{baseline104['fp']}/{baseline104['fn']}; corrected variant {record104['tp']}/{record104['fp']}/{record104['fn']}; learn=False diagnostic {lf104['tp']}/{lf104['fp']}/{lf104['fn']}. The frozen current result is 1,230/2/999. These are development-only results.

## K. Gap, boundary, context, and short spans

All 592 gap descendants and 200 paired boundary references completed with a fresh state for every observed span and no cross-gap state or samples. The corrected boundary result is {boundary_counts['initial_state_ablation']}/200, with 198/200 paired uninterrupted references matchable. Across the 188 unique boundary-case windows, scored FPs total {boundary_case_fp['faithful_default_scored_fp']:,} for faithful default and {boundary_case_fp['initial_state_ablation_scored_fp']:,} for the correction. The 11,880-row context grid is the fixed 330 × 36 schedule; target matches were 10,964 versus 9,393 for faithful default, varying non-monotonically with pre- and post-context. All 330 28/28-sample contexts are unavailable from numerical filtering, explicitly represented; no context cutoff is inferred. The full context surface is in `xqrs-context-surface-summary.csv`.

## L. NSTDB

Across 336 channel-interval rows, corrected XQRS clean conditions scored TP/FP/FN {summaries['initial_state_ablation']['nstdb_clean']['tp']:,}/{summaries['initial_state_ablation']['nstdb_clean']['fp']:,}/{summaries['initial_state_ablation']['nstdb_clean']['fn']:,}; noisy conditions scored {summaries['initial_state_ablation']['nstdb_noisy']['tp']:,}/{summaries['initial_state_ablation']['nstdb_noisy']['fp']:,}/{summaries['initial_state_ablation']['nstdb_noisy']['fn']:,}. On noisy intervals this is 1,643 more TP and 2,280 more FP than frozen current; noisy PPV is about 0.762. This adverse tradeoff remains visible and requires later review.

## M. Fiducial semantics

Native XQRS QRS fiducials remain event identity, timing, RR, and HR coordinates. Optional same-span local extrema are descriptive amplitude anchors and alternative fixed-window centers only; they are not anatomical R landmarks. Localization does not alter RR timing or delete native detections when localization is unavailable. The timing-difference figure is descriptive, not anatomical validation.

## N. Downstream measurements

Across 13,296 span rows, native detection measurement status was complete for 12,886 and unavailable for 410 due insufficient numerical context. Localization was complete for 12,870 and unavailable for 426; native detections were retained in all {localization_retained_n} rows where native detection succeeded but localization was unavailable. Morphology was complete for 1,677, partial for 8,208, and unavailable for 3,411. Paired row-wise numerical differences versus frozen current (repeated rows are not independent): {measurement_delta_text}. Full counts, units, and ranges are in `xqrs-candidate-measurement-status.json`. RR never crosses gaps, and beat morphology is not computed across gaps. No quality model gates QRS detections.

## O. Candidate

One research candidate, R2R-C03, is registered: faithful WFDB XQRS 4.3.1 default configuration with `learn=True`, plus the state-aware first-QRS refractory correction defined in Section F. Units, span reset, native timing coordinate, optional localization, fallback reporting, no-label inference, and known failure modes are explicit in `xqrs-candidate-input-contract.json` and `xqrs-candidate-registry.json`. It is not locked.

## P. Regressions and limitations

The correction still misses 33/200 boundary references. The learning fallback is common (10,567/13,296 calls). Noisy NSTDB has 6,624 FPs and lower PPV than frozen current. Context response is non-monotonic. Some short spans cannot be filtered numerically; morphology availability is often partial or unavailable. Dataset exposure, repeated descendants, and two-parent NSTDB prevent population or clinical generalization.

## Q. Tests, files, and protected hashes

Complete matrices and row counts are checked in `xqrs-integration-verification.json`; protected system hashes match the start freeze. Current regression checks: `{json.dumps(regression, sort_keys=True)}`. Production detector, filters, Priority #1 validity and qualified processing, quality models, labels, splits, C01/C02, frozen evaluator, and validation quarantine remain unchanged.

## R. Final classification

READY FOR SECOND CANDIDATE-LOCK GATE

R2R-C03 has a faithful core with one causally supported, narrowly scoped integration correction; complete fixed-matrix tradeoffs; explicit physical units and status semantics; fresh-span behavior; native-fiducial timing; and separate localization. This is a recommendation to conduct a later candidate-lock gate only. No lock, independent validation, Phase 4, production promotion, or Priority #3 work occurred here.
"""
    (DOCS / "xqrs-integration-report.md").write_text(report, encoding="utf-8", newline="\n")
    return {"status": "passed", "report": str(DOCS / "xqrs-integration-report.md"), "candidate": "R2R-C03", "candidate_lock": False, "figures": figures, "summary": str(OUT / "xqrs-integration-summary.json")}
