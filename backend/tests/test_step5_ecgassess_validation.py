"""Targeted validation checks; no training, browser, frontend, or earlier experiment runs."""

import zipfile
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from app.models import QualityConfig
from app.quality.features import recording_quality
from app.quality.inference import frozen_probabilities
from research import step5_ecgassess_validation as s5


def test_published_labels_encoding_and_split_preservation():
    with zipfile.ZipFile(s5.ARCHIVE) as z:
        labels, checks = s5.parse_annotations(z)
    assert all(c["workbook_list_exact"] and c["original_encoding_inverted"] for c in checks)
    assert not labels.duplicated(["record_id", "annotation_column"]).any()
    assert set(labels.human_unacceptable) == {0, 1}
    assert set(labels.loc[labels.split == "development", "record_id"]).isdisjoint(
        labels.loc[labels.split == "evaluation", "record_id"]
    )
    saved = s5.csv("mapping.csv")
    keys = ["record_id", "annotation_column"]
    merged = labels.merge(saved, on=keys, suffixes=("_parsed", "_saved"), validate="one_to_one")
    assert len(merged) == len(labels) == len(saved)
    for col in ["human_unacceptable", "split", "annotation_lead_name"]:
        assert (merged[col + "_parsed"] == merged[col + "_saved"]).all()


def test_existing_set_a_inventory_includes_all_shards():
    records, candidates = s5.source_inventory()
    assert len({p[0].parent.parent.name for p in records.values()}) > 1
    mapping = s5.csv("mapping.csv")
    assert set(mapping.record_id) <= records.keys()
    assert all((s5.ROOT / row.source_raw).is_file() for row in mapping.itertuples())
    assert len(candidates) > 1


def test_conflicting_names_excluded_even_when_samples_identical():
    values = np.arange(20).reshape(10, 2)
    text = np.column_stack([np.arange(10), values])
    result = s5.identity_check(values, text, ["aVR", "aVF"], ["aVF", "aVR"])
    assert all(r["numerical_identity"] and r["mapping_status"] == "excluded" for r in result)
    assert all(r["exclusion_reason"] == "annotation/source lead-name conflict" for r in result)
    text[0, 1] += 1
    result = s5.identity_check(values, text, ["I", "II"], ["I", "II"])
    assert result[0]["mapping_status"] == "excluded"
    assert result[1]["mapping_status"] == "included"


def test_all_saved_mappings_have_verified_signal_identity():
    mapping = s5.csv("mapping.csv")
    assert mapping.numerical_identity.all()
    assert (mapping.identity_max_abs_difference == 0).all()
    included = mapping[mapping.mapping_status == "included"]
    assert (included.annotation_lead_name == included.lead_name).all()
    assert (included.sample_count == 5000).all() and (included.sampling_rate == 500).all()
    assert (included.duration_seconds == 10).all()
    excluded = mapping[mapping.mapping_status == "excluded"]
    assert set(excluded.annotation_lead_name) == {"aVR", "aVF"}
    assert set(excluded.exclusion_reason) == {"annotation/source lead-name conflict"}


def test_binary_mapping_uses_native_class_three():
    result = s5.metrics([1, 1, 0, 0], [2, 3, 1, 3], [0.1, 0.6, 0.2, 0.7])
    assert [result[k] for k in ["tp", "fn", "fp", "tn"]] == [1, 1, 1, 1]
    assert result["sensitivity"] == result["specificity"] == result["balanced_accuracy"] == 0.5
    frame = s5.csv("predictions.csv")
    assert np.array_equal(frame.binary_c3_prediction, frame.qdb_class == 3)
    assert np.array_equal(frame.qdb_class, frame[["p1", "p2", "p3"]].to_numpy().argmax(axis=1) + 1)


def test_cluster_weights_keep_entire_records_and_match_explicit_replication():
    frame = pd.DataFrame(
        {
            "record_id": ["b", "a", "b", "c", "a"],
            "human_unacceptable": [1, 0, 0, 1, 1],
            "qdb_class": [3, 1, 3, 2, 2],
            "p3": [0.7, 0.2, 0.7, 0.3, 0.3],
        }
    )
    weights = s5.cluster_weights(frame.record_id, [1, 1, 0])
    np.testing.assert_array_equal(weights, [2, 1, 2, 0, 1])
    repeated = frame.iloc[np.repeat(np.arange(len(frame)), weights)]
    a = s5.metrics(frame.human_unacceptable, frame.qdb_class, frame.p3, weights)
    b = s5.metrics(repeated.human_unacceptable, repeated.qdb_class, repeated.p3)
    for key in a:
        assert a[key] == pytest.approx(b[key], nan_ok=True)
    pd.testing.assert_frame_equal(s5.cluster_bootstrap(frame, n=8), s5.cluster_bootstrap(frame, n=8))


def test_error_cohorts_are_deterministic_and_evaluation_only():
    frame = s5.csv("predictions.csv")
    a = s5.cohorts(frame)
    b = s5.cohorts(frame.sample(frac=1, random_state=3))
    assert a[["record_id", "lead_name", "cohort"]].equals(b[["record_id", "lead_name", "cohort"]])
    saved = s5.csv("error-cohorts.csv")
    assert a[["record_id", "lead_name", "cohort"]].equals(saved[["record_id", "lead_name", "cohort"]])
    assert set(a.split) == {"evaluation"}
    for name, label, cls in [("A", 1, 2), ("B", 1, 3), ("C", 0, 3), ("D", 0, 1)]:
        g = a[a.cohort == name]
        assert len(g) <= 20 and (g.human_unacceptable == label).all() and (g.qdb_class == cls).all()


