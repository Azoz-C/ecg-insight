'use client';
import { useEffect, useMemo, useState } from 'react';
import { Sparkles, X } from 'lucide-react';
import type { Data } from 'plotly.js';
import { ScientificPlot } from './scientific-plot';
import { MiniMetric } from './segment-panel';
import { DataCoverageNotice } from './data-coverage';
import { api, format, post } from '@/lib/api';
import type { Recording, Region, Segment, SignalData } from '@/types/ecg';
function ComparisonColumn({
  label,
  segment,
  signal,
  units,
}: {
  label: string;
  segment: Segment;
  signal: SignalData | null;
  units: string;
}) {
  const data = useMemo<Data[]>(
    () =>
      signal
        ? [
            {
              type: 'scatter',
              mode: 'lines',
              x: signal.times,
              y: signal.filtered,
              line: { color: '#68d4ac', width: 1.4 },
            },
          ]
        : [],
    [signal],
  );
  return (
    <div className="compare-column">
      <h3>
        Segment {label}{' '}
        <small className="muted">
          {format(segment.start, 2)}–{format(segment.end, 2)} s
        </small>
      </h3>
      <ScientificPlot
        label={`Segment ${label} waveform`}
        data={data}
        layout={{
          margin: { l: 38, r: 10, t: 10, b: 35 },
          yaxis: { title: { text: units } },
        }}
      />
      <DataCoverageNotice value={segment.qualified} />
      <div className="metric-grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
        <MiniMetric
          label="Mean HR"
          status={segment.qualified?.measurement_status.mean_hr}
          value={format(segment.rhythm.mean_hr)}
          unit="BPM"
        />
        <MiniMetric
          label="Mean RR"
          status={segment.qualified?.measurement_status.mean_rr}
          value={format(segment.rhythm.mean_rr, 0)}
          unit="ms"
        />
        <MiniMetric
          label="RR variability"
          status={segment.qualified?.measurement_status.sdrr}
          value={format(segment.rhythm.sdrr)}
          unit="ms"
        />
        <MiniMetric
          label="Signal quality"
          value={
            segment.quality.qdb_quality_class
              ? `Class ${segment.quality.qdb_quality_class}`
              : segment.quality.qdb_status === 'per_window'
                ? 'Per-window classes'
                : 'Unavailable'
          }
          unit="Research"
        />
        <MiniMetric
          label="Morphology correlation"
          status={segment.qualified?.measurement_status.morphology_similarity}
          value={format(segment.morphology_similarity, 3)}
        />
        <MiniMetric
          label="R amplitude"
          status={segment.qualified?.measurement_status.mean_r_amplitude}
          value={format(segment.mean_r_amplitude, 3)}
          unit={units}
        />
        <MiniMetric
          label="Detected beats"
          status={segment.qualified?.measurement_status.beats}
          value={format(segment.beats, 0)}
        />
        <MiniMetric label="Events" value={String(segment.events.length)} />
      </div>
    </div>
  );
}
export function ComparePanel({
  recording,
  a,
  b,
  onAsk,
  onClose,
}: {
  recording: Recording;
  a: Region;
  b: Region;
  onAsk: () => void;
  onClose: () => void;
}) {
  const [result, setResult] = useState<{ a: Segment; b: Segment } | null>(null),
    [signals, setSignals] = useState<SignalData[]>([]),
    [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    Promise.all([
      post<{ a: Segment; b: Segment }>(`/ecg/${recording.id}/compare`, {
        a,
        b,
      }),
      ...[a, b].map((r) =>
        api<SignalData>(
          `/ecg/${recording.id}/signal?start=${r.start}&end=${r.end}&max_points=2000`,
        ),
      ),
    ])
      .then(([r, ...s]) => {
        if (active) {
          setResult(r as { a: Segment; b: Segment });
          setSignals(s as SignalData[]);
        }
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [recording.id, recording.analysis.revision, a, b]);
  return (
    <section className="panel">
      <div className="panel-title">
        Compare segments
        <button
          className="icon-button"
          style={{ marginLeft: 'auto' }}
          aria-label="Close comparison"
          onClick={onClose}
        >
          <X size={16} />
        </button>
      </div>
      <div className="tab-body">
        {result ? (
          <>
            <div className="compare-grid">
              <ComparisonColumn
                label="A"
                segment={result.a}
                signal={signals[0] || null}
                units={recording.units}
              />
              <ComparisonColumn
                label="B"
                segment={result.b}
                signal={signals[1] || null}
                units={recording.units}
              />
            </div>
            <button
              className="button primary small"
              style={{ marginTop: 15 }}
              onClick={onAsk}
            >
              <Sparkles size={14} />
              Ask AI to Compare
            </button>
          </>
        ) : (
          <p className="empty-state">{error || 'Calculating both segments…'}</p>
        )}
      </div>
    </section>
  );
}
