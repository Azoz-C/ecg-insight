'use client';
import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import type { Data } from 'plotly.js';
import {
  ArrowUpRight,
  Flag,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Choice } from '@/components/controls';
import { ScientificPlot } from './scientific-plot';
import { MiniMetric } from './segment-panel';
import { DataCoverageNotice } from './data-coverage';
import { QualityPanel } from './quality-panel';
import { api, format, timeLabel } from '@/lib/api';
import type {
  BeatWindow,
  ChatTurn,
  ECGEvent,
  Recording,
  Region,
} from '@/types/ecg';

function EventTimeline({
  recording,
  onRegion,
  onRefresh,
}: {
  recording: Recording;
  onRegion: (r: Region) => void;
  onRefresh: () => void;
}) {
  const [category, setCategory] = useState('All events'),
    [error, setError] = useState('');
  const events = recording.analysis.events.filter(
    (e) => category === 'All events' || e.type === category,
  );
  return (
    <>
      <div className="tab-title">
        <h3>
          Event timeline{' '}
          <span className="badge" style={{ marginLeft: 8 }}>
            {recording.analysis.events.length}
          </span>
        </h3>
        <div style={{ maxWidth: 190 }}>
          <Choice
            label="Event category"
            value={category}
            onChange={setCategory}
            options={[
              'All events',
              ...Array.from(
                new Set(recording.analysis.events.map((e) => e.type)),
              ),
            ]}
          />
        </div>
      </div>
      <div className="event-list">
        {!events.length && (
          <p className="empty-state">No notable algorithmic events detected.</p>
        )}
        {events.map((e) => (
          <EventRow
            key={e.id}
            event={e}
            onClick={() =>
              onRegion({
                start: e.start_time,
                end: Math.min(e.end_time, recording.analysis.summary.duration),
              })
            }
          />
        ))}
        {recording.annotations.map((a) => (
          <div className="event-row" key={a.id}>
            <span
              className="event-icon"
              style={{ color: '#a2b6ea', background: '#242d43' }}
            >
              <Flag size={14} />
            </span>
            <span className="event-time">{timeLabel(a.start)}</span>
            <button
              className="event-copy"
              style={{ border: 0, background: 'none', textAlign: 'left' }}
              onClick={() => onRegion(a)}
            >
              <strong>{a.title}</strong>
              <p>
                {a.category} · {a.notes || 'Manual annotation'}
              </p>
            </button>
            <button
              className="icon-button"
              aria-label={`Delete annotation ${a.title}`}
              onClick={async () => {
                try {
                  await api(`/ecg/${recording.id}/annotations/${a.id}`, {
                    method: 'DELETE',
                  });
                  onRefresh();
                } catch (e) {
                  setError((e as Error).message);
                }
              }}
            >
              <Trash2 size={13} />
            </button>
          </div>
        ))}
      </div>
      {error && <p className="error">{error}</p>}
    </>
  );
}
function EventRow({
  event,
  onClick,
}: {
  event: ECGEvent;
  onClick: () => void;
}) {
  return (
    <button className="event-row" onClick={onClick}>
      <span className="event-icon">
        <Flag size={14} />
      </span>
      <span className="event-time">{timeLabel(event.start_time)}</span>
      <span className="event-copy">
        <strong>{event.type}</strong>
        <p>{event.description}</p>
      </span>
      <span className="badge amber">Review</span>
      {event.measurement_status?.status === 'partial' && (
        <span className="badge amber">Partial data</span>
      )}
      <ArrowUpRight size={15} />
    </button>
  );
}

