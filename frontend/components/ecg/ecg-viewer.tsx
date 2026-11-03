'use client';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Hand,
  MousePointer2,
  ZoomIn,
  RotateCcw,
  Maximize,
  ChevronLeft,
  ChevronRight,
  Crosshair,
} from 'lucide-react';
import type { Data, Layout, Shape } from 'plotly.js';
import {
  ScientificPlot,
  type PlotRange,
  type PlotSelection,
} from './scientific-plot';
import { Choice, Toggle } from '@/components/controls';
import { DelineationPanel } from './delineation-panel';
import { Slider } from '@/components/ui/slider';
import { api, format, timeLabel } from '@/lib/api';
import type {
  Mode,
  QualityEvidence,
  Recording,
  Region,
  SignalData,
} from '@/types/ecg';
import type { DelineationResult } from '@/types/delineation';

type Props = {
  recording: Recording;
  qualityEvidence: QualityEvidence | null;
  viewport: Region;
  selection: Region | null;
  mode: Mode;
  onMode: (m: Mode) => void;
  onViewport: (r: Region) => void;
  onSelect: (r: Region) => void;
  onBeat: (i: number) => void;
  onReset: () => void;
  advanced: boolean;
};
export function ECGViewer({
  recording,
  qualityEvidence,
  viewport,
  selection,
  mode,
  onMode,
  onViewport,
  onSelect,
  onBeat,
  onReset,
  advanced,
}: Props) {
  const [signal, setSignal] = useState<SignalData | null>(null),
    [overview, setOverview] = useState<SignalData | null>(null),
    [finishedRequest, setFinishedRequest] = useState(''),
    [error, setError] = useState('');
  const [drag, setDrag] = useState<'select' | 'pan' | 'zoom'>('select'),
    [peaks, setPeaks] = useState(true),
    [delineationEnabled, setDelineationEnabled] = useState(false),
    [delineationResult, setDelineationResult] = useState<{
      requestKey: string;
      result: DelineationResult;
    } | null>(null),
    [delineationFailure, setDelineationFailure] = useState<{
      requestKey: string;
      message: string;
    } | null>(null),
    [finishedDelineationRequest, setFinishedDelineationRequest] = useState(''),
    [scaleRevision, setScaleRevision] = useState(0);
  const panel = useRef<HTMLDivElement>(null);
  const { id, analysis, units } = recording,
    { duration, sampling_rate } = analysis.summary;
  const requestKey = `${id}:${analysis.revision}:${viewport.start}:${viewport.end}`;
  const busy = requestKey !== finishedRequest;
  useEffect(() => {
    const controller = new AbortController();
    api<SignalData>(
      `/ecg/${id}/signal?start=${viewport.start}&end=${viewport.end}&max_points=5000`,
      { signal: controller.signal },
    )
      .then((value) => {
        setSignal(value);
        setError('');
      })
      .catch((e) => {
        if (e.name !== 'AbortError') setError(e.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setFinishedRequest(requestKey);
      });
    return () => controller.abort();
  }, [id, requestKey, viewport.start, viewport.end]);
  useEffect(() => {
    const controller = new AbortController();
    api<SignalData>(`/ecg/${id}/signal?max_points=1600`, {
      signal: controller.signal,
    })
      .then(setOverview)
      .catch((e) => {
        if (e.name !== 'AbortError') setError(e.message);
      });
    return () => controller.abort();
  }, [id, analysis.revision]);
  const measurementRegion = selection ?? viewport;
  const delineationRequestKey = `${id}:${analysis.revision}:${measurementRegion.start}:${measurementRegion.end}`;
  const delineation =
    delineationResult?.requestKey === delineationRequestKey
      ? delineationResult.result
      : null;
  const delineationLoading =
    delineationEnabled && finishedDelineationRequest !== delineationRequestKey;
  const delineationError =
    delineationFailure?.requestKey === delineationRequestKey
      ? delineationFailure.message
      : '';
  useEffect(() => {
    if (!delineationEnabled) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      api<DelineationResult>(
        `/ecg/${id}/delineation?start=${measurementRegion.start}&end=${measurementRegion.end}`,
        { signal: controller.signal },
      )
        .then((value) => {
          setDelineationResult({
            requestKey: delineationRequestKey,
            result: value,
          });
        })
        .catch((e) => {
          if (e.name !== 'AbortError') {
            setDelineationFailure({
              requestKey: delineationRequestKey,
              message: e.message,
            });
          }
        })
        .finally(() => {
          if (!controller.signal.aborted)
            setFinishedDelineationRequest(delineationRequestKey);
        });
    }, 180);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [
    delineationEnabled,
    delineationRequestKey,
    id,
    analysis.revision,
    measurementRegion.start,
    measurementRegion.end,
  ]);
  const visible = useMemo(
    () =>
      analysis.beats.filter(
        (b) => b.timestamp >= viewport.start && b.timestamp <= viewport.end,
      ),
    [analysis.beats, viewport],
  );
  const data = useMemo<Data[]>(() => {
    if (!signal) return [];
    const traces: Data[] = [];
    if (mode === 'Raw' || mode === 'Overlay')
      traces.push({
        type: 'scatter',
        mode: 'lines',
        x: signal.times,
        y: signal.raw,
        name: 'Raw ECG',
        line: {
          color: mode === 'Raw' ? '#9bb1be' : '#607a8b',
          width: mode === 'Raw' ? 1.4 : 1,
        },
        hovertemplate: `%{x:.3f} s<br>%{y:.4f} ${units}<extra>Raw ECG</extra>`,
      });
    if (mode !== 'Raw') {
      const y =
        mode === 'Baseline'
          ? signal.baseline
          : mode === 'Band-pass'
            ? signal.bandpass
            : signal.filtered;
      traces.push({
        type: 'scatter',
        mode: 'lines',
        x: signal.times,
        y,
        name: mode,
        line: { color: '#59d8aa', width: 1.5 },
        hovertemplate: `%{x:.3f} s<br>%{y:.4f} ${units}<extra>${mode}</extra>`,
      });
    }
    if (peaks || mode === 'Detected beats' || mode === 'Annotated')
      traces.push({
        type: 'scatter',
        mode: 'markers',
        x: visible.map((b) => b.timestamp),
        y: visible.map((b) => b.r_amplitude),
        customdata: visible.map((b) => b.index),
        name: 'Detected R-peaks',
        marker: {
          color: visible.map((b) => (b.flags.length ? '#e2b06a' : '#80e8bd')),
          symbol: 'triangle-down',
          size: 7,
          line: { color: '#111e18', width: 1 },
        },
        text: visible.map(
          (b) =>
            `Beat ${b.index}<br>Time: ${format(b.timestamp, 3)} s<br>RR: ${format(b.previous_rr, 0)} ms<br>Instant HR: ${format(b.instantaneous_hr)} BPM<br>Morphology similarity: ${format(b.morphology_similarity === null ? null : b.morphology_similarity * 100)}%${b.flags.length ? '<br>' + b.flags.join(', ') : ''}${advanced ? '<br>Sample ' + b.sample : ''}`,
        ),
        hovertemplate: '%{text}<extra>R peak (filtered amplitude)</extra>',
      });
    if (delineationEnabled && delineation) {
      const groups = [
        {
          name: 'P-wave landmarks',
          color: '#85bcff',
          items: [
            ['p_onset', 'P onset', 'square-open'],
            ['p_peak', 'P peak', 'circle'],
            ['p_offset', 'P offset', 'square'],
          ],
        },
        {
          name: 'QRS landmarks',
          color: '#edb66e',
          items: [
            ['qrs_onset', 'QRS onset', 'square-open'],
            ['q_peak', 'Q peak', 'diamond'],
            ['r_peak', 'R peak', 'triangle-down'],
            ['s_peak', 'S peak', 'diamond-open'],
            ['qrs_offset', 'QRS offset', 'square'],
          ],
        },
        {
          name: 'T-wave landmarks',
          color: '#d49be9',
          items: [
            ['t_onset', 'T onset', 'square-open'],
            ['t_peak', 'T peak', 'circle'],
            ['t_offset', 'T offset', 'square'],
          ],
        },
      ] as const;
      const amplitudeKey =
        mode === 'Raw'
          ? 'raw'
          : mode === 'Baseline'
            ? 'baseline'
            : mode === 'Band-pass'
              ? 'bandpass'
              : 'filtered';
      const rPeakShownSeparately =
        peaks || mode === 'Detected beats' || mode === 'Annotated';
      for (const group of groups) {
        const points = delineation.beats.flatMap((beat) =>
          group.items.flatMap(([key, label, symbol]) => {
            const point = beat.landmarks[key];
            const y = point.amplitudes[amplitudeKey];
            return !(key === 'r_peak' && rPeakShownSeparately) &&
              point.status === 'complete' &&
              point.time_s !== null &&
              point.time_s >= viewport.start &&
              point.time_s <= viewport.end &&
              y !== null
              ? [{ x: point.time_s, y, label, symbol, beat: beat.beat_index }]
              : [];
          }),
        );
        if (points.length)
          traces.push({
            type: 'scatter',
            mode: 'markers',
            x: points.map((point) => point.x),
            y: points.map((point) => point.y),
            name: group.name,
            marker: {
              color: group.color,
              symbol: points.map((point) => point.symbol),
              size: 7,
              line: { color: '#15221d', width: 0.7 },
            },
            text: points.map(
              (point) =>
                `Beat ${point.beat}<br>${point.label}<br>${format(point.x, 3)} s · ${format(point.y, 3)} ${units}`,
            ),
            hovertemplate: '%{text}<extra>Experimental DWT/CWT</extra>',
          });
      }
    }
    return traces;
  }, [
    signal,
    mode,
    peaks,
    visible,
    units,
    advanced,
    delineationEnabled,
    delineation,
    viewport,
  ]);
  const layout = useMemo<Partial<Layout>>(() => {
    const shapes: Partial<Shape>[] = [];
    // Shares the plot's x axis; assessed means descriptive evidence only.
    if (qualityEvidence) {
      const fs = qualityEvidence.sampling_rate;
      for (const w of qualityEvidence.windows) {
        if (
          w.end_sample / fs < viewport.start ||
          w.start_sample / fs > viewport.end
        )
          continue;
        shapes.push({
          type: 'rect',
          xref: 'x',
          yref: 'paper',
          x0: w.start_sample / fs,
          x1: w.end_sample / fs,
          y0: 0,
          y1: 0.025,
          fillcolor:
            w.status === 'signal_invalid' || w.status === 'excluded'
              ? '#c87575'
              : w.status === 'assessed'
                ? '#748a9b'
                : '#68747b',
          opacity: 0.8,
          line: { color: '#14221e', width: 1 },
          layer: 'above',
        });
      }
      for (const a of qualityEvidence.artifacts) {
        if (a.status === 'descriptive') continue;
        if (
          a.end_sample / fs < viewport.start ||
          a.start_sample / fs > viewport.end
        )
          continue;
        shapes.push({
          type: 'rect',
          xref: 'x',
          yref: 'paper',
          x0: a.start_sample / fs,
          x1: a.end_sample / fs,
          y0: 0,
          y1: 1,
          fillcolor: '#d1a259',
          opacity: 0.12,
          line: { width: 0 },
          layer: 'below',
        });
      }
    }
    if (mode === 'Annotated')
      for (const e of analysis.events)
        if (e.start_time <= viewport.end && e.end_time >= viewport.start)
          shapes.push({
            type: 'rect',
            xref: 'x',
            yref: 'paper',
            x0: e.start_time,
            x1: e.end_time,
            y0: 0,
            y1: 1,
            fillcolor: '#dca16b',
            opacity: 0.08,
            line: { width: 0 },
            layer: 'below',
          });
    for (const a of recording.annotations)
      shapes.push({
        type: 'rect',
        xref: 'x',
        yref: 'paper',
        x0: a.start,
        x1: a.end,
        y0: 0,
        y1: 1,
        fillcolor: '#7b9cdd',
        opacity: 0.1,
        line: { color: '#7b9cdd', width: 1 },
        layer: 'below',
      });
    if (selection)
      shapes.push({
        type: 'rect',
        xref: 'x',
        yref: 'paper',
        x0: selection.start,
        x1: selection.end,
        y0: 0,
        y1: 1,
        fillcolor: '#66ddb0',
        opacity: 0.13,
        line: { color: '#8df6c8', width: 1 },
      });
    return {
      uirevision: `${analysis.revision}-${viewport.start}-${viewport.end}-${mode}`,
      dragmode: drag,
      selectdirection: 'h',
      selections: [],
      shapes,
      xaxis: {
        range: [viewport.start, viewport.end],
        autorange: false,
        dtick: viewport.end - viewport.start <= 12 ? 1 : undefined,
        minor: {
          dtick: viewport.end - viewport.start <= 12 ? 0.2 : undefined,
          gridcolor: '#192b28',
          showgrid: true,
        },
      },
      yaxis: {
        uirevision: scaleRevision,
        autorange: true,
        title: { text: units === 'Unknown' ? 'Amplitude' : units },
        dtick: units === 'mV' ? 0.5 : undefined,
        minor: {
          dtick: units === 'mV' ? 0.1 : undefined,
          showgrid: true,
          gridcolor: '#192b28',
        },
      },
      annotations: recording.annotations
        .filter((a) => a.start >= viewport.start && a.start <= viewport.end)
        .map((a) => ({
          x: a.start,
          y: 1,
          yref: 'paper',
          text: a.title.replace(/[<>&]/g, ''),
          showarrow: false,
          font: { size: 10, color: '#a9bfe6' },
          yshift: 8,
        })),
    };
  }, [
    analysis.revision,
    analysis.events,
    qualityEvidence,
    viewport,
    selection,
    drag,
    mode,
    units,
    recording.annotations,
    scaleRevision,
  ]);
  const selected = useCallback(
    (event: PlotSelection) => {
      const range = event.range?.x;
      if (range && range[1] - range[0] >= 0.1)
        onSelect({
          start: Math.max(0, range[0]),
          end: Math.min(duration, range[1]),
        });
    },
    [onSelect, duration],
  );
  const ranged = useCallback(
    (event: PlotRange) => {
      if (event['xaxis.autorange']) {
        onReset();
        return;
      }
      const lo = event['xaxis.range[0]'],
        hi = event['xaxis.range[1]'];
      if (typeof lo === 'number' && typeof hi === 'number' && hi - lo > 0.05) {
        const start = Math.max(0, lo),
          end = Math.min(duration, hi);
        if (
          end > start &&
          (Math.abs(start - viewport.start) > 0.001 ||
            Math.abs(end - viewport.end) > 0.001)
        )
          onViewport({ start, end });
      }
    },
    [onViewport, onReset, duration, viewport],
  );
  const shift = (delta: number) => {
    const width = viewport.end - viewport.start,
      start = Math.min(
        Math.max(0, viewport.start + delta),
        Math.max(0, duration - width),
      );
    onViewport({ start, end: Math.min(duration, start + width) });
  };
  const miniPath = useMemo(() => {
    if (!overview) return '';
    const values = overview.filtered,
      finite = values.filter((v): v is number => v !== null),
      lo = Math.min(...finite),
      span = Math.max(...finite) - lo || 1;
    return values
      .map((y, i) =>
        y === null
          ? ''
          : `${i === 0 || values[i - 1] === null ? 'M' : 'L'}${(overview.times[i] / duration) * 1000},${44 - ((y - lo) / span) * 38}`,
      )
      .join(' ');
  }, [overview, duration]);
  return (
    <section className="panel plot-panel" ref={panel}>
      <div className="plot-heading">
        <div>
          <h2>ECG signal explorer</h2>
          <p className="muted">
            {mode} · {sampling_rate} samples / second · {units}
          </p>
        </div>
        <div className="signal-legend">
          <span>
            <i />
            Filtered
          </span>
          {mode === 'Overlay' && (
            <span>
              <i className="raw" />
              Raw
            </span>
          )}
          <span>
            <span className="status-dot" />
            R-peaks
          </span>
        </div>
      </div>
      <div className="plot-toolbar">
        <div className="toolbar-group">
          <Choice
            label="Signal view"
            value={mode}
            onChange={(v) => onMode(v as Mode)}
            options={[
              'Filtered',
              'Raw',
              'Overlay',
              'Detected beats',
              'Annotated',
            ]}
          />
          <span className="toolbar-divider" />
          {(
            [
              [MousePointer2, 'select', 'Select region'],
              [Hand, 'pan', 'Pan signal'],
              [ZoomIn, 'zoom', 'Zoom signal'],
            ] as const
          ).map(([Icon, value, label]) => (
            <button
              key={value}
              className={`icon-button ${drag === value ? 'active' : ''}`}
              aria-label={label}
              title={label}
              onClick={() => setDrag(value)}
            >
              <Icon size={15} />
            </button>
          ))}
        </div>
        <div className="toolbar-group">
          <Toggle label="R peaks" checked={peaks} onChange={setPeaks} />
          <Toggle
            label="PQRST overlay"
            checked={delineationEnabled}
            onChange={setDelineationEnabled}
            help="Experimental NeuroKit2 DWT landmarks with guarded CWT QRS-onset refinement. Results are validity-gated and not clinically validated."
          />
          <span className="toolbar-divider" />
          <button
            className="icon-button"
            aria-label="Reset view"
            title="Reset view (R)"
            onClick={onReset}
          >
            <RotateCcw size={15} />
          </button>
          <button
            className="icon-button"
            aria-label="Auto scale"
            title="Auto scale"
            onClick={() => setScaleRevision((n) => n + 1)}
          >
            <Crosshair size={15} />
          </button>
          <button
            className="icon-button"
            aria-label="Fullscreen"
            title="Fullscreen"
            onClick={() => {
              if (document.fullscreenElement) void document.exitFullscreen();
              else void panel.current?.requestFullscreen();
            }}
          >
            <Maximize size={15} />
          </button>
        </div>
      </div>
      <div style={{ position: 'relative' }}>
        <ScientificPlot
          label="Interactive ECG waveform. Drag to select a time region."
          className="ecg-plot"
          data={data}
          layout={layout}
          onSelect={selected}
          onRange={ranged}
          onClick={(event) => {
            const n = event.points[0]?.customdata;
            if (typeof n === 'number') onBeat(n);
          }}
        />
        {busy && (
          <div className="plot-loading">
            <span className="spinner" />
            Loading samples…
          </div>
        )}
        {error && <p className="error plot-error">{error}</p>}
      </div>
      {qualityEvidence ? (
        <p className="muted" style={{ fontSize: 12 }}>
          Bottom strip: descriptive assessment attempted (blue-gray), excluded or invalid
          (red), unassessed (gray). Amber shading marks artifact evidence. See
          Signal Quality for intervals and explanations; assessed does not mean
          verified usable or clean.
        </p>
      ) : (
        <p className="muted" style={{ fontSize: 12 }}>
          Quality evidence is loading or unavailable; no evidence strip is displayed.
        </p>
      )}
      <div className="graph-foot">
        <span>
          <MousePointer2
            size={11}
            style={{ display: 'inline', marginRight: 5 }}
          />
          {drag === 'select'
            ? 'Drag across the waveform to select a region'
            : drag === 'pan'
              ? 'Drag to pan · scroll to zoom'
              : 'Drag to zoom · double-click to reset'}
        </span>
        <span className="mono">
          {signal?.displayed_samples.toLocaleString() || '…'} /{' '}
          {signal?.original_samples.toLocaleString() || '…'} samples
        </span>
      </div>
      <div className="minimap">
        <svg
          viewBox="0 0 1000 50"
          preserveAspectRatio="none"
          aria-label="Full recording overview"
        >
          <path d={miniPath} fill="none" stroke="#3d6d5c" strokeWidth="1" />
          {analysis.events
            .filter((e) => e.end_time - e.start_time < 10)
            .map((e) => (
              <line
                key={e.id}
                x1={(e.start_time / duration) * 1000}
                x2={(e.start_time / duration) * 1000}
                y1="0"
                y2="47"
                stroke="#c39658"
                opacity=".6"
              />
            ))}
          <rect
            x={(viewport.start / duration) * 1000}
            width={((viewport.end - viewport.start) / duration) * 1000}
            y="1"
            height="46"
            fill="#61cbab"
            fillOpacity=".08"
            stroke="#589d84"
          />
        </svg>
        <Slider
          aria-label="Timeline viewport"
          min={0}
          max={duration}
          step={0.01}
          value={[viewport.start, viewport.end]}
          onValueChange={(value) => {
            if (Array.isArray(value) && value[1] - value[0] > 0.1)
              onViewport({ start: value[0], end: value[1] });
          }}
        />
        <div className="minimap-labels">
          <span>00:00</span>
          <span>
            <button
              className="icon-button"
              aria-label="Scroll earlier"
              onClick={() => shift(-5)}
            >
              <ChevronLeft size={12} />
            </button>{' '}
            {timeLabel(viewport.start)} — {timeLabel(viewport.end)}{' '}
            <button
              className="icon-button"
              aria-label="Scroll later"
              onClick={() => shift(5)}
            >
              <ChevronRight size={12} />
            </button>
          </span>
          <span>{timeLabel(duration)}</span>
        </div>
      </div>
      <DelineationPanel
        enabled={delineationEnabled}
        loading={delineationLoading}
        error={delineationError}
        result={delineation}
      />
    </section>
  );
}
