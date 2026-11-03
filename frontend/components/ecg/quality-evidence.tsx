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
  const artifactEvidence = evidence.artifacts.filter(
    (item) => item.status !== 'descriptive',
  );
  const observations = evidence.artifacts.filter(
    (item) => item.status === 'descriptive',
  );
  return (
    <div>
      <p>
        <strong>Assessment: {label(evidence.assessment_status)}</strong> ·{' '}
        {label(evidence.qualification)} · {evidence.method_version}
      </p>
      <p>
        Requested interval · Channel {evidence.channel} ·{' '}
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
        with descriptive assessment attempted;{' '}
        {evidence.coverage.excluded_samples.toLocaleString()} excluded.
        Individual indicators may be unavailable. Attempted assessment does not
        establish that the ECG is usable or clean.
      </p>
      <h4>Artifact evidence</h4>
      {artifactEvidence.length ? (
        <ul>
          {artifactEvidence.map((a, i) => (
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
      <h4>Localized descriptive observations</h4>
      <p>
        These comparisons are not artifact decisions and do not establish a
        cause.
      </p>
      {observations.length ? (
        <ul>
          {observations.map((a, i) => (
            <li key={`${a.category}:${a.start_sample}:${i}`}>
              <strong>{label(a.category)}</strong> ·{' '}
              {interval(a.start_sample, a.end_sample)} · descriptive.{' '}
              {a.evidence}
              {a.observed_value != null && (
                <> Value: {format(a.observed_value, 3)} (dimensionless).</>
              )}{' '}
              {a.limitations.join(' ')} Method: {a.method}.{' '}
              {a.sampling_constraints && (
                <>Applicability: {a.sampling_constraints}.</>
              )}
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
        <p>No localized descriptive observations reported.</p>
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
      {compact && (
        <>
          <h4>Descriptive spectral indicators by assessed interval</h4>
          <p>
            These ratios describe low-frequency and mains-band energy; they do
            not confirm artifacts. Physiological waveform content and
            acquisition conditions can affect them.
          </p>
          <ul>
            {evidence.windows.map((w) => (
              <li key={w.start_sample}>
                {interval(w.start_sample, w.end_sample)} · {label(w.status)}.{' '}
                {[
                  ['Baseline power ratio', 'baseline_wander_ratio'],
                  ['50 Hz power ratio', 'powerline_50_ratio'],
                  ['60 Hz power ratio', 'powerline_60_ratio'],
                ]
                  .map(
                    ([name, key]) =>
                      `${name}: ${w.sqis[key]?.available ? format(w.sqis[key].value, 3) : 'Unavailable'}`,
                  )
                  .join(' · ')}
              </li>
            ))}
          </ul>
        </>
      )}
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
