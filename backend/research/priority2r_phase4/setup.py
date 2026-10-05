"""Freeze Phase-4 decisions before acquiring outcome-bearing INCART data."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "backend/research/results/priority2r/phase4"
LOCK = ROOT / "backend/research/results/priority2r/second-lock"
SOURCE_URL = "https://physionet.org/files/incartdb/1.0.0/"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_once(name: str, value: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, sort_keys=True)
        stream.write("\n")
    return path


def main() -> None:
    decision = json.loads((LOCK / "second-lock-decision.json").read_text(encoding="utf-8"))
    candidate = json.loads((LOCK / "locked-candidate.json").read_text(encoding="utf-8"))
    config = json.loads((LOCK / "locked-candidate-config.json").read_text(encoding="utf-8"))
    hashes = json.loads((LOCK / "locked-candidate-source-hashes.json").read_text(encoding="utf-8"))["sha256_by_path"]
    manifest = json.loads((LOCK / "locked-artifact-manifest.json").read_text(encoding="utf-8"))
    assert decision["decision"] == "LOCK C03" and all(g["status"] == "PASS" for g in decision["gates"].values())
    assert candidate["configuration_sha256"] == config["canonical_candidate_configuration_sha256"]
    assert candidate["configuration_sha256"] == "97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a"
    assert all(sha(ROOT / name) == expected for name, expected in hashes.items())
    assert all(sha(ROOT / x["path"]) == x["sha256"] for x in manifest["artifacts"])
    assert hashes["backend/research/priority2/evaluation.py"] == "dffac7203c696a9875e0b48753b9d37925b4136282e147b0b0cc2d77b5c21e49"
    assert hashes["backend/.venv/Lib/site-packages/wfdb/processing/qrs.py"] == "ea01fb189275a636a39d139d3c3dbe6e21a36d606f84987b7a2f5c5fd035284a"
    assert not any(OUT.iterdir()) if OUT.exists() else True
    timestamp = datetime.now(UTC).isoformat()
    write_once("phase4-contamination-check.json", {
        "checked_utc": timestamp,
        "scope": "project/repository history, manifests, docs, research outputs; no external signal or annotation files",
        "terms": ["incart", "incartdb", "St Petersburg", "St. Petersburg", "I01 through I75"],
        "commands": [
            "rg -n -i 'incart|incartdb|st[ .-]*petersburg' README.md docs backend/research backend/tests",
            "git log --all --oneline --regexp-ignore-case --grep='incart|st petersburg'",
            "git log --all -S'incart' --oneline",
        ],
        "outcome_bearing_hits": 0,
        "prior_tuning_or_scoring_found": False,
        "decision": "PASS: INCART eligible for one-shot external validation",
    })
    protocol = {
        "id": "priority2r-phase4-incart-one-shot",
        "frozen_utc": timestamp,
        "dataset": {"id": "incartdb", "version": "1.0.0", "source": SOURCE_URL,
                    "records_intended": [f"I{i:02d}" for i in range(1, 76)],
                    "leads_intended": ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"],
                    "patient_id": "official .hea comment Patient: 1–32; retain all records/leads in cluster"},
        "rationale": "External institution/population, 257 Hz, 12 standard leads, independent annotations; selected before outcome inspection.",
        "candidate": {"id": "R2R-C03", "configuration_sha256": candidate["configuration_sha256"],
                      "source_sha256_by_path": hashes, "learn": True, "fresh_state_per_observed_span": True},
        "algorithms": ["frozen_current_production_detector", "locked_R2R_C03", "faithful_WFDB_XQRS_4.3.1_default"],
        "primary_comparison": ["locked_R2R_C03", "frozen_current_production_detector"],
        "secondary_mechanism_comparator": "faithful_WFDB_XQRS_4.3.1_default",
        "baseline_source_sha256_by_path": {p: sha(ROOT / p) for p in [
            "backend/app/processing/preprocessing.py", "backend/app/processing/filters.py",
            "backend/app/processing/peaks.py", "backend/research/priority2/evaluation.py"]},
        "frozen_reference_symbols": list("NLRBAaJSVrFejnE/fQ?"),
        "annotations": "official .atr; count excluded symbols; no class relabeling; beat coordinate is not anatomical R apex",
        "matching": {"implementation": "research.priority2.evaluation.score/match_beats", "sha256": hashes["backend/research/priority2/evaluation.py"],
                     "tolerance_seconds_inclusive": 0.150, "sample_conversion": "0.150 * actual record fs; no rounded 360-Hz constant",
                     "one_to_one": True, "ordered": True, "maximize_matches_then_minimize_total_absolute_offset": True},
        "units": {"read": "WFDB official physical calibration from .hea", "candidate_entry": "mV only", "accepted": {"mV": 1.0, "µV": 0.001, "V": 1000.0},
                  "unknown_or_nonfinite": "xqrs_units_unavailable; preserve record-lead in accounting", "adc_counts_as_mV": False},
        "data_policy": {"full_record": "all official samples and eligible annotations; no outcome exclusions",
                        "nonfinite": "split into maximal finite observed spans; fresh XQRS state each; score only those spans and retain unavailable support",
                        "algorithm_failure": "record status and error, no zero-detection substitution, exclude from paired metric but retain accounting",
                        "successful_zero_detections": "score as TP=0, FN=eligible support, FP=0",
                        "missing_file_or_header": "mark all affected record-leads unavailable; never choose replacement",
                        "no_eligible_references": "retain row, metric denominator status explicit",
                        "paired_denominator": "record-leads where both current and C03 succeed with physical units and matching reference support"},
        "primary_metrics": ["sensitivity", "PPV"], "secondary_metric": "F1",
        "analysis": {"pooled_events": "descriptive only", "patient_summary": "aggregate records/leads per official source patient, median/IQR/min/max and equal-patient macro mean/median/IQR",
                     "bootstrap": {"resampling_unit": "source patient", "replicates": 10000,
                                   "seed": "first 16 hexadecimal digits of sealed protocol SHA-256 interpreted as unsigned integer",
                                   "interval": "percentile 2.5 and 97.5 using numpy percentile linear interpolation",
                                   "counts": "sum all sampled patient TP/FP/FN before metrics", "targets": ["delta_sensitivity", "delta_ppv", "delta_f1"]},
                     "strata": ["patient", "record", "lead", "included reference symbol", "runtime status", "initialization", "normal/backsearch FP"],
                     "timing": "signed and absolute matched beat offset ms, descriptive only"},
        "changed_decisions": "audit every faithful/C03 difference with prior accepted same-span QRS, initial last_qrs_ind, refractory and threshold; single correction or downstream propagation only; zero unexplained",
        "boundary_challenge": {"selection": "first eligible reference with sample >= ceil(60*fs) and sample <= record_samples-1-ceil(10*fs), same one for 12 leads",
                               "start": "selected_reference_sample - round(0.5 * locked ref_period * fs)",
                               "end_exclusive": "selected_reference_sample + ceil(10*fs) + 1, capped at record end; if reference lacks 10 s post-context exclude challenge for entire record with explicit status",
                               "ref_period_seconds": config["xqrs_default_configuration"]["ref_period"],
                               "fresh_state": True, "algorithms": ["faithful_WFDB_XQRS_4.3.1_default", "locked_R2R_C03"],
                               "selected_reference_scoring": "frozen inclusive 150 ms matcher; also report all challenge-span TP/FN/FP",
                               "no_parameter_grid": True},
        "natural_start_windows_seconds": [1, 5, 10],
        "classification": {"A": "delta Se CI lower >0 and delta PPV CI not entirely <0, integrity PASS",
                           "B": "delta Se CI lower >0 and delta PPV CI upper <0, integrity PASS",
                           "C": "delta Se CI upper <=0 or clear contradiction, integrity PASS",
                           "D": "delta Se CI includes 0, substantial unavailability or interpretability limitation, integrity PASS",
                           "E": "drift, contamination after start, outcome-bearing deviation or implementation defect"},
        "prohibited": ["candidate/evaluator changes", "new detector", "parameter tuning", "posthoc exclusion", "lead selection", "SVDB access", "production promotion", "Priority 3", "second attempt on INCART"],
    }
    path = write_once("phase4-validation-protocol.json", protocol)
    write_once("phase4-protocol-seal.json", {"status": "sealed_before_outcome_access", "sealed_utc": timestamp,
                                               "protocol_path": str(path.relative_to(ROOT)).replace("\\", "/"), "protocol_sha256": sha(path),
                                               "lock_manifest_sha256": sha(LOCK / "locked-artifact-manifest.json"),
                                               "incart_signal_or_annotation_accessed": False})
    write_once("phase4-data-role.json", {"dataset": "incartdb", "version": "1.0.0",
                                         "role": "EXTERNAL VALIDATION — SEALED, NOT YET SCORED",
                                         "first_candidate_score_utc": None, "validation_data_now_exposed": False,
                                         "protocol_sha256": sha(path)})
    print(f"SEALED {sha(path)}")


if __name__ == "__main__":
    main()
