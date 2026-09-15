'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Activity, ArrowUpRight, Radio, FlaskConical } from 'lucide-react';
export function SiteHeader({ onUpload }: { onUpload?: () => void }) {
  const path = usePathname();
  return (
    <header className="site-header">
      <Link href="/" className="brand">
        <span className="brand-symbol">
          <Activity size={23} />
        </span>
        <span>
          ECG<span className="brand-light"> Insight</span>
        </span>
      </Link>
      <nav aria-label="Main navigation">
        <Link
          className={path.startsWith('/workspace') ? 'active' : ''}
          href="/workspace"
        >
          Workspace
        </Link>
        <Link
          className={path === '/recordings' ? 'active' : ''}
          href="/recordings"
        >
          Recordings
        </Link>
        <Link className={path === '/methods' ? 'active' : ''} href="/methods">
          Methods
        </Link>
        <Link
          className={`live-nav ${path === '/live' ? 'active' : ''}`}
          href="/live"
        >
          <Radio size={14} /> Live ECG <span className="tiny-label">SOON</span>
        </Link>
      </nav>
      <div className="header-end">
        <span className="research-label">
          <FlaskConical size={13} /> Research / Educational Use
        </span>
        {onUpload ? (
          <button className="button small" onClick={onUpload}>
            Upload ECG <ArrowUpRight size={15} />
          </button>
        ) : (
          <Link className="button small" href="/workspace">
            Analyze ECG <ArrowUpRight size={15} />
          </Link>
        )}
      </div>
    </header>
  );
}
