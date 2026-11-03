'use client';
import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import type { QualityEvidence } from '@/types/ecg';

/** Results are accepted only for the current recording, revision, and known channel. */
export function useQualityEvidence(
  id: string,
  revision: string,
  channel?: string,
) {
  const key = `${id}:${revision}:${channel ?? 'unknown'}`;
  const [result, setResult] = useState<{
    key: string;
    value: QualityEvidence;
  } | null>(null);
  const [failure, setFailure] = useState<{
    key: string;
    message: string;
  } | null>(null);
  useEffect(() => {
    if (!revision) return;
    const controller = new AbortController();
    api<QualityEvidence>(`/ecg/${id}/quality/evidence`, {
      signal: controller.signal,
    })
      .then((value) => {
        if (
          value.recording_id !== id ||
          value.revision !== revision ||
          (channel && value.channel !== channel)
        ) {
          setFailure({
            key,
            message:
              'Quality evidence does not match this recording revision or channel.',
          });
          return;
        }
        setResult({ key, value });
      })
      .catch((error) => {
        if (error.name !== 'AbortError')
          setFailure({ key, message: error.message });
      });
    return () => controller.abort();
  }, [id, revision, channel, key]);
  const evidence = result?.key === key ? result.value : null;
  const error = failure?.key === key ? failure.message : '';
  return { evidence, error, loading: !evidence && !error };
}
