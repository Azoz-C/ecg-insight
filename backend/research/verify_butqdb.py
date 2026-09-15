"""Verify completed artifacts against original labels and training-only statistics.

No fitting, hyperparameter changes, or new test-based model selection occurs.
"""

import json
import re
import zipfile
from bisect import bisect_right
from pathlib import Path

import numpy as np
import pandas as pd

from research.butqdb_model import probabilities
from research.prepare_butqdb import annotation_streams, merge_same_class, sha256_file, write_json_new


def verify():
    base = Path(__file__).resolve().parent
    reports = base / "reports"
    features = base / "models/butqdb-sqi-v2-research.features.csv"
    model_path = base / "models/butqdb-sqi-v2-research.json"
    audit_path = reports / "butqdb-label-audit.json"
    report_path = reports / "butqdb-sqi-v2-test.json"
    predictions_path = reports / "butqdb-sqi-v2-test-predictions.csv"
    meta = json.loads(features.with_suffix(".metadata.json").read_text())
    model, audit, report = (json.loads(p.read_text()) for p in (model_path, audit_path, report_path))
    assert sha256_file(features) == meta["feature_file_sha256"] == model["metadata"]["feature_file_sha256"]
    assert sha256_file(audit_path) == meta["label_audit_sha256"] == model["metadata"]["label_audit_sha256"]
    assert sha256_file(predictions_path) == report["test_predictions_sha256"]
    assert sha256_file(audit["archive"]) == audit["archive_sha256"]
    for path, expected in meta["protected_challenge_hashes"].items():
        assert sha256_file(path) == expected
    frame = pd.read_csv(features, dtype={"subject_id": str, "recording_id": str})
    assert len(frame) == meta["row_count"] == 31557
    assert frame.input_finite.all()
    assert set(frame.quality_class) == {1, 2, 3}
    assert (frame.subject_id == frame.recording_id.str[:3]).all()
    assert not frame.duplicated(["recording_id", "start_sample", "end_sample"]).any()
    verified = 0
    with zipfile.ZipFile(audit["archive"]) as archive:
        for record in audit["records"]:
            ann_name = record["dat_member"].removesuffix("_ECG.dat") + "_ANN.csv"
            intervals = merge_same_class(
                annotation_streams(archive.read(ann_name), record["sample_count"])[3]
            )
            starts = [a for a, _, _ in intervals]
            for row in frame[frame.recording_id == record["recording_id"]].itertuples():
                start, end = int(row.start_sample), int(row.end_sample)
                assert start % 10000 == 0 and end - start == 10000
                assert row.start_time == start / 1000 and row.end_time == end / 1000
                a, b, label = intervals[bisect_right(starts, start) - 1]
                assert a <= start < end <= b and row.quality_class == label != 0
                verified += 1
    assert verified == len(frame)
    parts = report["split_audit"]["partitions"]
    groups = {name: set(part["subjects"]) for name, part in parts.items()}
    assert not groups["train"] & groups["validation"]
    assert not groups["train"] & groups["test"]
    assert not groups["validation"] & groups["test"]
    assert set.union(*groups.values()) == set(frame.subject_id)
    train = frame[frame.subject_id.isin(groups["train"])]
    values = train[model["feature_list"]].to_numpy(float)
    missing = ~np.isfinite(values)
    medians = np.nanmedian(np.where(missing, np.nan, values), axis=0)
    expanded = np.column_stack([np.where(missing, medians, values), missing.astype(float)])
    scales = expanded.std(axis=0)
    scales[scales == 0] = 1
    assert np.allclose(medians, model["imputation_medians"], rtol=0, atol=1e-12)
    assert np.allclose(expanded.mean(axis=0), model["means"], rtol=0, atol=1e-12)
    assert np.allclose(scales, model["scales"], rtol=0, atol=1e-12)
    held = frame[frame.subject_id.isin(groups["test"])]
    saved = pd.read_csv(predictions_path, dtype={"subject_id": str, "recording_id": str})
    for name in ("subject_id", "recording_id", "start_sample", "end_sample", "quality_class"):
        assert held[name].tolist() == saved[name].tolist()
    replay = probabilities(held, model)
    assert np.allclose(replay, saved[[f"class_{c}_probability" for c in (1, 2, 3)]], rtol=0, atol=1e-14)
    predicted = replay.argmax(axis=1) + 1
    cm = np.zeros((3, 3), dtype=int)
    np.add.at(cm, (held.quality_class.to_numpy() - 1, predicted - 1), 1)
    assert cm.tolist() == report["test_metrics"]["confusion_matrix_rows_true_columns_predicted"]
    assert report["test_metrics"] == model["metadata"]["test_metrics"]
    log = (reports / "butqdb-backend-tests.log").read_text()
    result = re.search(r"(\d+) passed, (\d+) warnings in ([\d.]+)s", log)
    assert result is not None
    class3 = {
        name: frame[frame.subject_id.isin(subjects) & (frame.quality_class == 3)]
        .groupby("subject_id")
        .size()
        .to_dict()
        for name, subjects in groups.items()
    }
    write_json_new(
        reports / "butqdb-verification.json",
        {
            "status": "passed",
            "original_consensus_windows_independently_verified": verified,
            "zero_subject_leakage_reverified": True,
            "training_only_medians_means_scales_reverified": True,
            "exported_probabilities_and_saved_confusion_matrix_reverified": True,
            "protected_challenge_hashes_unchanged": meta["protected_challenge_hashes"],
            "test_results": {
                "passed": int(result[1]),
                "warnings": int(result[2]),
                "seconds": float(result[3]),
            },
            "class_3_windows_by_subject_and_split": class3,
            "class_3_bootstrap_interpretation": "All test class-3 examples are from subject 111. The degenerate class-3 error-rate bootstrap interval in the frozen test report is not an informative population confidence interval; resampling cannot supply independent class-3 subjects.",
            "assessment": "Class-3 recall is 13/244 (5.33%); 231/244 unusable windows are missed. This baseline is useful for failure analysis only and is not supported as a deployed ECG usability gate, including for BUT-QDB-like data.",
            "evaluation_warning": "A per-subject balanced-accuracy calculation warns when predictions contain a class absent from that subject's true labels. Global test metrics include all three classes; per-subject missing-class AUROC/AP values are null.",
            "artifact_hashes": {
                str(path): sha256_file(path) for path in (model_path, report_path, predictions_path)
            },
        },
    )
    print(
        "Verified all original labels, sample ranges, subject splits, training statistics, probabilities and protected artifacts."
    )


if __name__ == "__main__":
    verify()
