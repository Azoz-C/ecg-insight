'use client';
import { useState } from 'react';
import { Activity, Upload, ArrowUpRight } from 'lucide-react';
import Link from 'next/link';
import { SiteHeader } from '@/components/site-header';
import { UploadWizard } from '@/components/upload-wizard';
export default function EmptyWorkspace() {
  const [open, setOpen] = useState(true);
  return (
    <>
      <SiteHeader onUpload={() => setOpen(true)} />
      <main className="empty-workspace">
        <Activity size={48} />
        <span className="eyebrow">YOUR ANALYSIS STARTS HERE</span>
        <h1>A recording. A clearer picture.</h1>
        <p>
          Upload an ECG or load the demo recording to explore its signal, beats,
          and rhythm.
        </p>
        <button className="button primary" onClick={() => setOpen(true)}>
          <Upload size={18} /> Upload or load demo
        </button>
        <Link href="/recordings" className="text-button">
          Open a saved recording <ArrowUpRight size={15} />
        </Link>
      </main>
      <UploadWizard open={open} onOpenChange={setOpen} />
    </>
  );
}
