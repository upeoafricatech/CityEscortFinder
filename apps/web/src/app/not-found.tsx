import Link from "next/link";

export default function NotFound() {
  return <section className="wrap page"><div className="empty-state"><h1>Page unavailable</h1><p>This page may have moved or been removed.</p><Link className="button button-primary" href="/">Return home</Link></div></section>;
}
