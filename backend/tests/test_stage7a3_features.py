"""Dataset-free tests; no model fitting or data loading."""

import numpy as np
import pytest

from research.stage7a3_features import clifford_bas_sqi, synthetic_sanity_results


def test_prespecified_physical_signal_sanity():
    assert synthetic_sanity_results()["all_passed"]


@pytest.mark.parametrize(
    "raw,fs",
    [
        ([], 1000),
        ([[1, 2]], 1000),
        (["bad"], 1000),
        (np.arange(10000), 0),
        (np.arange(10000), float("nan")),
        (np.arange(10000), 60),
    ],
)
def test_invalid_input_is_unavailable(raw, fs):
    assert not clifford_bas_sqi(raw, fs).available


def test_input_unchanged_and_affine_physical_units():
    t = np.arange(10000) / 1000
    raw = np.sin(2 * np.pi * 10 * t) + np.sin(2 * np.pi * 0.5 * t)
    before = raw.copy()
    result = clifford_bas_sqi(raw, 1000)
    assert np.array_equal(before, raw)
    assert clifford_bas_sqi(1000 * raw + 7, 1000).value == pytest.approx(result.value, abs=1e-12)


def test_fold_preprocessing_does_not_use_held_out_values():
    from research.stage7a3a_experiment import standardized_arrays

    train = np.array([[0, np.nan], [2, 8], [4, 10]])
    held = np.array([[10000, -1000], [np.nan, np.nan]])
    x, z, stats = standardized_arrays(train, held)
    assert np.allclose(stats["medians"], [2, 9])
    assert np.allclose(stats["means"], [2, 9])
    assert np.allclose(stats["population_sd"], np.sqrt([8 / 3, 2 / 3]))
    assert np.allclose(x[:, :2].mean(axis=0), 0)
    assert np.array_equal(x[:, 2:], [[0, 1], [0, 0], [0, 0]])
    assert np.allclose(z[1], [0, 0, 1, 1])
    _, _, changed = standardized_arrays(train, np.full((2, 2), 1e20))
    assert np.array_equal(stats["means"], changed["means"])
    assert np.array_equal(stats["population_sd"], changed["population_sd"])


def test_zero_sd_and_all_missing_are_handled_without_feature_dropping():
    from research.stage7a3a_experiment import standardized_arrays

    x, z, stats = standardized_arrays(np.array([[5.0, 1], [5, 3]]), np.array([[7.0, 2]]))
    assert stats["zero_sd_columns"].tolist() == [0]
    assert stats["effective_sd"].tolist() == [1, 1]
    assert np.array_equal(x[:, 0], [0, 0])
    assert z[0, 0] == 2
    with pytest.raises(ValueError, match="all_missing_training_feature"):
        standardized_arrays(np.array([[np.nan, 1], [np.nan, 3]]), np.array([[7.0, 2]]))
