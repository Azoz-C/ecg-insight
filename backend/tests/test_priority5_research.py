"""Engineering checks only; fixtures are not quality validation."""

import numpy as np
import pandas as pd
import pytest

from research.priority5.stage_b_exploratory import FEATURES, cascade_metrics, fit, score


def test_stage_b_fit_is_reference_conditional_and_excludes_held_out_subject():
    frame = pd.DataFrame(
        {
            "subject_id": ["100", "100", "103", "103"],
            "quality_class": [1, 2, 1, 2],
            FEATURES[0]: [0.8, 0.3, 0.7, 0.2],
            FEATURES[1]: [0.9, 0.5, 0.8, 0.4],
            FEATURES[2]: [0.9, 0.5, 0.8, 0.3],
            FEATURES[3]: [0.1, 0.4, 0.2, 0.5],
        }
    )
    state = fit(frame, ["104"])
    assert state["subjects"] == ["100", "103"]
    assert np.isfinite(score(state, frame)).all()
    missing = frame.iloc[[0]].copy()
    missing.loc[:, FEATURES[2]] = np.nan
    assert np.isnan(score(state, missing)[0])
    with pytest.raises(ValueError, match="excluded subject"):
        fit(frame, ["100"])
    frame.loc[0, "quality_class"] = 3
    with pytest.raises(ValueError, match="reference C1/C2"):
        fit(frame, [])


def test_cascade_counts_abstentions_separately_from_false_usable():
    result = cascade_metrics(np.array([1, 2, 3, 3]), np.array([3, 2, 1, 0]))
    assert result["matrix_rows_1_2_3_columns_1_2_3_abstain"] == [[0, 0, 1, 0], [0, 1, 0, 0], [1, 0, 0, 1]]
    assert result["false_usable_c3"] == 1
    assert result["false_unusable_c1_c2"] == 1
    assert result["c3_abstentions"] == 1
    assert result["coverage"] == 0.75
