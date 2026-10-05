"""Predeclared isolated development experiments; frozen product/evaluator untouched."""

import argparse
import hashlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime

import numpy as np

from app.processing.validity import eligible_spans
from research.priority2.evaluation import perturb
from research.priority2r.case import evaluate
from research.priority2r.data import frozen_score, observed_traces, read_known_record
from research.priority2r.io import DOCS, RESULTS, csv_rows, plain, save_trace
from research.priority2r.phase1 import DOCS as OLD_DOCS
from research.priority2r.phase1 import OUTPUT, PHASE, ROOT, digest, immutable, read
from research.priority2r.trace import CONFIGS, trace_detector


def array_hash(value):
    return hashlib.sha256(value.tobytes()).hexdigest()


def trace_metadata(trace):
    return {
        "start": trace.offset,
        "end": trace.offset + len(trace.ecg),
        "fs": trace.fs,
        "config": trace.config.to_dict(),
        "diagnostic_oracle": trace.oracle is not None,
        "array_sha256": {name: array_hash(value) for name, value in trace.arrays.items()},
        "blocks": trace.blocks,
        "final_local": trace.final_local.tolist(),
        "final_original": trace.final_original.tolist(),
        "regeneration": "research.priority2r.experiments.variant_traces on the same frozen case and config",
    }


def variant_traces(name, real, full):
    if name == "baseline":
        return real
    if name in CONFIGS:
        return [
            trace_detector(trace.ecg, trace.fs, offset=trace.offset, config=CONFIGS[name]) for trace in real
        ]
    if name not in {"oracle_display", "oracle_qrs", "oracle_features"}:
        raise ValueError("Variant is not predeclared")
    # DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE.
    # Each substitution is an actual upstream stage sliced at the same coordinates.
    result = []
    for trace in real:
        start, end = trace.offset, trace.offset + len(trace.ecg)
        overrides = None
        if name == "oracle_qrs":
            overrides = {"qrs": full.arrays["qrs"][start:end]}
        elif name == "oracle_features":
            overrides = {
                key: full.arrays[key][start:end] for key in ("qrs", "gradient", "squared_gradient", "energy")
            }
        result.append(
            trace_detector(full.ecg[start:end], trace.fs, offset=start, diagnostic_oracle=overrides)
        )
    return result


def write_variant(folder, name, outputs, traces, *, frozen_summary=None, control_matches=None):
    summary, references, detections, matches, peaks = outputs
    if frozen_summary is not None:
        summary["delta_fp"] = summary["fp"] - frozen_summary["fp"]
        summary["delta_fn"] = summary["fn"] - frozen_summary["fn"]
    else:
        summary["delta_fp"] = summary["delta_fn"] = 0
    if control_matches is not None:
        eligible = {row["reference_index"] for row in references if row["evaluable"]}
        summary["oracle_stage_lost"] = sum(i in control_matches and i not in matches for i in eligible)
        summary["oracle_stage_gained"] = sum(i not in control_matches and i in matches for i in eligible)
        summary["oracle_stage_shifted"] = sum(
            i in matches and i in control_matches and matches[i] != control_matches[i] for i in eligible
        )
    csv_rows(folder / f"{name}-references.csv.gz", references)
    csv_rows(folder / f"{name}-detections.csv.gz", detections)
    immutable(
        folder / f"{name}.json",
        plain(
            {
                "summary": summary,
                "traces": [
                    {**trace_metadata(trace), "diagnostic_oracle": name.startswith("oracle_")}
                    for trace in traces
                ],
                "peaks_sha256": array_hash(peaks),
                "reference_file_sha256": digest(folder / f"{name}-references.csv.gz"),
                "detection_file_sha256": digest(folder / f"{name}-detections.csv.gz"),
                "oracle_warning": "DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE"
                if name.startswith("oracle_")
                else None,
            }
        ),
    )
    return summary


