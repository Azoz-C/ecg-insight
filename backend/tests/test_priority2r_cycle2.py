"""Deterministic checks for read-only Cycle 2 diagnostic and quarantine tooling."""

import inspect

import pandas as pd
import pytest

from research.priority2.evaluation import TOLERANCE_SECONDS
from research.priority2r.candidates import candidate_config
from research.priority2r.data import read_known_record
from research.priority2r.trace import trace_detector
from research.priority2r_cycle2.context import select
from research.priority2r_cycle2.diagnostic import quantiles
from research.priority2r_cycle2.freeze import DOCS, OUT
from research.priority2r_phase3.common import DOCS as PHASE3
from research.priority2r_phase3.common import ROOT, digest, read


def test_phase3_decision_and_inventory_remain_frozen():
    decision = read(PHASE3 / "phase3-decision.json")
    verification = read(PHASE3 / "phase3-verification.json")
    assert decision["decision"] == "LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT"
    assert verification["status"] == "passed" and verification["artifact_count"] == 780
    assert digest(PHASE3 / "artifact-inventory.json") == verification["artifact_inventory_sha256"]


@pytest.mark.parametrize("identity", ["R2R-C01", "R2R-C02"])
def test_frozen_candidate_configuration_identity(identity):
    protocol = read(PHASE3 / "phase3-lock-protocol.json")
    assert candidate_config(identity).to_dict() == protocol["candidate_configuration"][identity]
    assert (
        digest(ROOT / "backend/research/priority2r/trace.py")
        == protocol["candidate_source_sha256"]["backend/research/priority2r/trace.py"]
    )


def test_inference_interfaces_do_not_accept_annotation_or_record_identity():
    forbidden = {"reference", "references", "symbol", "symbols", "record", "annotation", "labels"}
    assert not forbidden.intersection(inspect.signature(trace_detector).parameters)
    assert not forbidden.intersection(inspect.signature(read_known_record).parameters) - {"record"}


@pytest.mark.parametrize("database,record", [("other", "100"), ("mitdb", "not-frozen")])
def test_dataset_allowlist_rejects_external_or_unknown_identity(database, record):
    with pytest.raises(ValueError, match="outside frozen development inventory"):
        read_known_record(database, record)


def test_candidate_registry_has_no_unjustified_variant_or_combination():
    registry = read(DOCS / "cycle2-candidate-registry.json")
    assert registry["candidates"] == [] and registry["candidate_count"] == 0
    assert registry["candidate_lock"] is False and registry["phase4"] is False
    plan = read(DOCS / "cycle2-experiment-plan.json")
    assert (
        digest(DOCS / "cycle2-experiment-plan.json") == read(DOCS / "cycle2-experiment-seal.json")["sha256"]
    )
    assert plan["candidate_combination_performed"] is False


def test_below_threshold_decomposition_matches_frozen_failure_denominator():
    summary = read(DOCS / "threshold-decomposition.json")
    assert summary["below_threshold_misses"] == 8920
    assert summary["matched_reference_comparators"] == 209662
    assert summary["no_candidate_opportunity"] == 0
    rows = pd.read_csv(OUT / "below-threshold-reference-analysis.csv.gz")
    assert len(rows) == 8920
    assert rows.nearest_candidate_would_pass_threshold.sum() == 0
    assert rows.energy_threshold_ratio.notna().all()
    assert rows.energy_threshold_ratio.max() <= 1


def test_reference_informed_threshold_oracle_isolated_and_labeled():
    result = read(DOCS / "threshold-admission-oracle.json")
    assert result["isolated_reference_oracles"] == 8920
    assert sum(result["downstream_decisions"].values()) == 8920
    assert result["local_matches_after_isolated_admission"] == 8669
    assert result["nondeployable"] and result["no_threshold_coefficient_fitted"]
    oracle_plan = read(DOCS / "cycle2-post-discovery-oracle-plan.json")
    assert (
        digest(DOCS / "cycle2-post-discovery-oracle-plan.json")
        == read(DOCS / "cycle2-post-discovery-oracle-seal.json")["sha256"]
    )
    assert "deployment claim" in oracle_plan["prohibited_interpretation"].lower()


