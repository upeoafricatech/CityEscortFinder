import type { Metadata } from "next";
import { CollectionSearch, collectionParams } from "@/components/collection-search";
import { DirectoryRetry } from "@/components/directory-retry";
import "../collections.css";
import Link from "next/link";
import { PublicClip } from "@/components/public-clip";
import { ArrowUpRight, Video } from "lucide-react";
import { publicRead } from "@/lib/public-api";
import { publicProfileHref } from "@/lib/profile-links";

export const metadata: Metadata = { title: "Escort Videos", alternates: { canonical: "/videos" } };

type VideoPage = {
  next: string | null;
  previous: string | null;
  results: { id: string; title: string; poster_id: string | null; profile_id: string; profile_slug?: string | null; display_name: string; city: string }[];
};

export default async function Videos({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { current, query, params } = collectionParams(await searchParams);
  const list = await publicRead<VideoPage>(`videos/?${params(current)}`).catch(() => undefined);

  return (
    <section className="wrap directory-page collection-page">
      <header className="page-heading">
        <p className="eyebrow"><Video size={16} aria-hidden /> Escort directory</p>
        <h1>Escort videos</h1>
        <p>Watch approved introduction clips from verified escorts.</p>
      </header>
      <CollectionSearch path="/videos" query={query} label="Video, profile or city" />
      {list === undefined ? <DirectoryRetry message="Videos are temporarily unavailable." /> : list?.results.length ? <div className="video-grid">
        {list.results.map((clip) => <article className="clip-card" key={clip.id}>
          <PublicClip id={clip.id} title={clip.title} poster={clip.poster_id} />
          <h2>{clip.title}</h2>
          <Link href={publicProfileHref({ id: clip.profile_id, slug: clip.profile_slug })} prefetch={false} className="clip-profile">
            <span>{clip.display_name}</span><span>{clip.city}</span><ArrowUpRight size={18} aria-hidden />
          </Link>
        </article>)}
      </div> : <section className="empty-state">
        <Video size={30} aria-hidden />
        <h2>{!list ? "Page unavailable" : query ? "No matching videos" : "No public videos yet"}</h2>
        <Link href={current > 1 || query ? "/videos" : "/escorts"} className="text-link">{current > 1 || query ? "All videos" : "Browse escorts"}</Link>
      </section>}
      {(list?.previous || list?.next) && <nav className="pagination" aria-label="Video pages">
        {list.previous && <Link className="button button-secondary" href={`/videos?${params(current - 1)}`}>Previous page</Link>}
        <span>Page {current}</span>
        {list.next && <Link className="button button-secondary" href={`/videos?${params(current + 1)}`}>Next page</Link>}
      </nav>}
    </section>
  );
}
