'use client';

import { format } from '@/lib/api';
import type {
  DelineationBeat,
  DelineationMeasurement,
  DelineationResult,
} from '@/types/delineation';

type Props = {
  enabled: boolean;
  loading: boolean;
  error: string;
  result: DelineationResult | null;
};

const measurementRows = [
  ['pr_ms', 'PR interval'],
  ['qrs_duration_ms', 'QRS duration'],
  ['qt_ms', 'QT interval'],
  ['p_duration_ms', 'P-wave duration'],
] as const;

const landmarkLabels: Record<string, string> = {
  insufficient_r_peaks_for_dwt_rate:
    'Not enough qualified R peaks in this observed span to estimate the DWT search scale.',
  insufficient_observed_context_at_span_boundary:
    'The beat is too close to an observed-span boundary for the method’s search window.',
  delineator_missing_landmark: 'The method did not return this landmark for this beat.',
  delineator_landmark_not_returned:
    'The selected delineation method did not return this landmark.',
  delineator_output_not_aligned_to_r_peaks:
    'Landmark output did not align safely with the existing R-peak list.',
  landmark_order_inconsistent:
    'The detected point order is inconsistent with this waveform landmark.',
  p_onset_after_p_peak: 'The estimated P-wave onset occurs after its peak, so the P-wave boundaries are unavailable.',
  p_peak_after_p_offset: 'The estimated P-wave peak occurs after its offset, so the P-wave boundaries are unavailable.',
  p_offset_after_qrs_onset: 'The estimated P-wave offset overlaps the QRS onset, so the P-wave boundaries are unavailable.',
  qrs_onset_after_r_peak: 'The estimated QRS onset occurs after the supplied R peak.',
  qrs_offset_before_r_peak: 'The estimated QRS offset occurs before the supplied R peak.',
  q_peak_before_qrs_onset: 'The estimated Q peak occurs before the QRS onset boundary.',
  q_peak_after_r_peak: 'The estimated Q peak occurs after the supplied R peak.',
  s_peak_before_r_peak: 'The estimated S peak occurs before the supplied R peak.',
  s_peak_after_qrs_offset: 'The estimated S peak occurs after the QRS offset boundary.',
  t_onset_before_qrs_offset: 'The estimated T-wave onset overlaps the QRS complex.',
  t_onset_after_t_peak: 'The estimated T-wave onset occurs after its peak, so the T-wave boundaries are unavailable.',
  t_peak_after_t_offset: 'The estimated T-wave peak occurs after its offset, so the T-wave boundaries are unavailable.',
  landmark_outside_observed_span:
    'The detected point falls outside the continuous observed signal span.',
  validity_provenance_unavailable:
    'This saved analysis has no sample-level validity provenance. Reconfigure the original source to enable qualified measurements.',
  no_qualified_beats_in_region: 'No qualified R peaks fall inside this region.',
  disjoint_segments_not_aggregated:
    'The selected region crosses separate observed spans, so no combined interval summary is reported.',
  some_beat_measurements_unavailable:
    'Some beat-level measurements lack one or more qualified endpoints.',
  some_waveform_landmarks_unavailable:
    'One or more experimental landmarks could not be qualified.',
  region_contains_disjoint_observed_spans:
    'The region contains disconnected observed spans. Beat results remain separate.',
  qualified_span_processing_unavailable:
    'The qualified signal span could not be processed.',
  qualified_r_peaks_unavailable:
    'Qualified R-peak inputs are unavailable for this saved analysis.',
  qualified_filtered_signal_unavailable:
    'The qualified filtered signal is unavailable for this saved analysis.',
  delineation_dependency_unavailable:
    'The configured NeuroKit2 delineation package is unavailable in this backend runtime.',
  nonpositive_interval_from_landmarks:
    'The required endpoints are not in a valid increasing order.',
  no_qualified_measurements: 'No complete beat-level measurements are available.',
  selected_region_contains_excluded_samples:
    'The region includes missing, invalid, interpolated, or unknown samples; affected measurements are excluded.',
};

function explain(reason: string) {
  return (
    landmarkLabels[reason] ||
    reason
      .replace(/^dwt_processing_failed:/, 'DWT processing failed: ')
      .replaceAll('_', ' ')
  );
}

function statusColor(status: string) {
  if (status === 'complete') return '#74d6ad';
  if (status === 'partial') return '#e3ba74';
  return '#d39494';
}

function MeasurementCell({ value }: { value: DelineationMeasurement }) {
  return (
    <span title={value.reasons.map(explain).join(' ')}>
      {value.value_ms === null ? 'Unavailable' : `${format(value.value_ms, 0)} ms`}
      {value.reasons.length > 0 && (
        <small style={{ display: 'block', color: 'var(--muted, #aab8b1)' }}>
          {explain(value.reasons[0])}
        </small>
      )}
    </span>
  );
}

function LandmarkCell({ beat, name }: { beat: DelineationBeat; name: string }) {
  const point = beat.landmarks[name as keyof DelineationBeat['landmarks']];
  return (
    <span title={point.reason ? explain(point.reason) : undefined}>
      {point.sample_index === null ? '—' : `${format(point.time_s, 3)} s`}
    </span>
  );
}

