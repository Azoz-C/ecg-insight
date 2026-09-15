"""Recording-level target, missingness and selection contracts; synthetic fixtures only."""

import io
import json
import zipfile

import numpy as np
import pandas as pd
import pytest
from scipy.io import savemat

from app.quality.features import FEATURE_NAMES
from research.challenge2017_data import (
    RECORD_FEATURES,
    aggregate_windows,
    decode_record,
    read_reference,
    window_ranges,
)
from research.challenge2017_model import (
    classification_metrics,
    fit_and_select,
    fit_base,
    partition,
    select_threshold,
    transform,
)


@pytest.mark.parametrize("samples", [2714, 3000, 3001, 9000, 18000, 18286])
def test_windows_cover_every_sample_without_short_tail_or_overlap(samples):
    windows = window_ranges(samples, 300)
    assert windows[0][0] == 0 and windows[-1][1] == samples
    assert all(5 <= (end - start) / 300 <= 10 for start, end in windows)
    assert all(windows[i][1] == windows[i + 1][0] for i in range(len(windows) - 1))
    assert sum(end - start for start, end in windows) == samples


def test_aggregation_preserves_missingness_and_does_not_assign_window_targets():
    windows = [{name: None for name in FEATURE_NAMES} for _ in range(3)]
    windows[1]["spectral_sqi"], windows[2]["spectral_sqi"] = 0.2, 0.8
    aggregate = aggregate_windows(windows)
    assert aggregate["spectral_sqi_median"] == pytest.approx(0.5)
    assert aggregate["spectral_sqi_p10"] == pytest.approx(0.26)
    assert aggregate["spectral_sqi_p90"] == pytest.approx(0.74)
    assert aggregate["spectral_sqi_fraction_unavailable"] == pytest.approx(1 / 3)
    assert aggregate["powerline_ratio_mean"] is None
    assert aggregate["powerline_ratio_fraction_unavailable"] == 1
    assert set(aggregate) == set(RECORD_FEATURES)
    assert not any("original_label" in w or "noisy_target" in w for w in windows)


def test_mat_header_calibration_and_missing_sentinel():
    raw = np.array([[-32768, 101, 201, -99]], dtype=np.int16)
    mat = io.BytesIO()
    savemat(mat, {"val": raw}, format="4")
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(
            "training2017/A00001.hea", "A00001 1 300 4\nA00001.mat 16+24 1000(100)/mV 16 0 0 0 0 ECG\n"
        )
        z.writestr("training2017/A00001.mat", mat.getvalue())
    archive.seek(0)
    with zipfile.ZipFile(archive) as z:
        physical, fs, meta = decode_record(z, "A00001")
    assert fs == 300 and np.isnan(physical[0])
    assert physical[1:].tolist() == pytest.approx([0.001, 0.101, -0.199])
    assert meta["nonfinite_input_samples"] == 1
    assert "noisy_target" not in meta and "original_label" not in meta


def test_reference_duplicate_ids_rejected(tmp_path):
    path = tmp_path / "reference.csv"
    path.write_text("A00001,N\nA00001,~\n")
    with pytest.raises(ValueError, match="Duplicate"):
        read_reference(path)


def fixture_frame():
    rows = []
    for i in range(160):
        original = ("N", "A", "O", "~")[i % 4]
        row = {
            "recording_id": f"A{i:05d}",
            "waveform_sha256": f"{i:064x}",
            "original_label": original,
            "noisy_target": int(original == "~"),
        }
        row.update({name: np.nan for name in RECORD_FEATURES})
        row["spectral_sqi_median"] = float(i % 9) if i % 3 else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def test_recording_split_has_no_overlap_and_keeps_noisy_in_every_split():
    frame = fixture_frame()
    splits, audit = partition(frame)
    assert [len(indices) for indices in splits.values()] == [112, 24, 24]
    ids = [set(frame.iloc[ix].recording_id) for ix in splits.values()]
    assert not ids[0] & ids[1] and not ids[0] & ids[2] and not ids[1] & ids[2]
    assert set.union(*ids) == set(frame.recording_id)
    assert all(frame.iloc[ix].noisy_target.nunique() == 2 for ix in splits.values())
    assert audit["zero_recording_leakage"]


def test_identical_waveforms_and_wrong_noise_mapping_block_training():
    frame = fixture_frame()
    frame.loc[1, "waveform_sha256"] = frame.loc[0, "waveform_sha256"]
    with pytest.raises(ValueError, match="Identical"):
        partition(frame)
    frame = fixture_frame()
    frame.loc[3, "noisy_target"] = 0
    with pytest.raises(ValueError, match="Target"):
        partition(frame)


def test_matching_duplicate_waveforms_stay_together_in_split_and_training_cv():
    frame = fixture_frame()
    frame.loc[4, "waveform_sha256"] = frame.loc[0, "waveform_sha256"]
    splits, audit = partition(frame)
    assert audit["exact_duplicate_waveform_groups"] == [["A00000", "A00004"]]
    hashes = [set(frame.iloc[ix].waveform_sha256) for ix in splits.values()]
    assert not hashes[0] & hashes[1] and not hashes[0] & hashes[2] and not hashes[1] & hashes[2]
    # Also exercise grouped CV with a duplicate pair guaranteed to be in training.
    training = frame.iloc[:120]
    _, details = fit_and_select(training, frame.iloc[120:])
    indexed = training.set_index("recording_id")
    for fold in details["cv_folds"]:
        a = set(indexed.loc[fold["train_recordings"]].waveform_sha256)
        b = set(indexed.loc[fold["held_recordings"]].waveform_sha256)
        assert not a & b


def test_imputation_scaling_and_column_selection_never_use_held_values():
    training = fixture_frame()
    state = fit_base(training, 0.1)
    assert state["feature_list"] == ["spectral_sqi_median"]
    assert state["imputation_medians"] == [float(training.spectral_sqi_median.median())]
    held = training.copy()
    held["spectral_sqi_median"], held["powerline_ratio_median"] = 1e9, 12345
    original = json.dumps(state)
    transform(held, state)
    assert json.dumps(state) == original


def test_threshold_maximizes_recall_with_declared_specificity_floor():
    y = np.r_[np.zeros(100), np.ones(10)]
    p = np.r_[np.linspace(0.01, 0.45, 100), [0.03, 0.08, 0.1, 0.2, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]]
    threshold, _ = select_threshold(y, p)
    selected = classification_metrics(y, p, threshold)
    assert selected["specificity"] >= 0.95
    feasible_recalls = []
    for candidate in np.r_[np.unique(p), 1.0]:
        metric = classification_metrics(y, p, candidate)
        if metric["specificity"] >= 0.95:
            feasible_recalls.append(metric["noisy_recall_sensitivity"])
    assert selected["noisy_recall_sensitivity"] == max(feasible_recalls)


def test_metrics_count_missed_noisy_as_false_negatives():
    result = classification_metrics([0, 0, 1, 1], [0.1, 0.9, 0.4, 0.8], 0.5)
    assert result["confusion_matrix_rows_true_columns_predicted"] == [[1, 1], [1, 1]]
    assert result["false_negatives_noisy_missed"] == result["false_positives_not_noisy_flagged"] == 1
    assert result["noisy_precision"] == result["noisy_recall_sensitivity"] == result["specificity"] == 0.5
