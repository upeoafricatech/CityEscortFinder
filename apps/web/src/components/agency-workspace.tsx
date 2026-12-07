"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { ApiError, errorMessage, request, write } from "@/lib/api";
import { resolvePublicProfileLink } from "@/lib/profile-links";
import "./agency-workspace.css";

type Capacity = {
  id: number; requested_limit: number; status: "requested" | "quoted" | "accepted" | "paid" | "closed";
  quoted_amount: string | null; currency: string; term_end: string | null;
};
type RosterStatus = "invited" | "active";
type Workspace = {
  invitations: { id: number; agency__name: string; status: RosterStatus }[];
  agency: {
    id: number; name: string; approved: boolean; consent: boolean; live: boolean; limit: number;
    entries: { id: number; profile__display_name: string; status: RosterStatus }[];
    capacity: Capacity | null;
  } | null;
};

const statuses = {
  requested: "Waiting for a quote", quoted: "Quote ready for review",
  accepted: "Awaiting verified payment", paid: "Payment confirmed", closed: "Closed",
};

export function AgencyWorkspace() {
  const [workspace, setWorkspace] = useState<Workspace | "guest" | "unavailable" | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [escort, setEscort] = useState("");
  const [places, setPlaces] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    request<Workspace>("agency-workspace/", { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setWorkspace(data); })
      .catch((error) => {
        if (!controller.signal.aborted) setWorkspace(error instanceof ApiError && [401, 403].includes(error.status) ? "guest" : "unavailable");
      });
    return () => controller.abort();
  }, [attempt]);

  async function perform(action: string, fields: object) {
    if (busy) return false;
    setBusy(true);
    setMessage("");
    try {
      setWorkspace(await write<Workspace>("agency-workspace/", { action, ...fields }));
      return true;
    } catch (error) {
      setMessage(errorMessage(error));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      const id = await resolvePublicProfileLink(escort);
      if (await perform("invite", { profile_id: id })) setEscort("");
    } catch {
      setMessage("Enter a public escort profile link or its ID.");
    }
  }

  if (workspace === null) return <p role="status">Loading your agency workspace…</p>;
  if (workspace === "guest") return <p><Link href="/auth/login" className="text-link">Sign in</Link> to view agency invitations or manage a roster.</p>;
  if (workspace === "unavailable") return <p>Couldn’t load your agency workspace. <button className="button button-secondary" onClick={() => { setWorkspace(null); setAttempt((value) => value + 1); }}>Try again</button></p>;
  const { agency, invitations } = workspace;
  const capacity = agency?.capacity;
  const requestOpen = capacity && ["requested", "quoted", "accepted"].includes(capacity.status);
  const termEnd = capacity?.term_end ? new Date(capacity.term_end).toLocaleDateString(undefined, { dateStyle: "medium" }) : null;

  return <section className="agency-workspace">
    <header>
      <h1>{agency?.name ?? "Agency invitations"}</h1>
      {agency && <p>{agency.live ? "Live in the directory" : !agency.consent ? "Publication consent needed" : agency.approved ? "Approved · waiting for publication eligibility" : "Awaiting owner review"}</p>}
    </header>
    {message && <p role="alert" className="field-error">{message}</p>}
    {agency && <div className="agency-workspace-grid">
      <section className="panel stack">
        <h2>Roster <span>{agency.entries.length} of {agency.limit}</span></h2>
        <p>Invitations reserve a place. Escorts appear publicly once they accept and their listings are eligible.</p>
        <ul className="agency-workspace-rows">
          {agency.entries.map((entry) => <li key={entry.id}>
            <div><strong>{entry.profile__display_name}</strong><small>{entry.status === "active" ? "On roster" : "Awaiting consent"}</small></div>
            <button className="button button-secondary" type="button" disabled={busy} onClick={() => void perform("remove", { entry_id: entry.id })}>{entry.status === "active" ? "Remove" : "Cancel invitation"}</button>
          </li>)}
        </ul>
        {agency.entries.length >= agency.limit ? <p>Your roster is full. Free a place or request a higher limit.</p> :
          <form className="stack" onSubmit={invite}>
            <label htmlFor="escort-profile-link">Public escort profile link</label>
            <input id="escort-profile-link" value={escort} onChange={(event) => setEscort(event.target.value)} required />
            <button className="button button-primary" disabled={busy}>Invite escort</button>
          </form>}
      </section>

      <section className="panel stack">
        <h2>Extra places</h2>
        {capacity && <>
          <p><strong>{capacity.requested_limit} total places</strong> · {statuses[capacity.status]}</p>
          {capacity.quoted_amount && <p>{capacity.currency} {capacity.quoted_amount}{termEnd && <> · Until {termEnd}</>}</p>}
          {capacity.status === "quoted" && <button className="button button-primary" type="button" disabled={busy} onClick={() => void perform("accept", { request_id: capacity.id })}>Accept quote</button>}
          {capacity.status === "accepted" && <p>Arrange payment with the owner team. Extra places unlock after staff verify the agreed payment.</p>}
          {requestOpen && <button className="button button-secondary" type="button" disabled={busy} onClick={() => void perform("close", { request_id: capacity.id })}>Close request</button>}
        </>}
        {!requestOpen && <form className="stack" onSubmit={async (event) => {
          event.preventDefault();
          if (await perform("request", { requested_limit: Number(places) })) setPlaces("");
        }}>
          <p>Request a higher total. The owner team will enter the price you agree on for the active membership term.</p>
          <label htmlFor="agency-total-places">Requested total places</label>
          <input id="agency-total-places" type="number" min={agency.limit + 1} max={32767} value={places} onChange={(event) => setPlaces(event.target.value)} required />
          <button className="button button-secondary" disabled={busy}>Request more places</button>
        </form>}
      </section>
    </div>}
    {invitations.length > 0 && <section className="panel stack">
      <h2>Your agency invitations</h2>
      <ul className="agency-workspace-rows">
        {invitations.map((entry) => <li key={entry.id}>
          <strong>{entry.agency__name}</strong>
          <div className="hero-actions">
            {entry.status === "invited" && <button className="button button-primary" type="button" disabled={busy} onClick={() => void perform("join", { entry_id: entry.id })}>Accept invitation</button>}
            <button className="button button-secondary" type="button" disabled={busy} onClick={() => void perform("remove", { entry_id: entry.id })}>{entry.status === "active" ? "Leave agency" : "Decline"}</button>
          </div>
        </li>)}
      </ul>
    </section>}
    {!agency && !invitations.length && <p>You have no agency invitations. <Link className="text-link" href="/onboarding">Set up an agency listing</Link></p>}
  </section>;
}
