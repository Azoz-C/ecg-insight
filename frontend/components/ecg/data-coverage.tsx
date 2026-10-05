import type { DataCoverage, QualifiedMeasurements } from '@/types/ecg';
import { format } from '@/lib/api';

export function DataCoverageNotice({
  value,
  coverage,
}: {
  value?: QualifiedMeasurements | null;
  coverage?: DataCoverage | null;
}) {
  const c = coverage || value?.coverage;
  if (!c)
    return (
      <p className="warning-note" data-testid="data-coverage">
        Data coverage unknown — legacy validity unknown. Reconfigure from the
        original source.
      </p>
    );
  return (
    <div className="warning-note" data-testid="data-coverage">
      <strong>
        Data coverage:{' '}
        {c.analysis_eligible_fraction === null
          ? 'Unknown'
          : `${format(c.analysis_eligible_fraction * 100, 2)}%`}
      </strong>
      {' · '}
      {c.channel}
      {' · '}
      {c.analysis_eligible_samples.toLocaleString()} /{' '}
      {c.requested_samples.toLocaleString()} observed samples
      {' · '}
      {format(c.excluded_duration, 3)} s excluded in {c.excluded_intervals}{' '}
      intervals.
      <div>
        Missing: {c.counts.missing || 0}; interpolated:{' '}
        {c.counts.interpolated || 0}; invalid: {c.counts.invalid || 0} samples.
        All are excluded from qualified measurements. Data availability is
        independent of ECG quality.
      </div>
      {c.counts.unknown > 0 && (
        <div>
          Unknown provenance: {c.counts.unknown} samples. Reconfigure from the
          original source to establish coverage.
        </div>
      )}
      {(c.source_counts.missing > 0 || c.source_counts.invalid > 0) && (
        <div>
          Before application interpolation: {c.source_counts.missing} missing
          and {c.source_counts.invalid} invalid samples.
        </div>
      )}
      {value && value.rr_exclusions.crosses_excluded_gap > 0 && (
        <div>
          {value.rr_exclusions.crosses_excluded_gap} RR candidates excluded
          because they cross a data gap.
        </div>
      )}
      {value && (
        <details>
          <summary>Measurement status and reasons</summary>
          {Object.entries(value.measurement_status).map(([key, status]) => (
            <p key={key}>
              {key}: {status.status}
              {status.reasons.length ? ` — ${status.reasons.join(', ')}` : ''}
            </p>
          ))}
        </details>
      )}
    </div>
  );
}
