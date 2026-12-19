"use client";

import { Play, RefreshCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import "./public-clip.css";

type Clip = { id: string; title: string; poster?: string | null };

export function PublicClip({ id, title, poster }: Clip) {
  const ref = useRef<HTMLVideoElement>(null);
  const [status, setStatus] = useState<"idle" | "playing" | "failed" | "loading">("idle");

  useEffect(() => {
    const player = ref.current!;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.intersectionRatio < .35 && document.fullscreenElement !== player) player.pause();
    }, { threshold: .35 });
    observer.observe(player);
    function pauseOthers(event: Event) {
      if (event.target instanceof HTMLVideoElement && event.target !== player) player.pause();
    }
    function onVisibility() { if (document.hidden) player.pause(); }
    document.addEventListener("play", pauseOthers, true);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      observer.disconnect();
      player.pause();
      document.removeEventListener("play", pauseOthers, true);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  function play() {
    const player = ref.current!;
    if (status === "failed") player.load();
    setStatus("loading");
    player.play().catch(error => {
      if (error.name !== "AbortError") setStatus("failed");
    });
  }

  return <div className="public-clip" data-status={status}>
    <video ref={ref} controls={status === "playing"} playsInline preload="none" aria-label={title}
      poster={poster ? `/api/v1/photos/${poster}/file/` : undefined}
      src={`/api/v1/videos/${id}/file/`}
      onPlaying={() => setStatus("playing")} onError={() => setStatus("failed")}
      onPause={() => setStatus(previous => previous === "loading" ? "idle" : previous)} />
    {status !== "playing" && <button type="button" onClick={play} disabled={status === "loading"}
      aria-label={status === "failed" ? `Retry ${title}` : `Play ${title}`}>
      {status === "failed" ? <><RefreshCw aria-hidden />Video unavailable · Retry</> :
        status === "loading" ? "Loading video…" : <Play aria-hidden fill="currentColor" />}
    </button>}
  </div>;
}
