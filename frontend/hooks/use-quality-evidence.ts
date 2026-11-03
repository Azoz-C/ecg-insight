'use client';
import { useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';
import type { QualityEvidence, Region } from '@/types/ecg';

// Deliberately below the API's maximum: bounded work and a usable viewport.
export const MAX_QUALITY_VIEW_SECONDS = 300;
const MAX_QUALITY_VIEW_SAMPLES = 500_000;
const CACHE_SIZE = 8;
// This pins the cache contract to the backend evidence method, including its artifact rules.
const EVIDENCE_METHOD_VERSION = 'localized-input-evidence-v1.1';
type EvidenceRequest = {
  id: string;
  revision: string;
  channel?: string;
  samplingRate?: number;
  sampleCount?: number;
  region?: Region;
};

/** Fetch only the visible/selected interval. Cache entries never cross identity or bounds. */
export function useQualityEvidence({
  id,
  revision,
  channel,
  samplingRate,
  sampleCount,
  region,
}: EvidenceRequest) {
  const valid = Boolean(
    revision &&
    region &&
    Number.isFinite(region.start) &&
    Number.isFinite(region.end) &&
    samplingRate &&
    Number.isFinite(samplingRate) &&
    samplingRate > 0 &&
    sampleCount &&
    Number.isSafeInteger(sampleCount) &&
    sampleCount > 0,
  );
  const start = valid
    ? Math.max(
        0,
        Math.min(sampleCount!, Math.floor(region!.start * samplingRate!)),
      )
    : 0;
  const requestedEnd = valid
    ? Math.max(
        0,
        Math.min(
          sampleCount!,
          Math.floor(region!.end * samplingRate! + 1e-7) + 1,
        ),
      )
    : 0;
  const end = valid
    ? Math.min(
        requestedEnd,
        start +
          Math.min(
            MAX_QUALITY_VIEW_SAMPLES,
            Math.max(1, Math.floor(MAX_QUALITY_VIEW_SECONDS * samplingRate!)),
          ),
      )
    : 0;
  const partial = valid && end < requestedEnd;
  const invalidRange = valid && start >= end;
  const key = JSON.stringify([
    id,
    revision,
    channel ?? null,
    samplingRate ?? null,
    sampleCount ?? null,
    EVIDENCE_METHOD_VERSION,
    start,
    end,
  ]);
  const cache = useRef(new Map<string, QualityEvidence>());
  const [result, setResult] = useState<{
    key: string;
    value: QualityEvidence;
  } | null>(null);
  const [failure, setFailure] = useState<{
    key: string;
    message: string;
  } | null>(null);
  useEffect(() => {
    if (!valid || invalidRange) return;
    const cached = cache.current.get(key);
    if (cached) {
      cache.current.delete(key);
      cache.current.set(key, cached);
      setResult({ key, value: cached });
      return;
    }
    const controller = new AbortController();
    setFailure(null);
    api<QualityEvidence>(
      `/ecg/${id}/quality/evidence?start_sample=${start}&end_sample=${end}`,
      { signal: controller.signal },
    )
      .then((value) => {
        if (controller.signal.aborted) return;
        if (
          value.recording_id !== id ||
          value.revision !== revision ||
          (channel && value.channel !== channel) ||
          value.sampling_rate !== samplingRate ||
          value.start_sample !== start ||
          value.end_sample !== end ||
          value.method_version !== EVIDENCE_METHOD_VERSION
        ) {
          setFailure({
            key,
            message:
              'Quality evidence does not match this recording revision, channel, sampling rate, interval, or method version.',
          });
          return;
        }
        cache.current.set(key, value);
        while (cache.current.size > CACHE_SIZE)
          cache.current.delete(cache.current.keys().next().value!);
        setResult({ key, value });
      })
      .catch((error) => {
        if (!controller.signal.aborted && error.name !== 'AbortError')
          setFailure({ key, message: error.message });
      });
    return () => controller.abort();
  }, [
    id,
    revision,
    channel,
    samplingRate,
    start,
    end,
    valid,
    invalidRange,
    key,
  ]);
  const error = !valid
    ? 'Recording revision, sample count, sampling rate, or view bounds are unavailable.'
    : invalidRange
    ? 'The selected interval contains no samples.'
    : failure?.key === key
      ? failure.message
      : '';
  const evidence = !error && result?.key === key ? result.value : null;
  return {
    evidence,
    error,
    loading: valid && !evidence && !error,
    partial,
    loadedStart: valid ? start / samplingRate! : 0,
    loadedEnd: valid ? end / samplingRate! : 0,
  };
}
