"use client";

import { Maximize, Minimize, Pause, Play, RefreshCw, Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import "./public-clip.css";

type Clip = { preview?: boolean; id: string; title: string; poster?: string | null };

export function PublicClip({ id, title, poster, preview }: Clip) {
  return <PortraitVideo title={title}
    poster={preview ? `/preview-media/${id}.webp` : poster ? `/api/v1/photos/${poster}/file/` : undefined}
    src={preview ? `/preview-media/${id}.mp4` : `/api/v1/videos/${id}/file/`} />;
}

function clock(value: number) {
  return Math.floor(value / 60) + ":" + String(Math.floor(value % 60)).padStart(2, "0");
}

export function PortraitVideo({src, title, poster, agency = false}: {
  src: string; title: string; poster?: string; agency?: boolean;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const expand = useRef<HTMLButtonElement>(null);
  const [expanded, setExpanded] = useState(false);
  const [paused, setPaused] = useState(true);
  const [muted, setMuted] = useState(false);
  const [duration, setDuration] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [status, setStatus] = useState<"idle" | "playing" | "failed" | "loading">("idle");

  useEffect(() => {
    const player = ref.current!;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.intersectionRatio < .35 && !stage.current?.matches("[data-expanded=true]")) player.pause();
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

  // Fullscreen the stage, never the raw video. Keep the same playing element
  // in the viewport overlay on browsers without element fullscreen support.
  async function toggleFullscreen() {
    const node = stage.current!;
    if (expanded) {
      if (document.fullscreenElement === node) await document.exitFullscreen();
      else setExpanded(false);
      return;
    }
    setExpanded(true);
    if (document.fullscreenEnabled && node.requestFullscreen) {
      try { await node.requestFullscreen(); }
      catch { /* The viewport overlay remains active. */ }
    }
  }

  useEffect(() => {
    if (!expanded) return;
    const node = stage.current!;
    const trigger = expand.current!;
    const dialog = node.closest("dialog");
    const inert: HTMLElement[] = [];
    for (let child: HTMLElement = node; child.parentElement && child !== dialog && child !== document.body; child = child.parentElement) {
      for (const sibling of child.parentElement.children) {
        if (sibling !== child && sibling instanceof HTMLElement && !sibling.inert) {
          sibling.setAttribute("inert", "");
          inert.push(sibling);
        }
      }
    }
    function sync() {
      if (document.fullscreenElement !== node) setExpanded(false);
    }
    function dismiss(event: Event) {
      event.preventDefault();
      if (document.fullscreenElement === node) void document.exitFullscreen();
      else setExpanded(false);
    }
    function key(event: KeyboardEvent) {
      if (event.key === "Escape") dismiss(event);
    }
    trigger.focus({preventScroll: true});
    document.addEventListener("fullscreenchange", sync);
    document.addEventListener("keydown", key);
    dialog?.addEventListener("cancel", dismiss);
    return () => {
      document.removeEventListener("fullscreenchange", sync);
      document.removeEventListener("keydown", key);
      dialog?.removeEventListener("cancel", dismiss);
      for (const item of inert) item.removeAttribute("inert");
      trigger.focus({preventScroll: true});
    };
  }, [expanded]);

  function play() {
    const player = ref.current!;
    if (status === "failed") player.load();
    if (status !== "playing") setStatus("loading");
    player.play().catch(error => {
      if (error.name !== "AbortError") setStatus("failed");
    });
  }

  function togglePlay() {
    if (ref.current!.paused) play();
    else ref.current!.pause();
  }

  return <div className="public-clip" data-status={status}>
    <div ref={stage} className="player-stage" data-expanded={expanded}
      role={expanded ? "dialog" : "group"} aria-modal={expanded || undefined} aria-label={title}
      onKeyDown={event => {
        if (event.key === "ArrowRight" || event.key === "ArrowLeft") event.stopPropagation();
      }}>
      <video ref={ref} playsInline preload={agency ? "metadata" : "none"} aria-label={title}
        poster={poster} src={src} onClick={togglePlay}
        onPlaying={() => { setStatus("playing"); setPaused(false); }}
        onError={() => { setStatus("failed"); setPaused(true); }}
        onPause={() => { setPaused(true); setStatus(previous => previous === "loading" ? "idle" : previous); }}
        onVolumeChange={e => setMuted(e.currentTarget.muted)}
        onDurationChange={e => setDuration(Number.isFinite(e.currentTarget.duration) ? e.currentTarget.duration : 0)}
        onTimeUpdate={e => setElapsed(e.currentTarget.currentTime)} />
      {status !== "playing" && !expanded && <button className="clip-start" type="button" onClick={play} disabled={status === "loading"}
        aria-label={status === "failed" ? `Retry ${title}` : `Play ${title}`}>
        {status === "failed" ? <><RefreshCw aria-hidden />Video unavailable · Retry</> :
          status === "loading" ? "Loading video…" : <Play aria-hidden fill="currentColor" />}
      </button>}
      {(status === "playing" || expanded || agency) && <div className="clip-controls">
        <button type="button" aria-label={paused ? "Play video" : "Pause video"} onClick={togglePlay}>
          {paused ? <Play /> : <Pause />}
        </button>
        <input type="range" min="0" max={duration} step="0.1" value={Math.min(duration, elapsed)}
          disabled={!duration} aria-label="Seek video" aria-valuetext={clock(elapsed) + " of " + clock(duration)}
          onChange={event => { ref.current!.currentTime = event.target.valueAsNumber; }} />
        <span>{clock(elapsed)}</span>
        <button type="button" aria-label={muted ? "Unmute" : "Mute"} onClick={() => { ref.current!.muted = !muted; }}>
          {muted ? <VolumeX /> : <Volume2 />}
        </button>
        <button type="button" ref={expand} aria-label={expanded ? "Exit fullscreen" : "Enter fullscreen"} onClick={toggleFullscreen}>
          {expanded ? <Minimize /> : <Maximize />}
        </button>
      </div>}
    </div>
  </div>;
}