export function DelineationPanel({ enabled, loading, error, result }: Props) {
  if (!enabled) return null;

  return (
    <section
      className="panel"
      aria-label="Experimental waveform delineation"
      style={{ marginTop: 16, padding: 18, borderColor: 'rgba(130, 183, 157, .35)' }}
    >
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        <div>
          <h3 style={{ margin: 0 }}>Experimental waveform delineation</h3>
          <p className="muted" style={{ margin: '5px 0 0' }}>
            P/QRS/T landmarks and intervals · not clinically validated · not used by assistant findings
          </p>
        </div>
        {result && (
          <span
            style={{
              border: `1px solid ${statusColor(result.status)}`,
              borderRadius: 999,
              color: statusColor(result.status),
              fontSize: 12,
              padding: '4px 9px',
            }}
          >
            {result.status === 'complete'
              ? 'Qualified in region'
              : result.status === 'partial'
                ? 'Partial availability'
                : 'Unavailable'}
          </span>
        )}
      </div>

      {loading ? (
        <p className="muted" style={{ marginBottom: 0 }}>
          Computing experimental landmarks for the selected region…
        </p>
      ) : error ? (
        <p className="error" role="alert" style={{ marginBottom: 0 }}>
          Experimental delineation unavailable: {error}
        </p>
      ) : result ? (
        <>
          <p className="muted" style={{ margin: '13px 0 9px' }}>
            {result.method} v{result.method_version} · lead {result.channel} ·{' '}
            {format(result.sampling_rate, 2)} Hz ({result.sampling_rate_source}) ·{' '}
            {result.beat_count} qualified beats in {format(result.region.end - result.region.start, 2)} s
          </p>
          <p className="muted" style={{ margin: '0 0 12px', fontSize: 12 }}>
            Region medians use available beat-level values from one observed span. Missing endpoints remain unavailable; separate spans are not combined.
          </p>

          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 550 }}>
              <thead>
                <tr style={{ color: 'var(--muted, #aab8b1)', textAlign: 'left' }}>
                  <th style={{ padding: '7px 9px' }}>Measurement</th>
                  <th style={{ padding: '7px 9px' }}>Region median</th>
                  <th style={{ padding: '7px 9px' }}>Qualified beats</th>
                  <th style={{ padding: '7px 9px' }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {measurementRows.map(([key, label]) => {
                  const summary = result.region_summary[key];
                  const status = summary.status.status;
                  return (
                    <tr key={key} style={{ borderTop: '1px solid rgba(158, 184, 171, .15)' }}>
                      <th scope="row" style={{ padding: '8px 9px', fontWeight: 500, textAlign: 'left' }}>
                        {label}
                      </th>
                      <td style={{ padding: '8px 9px' }}>
                        {summary.median_ms === null ? (
                          <span
                            title={summary.status.reasons.map(explain).join(' ')}
                            style={{ color: statusColor(status) }}
                          >
                            Unavailable
                            {summary.status.reasons[0] && (
                              <small style={{ display: 'block', color: 'var(--muted, #aab8b1)' }}>
                                {explain(summary.status.reasons[0])}
                              </small>
                            )}
                          </span>
                        ) : (
                          `${format(summary.median_ms, 0)} ms`
                        )}
                      </td>
                      <td style={{ padding: '8px 9px' }}>
                        {summary.qualified_beats}/{result.beat_count}
                      </td>
                      <td style={{ padding: '8px 9px', color: statusColor(status) }}>
                        {status}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {result.reasons.length > 0 && (
            <ul className="muted" style={{ margin: '10px 0', paddingLeft: 20 }}>
              {result.reasons.slice(0, 5).map((reason) => (
                <li key={reason}>{explain(reason)}</li>
              ))}
            </ul>
          )}

          <details style={{ marginTop: 10 }}>
            <summary style={{ cursor: 'pointer' }}>
              Beat-level landmarks and measurements ({result.beat_count})
            </summary>
            {result.beat_count === 0 ? (
              <p className="muted">No beat-level results are available for this region.</p>
            ) : (
              <div style={{ overflowX: 'auto', marginTop: 8 }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 950 }}>
                  <thead>
                    <tr style={{ color: 'var(--muted, #aab8b1)', textAlign: 'left' }}>
                      {['Beat', 'P onset', 'QRS onset', 'QRS offset', 'T offset', 'PR', 'QRS', 'QT', 'P duration'].map((label) => (
                        <th key={label} style={{ padding: '6px 8px' }}>{label}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {result.beats.slice(0, 60).map((beat) => (
                      <tr key={`${beat.span_id}:${beat.beat_index}`} style={{ borderTop: '1px solid rgba(158, 184, 171, .15)' }}>
                        <th scope="row" style={{ padding: '7px 8px', fontWeight: 500, textAlign: 'left' }}>
                          {beat.beat_index}
                        </th>
                        <td style={{ padding: '7px 8px' }}><LandmarkCell beat={beat} name="p_onset" /></td>
                        <td style={{ padding: '7px 8px' }}><LandmarkCell beat={beat} name="qrs_onset" /></td>
                        <td style={{ padding: '7px 8px' }}><LandmarkCell beat={beat} name="qrs_offset" /></td>
                        <td style={{ padding: '7px 8px' }}><LandmarkCell beat={beat} name="t_offset" /></td>
                        <td style={{ padding: '7px 8px' }}><MeasurementCell value={beat.measurements.pr_ms} /></td>
                        <td style={{ padding: '7px 8px' }}><MeasurementCell value={beat.measurements.qrs_duration_ms} /></td>
                        <td style={{ padding: '7px 8px' }}><MeasurementCell value={beat.measurements.qt_ms} /></td>
                        <td style={{ padding: '7px 8px' }}><MeasurementCell value={beat.measurements.p_duration_ms} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {result.beat_count > 60 && (
                  <p className="muted">Showing the first 60 beats in this selected region.</p>
                )}
              </div>
            )}
          </details>
        </>
      ) : (
        <p className="muted" style={{ marginBottom: 0 }}>
          Select a region or wait for its experimental results.
        </p>
      )}
    </section>
  );
}