function RhythmPanel({ recording }: { recording: Recording }) {
  const r = recording.analysis.rhythm;
  const rr = useMemo<Data[]>(
    () => [
      {
        type: 'scatter',
        mode: 'markers',
        x: r.rr_times,
        y: r.rr_ms,
        line: { color: '#73ccb0', width: 1 },
        marker: {
          size: 5,
          color: r.rr_valid.map((ok) => (ok ? '#77d5b6' : '#eea57a')),
        },
        hovertemplate: '%{x:.3f} s<br>%{y:.0f} ms<extra>RR interval</extra>',
      },
    ],
    [r],
  );
  const hr = useMemo<Data[]>(
    () => [
      {
        type: 'scatter',
        mode: 'markers',
        x: r.rr_times,
        y: r.instantaneous_hr,
        line: { color: '#83b5e4', width: 1.5 },
        marker: { size: 4 },
        connectgaps: false,
      },
    ],
    [r],
  );
  const histogram = useMemo<Data[]>(
    () => [
      {
        type: 'histogram',
        x: r.rr_ms,
        marker: { color: '#4c977f' },
        nbinsx: 20,
      },
    ],
    [r],
  );
  return (
    <>
      <div className="tab-title">
        <h3>RR intervals & heart rate</h3>
        <span className="muted">
          {r.valid_intervals ?? 'Unavailable'} accepted ·{' '}
          {r.excluded_intervals ?? 'Unavailable'} suspicious
        </span>
      </div>
      <div className="metric-grid">
        {[
          ['Mean RR', r.mean_rr, 'ms', 'mean_rr'],
          ['Median RR', r.median_rr, 'ms', 'median_rr'],
          ['SDRR', r.sdrr, 'ms', 'sdrr'],
          ['RMSSD (RR)', r.rmssd, 'ms', 'rmssd'],
          ['CV', r.cv, '', 'cv'],
          ['Short intervals', r.short_intervals, '', 'short_intervals'],
          ['Long intervals', r.long_intervals, '', 'long_intervals'],
          ['SDNN', r.sdnn, 'unavailable', 'sdnn'],
        ].map(([label, value, unit, key]) => (
          <MiniMetric
            key={String(label)}
            label={String(label)}
            status={
              recording.analysis.qualified?.measurement_status[String(key)]
            }
            value={format(value as number | null, label === 'CV' ? 3 : 1)}
            unit={String(unit)}
          />
        ))}
      </div>
      <ScientificPlot
        label="RR intervals versus time"
        data={rr}
        layout={{ yaxis: { title: { text: 'RR interval (ms)' } } }}
      />
      <div className="compare-grid">
        <ScientificPlot
          label="Instantaneous heart rate"
          data={hr}
          layout={{
            yaxis: { title: { text: 'HR (BPM)' } },
            margin: { l: 45, r: 8, t: 15, b: 40 },
          }}
        />
        <ScientificPlot
          label="RR interval distribution"
          data={histogram}
          layout={{
            xaxis: { title: { text: 'RR interval (ms)' } },
            yaxis: { title: { text: 'Count' } },
            margin: { l: 38, r: 8, t: 15, b: 40 },
          }}
        />
      </div>
      <p className="warning-note">
        SDRR and RMSSD use plausible RR intervals (250–2,500 ms), without
        ectopic-beat correction. SDNN is not available because normal-to-normal
        intervals have not been validated. Short-recording variability does not
        establish a diagnosis.
      </p>
    </>
  );
}

