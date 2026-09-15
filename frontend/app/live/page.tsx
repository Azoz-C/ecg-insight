import { SiteHeader } from '@/components/site-header';
import { Radio, Bluetooth, Database, Activity, ArrowRight } from 'lucide-react';
export default function Live() {
  return (
    <>
      <SiteHeader />
      <main className="document-page">
        <span className="badge amber">FUTURE CAPABILITY</span>
        <h1>From the patch to the waveform.</h1>
        <p className="document-lead">
          Live ECG acquisition support is under development. The current
          platform analyzes uploaded files and a clearly labeled synthetic
          recording.
        </p>
        <div className="live-diagram">
          {[
            [Radio, 'ECG patch', 'Future hardware'],
            [Bluetooth, 'Device bridge', 'Browser or companion app'],
            [Database, 'Analysis buffer', 'Timestamped sample batches'],
            [Activity, 'ECG workspace', 'Measurements & visualization'],
          ].map(([Icon, title, note], i) => {
            const I = Icon as typeof Radio;
            return (
              <div key={String(title)}>
                <I size={30} />
                <strong>{String(title)}</strong>
                <small>{String(note)}</small>
                {i < 3 && (
                  <ArrowRight size={16} style={{ margin: '15px auto 0' }} />
                )}
              </div>
            );
          })}
        </div>
        <div className="method-card" style={{ marginTop: 30 }}>
          <h2>A shared data-source interface</h2>
          <p>
            UploadedFileSource and SyntheticSource feed the same processing
            pipeline. FutureBluetoothSource defines the integration point and
            explicitly reports that acquisition is unavailable. Live streaming
            will require packet sequencing, clock-drift handling, drop-out
            detection, bounded buffering, and causal filters with known latency.
            The current zero-phase filters require a complete recording.
          </p>
        </div>
      </main>
    </>
  );
}
