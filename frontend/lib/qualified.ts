import type {
  Analysis,
  Recording,
  Segment,
  SignalData,
  HistoryRow,
} from '@/types/ecg';

// Explicit UI migration. API original fields retain their historical meaning;
// every primary UI consumer receives qualified values, with no raw fallback.
export function primaryAnalysis(a: Analysis): Analysis {
  const q = a.qualified;
  const original = a.original || {
    summary: a.summary,
    rhythm: a.rhythm,
    beats: a.beats,
    events: a.events,
    morphology: a.morphology,
  };
  if (q)
    return {
      ...a,
      original,
      summary: q.summary,
      rhythm: q.rhythm,
      beats: q.beats,
      events: q.events,
      morphology: q.morphology,
    };
  return {
    ...a,
    original,
    summary: {
      ...a.summary,
      beats: null,
      flags: null,
      mean_hr: null,
      min_hr: null,
      max_hr: null,
      mean_rr: null,
    },
    rhythm: {
      ...a.rhythm,
      mean_hr: null,
      median_hr: null,
      min_hr: null,
      max_hr: null,
      mean_rr: null,
      median_rr: null,
      sdrr: null,
      sdnn: null,
      rmssd: null,
      cv: null,
      rr_ms: [],
      rr_times: [],
      rr_valid: [],
      instantaneous_hr: [],
      valid_intervals: null,
      excluded_intervals: null,
      short_intervals: null,
      long_intervals: null,
    },
    beats: [],
    events: [],
    morphology: {
      ...a.morphology,
      complete_beats: null,
      mean_similarity: null,
      r_amplitude_sd: null,
    },
  };
}

export function primarySegment(s: Segment): Segment {
  const q = s.qualified;
  if (!q)
    return {
      ...s,
      beats: null,
      rhythm: primaryAnalysis({
        rhythm: s.rhythm,
        summary: {},
        morphology: {},
      } as Analysis).rhythm,
      events: [],
      r_peaks: [],
      mean_r_amplitude: null,
      morphology_similarity: null,
      interpretation:
        'Unavailable: legacy validity unknown. Reconfigure from the original source.',
    };
  return {
    ...s,
    beats: q.summary.beats,
    rhythm: q.rhythm,
    events: q.events,
    r_peaks: q.beats.map((b) => b.timestamp),
    mean_r_amplitude: q.mean_r_amplitude,
    morphology_similarity: q.morphology_similarity,
    interpretation: q.interpretation,
  };
}

export function primaryResponse(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(primaryResponse);
  if (!value || typeof value !== 'object') return value;
  if ('analysis' in value) {
    const r = value as Recording;
    return { ...r, analysis: primaryAnalysis(r.analysis) };
  }
  if ('qualified_summary' in value) {
    const r = value as HistoryRow;
    return { ...r, summary: r.qualified_summary };
  }
  if ('r_peaks' in value && 'rhythm' in value)
    return primarySegment(value as Segment);
  if ('sample_indices' in value) {
    const s = value as SignalData;
    return {
      ...s,
      filtered: s.qualified_filtered || s.times.map(() => null),
      baseline: s.qualified_baseline || s.times.map(() => null),
      bandpass: s.qualified_bandpass || s.times.map(() => null),
    };
  }
  if ('a' in value && 'b' in value)
    return { a: primaryResponse(value.a), b: primaryResponse(value.b) };
  return value;
}
