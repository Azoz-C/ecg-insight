'use client';
import { useState } from 'react';
import { ValidityNotice } from '@/components/ecg/validity-notice';
import { DataCoverageNotice } from './data-coverage';
import { ScanLine, Sparkles, X, Plus, ArrowRightLeft } from 'lucide-react';
import { format } from '@/lib/api';
import type { MeasurementStatus, Region, Segment } from '@/types/ecg';
export function MiniMetric({
  label,
  value,
  unit = '',
  status,
}: {
  label: string;
  value: string;
  unit?: string;
  status?: MeasurementStatus;
}) {
  return (
    <div className="mini-metric">
      <span>{label}</span>
      <strong>
        {status?.status === 'unavailable' || value === '—' || value === 'null'
          ? 'Unavailable'
          : `${value} ${unit}`}
        {status?.status === 'partial' && ' · Partial'}
      </strong>
      {status?.status === 'unavailable' && (
        <small style={{ display: 'block', marginTop: 4 }}>
          {status.reasons.join(', ').replaceAll('_', ' ')}
        </small>
      )}
    </div>
  );
}
export function SegmentPanel({
  selection,
  segment,
  busy,
  duration,
  onSelect,
  onAnalyze,
  onAsk,
  onClear,
  onAnnotate,
  onSaveA,
  onSaveB,
  hasA,
  hasB,
  onCompare,
}: {
  selection: Region | null;
  segment: Segment | null;
  busy: boolean;
  duration: number;
  onSelect: (r: Region) => void;
  onAnalyze: () => void;
  onAsk: () => void;
  onClear: () => void;
  onAnnotate: () => void;
  onSaveA: () => void;
  onSaveB: () => void;
  hasA: boolean;
  hasB: boolean;
  onCompare: () => void;
}) {
  const [start, setStart] = useState('0'),
    [end, setEnd] = useState('5');
  return (
    <section className={`panel ${selection ? 'selection-panel' : ''}`}>
      <div className="selection-title">
        <h3>
          <ScanLine size={16} />
          {selection
            ? `Selected segment · ${format(selection.start, 2)}–${format(selection.end, 2)} s`
            : 'Segment analysis'}
        </h3>
        {selection && (
          <button
            className="icon-button"
            aria-label="Clear selection"
            title="Clear selection (Esc)"
            onClick={onClear}
          >
            <X size={15} />
          </button>
        )}
      </div>
      {selection ? (
        <>
          {segment ? (
            <div className="selection-metrics">
              <MiniMetric
                label="Duration"
                value={format(segment.duration, 2)}
                unit="s"
              />
              <MiniMetric
                label="Detected beats"
                status={segment.qualified?.measurement_status.beats}
                value={format(segment.beats, 0)}
              />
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
                label="Input quality"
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
                status={
                  segment.qualified?.measurement_status.morphology_similarity
                }
                value={format(segment.morphology_similarity, 3)}
              />
              <MiniMetric
                label="Overlapping flags"
                value={String(segment.events.length)}
              />
            </div>
          ) : (
            <p className="selection-copy" style={{ paddingTop: 15 }}>
              {busy
                ? 'Calculating selected-region measurements…'
                : 'Choose Analyze Segment to calculate measurements.'}
            </p>
          )}
          <div className="selection-actions">
            {segment && <DataCoverageNotice value={segment.qualified} />}
            {segment && <ValidityNotice quality={segment.quality} />}
            <button
              className="button small"
              onClick={onAnalyze}
              disabled={busy}
            >
              <ScanLine size={13} />
              Analyze Segment
            </button>
            <button
              className="button primary small"
              onClick={onAsk}
              disabled={!segment || busy}
            >
              <Sparkles size={13} />
              Ask AI About This Segment
            </button>
            <button className="button small" onClick={onAnnotate}>
              <Plus size={13} />
              Annotate
            </button>
            <button
              className="button ghost small"
              onClick={onSaveA}
              disabled={busy}
            >
              {hasA ? 'Replace A' : 'Save as A'}
            </button>
            <button
              className="button ghost small"
              onClick={onSaveB}
              disabled={busy}
            >
              {hasB ? 'Replace B' : 'Save as B'}
            </button>
            {hasA && hasB && (
              <button className="button small" onClick={onCompare}>
                <ArrowRightLeft size={13} />
                Compare A / B
              </button>
            )}
          </div>
          {segment && (
            <p className="selection-copy">{segment.interpretation}</p>
          )}
        </>
      ) : (
        <>
          <p className="selection-empty">
            <ScanLine size={18} />
            Drag across the ECG to analyze a specific region.
          </p>
          <form
            className="selection-manual"
            onSubmit={(e) => {
              e.preventDefault();
              const a = Number(start),
                b = Number(end);
              if (b > a && b <= duration) onSelect({ start: a, end: b });
            }}
          >
            <label>
              Start (s)
              <input
                aria-label="Segment start"
                type="number"
                min={0}
                max={duration}
                step=".01"
                value={start}
                onChange={(e) => setStart(e.target.value)}
              />
            </label>
            <label>
              End (s)
              <input
                aria-label="Segment end"
                type="number"
                min={0.1}
                max={duration}
                step=".01"
                value={end}
                onChange={(e) => setEnd(e.target.value)}
              />
            </label>
            <button className="button small" type="submit">
              Select
            </button>
          </form>
        </>
      )}
    </section>
  );
}
