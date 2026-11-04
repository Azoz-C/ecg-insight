import json
from types import SimpleNamespace

import numpy as np
import pytest

from research.priority6b import ludb_reference as ref


def raw(points):
    return [
        {
            "source_index": i,
            "sample": sample,
            "symbol": symbol,
            "subtype": 0,
            "chan": 0,
            "num": 0,
            "aux_note": "",
        }
        for i, (sample, symbol) in enumerate(points)
    ]


def test_wave_groups_preserve_original_markers_and_sources():
    stream = raw(
        [(0, "("), (2, "p"), (4, ")"), (10, "("), (12, "N"), (14, ")"), (20, "("), (22, "t"), (24, ")")]
    )
    parsed = ref.parse_waves(stream, 25)
    assert [w["kind"] for w in parsed["waves"]] == ["p", "qrs", "t"]
    assert parsed["waves"][2]["offset"] == 24
    assert parsed["waves"][1]["source_indices"] == [3, 4, 5]
    assert parsed["raw"] == stream and parsed["rejected"] == []


@pytest.mark.parametrize(
    "points,reason",
    [
        ([(1, "("), (2, "N")], "unterminated_or_nested_group"),
        ([(1, "("), (2, "x"), (3, ")")], "unsupported_group_structure_or_peak"),
        ([(1, "("), (2, "N"), (11, ")")], "sample_out_of_bounds"),
        ([(3, "("), (2, "N"), (4, ")")], "invalid_wave_order"),
        ([(1, "("), (2, "N"), (3, ")"), (3, "(")], "duplicate_sample_conflict"),
        ([(1, "N")], "orphan_or_unsupported_symbol"),
    ],
)
def test_rejected_wave_markers_have_reasons_and_are_never_silently_discarded(points, reason):
    parsed = ref.parse_waves(raw(points), 10)
    assert not parsed["waves"]
    assert reason in [x["reason"] for x in parsed["rejected"]]
    assert sum(len(x["annotations"]) for x in parsed["rejected"]) == len(points)


def test_nested_and_overlapping_groups_are_quarantined():
    nested = ref.parse_waves(raw([(1, "("), (2, "("), (3, "N"), (4, ")")]), 20)
    assert nested["rejected"][0]["reason"] == "unterminated_or_nested_group"
    overlap = ref.parse_waves(raw([(1, "("), (3, "N"), (8, ")"), (5, "("), (6, "t"), (9, ")")]), 20)
    assert not overlap["waves"]
    assert all(x["reason"] == "overlapping_or_unsorted_waves" for x in overlap["rejected"])


def test_raw_metadata_and_inconsistent_fields():
    a = SimpleNamespace(sample=[4], symbol=["p"], subtype=[1], chan=[2], num=[3], aux_note=["audit"])
    assert ref.raw_annotations(a)[0] == {
        "source_index": 0,
        "sample": 4,
        "symbol": "p",
        "subtype": 1,
        "chan": 2,
        "num": 3,
        "aux_note": "audit",
    }
    a.chan = []
    with pytest.raises(ValueError, match="field_lengths"):
        ref.raw_annotations(a)


def test_source_index_time_and_crop():
    assert ref.source_sample(0, 0, 5000) == 0
    assert ref.source_sample(99, 4900, 5000) == 4999
    assert ref.sample_time(4999, 500, 5000) == 9.998
    assert round(ref.sample_time(12, 500, 5000) * 500) == 12
    with pytest.raises(ValueError):
        ref.source_sample(100, 4900, 5000)
    with pytest.raises(ValueError):
        ref.source_sample(-1, 10, 5000)


def test_intervals_are_null_for_missing_bad_order_and_invalid_span():
    observed = [True] * 30
    assert ref.reference_interval(2, 12, observed, 500)["value_ms"] == 20
    assert ref.reference_interval(None, 12, observed, 500)["value_ms"] is None
    assert ref.reference_interval(12, 2, observed, 500)["value_ms"] is None
    observed[6] = False
    assert ref.reference_interval(2, 12, observed, 500)["reason"] == "invalid_or_excluded_support"
    assert ref.reference_interval(2, 30, observed, 500)["value_ms"] is None
    with pytest.raises(ValueError, match="boolean_observed_mask"):
        ref.reference_interval(0, 2, [1.0, float("nan"), 1.0], 500)