def full_group(item):
    record, channel, fs, n = item["record"], item["channel"], item["fs"], item["samples"]
    cid = f"{record}-{channel}"
    folder = RESULTS / "experiments/full" / cid
    completion = folder / "complete.json"
    if completion.exists():
        return read(completion)
    _, refs, symbols, flutter = read_known_record("mitdb", record)
    with np.load(RESULTS / "baseline" / f"{cid}-arrays.npz") as arrays:
        full = trace_detector(arrays["display_filtered"], fs)
    _, matches, _, _ = frozen_score(refs, full.final_original, fs, [(0, n)], flutter)
    spans = [{"start": 0, "end": n, "id": f"{channel}:0", "status": "complete"}]
    summaries, base_summary = [], None
    for name in read(DOCS / "ablation-activation.json")["active_configs"]:
        traces = variant_traces(name, [full], full)
        if name == "global_threshold_origin":
            np.testing.assert_array_equal(traces[0].final_local, full.final_local)
            np.testing.assert_array_equal(traces[0].arrays["thresholds"], full.arrays["thresholds"])
        context = {
            "case_id": cid,
            "family": "fully_observed",
            "record": record,
            "channel": channel,
            "lead": item["lead"],
            "fs": fs,
            "samples": n,
            "variant": name,
            "data_role": "development",
        }
        outputs = evaluate(
            traces,
            refs,
            symbols,
            fs,
            flutter,
            spans,
            context=context,
            frozen_matches=matches,
            full_matches=matches,
            full_filtered=full.ecg,
            real_traces=[full],
        )
        summary = write_variant(folder, name, outputs, traces, frozen_summary=base_summary)
        if name == "baseline":
            base_summary = summary
            expected = read(RESULTS / "baseline" / f"{cid}-complete.json")["metrics"]
            assert all(summary[key] == expected[key] for key in ("tp", "fp", "fn"))
        summaries.append(summary)
    result = {"case_id": cid, "summaries": summaries, "status": "passed"}
    immutable(completion, result)
    return result


def gap_group(cases):
    record, channel, fs = cases[0]["record"], cases[0]["channel"], cases[0]["fs"]
    recording, refs, symbols, flutter = read_known_record("mitdb", record)
    raw = recording.p_signal[:, channel]
    n = len(raw)
    with np.load(RESULTS / "baseline" / f"{record}-{channel}-arrays.npz") as arrays:
        full = trace_detector(arrays["display_filtered"], fs)
        for key in ("qrs", "gradient", "squared_gradient", "energy"):
            np.testing.assert_array_equal(full.arrays[key], arrays[key])
    _, full_matches, _, _ = frozen_score(refs, full.final_original, fs, [(0, n)], flutter)
    activation = read(DOCS / "ablation-activation.json")
    names = activation["active_configs"] + activation["oracle_gap_controls"]
    results = []
    for case in cases:
        cid = case["case_id"]
        folder = RESULTS / "experiments/gaps" / cid
        completion = folder / "complete.json"
        if completion.exists():
            results.append(read(completion))
            continue
        changed, validity = perturb(
            raw,
            fs,
            case["gaps"],
            case["state"],
            case["source_state"],
            case["production_reachable"],
            str(channel),
        )
        spans = [span.model_dump() for span in eligible_spans(validity, fs)]
        real, unavailable = observed_traces(changed, fs, [(span["start"], span["end"]) for span in spans])
        frozen = read(OUTPUT / "gaps" / f"{cid}.json")
        assert [(s["start"], s["end"], s["id"]) for s in spans] == [
            (s["start"], s["end"], s["id"]) for s in frozen["spans"]
        ]
        assert {row["start"] for row in unavailable} == {
            row["start"] for row in frozen["spans"] if row["status"] != "complete"
        }
        baseline_peaks = np.concatenate([trace.final_original for trace in real])
        filtered = np.full(n, np.nan)
        for trace in real:
            filtered[trace.offset : trace.offset + len(trace.ecg)] = trace.ecg
            save_trace(RESULTS / "gap-traces" / cid / f"span-{trace.offset}", trace)
        assert array_hash(filtered) == frozen["filtered_sha256"]
        assert array_hash(baseline_peaks) == frozen["peaks_sha256"]
        available = [(trace.offset, trace.offset + len(trace.ecg)) for trace in real]
        base_metric, frozen_matches, _, _ = frozen_score(refs, baseline_peaks, fs, available, flutter)
        assert all(base_metric[key] == frozen[key] for key in ("tp", "fp", "fn"))
        _, restricted_full_matches, _, _ = frozen_score(refs, full.final_original, fs, available, flutter)
        summaries, base_summary, previous_oracle = [], None, frozen_matches
        for name in names:
            traces = variant_traces(name, real, full)
            context = {
                "case_id": cid,
                "family": case["family"],
                "record": record,
                "channel": channel,
                "lead": recording.sig_name[channel],
                "fs": fs,
                "samples": n,
                "variant": name,
                "data_role": "development",
                "production_reachable": case["production_reachable"],
                "source_state": case["source_state"],
                "processing_state": case["state"],
            }
            outputs = evaluate(
                traces,
                refs,
                symbols,
                fs,
                flutter,
                spans,
                context=context,
                gaps=case["gaps"],
                frozen_matches=frozen_matches,
                full_matches=full_matches,
                full_filtered=full.ecg,
                real_traces=real,
                full_reference_detail=name == "baseline",
            )
            summary = write_variant(
                folder,
                name,
                outputs,
                traces,
                frozen_summary=base_summary,
                control_matches=previous_oracle if name.startswith("oracle_") else None,
            )
            if name == "baseline":
                base_summary = summary
                assert all(
                    summary[key] == frozen[key]
                    for key in (
                        "excluded_references",
                        "unavailable_observed_references",
                        "unavailable_observed_samples",
                        "processable_samples",
                    )
                )
            if name.startswith("oracle_"):
                previous_oracle = outputs[3]
            summaries.append(summary)
        eligible = {
            i
            for i, sample in enumerate(refs)
            if any(a <= sample < b for a, b in available) and not any(a <= sample < b for a, b in flutter)
        }
        residual = {
            "restricted_full_record_matches": len(restricted_full_matches),
            "oracle_features_lost_vs_restricted_full": sum(
                i in restricted_full_matches and i not in previous_oracle for i in eligible
            ),
            "oracle_features_gained_vs_restricted_full": sum(
                i not in restricted_full_matches and i in previous_oracle for i in eligible
            ),
            "oracle_features_shifted_vs_restricted_full": sum(
                i in restricted_full_matches
                and i in previous_oracle
                and restricted_full_matches[i] != previous_oracle[i]
                for i in eligible
            ),
            "interpretation": "Remaining differences after full display/QRS/features are supplied: span-local thresholds, candidate competition, refinement support, endpoint and refined competition; conditional counterfactual, not a deployable result",
        }
        result = {
            "case_id": cid,
            "summaries": summaries,
            "oracle_residual": residual,
            "unavailable_spans": unavailable,
            "status": "passed",
            "frozen_default_exact": True,
        }
        immutable(completion, plain(result))
        results.append(result)
        print(f"gap {cid}: frozen exact; {len(names)} variants complete", flush=True)
    return {"record": record, "channel": channel, "cases": len(results), "status": "passed"}


