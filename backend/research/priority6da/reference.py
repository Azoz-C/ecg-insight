"""Strict, dataset-neutral ECG reference records for synthetic contract checks.

This module does not parse ECG files, infer labels, create beat associations,
or evaluate delineation accuracy. It stores only explicit reference metadata
and rejects incomplete or mismatched claims at the contract boundary.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction


class WaveType(StrEnum):
    P = "p"
    QRS = "qrs"
    T = "t"


class ReferenceDecision(StrEnum):
    SUPPORTED = "SUPPORTED"
    ABSENT = "ABSENT"
    MISSING_REFERENCE = "MISSING_REFERENCE"
    AMBIGUOUS = "AMBIGUOUS"
    NOT_ASSESSABLE = "NOT_ASSESSABLE"
    UNSUPPORTED_PATTERN = "UNSUPPORTED_PATTERN"


class AssociationStatus(StrEnum):
    NOT_APPLICABLE = "not_applicable"
    ASSOCIATED = "associated"
    UNVERIFIED = "unverified"
    AMBIGUOUS = "ambiguous"
    UNAVAILABLE = "unavailable"


class AnnotationSource(StrEnum):
    MANUAL = "manual"
    ASSISTED = "assisted"
    ALGORITHMIC = "algorithmic"
    UNKNOWN = "unknown"


class ReviewStatus(StrEnum):
    UNREVIEWED = "unreviewed"
    INDEPENDENT_REVIEWED = "independent_reviewed"
    ADJUDICATED = "adjudicated"


class PeakSemantics(StrEnum):
    EXPLICIT_WAVE_PEAK = "explicit_wave_peak"
    GENERIC_QRS_COMPLEX_MARKER = "generic_qrs_complex_marker"
    ANATOMICAL_R = "anatomical_r"
    ANATOMICAL_Q = "anatomical_q"
    ANATOMICAL_S = "anatomical_s"
    NOT_ANNOTATED = "not_annotated"


class MappingMethod(StrEnum):
    IDENTITY = "identity"
    RATIONAL_AFFINE = "rational_affine"


class RoundingRule(StrEnum):
    IDENTITY = "identity"
    FLOOR = "floor"
    CEIL = "ceil"
    NEAREST_TIES_EVEN = "nearest_ties_even"


def _required_text(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field}_required")


def _optional_positive_finite(value: float | None, field: str) -> None:
    if value is None:
        return
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(f"invalid_{field}")


@dataclass(frozen=True)
class CoordinateGrid:
    """The coordinate system in which source annotation indices are stored."""

    grid_id: str
    sample_rate_hz: float | None
    sample_count: int | None
    origin_index: int
    provenance: str

    def __post_init__(self) -> None:
        _required_text(self.grid_id, "grid_id")
        _required_text(self.provenance, "grid_provenance")
        _optional_positive_finite(self.sample_rate_hz, "sample_rate")
        if self.sample_count is not None and (
            type(self.sample_count) is not int or self.sample_count <= 0
        ):
            raise ValueError("invalid_sample_count")
        if type(self.origin_index) is not int:
            raise ValueError("invalid_coordinate_origin")

    def contains(self, sample_index: int) -> bool:
        if type(sample_index) is not int:
            return False
        if sample_index < self.origin_index:
            return False
        if self.sample_count is None:
            return True
        return sample_index < self.origin_index + self.sample_count


@dataclass(frozen=True)
class CoordinateMap:
    """An explicit mapping from annotation indices to the source signal grid.

    A missing map is unknown, never an implicit identity map. Rational affine
    mappings are intentionally explicit about scale, offset, rounding, and
    provenance so a sample index is never silently resampled or shifted.
    """

    dataset_id: str
    dataset_release: str
    record_id: str
    lead_id: str
    annotation_grid_id: str
    signal_grid_id: str
    method: MappingMethod
    provenance: str
    scale_numerator: int | None = None
    scale_denominator: int | None = None
    offset_samples: int | None = None
    rounding: RoundingRule | None = None

    def __post_init__(self) -> None:
        for field in ("dataset_id", "dataset_release", "record_id", "lead_id"):
            _required_text(getattr(self, field), field)
        _required_text(self.annotation_grid_id, "annotation_grid_id")
        _required_text(self.signal_grid_id, "signal_grid_id")
        _required_text(self.provenance, "coordinate_map_provenance")
        if self.method == MappingMethod.IDENTITY:
            if self.annotation_grid_id != self.signal_grid_id:
                raise ValueError("identity_grid_mismatch")
            if (
                self.scale_numerator not in (None, 1)
                or self.scale_denominator not in (None, 1)
                or self.offset_samples not in (None, 0)
                or self.rounding not in (None, RoundingRule.IDENTITY)
            ):
                raise ValueError("identity_map_must_not_change_coordinates")
        elif self.method == MappingMethod.RATIONAL_AFFINE:
            if self.annotation_grid_id == self.signal_grid_id:
                raise ValueError("transformed_grid_ids_must_differ")
            if (
                type(self.scale_numerator) is not int
                or self.scale_numerator <= 0
                or type(self.scale_denominator) is not int
                or self.scale_denominator <= 0
                or type(self.offset_samples) is not int
                or self.rounding not in {
                    RoundingRule.FLOOR,
                    RoundingRule.CEIL,
                    RoundingRule.NEAREST_TIES_EVEN,
                }
            ):
                raise ValueError("incomplete_coordinate_transform")
        else:
            raise ValueError("unsupported_coordinate_map_method")

    def to_signal_index(self, annotation_index: int) -> int:
        if type(annotation_index) is not int:
            raise ValueError("sample_index_must_be_integer")
        if self.method == MappingMethod.IDENTITY:
            return annotation_index
        numerator = annotation_index * self.scale_numerator
        fraction = Fraction(numerator, self.scale_denominator)
        if self.rounding == RoundingRule.FLOOR:
            scaled = fraction.numerator // fraction.denominator
        elif self.rounding == RoundingRule.CEIL:
            scaled = -((-fraction.numerator) // fraction.denominator)
        else:
            scaled = round(fraction)
        return scaled + self.offset_samples


@dataclass(frozen=True)
class WaveReference:
    """One explicit annotation group or explicit missing/ambiguous decision."""

    annotation_id: str
    dataset_id: str
    dataset_release: str
    record_id: str
    subject_group_id: str | None
    lead_id: str
    grid: CoordinateGrid
    signal_grid: CoordinateGrid | None
    coordinate_map: CoordinateMap | None
    wave_type: WaveType
    decision: ReferenceDecision
    onset_index: int | None
    offset_index: int | None
    peak_index: int | None
    source_onset_index: int | None
    source_offset_index: int | None
    source_peak_index: int | None
    peak_semantics: PeakSemantics
    annotation_source: AnnotationSource
    source_provenance: str
    review_status: ReviewStatus
    association_status: AssociationStatus
    associated_qrs_annotation_id: str | None = None
    association_provenance: str | None = None
    reason: str | None = None
    uncertainty_code: str | None = None

    def __post_init__(self) -> None:
        for field in ("annotation_id", "dataset_id", "dataset_release", "record_id", "lead_id"):
            _required_text(getattr(self, field), field)
        _required_text(self.source_provenance, "source_provenance")
        if not isinstance(self.grid, CoordinateGrid):
            raise TypeError("unsupported_coordinate_grid")
        if self.signal_grid is not None and not isinstance(self.signal_grid, CoordinateGrid):
            raise TypeError("unsupported_signal_grid")
        if not isinstance(self.wave_type, WaveType):
            raise TypeError("unsupported_wave_type")
        if not isinstance(self.decision, ReferenceDecision):
            raise TypeError("unsupported_reference_decision")
        if not isinstance(self.peak_semantics, PeakSemantics):
            raise TypeError("unsupported_peak_semantics")
        if not isinstance(self.annotation_source, AnnotationSource):
            raise TypeError("unsupported_annotation_source")
        if not isinstance(self.review_status, ReviewStatus):
            raise TypeError("unsupported_review_status")
        if not isinstance(self.association_status, AssociationStatus):
            raise TypeError("unsupported_association_status")
        if self.coordinate_map is not None and not isinstance(self.coordinate_map, CoordinateMap):
            raise ValueError("unsupported_coordinate_map")
        if self.coordinate_map is not None and (
            self.coordinate_map.dataset_id != self.dataset_id
            or self.coordinate_map.dataset_release != self.dataset_release
            or self.coordinate_map.record_id != self.record_id
            or self.coordinate_map.lead_id != self.lead_id
        ):
            raise ValueError("coordinate_map_identity_mismatch")
        self._validate_coordinate_mapping()
        if self.subject_group_id is not None:
            _required_text(self.subject_group_id, "subject_group_id")
        if self.decision == ReferenceDecision.SUPPORTED:
            if (
                type(self.onset_index) is not int
                or type(self.offset_index) is not int
                or self.onset_index >= self.offset_index
            ):
                raise ValueError("supported_reference_requires_ordered_endpoints")
            if not self.grid.contains(self.onset_index) or not self.grid.contains(self.offset_index):
                raise ValueError("endpoint_outside_annotation_grid")
            if self.peak_index is not None and (
                type(self.peak_index) is not int
                or not self.onset_index <= self.peak_index <= self.offset_index
                or not self.grid.contains(self.peak_index)
            ):
                raise ValueError("peak_outside_reference_group")
            if self.reason is not None:
                raise ValueError("supported_reference_must_not_have_rejection_reason")
        else:
            if any(
                value is not None
                for value in (
                    self.onset_index,
                    self.offset_index,
                    self.peak_index,
                    self.source_onset_index,
                    self.source_offset_index,
                    self.source_peak_index,
                )
            ):
                raise ValueError("non_supported_reference_cannot_supply_measurement_indices")
            _required_text(self.reason or "", "non_supported_reason")
        self._validate_peak_semantics()
        self._validate_association_shape()

    def _validate_peak_semantics(self) -> None:
        if self.peak_semantics == PeakSemantics.NOT_ANNOTATED and self.peak_index is not None:
            raise ValueError("unannotated_peak_cannot_have_index")
        if self.peak_semantics != PeakSemantics.NOT_ANNOTATED and self.peak_index is None:
            raise ValueError("peak_semantics_requires_explicit_peak_index")
        if self.wave_type != WaveType.QRS and self.peak_semantics in {
            PeakSemantics.GENERIC_QRS_COMPLEX_MARKER,
            PeakSemantics.ANATOMICAL_R,
            PeakSemantics.ANATOMICAL_Q,
            PeakSemantics.ANATOMICAL_S,
        }:
            raise ValueError("qrs_peak_semantics_used_for_non_qrs_wave")

    def _validate_coordinate_mapping(self) -> None:
        source_points = (self.source_onset_index, self.source_offset_index, self.source_peak_index)
        annotation_points = (self.onset_index, self.offset_index, self.peak_index)
        if self.coordinate_map is None:
            if self.signal_grid is not None or any(point is not None for point in source_points):
                raise ValueError("source_indices_require_explicit_coordinate_map")
            return
        if self.signal_grid is None:
            raise ValueError("coordinate_map_requires_signal_grid")
        if (
            self.coordinate_map.annotation_grid_id != self.grid.grid_id
            or self.coordinate_map.signal_grid_id != self.signal_grid.grid_id
        ):
            raise ValueError("coordinate_grid_mapping_mismatch")
        if self.decision != ReferenceDecision.SUPPORTED:
            return
        expected_points = tuple(
            None if point is None else self.coordinate_map.to_signal_index(point)
            for point in annotation_points
        )
        if source_points != expected_points:
            raise ValueError("source_sample_indices_do_not_match_explicit_mapping")
        for point in source_points:
            if point is not None and not self.signal_grid.contains(point):
                raise ValueError("source_endpoint_outside_signal_grid")

    def _validate_association_shape(self) -> None:
        if self.wave_type == WaveType.QRS:
            if (
                self.association_status != AssociationStatus.NOT_APPLICABLE
                or self.associated_qrs_annotation_id is not None
                or self.association_provenance is not None
            ):
                raise ValueError("qrs_reference_cannot_associate_to_qrs")
            return
        if self.association_status == AssociationStatus.ASSOCIATED:
            _required_text(self.associated_qrs_annotation_id or "", "associated_qrs_annotation_id")
            _required_text(self.association_provenance or "", "association_provenance")
            if self.review_status != ReviewStatus.ADJUDICATED:
                raise ValueError("associated_reference_requires_adjudication")
        elif self.associated_qrs_annotation_id is not None or self.association_provenance is not None:
            raise ValueError("unqualified_association_cannot_name_qrs")


def validate_reference_set(references: tuple[WaveReference, ...] | list[WaveReference]) -> None:
    """Validate uniqueness and explicit P/T-to-QRS links within a record set."""
    by_id: dict[str, WaveReference] = {}
    geometry: set[tuple[object, ...]] = set()
    for reference in references:
        if reference.annotation_id in by_id:
            raise ValueError("duplicate_annotation_id")
        by_id[reference.annotation_id] = reference
        if reference.decision == ReferenceDecision.SUPPORTED:
            key = (
                reference.dataset_id,
                reference.dataset_release,
                reference.record_id,
                reference.lead_id,
                reference.grid.grid_id,
                reference.wave_type,
                reference.onset_index,
                reference.offset_index,
                reference.peak_index,
            )
            if key in geometry:
                raise ValueError("duplicate_wave_annotation_geometry")
            geometry.add(key)
    for reference in references:
        if reference.association_status != AssociationStatus.ASSOCIATED:
            continue
        qrs = by_id.get(reference.associated_qrs_annotation_id)
        if qrs is None or qrs.wave_type != WaveType.QRS or qrs.decision != ReferenceDecision.SUPPORTED:
            raise ValueError("associated_qrs_reference_missing_or_unqualified")
        if (
            reference.dataset_id != qrs.dataset_id
            or reference.dataset_release != qrs.dataset_release
            or reference.record_id != qrs.record_id
            or reference.lead_id != qrs.lead_id
            or reference.grid.grid_id != qrs.grid.grid_id
            or reference.signal_grid is None
            or qrs.signal_grid is None
            or reference.signal_grid.grid_id != qrs.signal_grid.grid_id
            or reference.coordinate_map != qrs.coordinate_map
        ):
            raise ValueError("associated_reference_identity_mismatch")


def eligibility_reasons(reference: WaveReference, *, independent: bool = False) -> tuple[str, ...]:
    """Return explicit blockers without converting missing evidence to truth."""
    reasons: list[str] = []
    if reference.decision == ReferenceDecision.MISSING_REFERENCE:
        reasons.append("missing_reference")
    elif reference.decision != ReferenceDecision.SUPPORTED:
        reasons.append("reference_not_supported")
    if reference.review_status != ReviewStatus.ADJUDICATED:
        reasons.append("reference_not_adjudicated")
    if reference.annotation_source == AnnotationSource.UNKNOWN:
        reasons.append("annotation_source_unknown")
    if reference.grid.sample_rate_hz is None:
        reasons.append("sample_rate_unknown")
    if reference.grid.sample_count is None:
        reasons.append("sample_count_unknown")
    if reference.signal_grid is None:
        reasons.append("source_signal_grid_unknown")
    else:
        if reference.signal_grid.sample_rate_hz is None:
            reasons.append("source_sample_rate_unknown")
        if reference.signal_grid.sample_count is None:
            reasons.append("source_sample_count_unknown")
    if reference.decision == ReferenceDecision.SUPPORTED and (
        reference.source_onset_index is None
        or reference.source_offset_index is None
        or (reference.peak_index is not None and reference.source_peak_index is None)
    ):
        reasons.append("source_sample_index_unknown")
    if reference.coordinate_map is None:
        reasons.append("annotation_to_signal_mapping_unknown")
    elif reference.coordinate_map.annotation_grid_id != reference.grid.grid_id:
        reasons.append("annotation_grid_mapping_mismatch")
    if independent and reference.subject_group_id is None:
        reasons.append("subject_group_unknown")
    return tuple(reasons)


def same_beat_eligible(
    reference: WaveReference,
    references: tuple[WaveReference, ...] | list[WaveReference],
) -> bool:
    """A P/T interval pair needs an explicit adjudicated QRS association."""
    validate_reference_set(references)
    if reference not in references:
        return False
    qrs = next(
        (
            candidate
            for candidate in references
            if candidate.annotation_id == reference.associated_qrs_annotation_id
        ),
        None,
    )
    return (
        reference.wave_type in {WaveType.P, WaveType.T}
        and reference.association_status == AssociationStatus.ASSOCIATED
        and not eligibility_reasons(reference, independent=True)
        and qrs is not None
        and not eligibility_reasons(qrs, independent=True)
    )
