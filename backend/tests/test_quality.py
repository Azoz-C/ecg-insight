"""Numerical contracts, not clinical acceptability validation."""

import numpy as np
import pandas as pd
import pytest

from app.models import Beat, ProcessingConfig, QualityConfig
from app.processing.pipeline import analyze
from app.quality.bsqi import match_beats
from app.quality.clipping import clipping_features
from app.quality.features import extract_features, recording_quality
from app.quality.flatline import flatline_features
from app.quality.spectral import spectral_features
from research.prepare_datasets import (
    discover_challenge_set_a,
    read_android_record,
    read_label_files,
    safe_extract_zip,
)
from research.train_quality_model import fit_base, partition, transform


def test_local_rrest_regression():
    """Private original stays local; portable CI skips if that upload is absent."""
    import json
    import os
    from pathlib import Path

    folder = Path(os.environ.get("RREST_REGRESSION_DIR", "data/ce875769-4b83-4acc-a835-2864565797bb"))
    original = folder / "original-upload.txt"
    if not original.exists():
        pytest.skip("Private RRest upload not present; set RREST_REGRESSION_DIR.")
    baseline = json.loads((folder / "28c58fa7-2349-438c-b303-ceba99140b6e.json").read_text(encoding="utf-8"))
    raw = np.loadtxt(original, delimiter=",")[:, 1]
    analysis, _ = analyze(raw, 500, ProcessingConfig.model_validate(baseline["processing_config"]), False)
    assert len(raw) == 104999
    assert analysis.summary.duration == pytest.approx(210, abs=0.01)
    assert analysis.summary.beats == 105
    assert analysis.summary.mean_hr == pytest.approx(30.04, abs=0.05)
    # Additive provenance fields default to unknown on original beats; compare
    # every historical field exactly, without relaxing numerical tolerances.
    assert analysis.beats == [Beat.model_validate(b) for b in baseline["beats"]]
    assert analysis.qualified.rhythm == analysis.rhythm
    for qualified, original_beat in zip(analysis.qualified.beats, analysis.beats):
        assert qualified.model_dump(
            exclude={"channel", "span_id", "measurement_status"}
        ) == original_beat.model_dump(exclude={"channel", "span_id", "measurement_status"})
    q = analysis.quality
    assert q.features["detector_agreement_sqi"].available
    assert q.features["template_correlation_median"].available
    assert q.features["flat_fraction"].value == 0
    assert q.features["longest_flat_duration_seconds"].value < 1
    assert q.motion_artifact_likelihood is None and q.extreme_amplitude_fraction is None
    assert not q.amplitude_check_available and q.score is None
    assert all(f.value is None or np.isfinite(f.value) for w in q.windows for f in w.features.values())


@pytest.mark.parametrize(
    "b,expected", [([100, 300, 500], 1), ([115, 285, 515], 1), ([116, 316, 516], 0), ([100], 1 / 3), ([], 0)]
)
def test_agreement_and_inclusive_tolerance(b, expected):
    assert match_beats([100, 300, 500], b, 100)[0] == pytest.approx(expected)


def test_matching_is_one_to_one_and_missing_is_not_zero():
    assert match_beats([100, 110], [105], 100) == (0.5, 1)
    assert match_beats([], [], 100) == (None, 0)
    features = extract_features(np.zeros(2500), 250)
    assert features["detector_agreement_sqi"].value is None
    assert not features["spectral_sqi"].available
    assert features["low_template_correlation_fraction"].value is None


def test_sustained_flatline_and_quantized_repeats():
    x = np.repeat(np.arange(1250, dtype=float), 2)
    assert flatline_features(x, 250)["flat_fraction"].value == 0
    x[500:1000] = 12
    result = flatline_features(x, 250)
    assert result["flat_fraction"].value == pytest.approx(0.2)
    assert result["longest_flat_duration_seconds"].value == 2
    assert result["flat_fraction"].components["number_of_flat_segments"] == 1


def test_rails_require_sustained_plateaus():
    x = np.sin(np.arange(2500) / 13)
    assert clipping_features(x, 250, -1, 1)["clipping_fraction"].value == 0
    x[100:200] = 1
    result = clipping_features(x, 250, -1, 1)
    assert result["clipping_fraction"].value == pytest.approx(0.04)
    assert result["longest_clipped_run"].value == 0.4
    assert result["clipping_fraction"].components["rails_known"]
    assert clipping_features(x, 250, -1, 1, 10)["clipping_fraction"].value <= 1


def test_spectral_contamination_and_nyquist():
    fs = 250
    t = np.arange(fs * 10) / fs
    x = np.sin(2 * np.pi * 10 * t)
    clean = spectral_features(x, fs, 50)
    mains = spectral_features(x + np.sin(2 * np.pi * 50 * t), fs, 50)
    drift = spectral_features(x + 2 * np.sin(2 * np.pi * 0.25 * t), fs, 50)
    assert mains["powerline_ratio"].value > clean["powerline_ratio"].value
    assert drift["baseline_wander_ratio"].value > clean["baseline_wander_ratio"].value
    assert spectral_features(x, 100, 50)["powerline_ratio"].value is None
    assert spectral_features(x, fs, None)["powerline_ratio"].value is None
    # An odd rounded Welch length must not make a valid Nyquist denominator unavailable.
    assert spectral_features(np.sin(np.arange(603) / 10), 60.25)["spectral_sqi"].available


def sharp_ecg():
    fs = 250
    t = np.arange(fs * 30) / fs
    x = 0.02 * np.sin(2 * np.pi * 0.3 * t)
    for beat in np.arange(1, 30, 2):
        x += np.exp(-(((t - beat) / 0.018) ** 2))
    return x, fs


