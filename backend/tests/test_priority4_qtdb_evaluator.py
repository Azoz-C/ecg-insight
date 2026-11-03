import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
from priority4.evaluate_qtdb import pair_beats, parse_q1c


def test_q1c_parser_uses_wave_type_num_and_keeps_missing_markers_unavailable():
    annotations = SimpleNamespace(
        sample=np.asarray([70, 80, 90, 100, 110, 120, 140, 150, 300]),
        symbol=["(", "p", ")", "(", "N", ")", "t", ")", "("],
        num=np.asarray([0, 0, 0, 1, 1, 1, 0, 2, 1]),
        chan=np.zeros(9, dtype=int),
    )

    references, malformed = parse_q1c(annotations, channel=0)

    assert malformed == 1
    assert references == [
        {
            "qrs_onset": 100,
            "qrs_offset": 120,
            "p_onset": 70,
            "p_peak": 80,
            "p_offset": 90,
            "t_onset": None,
            "t_peak": 140,
            "t_offset": 150,
        }
    ]


def test_q1c_matching_has_no_free_timing_tolerance():
    detections = [{"sample_index": 110}, {"sample_index": 121}]
    references = [{"qrs_onset": 100, "qrs_offset": 120}]

    pairs, counts = pair_beats(detections, references)

    assert pairs == {0: 0}
    assert counts == {
        "reference_qrs_beats": 1,
        "matched_beats": 1,
        "unmatched_reference_beats": 0,
        "qualified_r_detections": 2,
        "detections_outside_selected_q1c_scope": 1,
        "duplicate_detections_inside_annotated_qrs": 0,
        "tied_duplicate_detections_unmatched": 0,
        "ambiguous_overlapping_qrs_matches": 0,
    }
