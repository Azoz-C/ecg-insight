import Link from 'next/link';
import { SiteHeader } from '@/components/site-header';
export default function NotFound() {
  return (
    <>
      <SiteHeader />
      <main className="empty-workspace">
        <h1>This page is not available.</h1>
        <p>Return to your recordings or start a new analysis.</p>
        <Link className="button primary" href="/recordings">
          Open recordings
        </Link>
      </main>
    </>
  );
}
