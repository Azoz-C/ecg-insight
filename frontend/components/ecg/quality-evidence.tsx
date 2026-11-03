'use client';
import { format, timeLabel } from '@/lib/api';
import type { QualityEvidence, Region } from '@/types/ecg';

type Props = {
  evidence: QualityEvidence | null;
  loading: boolean;
  error: string;
  onRegion?: (region: Region) => void;
  compact?: boolean;
};
const label = (value: string) => value.replaceAll('_', ' ');
export function QualityEvidencePanel({
  evidence,
  loading,
  error,
  onRegion,
  compact = false,
}: Props) {
  if (loading) return <output>Loading quality evidence…</output>;
  if (error || !evidence)
    return (
      <output>Quality evidence unavailable{error ? `: ${error}` : '.'}</output>
    );
  const fs = evidence.sampling_rate;
  const interval = (start: number, end: number) =>
    `${timeLabel(start / fs)}–${timeLabel(end / fs)}`;
  return (
    <div>
      <p>
        <strong>Assessment: {label(evidence.assessment_status)}</strong> ·{' '}
        {label(evidence.qualification)} · {evidence.method_version}
      </p>
      <p>
        Channel {evidence.channel} ·{' '}
        {interval(evidence.start_sample, evidence.end_sample)} · revision{' '}
        {evidence.revision}
      </p>
      <p>
        QRS usability: {label(evidence.qrs_usability)}. Morphology usability:{' '}
        {label(evidence.morphology_usability)}.
      </p>
      <p>
        Coverage: {evidence.coverage.assessed_samples.toLocaleString()} of{' '}
        {evidence.coverage.requested_samples.toLocaleString()} requested samples
        assessed; {evidence.coverage.excluded_samples.toLocaleString()}{' '}
        excluded. Assessment indicates descriptive features were computed, not
        that the ECG is usable or clean.
      </p>
      <h4>Artifact evidence</h4>
      {evidence.artifacts.length ? (
        <ul>
          {evidence.artifacts.map((a, i) => (
            <li key={`${a.category}:${a.start_sample}:${i}`}>
              <strong>{label(a.category)}</strong> ·{' '}
              {interval(a.start_sample, a.end_sample)} · {label(a.status)}.{' '}
              {a.evidence} {a.limitations.join(' ')} Method: {a.method}.
              {onRegion && (
                <button
                  type="button"
                  className="text-button"
                  onClick={() =>
                    onRegion({
                      start: a.start_sample / fs,
                      end: a.end_sample / fs,
                    })
                  }
                >
                  Inspect interval
                </button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p>
          No artifact evidence reported. This does not establish absence of
          interference.
        </p>
      )}
      <h4>Excluded regions</h4>
      {evidence.excluded_regions.length ? (
        <ul>
          {evidence.excluded_regions.map((r, i) => (
            <li key={`${r.start_sample}:${i}`}>
              {interval(r.start_sample, r.end_sample)} · {label(r.state)}
            </li>
          ))}
        </ul>
      ) : (
        <p>No excluded regions reported.</p>
      )}
      <p className="muted">{evidence.limitations.join(' ')}</p>
      {!compact && (
        <>
          <h4>Evidence windows</h4>
          <p className="muted">
            Select a window to inspect it on the waveform. Boundaries use
            original samples; end is exclusive.
          </p>
          <div className="quality-grid">
            {evidence.windows.map((w) => (
              <button
                type="button"
                className="quality-item"
                style={{ textAlign: 'left' }}
                key={w.start_sample}
                onClick={() =>
                  onRegion?.({
                    start: w.start_sample / fs,
                    end: w.end_sample / fs,
                  })
                }
                aria-label={`Inspect ${label(w.status)} window ${interval(w.start_sample, w.end_sample)}`}
              >
                <strong>{interval(w.start_sample, w.end_sample)}</strong>
                <p>{label(w.status)}</p>
                {w.reasons.map((reason) => (
                  <p key={reason}>{label(reason)}</p>
                ))}
                {Object.entries(w.sqis).map(([name, feature]) => (
                  <p key={name}>
                    {label(name)}:{' '}
                    {feature.available
                      ? format(feature.value, 3)
                      : 'Unavailable'}
                  </p>
                ))}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
