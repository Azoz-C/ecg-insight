import type { Quality, StagedQuality } from '@/types/ecg';

const states: Record<string, string> = {
  available: 'Signal available for assessment',
  no_signal_information: 'No measured signal information',
  invalid_input: 'Invalid input or timebase',
  incomplete_input: 'Incomplete input',
  not_assessed: 'Signal validity not assessed',
};

export function ValidityNotice({
  quality,
}: {
  quality: StagedQuality & Partial<Quality>;
}) {
  const historical = quality.provenance_status === 'historical_not_reassessed';
  const needsReview = quality.assessment_status !== 'available';
  return (
    <div
      className={needsReview ? 'notice warning' : 'notice'}
      data-testid="validity-notice"
      aria-live="polite"
    >
      <strong>
        {historical
          ? 'Historical analysis — not reassessed'
          : states[quality.validity?.status] || 'Signal validity not assessed'}
      </strong>
      <p>
        {historical
          ? 'Explicit reanalysis is required for current validity checks.'
          : needsReview
            ? 'Review required. Quality evidence is incomplete or unsupported.'
            : 'No automatic warning is not proof of ECG readability.'}
      </p>
      {quality.assessment_reasons?.length > 0 && (
        <p>
          {quality.assessment_reasons
            .map((r) => r.replaceAll('_', ' '))
            .join('; ')}
        </p>
      )}
      {quality.assessment_coverage_fraction != null && (
        <p>
          Model assessment coverage:{' '}
          {(quality.assessment_coverage_fraction * 100).toFixed(1)}% of samples.
        </p>
      )}
    </div>
  );
}
