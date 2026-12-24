from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class MeasurementStatus(Model):
    status: Literal["complete", "partial", "unavailable"]
    reasons: list[str] = []


class ValidityInterval(Model):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    state: Literal["observed", "interpolated", "missing", "invalid", "unknown"]
    source_state: Literal["observed", "interpolated", "missing", "invalid", "unknown"]


class DataValidity(Model):
    schema_version: int = 1
    channel: str
    samples: int = Field(ge=0)
    provenance: Literal["source", "legacy_unknown"] = "source"
    intervals: list[ValidityInterval]

    @model_validator(mode="after")
    def partition(self):
        cursor = 0
        for interval in self.intervals:
            if interval.start != cursor or interval.end <= cursor:
                raise ValueError("Validity intervals must partition the source sample grid.")
            if interval.state == "observed" and interval.source_state != "observed":
                raise ValueError("Excluded source provenance cannot become observed.")
            cursor = interval.end
        if cursor != self.samples:
            raise ValueError("Validity intervals must cover all source samples.")
        return self


class DataCoverage(Model):
    channel: str
    provenance: str
    start_sample: int
    end_sample: int
    requested_samples: int
    requested_duration: float
    sample_duration: float
    counts: dict[str, int]
    durations: dict[str, float]
    source_counts: dict[str, int]
    analysis_eligible_samples: int
    analysis_eligible_duration: float
    analysis_eligible_fraction: float | None
    excluded_samples: int
    excluded_duration: float
    excluded_intervals: int


class EligibleSpan(Model):
    source_state: Literal["observed"] = "observed"
    id: str
    channel: str
    start: int
    end: int
    start_time: float
    end_time: float
    status: Literal["complete", "unavailable"] = "complete"
    reasons: list[str] = []
    detail: str | None = None


class ProcessingConfig(Model):
    bandpass_enabled: bool = True
    lowcut: float = Field(0.5, ge=0.05)
    highcut: float = Field(40, gt=0)
    filter_order: int = Field(4, ge=1, le=8)
    notch_enabled: bool = False
    notch_frequency: Literal[50, 60] = 50
    baseline_removal: bool = True
    r_peak_algorithm: Literal["pan_tompkins"] = "pan_tompkins"

    @model_validator(mode="after")
    def cutoff_order(self):
        if self.lowcut >= self.highcut:
            raise ValueError("High-pass cutoff must be below the low-pass cutoff.")
        return self


class ImportConfiguration(Model):
    signal_column: str = Field(min_length=1)
    time_column: str | None = None
    sampling_rate: float = Field(ge=50, le=10000)
    override_sampling_rate: bool = False
    time_unit: Literal["s", "ms", "us"] | None = None
    units: Literal["mV", "µV", "V", "ADC counts", "Unknown"] = "Unknown"
    adc_mv_per_count: float | None = Field(None, gt=0)
    adc_offset: float = 0


class ImportRequest(ImportConfiguration):
    upload_id: str


class ConfirmedImport(Model):
    source_validity: DataValidity | None = None
    selected_signal_column: str
    selected_time_column: str | None
    sampling_rate: float
    sampling_rate_source: Literal["timestamp_detected", "file_metadata", "user_entered"]
    signal_units: str
    time_units: str | None
    adc_mv_per_count: float | None = None
    adc_offset: float = 0
    timestamp_duration: float | None = None
    duration: float


class Region(Model):
    start: float = Field(ge=0)
    end: float = Field(gt=0)

    @model_validator(mode="after")
    def ordered(self):
        if self.end <= self.start:
            raise ValueError("Segment end must be later than its start.")
        return self


class Annotation(Region):
    title: str = Field(min_length=1, max_length=120)
    notes: str = Field(default="", max_length=2000)
    category: Literal["Observation", "Artifact", "Beat", "Rhythm", "Important", "Custom"] = "Observation"


class CompareRequest(Model):
    a: Region
    b: Region


class SavedRegion(Region):
    slot: Literal["a", "b"]


class FilterRequest(Model):
    recording_id: str
    config: ProcessingConfig


class RenameRequest(Model):
    filename: str = Field(min_length=1, max_length=160)


class AssistantRequest(Model):
    message: str = Field(min_length=1, max_length=2000)
    segment: Region | None = None
    beat_index: int | None = Field(None, ge=1)
    compare: CompareRequest | None = None
    demo_mode: bool = False


