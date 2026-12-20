"use client";

import Image from "next/image";
import { useRef, useState } from "react";
import { ChevronLeft, ChevronRight, X } from "lucide-react";
import type { AgencyImage } from "@/lib/api";

// The editorial illustration sheet has four columns and three rows, with the final tile blank.
// Portraits share one source and never become roster entries.
function frames(photo: AgencyImage) {
  return Array.from({ length: photo.illustrated ? 11 : 1 }, (_, position) => ({ ...photo, position }));
}

export function Frame({ photo, alt }: { photo: AgencyImage & { position: number }; alt: string }) {
  const style = photo.illustrated ? {
    width: "400%", height: "300%", maxWidth: "none", maxHeight: "none",
    left: `-${photo.position % 4 * 100}%`, top: `-${Math.floor(photo.position / 4) * 100}%`,
  } : {};
  return <span className="gallery-frame" data-art={photo.illustrated}>
    <Image unoptimized src={`/api/v1/agency-gallery/${photo.id}/`} width={1024} height={768} style={style} alt={alt} />
  </span>;
}

export function AgencyGallery({ photos: source }: { photos: AgencyImage[] }) {
  const photos = source.flatMap(frames);
  const dialog = useRef<HTMLDialogElement>(null);
  const start = useRef<number | null>(null);
  const [index, select] = useState(0);
  const move = (delta: number) => select((v) => (v + delta + photos.length) % photos.length);
  const current = photos[index] ?? photos[0];
  return <section className="studio-gallery" aria-label="Agency gallery">
    <h2>Gallery</h2>
    <div className="studio-strip">
      {photos.map((photo, i) => <button type="button" key={photo.id + photo.position} aria-label={`Open photo ${i + 1}${photo.illustrated ? " · AI illustration" : ""}`}
        onClick={() => { select(i); dialog.current?.showModal(); }}>
        <Frame photo={photo} alt="" />
        {photo.illustrated && <span className="art-label">AI illustration</span>}
      </button>)}
    </div>
    <dialog ref={dialog} aria-label="Photo viewer" onKeyDown={(event) => {
      if (event.key === "ArrowLeft") move(-1);
      if (event.key === "ArrowRight") move(1);
    }}>
      <div><strong aria-live="polite">{index + 1} / {photos.length}</strong>
        <button aria-label="Close viewer" onClick={() => dialog.current?.close()}><X /></button></div>
      <section className="gallery-stage"
        onTouchStart={(e) => { start.current = e.touches[0].clientX; }}
        onTouchEnd={(e) => {
          if (start.current !== null) {
            const distance = e.changedTouches[0].clientX - start.current;
            if (Math.abs(distance) > 45) move(distance > 0 ? -1 : 1);
          }
          start.current = null;
        }}>
        <Frame photo={current} alt={current.illustrated ? "AI illustration of a fictional adult" : `Agency photo ${index + 1}`} />
      </section>
      <div>
        {photos.length > 1 && <button aria-label="Previous photo" onClick={() => move(-1)}><ChevronLeft /></button>}
        {current.illustrated && <small>AI illustration · Fictional adults, not members</small>}
        {photos.length > 1 && <button aria-label="Next photo" onClick={() => move(1)}><ChevronRight /></button>}
      </div>
    </dialog>
  </section>;
}
