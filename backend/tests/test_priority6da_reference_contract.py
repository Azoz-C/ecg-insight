import pytest

from research.priority6da.reference import (
    AnnotationSource,
    AssociationStatus,
    CoordinateGrid,
    CoordinateMap,
    MappingMethod,
    PeakSemantics,
    ReferenceDecision,
    ReviewStatus,
    RoundingRule,
    WaveReference,
    WaveType,
    eligibility_reasons,
    same_beat_eligible,
    validate_reference_set,
)

_DEFAULT_MAP = object()


def grid(grid_id="source-500hz", *, rate=500.0, count=5000, origin=0):
    return CoordinateGrid(
        grid_id=grid_id,
        sample_rate_hz=rate,
        sample_count=count,
        origin_index=origin,
        provenance="synthetic fixture source grid",
    )


def identity(
    grid_id="source-500hz",
    *,
    dataset_id="synthetic-ecg",
    dataset_release="fixture-v1",
    record_id="record-1",
    lead_id="II",
):
    return CoordinateMap(
        dataset_id=dataset_id,
        dataset_release=dataset_release,
        record_id=record_id,
        lead_id=lead_id,
        annotation_grid_id=grid_id,
        signal_grid_id=grid_id,
        method=MappingMethod.IDENTITY,
        provenance="synthetic identity mapping fixture",
    )


def reference(
    annotation_id,
    kind,
    *,
    association=AssociationStatus.NOT_APPLICABLE,
    qrs_id=None,
    status=ReferenceDecision.SUPPORTED,
    lead="II",
    record="record-1",
    grid_spec=None,
    signal_grid_spec=None,
    coord_map=_DEFAULT_MAP,
    subject="synthetic-subject-1",
    decision_reason=None,
    review=ReviewStatus.ADJUDICATED,
    peak=None,
    peak_semantics=PeakSemantics.NOT_ANNOTATED,
    onset=100,
    offset=120,
):
    annotation_grid = grid_spec or grid()
    mapping = (
        identity(lead_id=lead, record_id=record)
        if coord_map is _DEFAULT_MAP
        else coord_map
    )
    signal_grid = (
        signal_grid_spec
        if signal_grid_spec is not None
        else annotation_grid if mapping is not None else None
    )
    source_onset = (
        mapping.to_signal_index(onset)
        if mapping is not None and status == ReferenceDecision.SUPPORTED
        else None
    )
    source_offset = (
        mapping.to_signal_index(offset)
        if mapping is not None and status == ReferenceDecision.SUPPORTED
        else None
    )
    source_peak = (
        mapping.to_signal_index(peak)
        if mapping is not None and peak is not None and status == ReferenceDecision.SUPPORTED
        else None
    )
    return WaveReference(
        annotation_id=annotation_id,
        dataset_id="synthetic-ecg",
        dataset_release="fixture-v1",
        record_id=record,
        subject_group_id=subject,
        lead_id=lead,
        grid=annotation_grid,
        signal_grid=signal_grid,
        coordinate_map=mapping,
        wave_type=kind,
        decision=status,
        onset_index=onset if status == ReferenceDecision.SUPPORTED else None,
        offset_index=offset if status == ReferenceDecision.SUPPORTED else None,
        peak_index=peak,
        source_onset_index=source_onset,
        source_offset_index=source_offset,
        source_peak_index=source_peak,
        peak_semantics=peak_semantics,
        annotation_source=AnnotationSource.MANUAL,
        source_provenance="synthetic fixture annotation source",
        review_status=review,
        association_status=association,
        associated_qrs_annotation_id=qrs_id,
        association_provenance=("synthetic explicit adjudication" if qrs_id else None),
        reason=decision_reason,
    )


def test_explicit_same_record_same_lead_adjudicated_association_is_required():
    qrs = reference("qrs-1", WaveType.QRS)
    p = reference("p-1", WaveType.P, association=AssociationStatus.ASSOCIATED, qrs_id="qrs-1")
    validate_reference_set([qrs, p])
    assert same_beat_eligible(p, [qrs, p])


def test_cross_lead_or_cross_record_association_is_rejected():
    qrs = reference("qrs-1", WaveType.QRS)
    p = reference("p-1", WaveType.P, association=AssociationStatus.ASSOCIATED, qrs_id="qrs-1", lead="I")
    with pytest.raises(ValueError, match="identity_mismatch"):
        validate_reference_set([qrs, p])


def test_missing_subject_and_rate_keep_reference_ineligible_for_independent_use():
    missing_grid = grid(rate=None)
    ref = reference("qrs-1", WaveType.QRS, grid_spec=missing_grid, subject=None)
    assert set(eligibility_reasons(ref, independent=True)) == {
        "sample_rate_unknown",
        "source_sample_rate_unknown",
        "subject_group_unknown",
    }


