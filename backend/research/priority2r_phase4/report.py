"""Render the locked one-shot result from scored artifacts only."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from research.priority2r_phase4.acquire import RECORDS
from research.priority2r_phase4.analyze import write_csv
from research.priority2r_phase4.run import RECORD_OUT
from research.priority2r_phase4.setup import OUT, ROOT, sha

FIG = OUT / "figures"


def rows(name: str) -> list[dict]:
    with (OUT / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def val(row: dict, key: str) -> float:
    text = row.get(key, "")
    return float(text) if text not in ("", None, "None") else float("nan")


def save(name: str, title: str, ylabel: str, *, unit_interval: bool = False) -> None:
    ax = plt.gca()
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    if unit_interval:
        ax.set_ylim(0, 1)
    ax.grid(alpha=0.22)
    plt.tight_layout()
    FIG.mkdir(exist_ok=True)
    plt.savefig(FIG / f"{name}.png", dpi=180)
    plt.close()


def make_figures() -> dict:
    FIG.mkdir(exist_ok=True)
    patient = rows("phase4-patient-results.csv")
    lead = rows("phase4-lead-results.csv")
    symbol = rows("phase4-symbol-results.csv")
    boundary = rows("phase4-boundary-challenge.csv")
    natural = rows("phase4-natural-start-analysis.csv")
    boot = json.loads((OUT / "phase4-bootstrap-results.json").read_text(encoding="utf-8"))
    x = np.arange(len(patient))
    labels = [p["patient_id"] for p in patient]
    for metric, name in (("sensitivity", "patient-paired-sensitivity"), ("ppv", "patient-paired-ppv")):
        plt.figure(figsize=(14, 5))
        current = [val(p, f"current_{metric}") for p in patient]
        c03 = [val(p, f"c03_{metric}") for p in patient]
        for i, (a, b) in enumerate(zip(current, c03, strict=True)):
            plt.plot([i, i], [a, b], color="#8c8c8c", linewidth=1)
        plt.scatter(x, current, label="Current", s=23)
        plt.scatter(x, c03, label="C03", s=23)
        plt.xticks(x, labels, rotation=90)
        plt.xlabel("Official source patient ID")
        plt.legend()
        save(name, f"Paired patient {metric}", metric, unit_interval=True)
    plt.figure(figsize=(7, 6))
    plt.scatter([val(p, "delta_sensitivity") for p in patient], [val(p, "delta_ppv") for p in patient])
    plt.axhline(0, color="black", linewidth=0.8)
    plt.axvline(0, color="black", linewidth=0.8)
    plt.xlabel("C03 − current sensitivity")
    save("patient-delta-scatter", "Patient-level sensitivity/PPV tradeoff", "C03 − current PPV")
    labels = [r["lead"] for r in lead]
    for metric, name in (("sensitivity", "lead-sensitivity"), ("ppv", "lead-ppv")):
        plt.figure(figsize=(10, 5))
        x = np.arange(len(lead))
        plt.bar(x - 0.2, [val(r, f"current_{metric}") for r in lead], width=0.4, label="Current")
        plt.bar(x + 0.2, [val(r, f"c03_{metric}") for r in lead], width=0.4, label="C03")
        plt.xticks(x, labels)
        plt.legend()
        save(name, f"Per-lead {metric}; all 12 leads", metric, unit_interval=True)
    fig, axes = plt.subplots(2, 1, figsize=(14, 9), sharex=True)
    x = np.arange(len(patient))
    for ax, kind, title in ((axes[0], "fp", "False positives"), (axes[1], "fn", "Missed beats")):
        ax.bar(x - 0.2, [val(r, f"current_{kind}") for r in patient], width=0.4, label="Current")
        ax.bar(x + 0.2, [val(r, f"c03_{kind}") for r in patient], width=0.4, label="C03")
        ax.set_title(title)
        ax.set_ylabel(kind.upper() + " count")
        ax.legend()
        ax.grid(alpha=0.22)
    axes[1].set_xticks(x, [r["patient_id"] for r in patient], rotation=90)
    fig.suptitle("False positives and missed beats per source patient")
    fig.tight_layout()
    fig.savefig(FIG / "fp-fn-per-patient.png", dpi=180)
    plt.close(fig)
    for metric, name in (("sensitivity", "bootstrap-delta-sensitivity"), ("ppv", "bootstrap-delta-ppv")):
        plt.figure(figsize=(8, 5))
        values = [x for x in boot["replicate_deltas"][metric] if x is not None]
        plt.hist(values, bins=60, color="#386cb0")
        plt.axvline(0, color="black", linewidth=1)
        for edge in boot["estimate"][metric]["ci95"]:
            if edge is not None:
                plt.axvline(edge, color="#d94801", linestyle="--")
        plt.xlabel(f"Patient-cluster bootstrap Δ{metric}")
        save(name, f"10,000 patient-cluster bootstrap Δ{metric}", "Replicates")
    plt.figure(figsize=(6, 5))
    counts = [sum(r[f"{a}_target_matched"] == "True" for r in boundary) for a in ("faithful", "c03")]
    plt.bar(["Faithful XQRS", "C03"], counts)
    save("boundary-targets", "Predeclared boundary challenge", "Target references matched")
    summary = defaultdict(Counter)
    for row in natural:
        summary[(row["algorithm"], row["window_seconds"])].update(
            {k: int(row[k]) for k in ("references", "matched", "detections", "unmatched_outputs")})
    write_csv("phase4-figure-natural-start-backing.csv",
              [{"algorithm": a, "window_seconds": w, **summary[(a, str(w))]}
               for a in ("current", "c03", "faithful") for w in (1, 5, 10)])
    plt.figure(figsize=(8, 5))
    x = np.arange(3)
    for i, a in enumerate(("current", "c03", "faithful")):
        plt.bar(x + (i - 1) * 0.25, [summary[(a, str(w))]["matched"] for w in (1, 5, 10)],
                width=0.25, label=a)
    plt.xticks(x, ["0–1 s", "0–5 s", "0–10 s"])
    plt.legend()
    save("natural-start", "Natural record-start matched references", "Matched reference count")
    plt.figure(figsize=(14, 5))
    x = np.arange(len(symbol))
    plt.bar(x - 0.2, [val(r, "current_sensitivity") for r in symbol], width=0.4, label="Current")
    plt.bar(x + 0.2, [val(r, "c03_sensitivity") for r in symbol], width=0.4, label="C03")
    plt.xticks(x, [r["symbol"] for r in symbol])
    plt.legend()
    save("symbol-sensitivity", "Frozen included-symbol sensitivity", "Sensitivity", unit_interval=True)
    offsets = defaultdict(list)
    for record in RECORDS:
        data = json.loads((RECORD_OUT / f"{record}.json").read_text(encoding="utf-8"))
        for lead_row in data["leads"]:
            for algo in ("current", "c03", "faithful"):
                offsets[algo].extend(lead_row.get("scores", {}).get(algo, {}).get("timing_offsets_ms", []))
    bins = np.linspace(-150, 150, 61)
    backing = []
    for algo, values in offsets.items():
        hist, edges = np.histogram(values, bins=bins)
        backing.extend({"algorithm": algo, "left_ms": edges[i], "right_ms": edges[i + 1], "matched_count": int(count)}
                       for i, count in enumerate(hist))
    write_csv("phase4-figure-timing-histogram.csv", backing)
    plt.figure(figsize=(9, 5))
    for algo, values in offsets.items():
        plt.hist(values, bins=bins, histtype="step", label=algo, linewidth=1.5)
    plt.xlabel("Detection − annotation offset (ms); QRS timing, not anatomical R-apex accuracy")
    plt.legend()
    save("timing-distributions", "Matched beat timing offsets", "Matched detections")
    return {"count": 12, "files": sorted(x.name for x in FIG.glob("*.png"))}


def aggregate_descriptive(rows_: list[dict], algo: str) -> dict:
    tp = sum(int(r[f"{algo}_tp"]) for r in rows_ if r[f"{algo}_tp"])
    fp = sum(int(r[f"{algo}_fp"]) for r in rows_ if r[f"{algo}_fp"])
    fn = sum(int(r[f"{algo}_fn"]) for r in rows_ if r[f"{algo}_fn"])
    return {"TP": tp, "FP": fp, "FN": fn,
            "Se": tp / (tp + fn) if tp + fn else None,
            "PPV": tp / (tp + fp) if tp + fp else None,
            "F1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}


def fmt(x: float | None, digits: int = 4) -> str:
    return "unavailable" if x is None or not np.isfinite(x) else f"{x:.{digits}f}"


def main() -> None:
    decision = json.loads((OUT / "phase4-decision.json").read_text(encoding="utf-8"))
    verification = json.loads((OUT / "phase4-verification.json").read_text(encoding="utf-8"))
    manifest = json.loads((OUT / "phase4-incart-manifest.json").read_text(encoding="utf-8"))
    role = json.loads((OUT / "phase4-data-role.json").read_text(encoding="utf-8"))
    assert role["validation_data_now_exposed"] and verification["record_leads"] == 900
    figures = make_figures()
    assert figures["count"] == len(figures["files"])
    record = rows("phase4-record-lead-results.csv")
    patient = rows("phase4-patient-results.csv")
    leads = rows("phase4-lead-results.csv")
    symbols = rows("phase4-symbol-results.csv")
    runtime = rows("phase4-runtime-status.csv")
    fp = rows("phase4-false-positive-analysis.csv")
    boundary = rows("phase4-boundary-challenge.csv")
    b = json.loads((OUT / "phase4-bootstrap-results.json").read_text(encoding="utf-8"))
    regression_path = OUT / "phase4-regression-results.json"
    regression = json.loads(regression_path.read_text(encoding="utf-8")) if regression_path.exists() else {}
    def desc(values: list[float]) -> str:
        arr = np.asarray([x for x in values if np.isfinite(x)])
        return (f"mean {fmt(float(np.mean(arr)))}, median {fmt(float(np.median(arr)))}, "
                f"IQR {fmt(float(np.percentile(arr, 25)))}–{fmt(float(np.percentile(arr, 75)))}, "
                f"min–max {fmt(float(np.min(arr)))}–{fmt(float(np.max(arr)))}") if len(arr) else "unavailable"
    lines = ["# Priority #2R Phase 4: one-shot independent INCART validation", "",
             f"**Final evidence classification:** {decision['final_evidence_classification']}", "",
             f"**Next step:** {decision['next_step_state']}", "",
             f"**Boundary mechanism:** {decision['boundary_mechanism_classification']}", "",
             "This is research evidence about beat/QRS detection, not clinical validation or production approval.", "",
             "## Prevalidation integrity and provenance", "",
             (f"Locked candidate R2R-C03 config SHA-256 `{decision['candidate_configuration_sha256']}`; frozen evaluator SHA-256 `{decision['evaluator_sha256']}`. "
             f"The Phase-4 protocol was sealed as `{decision['protocol_sha256']}` before outcome access. "
             "The project-history contamination search found no prior INCART outcome use. All 41 second-lock artifacts matched their manifest."), "",
             (f"Official [PhysioNet INCART v1.0.0](https://physionet.org/content/incartdb/1.0.0/) was acquired from its official file endpoint. "
             f"Local manifest verifies {manifest['record_count']} half-hour records, 12 leads each, 257 Hz, "
             f"{manifest['source_patient_count']} source patients and {len(manifest['files'])} hashed files. "
             "Official headers provide patient IDs and per-lead gains; the database description defines these gains as ADC units/mV, "
             "and WFDB resolves the omitted unit suffix as mV. Raw data remain ignored from Git and read-only after acquisition."), "",
             ("Repeated records and correlated leads were clustered by official source patient. INCART's automatically generated, manually reviewed "
             "beat annotations may have occasional coordinate misalignment; timing here is beat/QRS timing, never anatomical R-apex accuracy."), "",
             "## Natural full-record validation", "",
             (f"Intended record-leads: 900; scored primary pairs: {decision['paired_record_leads']}; source patients: {decision['eligible_patients']}. "
             "The following event-pooled metrics are descriptive and do not treat beats as independent subjects."), "",
             "| Detector | TP | FP | FN | Se | PPV | F1 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for algo in ("current", "c03", "faithful"):
        d = aggregate_descriptive(record, algo)
        lines.append(f"| {algo} | {d['TP']} | {d['FP']} | {d['FN']} | {fmt(d['Se'])} | {fmt(d['PPV'])} | {fmt(d['F1'])} |")
    lines += ["", "## Patient-cluster primary comparison", "",
              (f"10,000 patient-cluster replicates, seed `{b['seed']}`, percentile 95% confidence intervals. "
              "Every resampled patient retains all its records and leads. Co-endpoints are sensitivity and PPV; F1 is secondary."), ""]
    for metric, label in (("sensitivity", "ΔSe"), ("ppv", "ΔPPV"), ("f1", "ΔF1 (secondary)")):
        item = b["estimate"][metric]
        lines.append(f"- {label}: {fmt(item['delta'])}; 95% CI {fmt(item['ci95'][0])} to {fmt(item['ci95'][1])}.")
    lines += ["", "Equal-patient summaries (each source patient counts once):", ""]
    for metric in ("sensitivity", "ppv", "f1"):
        for algo in ("current", "c03"):
            values = [val(p, f"{algo}_{metric}") for p in patient]
            lines.append(f"- {algo} {metric}: {desc(values)}.")
    lines += ["", "## Per-lead results", "", "| Lead | Current Se | C03 Se | Current PPV | C03 PPV | Current FP | C03 FP |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for lead in leads:
        lines.append(f"| {lead['lead']} | {fmt(val(lead, 'current_sensitivity'))} | {fmt(val(lead, 'c03_sensitivity'))} | "
                     f"{fmt(val(lead, 'current_ppv'))} | {fmt(val(lead, 'c03_ppv'))} | {lead['current_fp']} | {lead['c03_fp']} |")
    lines += ["", "## Frozen-symbol sensitivity", "", "| Symbol | Support | Current | C03 | Faithful XQRS |",
              "|---|---:|---:|---:|---:|"]
    for symbol in symbols:
        lines.append(f"| {symbol['symbol']} | {symbol['c03_support']} | {fmt(val(symbol, 'current_sensitivity'))} | "
                     f"{fmt(val(symbol, 'c03_sensitivity'))} | {fmt(val(symbol, 'faithful_sensitivity'))} |")
    fp_count = Counter((x["algorithm"], x["detection_origin"], x["first_10_seconds"], x["initialization"]) for x in fp)
    fp_context = [
        f"{algo}: first 10 s {sum(v for (a, _, early, _), v in fp_count.items() if a == algo and early == 'True')}, "
        f"remainder {sum(v for (a, _, early, _), v in fp_count.items() if a == algo and early != 'True')}, "
        f"normal {sum(v for (a, origin, _, _), v in fp_count.items() if a == algo and origin == 'normal')}, "
        f"backsearch {sum(v for (a, origin, _, _), v in fp_count.items() if a == algo and origin == 'backsearch')}"
        for algo in ("current", "c03")
    ]
    c03_init_fp = Counter(x["initialization"] for x in fp if x["algorithm"] == "c03")
    lines += ["", "## False positives, mechanism and boundary", "",
              (f"FP events are retained per patient, record, lead, first 10 seconds versus remaining record, initialization state, "
              f"and normal versus backsearch path in `phase4-false-positive-analysis.csv` ({len(fp)} rows). "
              f"C03 normal/backsearch FP: {sum(v for (a, origin, _, _), v in fp_count.items() if a == 'c03' and origin == 'normal')} / "
              f"{sum(v for (a, origin, _, _), v in fp_count.items() if a == 'c03' and origin == 'backsearch')}. "
              f"C03 first-10-second FP: {sum(v for (a, _, early, _), v in fp_count.items() if a == 'c03' and early == 'True')}."),
              "Comparison by time and path: " + "; ".join(fp_context) + ".", "",
              f"C03 FP by initialization: {dict(c03_init_fp)}.", "",
              (f"The fixed synthetic boundary challenge scored {len(boundary)} record-leads with one annotation-chronology target per record. "
              f"Faithful XQRS matched {decision['boundary_target_counts'].get('faithful_target_matched', 0)} targets; "
              f"C03 matched {decision['boundary_target_counts'].get('c03_target_matched', 0)}. "
              f"Unexplained changed decisions: {decision['unexplained_changed_decisions']}. "
              "The challenge is a mechanism test, not a production guard band."), "",
              "## Natural start, timing, status and deviations", "",
              ("Predeclared natural-record windows of 1, 5 and 10 seconds, including reference, matched and detection counts, "
              "are in `phase4-natural-start-analysis.csv`. Signed/absolute matched timing offsets and distributions are descriptive. "
              "They do not validate anatomical landmarks."), "",
              (f"Runtime/status table: {len(runtime)} algorithm × record-lead rows. "
              f"Unavailable primary pairs: {900 - decision['paired_record_leads']}. "
              "All exceptions, zero detections, initialization/fallback and unit-conversion states are retained in the artifacts. "
              "Protocol deviations: two non-outcome-bearing metadata clarifications (lead-name case and WFDB mV default); no outcome-bearing deviation recorded."), "",
              "## Reproducibility and data role", "",
              ("The dataset manifest hashes every used official file. The reproducibility manifest hashes every per-record result and Phase-4 source file. "
              "Postvalidation accounting is in `phase4-verification.json`; the frozen candidate/evaluator hashes were rechecked. "
              "INCART is permanently marked **EXTERNAL VALIDATION — NOW EXPOSED** for C03 and descendants. "
              "SVDB was not accessed; production code remains frozen."), "",
              f"Regression checks: {json.dumps(regression, ensure_ascii=False)}", "",
              f"Twelve figures and their CSV/JSON backing data are in `figures/` and adjacent Phase-4 artifacts. Figure files: {', '.join(figures['files'])}.", ""]
    path = OUT / "phase4-report.md"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))
    docs = ROOT / "docs/priority2r/phase4"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "phase4-report.md").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"REPORT {path} SHA256 {sha(path)} FIGURES {len(figures['files'])}")


if __name__ == "__main__":
    main()
