"use client";

import Image from "next/image";
import { Camera, Check, ChevronDown, ImagePlus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { checkAccount, errorMessage, request, type AgencyWorkspaceData, type Session } from "@/lib/api";

type Agency = NonNullable<AgencyWorkspaceData["agency"]>;
type Props = {
  agency: Agency; open: boolean; onOpen: (value: boolean) => void;
  busy: boolean; setBusy: (value: boolean) => void;
  save: (fields: object) => Promise<boolean>; refresh: () => void;
};

export function AgencyPresentation({ agency, open, onOpen, busy, setBusy, save, refresh }: Props) {
  const [notice, setNotice] = useState("");
  const [removing, setRemoving] = useState("");
  const photos = agency.gallery ?? [];
  const hasCover = photos.some((item) => item.cover);
  const full = photos.filter((item) => !item.cover).length >= 12;
  const gallery = "agency-workspace/gallery/";

  async function changePhoto(id: string, form?: HTMLFormElement) {
    if (busy) return;
    const data = form ? new FormData(form) : null;
    setBusy(true);
    setNotice("");
    try {
      const session = await request<Session>("auth/session/");
      checkAccount(session, agency.account_email);
      await request(gallery + (id ? id + "/" : ""), {
        method: id ? "DELETE" : "POST", body: data, headers: { "X-CSRFToken": session.csrf_token },
      });
      form?.reset();
      setRemoving("");
      setNotice(id ? "Photo removed." : "Photo uploaded. It will appear after review.");
      refresh();
    } catch (error) { setNotice(errorMessage(error)); }
    finally { setBusy(false); }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    const data = new FormData(event.currentTarget);
    if (await save({ opening_hours: data.get("hours"), amenities: data.getAll("amenities"),
      show_calls: data.has("calls"), show_whatsapp: data.has("whatsapp") })) {
      setNotice("Agency details saved. Check your listing status for review updates.");
    }
  }

  return <section className="studio-editor panel">
    <button type="button" className="studio-toggle" aria-expanded={open} disabled={busy}
      onClick={() => { setNotice(""); onOpen(!open); }}>
      <Camera size={21} aria-hidden /><span>Agency page<small>Cover, gallery, contact, hours & amenities</small></span>
      <ChevronDown size={19} aria-hidden />
    </button>
    {notice && <p role="status">{notice}</p>}
    {open && <div className="studio-sections">
      <form className="stack" onSubmit={submit}>
        <h2>Visitor information</h2>
        <label>Opening hours <small>Local time</small>
          <textarea rows={4} maxLength={280} name="hours" defaultValue={agency.opening_hours}
            placeholder="Mon–Fri 09:00–18:00, weekends closed" /></label>
        <fieldset><legend>Amenities</legend>
          {agency.amenity_options?.map((name) => <label key={name}><input name="amenities" type="checkbox"
            value={name} defaultChecked={agency.amenities.includes(name)} />{name}</label>)}
        </fieldset>
        <fieldset><legend>Share agency number</legend>
          <p>{agency.contact_phone || "Add a phone number under Edit agency first."}</p>
          <label><input type="checkbox" name="calls" defaultChecked={agency.show_calls} disabled={!agency.contact_phone} />Phone calls</label>
          <label><input type="checkbox" name="whatsapp" defaultChecked={agency.show_whatsapp} disabled={!agency.contact_phone} />WhatsApp</label>
        </fieldset>
        <small>Changes to hours, amenities or new contact options hide the listing until reviewed.</small>
        <button className="button button-primary" disabled={busy}><Check size={17} aria-hidden />Save details</button>
      </form>
      <section className="stack">
        <h2>Cover & gallery</h2>
        <p>One landscape cover and up to 12 gallery photos. JPEG, PNG or WebP up to 2 MB each.</p>
        {agency.confirmed && agency.photo_uploads_enabled ? !(hasCover && full) &&
          <form className="stack" onSubmit={(event) => { event.preventDefault(); void changePhoto("", event.currentTarget); }}>
            <label>Photo placement<select name="cover" defaultValue={hasCover ? "false" : "true"}>
              {!hasCover && <option value="true">Agency cover</option>}
              {!full && <option value="false">Gallery</option>}
            </select></label>
            <input aria-label="Agency photo" type="file" name="photo" accept="image/png,image/jpeg,image/webp" required />
            <label><input required type="checkbox" name="permission" value="true" />I have permission to publish this photo and the consent of every adult shown.</label>
            <button className="button button-secondary" disabled={busy}><ImagePlus size={17} aria-hidden />Upload for review</button>
          </form> : <p>{agency.confirmed ? "Agency uploads are paused." : "Confirm your email and adult declaration to upload."}</p>}
        <div className="studio-photos">{photos.map((photo) => <article key={photo.id}>
          <Image width={320} height={210} unoptimized alt={photo.cover ? "Agency cover" : "Gallery photo"}
            src={`/api/v1/${gallery}${photo.id}/`} />
          <strong>{photo.cover ? "Cover" : "Gallery"}</strong>
          <small>{{ approved: "Approved", pending: "Awaiting review", rejected: "Rejected" }[photo.status]}</small>
          {photo.illustrated && <small>AI illustration</small>}
          {removing === photo.id ? <>
            <button disabled={busy} onClick={() => void changePhoto(photo.id)}>Confirm removal</button>
            <button disabled={busy} onClick={() => setRemoving("")}>Cancel</button>
          </> : <button disabled={busy} onClick={() => setRemoving(photo.id)}><Trash2 size={15} aria-hidden /> Remove</button>}
        </article>)}</div>
      </section>
    </div>}
  </section>;
}
