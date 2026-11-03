export type Region = { start: number; end: number };
export type ProcessingConfig = {
  bandpass_enabled: boolean;
  lowcut: number;
  highcut: number;
  filter_order: number;
  notch_enabled: boolean;
  notch_frequency: 50 | 60;
  baseline_removal: boolean;
  r_peak_algorithm: 'pan_tompkins';
};
export type Rhythm = {
  mean_hr: number | null;
  median_hr: number | null;
  min_hr: number | null;
  max_hr: number | null;
  mean_rr: number | null;
  median_rr: number | null;
  sdrr: number | null;
  sdnn: number | null;
  rmssd: number | null;
  cv: number | null;
  valid_intervals: number | null;
  excluded_intervals: number | null;
  short_intervals: number | null;
  long_intervals: number | null;
  rr_ms: number[];
  rr_times: number[];
  rr_valid: boolean[];
  instantaneous_hr: (number | null)[];
};
export type QualityFeature = {
  value: number | null;
  available: boolean;
  method: string;
  notes: string[];
  components: Record<string, unknown>;
};
export type QualityConfig = {
  window_seconds: number;
  powerline_frequency: 50 | 60 | null;
  amplitude_resolution: number | null;
  acquisition_min: number | null;
  acquisition_max: number | null;
};
export type StagedQuality = {
  validity: {
    status: string;
    reasons: string[];
    samples: number;
    finite_samples: number;
    finite_fraction: number;
  };
  assessment_status: string;
  assessment_reasons: string[];
  stage_a: Record<string, unknown> | null;
  qdb_quality?: {
    class: 1 | 2 | 3;
    probabilities: Record<string, number>;
  } | null;
  severe_noise?: {
    probability: number | null;
    threshold: number | null;
    flagged: boolean | null;
    model: string;
    status: string;
    regions_analyzed?: number;
    regions_flagged?: number;
  } | null;
  review_status?: string;
  qdb_quality_class: 1 | 2 | 3 | null;
  qdb_class_probabilities: Record<string, number> | null;
  qdb_status: string;
  challenge2017_noise_probability: number | null;
  challenge2017_noise_threshold: number | null;
  challenge2017_noise_flag: boolean | null;
  severe_noise_status: string;
  combined_review_status: string;
};
export type SevereNoiseRegion = Region & {
  probability: number | null;
  threshold: number | null;
  flagged: boolean | null;
  status: string;
  note: string;
};
export type QualityWindow = Region &
  StagedQuality & {
    samples: number;
    features: Record<string, QualityFeature>;
    quality_probability: number | null;
    classification: string;
    reasons: string[];
    model_status: string;
    score: number | null;
    label: string;
    severe_noise_region_start: number | null;
    severe_noise_region_end: number | null;
  };
