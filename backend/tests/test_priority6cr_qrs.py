"""Synthetic contracts only; these tests do not establish clinical accuracy."""

import numpy as np
import pytest

from research.priority6cr.qrs import refine_qrs


def triangle(fs, *, inverted=False, narrow=False):
    n = 3 * fs
    x = np.zeros(n)
    r = fs
    left = round((0.020 if narrow else 0.045) * fs)
    right = round((0.025 if narrow else 0.055) * fs)
    x[r - left : r + 1] = np.linspace(0, -1 if inverted else 1, left + 1)
    x[r : r + right + 1] = np.linspace(-1 if inverted else 1, 0, right + 1)
    return x, r, left, right


@pytest.mark.parametrize("fs", [250, 360, 500])
@pytest.mark.parametrize("inverted", [False, True])
@pytest.mark.parametrize("narrow", [False, True])
def test_known_triangle_relocates_boundaries_on_original_grid(fs, inverted, narrow):
    x, r, left, right = triangle(fs, inverted=inverted, narrow=narrow)
    onset, offset = r - left - round(.02 * fs), r + right + round(.02 * fs)
    actual = refine_qrs(x, fs, r, onset, offset, span=(0, len(x)), observed=np.ones(len(x), dtype=bool))
    assert actual["onset"] != onset
    assert actual["offset"] != offset
    assert abs(actual["onset"] - (r - left)) <= round(.01 * fs)
    assert abs(actual["offset"] - (r + right)) <= round(.01 * fs)
    assert actual["audit"]["original_onset"] == onset
    assert actual["audit"]["original_offset"] == offset
    assert actual["onset"] < r < actual["offset"]


def test_biphasic_qrs_stays_ordered_and_is_localized():
    fs = 500
    x, r, left, right = triangle(fs)
    x[r + 5 : r + 16] -= np.linspace(0, .4, 11)
    value = refine_qrs(x, fs, r, r - left - 8, r + right + 8, span=(0, len(x)), observed=np.ones(len(x), dtype=bool))
    assert value["onset"] < r < value["offset"]
    assert value["onset"] != r - left - 8


def test_flat_signal_falls_back_without_fabrication():
    x = np.zeros(1000)
    value = refine_qrs(x, 500, 400, 380, 420, span=(0, 1000), observed=np.ones(1000, dtype=bool))
    assert (value["onset"], value["offset"]) == (380, 420)
    assert value["audit"]["decision"] == "flat_or_nonfinite_slope"


def test_noise_floor_does_not_fabricate_a_boundary():
    x = np.arange(1000, dtype=float) % 2
    value = refine_qrs(x, 500, 400, 380, 420, span=(0, 1000), observed=np.ones(1000, dtype=bool))
    assert (value["onset"], value["offset"]) == (380, 420)
    assert value["audit"]["decision"] == "ambiguous_slope_noise"


def test_insufficient_edge_context_preserves_baseline():
    x = np.zeros(1000)
    result = refine_qrs(x, 500, 30, 10, 50, span=(0, 1000), observed=np.ones(1000, dtype=bool))
    assert result["audit"]["decision"] == "insufficient_qualified_span_context"
    assert (result["onset"], result["offset"]) == (10, 50)


def test_gap_and_nonfinite_within_original_support_fail_closed():
    x = np.zeros(1000)
    observed = np.ones(1000, dtype=bool)
    observed[390] = False
    with pytest.raises(ValueError, match="invalid_original_qrs_support"):
        refine_qrs(x, 500, 400, 380, 420, span=(0, 1000), observed=observed)
    observed[390] = True
    x[390] = np.nan
    with pytest.raises(ValueError, match="invalid_original_qrs_support"):
        refine_qrs(x, 500, 400, 380, 420, span=(0, 1000), observed=observed)


def test_gap_in_expanded_support_falls_back():
    x = np.zeros(1000)
    observed = np.ones(1000, dtype=bool)
    observed[365] = False
    value = refine_qrs(x, 500, 400, 380, 420, span=(0, 1000), observed=observed)
    assert value["audit"]["decision"] == "invalid_signal_support"
    assert (value["onset"], value["offset"]) == (380, 420)


def test_neighbor_r_inside_qrs_fails_closed():
    x = np.zeros(1000)
    with pytest.raises(ValueError, match="qrs_crosses_neighboring_r"):
        refine_qrs(x, 500, 400, 380, 420, span=(0, 1000), observed=np.ones(1000, dtype=bool), neighboring_rs=[410])


def test_neighbor_r_in_search_context_does_not_relocate():
    x = np.zeros(1000)
    value = refine_qrs(x, 500, 400, 380, 420, span=(0, 1000), observed=np.ones(1000, dtype=bool), neighboring_rs=[430])
    assert value["audit"]["decision"] == "neighboring_r_in_search_context"
    assert (value["onset"], value["offset"]) == (380, 420)


@pytest.mark.parametrize("index", [399.0, np.int64(399), True])
def test_source_coordinates_must_be_integer(index):
    with pytest.raises(ValueError, match="integer_source_indices_required"):
        refine_qrs(np.zeros(1000), 500, 400, index, 420, span=(0, 1000), observed=np.ones(1000, dtype=bool))


def test_no_input_mutation():
    x, r, left, right = triangle(500)
    before = x.copy()
    refine_qrs(x, 500, r, r - left - 8, r + right + 8, span=(0, len(x)), observed=np.ones(len(x), dtype=bool))
    np.testing.assert_array_equal(x, before)
