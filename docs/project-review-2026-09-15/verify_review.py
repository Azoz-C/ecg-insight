"""Reproduce review evidence without fitting models or reading ECG datasets.

Run from backend: .venv/Scripts/python.exe ../docs/project-review-2026-09-15/verify_review.py
Reads saved research predictions, hashes frozen models, and uses synthetic signals.
Writes only review-evidence.json next to this script. Historical results stay intact.
"""

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from app.models import ProcessingConfig  # noqa: E402
from app.processing.pipeline import analyze  # noqa: E402
from app.quality.features import extract_features  # noqa: E402
from app.quality.morphology import morphology_features  # noqa: E402
from research.stage7a_model import stage0  # noqa: E402


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def confusion(truth, predicted):
    truth, predicted = np.asarray(truth, bool), np.asarray(predicted, bool)
    return {
        "TP": int((truth & predicted).sum()),
        "FN": int((truth & ~predicted).sum()),
        "FP": int((~truth & predicted).sum()),
        "TN": int((~truth & ~predicted).sum()),
    }


def main():
    internal = read("backend/research/results/step7a3a-stagea-feature-redesign.json")
    external = read("backend/research/results/step7a2d-ltstdb-external-evaluation.json")
    frame = pd.DataFrame(internal["oof_rows"], columns=internal["oof_columns"])
    internal_counts = {}
    for model in ("A", "B"):
        assert frame[f"status_{model}"].eq("available").all()
        counts = confusion(frame.quality_class.eq(3), frame[f"p_{model}"].ge(0.5))
        for key, value in counts.items():
            assert value == internal["pooled"][model][key]
        internal_counts[model] = counts
    external_frame = pd.DataFrame(external["windows"])
    assert external_frame.stage_a_status.eq("available").all()
    external_counts = confusion(external_frame.truth_proxy, external_frame.predicted_unreliable)
    for key, value in external_counts.items():
        assert value == external["pooled"][key]

    model_dir = ROOT / "backend/research/models"
    expected = external["frozen_model_hashes_after"]
    before_hashes = {name: digest(model_dir / name) for name in expected}
    assert before_hashes == expected

    fs = 250
    flat = np.zeros(10 * fs)
    analysis, _ = analyze(flat, fs, ProcessingConfig(), calibrated=False)
    window = analysis.quality.qdb_windows[0]
    flat_probe = {
        "scope": "Full processing analyze() path on a synthetic zero signal; no HTTP/browser request",
        "sampling_rate": fs,
        "samples": len(flat),
        "detected_beats": analysis.summary.beats,
        "research_stage0": stage0(flat, fs),
        "current_qdb_class": window.qdb_quality_class,
        "current_qdb_probabilities": window.qdb_class_probabilities,
        "current_review_status": window.combined_review_status,
        "current_severe_noise_flag": window.challenge2017_noise_flag,
    }
    assert flat_probe["research_stage0"]["stage0_status"] == "signal_invalid"
    assert window.qdb_quality_class == 1
    assert window.combined_review_status == "no_additional_warning"

    times = np.arange(10 * fs) / fs
    sine = np.sin(2 * np.pi * times)
    ordinary = extract_features(sine, fs)
    supplied_candidates = (np.arange(0.25, 10, 1) * fs).astype(int)
    template = morphology_features(sine, fs, supplied_candidates)["template_correlation_mean"]
    assert template.value > 0.99
    template_probe = {
        "signal": "Synthetic 1 Hz sinusoid, not an ECG",
        "automatic_detector_agreement": ordinary["detector_agreement_sqi"].value,
        "automatic_template_mean": ordinary["template_correlation_mean"].value,
        "supplied_periodic_candidate_template_mean": template.value,
        "supplied_candidate_template_details": template.components,
        "interpretation": (
            "Conditional template similarity can be high for periodic non-ECG. "
            "The automatic detectors found no beats in this example. This is not "
            "an observed end-to-end periodic-artifact classification failure."
        ),
    }

    historical = read("backend/research/reports/step3-qdb-preservation-before.json")
    changed_app_files = [
        name for name, value in historical.items()
        if name.startswith("backend/app/") and (ROOT / name).is_file()
        and digest(ROOT / name) != value
    ]
    after_hashes = {name: digest(model_dir / name) for name in expected}
    assert after_hashes == before_hashes
    evidence = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Review: cached-count reconciliation, synthetic probes, and frozen-model integrity",
        "new_fits": 0,
        "new_patient_waveforms_read": 0,
        "new_patient_predictions": 0,
        "internal_counts_reconciled": internal_counts,
        "internal_subject_macro_from_saved_results": internal["macro"],
        "external_proxy_counts_reconciled": external_counts,
        "flat_probe": flat_probe,
        "conditional_template_probe": template_probe,
        "current_app_files_differing_from_historical_step3_snapshot": changed_app_files,
        "four_frozen_models_match_prior_manifest_and_unchanged": True,
        "model_sha256": after_hashes,
        "note": "Fresh pytest/typecheck execution outcomes are recorded separately in the review report.",
    }
    destination = Path(__file__).with_name("review-evidence.json")
    destination.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"written": str(destination), "flat_probe": flat_probe, "counts_reconciled": True}, indent=2))


if __name__ == "__main__":
    main()
