'use client';
import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { Printer, ArrowLeft, Activity } from 'lucide-react';
import type { Data } from 'plotly.js';
import { SiteHeader } from '@/components/site-header';
import { ScientificPlot } from '@/components/ecg/scientific-plot';
import { MiniMetric } from '@/components/ecg/segment-panel';
import { ValidityNotice } from '@/components/ecg/validity-notice';
import { DataCoverageNotice } from '@/components/ecg/data-coverage';
import { QualityEvidencePanel } from '@/components/ecg/quality-evidence';
import { useQualityEvidence } from '@/hooks/use-quality-evidence';
import { api, format } from '@/lib/api';
import type { ChatTurn, Recording, SignalData } from '@/types/ecg';
export function Report({ id }: { id: string }) {
  const [recording, setRecording] = useState<Recording | null>(null),
    [signal, setSignal] = useState<SignalData | null>(null),
    [turns, setTurns] = useState<ChatTurn[]>([]),
    [error, setError] = useState('');
  const reportRegion = recording
    ? recording.regions.selected || {
        start: 0,
        end: Math.min(10, recording.analysis.summary.duration),
      }
    : undefined;
  const qualityEvidence = useQualityEvidence({
    id,
    revision: recording?.analysis.revision ?? '',
    channel: recording?.analysis.qualified?.coverage.channel,
    samplingRate: recording?.analysis.summary.sampling_rate,
    sampleCount: recording?.analysis.summary.samples,
    region: reportRegion,
  });
  useEffect(() => {
    api<Recording>(`/ecg/${id}`)
      .then(async (r) => {
        setRecording(r);
        const region = r.regions.selected || {
          start: 0,
          end: Math.min(10, r.analysis.summary.duration),
        };
        setSignal(
          await api<SignalData>(
            `/ecg/${id}/signal?start=${region.start}&end=${region.end}&max_points=5000`,
          ),
        );
      })
      .catch((e) => setError(e.message));
    api<ChatTurn[]>(`/ecg/${id}/conversation`)
      .then(setTurns)
      .catch((e) => setError(e.message));
  }, [id]);
  const data = useMemo<Data[]>(
    () =>
      signal
        ? [
            {
              type: 'scatter',
              mode: 'lines',
              x: signal.times,
              y: signal.filtered,
              line: { color: '#187350', width: 1.3 },
            },
          ]
        : [],
    [signal],
  );
  if (!recording)
    return (
      <>
        <SiteHeader />
        <div className="empty-workspace">{error || 'Preparing report…'}</div>
      </>
    );
  const a = recording.analysis,
    c = a.processing_config,
    r = a.rhythm,
    q = a.quality;
  return (
    <>
      <SiteHeader />
      <div className="report-actions">
        <Link className="text-button" href={`/workspace/${id}`}>
          <ArrowLeft size={15} />
          Back to workspace
        </Link>
        <button className="button primary" onClick={() => window.print()}>
          <Printer size={16} />
          Print / Save as PDF
        </button>
      </div>
      <main className="report">
        <div className="report-top">
          <div>
            <span className="eyebrow">
              <Activity size={17} />
              ECG INSIGHT
            </span>
            <h1>ECG analysis report</h1>
            <p className="report-meta">
              Research / Educational Use · Generated{' '}
              {new Date().toLocaleDateString('en-GB')}
            </p>
          </div>
          <span className="badge">{recording.source}</span>
        </div>
        {error && <p className="error">{error}</p>}
        <section className="report-section">
          <h2>Recording information</h2>
          <p>
            <strong>{recording.filename}</strong>
          </p>
          <p className="report-meta">
            Recording ID: {id}
            <br />
            Analysis revision: {a.revision}
            <br />
            Created: {new Date(recording.created_at).toLocaleString(
              'en-GB',
            )} ·
            Source units: {recording.source_units} · Analysis units:{' '}
            {recording.units}
          </p>
          <div className="metric-grid" style={{ marginTop: 17 }}>
            <MiniMetric
              label="Duration"
              value={format(a.summary.duration, 3)}
              unit="s"
            />
            <MiniMetric
              label="Sampling rate"
              value={format(a.summary.sampling_rate, 0)}
              unit="Hz"
            />
            <MiniMetric label="Samples" value={format(a.summary.samples, 0)} />
            <MiniMetric
              label="Detected beats"
              status={a.qualified?.measurement_status.beats}
              value={format(a.summary.beats, 0)}
            />
          </div>
        </section>
        <section className="report-section">
          <h2>Signal processing</h2>
          <p>
            Butterworth band-pass:{' '}
            {c.bandpass_enabled
              ? `${c.lowcut}–${c.highcut} Hz, prototype order ${c.filter_order}`
              : 'disabled'}
            . Baseline removal:{' '}
            {c.baseline_removal ? '0.5 Hz, order 2' : 'disabled'}. Notch:{' '}
            {c.notch_enabled ? `${c.notch_frequency} Hz, Q=30` : 'disabled'}.
            All enabled filters use forward/backward zero-phase application.
          </p>
          <p>
            R detector: {a.debug.detector.algorithm}. Raw recording retained.
            Processing latency: {a.debug.latency_ms} ms.
          </p>
        </section>
        <section className="report-section">
          <h2>
            {recording.regions.selected
              ? 'Selected ECG region'
              : 'Representative ECG region'}
          </h2>
          <ScientificPlot
            label="ECG report waveform"
            data={data}
            layout={{
              paper_bgcolor: '#fff',
              plot_bgcolor: '#fff',
              font: { color: '#3d554d' },
              xaxis: { gridcolor: '#d4e4dc', zerolinecolor: '#9bb7a8' },
              yaxis: {
                gridcolor: '#d4e4dc',
                zerolinecolor: '#9bb7a8',
                title: {
                  text:
                    recording.units === 'Unknown'
                      ? 'Amplitude'
                      : recording.units,
                },
              },
              dragmode: false,
            }}
          />
          {signal?.data_coverage && (
            <DataCoverageNotice coverage={signal.data_coverage} />
          )}
          <p>
            {signal
              ? `${format(signal.times[0], 2)}–${format(signal.times.at(-1), 2)} seconds, filtered signal.`
              : 'Loading plot…'}
          </p>
        </section>
        <section className="report-section">
          <h2>Heart rate summary & RR analysis</h2>
          <p>Whole-record qualified measurements</p>
          <DataCoverageNotice value={a.qualified} />
          <div className="metric-grid">
            {[
              ['Mean HR', r.mean_hr, 'BPM', 'mean_hr'],
              ['Median HR', r.median_hr, 'BPM', 'median_hr'],
              ['Minimum HR', r.min_hr, 'BPM', 'min_hr'],
              ['Maximum HR', r.max_hr, 'BPM', 'max_hr'],
              ['Mean RR', r.mean_rr, 'ms', 'mean_rr'],
              ['Median RR', r.median_rr, 'ms', 'median_rr'],
              ['SDRR', r.sdrr, 'ms', 'sdrr'],
              ['RMSSD (RR)', r.rmssd, 'ms', 'rmssd'],
            ].map(([label, v, unit, key]) => (
              <MiniMetric
                key={String(label)}
                label={String(label)}
                status={a.qualified?.measurement_status[String(key)]}
                value={format(v as number | null)}
                unit={String(unit)}
              />
            ))}
          </div>
          <p>
            RR CV: {r.cv == null ? 'Unavailable' : format(r.cv, 3)}. Accepted
            intervals: {r.valid_intervals ?? 'Unavailable'};
            suspicious/excluded: {r.excluded_intervals ?? 'Unavailable'}.
            Unusually short: {r.short_intervals ?? 'Unavailable'}; unusually
            long: {r.long_intervals ?? 'Unavailable'}. SDNN is not available
            without normal-to-normal labeling.
          </p>
        </section>
        <section className="report-section">
          <h2>Beat analysis</h2>
          <p>
            {a.morphology.complete_beats ?? 'Unavailable'} complete windows.
            Mean morphology correlation:{' '}
            {a.morphology.mean_similarity == null
              ? 'Unavailable'
              : format(a.morphology.mean_similarity, 3)}
            . R-amplitude standard deviation:{' '}
            {a.morphology.r_amplitude_sd == null
              ? 'Unavailable'
              : format(a.morphology.r_amplitude_sd, 3)}{' '}
            {recording.units}. QRS width and P/Q/S/T landmarks: not reliably
            detected. Classifier: {a.classifier.status}.
          </p>
        </section>
        <section className="report-section">
          <h2>Signal quality</h2>
          <p>
            Evidence covers only the selected or representative waveform region
            shown in this report, not the entire recording.
          </p>
          {qualityEvidence.partial && (
            <p>
              Only {format(qualityEvidence.loadedStart, 2)}–
              {format(qualityEvidence.loadedEnd, 2)} seconds of the requested
              region are loaded for quality evidence; the remainder is unloaded,
              not assessed.
            </p>
          )}
          <QualityEvidencePanel {...qualityEvidence} compact />
          <h3>Existing research model outputs</h3>
          <ValidityNotice quality={q} />
          <p>
            Research / Experimental. Model probabilities are uncalibrated
            outputs, not clinical confidence. {q.method} Native classes are
            reported per window in the Quality panel.
          </p>
          <p>
            Severe-noise warnings: {q.severe_noise_flagged_regions} of{' '}
            {q.severe_noise_analyzed_regions} analyzed regions. Status:{' '}
            {q.severe_noise_status}. Short regions are limited estimates outside
            the primary duration domain. Warnings never override native QDB
            classes; absence of a warning does not guarantee quality.
          </p>
          <table>
            <thead>
              <tr>
                <th>Indicator</th>
                <th>Measured value</th>
              </tr>
            </thead>
            <tbody>
              {[
                ['Detector agreement', q.features.detector_agreement_sqi.value],
                [
                  'Baseline power ratio',
                  q.features.baseline_wander_ratio.value,
                ],
                ['Power-line ratio', q.features.powerline_ratio.value],
                ['Sustained flat fraction', q.features.flat_fraction.value],
                [
                  'Saturation candidate fraction',
                  q.features.clipping_fraction.value,
                ],
                [
                  'Median template correlation',
                  q.features.template_correlation_median.value,
                ],
              ].map(([label, v]) => (
                <tr key={String(label)}>
                  <td>{label}</td>
                  <td>{format(v as number | null, 4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section className="report-section">
          <h2>Detected events</h2>
          {a.events.length ? (
            <table>
              <thead>
                <tr>
                  <th>Time (s)</th>
                  <th>Observation</th>
                  <th>Supporting measurements</th>
                  <th>Reliability</th>
                </tr>
              </thead>
              <tbody>
                {a.events.map((e) => (
                  <tr key={e.id}>
                    <td>
                      {format(e.start_time, 2)}–{format(e.end_time, 2)}
                    </td>
                    <td>{e.type}</td>
                    <td>
                      {Object.entries(e.measurements)
                        .map(
                          ([k, v]) =>
                            `${k}: ${typeof v === 'number' ? format(v, 3) : v}`,
                        )
                        .join('; ')}
                    </td>
                    <td>{e.confidence}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p>No notable algorithmic events detected.</p>
          )}
        </section>
        {recording.annotations.length > 0 && (
          <section className="report-section">
            <h2>Manual annotations</h2>
            {recording.annotations.map((note) => (
              <p key={note.id}>
                <strong>{note.title}</strong> · {format(note.start, 2)}–
                {format(note.end, 2)} s · {note.category}
                <br />
                {note.notes}
              </p>
            ))}
          </section>
        )}
        <section className="report-section">
          <h2>AI summary / saved explanations</h2>
          {turns.length ? (
            turns.slice(-3).map((t, i) => (
              <div key={i} style={{ marginBottom: 18 }}>
                <p>
                  <strong>
                    {t.message ?? t.content ?? 'Legacy conversation entry'}
                  </strong>{' '}
                  ·{' '}
                  {t.response?.provider ??
                    'Legacy history · provenance unknown'}{' '}
                  ·{' '}
                  {t.references?.revision === a.revision
                    ? 'Current analysis'
                    : 'Previous analysis revision'}
                </p>
                {t.response ? (
                  <>
                    <p style={{ whiteSpace: 'pre-wrap' }}>
                      {t.response.answer}
                    </p>
                    <p className="muted">
                      {t.response.evidence_provenance
                        ? `Evidence fingerprint ${t.response.evidence_provenance.context_sha256.slice(0, 12)} · hash only`
                        : 'Evidence provenance unknown for this saved response.'}
                    </p>
                  </>
                ) : t.role === 'assistant' ? (
                  <p style={{ whiteSpace: 'pre-wrap' }}>{t.content}</p>
                ) : null}
              </div>
            ))
          ) : (
            <p>
              No assistant explanation has been generated. Computed analysis
              remains available without an AI key.
            </p>
          )}
        </section>
        <section className="report-section">
          <h2>Measurement status & original analysis audit</h2>
          <table>
            <thead>
              <tr>
                <th>Measurement</th>
                <th>Status</th>
                <th>Reasons</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(a.qualified?.measurement_status || {}).map(
                ([key, status]) => (
                  <tr key={key}>
                    <td>{key}</td>
                    <td>{status.status}</td>
                    <td>
                      {status.reasons.join(', ') || 'No structural exclusions'}
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
          <details>
            <summary>
              Original analysis — audit only; unqualified values may bridge
              excluded data
            </summary>
            <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
              {JSON.stringify(a.original, null, 2)}
            </pre>
          </details>
          <h2>Limitations & provenance</h2>
          {a.warnings.map((w) => (
            <p key={w} style={{ marginBottom: 8 }}>
              {w}
            </p>
          ))}
          <p>
            Events are research review flags. Individual SQIs are not calibrated
            acceptability probabilities. The R detector require independent
            validation on annotated recordings. Short recordings and uncorrected
            ectopy limit variability interpretation. This report is for
            educational and research use and does not provide medical diagnoses.
          </p>
          <p>
            Methods: ECG Insight / Methods. SciPy Butterworth SOS filtering and
            Welch PSD; a Pan–Tompkins-inspired research detector; Pearson beat
            correlation.
          </p>
        </section>
      </main>
    </>
  );
}
