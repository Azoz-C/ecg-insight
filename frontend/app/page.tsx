'use client';
import Link from 'next/link';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  ArrowRight,
  Play,
  SlidersHorizontal,
  ScanLine,
  MousePointer2,
  Sparkles,
  ArrowUpRight,
} from 'lucide-react';
import { SiteHeader } from '@/components/site-header';
import { post } from '@/lib/api';
import type { Recording } from '@/types/ecg';
function HeroSignal() {
  const points = Array.from({ length: 1800 }, (_, i) => {
    const t = i / 150,
      cycle = t % 1.02;
    let y = 0.025 * Math.sin(t * 2);
    for (const [a, c, w] of [
      [0.12, 0.25, 0.03],
      [-0.16, 0.39, 0.012],
      [1, 0.43, 0.012],
      [-0.25, 0.47, 0.015],
      [0.27, 0.7, 0.06],
    ])
      y += a * Math.exp(-0.5 * ((cycle - c) / w) ** 2);
    return `${((i / 1799) * 1400).toFixed(3)},${(180 - y * 110).toFixed(3)}`;
  }).join(' ');
  return (
    <div className="hero-signal">
      <div className="signal-caption">
        <span>
          <i className="status-dot" /> SIGNAL EXPLORER
        </span>
        <span>SYNTHETIC WAVEFORM · ILLUSTRATION</span>
      </div>
      <svg
        viewBox="0 0 1400 260"
        aria-label="Illustrative synthetic ECG waveform"
      >
        <defs>
          <pattern
            id="smallGrid"
            width="20"
            height="20"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M 20 0 L 0 0 0 20"
              fill="none"
              stroke="#172c29"
              strokeWidth=".5"
            />
          </pattern>
          <pattern
            id="grid"
            width="100"
            height="100"
            patternUnits="userSpaceOnUse"
          >
            <rect width="100" height="100" fill="url(#smallGrid)" />
            <path
              d="M100 0H0V100"
              fill="none"
              stroke="#213831"
              strokeWidth=".7"
            />
          </pattern>
        </defs>
        <rect width="1400" height="260" fill="url(#grid)" />
        <polyline
          className="hero-trace"
          points={points}
          fill="none"
          stroke="#51d6b0"
          strokeWidth="2"
        />
      </svg>
      <div className="signal-axis">
        {Array.from({ length: 13 }, (_, i) => (
          <span key={i}>{i}.0 s</span>
        ))}
      </div>
    </div>
  );
}
export default function Landing() {
  const router = useRouter();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  async function demo() {
    setBusy(true);
    try {
      const r = await post<Recording>('/ecg/demo');
      router.push(`/workspace/${r.id}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <>
      <SiteHeader />
      <main className="landing">
        <div className="hero-top">
          <div className="eyebrow">
            <span className="status-dot" /> PRECISION IN EVERY WAVEFORM
          </div>
          <h1>
            Understand the signal
            <br />
            behind <em>every heartbeat.</em>
          </h1>
          <p className="hero-description">
            From raw recording to meaningful measurements. Clean your ECG,
            explore each beat, and ask better questions about the signal in
            front of you.
          </p>
          <div className="hero-actions">
            <Link href="/workspace" className="button primary">
              Analyze ECG <ArrowUpRight size={18} />
            </Link>
            <button className="button" onClick={demo} disabled={busy}>
              <Play size={15} />
              {busy ? 'Processing sample…' : 'Try Sample Recording'}
            </button>
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <div className="hero-note">
            CSV & TXT recordings <span>·</span> No AI key required{' '}
            <span>·</span> Transparent methods
          </div>
        </div>
        <HeroSignal />
        <div className="workflow">
          <span className="eyebrow">A CLEAR PATH THROUGH YOUR ECG</span>
          <div>
            {['Upload', 'Process', 'Detect', 'Analyze', 'Ask'].map((s, i) => (
              <span key={s}>
                <small>0{i + 1}</small>
                {s}
                {i < 4 && <ArrowRight size={18} />}
              </span>
            ))}
          </div>
        </div>
        <div className="feature-grid">
          {[
            [
              SlidersHorizontal,
              'A cleaner signal',
              'Compare raw and filtered waveforms with adjustable Butterworth and mains-notch filters.',
            ],
            [
              ScanLine,
              'Every beat, in context',
              'Explore detected R-peaks, RR timing, and differences from the average beat.',
            ],
            [
              MousePointer2,
              'Focus on what matters',
              'Select any region. Inspect its measurements and compare it with another section.',
            ],
            [
              Sparkles,
              'Answers grounded in data',
              'An assistant that explains computed results, with references back to your recording.',
            ],
          ].map(([Icon, title, body]) => {
            const I = Icon as typeof SlidersHorizontal;
            return (
              <article key={String(title)}>
                <I size={22} />
                <h2>{String(title)}</h2>
                <p>{String(body)}</p>
              </article>
            );
          })}
        </div>
        <footer>
          For educational and research use. This platform does not provide
          medical diagnoses.
          <Link href="/methods">
            Explore the methods <ArrowUpRight size={14} />
          </Link>
        </footer>
      </main>
    </>
  );
}
