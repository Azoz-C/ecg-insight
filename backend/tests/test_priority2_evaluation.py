from itertools import combinations
from types import SimpleNamespace

import numpy as np
import pytest

from app.models import ProcessingConfig
from app.processing.pipeline import analyze
from research.priority2.evaluation import (
    BEAT_SYMBOLS,
    boundary_distance,
    flutter_intervals,
    full_analysis_adapter,
    gap_bounds,
    inside,
    match_beats,
    metrics,
    noise_schedule,
    nstdb_identity,
    perturb,
    qualified,
    references,
    robust_scale,
    score,
)
from research.priority2.prepare import freeze_json, gap_design
from research.priority2.verify import import_order_only


@pytest.mark.parametrize(
    "ref,det,expected,extras",
    [
        ([100], [100], {0: 0}, []),
        ([100], [153], {0: 53}, []),
        ([100], [154], {0: 54}, []),
        ([100], [155], {}, [0]),
        ([100], [46], {0: -54}, []),
        ([100], [45], {}, [0]),
        ([100], [99, 101], {0: -1}, [1]),
        ([100], [100, 100], {0: 0}, [1]),
        ([100, 102], [101], {0: 1}, []),
        ([100, 104], [103], {1: -1}, []),
        ([100, 180], [150, 181], {0: 50, 1: 1}, []),
        ([100], [], {}, []),
        ([], [100], {}, [0]),
        ([], [], {}, []),
        ([0, 999], [0, 999], {0: 0, 1: 0}, []),
    ],
)
def test_matching(ref, det, expected, extras):
    assert match_beats(ref, det, 360) == (expected, extras)


def test_ordered_maximum_cardinality_and_nearest_cost():
    # Locally taking the nearest first would steal the only match for ref180.
    offsets, extras = match_beats([100, 180], [50, 130], 360)
    assert offsets == {0: -50, 1: -50} and not extras
    with pytest.raises(ValueError):
        match_beats([2, 1], [1], 360)


def test_symbols_and_flutter_accounting():
    assert BEAT_SYMBOLS == {
        "N",
        "L",
        "R",
        "B",
        "A",
        "a",
        "J",
        "S",
        "V",
        "r",
        "F",
        "e",
        "j",
        "n",
        "E",
        "/",
        "f",
        "Q",
        "?",
    }
    annotation = SimpleNamespace(
        sample=np.arange(29) * 100,
        symbol=list("NLRBAaJSVrFejnE/fQ?") + ["+", "p", "t", "~", "|", "[", "!", "]", "x", "+"],
    )
    refs, symbols, vf = references(annotation, 2900)
    assert len(refs) == 19 and len(symbols) == 19
    assert vf == [(2400, 2601)]
    assert inside(np.array([2399, 2400, 2600, 2601]), vf).tolist() == [False, True, True, False]
    with pytest.raises(ValueError):
        flutter_intervals([1], ["!"], 10)
    assert flutter_intervals([1], ["["], 10) == [(1, 10)]


def test_null_denominators_and_timing():
    result = metrics(0, 0, 0)
    assert result["f1"] is None and result["ppv_unavailable_reason"] == "zero_denominator"
    assert metrics(0, 1, 0)["sensitivity"] is None
    assert metrics(0, 0, 1)["ppv"] is None
    assert metrics(2, 0, 0)["timing_unavailable_reason"] == "timing_offsets_not_supplied"
    result = metrics(2, 1, 2, [-3, 6], 300)
    assert result["sensitivity"] == 0.5
    assert result["signed_offset_ms_p50"] == 5
    assert result["absolute_offset_ms_p50"] == 15


