import type { Metadata } from "next";
import Link from "next/link";
import { Video } from "lucide-react";
import { publicRead } from "@/lib/public-api";
import { publicProfileHref } from "@/lib/profile-links";

export const metadata: Metadata = { title: "Escort Videos", alternates: { canonical: "/videos" } };

type VideoPage = {
  next: string | null;
  previous: string | null;
  results: { id: string; title: string; profile_id: string; profile_slug?: string | null; display_name: string; city: string }[];
};

export default async function Videos({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { page } = await searchParams;
  const current = typeof page === "string" && /^\d{1,7}$/.test(page) ? Math.max(1, Number(page)) : 1;
  const list = await publicRead<VideoPage>(`videos/?page=${current}`).catch(() => null);

  return (
    <section className="wrap directory-page">
      <header className="page-heading">
        <p className="eyebrow"><Video size={16} aria-hidden /> Escort directory</p>
        <h1>Escort videos</h1>
        <p>Watch approved introduction clips from verified escorts.</p>
      </header>
      {list?.results.length ? <div className="video-grid">
        {list.results.map((clip) => <article className="panel stack video-card" key={clip.id}>
          <video controls playsInline preload="none" src={`/api/v1/videos/${clip.id}/file/`} aria-label={clip.title} />
          <h2>{clip.title}</h2>
          <Link href={publicProfileHref({ id: clip.profile_id, slug: clip.profile_slug })} className="text-link">{clip.display_name}</Link>
          <p>{clip.city}</p>
        </article>)}
      </div> : <section className="empty-state">
        <h2>{!list && current > 1 ? "Page unavailable" : !list ? "Videos temporarily unavailable" : "No public videos yet"}</h2>
        <Link href={current > 1 ? "/videos" : "/escorts"} className="text-link">{current > 1 ? "Back to videos" : "Browse escorts"}</Link>
      </section>}
      {(list?.previous || list?.next) && <nav className="pagination" aria-label="Video pages">
        {list.previous && <Link className="button button-secondary" href={`/videos?page=${current - 1}`}>Previous page</Link>}
        <span>Page {current}</span>
        {list.next && <Link className="button button-secondary" href={`/videos?page=${current + 1}`}>Next page</Link>}
      </nav>}
    </section>
  );
}
