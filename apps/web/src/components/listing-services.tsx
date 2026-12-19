"use client";

import { useEffect, useState } from "react";
import { House, ListChecks, MapPin, Plus } from "lucide-react";
import { errorMessage, meetingOptions, request, write, type ListingService, type MeetingPreference } from "@/lib/api";

export function ListingServices({ accountEmail, selected, meeting, confirmed, onSelection, onMeeting, onBusy }: {
  selected: string[];
  meeting: MeetingPreference[];
  confirmed: boolean;
  onSelection: (ids: string[]) => void;
  onMeeting: (options: MeetingPreference[]) => void;
  accountEmail: string;
  onBusy: (busy: boolean) => void;
}) {
  const [catalog, setCatalog] = useState<ListingService[] | null>(null);
  const [query, setQuery] = useState("");
  const [name, setName] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    request<ListingService[]>("listing-services/", { signal: controller.signal })
      .then((items) => { if (!controller.signal.aborted) setCatalog(items); })
      .catch(() => { if (!controller.signal.aborted) setError("The services catalog couldn’t load."); });
    return () => controller.abort();
  }, [reload]);

  async function addService() {
    if (busy || !confirmed || name.trim().length < 2 || selected.length >= 50) return;
    setBusy(true);
    onBusy(true);
    setNotice("");
    setError("");
    try {
      const service = await write<ListingService>("listing-services/", { name: name.trim() }, "POST", accountEmail);
      setCatalog((current) => [...(current ?? []).filter(({ id }) => id !== service.id), service]
        .sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" })));
      if (!selected.includes(service.id)) onSelection([...selected, service.id]);
      setName("");
      setQuery("");
      setNotice(service.active ? `${service.name} selected.` : `${service.name} selected for your draft and sent for catalog review.`);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
      onBusy(false);
    }
  }

  const visible = catalog?.filter(({ name }) => name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));

  return <>
    <section className="onboarding-service-section" aria-labelledby="listing-services-title">
      <h2 id="listing-services-title" className="onboarding-subheading"><ListChecks size={19} aria-hidden /> Services offered</h2>
      {catalog ? <>
        <label>Find services<input type="search" value={query} placeholder="Search services" onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") event.preventDefault(); }} /></label>
        <p aria-live="polite">{selected.length} selected</p>
        <div className="onboarding-service-grid">
          {visible?.map((service) => {
            const checked = selected.includes(service.id);
            return <label className="checkbox-label" key={service.id}>
              <input type="checkbox" checked={checked} disabled={busy || (!checked && selected.length >= 50)} onChange={() => {
                onSelection(checked ? selected.filter((id) => id !== service.id) : [...selected, service.id]);
              }} />
              <span>{service.name}{!service.active && <small>Pending review</small>}</span>
            </label>;
          })}
          {visible?.length === 0 && <p>No matching services.</p>}
        </div>
        {confirmed ? <div className="onboarding-detail-row">
          <label>Missing a service?<input value={name} onChange={(event) => setName(event.target.value)} placeholder="Enter a service name" maxLength={80} onKeyDown={(event) => {
            if (event.key === "Enter" && !event.nativeEvent.isComposing) { event.preventDefault(); void addService(); }
          }} /></label>
          <button type="button" className="button button-secondary" disabled={busy || name.trim().length < 2 || selected.length >= 50} onClick={() => void addService()}>
            <Plus size={16} aria-hidden /> {busy ? "Adding…" : "Add service"}
          </button>
        </div> : <p className="onboarding-guide">Confirm your email to suggest a service.</p>}
      </> : error ? <button type="button" className="plain-button" onClick={() => { setError(""); setReload((value) => value + 1); }}>Retry loading services</button> : <p role="status">Loading services…</p>}
      {notice && <p role="status">{notice}</p>}
      {error && <p className="field-error" role="alert">{error}</p>}
    </section>
    <section className="onboarding-service-section" aria-labelledby="listing-meeting-title">
      <h2 id="listing-meeting-title" className="onboarding-subheading">Where do you meet clients?</h2>
      <div className="onboarding-meeting-grid">
        {(["incall", "outcall"] as const).map((option) => {
          const selected = meeting.includes(option);
          const Icon = option === "incall" ? House : MapPin;
          return <label className="onboarding-meeting-option" key={option}>
            <input type="checkbox" checked={selected} disabled={busy} onChange={() =>
              onMeeting(selected ? meeting.filter((item) => item !== option) : [...meeting, option])} />
            <Icon size={17} aria-hidden />
            <span>{meetingOptions[option]}<small>{option === "incall" ? "Clients come to you" : "You travel to the client"}</small></span>
          </label>;
        })}
      </div>
      <p className="onboarding-guide">Choose at least one meeting option.</p>
    </section>
  </>;
}
