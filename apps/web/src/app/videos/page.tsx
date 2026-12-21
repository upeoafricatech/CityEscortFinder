import type { Metadata } from "next";
import { CollectionSearch, collectionParams } from "@/components/collection-search";
import { DirectoryRetry } from "@/components/directory-retry";
import "../collections.css";
import Link from "next/link";
import { Video } from "lucide-react";
import { publicRead } from "@/lib/public-api";
import { previewVideos } from "@/lib/individual-preview";
import { VideoFeed, type VideoPage } from "./video-feed";
import "./feed.css";

export const metadata: Metadata = { title: "Escort Videos", alternates: { canonical: "/videos" } };

// Retry a lost connection once. Respect HTTP failures, including throttling.
async function firstPage<T>(read: () => Promise<T>) {
  try {
    return await read();
  } catch (error) {
    if (error instanceof TypeError || (error instanceof Error && error.name === "TimeoutError")) {
      return read().catch(() => undefined);
    }
    return undefined;
  }
}

export default async function Videos({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { current, query, params } = collectionParams(await searchParams);
  const [list, samples] = await Promise.all([
    firstPage(() => publicRead<VideoPage>(`videos/?${params(current)}`)),
    current === 1 ? previewVideos(query).catch(() => []) : [],
  ]);
  const clips = list ? [...list.results, ...samples] : [];

  return (
    <section className={clips.length ? "reels-page" : "wrap directory-page collection-page"}>
      <header className="reels-bar">
        <h1>Escort videos</h1>
        <CollectionSearch path="/videos" query={query} label="Video, profile or city" />
      </header>
      {list === undefined ? <DirectoryRetry message="Videos are temporarily unavailable." /> : clips.length ?
        <VideoFeed key={JSON.stringify([query, current, clips.map(c => c.id)])} initial={clips}
          next={list?.next ? current + 1 : null} query={query} />
      : <section className="empty-state">
        <Video size={30} aria-hidden />
        <h2>{!list ? "Page unavailable" : query ? "No matching videos" : "No public videos yet"}</h2>
        <Link href={current > 1 || query ? "/videos" : "/escorts"} className="text-link">{current > 1 || query ? "All videos" : "Browse escorts"}</Link>
      </section>}
    </section>
  );
}
