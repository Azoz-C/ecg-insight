"""Scientific data-integrity and leakage contracts for the separate QDB research pipeline."""

import hashlib
import io
import zipfile

import numpy as np
import pandas as pd
import pytest
import wfdb

from app.quality.features import FEATURE_NAMES
from research.butqdb_model import fit_base, metrics, partition, transform
from research.prepare_butqdb import annotation_streams, complete_windows, pack_record, safe_members


def test_annotation_first_row_consensus_and_inclusive_coordinates():
    data = b"1,10000,1,1,10000,2,1,10000,3,1,10000,2\r\r\n10001,20000,0,10001,20000,0,10001,20000,0,10001,20000,0\r\r\n"
    streams = annotation_streams(data, 20000)
    assert streams[0][0] == (0, 10000, 1)
    assert streams[3] == [(0, 10000, 2), (10000, 20000, 0)]
    assert complete_windows(streams[3], 10000) == [(0, 10000, 2)]


@pytest.mark.parametrize(
    "data",
    [
        b"0,10,1,0,10,1,0,10,1,0,10,1\n",
        b"1,10,4,1,10,1,1,10,1,1,10,1\n",
        b"1,9,1,1,10,1,1,10,1,1,10,1\n",
        b"1,10,1,1,10,1,1,10,1,1,,1\n",
    ],
)
def test_annotation_rejects_invalid_labels_and_bounds(data):
    with pytest.raises(ValueError):
        annotation_streams(data, 10)


def test_excludes_boundary_windows_and_zero_but_merges_equal_classes():
    intervals = [
        (0, 5000, 1),
        (5000, 15000, 1),
        (15000, 20000, 2),
        (20000, 30000, 0),
        (30000, 40000, 3),
        (40000, 40001, 2),
    ]
    assert complete_windows(intervals, 10000) == [(0, 10000, 1), (30000, 40000, 3)]


def test_zip_paths_rejected_without_extraction():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("../escape", "bad")
    buffer.seek(0)
    with zipfile.ZipFile(buffer) as z, pytest.raises(ValueError, match="Unsafe"):
        safe_members(z)


def test_compact_ecg_retains_only_selected_samples_and_checks_checksum(tmp_path, monkeypatch):
    monkeypatch.setattr("research.prepare_butqdb.CHUNK_BYTES", 8192)
    data = np.arange(40000, dtype=np.int16).tobytes()
    p = tmp_path / "source.zip"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("100001_ECG.dat", data)
    record = {
        "recording_id": "100001",
        "windows": [(10000, 20000, 1), (30000, 40000, 3)],
        "sample_count": 40000,
        "dat_member": "100001_ECG.dat",
        "expected_dat_sha256": hashlib.sha256(data).hexdigest(),
        "header": ["100001_ECG 1 1000 40000", "100001_ECG.dat 16 1000(0)/mV 0 0 0 0 0 ECG"],
    }
    with zipfile.ZipFile(p) as z:
        base, retained = pack_record(z, record, tmp_path)
    assert retained == 40000
    assert base.with_suffix(".dat").read_bytes() == data[20000:40000] + data[60000:80000]
    assert "1 1000 20000" in base.with_suffix(".hea").read_text()
    partial = wfdb.rdrecord(str(base), sampfrom=10000, sampto=20000, physical=False)
    assert np.array_equal(partial.d_signal[:, 0], np.frombuffer(data, dtype="<i2")[30000:40000])
    bad_output = tmp_path / "bad-output"
    bad_output.mkdir()
    bad_record = {**record, "expected_dat_sha256": "0" * 64}
    with zipfile.ZipFile(p) as z, pytest.raises(ValueError, match="SHA256 mismatch"):
        pack_record(z, bad_record, bad_output)
    assert p.exists()


def example_frame():
    rows = []
    for s in range(100, 115):
        for recording in (1, 2):
            for label in (1, 2, 3):
                row = {"subject_id": str(s), "recording_id": f"{s}{recording:03d}", "quality_class": label}
                row.update({f: np.nan for f in FEATURE_NAMES})
                row[FEATURE_NAMES[0]] = float(label) if recording == 1 else np.nan
                rows.append(row)
    return pd.DataFrame(rows)


def test_same_subject_multiple_recordings_never_cross_splits():
    frame = example_frame()
    splits, audit = partition(frame)
    assert [len(frame.iloc[ix].subject_id.unique()) for ix in splits.values()] == [9, 3, 3]
    assert audit["zero_subject_leakage"]
    for subject in frame.subject_id.unique():
        assert sum(subject in set(frame.iloc[ix].subject_id) for ix in splits.values()) == 1


def test_imputation_scaling_and_missing_feature_eligibility_are_training_only():
    frame = example_frame()
    state = fit_base(frame, 0.1)
    assert state["feature_list"] == [FEATURE_NAMES[0]]
    assert state["imputation_medians"] == [2]
    before = dict(state)
    held = frame.copy()
    held[FEATURE_NAMES[0]] = 1e9
    held[FEATURE_NAMES[1]] = 999
    result = transform(held, state)
    assert result.shape == (len(held), 2)
    assert state == before


def test_dangerous_class_three_to_one_error_is_counted_and_specificity_correct():
    p = np.array([[0.9, 0.05, 0.05], [0.1, 0.8, 0.1], [0.7, 0.2, 0.1], [0.1, 0.1, 0.8]])
    m = metrics([1, 2, 3, 3], p)
    assert m["confusion_matrix_rows_true_columns_predicted"] == [[1, 0, 0], [0, 1, 0], [1, 0, 1]]
    assert m["class_3_predicted_1"] == {"count": 1, "fraction_of_class_3": 0.5}
    assert m["per_class"]["1"]["specificity"] == pytest.approx(2 / 3)
    assert m["macro_AUROC_ovr"] is not None