function BeatsPanel({
  recording,
  index,
  onBeat,
  onAsk,
}: {
  recording: Recording;
  index: number | null;
  onBeat: (n: number) => void;
  onAsk: (n: number) => void;
}) {
  const [windowResult, setWindow] = useState<{
      key: string;
      value: BeatWindow;
    } | null>(null),
    [morph, setMorph] = useState<{
      time: number[];
      template: number[];
      windows: number[][];
      display_note: string;
    } | null>(null),
    [error, setError] = useState('');
  const n = index || 1,
    beat = recording.analysis.beats[n - 1];
  const windowKey = `${recording.analysis.revision}:${n}`;
  const window = windowResult?.key === windowKey ? windowResult.value : null;
  useEffect(() => {
    const c = new AbortController();
    if (beat)
      api<BeatWindow>(`/ecg/${recording.id}/beats/${n}?qualified=true`, {
        signal: c.signal,
      })
        .then((value) => {
          setWindow({ key: windowKey, value });
          setError('');
        })
        .catch((e) => {
          if (e.name !== 'AbortError') setError(e.message);
        });
    return () => c.abort();
  }, [recording.id, windowKey, n, beat]);
  useEffect(() => {
    api<{
      time: number[];
      template: number[];
      windows: number[][];
      display_note: string;
    }>(`/ecg/${recording.id}/morphology?qualified=true`)
      .then(setMorph)
      .catch((e) => setError(e.message));
  }, [recording.id, recording.analysis.revision]);
  const data = useMemo<Data[]>(
    () =>
      window
        ? [
            {
              type: 'scatter',
              mode: 'lines',
              x: window.template_time,
              y: window.template,
              name: 'Mean beat',
              line: { color: '#718998', width: 1.5, dash: 'dot' },
            },
            {
              type: 'scatter',
              mode: 'lines',
              x: window.time,
              y: window.signal,
              name: `Beat ${n}`,
              line: { color: '#65dab0', width: 2 },
            },
          ]
        : [],
    [window, n],
  );
  const average = useMemo<Data[]>(
    () =>
      morph
        ? [
            ...morph.windows.map((y) => ({
              type: 'scatter' as const,
              mode: 'lines' as const,
              x: morph.time,
              y,
              line: { color: '#6c9c8e', width: 1 },
              opacity: 0.12,
              hoverinfo: 'skip' as const,
            })),
            {
              type: 'scatter',
              mode: 'lines',
              x: morph.time,
              y: morph.template,
              line: { color: '#75dfb7', width: 2.4 },
              name: 'Average beat',
            },
          ]
        : [],
    [morph],
  );
  if (!beat)
    return (
      <p className="empty-state">
        No beats available for inspection. Check the signal quality and
        processing settings.
      </p>
    );
  return (
    <>
      <div className="tab-title">
        <h3>Beat Explorer</h3>
        <span className="muted">R-aligned · −250 ms / +450 ms</span>
      </div>
      <div className="beat-layout">
        <div className="beat-list" aria-label="Detected beats">
          {recording.analysis.beats.map((b) => (
            <button
              key={b.index}
              className={b.index === n ? 'active' : ''}
              onClick={() => onBeat(b.index)}
            >
              <span>Beat {b.index}</span>
              <span>
                {b.flags.length ? <span className="flag-dot">• </span> : null}
                {format(b.timestamp, 1)} s
              </span>
            </button>
          ))}
        </div>
        <div className="beat-detail">
          <div className="beat-navigation">
            <button
              className="icon-button"
              aria-label="Previous beat"
              disabled={n <= 1}
              onClick={() => onBeat(n - 1)}
            >
              <ChevronLeft size={16} />
            </button>
            <h3>
              Beat {n}{' '}
              <span className="muted">at {format(beat.timestamp, 3)} s</span>
            </h3>
            <button
              className="icon-button"
              aria-label="Next beat"
              disabled={n >= recording.analysis.beats.length}
              onClick={() => onBeat(n + 1)}
            >
              <ChevronRight size={16} />
            </button>
          </div>
          <ScientificPlot
            label={`Beat ${n} compared to average beat`}
            data={data}
            layout={{
              xaxis: { title: { text: 'Relative to R (ms)' } },
              yaxis: {
                title: {
                  text:
                    recording.units === 'Unknown'
                      ? 'Amplitude'
                      : recording.units,
                },
              },
            }}
          />
          <div className="metric-grid">
            <MiniMetric
              label="Previous RR"
              status={beat.measurement_status?.previous_rr}
              value={format(beat.previous_rr, 0)}
              unit="ms"
            />
            <MiniMetric
              label="Next RR"
              status={beat.measurement_status?.next_rr}
              value={format(beat.next_rr, 0)}
              unit="ms"
            />
            <MiniMetric
              label="Instantaneous HR"
              status={beat.measurement_status?.instantaneous_hr}
              value={format(beat.instantaneous_hr)}
              unit="BPM"
            />
            <MiniMetric
              label="R amplitude"
              status={beat.measurement_status?.r_amplitude}
              value={format(beat.r_amplitude, 3)}
              unit={recording.units}
            />
            <MiniMetric
              label="Morphology correlation"
              status={beat.measurement_status?.morphology_similarity}
              value={format(beat.morphology_similarity, 3)}
            />
            <MiniMetric label="QRS width" value="Not reliably detected" />
          </div>
          {beat.flags.length > 0 && (
            <p className="warning-note">
              {beat.flags.join(' · ')} · requires review
            </p>
          )}
          <button
            className="button small"
            style={{ marginTop: 15 }}
            onClick={() => onAsk(n)}
          >
            <Sparkles size={13} />
            Ask AI About Beat {n}
          </button>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      <h3 style={{ marginTop: 25 }}>Average beat & morphology variation</h3>
      <ScientificPlot
        label="Individual beat overlays and average template"
        data={average}
        layout={{
          xaxis: { title: { text: 'Relative to R (ms)' } },
          yaxis: {
            title: {
              text:
                recording.units === 'Unknown' ? 'Amplitude' : recording.units,
            },
          },
        }}
      />
      <p className="muted">
        {morph?.display_note} P, Q, S, T and QRS duration: not reliably
        detected.
      </p>
    </>
  );
}