class RhythmMetrics(Model):
    mean_hr: float | None = None
    median_hr: float | None = None
    min_hr: float | None = None
    max_hr: float | None = None
    mean_rr: float | None = None
    median_rr: float | None = None
    sdrr: float | None = None
    sdnn: float | None = None
    rmssd: float | None = None
    cv: float | None = None
    valid_intervals: int | None = 0
    excluded_intervals: int | None = 0
    short_intervals: int | None = 0
    long_intervals: int | None = 0
    rr_ms: list[float] = []
    rr_times: list[float] = []
    rr_valid: list[bool] = []
    instantaneous_hr: list[float | None] = []


class QualityConfig(Model):
    window_seconds: float = Field(10, ge=5, le=10)
    powerline_frequency: Literal[50, 60] | None = None
    amplitude_resolution: float | None = Field(None, gt=0)
    acquisition_min: float | None = None
    acquisition_max: float | None = None

    @model_validator(mode="after")
    def rails(self):
        if (self.acquisition_min is None) != (self.acquisition_max is None):
            raise ValueError("Supply both acquisition limits or neither.")
        if self.acquisition_min is not None and self.acquisition_min >= self.acquisition_max:
            raise ValueError("The acquisition minimum must be below its maximum.")
        return self


class QualityFeature(Model):
    value: float | None = None
    available: bool = False
    method: str
    notes: list[str] = []
    components: dict[str, Any] = {}


class SignalValidity(Model):
    status: str = "not_assessed"
    reasons: list[str] = []
    samples: int = 0
    finite_samples: int = 0
    finite_fraction: float = 0


class StagedQuality(Model):
    validity: SignalValidity = SignalValidity()
    assessment_status: str = "not_assessed"
    assessment_reasons: list[str] = []
    stage_a: dict[str, Any] | None = None
    qdb_quality: dict[str, Any] | None = None
    severe_noise: dict[str, Any] | None = None
    review_status: str = "unavailable"
    qdb_quality_class: Literal[1, 2, 3] | None = None
    qdb_class_probabilities: dict[str, float] | None = None
    qdb_status: str = "unavailable"
    challenge2017_noise_probability: float | None = None
    challenge2017_noise_threshold: float | None = None
    challenge2017_noise_flag: bool | None = None
    severe_noise_status: str = "unavailable"
    combined_review_status: str = "unavailable"


class SevereNoiseRegion(Model):
    start: float
    end: float
    probability: float | None = None
    threshold: float | None = None
    flagged: bool | None = None
    status: str = "unavailable"
    note: str = "Severe-noise check unavailable."
    validity: SignalValidity = SignalValidity()
    assessment_status: str = "not_assessed"
    assessment_reasons: list[str] = []


class QualityWindow(StagedQuality):
    start: float
    end: float
    samples: int
    features: dict[str, QualityFeature]
    quality_probability: float | None = None
    classification: str = "unavailable"
    reasons: list[str] = []
    model_status: str = "uncalibrated"
    # Nullable aliases for older API consumers. No legacy point score survives.
    score: float | None = None
    label: str = "Quality model not calibrated"
    severe_noise_region_start: float | None = None
    severe_noise_region_end: float | None = None


class Quality(StagedQuality):
    schema_version: int = 4
    historical_schema_version: int | None = None
    provenance_status: str = "current_analysis"
    assessment_coverage_fraction: float = 0
    feature_version: str = "ecg-sqi-v2.0"
    assessment: str = "input"
    config: QualityConfig = QualityConfig()
    features: dict[str, QualityFeature] = {}
    windows: list[QualityWindow] = []
    qdb_windows: list[QualityWindow] = []
    severe_noise_regions: list[SevereNoiseRegion] = []
    severe_noise_analyzed_regions: int = 0
    severe_noise_flagged_regions: int = 0
    severe_noise_flagged_fraction: float | None = None
    severe_noise_limited_regions: int = 0
    research_status: str = "Research / Experimental"
    quality_probability: float | None = None
    classification: str = "unavailable"
    model_status: str = "uncalibrated"
    model_metadata: dict[str, Any] = {}
    reasons: list[str] = []
    amplitude_check_available: bool = False
    coverage_fraction: float = 0
    method: str = "Windowed input SQIs; no hand-weighted score. Application calibration is unavailable."
    score: float | None = None
    label: str = "Quality model not calibrated"
    # Deprecated fields retained as null for API migration, never used in inference.
    baseline_ratio: float | None = None
    hf_ratio: float | None = None
    clipping_fraction: float | None = None
    flat_fraction: float | None = None
    extreme_amplitude_fraction: float | None = None
    motion_artifact_likelihood: float | None = None
    peak_consistency: float | None = None


