"use client";

import Image from "next/image";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";

export function PublicProfileGallery({ name, photos }: { name: string; photos: { id: string }[] }) {
  const [selected, setSelected] = useState(0);
  const current = photos[selected];

  return <section className="public-profile-photos" aria-label="Profile photos">
    <div className="public-profile-photo-stage">
      <Image src={`/api/v1/photos/${current.id}/file/`} alt={`${name}, photo ${selected + 1}`}
        fill sizes="(max-width: 760px) 100vw, 60vw" unoptimized loading="eager" />
      {photos.length > 1 && <div className="public-profile-gallery-controls">
        <button type="button" aria-label="Previous photo" disabled={selected === 0} onClick={() => setSelected(selected - 1)}>
          <ChevronLeft size={20} aria-hidden />
        </button>
        <button type="button" aria-label="Next photo" disabled={selected === photos.length - 1} onClick={() => setSelected(selected + 1)}>
          <ChevronRight size={20} aria-hidden />
        </button>
      </div>}
    </div>
    {photos.length > 1 && <p className="sr-only" role="status">Photo {selected + 1} of {photos.length}</p>}
    {photos.length > 1 && <div className="public-profile-thumbnails" aria-label="Choose a photo">
      {photos.map(({ id }, index) => <button key={id} type="button" aria-label={`Show photo ${index + 1}`}
        aria-pressed={selected === index} onClick={() => setSelected(index)}>
        <Image src={`/api/v1/photos/${id}/file/`} alt="" width={72} height={72} unoptimized />
      </button>)}
    </div>}
  </section>;
}