function FrequencyPanel({ recording }: { recording: Recording }) {
  const [value, setValue] = useState<{
      frequency: number[];
      power: number[];
      raw_power: number[];
    } | null>(null),
    [error, setError] = useState('');
  useEffect(() => {
    api<{ frequency: number[]; power: number[]; raw_power: number[] }>(
      `/ecg/${recording.id}/frequency?qualified=true`,
    )
      .then(setValue)
      .catch((e) => setError(e.message));
  }, [recording.id, recording.analysis.revision]);
  const data = useMemo<Data[]>(
    () =>
      value
        ? [
            {
              type: 'scatter',
              mode: 'lines',
              x: value.frequency,
              y: value.raw_power,
              name: 'Raw',
              line: { color: '#718898', width: 1 },
            },
            {
              type: 'scatter',
              mode: 'lines',
              x: value.frequency,
              y: value.power,
              name: 'Filtered',
              line: { color: '#66d4aa', width: 1.7 },
            },
          ]
        : [],
    [value],
  );
  return (
    <>
      <div className="tab-title">
        <h3>Power spectral density</h3>
        {recording.analysis.qualified?.coverage.analysis_eligible_fraction !==
          1 && <p>Unavailable: continuous observed record required.</p>}
        <span className="muted">Welch method · Hann windows</span>
      </div>
      <ScientificPlot
        label="Raw and filtered ECG power spectral density"
        data={data}
        layout={{
          showlegend: true,
          legend: { x: 1, y: 1, xanchor: 'right', bgcolor: 'transparent' },
          xaxis: {
            title: { text: 'Frequency (Hz)' },
            range: [
              0,
              Math.min(100, recording.analysis.summary.sampling_rate / 2),
            ],
          },
          yaxis: {
            title: { text: `Power (${recording.units}²/Hz)` },
            type: 'log',
          },
        }}
      />
      <p className="muted">
        Up to 4-second windows, 50% overlap and constant detrending. This is the
        spectrum of the ECG waveform, not an HRV spectrum or a diagnostic
        frequency analysis.
      </p>
      {error && <p className="error">{error}</p>}
    </>
  );
}
function Findings({
  recording,
  onRegion,
  onBeat,
}: {
  recording: Recording;
  onRegion: (r: Region) => void;
  onBeat: (n: number) => void;
}) {
  const [turns, setTurns] = useState<ChatTurn[]>([]),
    [error, setError] = useState('');
  useEffect(() => {
    api<ChatTurn[]>(`/ecg/${recording.id}/conversation`)
      .then(setTurns)
      .catch((e) => setError(e.message));
  }, [recording.id, recording.analysis.revision]);
  return (
    <>
      <h3>Saved assistant explanations</h3>
      <p className="muted" style={{ marginTop: 8 }}>
        Each explanation retains its analysis revision. Earlier answers are not
        recalculated when filters change.
      </p>
      {turns.length ? (
        turns.map((t, i) => (
          <article key={i} style={{ marginTop: 20 }}>
            {t.message ? (
              <div className="chat-question">{t.message}</div>
            ) : t.role === 'user' && t.content ? (
              <div className="chat-question">{t.content}</div>
            ) : null}
            <p className="chat-meta">
              {t.response?.provider ?? 'Legacy history · provenance unknown'} ·{' '}
              {t.references?.revision === recording.analysis.revision
                ? 'Current analysis'
                : 'Previous analysis'}
            </p>
            {t.response ? (
              <div className="chat-answer">{t.response.answer}</div>
            ) : t.role === 'assistant' && t.content ? (
              <div className="chat-answer">{t.content}</div>
            ) : null}
            {t.response?.evidence_provenance ? (
              <p className="muted">
                Evidence fingerprint{' '}
                {t.response.evidence_provenance.context_sha256.slice(0, 12)} ·
                hash only
              </p>
            ) : t.response ? (
              <p className="muted">
                Evidence provenance unknown for this saved response.
              </p>
            ) : null}
            <div className="chat-links">
              {(t.response?.referenced_regions ?? []).map((r, j) => (
                <button key={j} onClick={() => onRegion(r)}>
                  {r.label} ↗
                </button>
              ))}
              {(t.response?.referenced_beats ?? []).map((n) => (
                <button key={n} onClick={() => onBeat(n)}>
                  Beat {n} ↗
                </button>
              ))}
            </div>
          </article>
        ))
      ) : (
        <p className="empty-state">
          No assistant explanations yet. Ask about your recording in the ECG
          Assistant.
        </p>
      )}
      {error && <p className="error">{error}</p>}
    </>
  );
}