class Beat(Model):
    channel: str | None = None
    span_id: str | None = None
    measurement_status: dict[str, MeasurementStatus] = {}
    index: int
    sample: int
    timestamp: float
    r_amplitude: float
    previous_rr: float | None = None
    next_rr: float | None = None
    instantaneous_hr: float | None = None
    morphology_similarity: float | None = None
    qrs_width_ms: float | None = None
    q_location: float | None = None
    s_location: float | None = None
    p_location: float | None = None
    t_location: float | None = None
    estimated_beat_duration: float | None = None
    flags: list[str] = []


class Event(Model):
    measurement_status: MeasurementStatus | None = None
    id: str
    type: str
    start_time: float
    end_time: float
    severity: Literal["info", "review", "warning"]
    confidence: str
    description: str
    measurements: dict[str, Any]


class Summary(Model):
    duration: float
    sampling_rate: float
    samples: int
    beats: int | None
    mean_hr: float | None
    min_hr: float | None
    max_hr: float | None
    mean_rr: float | None
    quality_score: float | None
    quality_label: str
    flags: int | None


class QualifiedMeasurements(Model):
    schema_version: int = 1
    coverage: DataCoverage
    spans: list[EligibleSpan]
    summary: Summary
    rhythm: RhythmMetrics
    beats: list[Beat]
    events: list[Event]
    morphology: dict[str, Any]
    measurement_status: dict[str, MeasurementStatus]
    rr_span_ids: list[str]
    rr_exclusions: dict[str, int]
    mean_r_amplitude: float | None = None
    morphology_similarity: float | None = None
    interpretation: str


class Analysis(Model):
    measurement_schema_version: int = 2
    data_validity: DataValidity | None = None
    qualified: QualifiedMeasurements | None = None
    import_configuration: ConfirmedImport | None = None
    summary: Summary
    rhythm: RhythmMetrics
    quality: Quality
    beats: list[Beat]
    events: list[Event]
    morphology: dict[str, Any]
    processing_config: ProcessingConfig
    revision: str
    warnings: list[str]
    debug: dict[str, Any]
    classifier: dict[str, Any] = {"status": "Not configured", "results": []}


class Recording(Model):
    import_configuration: ConfirmedImport | None = None
    id: str
    filename: str
    created_at: str
    units: str
    source_units: str
    source: str
    status: str
    analysis: Analysis
    annotations: list[dict[str, Any]] = []
    regions: dict[str, Any] = {}


class Segment(Region):
    qualified: QualifiedMeasurements | None = None
    duration: float
    beats: int
    rhythm: RhythmMetrics
    quality: Quality
    events: list[Event]
    r_peaks: list[float]
    morphology_similarity: float | None
    mean_r_amplitude: float | None
    interpretation: str


class AssistantContext(Model):
    data_coverage: DataCoverage | None = None
    measurement_status: dict[str, MeasurementStatus] = {}
    rr_exclusions: dict[str, int] = {}
    recording_id: str
    revision: str
    recording_summary: Summary
    units: str
    processing_config: ProcessingConfig
    signal_quality: dict[str, Any]
    rhythm_metrics: dict[str, Any]
    selected_segment: dict[str, Any] | None
    selected_beat: Beat | None
    comparison: dict[str, Any] | None
    relevant_events: list[Event]
    morphology_metrics: dict[str, Any]
    classifier_results: dict[str, Any]
    context_limits: str


class AssistantEvidenceProvenance(Model):
    schema_version: Literal[1] = 1
    recording_revision: str
    measurement_schema_version: Literal[2] = 2
    scope: dict[str, Any]
    context_sha256: str
    context_storage: Literal["hash_only"] = "hash_only"
    replayability: Literal["requires_revision_and_matching_context_builder"] = (
        "requires_revision_and_matching_context_builder"
    )
    coverage_summaries: list[dict[str, Any]] = []
    provider: str
    adapter: str
    model: str | None = None
    system_prompt_sha256: str | None = None
    model_response_received: bool = False
    created_at: str


class AssistantResponse(Model):
    answer: str
    answer_kind: Literal["recording", "education", "clarification", "conversation"] | None = None
    confidence: str = "limited"
    referenced_regions: list[dict[str, Any]] = []
    referenced_beats: list[int] = []
    limitations: list[str] = []
    provider: str
    context: AssistantContext | None = None
    evidence_provenance: AssistantEvidenceProvenance | None = None
