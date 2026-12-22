"use client";

import Link from "next/link";
import { ArrowDown, ArrowUp, ArrowUpRight, MapPin } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { PortraitVideo } from "@/components/public-clip";
import { profileWhatsApp } from "@/lib/profile-whatsapp";
import { WhatsAppIcon } from "@/components/whatsapp-icon";
import { publicProfileHref } from "@/lib/profile-links";

type Clip = {
  id: string; title: string; profile_id: string; profile_slug?: string | null;
  display_name: string; city: string; poster_id: string | null; whatsapp: string | null; preview?: boolean;
};
export type VideoPage = { results: Clip[]; next: string | null };

export function VideoFeed({ initial, next, query }: { initial: Clip[]; next: number | null; query: string }) {
  const rail = useRef<HTMLDivElement>(null);
  const [clips, setClips] = useState(initial);
  const [page, setPage] = useState(next);
  const [active, setActive] = useState(0);
  const [silent, setSilent] = useState(true);
  const [failed, setFailed] = useState(false);
  const nearEnd = active >= clips.length - 3;

  useEffect(() => {
    if (!nearEnd || !page || failed) return;
    const controller = new AbortController();
    const timeout = setTimeout(() => { setFailed(true); controller.abort(); }, 12000);
    const params = new URLSearchParams({ page: String(page), search: query });
    async function append(number: number) {
      try {
        const response = await fetch("/api/v1/videos/?" + params, { signal: controller.signal, cache: "no-store" });
        if (response.status === 404) { setPage(null); return; }
        if (!response.ok) throw new Error();
        const data: VideoPage = await response.json();
        if (controller.signal.aborted) return;
        setClips(previous => {
          const seen = new Set(previous.map(item => item.id));
          return previous.concat(data.results.filter(item => !seen.has(item.id)));
        });
        setPage(data.next && data.results.length ? number + 1 : null);
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      } finally { clearTimeout(timeout); }
    }
    void append(page);
    return () => { clearTimeout(timeout); controller.abort(); };
  }, [nearEnd, page, query, failed]);

  function move(delta: number) {
    const node = rail.current!;
    node.scrollTo({ top: (active + delta) * node.clientHeight,
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }

  return <div className="reels-frame">
    <div ref={rail} role="region" aria-label="Video feed" tabIndex={0} className="reels"
      onScroll={event => {
        const node = event.currentTarget;
        if (node.clientHeight) setActive(Math.max(0, Math.min(clips.length - 1, Math.round(node.scrollTop / node.clientHeight))));
      }}
      onKeyDown={event => {
        if (event.target instanceof HTMLInputElement || document.querySelector(".player-stage[data-expanded=true]")) return;
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
          event.preventDefault();
          move(event.key === "ArrowDown" ? 1 : -1);
        }
      }}>
      {clips.map((clip, index) => {
        const href = clip.preview ? "/preview/individuals/" + clip.id :
          publicProfileHref({ id: clip.profile_id, slug: clip.profile_slug });
        const whatsapp = clip.whatsapp && profileWhatsApp(clip.whatsapp, clip.display_name);
        return <article className="reel" key={clip.id} aria-label={clip.display_name} inert={index !== active}>
          {Math.abs(index - active) <= 1 && <>
            <PortraitVideo feedActive={index === active} feedMuted={silent} onMute={setSilent} title={clip.title}
              src={clip.preview ? "/preview-media/" + clip.id + ".mp4" : "/api/v1/videos/" + clip.id + "/file/"}
              poster={clip.preview ? "/preview-media/" + clip.id + ".webp" :
                clip.poster_id ? "/api/v1/photos/" + clip.poster_id + "/file/" : undefined} />
            {index === active && <div className="reel-info">
              <Link href={href} prefetch={false}><h2>{clip.display_name}</h2></Link>
              <p><MapPin size={15} aria-hidden />{clip.city}</p>
              <p>{clip.title}</p>
              <div>
                <Link href={href} prefetch={false}>View profile <ArrowUpRight size={18} aria-hidden /></Link>
                {whatsapp && <a href={whatsapp} rel="noreferrer" target="_blank"><WhatsAppIcon size={21} /> WhatsApp</a>}
              </div>
            </div>}
          </>}
        </article>;
      })}
    </div>
    <div className="reel-arrows">
      <button onClick={() => move(-1)} disabled={!active} aria-label="Previous video"><ArrowUp /></button>
      <button onClick={() => move(1)} disabled={active === clips.length - 1} aria-label="Next video"><ArrowDown /></button>
    </div>
    {nearEnd && failed && <button className="reel-retry" onClick={() => setFailed(false)}>Couldn’t load more videos. Retry</button>}
  </div>;
}
