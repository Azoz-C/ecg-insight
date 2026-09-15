import { QualityMethods } from '@/components/ecg/quality-methods';
import { SiteHeader } from '@/components/site-header';
const methods = [
  {
    n: '01',
    title: 'Signal ingestion & timing',
    text: 'CSV and TXT imports retain the original file. Numeric time values must increase strictly. Sampling frequency is the reciprocal of the median timestamp interval. More than 1% maximum relative interval deviation is rejected; accepted jitter is documented. Display time begins at zero. A manual frequency override is explicit and recorded.',
    formula: 'fs = 1 / median(Δt)',
    note: 'At most 2% missing samples, with internal gaps ≤100 ms, may be linearly interpolated in a new processing representation. Original missing samples are preserved. No automatic irregular-time resampling is performed.',
  },
  {
    n: '02',
    title: 'Filtering methodology',
    text: 'The default display filter is a Butterworth band-pass from 0.5 to 40 Hz, implemented as second-order sections with SciPy sosfiltfilt. Optional baseline removal applies a separate 0.5 Hz, order-2 high-pass stage. Optional 50 or 60 Hz notch filtering uses Q=30 and forward/backward filtering.',
    formula: 'Zero phase · squared magnitude response',
    note: 'A band-pass with prototype order N has 2N poles. Applying it forward and backward doubles the effective order. Edge transients and morphology changes remain possible. Disabling baseline removal does not remove the high-pass behavior of an enabled band-pass.',
    url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html',
    source: 'SciPy: second-order-section forward/backward filtering',
  },
  {
    n: '03',
    title: 'R-peak detection',
    text: 'An offline, Pan–Tompkins-inspired detector filters to the QRS energy band (5–18 Hz), differentiates, squares, and smooths the energy over 120 ms. An adaptive threshold is estimated in 8-second blocks. Candidate complexes are separated by a 250 ms refractory period, then localized to the largest absolute deflection within ±100 ms.',
    formula: 'QRS band → derivative² → integration → adaptive threshold',
    note: 'This research implementation is not the original validated Pan–Tompkins algorithm. It supports positive and negative dominant deflections. The first and last 250 ms are excluded. Noise, pacing, wide complexes, and unusual rhythms can cause missed or extra detections. Independent annotated-dataset validation is still needed.',
    url: 'https://pubmed.ncbi.nlm.nih.gov/3997178/',
    source: 'Pan & Tompkins (1985): original algorithm reference',
  },
  {
    n: '04',
    title: 'Heart rate & RR statistics',
    text: 'RR intervals are differences between consecutive detected R timestamps. Intervals outside 250–2,500 ms are retained as suspicious but excluded from rate summaries. Mean heart rate is the arithmetic mean of the accepted instantaneous rates. Mean/median RR, sample standard deviation (SDRR), coefficient of variation, and descriptive RR RMSSD are calculated.',
    formula: 'HR = 60 / RR(s)\nRMSSD = √mean[(RRᵢ₊₁ − RRᵢ)²]',
    note: 'Excluded intervals are never bridged when calculating successive differences. These intervals are not validated as normal-to-normal, so SDNN is intentionally unavailable. Short segments and uncorrected ectopy limit HRV interpretation. Segment statistics use intervals with both endpoints inside the selection.',
    url: 'https://archive.physionet.org/tutorials/hrv/',
    source: 'PhysioNet: RR intervals, heart rate, and HRV',
  },
  {
    n: '05',
    title: 'Beat morphology',
    text: 'Complete windows from 250 ms before to 450 ms after each R peak are aligned and averaged. Each complete beat is compared with the recording-wide average using Pearson correlation. At least three complete windows and nonzero variance are required for similarity measurements.',
    formula: 'Similarity = Pearson r(beat, mean beat)',
    note: 'Correlation describes shape resemblance, not a class probability. Correlation below 0.8 is a heuristic review flag. The template includes each compared beat and may contain artifacts. P/Q/S/T landmarks, QRS duration, and full beat duration are not reliably detected and are not invented.',
  },
  {
    n: '06',
    title: 'Input signal quality',
    text: 'Independent 10-second windows (configurable from 5 to 10 seconds) produce descriptive SQIs from the original input. WFDB 4.3.1 XQRS and GQRS provide independent detector agreement with one-to-one matching within ±150 ms. This adapted detector pair is not the original published bSQI pair.',
    formula: 'agreement = matched / (N_XQRS + N_GQRS − matched)',
    note: 'No hand-written penalties or universal quality score remain. Frozen research models report native BUT QDB classes and separate Challenge 2017 severe-noise warnings. SQIs and model outputs describe signal properties, not diagnoses. See the staged research architecture below.',
    url: 'https://doi.org/10.1088/0967-3334/33/9/1419',
    source: 'Clifford et al. (2012): SQIs and data fusion framework',
  },
  {
    n: '07',
    title: 'Events & uncertainty',
    text: 'Short/long RR review flags use 0.75× and 1.25× the median RR. RR coefficient of variation above 0.12 yields an irregular-pattern flag. Mean rates outside 60–100 BPM produce contextual adult resting-rate observations. Technical quality is evaluated separately; an unusual rate is not a quality penalty.',
    formula: 'Measured feature ≠ medical diagnosis',
    note: 'Exercise, age, physiology, recording conditions, and detection errors affect these rules. Reliability is labeled heuristic or limited, never a fabricated probability. No ectopic beat class, atrial-fibrillation diagnosis, or clinical cause is inferred.',
  },
  {
    n: '08',
    title: 'Frequency & assistant context',
    text: 'Welch power spectral density uses Hann windows of up to four seconds with 50% overlap and constant detrending. Raw and filtered spectra are shown separately. The assistant receives bounded JSON containing measured summaries, settings, selected beat/segment metrics, and relevant events.',
    formula: 'Signal → measurements → optional classifier → explanation',
    note: 'The ECG PSD is not an HRV spectrum. The AI does not inspect raw waveform arrays or act as the analyzer. Demo explanations are deterministic and labeled. No classifier is shipped. External providers receive the typed context and recent messages only.',
    url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html',
    source: 'SciPy: Welch power spectral density',
  },
];
export default function Methods() {
  return (
    <>
      <SiteHeader />
      <main className="document-page">
        <span className="eyebrow">TRANSPARENCY BY DESIGN</span>
        <h1>Behind the measurements.</h1>
        <p className="document-lead">
          Every result should have a method, a traceable input, and an honest
          limit. Here is how ECG Insight processes a recording and where its
          conclusions stop.
        </p>
        <p className="warning-note">
          Research / Educational Use. This software has not been clinically
          validated and is not a certified diagnostic medical device.
        </p>
        <div className="methods-grid">
          {methods.map((m) => (
            <article className="method-card" key={m.n}>
              <span className="eyebrow">METHOD {m.n}</span>
              <h2>{m.title}</h2>
              <p>{m.text}</p>
              <div className="formula" style={{ whiteSpace: 'pre-wrap' }}>
                {m.formula}
              </div>
              <p>{m.note}</p>
              {m.url && (
                <a href={m.url} target="_blank" rel="noreferrer">
                  {m.source} ↗
                </a>
              )}
            </article>
          ))}
        </div>
        <QualityMethods />
        <h2>Validation and future work</h2>
        <p className="document-lead" style={{ marginTop: 15 }}>
          The test suite checks known-rate synthetic signals, filtering
          behavior, missing-data handling, region boundaries, isolation between
          browser sessions, and assistant fallback behavior. This is software
          verification, not clinical validation. A future evaluation should
          compare beat detection against annotated recordings, report
          sensitivity and positive predictive value, and characterize
          performance across leads, devices, rhythms, and noise levels.
        </p>
      </main>
    </>
  );
}