def test_exact_multinomial_contributions_reconstruct_frozen_outputs():
    frame = s5.csv("predictions.csv")
    model = s5.read(s5.MODEL)
    actual = frozen_probabilities(model, frame.to_dict("records"))
    np.testing.assert_allclose(actual, frame[["p1", "p2", "p3"]], atol=1e-12, rtol=0)
    _, _, _, logits = s5.feature_space(frame, model)
    np.testing.assert_allclose(logits, frame[["logit1", "logit2", "logit3"]], atol=1e-10, rtol=0)
    cols = [k for k in frame if k.startswith("contribution23__")]
    np.testing.assert_allclose(
        frame[cols].sum(axis=1) + frame.intercept23, frame.margin23, atol=1e-10, rtol=0
    )


def test_native_runtime_window_parity_on_original_waveforms():
    frame = s5.csv("predictions.csv")
    model = s5.read(s5.MODEL)
    # Disable optional second model through dependency injection, without changing runtime files.
    with patch(
        "app.quality.research_runtime.research_model_state",
        side_effect=lambda name: model if name == "qdb" else None,
    ):
        development = frame[frame.split == "development"]
        samples = pd.concat([development.iloc[[0, 7]], development[development.flat_fraction == 1].head(1)])
        for row in samples.itertuples():
            raw, fs, _ = s5.read_android_record(s5.ROOT / row.source_raw, s5.ROOT / row.source_xml)
            result = recording_quality(
                raw[:, row.channel_index], fs, config=QualityConfig(**model["metadata"]["quality_config"])
            )
            assert len(result.qdb_windows) == 1
            window = result.qdb_windows[0]
            assert window.start == 0 and window.end == 10
            if np.all(raw[:, row.channel_index] == raw[0, row.channel_index]):
                # Preserve the historical false reassurance as evidence; current validity blocks it.
                assert row.qdb_class == 1
                assert window.qdb_quality_class is None
                assert window.qdb_class_probabilities is None
                assert window.validity.status == "no_signal_information"
                assert window.combined_review_status == "requires_review"
                continue
            assert window.qdb_quality_class == row.qdb_class
            np.testing.assert_allclose(
                [window.qdb_class_probabilities[f"class_{c}"] for c in (1, 2, 3)],
                [row.p1, row.p2, row.p3],
                atol=1e-12,
                rtol=0,
            )


def test_paired_analysis_requires_both_labels_within_same_record():
    frame = pd.DataFrame(
        {
            "record_id": ["a", "a", "b", "b", "c"],
            "human_unacceptable": [0, 1, 0, 0, 1],
            "p3": [0.2, 0.7, 0.1, 0.4, 0.9],
        }
    )
    result = s5.paired_records(frame)
    assert result.record_id.tolist() == ["a"]
    assert result.difference.iloc[0] == pytest.approx(0.5)


def test_primary_metrics_and_bootstrap_outputs_reconcile():
    frame = s5.csv("predictions.csv").query("split == 'evaluation'")
    saved = s5.read(s5.output("primary-metrics.json"))
    actual = s5.metrics(frame.human_unacceptable, frame.qdb_class, frame.p3)
    for key in actual:
        assert actual[key] == pytest.approx(saved[key])
    boot = s5.csv("record-clustered-bootstrap.csv")
    assert len(boot) == 2000 and (boot.records_drawn == frame.record_id.nunique()).all()
    for metric, interval in saved["clustered_95ci"].items():
        assert interval["low"] == pytest.approx(boot[metric].quantile(0.025))
        assert interval["high"] == pytest.approx(boot[metric].quantile(0.975))


def test_reference_is_reused_from_step4_without_reweighting():
    source = pd.read_csv(
        s5.REPORTS / "step4-qdb-subject-balanced-reference.csv", float_precision="round_trip"
    )
    result = s5.csv("source-comparison.csv")
    for row in result[result.group == "QDB Class 3"].query("weighting == 'balanced'").itertuples():
        original = source[
            (source.feature == row.feature) & (source.native_class == 3) & ~source.exclude105
        ].iloc[0]
        assert row.median == original.balanced_median


def test_annotation_protocol_uncertainties_are_not_claimed_as_established():
    audit = s5.read(s5.output("audit.json"))
    assert audit["individual_annotators_available"] is False
    assert audit["consensus_adjudication_documented"] is False
    assert audit["qrs_visibility_wording_locally_available"] is False
    assert audit["inter_annotator_agreement"] is None


def test_evaluation_slide_titles_match_annotation_record_order():
    audit = s5.read(s5.output("audit.json"))
    mapping = s5.csv("mapping.csv").query("split == 'evaluation'")
    observed = []
    import re

    for deck in audit["slides"]:
        if "/Testing " not in deck["file"]:
            continue
        group = "II" if "Group II" in deck["file"] else "I"
        expected = (
            mapping[mapping.source_group == group].drop_duplicates("record_id").set_index("annotation_row")
        )
        for title in deck["titles"]:
            match = re.fullmatch(r"(\d+)_Recording_(\d+)", title)
            assert match and expected.loc[int(match[1]), "record_id"] == match[2]
            observed.append(match[2])
    assert len(observed) == len(set(observed)) == mapping.record_id.nunique()


def test_no_training_network_or_waveform_writes_in_evaluator():
    import ast

    tree = ast.parse((s5.ROOT / "backend/research/step5_ecgassess_validation.py").read_text())
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    names = {getattr(n.func, "attr", getattr(n.func, "id", "")) for n in calls}
    assert not names.intersection(
        {
            "fit",
            "partial_fit",
            "download",
            "fetch",
            "extractall",
            "safe_extract_zip",
            "save",
            "savez",
            "savez_compressed",
            "wfdb",
        }
    )
    assert "step5-ecgassess-" == s5.PREFIX