def test_unusual_rate_unknown_scale_and_input_filter_independence():
    x, fs = sharp_ecg()
    first, arrays = analyze(x * 10000, fs, ProcessingConfig(), False)
    second, _ = analyze(x * 10000, fs, ProcessingConfig(highcut=35), False)
    assert first.quality.model_dump() == second.quality.model_dump()
    assert np.array_equal(arrays["quality_analysis_signal"], x * 10000)
    assert first.summary.mean_hr == pytest.approx(30, abs=1)
    assert first.quality.score is None
    assert first.quality.motion_artifact_likelihood is None
    assert first.quality.extreme_amplitude_fraction is None
    assert not first.quality.amplitude_check_available
    assert first.quality.features["template_correlation_median"].available
    assert first.quality.features["detector_agreement_sqi"].available
    assert first.quality.features["flat_fraction"].value == 0
    assert all(f.value is None or np.isfinite(f.value) for f in first.quality.features.values())


def test_window_localization_missing_and_short_tail():
    x, fs = sharp_ecg()
    x[fs * 10 : fs * 20] = 0
    q = recording_quality(x, fs)
    assert [w.features["flat_fraction"].value for w in q.windows] == [0, 1, 0]
    assert all(w.quality_probability is None for w in q.windows)
    x[0] = np.nan
    assert all(not f.available for f in extract_features(x[: fs * 10], fs).values())
    q = recording_quality(x[: fs * 11], fs, config=QualityConfig(window_seconds=5))
    assert [w.samples for w in q.windows] == [1250, 1250, 250]
    assert not q.windows[-1].features["spectral_sqi"].available


def test_offline_groups_and_training_only_statistics():
    frame = pd.DataFrame(
        [
            {"record_id": str(i), "group_id": str(i // 2), "label": (i // 2) % 2, "lead": lead}
            for i in range(100)
            for lead in range(3)
        ]
    )
    split = partition(frame)
    groups = [set(frame.iloc[v].group_id) for v in split.values()]
    assert not groups[0] & groups[1] and not groups[0] & groups[2] and not groups[1] & groups[2]
    x = np.array([[1.0], [2.0], [3.0], [np.nan], [4.0], [5.0]])
    _, medians, means, scales = fit_base(x, [0, 0, 0, 1, 1, 1], 1)
    assert medians[0] == 3
    before = means.copy()
    transform(np.array([[1e9]]), medians, means, scales)
    assert np.array_equal(means, before)


def test_local_zip_extraction_rejects_traversal(tmp_path):
    import zipfile

    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("../escape.txt", "no")
    with pytest.raises(ValueError, match="traversing"):
        safe_extract_zip(archive, tmp_path / "out")
    assert not (tmp_path / "escape.txt").exists()


def test_local_zip_extraction_strips_shared_wrapper(tmp_path):
    import zipfile

    archive = tmp_path / "wrapped.zip"
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("very-long-wrapper/set-a/value.txt", "ok")
    details = safe_extract_zip(archive, tmp_path / "out")
    assert (tmp_path / "out/set-a/value.txt").read_text() == "ok"
    assert details["stripped_shared_root"] == "very-long-wrapper"


def test_challenge_structure_discovery_requires_labels_and_matching_records(tmp_path):
    folder = tmp_path / "nested" / "set-a"
    folder.mkdir(parents=True)
    (folder / "RECORDS-acceptable").write_text("a0001\n", encoding="utf-8")
    (folder / "RECORDS-unacceptable").write_text("a0002\n", encoding="utf-8")
    for rid in ("a0001", "a0002"):
        (folder / f"{rid}.hea").touch()
        (folder / f"{rid}.dat").touch()
    found, inventory = discover_challenge_set_a(tmp_path)
    assert found["folder"] == folder
    assert found["acceptable"] == ["a0001"]
    assert found["unacceptable"] == ["a0002"]
    assert inventory == {}


def test_external_label_mapping_and_android_short_array(tmp_path):
    import struct

    labels = tmp_path / "labels"
    labels.mkdir()
    (labels / "RECORDS-acceptable.txt").write_text("1000001\n", encoding="utf-8")
    (labels / "RECORDS-unacceptable.txt").write_text("1000002\n", encoding="utf-8")
    data = tmp_path / "Android_set-a_p0"
    (data / "raw").mkdir(parents=True)
    (data / "xml").mkdir()
    xml = "<ecg_challenge><samplingfrequency>500</samplingfrequency><numberofleads>2</numberofleads><leadlabels>I,II</leadlabels></ecg_challenge>"
    values = np.arange(20, dtype=">i2")
    java_header = b"\xac\xed\x00\x05ur\x00\x02[S\xef\x83.\x06\xe5]\xb0\xfa\x02\x00\x00xp" + struct.pack(
        ">I", len(values)
    )
    for rid in ("1000001", "1000002", "1000003"):
        (data / "raw" / f"ecg{rid}.raw").write_bytes(java_header + values.tobytes())
        (data / "xml" / f"ecg{rid}.xml").write_text(xml, encoding="utf-8")
    found, inventory = discover_challenge_set_a(tmp_path, labels)
    assert found["format"] == "android_java_short_array"
    assert inventory["label_audit"]["matching_ids"] == 2
    assert inventory["label_audit"]["unlabeled_dataset_recordings"] == ["1000003"]
    decoded, fs, leads = read_android_record(
        found["records"]["1000001"]["raw"], found["records"]["1000001"]["xml"]
    )
    assert decoded.shape == (10, 2) and fs == 500 and leads == ["I", "II"]
    parsed, paths = read_label_files(labels)
    assert parsed == {"acceptable": ["1000001"], "unacceptable": ["1000002"]}
    assert paths["acceptable"].endswith("RECORDS-acceptable.txt")
