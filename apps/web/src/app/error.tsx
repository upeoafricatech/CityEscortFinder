"use client";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return <section className="wrap page"><div className="empty-state" role="alert"><h1>Something went wrong</h1><p>Try opening this page again.</p><button className="button button-primary" onClick={reset}>Try again</button></div></section>;
}
