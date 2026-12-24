'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Sparkles, ArrowUp, ArrowUpRight, ScanLine, X } from 'lucide-react';
import { Choice } from '@/components/controls';
import { api, format, post } from '@/lib/api';
import type {
  AssistantResponse,
  ChatTurn,
  Recording,
  Region,
} from '@/types/ecg';
export type AskIntent = {
  nonce: number;
  message: string;
  beat?: number;
  compare?: { a: Region; b: Region };
};
export function AssistantPanel({
  recording,
  selection,
  beatIndex,
  intent,
  onRegion,
  onBeat,
  mobileOpen,
  onClose,
}: {
  recording: Recording;
  selection: Region | null;
  beatIndex: number | null;
  intent: AskIntent | null;
  onRegion: (r: Region) => void;
  onBeat: (i: number) => void;
  mobileOpen: boolean;
  onClose: () => void;
}) {
  const [turns, setTurns] = useState<ChatTurn[]>([]),
    [input, setInput] = useState(''),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [mode, setMode] = useState('configured'),
    [configured, setConfigured] = useState(false);
  const bottom = useRef<HTMLDivElement>(null),
    intentSeen = useRef<number | null>(null),
    sending = useRef(false);
  useEffect(() => {
    let active = true;
    api<ChatTurn[]>(`/ecg/${recording.id}/conversation`)
      .then((v) => {
        if (active) setTurns(v);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    api<{ ai_configured: boolean }>('/health')
      .then((v) => {
        if (active) setConfigured(v.ai_configured);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [recording.id, recording.analysis.revision]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'nearest' });
  }, [turns, busy]);
  const send = useCallback(
    async (message: string, override?: AskIntent) => {
      if (!message.trim() || sending.current) return;
      sending.current = true;
      setBusy(true);
      setError('');
      setInput('');
      try {
        const response = await post<AssistantResponse>(
          `/ecg/${recording.id}/assistant`,
          {
            message,
            segment: override?.beat ? null : selection,
            beat_index: override?.beat || beatIndex,
            compare: override?.compare || null,
            demo_mode: mode === 'demo',
          },
        );
        setTurns((t) => [
          ...t,
          {
            message,
            response,
            references: { revision: recording.analysis.revision },
          },
        ]);
      } catch (e) {
        setError((e as Error).message);
        setInput(message);
      } finally {
        setBusy(false);
        sending.current = false;
      }
    },
    [recording.id, recording.analysis.revision, selection, beatIndex, mode],
  );
  useEffect(() => {
    if (intent && intent.nonce !== intentSeen.current) {
      intentSeen.current = intent.nonce;
      setInput(intent.message);
    }
  }, [intent]);
  const firstEvent = recording.analysis.events[0];
  const suggestions = selection
    ? [
        'Why does this section look different?',
        'Compare this selected section with the rest of the recording.',
        'Why is the signal noisy here?',
      ]
    : [
        firstEvent
          ? `Why was the event at ${format(firstEvent.start_time, 2)} s flagged?`
          : 'Is this rhythm regular?',
        'How stable is the heart rate?',
        'What filters were applied?',
      ];
  return (
    <aside
      className={`panel assistant-panel ${mobileOpen ? 'mobile-open' : ''}`}
    >
      <div className="assistant-heading">
        <h2>
          <Sparkles size={18} />
          ECG Assistant
          <button
            className="icon-button assistant-mobile-close"
            aria-label="Close assistant"
            onClick={onClose}
          >
            <X size={17} />
          </button>
        </h2>
        <p>Ask questions about this recording.</p>
        <div className="assistant-mode">
          <span className={mode === 'demo' ? 'badge amber' : 'muted'}>
            {mode === 'demo'
              ? 'DEMO EXPLAINER'
              : configured
                ? 'Provider ready'
                : 'Not configured'}
          </span>
          <Choice
            label="Assistant mode"
            value={mode}
            onChange={setMode}
            options={[
              { value: 'configured', label: 'Configured AI' },
              { value: 'demo', label: 'Demo explainer' },
            ]}
          />
        </div>
      </div>
      <div className="assistant-context">
        <ScanLine size={13} />
        {selection
          ? `${format(selection.start, 2)}–${format(selection.end, 2)} s selected`
          : beatIndex
            ? `Beat ${beatIndex} selected`
            : 'Full recording context'}
        <span style={{ marginLeft: 'auto' }}>
          {recording.analysis.summary.beats} beats
        </span>
      </div>
      <div className="chat-scroll">
        {!turns.length && (
          <div className="assistant-intro">
            <div className="assistant-icon">
              <Sparkles size={19} />
            </div>
            <h3>
              Your signal.
              <br />A more informed conversation.
            </h3>
            <p>
              ECG Insight explains signal-processing results and does not
              provide medical diagnosis.
            </p>
            {!configured && mode !== 'demo' && (
              <p style={{ marginTop: 12 }}>
                AI Assistant is not configured. Choose the demo explainer to
                explore measurement-based explanations without an API key.
              </p>
            )}
            <div className="suggestions">
              <span>EXPLORE THIS RECORDING</span>
              {suggestions.map((s) => (
                <button key={s} onClick={() => void send(s)} disabled={busy}>
                  {s}
                  <ArrowUpRight size={13} />
                </button>
              ))}
            </div>
          </div>
        )}
        {turns.map((turn, i) => (
          <article className="chat-turn" key={i}>
            {turn.message ? (
              <div className="chat-question">{turn.message}</div>
            ) : turn.role === 'user' && turn.content ? (
              <div className="chat-question">{turn.content}</div>
            ) : null}
            <div className="chat-meta">
              {turn.response ? (
                <>
                  <Sparkles
                    size={11}
                    style={{ display: 'inline', marginRight: 5 }}
                  />
                  {turn.response.provider === 'demo'
                    ? 'DETERMINISTIC DEMO · NO LLM'
                    : turn.response.provider === 'none'
                      ? 'AI NOT CONFIGURED'
                      : 'ECG ASSISTANT'}
                </>
              ) : (
                'LEGACY HISTORY · EVIDENCE PROVENANCE UNKNOWN'
              )}
              {turn.references?.revision &&
              turn.references.revision !== recording.analysis.revision
                ? ' · PREVIOUS ANALYSIS'
                : ''}
            </div>
            {turn.response ? (
              <div className="chat-answer">{turn.response.answer}</div>
            ) : turn.role === 'assistant' && turn.content ? (
              <div className="chat-answer">{turn.content}</div>
            ) : null}
            <div className="chat-links">
              {(turn.response?.referenced_regions ?? []).map((r, j) => (
                <button key={j} onClick={() => onRegion(r)}>
                  {r.label} ↗
                </button>
              ))}
              {(turn.response?.referenced_beats ?? []).map((n) => (
                <button key={n} onClick={() => onBeat(n)}>
                  Beat {n} ↗
                </button>
              ))}
            </div>
            {turn.response?.evidence_provenance ? (
              <details className="context-details">
                <summary>Evidence provenance</summary>
                <p>
                  Revision {turn.response.evidence_provenance.recording_revision};{' '}
                  {turn.response.evidence_provenance.scope.kind as string}. The context is
                  represented by a SHA-256 fingerprint; the evidence snapshot is not stored.
                </p>
                <p>
                  Adapter: {turn.response.evidence_provenance.adapter}; provider:{' '}
                  {turn.response.evidence_provenance.provider}; model:{' '}
                  {turn.response.evidence_provenance.model ?? 'not applicable'}.
                  {turn.response.evidence_provenance.system_prompt_sha256
                    ? ` System prompt SHA-256: ${turn.response.evidence_provenance.system_prompt_sha256}.`
                    : ''}
                </p>
                <p>
                  Rebuilding requires the same saved analysis revision and context builder. This
                  fingerprint alone cannot replay the evidence.
                </p>
                <pre>
                  {JSON.stringify(turn.response.evidence_provenance, null, 2)}
                </pre>
              </details>
            ) : turn.response && turn.response.provider !== 'greeting' ? (
              <p className="muted">Evidence provenance unknown for this saved response.</p>
            ) : null}
            {turn.response?.context && (
              <details className="context-details">
                <summary>View measured context</summary>
                <pre>{JSON.stringify(turn.response.context, null, 2)}</pre>
              </details>
            )}
          </article>
        ))}
        {busy && (
          <div className="processing-status">
            <span className="spinner" />
            Preparing explanation…
          </div>
        )}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <div ref={bottom} />
      </div>
      <div className="chat-input">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void send(
              input,
              intent && input === intent.message ? intent : undefined,
            );
          }}
        >
          <textarea
            aria-label="Ask the ECG Assistant"
            placeholder={
              selection
                ? 'Ask about this selected segment…'
                : 'Ask about your ECG…'
            }
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                void send(
                  input,
                  intent && input === intent.message ? intent : undefined,
                );
              }
            }}
            maxLength={2000}
          />
          <button
            aria-label="Send question"
            type="submit"
            disabled={busy || !input.trim()}
          >
            <ArrowUp size={15} />
          </button>
        </form>
        <p className="assistant-disclaimer">
          {mode === 'demo'
            ? 'Demo mode uses deterministic explanations, not an AI model.'
            : 'Configured AI receives measurements and your messages, never raw ECG arrays.'}
        </p>
      </div>
    </aside>
  );
}