def test_unknown_grid_mapping_never_becomes_evaluable():
    ref = reference("qrs-unknown-grid", WaveType.QRS, coord_map=None)
    reasons = set(eligibility_reasons(ref, independent=True))
    assert "annotation_to_signal_mapping_unknown" in reasons
    assert "source_signal_grid_unknown" in reasons
    assert "source_sample_index_unknown" in reasons


def test_explicit_transform_preserves_annotation_and_original_source_indices():
    mapping = CoordinateMap(
        dataset_id="synthetic-ecg",
        dataset_release="fixture-v1",
        record_id="record-1",
        lead_id="II",
        annotation_grid_id="annotation-1000hz",
        signal_grid_id="source-500hz",
        method=MappingMethod.RATIONAL_AFFINE,
        provenance="synthetic exact 2:1 grid mapping fixture",
        scale_numerator=1,
        scale_denominator=2,
        offset_samples=0,
        rounding=RoundingRule.NEAREST_TIES_EVEN,
    )
    ref = reference(
        "qrs-transformed",
        WaveType.QRS,
        grid_spec=grid("annotation-1000hz", rate=1000.0, count=10000),
        signal_grid_spec=grid("source-500hz", rate=500.0, count=5000),
        coord_map=mapping,
        onset=200,
        offset=206,
        peak=202,
        peak_semantics=PeakSemantics.EXPLICIT_WAVE_PEAK,
    )
    assert (ref.onset_index, ref.offset_index, ref.peak_index) == (200, 206, 202)
    assert (ref.source_onset_index, ref.source_offset_index, ref.source_peak_index) == (100, 103, 101)


@pytest.mark.parametrize("indices", [(120, 120), (121, 120), (-1, 120), (100, 5000)])
def test_invalid_or_out_of_grid_endpoints_are_rejected(indices):
    with pytest.raises(ValueError):
        reference("bad", WaveType.QRS, onset=indices[0], offset=indices[1])


def test_absent_wave_is_distinct_from_missing_or_ambiguous_reference():
    absent = reference(
        "p-absent", WaveType.P, association=AssociationStatus.UNAVAILABLE,
        status=ReferenceDecision.ABSENT, decision_reason="explicit synthetic absent label",
    )
    assert eligibility_reasons(absent)
    assert absent.onset_index is absent.offset_index is None

    missing = reference(
        "p-missing-label",
        WaveType.P,
        association=AssociationStatus.UNAVAILABLE,
        status=ReferenceDecision.MISSING_REFERENCE,
        decision_reason="synthetic source annotation is missing",
    )
    assert missing.onset_index is missing.offset_index is None
    assert "missing_reference" in eligibility_reasons(missing)


def test_generic_qrs_marker_does_not_become_anatomical_r_peak():
    with pytest.raises(ValueError, match="peak_semantics_requires_explicit_peak_index"):
        reference(
            "qrs-marker", WaveType.QRS, peak=None,
            peak_semantics=PeakSemantics.GENERIC_QRS_COMPLEX_MARKER,
        )
    qrs = reference(
        "qrs-marker", WaveType.QRS, peak=110,
        peak_semantics=PeakSemantics.GENERIC_QRS_COMPLEX_MARKER,
    )
    assert qrs.peak_semantics == PeakSemantics.GENERIC_QRS_COMPLEX_MARKER


def test_unreviewed_or_ambiguous_pt_pair_never_becomes_same_beat_eligible():
    qrs = reference("qrs-1", WaveType.QRS)
    with pytest.raises(ValueError, match="requires_adjudication"):
        reference(
            "p-unreviewed", WaveType.P, association=AssociationStatus.ASSOCIATED,
            qrs_id="qrs-1", review=ReviewStatus.INDEPENDENT_REVIEWED,
        )
    ambiguous = reference(
        "t-1", WaveType.T, association=AssociationStatus.AMBIGUOUS,
        status=ReferenceDecision.AMBIGUOUS, decision_reason="synthetic competing cycle identity",
    )
    assert not same_beat_eligible(ambiguous, [qrs, ambiguous])

    unreviewed_qrs = reference("qrs-unreviewed", WaveType.QRS, review=ReviewStatus.UNREVIEWED)
    p = reference("p-linked", WaveType.P, association=AssociationStatus.ASSOCIATED, qrs_id="qrs-unreviewed")
    assert not same_beat_eligible(p, [unreviewed_qrs, p])


