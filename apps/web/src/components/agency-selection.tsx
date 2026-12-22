"use client";

import { profileWhatsApp } from "@/lib/profile-whatsapp";
import { WhatsAppIcon } from "./whatsapp-icon";
import Image from "next/image";
import { ArrowRight, ChevronLeft, ChevronRight, Play, Phone, UserRound, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { genders, type AgencyImage, type AgencyRosterPage, type Gender } from "@/lib/api";
import { SafetyReport } from "./safety-report";
import { GenderIcon, VideoIndicator } from "./profile-indicators";
import { PortraitVideo } from "./public-clip";
import { Frame } from "./agency-gallery";

export type Selection = {
  key: string; name: string; gender: Gender | ""; photos: string[]; videos: string[];
  preview?: boolean; portrait?: AgencyImage & { position: number };
};
type Contact = { name: string; contact: AgencyRosterPage["contact"] };

export function AgencyContact({ name, contact, selectedName }: Contact & { selectedName?: string }) {
  if (!contact || !(contact.calls || contact.whatsapp)) return null;
  return <div className="agency-contact-only">
    {contact.calls && <a href={"tel:" + contact.phone}><Phone size={17} aria-hidden />
      {selectedName ? "Call " + name : contact.phone}</a>}
    {contact.whatsapp && <a href={profileWhatsApp(contact.phone, selectedName ?? name)} rel="noreferrer">
      <WhatsAppIcon size={20} />WhatsApp</a>}
  </div>;
}

function Photo({ person, index = 0 }: { person: Selection; index?: number }) {
  if (!index && person.portrait) return <Frame photo={person.portrait} alt="" />;
  const src = person.photos[index - Number(!!person.portrait)];
  if (src) return <Image fill unoptimized alt="" src={src} />;
  return <UserRound size={44} aria-hidden />;
}

export function AgencySelection({ agencyId, people, name, contact, intro }: Contact & {
  agencyId: string; people: Selection[]; intro: React.ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const strip = useRef<HTMLDivElement>(null);
  const touch = useRef<{x:number;y:number} | null>(null);
  const [selected, setSelected] = useState(-1);
  const [media, setMedia] = useState(0);
  const person = people[selected];
  const next = people[(selected + 1) % people.length];
  const photos = person ? person.photos.length + Number(!!person.portrait) : 0;
  const total = photos + (person?.videos.length ?? 0);
  const video = person?.videos[media - photos];

  useEffect(() => {
    const rail = strip.current;
    const active = rail?.children[media] as HTMLElement | undefined;
    if (!rail || !active) return;
    rail.scrollTo({ left: active.offsetLeft + (active.offsetWidth - rail.clientWidth) / 2 });
    if (rail.contains(document.activeElement)) active.focus({ preventScroll: true });
  }, [media, selected]);

  useEffect(() => {
    function sync() {
      const index = people.findIndex(item => "#" + item.key === window.location.hash);
      setSelected(index);
      setMedia(0);
      if (index >= 0) dialog.current?.showModal();
      else dialog.current?.close();
    }
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, [people]);

  function open(index: number) {
    if (people.some(p => "#" + p.key === location.hash)) {
      history.replaceState(history.state, "", "#" + people[index].key);
    }
    setMedia(0);
    setSelected(index);
    dialog.current?.showModal();
  }
  function close() {
    if (people.some(p => "#" + p.key === location.hash)) {
      history.replaceState(history.state, "", location.pathname + location.search);
    }
    dialog.current?.close();
    setSelected(-1);
  }
  function move(delta: number) {
    if (media + delta >= 0 && media + delta < total) setMedia(media + delta);
    else if (people.length > 1) open((selected + delta + people.length) % people.length);
    else if (total) setMedia((media + delta + total) % total);
  }
  function tile(item: Selection, index: number, mini: boolean) {
    const count = item.photos.length + Number(!!item.portrait);
    return <button key={item.key} className="agency-choice" onClick={() => open(index)} aria-label={"View " + item.name}
      aria-describedby={"media-count-" + item.key}>
      {!mini && <span hidden id={"media-count-" + item.key}>
        {item.gender && genders[item.gender] + " · "}
        {count + (count === 1 ? " photo" : " photos") + ", " +
          item.videos.length + (item.videos.length === 1 ? " video" : " videos")}
      </span>}
      <Photo person={item} />
      {item.videos.length > 0 && <VideoIndicator />}
      <span className="choice-name">
        {mini && <GenderIcon gender={item.gender} />}{item.name}
        {!mini && item.gender && <small><GenderIcon gender={item.gender} />{genders[item.gender]}</small>}
      </span>
    </button>;
  }
  return <>
    <header className="agency-page-header diamond-hero">
      {intro}
      {!!people.length && <div className="diamond-strip" aria-label="Roster previews">
        {people.map((p,i) => tile(p,i,true))}
      </div>}
    </header>
    <section className="agency-choices">
      <h2>Our escorts <span className="agency-roster-total">{people.length}</span></h2>
      {people.length ? <div className="choice-grid">{people.map((p,i) => tile(p,i,false))}</div>
        : <p>No public listings yet.</p>}
    </section>
    <dialog ref={dialog} className="agency-viewer" aria-labelledby="selected-name"
      onCancel={event => { event.preventDefault(); if (!event.currentTarget.querySelector(".player-stage[data-expanded=true]")) close(); }}
      onKeyDown={event => {
        if (event.target instanceof HTMLVideoElement || event.target instanceof HTMLSelectElement) return;
        if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
          event.preventDefault();
          move(event.key === "ArrowRight" ? 1 : -1);
        }
      }}>
      {person && <>
        <header>
          <div aria-live="polite"><h2 id="selected-name">{person.name}</h2>
            <p>{[person.gender && genders[person.gender], total ? (media+1) + " of " + total : "", person.preview && "Preview"].filter(Boolean).join(" · ")}</p>
          </div>
          {people.length > 1 && <button className="viewer-next" onClick={() => open((selected+1)%people.length)}>
            <span>Next: {next.name}</span><ArrowRight size={17} aria-hidden /></button>}
          {!person.preview && <SafetyReport compact key={person.key + "-" + media} name={person.name}
            label={"Report " + person.name}
            path={person.key.startsWith("profile-") ? "profiles/" + person.key.slice(8) + "/report/" : "massage-agencies/" + agencyId + "/report/"}
            member={person.key.startsWith("person-") ? Number(person.key.slice(7)) : undefined}
            files={total ? [{ id: (video || person.photos[media]).split("/")[4], label: video ? "This video" : "This photo" }] : []} />}
          <button aria-label="Close viewer" onClick={close}><X /></button>
        </header>
        <div className="viewer-canvas" onTouchStart={e => {
          const t = e.touches[0];
          const controls = e.target instanceof Element && e.target.closest(".clip-controls, .player-stage[data-expanded=true]");
          touch.current = !controls && e.touches.length === 1 ? {x:t.clientX, y:t.clientY} : null;
        }} onTouchCancel={() => { touch.current = null; }} onTouchEnd={e => {
          if (!touch.current) return;
          const t = e.changedTouches[0];
          const dx = t.clientX - touch.current.x;
          if (Math.abs(dx) > Math.max(40, 1.4 * Math.abs(t.clientY-touch.current.y))) move(dx < 0 ? 1 : -1);
          touch.current = null;
        }}>
          <div className="viewer-slide" key={person.key + ":" + media}>
            {video ? <PortraitVideo agency src={video} title={person.name + " video " + (media - photos + 1)} /> :
              <Photo person={person} index={media} />}
          </div>
          {total > 1 && <>
            <button aria-label="Previous media" onClick={() => move(-1)}><ChevronLeft /></button>
            <button aria-label="Next media" onClick={() => move(1)}><ChevronRight /></button>
          </>}
        </div>
        {total > 1 && <div ref={strip} className="viewer-strip" role="group" aria-label="Gallery thumbnails">
          {Array.from({length: total}, (_, i) => {
            const clip = person.videos[i - photos];
            return <button key={person.key + ":" + i} type="button"
              aria-label={clip ? "Video " + (i - photos + 1) : "Photo " + (i + 1)}
              aria-pressed={media === i} onClick={() => setMedia(i)}>
              {clip ? <>
                <video src={clip + "#t=0.1"} muted playsInline preload="metadata" tabIndex={-1} aria-hidden />
                <span><Play fill="currentColor" size={16} aria-hidden /></span>
              </> : <Photo person={person} index={i} />}
            </button>;
          })}
        </div>}
        <AgencyContact name={name} contact={contact} selectedName={person.name} />
      </>}
    </dialog>
  </>;
}
