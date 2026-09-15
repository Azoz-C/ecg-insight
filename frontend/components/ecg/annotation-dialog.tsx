'use client';
import { useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { Choice } from '@/components/controls';
import { format, post } from '@/lib/api';
import type { Region } from '@/types/ecg';
export function AnnotationDialog({
  open,
  onClose,
  recordId,
  region,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  recordId: string;
  region: Region | null;
  onSaved: () => void;
}) {
  const [title, setTitle] = useState(''),
    [notes, setNotes] = useState(''),
    [category, setCategory] = useState('Observation'),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        if (!v) onClose();
      }}
    >
      <DialogContent className="import-dialog">
        <DialogTitle>Add an annotation</DialogTitle>
        <DialogDescription>
          {region
            ? `${format(region.start, 2)}–${format(region.end, 2)} seconds`
            : 'Select a region on the ECG first.'}
        </DialogDescription>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!region) return;
            setBusy(true);
            setError('');
            try {
              await post(`/ecg/${recordId}/annotations`, {
                ...region,
                title,
                notes,
                category,
              });
              setTitle('');
              setNotes('');
              onSaved();
              onClose();
            } catch (err) {
              setError((err as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <label className="field">
            Title
            <input
              required
              aria-label="Annotation title"
              value={title}
              maxLength={120}
              onChange={(e) => setTitle(e.target.value)}
            />
          </label>
          <label className="field" style={{ marginTop: 15 }}>
            Category
            <Choice
              label="Annotation category"
              value={category}
              onChange={setCategory}
              options={[
                'Observation',
                'Artifact',
                'Beat',
                'Rhythm',
                'Important',
                'Custom',
              ]}
            />
          </label>
          <label className="field" style={{ marginTop: 15 }}>
            Notes
            <textarea
              aria-label="Annotation notes"
              value={notes}
              maxLength={2000}
              onChange={(e) => setNotes(e.target.value)}
              rows={4}
            />
          </label>
          {error && (
            <p className="error" style={{ marginTop: 12 }}>
              {error}
            </p>
          )}
          <button
            className="button primary"
            style={{ marginTop: 20 }}
            disabled={!region || busy || !title.trim()}
          >
            Save annotation
          </button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