export type Quality = StagedQuality & {
  provenance_status: string;
  historical_schema_version: number | null;
  assessment_coverage_fraction: number;
  schema_version: number;
  feature_version: string;
  assessment: string;
  config: QualityConfig;
  features: Record<string, QualityFeature>;
  windows: QualityWindow[];
  qdb_windows: QualityWindow[];
  severe_noise_regions: SevereNoiseRegion[];
  severe_noise_analyzed_regions: number;
  severe_noise_flagged_regions: number;
  severe_noise_flagged_fraction: number | null;
  severe_noise_limited_regions: number;
  research_status: string;
  quality_probability: number | null;
  classification: string;
  model_status: string;
  model_metadata: Record<string, unknown>;
  reasons: string[];
  amplitude_check_available: boolean;
  coverage_fraction: number;
  method: string;
  score: number | null;
  label: string;
};
export type Beat = {
  channel?: string;
  span_id?: string;
  measurement_status?: Record<string, MeasurementStatus>;
  index: number;
  sample: number;
  timestamp: number;
  r_amplitude: number;
  previous_rr: number | null;
  next_rr: number | null;
  instantaneous_hr: number | null;
  morphology_similarity: number | null;
  qrs_width_ms: number | null;
  flags: string[];
};
export type ECGEvent = {
  measurement_status?: MeasurementStatus;
  id: string;
  type: string;
  start_time: number;
  end_time: number;
  severity: 'info' | 'review' | 'warning';
  confidence: string;
  description: string;
  measurements: Record<string, number | string>;
};
export type Summary = {
  duration: number;
  sampling_rate: number;
  samples: number;
  beats: number | null;
  mean_hr: number | null;
  min_hr: number | null;
  max_hr: number | null;
  mean_rr: number | null;
  quality_score: number | null;
  quality_label: string;
  flags: number | null;
};
export type Analysis = {
  qualified?: QualifiedMeasurements | null;
  original?: Pick<
    Analysis,
    'summary' | 'rhythm' | 'beats' | 'events' | 'morphology'
  >;
  summary: Summary;
  rhythm: Rhythm;
  quality: Quality;
  beats: Beat[];
  events: ECGEvent[];
  morphology: {
    complete_beats: number | null;
    mean_similarity: number | null;
    r_amplitude_sd: number | null;
    landmarks_status: string;
    method: string;
  };
  processing_config: ProcessingConfig;
  revision: string;
  warnings: string[];
  debug: {
    latency_ms: number;
    coefficients: Record<string, number[] | number[][]>;
    detector: {
      algorithm: string;
      thresholds: { start: number; threshold: number }[];
    };
    raw_statistics: Record<string, number>;
  };
  classifier: { status: string; results: unknown[] };
};
export type Annotation = Region & {
  id: string;
  title: string;
  notes: string;
  category: string;
};
export type Recording = {
  import_configuration: ConfirmedImport | null;
  id: string;
  filename: string;
  created_at: string;
  units: string;
  source_units: string;
  source: string;
  status: string;
  analysis: Analysis;
  annotations: Annotation[];
  regions: { selected?: Region; a?: Region; b?: Region };
};
export type HistoryRow = Omit<
  Recording,
  | 'analysis'
  | 'annotations'
  | 'regions'
  | 'source_units'
  | 'import_configuration'
> & {
  summary: Summary;
  qualified_summary?: Summary;
  data_coverage?: DataCoverage;
  measurement_status?: Record<string, MeasurementStatus>;
};
export type SignalData = {
  data_coverage?: DataCoverage;
  times: number[];
  raw: (number | null)[];
  filtered: (number | null)[];
  baseline: (number | null)[];
  bandpass: (number | null)[];
  qualified_filtered?: (number | null)[];
  qualified_baseline?: (number | null)[];
  qualified_bandpass?: (number | null)[];
  sample_indices: number[];
  original_samples: number;
  displayed_samples: number;
  revision: string;
};
export type Segment = Region & {
  qualified?: QualifiedMeasurements | null;
  duration: number;
  beats: number | null;
  rhythm: Rhythm;
  quality: Quality;
  events: ECGEvent[];
  r_peaks: number[];
  morphology_similarity: number | null;
  mean_r_amplitude: number | null;
  interpretation: string;
};
export type BeatWindow = {
  beat: Beat;
  time: number[];
  signal: number[];
  template: number[];
  template_time: number[];
};
export type AssistantResponse = {
  answer: string;
  confidence: string;
  provider: string;
  referenced_regions: (Region & { label: string })[];
  referenced_beats: number[];
  limitations: string[];
  context?: Record<string, unknown>;
  evidence_provenance?: AssistantEvidenceProvenance;
};
export type AssistantEvidenceProvenance = {
  schema_version: 1;
  recording_revision: string;
  measurement_schema_version: 2;
  scope: Record<string, unknown>;
  context_sha256: string;
  context_storage: 'hash_only';
  replayability: 'requires_revision_and_matching_context_builder';
  coverage_summaries: {
    scope: string;
    provenance: string;
    analysis_eligible_fraction: number | null;
    excluded_duration: number | null;
    measurement_status: Record<string, { status: string; reasons: string[] }>;
  }[];
  provider: string;
  adapter: string;
  model: string | null;
  system_prompt_sha256: string | null;
  model_response_received: boolean;
  created_at: string;
};
export type ChatTurn = {
  message?: string;
  response?: AssistantResponse;
  role?: string;
  content?: string;
  references?: { revision?: string; [key: string]: unknown };
  created_at?: string;
};
export type UploadInspection = {
  upload_id: string;
  filename: string;
  rows: number;
  columns: string[];
  numeric_columns: string[];
  suggested_time_column: string | null;
  suggested_signal_column: string | null;
  suggested_time_unit: string | null;
  estimated_sampling_rate: number | null;
  preview: Record<string, unknown>[];
  column_details: ColumnInspection[];
};
export type ConfirmedImport = {
  selected_signal_column: string;
  selected_time_column: string | null;
  sampling_rate: number;
  sampling_rate_source: 'timestamp_detected' | 'file_metadata' | 'user_entered';
  signal_units: string;
  time_units: string | null;
  adc_mv_per_count: number | null;
  adc_offset: number;
  duration: number;
  timestamp_duration: number | null;
};
export type ColumnInspection = {
  name: string;
  numeric: boolean;
  numeric_samples: number;
  missing_values: number;
  nonnumeric_values: number;
  minimum: number | null;
  maximum: number | null;
  monotonic: boolean;
  duplicate_timestamps: number;
  median_interval: number | null;
  irregularity: number | null;
  timestamp_span: number | null;
  suggested_time_unit: string | null;
  time_candidate: boolean;
  warnings: string[];
  preview_indices: number[];
  preview_values: (number | null)[];
};
export type Mode =
  | 'Filtered'
  | 'Raw'
  | 'Overlay'
  | 'Detected beats'
  | 'Annotated'
  | 'Baseline'
  | 'Band-pass';