def test_scoring_does_not_bridge_gap_or_flutter():
    result, matches, fp, eligible = score(
        [95, 101, 105, 200], [99, 106, 201], 360, [(0, 100), (104, 300)], [(190, 210)]
    )
    assert eligible == {0, 2} and matches == {0: 4, 2: 1} and fp == []
    assert result["tp"] == 2 and result["fn"] == 0
    # Ref on one side cannot match a detection across the exclusion.
    result, _, fp, _ = score([99], [102], 360, [(0, 100), (102, 200)])
    assert (result["tp"], result["fp"], result["fn"]) == (0, 1, 1)


@pytest.mark.parametrize(
    "side,expected", [("before", (82, 91)), ("after", (110, 119)), ("inside", (96, 105))]
)
def test_gap_placement(side, expected):
    assert gap_bounds(100, 9, 9, side) == expected


def test_gap_coordinates_source_and_no_outside_mutation():
    raw = np.sin(np.arange(5000) / 20)
    original = raw.copy()
    changed, validity = perturb(raw, 360, [(1000, 1036)], source="missing")
    np.testing.assert_array_equal(raw, original)
    np.testing.assert_array_equal(changed[:1000], raw[:1000])
    np.testing.assert_array_equal(changed[1036:], raw[1036:])
    assert len(changed) == len(raw) and np.isnan(changed[1000:1036]).all()
    assert validity.intervals[1].state == "interpolated"
    assert validity.intervals[1].source_state == "missing"
    assert boundary_distance([999, 1036, 998, 1037], [(1000, 1036)]).tolist() == [0, 0, 1, 1]
    with pytest.raises(ValueError, match="100 ms"):
        perturb(raw, 360, [(1000, 1037)])
    with pytest.raises(ValueError, match="2%"):
        perturb(raw, 360, [(1000, 1200)])


