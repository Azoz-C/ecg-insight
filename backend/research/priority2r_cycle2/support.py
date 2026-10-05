"""Regenerate exact observed C01 energy support and compare to hidden full-record oracle."""

import gzip
import json
from collections import defaultdict

import numpy as np

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from research.priority2r.candidates import candidate_config
from research.priority2r.data import read_known_record
from research.priority2r.trace import trace_detector
from research.priority2r_cycle2.freeze import DOCS
from research.priority2r_phase3.common import ROOT, csv_write, digest, save

SOURCE = ROOT / "backend/research/results/priority2r/phase3/c01-block-audit.csv.gz"
MANIFEST = ROOT / "docs/priority2/gap-manifest.json"
BASE = ROOT / "backend/research/results/priority2r/phase2/baseline"


def run():
    targets = defaultdict(set)
    with gzip.open(SOURCE, "rt", encoding="utf-8", newline="") as stream:
        for row in __import__("csv").DictReader(stream):
            if row["population"] == "gaps" and row["support_clipped_vs_full"] == "True":
                targets[row["case_id"]].add(int(row["anchor_original"]))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    cases = {case["case_id"]: case for case in manifest if case["case_id"] in targets}
    assert set(cases) == set(targets)
    data_cache = {}
    energy_cache = {}
    full_blocks = {}
    output = []
    for case_id, anchors in targets.items():
        case = cases[case_id]
        record = case["record"]
        channel = int(case["channel"])
        fs = float(case["fs"])
        key = (record, channel)
        if key not in data_cache:
            data_cache[key] = read_known_record("mitdb", record)[0]
            with np.load(BASE / f"{record}-{channel}-arrays.npz") as archive:
                energy_cache[key] = archive["energy"].copy()
            with open(BASE / f"{record}-{channel}.json", encoding="utf8") as f:
                meta = json.load(f)
            full_blocks[key] = {b["anchor_original"]: b for b in meta["blocks"]}
        raw = np.asarray(data_cache[key].p_signal[:, channel], dtype=float)
        n = len(raw)
        spans = []
        cursor = 0
        for start, end in sorted(case["gaps"]):
            if cursor < start:
                spans.append((cursor, start))
            cursor = end
        if cursor < n:
            spans.append((cursor, n))
        for start, end in spans:
            try:
                filtered = filter_signal(raw[start:end], fs, ProcessingConfig())[0]["filtered"]
            except ValueError as exc:
                if "padlen" in str(exc):
                    continue
                raise
            trace = trace_detector(filtered, fs, offset=int(start), config=candidate_config("R2R-C01"))
            for b in trace.blocks:
                anchor = b["anchor_original"]
                if anchor not in anchors:
                    continue
                original = full_blocks[key][anchor]
                lo = b["support_start_local"]
                hi = b["support_end_local"]
                available = trace.arrays["energy"][lo:hi]
                flo, fhi = original["support_start_local"], original["support_end_local"]
                complete = energy_cache[key][flo:fhi]
                med = float(np.median(available))
                p98 = float(np.quantile(available, 0.98))
                full_med = float(np.median(complete))
                full_p98 = float(np.quantile(complete, 0.98))
                threshold = max(med + 0.25 * (p98 - med), np.finfo(float).eps)
                full_threshold = max(full_med + 0.25 * (full_p98 - full_med), np.finfo(float).eps)
                output.append(
                    {
                        "case_id": case_id,
                        "record": record,
                        "channel": channel,
                        "span_start": start,
                        "span_end": end,
                        "anchor_original": anchor,
                        "assignment_start": b["start_original"],
                        "assignment_end": b["end_original"],
                        "observed_support_start": b["support_start_original"],
                        "observed_support_end": b["support_end_original"],
                        "full_support_start": original["support_start_original"],
                        "full_support_end": original["support_end_original"],
                        "available_samples": len(available),
                        "full_samples": len(complete),
                        "removed_samples": len(complete) - len(available),
                        "retained_support_fraction": len(available) / len(complete),
                        "median_observed": med,
                        "median_full_oracle": full_med,
                        "median_difference": med - full_med,
                        "p98_observed": p98,
                        "p98_full_oracle": full_p98,
                        "p98_difference": p98 - full_p98,
                        "threshold_observed": threshold,
                        "threshold_full_oracle": full_threshold,
                        "threshold_difference": threshold - full_threshold,
                        "epsilon_floor_active_observed": med + 0.25 * (p98 - med) < np.finfo(float).eps,
                        "full_context_is_hidden_non_deployable_oracle": True,
                    }
                )
        if len(output) % 20 == 0:
            print(f"support cases {case_id}; exact blocks {len(output)}", flush=True)
    assert len(output) == 1810, (len(output), sum(map(len, targets.values())))
    csv_write(DOCS / "clipped-support-statistics.csv", output)

    def q(field):
        v = np.asarray([float(x[field]) for x in output])
        return {
            "n": len(v),
            **dict(
                zip(
                    ("p0", "p10", "p25", "p50", "p75", "p90", "p100"),
                    np.quantile(v, [0, 0.1, 0.25, 0.5, 0.75, 0.9, 1]).tolist(),
                    strict=True,
                )
            ),
        }

    summary = {
        "status": "passed",
        "blocks": len(output),
        "absolute_median_difference": q("median_difference"),
        "absolute_p98_difference": q("p98_difference"),
        "absolute_threshold_difference": q("threshold_difference"),
        "retained_support_fraction": q("retained_support_fraction"),
        "support_samples_removed": q("removed_samples"),
        "source_audit_sha256": digest(SOURCE),
        "full_values": "Hidden full-record diagnostic oracle only",
        "same_span_policy_changed": False,
        "minimum_support_inferred": False,
    }
    for field in ("median_difference", "p98_difference", "threshold_difference"):
        summary[f"absolute_{field}"] = q_abs(output, field)
    save(DOCS / "clipped-support-statistics-summary.json", summary)
    print(summary, flush=True)


def q_abs(rows, field):
    v = np.abs(np.asarray([float(x[field]) for x in rows]))
    return {
        "n": len(v),
        **dict(
            zip(
                ("p0", "p10", "p25", "p50", "p75", "p90", "p100"),
                np.quantile(v, [0, 0.1, 0.25, 0.5, 0.75, 0.9, 1]).tolist(),
                strict=True,
            )
        ),
    }


if __name__ == "__main__":
    run()
