import { primaryResponse } from './qualified';

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const headers = new Headers(options?.headers);
  if (!(options?.body instanceof FormData))
    headers.set('Content-Type', 'application/json');
  const response = await fetch(`/api${path}`, {
    credentials: 'same-origin',
    ...options,
    headers,
  });
  if (!response.ok) {
    const data = (await response.json().catch(() => ({
      detail: 'The service could not complete this request.',
    }))) as { detail?: string | { msg: string }[] };
    const detail = Array.isArray(data.detail)
      ? data.detail
          .map((e: { msg: string }) => e.msg.replace('Value error, ', ''))
          .join(' ')
      : data.detail;
    throw new Error(detail || `Request failed (${response.status}).`);
  }
  return primaryResponse(await response.json()) as T;
}
export function post<T>(path: string, data?: unknown) {
  return api<T>(path, {
    method: 'POST',
    body: data === undefined ? undefined : JSON.stringify(data),
  });
}
export function format(value: number | null | undefined, digits = 1): string {
  return value == null || !Number.isFinite(value)
    ? '—'
    : value.toLocaleString('en-US', {
        maximumFractionDigits: digits,
        minimumFractionDigits: digits,
      });
}
export function timeLabel(seconds: number) {
  const hundredths = Math.round(seconds * 100);
  return `${Math.floor(hundredths / 6000)
    .toString()
    .padStart(
      2,
      '0',
    )}:${((hundredths % 6000) / 100).toFixed(2).padStart(5, '0')}`;
}
