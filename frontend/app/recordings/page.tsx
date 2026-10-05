'use client';
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { Upload, ArrowUpRight, Pencil, Trash2, FileHeart } from 'lucide-react';
import { SiteHeader } from '@/components/site-header';
import { UploadWizard } from '@/components/upload-wizard';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogTitle,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogCancel,
  AlertDialogAction,
} from '@/components/ui/alert-dialog';
import { api, format } from '@/lib/api';
import type { HistoryRow } from '@/types/ecg';
export default function Recordings() {
  const [rows, setRows] = useState<HistoryRow[]>([]),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(''),
    [upload, setUpload] = useState(false),
    [edit, setEdit] = useState<HistoryRow | null>(null),
    [name, setName] = useState(''),
    [deleting, setDeleting] = useState<HistoryRow | null>(null),
    [busy, setBusy] = useState(false);
  const load = useCallback(() => {
    api<HistoryRow[]>('/ecg')
      .then(setRows)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);
  return (
    <>
      <SiteHeader onUpload={() => setUpload(true)} />
      <main className="recordings-page">
        <div className="page-heading">
          <div>
            <span className="eyebrow">YOUR SIGNAL LIBRARY</span>
            <h1>Recordings</h1>
            <p>
              Continue an analysis, revisit your notes, or start with a new
              signal.
            </p>
          </div>
          <button className="button primary" onClick={() => setUpload(true)}>
            <Upload size={17} />
            Upload ECG
          </button>
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <section className="panel table-scroll">
          <table className="history-table">
            <thead>
              <tr>
                {[
                  'Recording',
                  'Date',
                  'Duration',
                  'Average HR',
                  'Quality',
                  'Flags',
                  'Status',
                  '',
                ].map((v, i) => (
                  <th key={i}>{v}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>
                    <Link
                      className="recording-name"
                      href={`/workspace/${row.id}`}
                    >
                      {row.filename}
                      <small>
                        {row.source} · {row.summary.sampling_rate} Hz
                      </small>
                    </Link>
                  </td>
                  <td>
                    {new Date(row.created_at).toLocaleDateString('en-GB')}
                  </td>
                  <td>{format(row.summary.duration, 1)} s</td>
                  <td>
                    {row.measurement_status?.mean_hr.status === 'unavailable' ||
                    row.summary.mean_hr == null
                      ? 'Unavailable'
                      : `${format(row.summary.mean_hr)} BPM`}
                    {row.measurement_status?.mean_hr.status === 'partial' &&
                      ' · Partial'}
                    <small>
                      {' '}
                      · Data coverage{' '}
                      {row.data_coverage?.analysis_eligible_fraction == null
                        ? 'unknown'
                        : `${format(row.data_coverage.analysis_eligible_fraction * 100, 2)}%`}
                    </small>
                  </td>
                  <td>
                    <span style={{ color: '#81d6b4' }}>
                      Research · open quality panel
                    </span>{' '}
                  </td>
                  <td>{row.summary.flags}</td>
                  <td>
                    <span className="badge green">Ready</span>
                  </td>
                  <td>
                    <div className="history-actions">
                      <Link
                        className="icon-button"
                        aria-label={`Open ${row.filename}`}
                        href={`/workspace/${row.id}`}
                      >
                        <ArrowUpRight size={16} />
                      </Link>
                      <button
                        className="icon-button"
                        aria-label={`Rename ${row.filename}`}
                        onClick={() => {
                          setEdit(row);
                          setName(row.filename);
                        }}
                      >
                        <Pencil size={14} />
                      </button>
                      <button
                        className="icon-button"
                        aria-label={`Delete ${row.filename}`}
                        onClick={() => setDeleting(row)}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {loading ? (
            <p className="empty-state" style={{ padding: 30 }}>
              Loading saved recordings…
            </p>
          ) : (
            !rows.length && (
              <div className="empty-workspace" style={{ minHeight: 330 }}>
                <FileHeart size={37} />
                <h2>Your next discovery starts with a signal.</h2>
                <p>No recordings in this browser session yet.</p>
                <button className="button" onClick={() => setUpload(true)}>
                  Upload or load demo
                </button>
              </div>
            )
          )}
        </section>
        <p className="muted" style={{ marginTop: 20 }}>
          Recordings are private to this browser’s session cookie. Clearing
          cookies removes access; files remain on the server until deleted or
          removed by its operator.
        </p>
      </main>
      <UploadWizard open={upload} onOpenChange={setUpload} />
      <Dialog
        open={!!edit}
        onOpenChange={(v) => {
          if (!v) setEdit(null);
        }}
      >
        <DialogContent>
          <DialogTitle>Rename recording</DialogTitle>
          <DialogDescription>
            Use a descriptive name without patient identifiers.
          </DialogDescription>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!edit) return;
              setBusy(true);
              try {
                await api(`/ecg/${edit.id}`, {
                  method: 'PATCH',
                  body: JSON.stringify({ filename: name }),
                });
                setEdit(null);
                load();
              } catch (err) {
                setError((err as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            <input
              aria-label="Recording name"
              required
              value={name}
              maxLength={160}
              onChange={(e) => setName(e.target.value)}
            />
            <button
              className="button primary"
              style={{ marginTop: 14 }}
              disabled={busy || !name.trim()}
            >
              Save name
            </button>
          </form>
        </DialogContent>
      </Dialog>
      <AlertDialog
        open={!!deleting}
        onOpenChange={(v) => {
          if (!v) setDeleting(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogTitle>Delete this recording?</AlertDialogTitle>
          <AlertDialogDescription>
            This removes “{deleting?.filename}”, its signal files, annotations,
            saved selections, and assistant conversation from this server.
          </AlertDialogDescription>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep recording</AlertDialogCancel>
            <AlertDialogAction
              className="button danger"
              disabled={busy}
              onClick={async () => {
                if (!deleting) return;
                setBusy(true);
                try {
                  await api(`/ecg/${deleting.id}`, { method: 'DELETE' });
                  setDeleting(null);
                  load();
                } catch (err) {
                  setError((err as Error).message);
                } finally {
                  setBusy(false);
                }
              }}
            >
              Delete recording
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
