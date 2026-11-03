'use client';
import Link from 'next/link';
import { useCallback, useEffect, useReducer, useState } from 'react';
import {
  Activity,
  FileDown,
  SlidersHorizontal,
  Sparkles,
  X,
  Check,
  ScanLine,
} from 'lucide-react';
import { SiteHeader } from '@/components/site-header';
import { UploadWizard } from '@/components/upload-wizard';
import { ProcessingControls } from './processing-controls';
import { ECGViewer } from './ecg-viewer';
import { SegmentPanel } from './segment-panel';
import { DataCoverageNotice } from './data-coverage';
import { AnalysisTabs } from './analysis-tabs';
import { AnnotationDialog } from './annotation-dialog';
import { ComparePanel } from './compare-panel';
import {
  AssistantPanel,
  type AskIntent,
} from '@/components/assistant/assistant-panel';
import { api, format, post } from '@/lib/api';
import { useQualityEvidence } from '@/hooks/use-quality-evidence';
import { initialWorkspace, workspaceReducer } from '@/lib/workspace-state';
import type {
  Mode,
  ProcessingConfig,
  Recording,
  Region,
  Segment,
} from '@/types/ecg';

export function Workspace({ id }: { id: string }) {
  const [state, dispatch] = useReducer(workspaceReducer, initialWorkspace),
    { recording, viewport, selection, mode, tab, beatIndex } = state;
  const [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [updated, setUpdated] = useState(false),
    [upload, setUpload] = useState(false),
    [settingsOpen, setSettingsOpen] = useState(false),
    [importVersion, setImportVersion] = useState(0),
    [advanced, setAdvanced] = useState(false),
    [controls, setControls] = useState(false),
    [assistant, setAssistant] = useState(false),
    [annotation, setAnnotation] = useState(false),
    [guide, setGuide] = useState(false);
  const [segmentResult, setSegmentResult] = useState<{
      key: string;
      value: Segment;
    } | null>(null),
    [finishedSegment, setFinishedSegment] = useState(''),
    [segmentNonce, setSegmentNonce] = useState(0);
  const [a, setA] = useState<Region | null>(null),
    [b, setB] = useState<Region | null>(null),
    [compare, setCompare] = useState(false),
    [intent, setIntent] = useState<AskIntent | null>(null);
  useEffect(() => {
    const c = new AbortController();
    api<Recording>(`/ecg/${id}`, { signal: c.signal })
      .then((r) => {
        dispatch({ type: 'load', recording: r });
        setA(r.regions.a || null);
        setB(r.regions.b || null);
        if (
          r.source === 'Synthetic ECG Demo' &&
          !localStorage.getItem('ecg-guide-dismissed')
        )
          setGuide(true);
      })
      .catch((e) => {
        if (e.name !== 'AbortError') setError(e.message);
      });
    return () => c.abort();
  }, [id]);
  const revision = recording?.analysis.revision;
  const qualityEvidence = useQualityEvidence({
    id,
    revision: revision ?? '',
    channel: recording?.analysis.qualified?.coverage.channel,
    samplingRate: recording?.analysis.summary.sampling_rate,
    sampleCount: recording?.analysis.summary.samples,
    region: viewport,
  });
  const segmentKey = `${id}:${revision}:${selection?.start}:${selection?.end}:${segmentNonce}`;
  const segment =
    selection && segmentResult?.key === segmentKey ? segmentResult.value : null;
  const segmentBusy = !!selection && finishedSegment !== segmentKey;
  useEffect(() => {
    if (!selection) return;
    const c = new AbortController();
    api<Segment>(`/ecg/${id}/segment/analyze`, {
      method: 'POST',
      body: JSON.stringify(selection),
      signal: c.signal,
    })
      .then((value) => setSegmentResult({ key: segmentKey, value }))
      .catch((e) => {
        if (e.name !== 'AbortError') setError(e.message);
      })
      .finally(() => {
        if (!c.signal.aborted) setFinishedSegment(segmentKey);
      });
    return () => c.abort();
  }, [id, selection, segmentKey]);
  const refresh = useCallback(() => {
    api<Recording>(`/ecg/${id}`)
      .then((r) => dispatch({ type: 'update', recording: r }))
      .catch((e) => setError(e.message));
  }, [id]);
  const setViewport = useCallback(
    (region: Region) => dispatch({ type: 'viewport', region }),
    [],
  );
  const setSelection = useCallback(
    (region: Region) => dispatch({ type: 'select', region }),
    [],
  );
  const setMode = useCallback(
    (mode: Mode) => dispatch({ type: 'mode', mode }),
    [],
  );
  const duration = recording?.analysis.summary.duration || 10;
  const reset = useCallback(
    () => setViewport({ start: 0, end: Math.min(10, duration) }),
    [duration, setViewport],
  );
  const clear = useCallback(() => {
    dispatch({ type: 'select', region: null });
    void api(`/ecg/${id}/selection`, { method: 'DELETE' }).catch((e) =>
      setError(e.message),
    );
  }, [id]);
  const jumpRegion = useCallback(
    (r: Region) => {
      const region = {
        start: Math.max(0, r.start),
        end: Math.min(duration, r.end),
      };
      if (region.end - region.start < 0.1)
        region.end = Math.min(duration, region.start + 0.5);
      setSelection(region);
      setViewport({
        start: Math.max(0, region.start - 1),
        end: Math.min(duration, region.end + 1),
      });
    },
    [duration, setSelection, setViewport],
  );
  const jumpBeat = useCallback(
    (index: number) => {
      const beat = recording?.analysis.beats[index - 1];
      if (!beat) return;
      dispatch({ type: 'beat', index });
      setViewport({
        start: Math.max(0, beat.timestamp - 2),
        end: Math.min(duration, beat.timestamp + 2),
      });
    },
    [recording?.analysis.beats, duration, setViewport],
  );
  const ask = (
    message: string,
    beat?: number,
    comparison?: { a: Region; b: Region },
  ) => {
    setAssistant(true);
    setIntent({ nonce: Date.now(), message, beat, compare: comparison });
  };
  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      if (
        ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) ||
        target.isContentEditable ||
        target.closest('[role="dialog"]')
      )
        return;
      if (event.key.toLowerCase() === 'r') {
        event.preventDefault();
        reset();
      }
      if (event.key.toLowerCase() === 'f')
        setMode(mode === 'Raw' ? 'Filtered' : 'Raw');
      if (event.key === 'Escape') clear();
      if (event.key.toLowerCase() === 'a' && selection) setAnnotation(true);
      if (tab === 'Beats' && event.key === 'ArrowRight') {
        event.preventDefault();
        jumpBeat((beatIndex || 1) + 1);
      }
      if (tab === 'Beats' && event.key === 'ArrowLeft') {
        event.preventDefault();
        jumpBeat((beatIndex || 1) - 1);
      }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, [reset, setMode, mode, clear, selection, tab, beatIndex, jumpBeat]);
  async function apply(config: ProcessingConfig) {
    setBusy(true);
    setError('');
    try {
      const result = await post<Recording>('/ecg/filter', {
        recording_id: id,
        config,
      });
      dispatch({ type: 'update', recording: result });
      setUpdated(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function saveRegion(slot: 'a' | 'b') {
    if (!selection || segmentBusy) return;
    try {
      await post(`/ecg/${id}/regions`, { ...selection, slot });
      if (slot === 'a') setA(selection);
      else setB(selection);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  if (!recording)
    return (
      <>
        <SiteHeader />
        <main className="empty-workspace">
          {error ? (
            <>
              <p className="error">{error}</p>
              <Link className="button" href="/recordings">
                Back to recordings
              </Link>
            </>
          ) : (
            <div className="processing-status">
              <span className="spinner" />
              Loading recording and measurements…
            </div>
          )}
        </main>
      </>
    );
  const s = recording.analysis.summary;
  const measurement = (key: string, value: string) => {
    const status = recording.analysis.qualified?.measurement_status[key];
    return !status || status.status === 'unavailable'
      ? 'Unavailable'
      : value + (status.status === 'partial' ? ' · Partial' : '');
  };
  const stats = [
    [
      'Duration',
      format(s.duration, 2),
      's',
      `${s.samples.toLocaleString()} samples`,
    ],
    [
      'Sampling rate',
      format(s.sampling_rate, 0),
      'Hz',
      recording.units + ' amplitude',
    ],
    [
      'Detected beats',
      measurement('beats', format(s.beats, 0)),
      '',
      'QRS-energy detector',
    ],
    [
      'Average HR',
      measurement('mean_hr', format(s.mean_hr)),
      'BPM',
      'Mean instantaneous HR',
    ],
    [
      'HR range',
      measurement('min_hr', `${format(s.min_hr, 0)}–${format(s.max_hr, 0)}`),
      'BPM',
      'Min / max accepted',
    ],
    [
      'Mean RR',
      measurement('mean_rr', format(s.mean_rr, 0)),
      'ms',
      `${recording.analysis.rhythm.valid_intervals} intervals`,
    ],
    [
      'Signal quality',
      qualityEvidence.evidence ? 'See evidence' : 'Unavailable',
      '',
      'Research / Experimental · see Quality panel',
    ],
    [
      'Review flags',
      measurement('flags', format(s.flags, 0)),
      '',
      'Algorithmic observations',
    ],
  ];
  return (
    <>
      <SiteHeader onUpload={() => setUpload(true)} />
      <main>
        <div className="workspace-heading">
          <div>
            <h1>
              {recording.filename}{' '}
              <span className="badge green">
                {recording.source === 'Synthetic ECG Demo'
                  ? 'SYNTHETIC DEMO'
                  : 'ECG RECORDING'}
              </span>
            </h1>
            <p className="muted">
              Single-channel analysis{' '}
              <span style={{ margin: '0 8px' }}> / </span>
              {new Date(recording.created_at).toLocaleDateString('en-GB', {
                day: 'numeric',
                month: 'short',
                year: 'numeric',
              })}
              <span style={{ margin: '0 8px' }}> / </span>Saved to this browser
              session
            </p>
            {recording.source === 'Uploaded ECG' &&
              !recording.import_configuration && (
                <p className="muted">
                  Legacy import: verify the channel, sampling rate and units in
                  Recording Settings.
                </p>
              )}
          </div>
          <div className="heading-actions">
            {recording.source === 'Uploaded ECG' && (
              <button
                className="button small"
                disabled={busy}
                onClick={() => setSettingsOpen(true)}
              >
                Recording Settings
              </button>
            )}
            <span className="workspace-status">
              <Check size={13} />
              {updated ? 'Analysis updated' : 'Analysis ready'}
            </span>
            <button
              className="button small mobile-controls-button"
              onClick={() => setControls((v) => !v)}
            >
              <SlidersHorizontal size={14} />
              Controls
            </button>
            <button
              className="button small mobile-assistant-button"
              onClick={() => setAssistant((v) => !v)}
            >
              <Sparkles size={14} />
              Assistant
            </button>
            <Link className="button small" href={`/report/${id}`}>
              <FileDown size={14} />
              Export report
            </Link>
          </div>
        </div>
        <DataCoverageNotice value={recording.analysis.qualified} />
        <div className="summary-strip">
          {stats.map(([label, value, unit, note], i) => (
            <div
              key={label}
              className={`stat ${i === 3 || i === 6 ? 'highlight' : ''}`}
            >
              <div className="stat-label">{label}</div>
              <div className="stat-value">
                {value}
                <small>{unit}</small>
              </div>
              <div className="stat-note">{note}</div>
            </div>
          ))}
        </div>
        {error && (
          <div className="error workspace-error" role="alert">
            {error}
            <button
              className="icon-button"
              aria-label="Dismiss error"
              onClick={() => setError('')}
            >
              <X size={14} />
            </button>
          </div>
        )}
        <div className="workspace-grid">
          <ProcessingControls
            key={revision}
            recording={recording}
            busy={busy}
            onApply={(c) => void apply(c)}
            mode={mode}
            onMode={setMode}
            advanced={advanced}
            onAdvanced={setAdvanced}
            mobileOpen={controls}
          />
          <div className="main-column">
            {guide && (
              <div className="guide">
                <ScanLine size={18} />
                <span>
                  This is your ECG timeline. Triangles mark detected R-peaks.
                  Drag across the signal to analyze a region, then ask the
                  assistant about your selection.
                </span>
                <button
                  className="icon-button"
                  aria-label="Dismiss guide"
                  onClick={() => {
                    setGuide(false);
                    localStorage.setItem('ecg-guide-dismissed', '1');
                  }}
                >
                  <X size={13} />
                </button>
              </div>
            )}
            {qualityEvidence.partial && (
              <p className="warning-note" role="note">
                Only {format(qualityEvidence.loadedStart, 2)}–
                {format(qualityEvidence.loadedEnd, 2)} seconds of this view are
                being loaded for quality evidence. The rest is unloaded, not
                assessed. Pan or zoom to load another interval.
              </p>
            )}
            <ECGViewer
              key={`viewer:${id}:${importVersion}`}
              recording={recording}
              qualityEvidence={qualityEvidence.evidence}
              viewport={viewport}
              selection={selection}
              mode={mode}
              onMode={setMode}
              onViewport={setViewport}
              onSelect={setSelection}
              onBeat={jumpBeat}
              onReset={reset}
              advanced={advanced}
            />
            <SegmentPanel
              selection={selection}
              segment={segment}
              busy={segmentBusy}
              duration={duration}
              onSelect={setSelection}
              onAnalyze={() => setSegmentNonce((n) => n + 1)}
              onAsk={() =>
                ask('Why does this selected section look different?')
              }
              onClear={clear}
              onAnnotate={() => setAnnotation(true)}
              onSaveA={() => {
                void saveRegion('a');
              }}
              onSaveB={() => {
                void saveRegion('b');
              }}
              hasA={!!a}
              hasB={!!b}
              onCompare={() => setCompare(true)}
            />
            {compare && a && b && (
              <ComparePanel
                key={`${revision}:${a.start}:${a.end}:${b.start}:${b.end}`}
                recording={recording}
                a={a}
                b={b}
                onAsk={() =>
                  ask('Compare Segment A with Segment B.', undefined, { a, b })
                }
                onClose={() => setCompare(false)}
              />
            )}
            <AnalysisTabs
              key={`tabs:${id}:${importVersion}`}
              recording={recording}
              qualityEvidence={qualityEvidence}
              tab={tab}
              onTab={(tab) => dispatch({ type: 'tab', tab })}
              onRegion={jumpRegion}
              beatIndex={beatIndex}
              onBeat={jumpBeat}
              onAskBeat={(n) =>
                ask(`Explain Beat ${n} and why it was flagged.`, n)
              }
              onRefresh={refresh}
            />
            {advanced && (
              <section className="panel advanced">
                <div className="panel-title">
                  <Activity size={16} />
                  Advanced / research details
                </div>
                <div className="tab-body">
                  <p className="muted">
                    Analysis revision {revision} ·{' '}
                    {recording.analysis.debug.latency_ms} ms processing
                  </p>
                  <pre>{JSON.stringify(recording.analysis.debug, null, 2)}</pre>
                </div>
              </section>
            )}
          </div>
          <AssistantPanel
            key={`assistant:${id}:${importVersion}`}
            recording={recording}
            selection={selection}
            beatIndex={beatIndex}
            intent={intent}
            onRegion={jumpRegion}
            onBeat={jumpBeat}
            mobileOpen={assistant}
            onClose={() => setAssistant(false)}
          />
        </div>
        <footer className="workspace-foot">
          <span>
            ECG Insight · Research and educational analysis. No medical
            diagnoses.
          </span>
          <span>
            R reset · F raw / filtered · A annotate · Esc clear selection
          </span>
        </footer>
      </main>
      <UploadWizard open={upload} onOpenChange={setUpload} />
      {settingsOpen && (
        <UploadWizard
          open={settingsOpen}
          onOpenChange={setSettingsOpen}
          recording={recording}
          onReconfigured={(r) => {
            dispatch({ type: 'load', recording: r });
            setImportVersion((v) => v + 1);
            setA(null);
            setB(null);
            setCompare(false);
            setIntent(null);
            setSegmentResult(null);
            setUpdated(true);
            setError('');
          }}
        />
      )}
      <AnnotationDialog
        open={annotation}
        onClose={() => setAnnotation(false)}
        recordId={id}
        region={selection}
        onSaved={refresh}
      />
    </>
  );
}
