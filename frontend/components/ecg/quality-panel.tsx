'use client';
import { useState } from 'react';
import { QualityEvidencePanel } from '@/components/ecg/quality-evidence';
import { ValidityNotice } from '@/components/ecg/validity-notice';
import { Choice } from '@/components/controls';
import { format, post, timeLabel } from '@/lib/api';
import type {
  QualityConfig,
  QualityFeature,
  QualityWindow,
  Recording,
  Region,
} from '@/types/ecg';

const names: Record<string, string> = {
  detector_agreement_sqi: 'Detector agreement',
  spectral_sqi: 'QRS-band spectral ratio',
  baseline_wander_ratio: 'Baseline power ratio',
  powerline_ratio: 'Power-line power ratio',
  skewness_sqi: 'Skewness (sSQI)',
  kurtosis_sqi: 'Kurtosis (kSQI)',
  flat_fraction: 'Sustained flat fraction',
  longest_flat_duration_seconds: 'Longest low-variation run (s)',
  clipping_fraction: 'Saturation candidate fraction',
  longest_clipped_run: 'Longest saturation candidate (s)',
  template_correlation_median: 'Median template correlation',
  template_correlation_mean: 'Mean template correlation',
  low_template_correlation_fraction: 'Low-correlation fraction',
};
const classText: Record<number, string> = {
  1: 'The research model predicts Class 1; this does not establish morphology suitability.',
  2: 'The research model predicts Class 2; usability is not established.',
  3: 'The research model predicts Class 3; review the underlying evidence.',
};
const reviewText: Record<string, string> = {
  poor_quality: 'Research model indicates poor quality',
  requires_review: 'Requires review',
  no_additional_warning:
    'No automatic warning. This does not establish readability.',
  unavailable: 'Staged review assessment unavailable',
};
function FeatureGrid({
  features,
}: {
  features: Record<string, QualityFeature>;
}) {
  return (
    <div className="quality-grid">
      {Object.entries(features).map(([key, f]) => (
        <div className="quality-item" key={key}>
          <span className="muted">{names[key] || key}</span>
          <div style={{ fontSize: 20, marginTop: 5 }}>
            {f.available ? format(f.value, 3) : 'Not available'}
          </div>
          <p>
            {f.available
              ? key === 'template_correlation_median' ||
                key === 'template_correlation_mean'
                ? 'Morphology variation is not proof of noise.'
                : 'Measured feature; no calibrated good/bad boundary.'
              : f.notes[0]}
          </p>
        </div>
      ))}
    </div>
  );
}