def run(stage, workers):
    assert read(PHASE / "phase1-verification.json")["status"] == "passed"
    assert read(DOCS / "baseline-trace-complete.json")["exact_equal"]
    assert (DOCS / "ablation-activation.json").exists()
    start_path = DOCS / f"{stage}-ablations-start.json"
    if not start_path.exists():
        immutable(
            start_path,
            {
                "started_utc": datetime.now(UTC).isoformat(),
                "stage": stage,
                "workers": workers,
                "plan_sha256": digest(DOCS / "phase2-plan.json"),
                "activation_sha256": digest(DOCS / "ablation-activation.json"),
                "source_sha256": {
                    p.relative_to(ROOT).as_posix(): digest(p)
                    for p in (ROOT / "backend/research/priority2r").glob("*.py")
                },
                "tooling_tests": "50 passed before ablations; tests/test_priority2r_trace.py",
                "candidate_lock": False,
                "independent_validation": False,
            },
        )
    else:
        for name, checksum in read(start_path)["source_sha256"].items():
            if digest(ROOT / name) != checksum:
                raise ValueError(f"Ablation source changed since start: {name}; preserve the prior run")
    if stage == "full":
        tasks = [item for item in read(OLD_DOCS / "channel-inventory.json") if item["database"] == "mitdb"]
        worker = full_group
    else:
        groups = {}
        for case in read(OLD_DOCS / "gap-manifest.json"):
            groups.setdefault((case["record"], case["channel"]), []).append(case)
        tasks, worker = list(groups.values()), gap_group
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(worker, task) for task in tasks]
        for future in as_completed(futures):
            result = future.result()
            print(
                f"{stage} completed {result.get('case_id', (result.get('record'), result.get('channel')))}",
                flush=True,
            )
    completed = [read(path) for path in (RESULTS / "experiments" / stage).glob("*/complete.json")]
    expected = 96 if stage == "full" else 592
    assert len(completed) == expected
    csv_rows(
        DOCS / f"{stage}-ablation-metrics.csv",
        [summary for item in completed for summary in item["summaries"]],
    )
    immutable(
        DOCS / f"{stage}-ablations-complete.json",
        {
            "cases": expected,
            "status": "passed",
            "completed_utc": datetime.now(UTC).isoformat(),
            "start_manifest_sha256": digest(start_path),
            "metrics_sha256": digest(DOCS / f"{stage}-ablation-metrics.csv"),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("full", "gaps"))
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    run(args.stage, args.workers)
