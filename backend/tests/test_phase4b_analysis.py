"""Pre-exposure tests of reporting classification, without real validation data."""
import pytest

from research.phase4b_analysis import classify, timing


@pytest.mark.parametrize(
    "se,ppv,unavailable,invalid,expected",
    [
        ([0.01, 0.02], [-0.02, -0.01], False, False, "SENSITIVITY/PPV TRADEOFF CONFIRMED"),
        ([0.01, 0.02], [-0.02, 0.01], False, False, "PPV TRADEOFF NOT ESTABLISHED"),
        ([0.01, 0.02], [-0.02, 0], False, False, "PPV TRADEOFF NOT ESTABLISHED"),
        ([-0.02, -0.01], [-0.02, 0], False, False, "NOT SUPPORTED"),
        ([0, 0.01], [-0.02, 0], False, False, "INCONCLUSIVE"),
        ([-0.01, 0], [-0.02, 0], False, False, "INCONCLUSIVE"),
        ([-0.01, 0.01], [-0.02, 0], False, False, "INCONCLUSIVE"),
        ([None, None], [-0.02, 0], False, False, "INCONCLUSIVE"),
        ([0.01, 0.02], [None, None], False, False, "INCONCLUSIVE"),
        ([0.01, 0.02], [-0.02, 0], True, False, "INCONCLUSIVE"),
        ([0.01, 0.02], [-0.02, 0], False, True, "INVALIDATED"),
    ],
)
def test_sealed_classification_precedence(se, ppv, unavailable, invalid, expected):
    result = {"estimate": {"sensitivity": {"ci95": se}, "ppv": {"ci95": ppv}}}
    classification, state = classify(result, unavailable, invalid)
    assert classification.endswith(expected)
    assert state.startswith("PRIORITY #2R")


def test_timing_retains_signed_offsets_and_empty_absence():
    result = timing([-10, -5, 0, 5])
    assert result["signed_median_ms"] == -2.5
    assert result["absolute_median_ms"] == 5
    assert timing([])["signed_median_ms"] is None