export function QualityPanel({
  recording,
  qualityEvidence,
  onRegion,
  onRefresh,
}: {
  recording: Recording;
  qualityEvidence: {
    evidence: import('@/types/ecg').QualityEvidence | null;
    loading: boolean;
    error: string;
  };
  onRegion: (r: Region) => void;
  onRefresh: () => void;
}) {
  const q = recording.analysis.quality;
  const [config, setConfig] = useState<QualityConfig>(q.config);
  const [selected, setSelected] = useState<QualityWindow | null>(null);
  const primary = selected ?? q.qdb_windows?.[0];
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  async function apply() {
    setBusy(true);
    setError('');
    try {
      await post(`/ecg/${recording.id}/quality`, config);
      setSelected(null);
      onRefresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="quality-score">
        <div>
          <h3>Signal Quality</h3>
          <details className="context-details">
            <summary>Research / Experimental</summary>
            <p>
              This quality assessment uses research models trained on different
              ECG datasets. It is not a clinical diagnostic or certified
              signal-quality system.
            </p>
          </details>
        </div>
      </div>
      <h3>Localized quality evidence</h3>
      <QualityEvidencePanel {...qualityEvidence} onRegion={onRegion} />
      <h3>Existing research model outputs and indicator settings</h3>
      <p>
        These uncalibrated experimental model outputs are not clinical
        confidence and do not establish a validated quality gate.
      </p>
      <h3>Research model output</h3>
      <ValidityNotice quality={q} />
      {selected && <ValidityNotice quality={selected} />}
      {primary?.qdb_quality_class ? (
        <>
          <p>
            <strong>Signal quality: Class {primary.qdb_quality_class}</strong>
          </p>
          <p>{classText[primary.qdb_quality_class]}</p>
          <p className="muted">
            {timeLabel(primary.start)}–{timeLabel(primary.end)} · native QDB
            window
            {primary.qdb_status === 'limited'
              ? ' · limited short-window estimate'
              : ''}
          </p>
          <p className="muted">Native QDB class probabilities</p>
          <div className="quality-grid">
            {[1, 2, 3].map((c) => (
              <div className="quality-item" key={c}>
                Class {c}
                <p>
                  {primary.qdb_class_probabilities?.[`class_${c}`] == null
                    ? 'Unavailable'
                    : `${format(primary.qdb_class_probabilities[`class_${c}`] * 100, 1)}%`}
                </p>
              </div>
            ))}
          </div>
          <p>{reviewText[primary.combined_review_status]}</p>
        </>
      ) : (
        <p>Primary quality result unavailable.</p>
      )}
      <h3 style={{ marginTop: 24 }}>Severe-Noise Check</h3>
      {q.severe_noise_analyzed_regions > 0 ? (
        <>
          <p>
            {q.severe_noise_flagged_regions > 0 ? (
              <strong>
                Severe-noise warning detected — review recommended.
              </strong>
            ) : q.assessment_status === 'available' ? (
              'No automatic warning. This does not establish readability.'
            ) : (
              'Review required: incomplete assessment coverage.'
            )}
          </p>
          {q.severe_noise_regions.length > 1 && (
            <p>
              Detected in {q.severe_noise_flagged_regions} of{' '}
              {q.severe_noise_analyzed_regions} analyzed regions.
            </p>
          )}
          {q.challenge2017_noise_probability !== null && (
            <p>
              Severe-noise probability:{' '}
              {format(q.challenge2017_noise_probability * 100, 1)}%
            </p>
          )}
          <p>
            Research threshold:{' '}
            {format(
              q.challenge2017_noise_threshold === null
                ? null
                : q.challenge2017_noise_threshold * 100,
              2,
            )}
            %
          </p>
          {q.challenge2017_noise_flag && (
            <p>
              An independent noise-detection model detected a pattern associated
              with ECG recordings that were too noisy to classify in its
              training domain. Review this recording carefully.
            </p>
          )}
        </>
      ) : (
        <p>
          Severe-noise check unavailable. Primary quality results remain
          separate.
        </p>
      )}
      {q.severe_noise_limited_regions > 0 && (
        <p className="muted">
          Short-recording severe-noise estimate — outside the primary model
          duration domain. {q.severe_noise_limited_regions} short region(s);
          regions below 5 seconds cannot be estimated.
        </p>
      )}
      <p className="muted">
        A severe-noise warning never changes the native QDB class. Absence of a
        warning does not guarantee signal quality.
      </p>
      <h3 style={{ marginTop: 24 }}>Severe-noise regions</h3>
      <div className="quality-grid">
        {q.severe_noise_regions?.map((r) => (
          <button
            className="quality-item"
            key={r.start}
            aria-label={`Inspect severe-noise region ${r.start} to ${r.end} seconds`}
            style={{
              textAlign: 'left',
              borderColor: r.flagged ? '#d1a259' : undefined,
            }}
            disabled={r.start >= recording.analysis.summary.duration}
            onClick={() => {
              setSelected(
                q.qdb_windows.find(
                  (w) => w.start >= r.start && w.end <= r.end,
                ) ?? null,
              );
              onRegion({
                start: r.start,
                end: Math.min(r.end, recording.analysis.summary.duration),
              });
            }}
          >
            <span className="muted">
              {timeLabel(r.start)}–{timeLabel(r.end)}
            </span>
            <p>
              {r.probability === null
                ? 'Severe-noise check unavailable'
                : `${format(r.probability * 100, 1)}% noisy probability · ${r.flagged ? 'Severe-noise warning' : 'No additional warning'}`}
            </p>
            {(r.status === 'limited_duration' || r.status === 'limited') && (
              <p>Limited duration / short-region estimate</p>
            )}
          </button>
        ))}
      </div>
      <h3 style={{ marginTop: 24 }}>Technical Quality Indicators</h3>
      <p className="muted">
        Input ECG · independent {q.config.window_seconds}-second windows ·{' '}
        {format(q.coverage_fraction * 100, 1)}% spectral-feature coverage.{' '}
        Display controls affect descriptive SQIs; model inference always uses
        its frozen configuration. No universal quality score is calculated.
      </p>
      <div className="mapping-grid" style={{ margin: '16px 0' }}>
        <label>
          Quality window
          <Choice
            label="Quality window"
            value={String(config.window_seconds)}
            onChange={(v) =>
              setConfig({ ...config, window_seconds: Number(v) })
            }
            options={['5', '10']}
          />
        </label>
        <label>
          Evaluate mains frequency
          <Choice
            label="Quality mains frequency"
            value={
              config.powerline_frequency === null
                ? 'none'
                : String(config.powerline_frequency)
            }
            onChange={(v) =>
              setConfig({
                ...config,
                powerline_frequency:
                  v === 'none' ? null : (Number(v) as 50 | 60),
              })
            }
            options={[
              { value: 'none', label: 'Not specified' },
              { value: '50', label: '50 Hz' },
              { value: '60', label: '60 Hz' },
            ]}
          />
        </label>
      </div>
      <details className="context-details">
        <summary>
          Acquisition limits (optional, in{' '}
          {recording.units === 'Unknown'
            ? 'original numeric units'
            : recording.units}
          )
        </summary>
        <p className="muted">
          Enter documented acquisition metadata only. Without it, flat runs use
          numerical equality and saturation candidates use observed extrema,
          labeled heuristic.
        </p>
        <div className="mapping-grid">
          {(
            [
              'amplitude_resolution',
              'acquisition_min',
              'acquisition_max',
            ] as const
          ).map((key) => (
            <label key={key}>
              {key.replaceAll('_', ' ')}
              <input
                aria-label={key.replaceAll('_', ' ')}
                type="number"
                step="any"
                value={config[key] ?? ''}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    [key]:
                      e.target.value === '' ? null : Number(e.target.value),
                  })
                }
              />
            </label>
          ))}
        </div>
      </details>
      <button
        className="button small"
        disabled={busy}
        onClick={() => void apply()}
      >
        {busy ? 'Calculating input SQIs…' : 'Update quality indicators'}
      </button>
      <p className="muted" style={{ marginTop: 8 }}>
        Updates quality only. Display filters and heart-rate measurements remain
        unchanged. Previous assistant answers are retired.
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <h3 style={{ margin: '24px 0 10px' }}>Quality Timeline</h3>
      <div className="quality-grid">
        {(q.qdb_windows ?? q.windows).map((w) => (
          <button
            className="quality-item"
            key={w.start}
            aria-label={`Inspect quality window ${w.start} to ${w.end} seconds`}
            disabled={w.start >= recording.analysis.summary.duration}
            style={{
              textAlign: 'left',
              background: '#10191c',
              borderColor: selected?.start === w.start ? '#70d9b5' : undefined,
            }}
            onClick={() => {
              setSelected(w);
              onRegion({
                start: w.start,
                end: Math.min(w.end, recording.analysis.summary.duration),
              });
            }}
          >
            <span className="muted">
              {timeLabel(w.start)}–{timeLabel(w.end)}
            </span>
            <p>
              {w.qdb_quality_class
                ? `Signal quality: Class ${w.qdb_quality_class}`
                : 'Primary quality unavailable'}
            </p>
            <p>{reviewText[w.combined_review_status]}</p>
            {w.challenge2017_noise_flag && (
              <p>
                Severe-noise warning from{' '}
                {timeLabel(w.severe_noise_region_start ?? w.start)}–
                {timeLabel(w.severe_noise_region_end ?? w.end)} context
              </p>
            )}
            {w.reasons.map((r) => (
              <p key={r}>{r}</p>
            ))}
          </button>
        ))}
      </div>
      <div className="tab-title" style={{ marginTop: 24 }}>
        <h3>Signal Quality Details</h3>
        {selected && (
          <button className="text-button" onClick={() => setSelected(null)}>
            Recording summary
          </button>
        )}
      </div>
      <p className="muted">
        {selected
          ? `${timeLabel(selected.start)}–${timeLabel(selected.end)} · local input measurements (frozen QDB configuration)`
          : 'Descriptive window medians; sustained-run fractions and longest runs use the full input.'}
      </p>
      <FeatureGrid features={selected?.features || q.features} />
      <details className="context-details">
        <summary>Advanced SQIs, equations & model provenance</summary>
        <p>
          {q.feature_version} · model status: {q.model_status} · assessment:{' '}
          {q.assessment}
        </p>
        {Object.entries(selected?.features || q.features).map(([key, f]) => (
          <div key={key}>
            <strong>{names[key]}</strong>
            <p>{f.method}</p>
            {f.notes.map((n) => (
              <p key={n}>{n}</p>
            ))}
            <pre>
              {JSON.stringify(
                {
                  value: f.value,
                  available: f.available,
                  components: f.components,
                },
                null,
                2,
              )}
            </pre>
          </div>
        ))}
        <pre>{JSON.stringify(q.model_metadata, null, 2)}</pre>
      </details>
      <p className="warning-note">
        Quality and rhythm are separate. No derivative-motion penalty,
        heart-rate penalty or manually weighted score is used. Detector
        disagreement and morphology variation alone do not establish noise. A
        secondary severe-noise warning is a separate research output, with known
        false warnings and limited external evidence.
      </p>
    </>
  );
}