def test_record104_channel0_accounts_for_all_998_misses():
    result = read(DOCS / "record104-threshold-analysis.json")
    assert result["eligible_references"] == 2229 and result["fn"] == 999
    assert result["below_threshold_misses"] == sum(result["below_threshold_by_symbol"].values()) == 998
    assert result["isolated_threshold_admission_oracle"]["record104_channel0_misses"] == 998


def test_clipped_support_quantities_match_recomputed_complete_blocks():
    summary = read(DOCS / "clipped-support-statistics-summary.json")
    assert summary["blocks"] == 1810
    data = pd.read_csv(DOCS / "clipped-support-statistics.csv")
    assert len(data) == 1810 and (data.removed_samples > 0).all()
    assert (data.retained_support_fraction > 0).all() and (data.retained_support_fraction < 1).all()
    assert (data.median_difference - (data.median_observed - data.median_full_oracle)).abs().max() < 1e-15
    assert (data.p98_difference - (data.p98_observed - data.p98_full_oracle)).abs().max() < 1e-15
    assert (
        data.threshold_difference - (data.threshold_observed - data.threshold_full_oracle)
    ).abs().max() < 1e-14
    assert summary["minimum_support_inferred"] is False


def test_boundary_failure_categories_are_mutually_exclusive_and_total_200():
    summary = read(DOCS / "boundary-failure-summary.json")
    assert summary["fixed_boundary_reference_case_pairs"] == 200
    assert sum(summary["category_counts"].values()) == 200
    assert summary["category_counts"]["viable_refined_opportunity_rejected_at_endpoint"] == 163
    assert summary["endpoint_off_matches"] == 163 and summary["full_record_matches"] == 190
    data = pd.read_csv(DOCS / "boundary-failure-attribution.csv")
    assert len(data) == 200 and data.primary_blocking_category.notna().all()
    assert data.oracle_semantics.str.contains("Nondeployable").all()


def test_context_sample_is_outcome_blind_and_deterministic():
    first = select()
    second = select()
    key = lambda values: [(x["record"], x["channel"], x["symbol"], x["sample"]) for x in values]
    assert key(first) == key(second) and len(first) == 330


def test_asymmetric_context_surface_retains_processability_and_original_grid():
    summary = read(DOCS / "boundary-context-complete.json")
    assert summary["rows"] == 11880 and summary["context_pairs_per_stratum"] == 36
    assert summary["same_side_only"] and summary["opposite_side_oracle_used"] is False
    rows = pd.read_csv(DOCS / "short-span-context-results.csv")
    assert len(rows) == 11880
    assert ((rows["original_start"] + rows["actual_pre_samples"]) == rows["sample"]).all()
    assert ((rows["original_end"] - rows["sample"] - 1) == rows["actual_post_samples"]).all()
    surface = pd.read_csv(DOCS / "boundary-context-surface.csv")
    assert len(surface) == 36
    assert surface.target_matches.nunique() > 1


def test_empty_candidate_tables_do_not_forge_development_metrics():
    for name in (
        "cycle2-candidate-full-results.csv",
        "cycle2-candidate-gap-results.csv",
        "cycle2-candidate-symbol-results.csv",
        "cycle2-candidate-record-results.csv",
        "cycle2-candidate-nstdb-results.csv",
    ):
        frame = pd.read_csv(DOCS / name)
        assert frame.empty


def test_quantiles_handle_empty_and_nonfinite_inputs_without_imputation():
    assert quantiles([])["n"] == 0 and quantiles([])["p50"] is None
    result = quantiles([float("nan"), 1.0, 3.0])
    assert result["n"] == 2 and result["p50"] == 2.0


def test_frozen_match_tolerance_not_redeclared():
    assert TOLERANCE_SECONDS == 0.150
    assert read(PHASE3 / "phase3-lock-protocol.json")["evaluator_sha256"] == digest(
        ROOT / "backend/research/priority2/evaluation.py"
    )