def test_reference_beats_do_not_infer_same_cycle_p_or_t():
    waves = [
        {"kind": "p", "onset": 2, "peak": 3, "offset": 4},
        {"kind": "qrs", "onset": 10, "peak": 12, "offset": 15},
        {"kind": "t", "onset": 20, "peak": 21, "offset": 23},
    ]
    beat = ref.reference_beats(waves, [True] * 30, 500)[0]
    assert beat["qrs_duration_ms"] == 10
    assert beat["p"] is None and beat["t"] is None
    assert beat["p_reason"] == "same_beat_association_unverified"
    metrics = ref.reference_measurements(beat, [True] * 30, 500)
    assert metrics["qrs_duration_ms"]["value_ms"] == 10
    assert all(metrics[x]["value_ms"] is None for x in ("pr_ms", "qt_ms", "p_duration_ms"))
    assert ref.reference_beats(waves, [True] * 30, float("nan"))[0]["qrs_duration_ms"] is None


def test_one_to_one_matching_is_inclusive_and_leaves_competition_unmatched():
    result = ref.match_qrs_to_r([(10, 20), (30, 40), (35, 45), (60, 70)], [10, 35, 65, 66, 99])
    assert result["pairs"] == [(0, 0)]
    assert result["unmatched_reference"] == [1, 2, 3]
    assert result["unmatched_detection"] == [1, 2, 3, 4]
    assert result["ambiguous_reference"] == [1, 2, 3]
    assert result["ambiguous_detection"] == [1, 2, 3]
    assert ref.match_qrs_to_r([(10, 20)], [20])["pairs"] == [(0, 0)]


def test_development_allowlist_is_checked_before_read(monkeypatch, tmp_path):
    (tmp_path / "development").mkdir()
    (tmp_path / "development" / "manifest.json").write_text(json.dumps({"record_ids": ["1"]}))
    monkeypatch.setattr(ref.wfdb, "rdheader", lambda _: pytest.fail("must not read"))
    with pytest.raises(PermissionError):
        ref.load_development_record(tmp_path, "2", "i")
    with pytest.raises(PermissionError):
        ref.load_development_record(tmp_path, "../2", "i")


def test_reordered_lead_units_and_invalid_input_are_preserved(monkeypatch, tmp_path):
    (tmp_path / "development").mkdir()
    (tmp_path / "development" / "manifest.json").write_text(json.dumps({"record_ids": ["1"]}))
    header = SimpleNamespace(
        sig_name=["II", "I"], units=["mV", "uV"], adc_gain=[200, 1000], baseline=[0, -10], fs=500, sig_len=3
    )
    annotation = SimpleNamespace(
        sample=[0, 1, 2],
        symbol=["(", "N", ")"],
        subtype=[0] * 3,
        chan=[0] * 3,
        num=[0] * 3,
        aux_note=[""] * 3,
    )
    monkeypatch.setattr(ref.wfdb, "rdheader", lambda _: header)

    def read_signal(_, channels, physical):
        assert channels == [1] and physical is True
        return SimpleNamespace(p_signal=np.array([[1000.0], [float("nan")], [-1000.0]]))

    monkeypatch.setattr(ref.wfdb, "rdrecord", read_signal)
    monkeypatch.setattr(ref.wfdb, "rdann", lambda _, lead: annotation)
    result = ref.load_development_record(tmp_path, "1", "i")
    assert result["header_lead_index"] == 1
    assert result["signal_mv"][0] == 1 and result["signal_mv"][2] == -1
    assert result["validity"].intervals[1].state == "invalid"
    assert result["baseline"] == -10 and result["gain"] == 1000
