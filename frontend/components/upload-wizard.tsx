'use client';
import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  Upload,
  FileText,
  ArrowRight,
  ShieldCheck,
  Activity,
} from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { ImportConfiguration } from '@/components/import-configuration';
import { api, post } from '@/lib/api';
import type { Recording, UploadInspection } from '@/types/ecg';

export function UploadWizard({
  open,
  onOpenChange,
  recording,
  onReconfigured,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  recording?: Recording;
  onReconfigured?: (r: Recording) => void;
}) {
  const router = useRouter(),
    input = useRef<HTMLInputElement>(null);
  const [inspection, setInspection] = useState<UploadInspection | null>(null);
  const [busy, setBusy] = useState(''),
    [error, setError] = useState(''),
    [drag, setDrag] = useState(false);
  async function inspect(file?: File) {
    if (!file) return;
    setError('');
    setBusy('Inspecting file columns…');
    try {
      const form = new FormData();
      form.append('file', file);
      setInspection(
        await api<UploadInspection>('/ecg/upload', {
          method: 'POST',
          body: form,
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy('');
    }
  }
  useEffect(() => {
    if (!recording) return;
    const controller = new AbortController();
    api<UploadInspection>(`/ecg/${recording.id}/inspection`, {
      signal: controller.signal,
    })
      .then(setInspection)
      .catch((e) => {
        if (e.name !== 'AbortError') setError(e.message);
      });
    return () => controller.abort();
  }, [recording]);
  function complete(r: Recording) {
    setInspection(null);
    onOpenChange(false);
    if (onReconfigured) onReconfigured(r);
    else router.push(`/workspace/${r.id}`);
  }
  async function demo() {
    setBusy('Processing synthetic ECG…');
    setError('');
    try {
      complete(await post<Recording>('/ecg/demo'));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy('');
    }
  }
  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        if (!busy) onOpenChange(v);
      }}
    >
      <DialogContent className="import-dialog">
        <DialogTitle>
          {inspection || recording
            ? 'Configure Recording'
            : 'Bring your signal into focus.'}
        </DialogTitle>
        <DialogDescription>
          {inspection || recording
            ? 'Choose the ECG channel and confirm its timing and units before analysis.'
            : 'Upload an ECG recording or explore the built-in synthetic sample.'}
        </DialogDescription>
        {!inspection ? (
          recording ? (
            <p className="muted">Inspecting original source file…</p>
          ) : (
            <>
              <button
                className={`dropzone ${drag ? 'dragging' : ''}`}
                disabled={!!busy}
                onClick={() => input.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDrag(true);
                }}
                onDragLeave={() => setDrag(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDrag(false);
                  void inspect(e.dataTransfer.files[0]);
                }}
              >
                <Upload size={30} />
                <strong>Drop your ECG file here</strong>
                <span>or click to browse</span>
                <small>
                  CSV or TXT · Up to 25 MB · Up to 2 million samples
                </small>
              </button>
              <input
                aria-label="ECG file"
                ref={input}
                type="file"
                accept=".csv,.txt"
                className="sr-only"
                onChange={(e) => void inspect(e.target.files?.[0])}
              />
              <button
                className="demo-choice"
                onClick={() => void demo()}
                disabled={!!busy}
              >
                <span className="brand-symbol">
                  <Activity />
                </span>
                <span>
                  <strong>Synthetic ECG Demo</strong>
                  <small>
                    A 60-second signal with noise and unusual intervals
                  </small>
                </span>
                <ArrowRight size={20} />
              </button>
            </>
          )
        ) : (
          <>
            <div className="file-chip">
              <FileText size={20} />
              <span>
                {inspection.filename}
                <small>
                  {inspection.rows.toLocaleString()} samples ·{' '}
                  {inspection.columns.length} columns
                </small>
              </span>
              {!recording && (
                <button
                  className="text-button"
                  disabled={!!busy}
                  onClick={() => setInspection(null)}
                >
                  Change
                </button>
              )}
            </div>
            <ImportConfiguration
              key={inspection.upload_id}
              inspection={inspection}
              existing={recording?.import_configuration}
              recordId={recording?.id}
              onComplete={complete}
              onBusy={(v) =>
                setBusy(v ? 'Processing confirmed ECG configuration…' : '')
              }
            />
          </>
        )}
        {busy && (
          <output className="processing-status">
            <span className="spinner" />
            {busy}
          </output>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="privacy-note">
          <ShieldCheck size={18} />
          <p>
            ECG files may contain sensitive health information. Avoid uploading
            identifiable patient recordings unless you have permission. Files
            are stored privately on this server.
          </p>
        </div>
      </DialogContent>
    </Dialog>
  );
}
