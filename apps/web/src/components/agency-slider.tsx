"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, Building2, ChevronLeft, ChevronRight, Gem, MapPin, Pause, Play, Users } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { AgencyImage } from "@/lib/api";
import { Frame } from "./agency-gallery";

type Slide = { name: string; href: string } & (
  { src: string } | { photo: AgencyImage & { position: number } }
);

function Portrait({ slide }: { slide: Slide }) {
  return "photo" in slide ? <Frame photo={slide.photo} alt="" /> :
    <Image src={slide.src} alt="" fill unoptimized />;
}

export function AgencySlider({ slides, label, href, cover, location, total, preview }: {
  slides: Slide[]; label: string; href: string; cover?: AgencyImage | null;
  location: string; total: number; preview: boolean;
}) {
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [visible, setVisible] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const start = useRef<{x: number; y: number} | null>(null);
  const count = slides.length;
  const current = count ? index % count : 0;
  const person = slides[current];

  useEffect(() => {
    const media = matchMedia("(prefers-reduced-motion: reduce)");
    const motion = () => setPaused(media.matches);
    motion();
    media.addEventListener("change", motion);
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting));
    observer.observe(root.current!);
    return () => { observer.disconnect(); media.removeEventListener("change", motion); };
  }, []);

  useEffect(() => {
    if (paused || !visible || count < 2) return;
    const timer = setInterval(() => {
      if (!document.hidden) setIndex(i => (i + 1) % count);
    }, 4200);
    return () => clearInterval(timer);
  }, [paused, visible, count]);

  function step(by: number) {
    setPaused(true);
    setIndex((current + by + count) % count);
  }

  return <div className="diamond-card">
    <div className="agency-slider" ref={root} tabIndex={-1} role="group" aria-label={label + " profiles"}
    aria-roledescription="carousel"
    onKeyDown={e => {
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        step(e.key === "ArrowRight" ? 1 : -1);
        if (e.target instanceof HTMLAnchorElement) root.current?.focus();
      }
    }}
    onTouchStart={e => {
      const t = e.touches[0];
      start.current = e.touches.length === 1 ? { x: t.clientX, y: t.clientY } : null;
    }}
    onTouchEnd={e => {
      if (!start.current) return;
      const t = e.changedTouches[0];
      const dx = t.clientX - start.current.x;
      if (Math.abs(dx) > Math.max(36, Math.abs(t.clientY - start.current.y))) step(dx < 0 ? 1 : -1);
      start.current = null;
    }}>
    {!person && <Link className="agency-placeholder" href={href} aria-label={label}>
      {cover && !cover.illustrated ? <Image src={"/api/v1/agency-gallery/" + cover.id + "/"} fill unoptimized alt="" /> :
        <Building2 size={52} aria-hidden />}
    </Link>}
    <div className="agency-reel" style={{ transform: "translateX(-" + current * 100 + "%)" }}>
      {slides.map((slide, i) => <Link key={slide.href} href={slide.href} prefetch={false}
        inert={i !== current} onFocus={() => setPaused(true)}>
        <Portrait slide={slide} />
        <span className="sr-only">{slide.name}</span>
      </Link>)}
    </div>
    {count > 1 && <>
      <button className="reel-toggle" aria-label={paused ? "Play slideshow" : "Pause slideshow"}
        onClick={() => setPaused(!paused)}>{paused ? <Play size={16}/> : <Pause size={16}/>}</button>
      <button className="reel-prev" aria-label="Previous profile" onClick={() => step(-1)}><ChevronLeft /></button>
      <button className="reel-next" aria-label="Next profile" onClick={() => step(1)}><ChevronRight /></button>
      <span className="sr-only" aria-live={paused ? "polite" : "off"}>{current + 1} / {count}</span>
      <div className="reel-meter" aria-hidden>{slides.map((s,i) => <i key={s.href} data-on={i === current}/>)}</div>
    </>}
    <div className="diamond-meta"><MapPin size={13} aria-hidden /><span>{location}</span>
      {!!total && <><Users size={14} aria-hidden />{total}</>}</div>
    </div>
    <div className="diamond-info">
      <Gem className="diamond-watermark" strokeWidth={0.65} aria-hidden />
      <div className="diamond-title">
        <span className="diamond-label"><Gem size={15} aria-hidden />Diamond agency</span>
        <h3><Link href={href}>{label}</Link></h3>
        {person && <Link className="diamond-current" href={person.href} onFocus={() => setPaused(true)}>
          {person.name}<ArrowUpRight size={15} aria-hidden />
        </Link>}
        {preview && <small>Fictional preview</small>}
      </div>
      {count > 1 && <div className="diamond-picks">
        {slides.map((slide,i) => <button key={slide.href} aria-label={"Show " + slide.name}
          aria-pressed={current === i} onClick={() => step(i - current)}><Portrait slide={slide}/></button>)}
      </div>}
      <Link className="diamond-action" href={href}>View agency <ArrowUpRight size={16} aria-hidden /></Link>
    </div>
  </div>;
}
