"use client";

import Image from "next/image";
import { ChevronLeft, ChevronRight, Expand, X, ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useRef, useState, type TouchEvent } from "react";

function Photo({ src, label }: { src: string; label: string }) {
  const [failed, setFailed] = useState(false);
  return failed ? <span className="photo-unavailable">Photo unavailable</span> :
    <Image src={src} alt={label} fill unoptimized loading="eager" draggable={false} onError={() => setFailed(true)} />;
}

export function PublicProfileGallery({ name, photos, preview = false }: { name: string; preview?: boolean; photos: { id: string }[] }) {
  const [index, setIndex] = useState(0);
  const [zoom, setZoom] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const strip = useRef<HTMLDivElement>(null);
  const lastSwipe = useRef(0);
  const start = useRef<{ x: number; y: number } | null>(null);
  const selected = Math.min(index, photos.length - 1);
  const current = photos[selected];

  useEffect(() => {
    const element = dialog.current;
    function close() { element?.close(); }
    window.addEventListener("popstate", close);
    return () => window.removeEventListener("popstate", close);
  }, []);

  useEffect(() => {
    const rail = strip.current;
    const thumb = rail?.children[selected];
    if (rail && thumb instanceof HTMLElement) {
      rail.scrollLeft = thumb.offsetLeft - (rail.clientWidth - thumb.offsetWidth) / 2;
    }
  }, [selected]);

  if (!current) return null;
  const src = preview ? `/preview-media/${current.id}.webp` : `/api/v1/photos/${current.id}/file/`;
  const label = `${name}, photo ${selected + 1}`;
  const count = `${selected + 1} / ${photos.length}`;

  function choose(next: number) {
    if (next < 0 || next >= photos.length) return;
    setZoom(false);
    setIndex(next);
  }

  function open() {
    if (dialog.current?.open || Date.now() - lastSwipe.current < 350) return;
    history.pushState({ photoViewer: true }, "", location.href);
    dialog.current?.showModal();
    dialog.current?.querySelector("button")?.focus();
  }

  function swipeStart(event: TouchEvent) {
    const touch = event.touches[0];
    start.current = !zoom && event.touches.length === 1 ? { x: touch.clientX, y: touch.clientY } : null;
  }

  function swipeEnd(event: TouchEvent) {
    if (!start.current) return;
    const touch = event.changedTouches[0];
    const x = touch.clientX - start.current.x;
    const y = touch.clientY - start.current.y;
    start.current = null;
    if (Math.abs(x) > 44 && Math.abs(x) > Math.abs(y) * 1.5) {
      lastSwipe.current = Date.now();
      choose(selected + (x < 0 ? 1 : -1));
    }
  }

  const controls = photos.length > 1 && <div className="public-profile-gallery-controls">
    <button type="button" aria-label="Previous photo" disabled={selected === 0} onClick={() => choose(selected - 1)}>
      <ChevronLeft size={22} aria-hidden />
    </button>
    <button type="button" aria-label="Next photo" disabled={selected === photos.length - 1} onClick={() => choose(selected + 1)}>
      <ChevronRight size={22} aria-hidden />
    </button>
  </div>;

  return <section className="public-profile-photos" aria-label="Profile photos" onKeyDown={event => {
    if (zoom) return;
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      choose(selected + (event.key === "ArrowRight" ? 1 : -1));
    }
  }}>
    <div className="public-profile-photo-stage">
      <button className="photo-open" aria-label={`Open photo ${selected + 1} full screen`} onClick={open}
        onTouchStart={swipeStart} onTouchEnd={swipeEnd}>
        <Photo key={src} src={src} label={label} />
        <span className="photo-count"><Expand size={16} aria-hidden />{count}</span>
      </button>
      {controls}
    </div>
    <p className="sr-only" role="status">Photo {selected + 1} of {photos.length}</p>
    {photos.length > 1 && <div ref={strip} className="public-profile-thumbnails" aria-label="Choose a photo">
      {photos.map(({ id }, i) => <button key={id} type="button" aria-label={`Show photo ${i + 1}`}
        aria-pressed={selected === i} onClick={() => choose(i)}>
        <Image src={preview ? `/preview-media/${id}.webp` : `/api/v1/photos/${id}/file/`} alt="" width={72} height={72} unoptimized />
      </button>)}
    </div>}
    <dialog className="photo-viewer" ref={dialog} aria-label={`${name} photos`}
      onCancel={event => { event.preventDefault(); history.back(); }} onClose={() => setZoom(false)}>
      <div className="viewer-toolbar">
        <button aria-label="Close gallery" onClick={() => history.back()}><X aria-hidden /></button>
        <span aria-live="polite">{count}</span>
        <button aria-label={zoom ? "Zoom out" : "Zoom in"} onClick={() => setZoom(value => !value)}>
          {zoom ? <ZoomOut aria-hidden /> : <ZoomIn aria-hidden />}
        </button>
      </div>
      <div className="viewer-stage" onTouchStart={swipeStart} onTouchEnd={swipeEnd}>
        <div className="viewer-scroll" data-zoom={zoom}><div><Photo key={src} src={src} label={label} /></div></div>
        {!zoom && controls}
      </div>
    </dialog>
  </section>;
}