export type MeasurementStatus = {
  status: 'complete' | 'partial' | 'unavailable';
  reasons: string[];
};
export type DataCoverage = {
  channel: string;
  provenance: string;
  start_sample: number;
  end_sample: number;
  requested_samples: number;
  requested_duration: number;
  sample_duration: number;
  counts: Record<string, number>;
  durations: Record<string, number>;
  source_counts: Record<string, number>;
  analysis_eligible_samples: number;
  analysis_eligible_duration: number;
  analysis_eligible_fraction: number | null;
  excluded_samples: number;
  excluded_duration: number;
  excluded_intervals: number;
};
export type QualifiedMeasurements = {
  schema_version: number;
  coverage: DataCoverage;
  summary: Summary;
  rhythm: Rhythm;
  beats: Beat[];
  events: ECGEvent[];
  morphology: Analysis['morphology'];
  measurement_status: Record<string, MeasurementStatus>;
  rr_span_ids: string[];
  rr_exclusions: Record<string, number>;
  spans: {
    id: string;
    channel: string;
    start: number;
    end: number;
    status: string;
    reasons: string[];
  }[];
  mean_r_amplitude: number | null;
  morphology_similarity: number | null;
  interpretation: string;
};
export type EvidenceInterval = { start_sample: number; end_sample: number };
export type QualityEvidence = {
  schema_version: number;
  recording_id: string;
  revision: string;
  channel: string;
  sampling_rate: number;
  start_sample: number;
  end_sample: number;
  method_version: string;
  qualification: string;
  assessment_status: string;
  qrs_usability: string;
  morphology_usability: string;
  windows: (EvidenceInterval & {
    status: 'assessed' | 'unassessed' | 'signal_invalid' | 'excluded';
    stage0_status:
      | 'available'
      | 'signal_invalid'
      | 'unsupported_input'
      | 'insufficient_evidence';
    analysis_start_sample: number;
    analysis_end_sample: number;
    reasons: string[];
    sqis: Record<string, QualityFeature>;
  })[];
  artifacts: (EvidenceInterval & {
    category: string;
    status: 'candidate' | 'observed' | 'descriptive';
    observed_value?: number | null;
    reason_code?: string | null;
    sampling_constraints?: string | null;
    evidence: string;
    method: string;
    limitations: string[];
  })[];
  excluded_regions: (EvidenceInterval & { state: string })[];
  coverage: {
    requested_samples: number;
    observed_samples: number;
    excluded_samples: number;
    assessed_samples: number;
  };
  limitations: string[];
};
