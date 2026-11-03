export type ExperimentalStatus = 'complete' | 'partial' | 'unavailable';

export type DelineationPoint = {
  sample_index: number | null;
  time_s: number | null;
  amplitudes: {
    raw: number | null;
    filtered: number | null;
    baseline: number | null;
    bandpass: number | null;
  };
  status: ExperimentalStatus;
  reason: string | null;
};

export type DelineationMeasurement = {
  value_ms: number | null;
  status: ExperimentalStatus;
  reasons: string[];
  endpoints: string[];
};

export type DelineationBeat = {
  beat_index: number;
  sample_index: number;
  time_s: number;
  span_id: string | null;
  status: ExperimentalStatus;
  landmarks: Record<
    | 'p_onset'
    | 'p_peak'
    | 'p_offset'
    | 'qrs_onset'
    | 'q_peak'
    | 'r_peak'
    | 's_peak'
    | 'qrs_offset'
    | 't_onset'
    | 't_peak'
    | 't_offset',
    DelineationPoint
  >;
  measurements: {
    pr_ms: DelineationMeasurement;
    qrs_duration_ms: DelineationMeasurement;
    qt_ms: DelineationMeasurement;
    p_duration_ms: DelineationMeasurement;
  };
};

export type DelineationSummary = {
  median_ms: number | null;
  qualified_beats: number;
  unavailable_beats: number;
  status: { status: ExperimentalStatus; reasons: string[] };
};

export type DelineationResult = {
  schema_version: number;
  experimental: true;
  clinically_validated: false;
  method: string;
  method_version: string;
  channel: string;
  sampling_rate: number;
  sampling_rate_source: string;
  time_mapping: string;
  region: {
    start: number;
    end: number;
    start_sample: number;
    end_sample: number;
  };
  coverage: {
    analysis_eligible_fraction: number | null;
    excluded_samples: number;
    requested_samples: number;
  };
  status: ExperimentalStatus;
  reasons: string[];
  beat_count: number;
  beats: DelineationBeat[];
  region_summary: {
    pr_ms: DelineationSummary;
    qrs_duration_ms: DelineationSummary;
    qt_ms: DelineationSummary;
    p_duration_ms: DelineationSummary;
  };
};