@pytest.mark.parametrize(
    "length,available", [(1, False), (9, False), (15, False), (27, False), (28, True), (90, True)]
)
def test_short_span_unavailability_is_not_false_negative(length, available):
    raw = np.sin(np.arange(5000) / 20)
    start = 2400
    changed, validity = perturb(raw, 360, [(start - 36, start), (start + length, start + length + 36)])
    q, values = qualified(changed, 360, validity)
    island = q.spans[1]
    assert (island.status == "complete") == available
    assert island.start == start and island.end == start + length
    assert np.isfinite(values[start : start + length]).all() == available
    spans = [(s.start, s.end) for s in q.spans if s.status == "complete"]
    result, _, _, eligible = score([start + length // 2], [], 360, spans)
    assert result["fn"] == int(available)
    assert bool(eligible) == available
    assert q.coverage.analysis_eligible_samples == len(raw) - 72
    for b in q.beats:
        span = next(s for s in q.spans if s.id == b.span_id)
        assert span.start <= b.sample < span.end and b.timestamp == b.sample / 360


def test_effective_state_equivalence():
    raw = np.sin(np.arange(5000) / 20)
    outputs = []
    for state, source, reachable in [
        ("interpolated", "invalid", True),
        ("interpolated", "missing", True),
        ("missing", "missing", False),
        ("invalid", "invalid", False),
    ]:
        changed, validity = perturb(raw, 360, [(2500, 2536)], state, source, reachable)
        q, values = qualified(changed, 360, validity)
        outputs.append((values, [b.sample for b in q.beats]))
    for values, peaks in outputs[1:]:
        np.testing.assert_array_equal(values, outputs[0][0])
        assert peaks == outputs[0][1]


@pytest.mark.parametrize(
    "name,parent,snr", [("118e24", "118", 24), ("119e06", "119", 6), ("119e_6", "119", -6)]
)
def test_nstdb_lineage_schedule(name, parent, snr):
    assert nstdb_identity(name) == (parent, snr)
    schedule = noise_schedule(650000, 360)
    assert schedule[0] == {"start": 0, "end": 108000, "condition": "initial_clean"}
    assert schedule[1] == {"start": 108000, "end": 151200, "condition": "noisy"}
    assert schedule[2]["condition"] == "interleaved_clean"
    assert schedule[-1]["end"] == 650000
    assert sum(i["end"] - i["start"] for i in schedule) == 650000
    with pytest.raises(ValueError):
        nstdb_identity("em")


def test_manifest_reproducibility_and_seal(monkeypatch, tmp_path):
    ann = SimpleNamespace(sample=np.arange(2000, 12000, 300), symbol=["N"] * 34)
    monkeypatch.setattr("research.priority2.prepare.wfdb.rdann", lambda *a: ann)
    inventory = [
        {"database": "mitdb", "record": str(100 + i), "channel": c, "fs": 360, "samples": 14000}
        for i in range(8)
        for c in (0, 1)
    ]
    one, selected = gap_design(inventory)
    two, _ = gap_design(inventory)
    assert one == two and len(selected) == 8
    assert all(m["parent_record"] == m["record"] for m in one)
    assert {m["gap_samples"] for m in one if m["family"] == "length_sweep"} == {1, 9, 18, 180, 720}
    target = tmp_path / "frozen.json"
    freeze_json(target, one)
    freeze_json(target, two)
    with pytest.raises(ValueError):
        freeze_json(target, [])
    assert robust_scale(np.zeros(10)) is None


def test_adapter_exactly_matches_actual_pipeline():
    fs = 360
    x = np.arange(fs * 10) / fs
    raw = 0.03 * np.sin(2 * np.pi * x)
    for t in np.arange(0.5, 10, 0.8):
        raw += np.exp(-(((x - t) / 0.015) ** 2))
    stages, beats = full_analysis_adapter(raw, fs)
    actual, arrays = analyze(raw, fs, ProcessingConfig(), True)
    np.testing.assert_array_equal(stages["filtered"], arrays["filtered"])
    assert [b.sample for b in beats] == [b.sample for b in actual.beats]
    changed, validity = perturb(raw, fs, [(1500, 1536)])
    q, filtered = qualified(changed, fs, validity)
    actual, arrays = analyze(changed, fs, ProcessingConfig(), True, data_validity=validity)
    np.testing.assert_array_equal(filtered, arrays["qualified_filtered"])
    assert [b.model_dump() for b in q.beats] == [b.model_dump() for b in actual.qualified.beats]


def test_matcher_against_exhaustive_small_assignment_oracle():
    rng = np.random.default_rng(25150)
    for _ in range(60):
        refs = np.sort(rng.integers(0, 200, size=4))
        detections = np.sort(rng.integers(0, 200, size=4))
        possibilities = []
        for count in range(5):
            for ri in combinations(range(4), count):
                for di in combinations(range(4), count):
                    pairs = tuple(zip(ri, di, strict=True))
                    if all(abs(int(refs[i]) - int(detections[j])) <= 54 for i, j in pairs):
                        possibilities.append(pairs)
        expected = min(
            possibilities,
            key=lambda p: (-len(p), sum(abs(int(refs[i]) - int(detections[j])) for i, j in p), p),
        )
        offsets, extra = match_beats(refs, detections, 360)
        assert offsets == {i: int(detections[j]) - int(refs[i]) for i, j in expected}
        assert extra == [j for j in range(4) if j not in {d for _, d in expected}]


def test_integrity_exception_allows_only_identical_import_reordering():
    before = "import a\nfrom b import c\ndef f():\n    return 0.25\n"
    reordered = "from b import c\nimport a\ndef f():\n    return 0.25\n"
    assert import_order_only(before, reordered)
    assert not import_order_only(before, reordered.replace("0.25", "0.3"))
    assert not import_order_only(before, reordered.replace("import c", "import d"))


def test_json_seal_roundtrip_accepts_interval_tuples_without_rewriting(tmp_path):
    path = tmp_path / "intervals.json"
    freeze_json(path, {"intervals": [(1, 5), (10, 15)]})
    before = path.read_bytes()
    freeze_json(path, {"intervals": [(1, 5), (10, 15)]})
    assert path.read_bytes() == before