def test_transformed_grid_requires_provenance_and_explicit_rounding():
    with pytest.raises(ValueError, match="incomplete_coordinate_transform"):
        CoordinateMap(
            dataset_id="synthetic-ecg",
            dataset_release="fixture-v1",
            record_id="record-1",
            lead_id="II",
            annotation_grid_id="1000hz",
            signal_grid_id="500hz",
            method=MappingMethod.RATIONAL_AFFINE,
            provenance="known transform but incomplete fixture",
            scale_numerator=1,
        )
    mapping = CoordinateMap(
        dataset_id="synthetic-ecg",
        dataset_release="fixture-v1",
        record_id="record-1",
        lead_id="II",
        annotation_grid_id="1000hz",
        signal_grid_id="500hz",
        method=MappingMethod.RATIONAL_AFFINE,
        provenance="synthetic explicit rate-ratio fixture",
        scale_numerator=1,
        scale_denominator=2,
        offset_samples=0,
        rounding=RoundingRule.NEAREST_TIES_EVEN,
    )
    assert mapping.to_signal_index(201) == 100
    assert mapping.to_signal_index(203) == 102


def test_duplicate_annotation_ids_and_grid_mismatch_are_rejected():
    qrs = reference("same-id", WaveType.QRS)
    p = reference("same-id", WaveType.P)
    with pytest.raises(ValueError, match="duplicate_annotation_id"):
        validate_reference_set([qrs, p])

    foreign_qrs = reference("qrs-other", WaveType.QRS, lead="I")
    linked_p = reference("p-linked", WaveType.P, association=AssociationStatus.ASSOCIATED, qrs_id="qrs-other")
    with pytest.raises(ValueError, match="identity_mismatch"):
        validate_reference_set([foreign_qrs, linked_p])


def test_duplicate_geometry_unknown_wave_type_and_origin_mismatch_are_rejected():
    first = reference("qrs-1", WaveType.QRS)
    duplicate = reference("qrs-2", WaveType.QRS)
    with pytest.raises(ValueError, match="duplicate_wave_annotation_geometry"):
        validate_reference_set([first, duplicate])

    with pytest.raises(TypeError, match="unsupported_wave_type"):
        reference("unsupported", "u")

    with pytest.raises(ValueError, match="identity_grid_mismatch"):
        CoordinateMap(
            dataset_id="synthetic-ecg",
            dataset_release="fixture-v1",
            record_id="record-1",
            lead_id="II",
            annotation_grid_id="offset-1000hz",
            signal_grid_id="source-500hz",
            method=MappingMethod.IDENTITY,
            provenance="synthetic contradictory origin fixture",
        )


def test_nonfinite_rate_and_boolean_sample_index_are_rejected():
    with pytest.raises(ValueError, match="invalid_sample_rate"):
        grid(rate=float("nan"))
    with pytest.raises(ValueError, match="sample_index_must_be_integer"):
        identity().to_signal_index(True)


def test_coordinate_map_cannot_be_reused_across_lead_or_record_identity():
    wrong_lead_map = identity(lead_id="I")
    with pytest.raises(ValueError, match="coordinate_map_identity_mismatch"):
        reference("qrs-wrong-map", WaveType.QRS, coord_map=wrong_lead_map)

    qrs = reference("qrs-record-1", WaveType.QRS)
    p_from_other_record = reference(
        "p-record-2", WaveType.P, record="record-2",
        association=AssociationStatus.ASSOCIATED, qrs_id="qrs-record-1",
    )
    with pytest.raises(ValueError, match="identity_mismatch"):
        validate_reference_set([qrs, p_from_other_record])


def test_associated_waves_must_use_the_same_frozen_coordinate_transform():
    annotation_grid = grid("annotation-1000hz", rate=1000.0, count=10000)
    source_grid = grid("source-500hz", rate=500.0, count=5000)

    def mapping(offset):
        return CoordinateMap(
            dataset_id="synthetic-ecg",
            dataset_release="fixture-v1",
            record_id="record-1",
            lead_id="II",
            annotation_grid_id="annotation-1000hz",
            signal_grid_id="source-500hz",
            method=MappingMethod.RATIONAL_AFFINE,
            provenance="synthetic transform identity fixture",
            scale_numerator=1,
            scale_denominator=2,
            offset_samples=offset,
            rounding=RoundingRule.NEAREST_TIES_EVEN,
        )

    qrs = reference(
        "qrs-1", WaveType.QRS, grid_spec=annotation_grid,
        signal_grid_spec=source_grid, coord_map=mapping(0), onset=200, offset=206,
    )
    p = reference(
        "p-1", WaveType.P, grid_spec=annotation_grid,
        signal_grid_spec=source_grid, coord_map=mapping(1), onset=150, offset=170,
        association=AssociationStatus.ASSOCIATED, qrs_id="qrs-1",
    )
    with pytest.raises(ValueError, match="identity_mismatch"):
        validate_reference_set([qrs, p])
