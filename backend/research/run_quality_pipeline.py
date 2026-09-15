"""Atomic local-ZIP preparation, grouped training, calibration and held-out evaluation."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from app.quality.model import QualityModelArtifact
from research.evaluate_quality_model import evaluate
from research.prepare_datasets import extract_local_challenge_zip, prepare_challenge
from research.train_quality_model import train


def attach_completed_evaluation(model_path, report_path, published_report_path, feature_metadata_path=None):
    """Put held-out results into metadata only after evaluation has succeeded."""
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    model = QualityModelArtifact.model_validate_json(Path(model_path).read_text(encoding="utf-8"))
    model.metadata["test_metrics"] = report["metrics"]
    model.metadata["test_evaluation_report"] = str(Path(published_report_path).resolve())
    if feature_metadata_path:
        feature_metadata = json.loads(Path(feature_metadata_path).read_text(encoding="utf-8"))
        for key in ("dataset_source", "label_files", "label_audit"):
            model.metadata[key] = feature_metadata.get(key)
    Path(model_path).write_text(model.model_dump_json(indent=2), encoding="utf-8")
    return report


def run(
    local_zip,
    workspace,
    model_output,
    report_output,
    seed=42,
    mains=None,
    subject_map=None,
    labels_dir=None,
    workers=None,
):
    extracted, extraction = extract_local_challenge_zip(local_zip, workspace)
    model_output = Path(model_output)
    report_output = Path(report_output)
    if model_output.exists() or report_output.exists():
        raise FileExistsError("Final model/report already exists; refusing to overwrite research results.")
    scratch = Path(tempfile.mkdtemp(prefix="quality-pipeline-", dir=workspace))
    try:
        features = scratch / "challenge_features.csv"
        candidate = scratch / "quality-model.json"
        report = scratch / "quality-test.json"
        prepare_challenge(
            extracted,
            features,
            mains,
            subject_map,
            str(Path(local_zip).resolve()),
            labels_dir,
            workers,
        )
        train(features, candidate, seed)
        evaluate(features, candidate, report)
        result = attach_completed_evaluation(
            candidate, report, report_output, features.with_suffix(".metadata.json")
        )
        model_output.parent.mkdir(parents=True, exist_ok=True)
        report_output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(report, report_output)
        shutil.copy2(features, model_output.with_suffix(".features.csv"))
        shutil.copy2(
            features.with_suffix(".metadata.json"), model_output.with_suffix(".features.metadata.json")
        )
        # Publish the model last. Its presence means preparation, training,
        # calibration, held-out evaluation and companion outputs succeeded.
        shutil.copy2(candidate, model_output)
        print(
            json.dumps(
                {
                    "extraction": extraction,
                    "model": str(model_output),
                    "report": str(report_output),
                    **result,
                },
                indent=2,
            )
        )
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--mains", type=int, choices=[50, 60])
    parser.add_argument("--subject-map", type=Path)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 65))
    args = parser.parse_args()
    run(
        args.zip,
        args.workspace,
        args.model,
        args.report,
        args.seed,
        args.mains,
        args.subject_map,
        args.labels,
        args.workers,
    )
