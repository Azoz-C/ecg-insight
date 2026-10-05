"""Research reporting must not couple distinct boundary-bin denominators."""

import pandas as pd

from research.priority2r.summarize import distance_measured


def test_distance_bin_uses_matched_detections_for_ppv_when_pair_crosses_boundary():
    refs = pd.DataFrame(
        {
            "evaluable": [True, True],
            "matched": [True, False],
            "frozen_matched": [True, False],
            "full_record_matched": [True, False],
            "offset_samples": [1, None],
            "frozen_offset_samples": [1, None],
        }
    )
    # The matched detection belongs to the neighboring distance bin.
    det = pd.DataFrame({"flutter_excluded": [False], "false_positive": [True]})
    result = distance_measured(refs, det)
    assert result["sensitivity"] == 0.5
    assert result["matched_references"] == 1 and result["matched_detections"] == 0
    assert result["ppv"] == 0
    assert result["f1"] is None
    assert result["f1_unavailable_reason"] == "reference and detection distances can fall in different bins"
    empty = distance_measured(refs.iloc[:0], det.iloc[:0])
    assert empty["sensitivity"] is None and empty["ppv"] is None
    assert empty["ppv_unavailable_reason"] == "no_detections"
