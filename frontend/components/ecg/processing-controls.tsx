'use client';
import { useState } from 'react';
import {
  SlidersHorizontal,
  RotateCcw,
  Check,
  Layers,
  FlaskConical,
} from 'lucide-react';
import { Choice, Toggle } from '@/components/controls';
import type { Mode, ProcessingConfig, Recording } from '@/types/ecg';
export function ProcessingControls({
  recording,
  busy,
  onApply,
  onMode,
  mode,
  advanced,
  onAdvanced,
  mobileOpen,
}: {
  recording: Recording;
  busy: boolean;
  onApply: (c: ProcessingConfig) => void;
  onMode: (m: Mode) => void;
  mode: Mode;
  advanced: boolean;
  onAdvanced: (v: boolean) => void;
  mobileOpen: boolean;
}) {
  const current = recording.analysis.processing_config,
    [draft, setDraft] = useState(current);
  const update = <K extends keyof ProcessingConfig>(
    key: K,
    value: ProcessingConfig[K],
  ) => setDraft((c) => ({ ...c, [key]: value }));
  const invalid =
    draft.lowcut >= draft.highcut ||
    (draft.bandpass_enabled &&
      draft.highcut >= recording.analysis.summary.sampling_rate / 2) ||
    (draft.notch_enabled &&
      draft.notch_frequency >= recording.analysis.summary.sampling_rate / 2) ||
    !Number.isFinite(draft.lowcut) ||
    draft.lowcut < 0.05 ||
    draft.filter_order < 1 ||
    draft.filter_order > 8;
  const dirty = JSON.stringify(draft) !== JSON.stringify(current);
  return (
    <aside
      className={`panel processing-panel ${mobileOpen ? 'mobile-open' : ''}`}
    >
      <div className="panel-title">
        <SlidersHorizontal size={15} /> Processing
      </div>
      <div className="control-body">
        <div className="control-group">
          <h3>SIGNAL FILTERS</h3>
          <Toggle
            label="Band-pass filter"
            checked={draft.bandpass_enabled}
            onChange={(v) => update('bandpass_enabled', v)}
            help="Removes slow baseline changes and high-frequency noise. Filtering can alter morphology."
          />
          <div className="filter-grid">
            <label className="filter-unit">
              High-pass
              <input
                aria-label="High-pass cutoff"
                type="number"
                min={0.05}
                step={0.1}
                value={draft.lowcut}
                onChange={(e) => update('lowcut', Number(e.target.value))}
              />
              <small>Hz</small>
            </label>
            <label className="filter-unit">
              Low-pass
              <input
                aria-label="Low-pass cutoff"
                type="number"
                min={1}
                step={1}
                value={draft.highcut}
                onChange={(e) => update('highcut', Number(e.target.value))}
              />
              <small>Hz</small>
            </label>
          </div>
          <label className="field">
            Butterworth order{' '}
            <span
              className="help"
              title="Band-pass has 2N poles. Forward/backward application doubles the effective order."
            >
              ⓘ
            </span>
            <Choice
              label="Filter order"
              value={String(draft.filter_order)}
              onChange={(v) => update('filter_order', Number(v))}
              options={['1', '2', '3', '4', '5', '6', '7', '8']}
            />
          </label>
          <p className="control-caption">
            Zero-phase, forward / backward
            <br />
            Original signal preserved
          </p>
        </div>
        <div className="control-group">
          <Toggle
            label="Baseline removal"
            checked={draft.baseline_removal}
            onChange={(v) => update('baseline_removal', v)}
            help="A separate 0.5 Hz high-pass stage. When band-pass is enabled, it also attenuates slow drift."
          />
          <p className="control-caption">0.5 Hz · 2nd-order high-pass</p>
        </div>
        <div className="control-group">
          <Toggle
            label="Notch filter"
            checked={draft.notch_enabled}
            onChange={(v) => update('notch_enabled', v)}
            help="Suppresses mains interference around 50 or 60 Hz, Q=30."
          />
          <div style={{ marginTop: 12 }}>
            <Choice
              label="Notch frequency"
              value={String(draft.notch_frequency)}
              onChange={(v) => update('notch_frequency', Number(v) as 50 | 60)}
              options={[
                { value: '50', label: '50 Hz · mains' },
                { value: '60', label: '60 Hz · mains' },
              ]}
            />
          </div>
          <button
            className="button primary"
            disabled={busy || invalid || !dirty}
            onClick={() => onApply(draft)}
          >
            {busy ? <span className="spinner" /> : <Check size={15} />}{' '}
            {busy ? 'Processing…' : 'Apply filters'}
          </button>
          {invalid && (
            <p className="control-caption" style={{ color: '#e5b583' }}>
              Check cutoff order and Nyquist limit (
              {recording.analysis.summary.sampling_rate / 2} Hz).
            </p>
          )}
          <button
            className="text-button"
            onClick={() =>
              setDraft({
                ...current,
                bandpass_enabled: true,
                lowcut: 0.5,
                highcut: Math.min(
                  40,
                  recording.analysis.summary.sampling_rate * 0.4,
                ),
                filter_order: 4,
                baseline_removal: true,
                notch_enabled: false,
                notch_frequency: 50,
              })
            }
          >
            <RotateCcw size={12} /> Reset recommended settings
          </button>
        </div>
        <div className="control-group">
          <h3>
            <Layers size={12} style={{ display: 'inline' }} /> PROCESSING
            PIPELINE
          </h3>
          {(
            [
              ['Raw ECG', 'Raw'],
              ['Baseline removal', 'Baseline'],
              ['Band-pass', 'Band-pass'],
              ['Notch / final signal', 'Filtered'],
              ['R-peak detection', 'Detected beats'],
              ['Beat analysis', 'Annotated'],
            ] as [string, Mode][]
          ).map(([name, value], i) => (
            <button
              key={name}
              className={`stage-button ${mode === value ? 'active' : ''}`}
              onClick={() => onMode(value)}
            >
              <span className="stage-number">{i + 1}</span>
              {name}
            </button>
          ))}
        </div>
        <div className="control-group">
          <Toggle
            label="Advanced mode"
            checked={advanced}
            onChange={onAdvanced}
          />
          <p className="control-caption">
            <FlaskConical size={11} style={{ display: 'inline' }} /> Algorithm
            settings and numerical details
          </p>
        </div>
      </div>
    </aside>
  );
}
