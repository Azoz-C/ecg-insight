'use client';
import { useEffect, useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { Choice, Toggle } from '@/components/controls';
import { api, format, post } from '@/lib/api';
import type {
  ColumnInspection,
  ConfirmedImport,
  Recording,
  UploadInspection,
} from '@/types/ecg';

function Preview({ column }: { column: ColumnInspection }) {
  const values = column.preview_values.filter((v): v is number => v !== null);
  const min = Math.min(...values),
    max = Math.max(...values);
  const span = max - min || 1;
  const last = column.preview_indices.at(-1) || 1;
  let pen = false;
  let path = '';
  for (let i = 0; i < column.preview_values.length; i++) {
    const v = column.preview_values[i];
    if (v === null) {
      pen = false;
      continue;
    }
    const command = pen ? 'L' : 'M';
    pen = true;
    path += `${command}${((column.preview_indices[i] / last) * 520).toFixed(2)},${(65 - ((v - min) / span) * 55).toFixed(2)} `;
  }
  return (
    <svg
      viewBox="0 0 520 75"
      preserveAspectRatio="none"
      aria-label={`${column.name} waveform preview`}
    >
      <title>{column.name} waveform preview</title>
      <path
        d={path}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

export function ImportConfiguration({
  inspection,
  existing,
  recordId,
  onComplete,
  onBusy,
}: {
  inspection: UploadInspection;
  existing?: ConfirmedImport | null;
  recordId?: string;
  onComplete: (recording: Recording) => void;
  onBusy: (busy: boolean) => void;
}) {
  const [signal, setSignal] = useState(existing?.selected_signal_column || '');
  const [time, setTime] = useState(
    existing
      ? existing.selected_time_column || ''
      : inspection.suggested_time_column || '',
  );
  const [timeUnit, setTimeUnit] = useState(
    existing?.time_units ?? inspection.suggested_time_unit ?? '',
  );
  const [manualFs, setManualFs] = useState(
    existing?.sampling_rate_source === 'user_entered'
      ? String(existing.sampling_rate)
      : '',
  );
  const [override, setOverride] = useState(
    !!existing?.selected_time_column &&
      existing.sampling_rate_source === 'user_entered',
  );
  const [units, setUnits] = useState(existing?.signal_units || 'Unknown');
  const [gain, setGain] = useState(
    existing?.adc_mv_per_count ? String(existing.adc_mv_per_count) : '',
  );
  const [offset, setOffset] = useState(String(existing?.adc_offset || 0));
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  const [previews, setPreviews] = useState<{
    fs: number;
    columns: ColumnInspection[];
  } | null>(null);
  const selected = inspection.column_details.find((c) => c.name === signal);
  const timing = inspection.column_details.find((c) => c.name === time);
  const factor = ({ s: 1, ms: 0.001, us: 0.000001 } as Record<string, number>)[
    timeUnit
  ];
  const detected =
    timing?.time_candidate && timing.median_interval && factor
      ? 1 / (timing.median_interval * factor)
      : null;
  const fs = time && !override ? detected : manualFs ? Number(manualFs) : null;
  const validFs = fs !== null && Number.isFinite(fs) && fs >= 50 && fs <= 10000;
  const duration = validFs
    ? time && !override && timing?.timestamp_span != null
      ? timing.timestamp_span * factor
      : inspection.rows / fs!
    : null;
  const candidates = inspection.numeric_columns.filter((c) => c !== time);
  const issues: string[] = [];
  if (!signal) issues.push('Select the ECG signal channel.');
  if (signal && signal === time)
    issues.push('Choose different signal and time columns.');
  if (time && !timeUnit)
    issues.push('Confirm the time unit to calculate sampling rate.');
  if (time && !timing?.monotonic)
    issues.push(
      'Time must be complete and strictly increasing; duplicate or reversed timestamps cannot be used.',
    );
  if (time && timing?.irregularity != null && timing.irregularity > 0.01)
    issues.push(
      'Irregular sampling detected. Please confirm the sampling rate. Resample the source to a uniform grid before using these timestamps.',
    );
  if (!validFs)
    issues.push(
      fs === null
        ? 'Sampling rate required.'
        : 'The existing ECG pipeline supports 50–10,000 Hz. Check the rate and time units.',
    );
  if (selected && selected.numeric_samples / inspection.rows < 0.98)
    issues.push(
      'More than 2% of signal samples are missing or nonnumeric. Clean the file first.',
    );
  if (validFs && inspection.rows / fs! < 3)
    issues.push(
      'Extremely short recording: at least 3 seconds of ECG are required.',
    );
  if (
    units === 'ADC counts' &&
    ((gain !== '' && (!Number.isFinite(Number(gain)) || Number(gain) <= 0)) ||
      !Number.isFinite(Number(offset)))
  )
    issues.push(
      'Enter a positive ADC gain and finite offset, or leave gain blank.',
    );

  useEffect(() => {
    if (!validFs || fs === null || busy) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      const path = recordId
        ? `/ecg/${recordId}/inspection`
        : `/ecg/uploads/${inspection.upload_id}/inspection`;
      api<UploadInspection>(`${path}?preview_fs=${fs}`, {
        signal: controller.signal,
      })
        .then((data) => setPreviews({ fs, columns: data.column_details }))
        .catch((e) => {
          if (e.name !== 'AbortError') setError(e.message);
        });
    }, 300);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [fs, validFs, recordId, inspection.upload_id, busy]);

  async function submit() {
    if (issues.length || busy) return;
    setBusy(true);
    onBusy(true);
    setError('');
    try {
      const r = await post<Recording>(
        recordId ? `/ecg/${recordId}/configure` : '/ecg/analyze',
        {
          ...(!recordId ? { upload_id: inspection.upload_id } : {}),
          signal_column: signal,
          time_column: time || null,
          sampling_rate: fs,
          override_sampling_rate: !!time && override,
          time_unit: time ? timeUnit : null,
          units,
          adc_mv_per_count:
            units === 'ADC counts' && gain ? Number(gain) : null,
          adc_offset: units === 'ADC counts' ? Number(offset) : 0,
        },
      );
      onComplete(r);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      onBusy(false);
    }
  }
  const currentPreviews =
    previews?.fs === fs ? previews.columns : inspection.column_details;
  return (
    <fieldset className="import-config" disabled={busy}>
      <p className="muted">
        {inspection.rows.toLocaleString()} samples · {candidates.length} numeric
        signal channels. Choose a channel; waveform shape does not establish its
        signal type.
      </p>
      <div className="mapping-grid">
        <label>
          ECG signal channel
          <Choice
            label="ECG channel"
            value={signal}
            onChange={setSignal}
            options={[
              { value: '', label: 'Select ECG channel' },
              ...candidates,
            ]}
          />
        </label>
        <label>
          Time column
          <Choice
            label="Time column"
            value={time}
            onChange={(v) => {
              setTime(v);
              setTimeUnit(
                inspection.column_details.find((c) => c.name === v)
                  ?.suggested_time_unit || '',
              );
              setOverride(false);
              setManualFs('');
            }}
            options={[
              { value: '', label: 'None' },
              ...inspection.numeric_columns,
            ]}
          />
        </label>
        {time && (
          <label>
            Time unit
            <Choice
              label="Time units"
              value={timeUnit}
              onChange={setTimeUnit}
              options={[
                { value: '', label: 'Confirm time unit' },
                { value: 's', label: 'Seconds' },
                { value: 'ms', label: 'Milliseconds' },
                { value: 'us', label: 'Microseconds' },
              ]}
            />
          </label>
        )}
        <label>
          Signal units
          <Choice
            label="Amplitude units"
            value={units}
            onChange={setUnits}
            options={['Unknown', 'mV', 'µV', 'V', 'ADC counts']}
          />
        </label>
      </div>
      {time && (
        <>
          <p className="muted">
            {detected
              ? `Detected sampling rate: ${format(detected, 3)} Hz · median interval ${format(timing!.median_interval! * factor, 6)} s`
              : 'Sampling rate detection awaits reliable timestamps and confirmed time units.'}
          </p>
          <Toggle
            label="Override timestamp-derived sampling rate"
            checked={override}
            onChange={(v) => {
              setOverride(v);
              setManualFs(
                v && detected ? String(Number(detected.toPrecision(10))) : '',
              );
            }}
          />
        </>
      )}
      <label className="field">
        Sampling rate (Hz)
        <input
          aria-label="Sampling frequency"
          type="number"
          step="any"
          min={50}
          max={10000}
          placeholder="Sampling rate required"
          value={
            time && !override
              ? detected
                ? Number(detected.toPrecision(10))
                : ''
              : manualFs
          }
          readOnly={!!time && !override}
          onChange={(e) => setManualFs(e.target.value)}
        />
      </label>
      {time && override && (
        <p className="muted">
          Manual override uses a uniform grid at your rate for all analysis,
          display times and duration. Original timestamps remain in the source
          file.
        </p>
      )}
      {units === 'ADC counts' && (
        <div className="mapping-grid">
          <label>
            mV per count (optional)
            <input
              aria-label="mV per count"
              type="number"
              step="any"
              value={gain}
              onChange={(e) => setGain(e.target.value)}
            />
          </label>
          <label>
            ADC zero offset
            <input
              aria-label="ADC zero offset"
              type="number"
              step="any"
              value={offset}
              onChange={(e) => setOffset(e.target.value)}
            />
          </label>
        </div>
      )}
      <div className="import-previews" aria-label="Numeric channel previews">
        {currentPreviews
          .filter((c) => candidates.includes(c.name))
          .map((c) => (
            <button
              type="button"
              key={c.name}
              className={`channel-preview ${signal === c.name ? 'selected' : ''}`}
              aria-pressed={signal === c.name}
              aria-label={`Select ${c.name}`}
              onClick={() => setSignal(c.name)}
            >
              <span>
                <strong>{c.name}</strong>
                <small>
                  {signal === c.name ? 'Selected' : 'Select channel'} · range{' '}
                  {format(c.minimum, 4)} to {format(c.maximum, 4)}
                </small>
              </span>
              <Preview column={c} />
              <small>
                Amplitude
                {units === 'Unknown' || signal !== c.name
                  ? ' · units unknown'
                  : ` · source numeric values (${units})`}{' '}
                ·{' '}
                {previews?.fs === fs && validFs
                  ? `${format((c.preview_indices.at(-1) || 0) / fs!, 2)} seconds`
                  : `${(c.preview_indices.at(-1) || 0) + 1} samples (sample index)`}{' '}
                · independent vertical scale
              </small>
              {c.warnings.map((w) => (
                <small key={w}>{w}</small>
              ))}
            </button>
          ))}
      </div>
      <details className="import-details">
        <summary>
          File inspection · all {inspection.columns.length} columns
        </summary>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Column</th>
                <th>Numeric</th>
                <th>Missing / invalid</th>
                <th>Increasing</th>
                <th>Repeated values</th>
              </tr>
            </thead>
            <tbody>
              {inspection.column_details.map((c) => (
                <tr key={c.name}>
                  <td>{c.name}</td>
                  <td>{c.numeric_samples.toLocaleString()}</td>
                  <td>
                    {c.missing_values} / {c.nonnumeric_values}
                  </td>
                  <td>{c.monotonic ? 'Yes' : 'No'}</td>
                  <td>{c.duplicate_timestamps}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <div className="import-summary" aria-label="Recording Configuration">
        <strong>Recording Configuration</strong>
        <dl>
          <dt>Signal</dt>
          <dd>{signal || 'Not selected'}</dd>
          <dt>Samples</dt>
          <dd>{inspection.rows.toLocaleString()}</dd>
          <dt>Sampling rate</dt>
          <dd>
            {validFs
              ? `${format(fs, 3)} Hz · ${time && !override ? 'timestamps' : 'user entered'}`
              : 'Required'}
          </dd>
          <dt>Estimated duration</dt>
          <dd>
            {duration !== null
              ? `${format(duration, 1)} s`
              : 'Awaiting valid timing'}
          </dd>
          <dt>Units</dt>
          <dd>{units}</dd>
          <dt>Time column</dt>
          <dd>
            {time || 'None'}
            {time && timeUnit ? ` (${timeUnit})` : ''}
          </dd>
        </dl>
      </div>
      {recordId && (
        <p className="muted">
          Reanalysis replaces all measurements and clears existing annotations,
          saved regions and assistant conversation because their time and beat
          references may change.
        </p>
      )}
      {issues.length > 0 && (
        <ul className="import-validation" aria-label="Import validation">
          {issues.map((issue) => (
            <li key={issue}>{issue}</li>
          ))}
        </ul>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button
        className="button primary"
        disabled={busy || issues.length > 0}
        onClick={() => void submit()}
      >
        {busy
          ? 'Recalculating ECG…'
          : recordId
            ? 'Confirm & Reanalyze'
            : 'Analyze ECG'}
        <ArrowRight size={16} />
      </button>
    </fieldset>
  );
}