export function AnalysisTabs({
  recording,
  qualityEvidence,
  tab,
  onTab,
  onRegion,
  beatIndex,
  onBeat,
  onAskBeat,
  onRefresh,
}: {
  recording: Recording;
  qualityEvidence: {
    evidence: import('@/types/ecg').QualityEvidence | null;
    loading: boolean;
    error: string;
  };
  tab: string;
  onTab: (s: string) => void;
  onRegion: (r: Region) => void;
  beatIndex: number | null;
  onBeat: (n: number) => void;
  onAskBeat: (n: number) => void;
  onRefresh: () => void;
}) {
  const a = recording.analysis;
  return (
    <section className="panel">
      <Tabs value={tab} onValueChange={(v) => onTab(String(v))}>
        <TabsList variant="line" className="tab-list">
          {[
            'Overview',
            'Rhythm',
            'Beats',
            'Signal Quality',
            'Frequency',
            'AI Findings',
            'Report',
          ].map((name) => (
            <TabsTrigger key={name} value={name}>
              {name}
            </TabsTrigger>
          ))}
        </TabsList>
        <TabsContent value="Overview" className="tab-body">
          <div className="metric-grid">
            <MiniMetric
              label="Median HR"
              status={a.qualified?.measurement_status.median_hr}
              value={format(a.rhythm.median_hr)}
              unit="BPM"
            />
            <MiniMetric
              label="RR variability (SDRR)"
              status={a.qualified?.measurement_status.sdrr}
              value={format(a.rhythm.sdrr)}
              unit="ms"
            />
            <MiniMetric
              label="Beat similarity"
              status={a.qualified?.measurement_status.mean_similarity}
              value={format(
                a.morphology.mean_similarity === null
                  ? null
                  : a.morphology.mean_similarity * 100,
              )}
              unit="%"
            />
            <MiniMetric label="ML classification" value={a.classifier.status} />
          </div>
          <EventTimeline
            recording={recording}
            onRegion={onRegion}
            onRefresh={onRefresh}
          />
          <details className="context-details">
            <summary>
              Analysis limitations & import notes ({a.warnings.length})
            </summary>
            {a.warnings.map((w) => (
              <p className="warning-note" key={w}>
                {w}
              </p>
            ))}
          </details>
        </TabsContent>
        <TabsContent value="Rhythm" className="tab-body">
          <DataCoverageNotice value={a.qualified} />
          <RhythmPanel recording={recording} />
        </TabsContent>
        <TabsContent value="Beats" className="tab-body">
          <BeatsPanel
            key={a.revision}
            recording={recording}
            index={beatIndex}
            onBeat={onBeat}
            onAsk={onAskBeat}
          />
        </TabsContent>
        <TabsContent value="Signal Quality" className="tab-body">
          <QualityPanel
            key={recording.analysis.revision}
            recording={recording}
            qualityEvidence={qualityEvidence}
            onRegion={onRegion}
            onRefresh={onRefresh}
          />
        </TabsContent>
        <TabsContent value="Frequency" className="tab-body">
          <FrequencyPanel key={a.revision} recording={recording} />
        </TabsContent>
        <TabsContent value="AI Findings" className="tab-body">
          <Findings recording={recording} onRegion={onRegion} onBeat={onBeat} />
        </TabsContent>
        <TabsContent value="Report" className="tab-body">
          <h3>Your analysis, documented.</h3>
          <p className="muted" style={{ margin: '12px 0 20px' }}>
            Recording details, processing configuration, measured rhythm, beat
            analysis, signal quality, events, annotations, and saved assistant
            explanations in a print-ready report.
          </p>
          <Link href={`/report/${recording.id}`} className="button primary">
            Open analysis report <ArrowUpRight size={16} />
          </Link>
        </TabsContent>
      </Tabs>
    </section>
  );
}
