"use client";

import Image from "next/image";
import { Frame } from "./agency-gallery";
import { MembershipCountdown, useMembershipClock } from "./membership-countdown";
import { AgencyPresentation } from "./agency-presentation";
import { DashboardNotices } from "./dashboard-notices";
import Link from "next/link";
import { useEffect, useState } from "react";
import { OnboardingMedia } from "./onboarding-media";
import { ApiError, genders, meetingOptions, type ListingService, errorMessage, request, write, type AgencyRosterEntry, type Session, type AgencyWorkspaceData as Workspace } from "@/lib/api";
import {
  ArrowLeft, ArrowUpRight, CheckCircle2, ChevronDown, CircleDashed, Clock3, Compass,
  CreditCard, Gem, Images, LayoutDashboard, LogOut, MapPin, Pencil, Plus, ReceiptText,
  Search, Settings, ShieldCheck, UserRound, UsersRound,
} from "lucide-react";
import "./agency-workspace.css";

const statuses = {
  requested: "Waiting for a quote", quoted: "Quote ready for review",
  accepted: "Awaiting verified payment", paid: "Payment confirmed", closed: "Closed",
};

export function AgencyWorkspace({ brand, theme }: { brand: React.ReactNode; theme: React.ReactNode }) {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [workspace, setWorkspace] = useState<Workspace | "guest" | "unavailable" | null>(null);
  const [presentation, setPresentation] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [editing, setEditing] = useState<AgencyRosterEntry | "new" | null>(null);
  const [mediaId, setMediaId] = useState<number | null>(null);
  const [removing, setRemoving] = useState<number | null>(null);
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

  const signedInAs = typeof workspace === "object" ? workspace?.agency?.account_email : undefined;
  useEffect(() => {
    if (!signedInAs) return;
    const controller = new AbortController();
    function check() {
      if (document.hidden) return;
      void request<Session>("auth/session/", { signal: controller.signal }).then(({ account }) => {
        if (!controller.signal.aborted && account?.email !== signedInAs) window.location.replace("/dashboard");
      }).catch(() => {});
    }
    const timer = window.setInterval(check, 30000);
    window.addEventListener("online", check);
    window.addEventListener("pageshow", check);
    document.addEventListener("visibilitychange", check);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      window.removeEventListener("online", check);
      window.removeEventListener("pageshow", check);
      document.removeEventListener("visibilitychange", check);
    };
  }, [signedInAs]);

  async function perform(action: string, fields: object) {
    if (busy) return false;
    setBusy(true);
    setMessage("");
    try {
      setWorkspace(await write<Workspace>("agency-workspace/", { action, ...fields }, "POST", typeof workspace === "object" ? workspace?.agency?.account_email : undefined));
      return true;
    } catch (error) {
      setMessage(errorMessage(error));
      return false;
    } finally {
      setBusy(false);
    }
  }

  const current = typeof workspace === "object" ? workspace?.agency : null;
  const now = useMembershipClock(Boolean(current?.membership_end));
  const remaining = Date.parse(current?.membership_end ?? "") - now;
  const active = remaining > 0;
  useEffect(() => {
    if (!current || busy || editing || mediaId || removing || presentation) return;
    const refresh = () => { if (!document.hidden) setAttempt((value) => value + 1); };
    const interval = window.setInterval(refresh, 30000);
    window.addEventListener("focus", refresh);
    return () => { window.clearInterval(interval); window.removeEventListener("focus", refresh); };
  }, [current, busy, editing, mediaId, removing, presentation]);

  const email = signedInAs;
  return <>
    <header className="dashboard-bar">
      {brand}
      <div className="dashboard-bar-actions">
        <Link href="/" className="dashboard-directory" aria-label="View directory"><span>View directory</span><Compass size={18} aria-hidden /></Link>
        {email && <DashboardNotices key={email} accountEmail={email} />}
        {theme}
      </div>
    </header>
    <div className="dashboard-shell" data-section="roster">
      <aside className="dashboard-rail">
        <nav aria-label="Dashboard">
          <Link href="/dashboard"><LayoutDashboard size={19} aria-hidden />Overview</Link>
          <Link href="/dashboard/agency" aria-current="page"><UsersRound size={19} aria-hidden />Roster</Link>
          <Link href="/dashboard?view=membership"><CreditCard size={19} aria-hidden />Membership</Link>
          <Link href="/dashboard?view=billing"><ReceiptText size={19} aria-hidden />Billing</Link>
          <Link href="/dashboard?view=settings"><Settings size={19} aria-hidden />Settings</Link>
        </nav>
        {email && <button type="button" className="dashboard-signout" disabled={busy} onClick={async () => {
          setBusy(true);
          try {
            await write("auth/logout/", {}, "POST", email);
            window.location.replace("/auth/login");
          } catch (error) { setMessage(errorMessage(error)); setBusy(false); }
        }}><LogOut size={18} aria-hidden />Sign out</button>}
      </aside>
      <section className="agency-workspace">
        {workspace === null ? <p role="status">Loading your roster…</p>
          : workspace === "guest" ? <p><Link href="/auth/login" className="text-link">Sign in</Link> to view your agency.</p>
          : workspace === "unavailable" ? <p role="alert">Couldn’t load your agency. <button className="button button-secondary"
            onClick={() => { setWorkspace(null); setAttempt((value) => value + 1); }}>Try again</button></p>
          : content(workspace)}
      </section>
    </div>
  </>;

  function content(workspace: Workspace) {
    const { agency, invitations } = workspace;
    const capacity = agency?.capacity;
    const requestOpen = capacity && ["requested", "quoted", "accepted"].includes(capacity.status);
    const termEnd = capacity?.term_end ? new Date(capacity.term_end).toLocaleDateString("en-GB", { dateStyle: "medium", timeZone: "Africa/Nairobi" }) : null;

    const media = agency?.entries.find((entry) => entry.id === mediaId && entry.display_name);
    const person = editing && editing !== "new" ? editing : null;
    const rows = agency?.entries ?? [];
    const previews = rows.filter(entry => entry.preview_position != null);
    const used = rows.length - previews.length;
    const artwork = agency?.gallery?.find(item => item.illustrated && item.cover && item.status === "approved");
    const pending = rows.filter((entry) => entry.preview_position == null && entry.status === "review").length;
    const reviewed = rows.filter((entry) => entry.status === "active").length;
    const visible = rows.filter((entry) =>
      (filter === "all" || (entry.preview_position != null ? "preview" : entry.status) === filter) &&
      (entry.display_name || entry.profile__display_name || "").toLowerCase().includes(search.trim().toLowerCase()));
    const resetRoster = () => { setSearch(""); setFilter("all"); setRemoving(null); setEditing(null); };
    return <>
      {agency ? <header className="agency-mast">
        <svg className="agency-facets" viewBox="0 0 320 190" aria-hidden="true">
          <path fill="#8651aa" d="M80 0h240v190H220z" />
          <path fill="#5c3979" d="m70 0 110 60 92-60zM180 60l140 130h-98z" />
          <path fill="#509995" d="M272 0h48v58L180 60z" />
          <path fill="#238c88" d="M180 60l140-2v132z" />
          <path fill="none" stroke="#d8fff7" opacity=".55" d="M70 0l110 60 92-60M0 63l320-5M180 60l140 130M180 60l40 130" />
        </svg>
        <div className="agency-identity">
          <span className="agency-label"><Gem size={17} aria-hidden />Agency dashboard</span>
          <h1>{agency.name}</h1>
          {agency.description && <p className="agency-bio">{agency.description}</p>}
          <div className="agency-meta">
            {agency.city && <span><MapPin size={15} aria-hidden />{[agency.location, agency.city, agency.country].filter(Boolean).join(", ")}</span>}
            <span className="agency-state" data-live={agency.live}>
              {agency.live || agency.approved ? <CheckCircle2 size={15} aria-hidden /> : <Clock3 size={15} aria-hidden />}
              {agency.live ? "Live" : !agency.consent ? "Consent needed" : agency.approved ? "Reviewed" : "Awaiting review"}
            </span>
          </div>
          {!!previews.length && <div className="agency-samples">
            {previews.map(row => <button type="button" key={row.id} aria-label={"Edit preview " + row.display_name}
              disabled={busy || !!media || !!editing} onClick={() => {
                setMessage(""); setEditing(row); setRemoving(null);
                requestAnimationFrame(() => document.querySelector(".roster-person")?.scrollIntoView({block:"start"}));
              }}>
              {row.main_photo ? <Image alt="" src={"/api/v1/agency-workspace/" + row.id + "/photos/" + row.main_photo + "/"} width={65} height={76} unoptimized /> : artwork && agency.live && <Frame photo={{id:artwork.id, illustrated:true, position:row.preview_position!}} alt="" />}
              <span>{row.display_name}</span>
            </button>)}
          </div>}
        </div>
        <div className="agency-quick">
          {agency.live && <Link href={`/agencies/${agency.id}`}>View listing <ArrowUpRight size={16} aria-hidden /></Link>}
          <Link href="/dashboard?view=settings"><Pencil size={15} aria-hidden />Edit agency</Link>
        </div>
      </header> : <h1>Agency invitations</h1>}
      {agency && active && !editing && !media && <section className="agency-term">
        <div><strong>Membership active</strong>
          <p>{used < agency.limit ? `Add your members · ${agency.limit - used} of ${agency.limit} places available` : "Your roster is full"}</p>
          <Link href="/dashboard?view=billing"><ReceiptText size={16} aria-hidden /> View receipts</Link>
        </div>
        {now > 0 && <MembershipCountdown remaining={remaining} termDays={30} />}
      </section>}
      {agency && !editing && !media && <AgencyPresentation key={agency.id} agency={agency}
        open={presentation} onOpen={setPresentation} busy={busy} setBusy={setBusy}
        save={(fields) => perform("presentation", fields)}
        refresh={() => setAttempt((v) => v + 1)} />}
      {message && !editing && <p role="alert" className="field-error">{message}</p>}
      {agency && (!presentation || editing || media) && <div className="agency-workspace-grid">
        <section className="panel stack">
          {media ? <section className="roster-media stack" aria-label="Member media">
            <div className="roster-heading">
              <button type="button" disabled={busy} className="text-link" onClick={() => { setMediaId(null); setAttempt((value) => value + 1); }}><ArrowLeft size={17} aria-hidden />Roster</button>
              <button type="button" disabled={busy} className="text-link" onClick={() => setAttempt((value) => value + 1)}>Refresh status</button>
            </div>
            <h2>{media.display_name} · Photos &amp; videos</h2>
            {media.preview_position != null ? <p>Local preview only. An approved main photo replaces the illustration. Existing files stay visible until staff approve a replacement.</p> :
              <p>Staff review each file separately. The current file stays visible until its replacement is approved.</p>}
            <OnboardingMedia key={`${media.id}-${attempt}`} rosterEntryId={media.id} localPreview={agency.local_media && media.preview_position != null} accountEmail={agency.account_email}
              confirmed={agency.confirmed} onBusyChange={setBusy} details={{ photo_uploads_enabled: agency.photo_uploads_enabled, video_uploads_enabled: agency.video_uploads_enabled,
                age_verified_at: media.age_verified, identity_verified_at: media.identity_verified }} />
          </section> : <>
          <div className="roster-heading">
            <h2><UsersRound size={20} aria-hidden />Roster <span>{used} of {agency.limit}{!!previews.length && " · " + previews.length + " local previews"}</span></h2>
            {!editing && used < agency.limit && <button className="button button-primary" type="button"
              disabled={busy} onClick={() => { setMessage(""); setRemoving(null); setEditing("new"); }}><Plus size={17} aria-hidden />Add person</button>}
          </div>
          {editing && <PersonForm key={person?.id ?? "new"} entry={person} agency={agency} busy={busy} error={message}
            onCancel={() => { setEditing(null); setMessage(""); }}
            onSubmit={async (fields) => {
              if (await perform(person ? "edit" : "add", fields)) resetRoster();
            }} />}
          {!editing && !rows.length && <div className="roster-empty">
            <div className="roster-art" aria-hidden><span /><span /><span><UserRound size={31} /><i /></span></div>
            <h3>Start your roster</h3>
            <p>Add your first person, then upload their photos and videos.</p>
          </div>}
          {!editing && !!rows.length && <>
            <div className="roster-tools">
              <label><Search size={17} aria-hidden /><input type="search" placeholder="Search by name" aria-label="Search roster" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
              <select aria-label="Filter by status" value={filter} onChange={(event) => setFilter(event.target.value)}>
                <option value="all">All profiles</option>
                {!!previews.length && <option value="preview">Local previews ({previews.length})</option>}
                <option value="active">Reviewed ({reviewed})</option>
                <option value="review">Awaiting review ({pending})</option>
                {rows.some((row) => row.status === "invited") && <option value="invited">Awaiting consent</option>}
              </select>
            </div>
            {!visible.length && <p>No matches. <button type="button" className="text-link" onClick={resetRoster}>Clear filters</button></p>}
          </>}
          <ul className="agency-workspace-rows">
            {!editing && visible.map((entry) => <li key={entry.id}>
              <span className="roster-avatar">{!entry.main_photo && entry.preview_position != null && artwork && agency.live ?
                <Frame photo={{id:artwork.id, illustrated:true, position:entry.preview_position}} alt="" /> : entry.main_photo && entry.display_name ?
                <Image alt="" src={`/api/v1/agency-workspace/${entry.id}/photos/${entry.main_photo}/`} width={48} height={54} unoptimized />
                : (entry.display_name || entry.profile__display_name)?.slice(0, 1)}</span>
              <div><strong>{entry.display_name || entry.profile__display_name}</strong>
                <small data-reviewed={entry.status === "active"}>{entry.preview_position != null ? "Local preview" : entry.status === "active" ? "Reviewed" : entry.status === "review" ? "Awaiting review" : "Awaiting consent"}</small>
                {!!entry.media_pending && <small>{entry.media_pending} media awaiting review</small>}
                {!!entry.media_rejected && <small className="field-error">{entry.media_rejected} media declined</small>}
                {agency.contact_phone && <small>Agency · {agency.contact_phone}</small>}
              </div>
              {!editing && <div className="roster-row-actions">
                {removing === entry.id ? <>
                  <button type="button" disabled={busy} onClick={() => setRemoving(null)}>Keep</button>
                  <button type="button" disabled={busy} onClick={async () => {
                    if (await perform("remove", { entry_id: entry.id })) resetRoster();
                  }}>Confirm removal</button>
                </> : <>
                  {entry.display_name && (entry.preview_position == null || agency.local_media) && <button type="button" className="roster-open-media" disabled={busy} onClick={(event) => {
                    const panel = event.currentTarget.closest(".panel");
                    setMessage(""); setMediaId(entry.id);
                    panel?.scrollIntoView({ block: "start" });
                  }}><Images size={17} aria-hidden />Photos &amp; videos</button>}
                  {entry.display_name && <button type="button" disabled={busy} onClick={() => {
                    setMessage(""); setRemoving(null); setEditing(entry);
                  }}>Edit</button>}
                  <button type="button" disabled={busy} onClick={() => setRemoving(entry.id)}>Remove</button>
                </>}
              </div>}
            </li>)}
          </ul>
          {used >= agency.limit && <p>Your roster is full. Free a place or request a higher limit.</p>}
          </>}
        </section>

        <section className="panel stack">
          <h2><Gem size={20} aria-hidden />Roster capacity</h2>
          <div className="capacity-total"><strong>{Math.max(0, agency.limit - used)}</strong> of {agency.limit} places available</div>
          <div className="capacity-track" aria-hidden><span style={{width: Math.min(100, used * 100 / agency.limit) + "%"}} /></div>
          <div className="capacity-counts"><span>{reviewed} reviewed</span><span>{pending} awaiting review</span></div>
          {capacity && <>
            <p><strong>{capacity.requested_limit} total places</strong> · {statuses[capacity.status]}</p>
            {capacity.quoted_amount && <p>{capacity.currency} {capacity.quoted_amount} extra{termEnd && <> · Until {termEnd}</>}</p>}
            {capacity.status === "quoted" && <button className="button button-primary" type="button" disabled={busy} onClick={() => void perform("accept", { request_id: capacity.id })}>Accept quote</button>}
            {capacity.status === "accepted" && <p>Extra places unlock after payment verification.</p>}
            {requestOpen && <button className="button button-secondary" type="button" disabled={busy} onClick={() => void perform("close", { request_id: capacity.id })}>Close request</button>}
          </>}
          {!requestOpen && <details className="capacity-request" open={used >= agency.limit || undefined}>
            <summary>Extra places <ChevronDown size={17} aria-hidden /></summary>
            <form className="stack" onSubmit={async (event) => {
            event.preventDefault();
            if (await perform("request", { requested_limit: Number(places) })) setPlaces("");
          }}>
            <p>Enter the new total, including your current places, to request a quote.</p>
            <label htmlFor="agency-total-places">Requested total places</label>
            <input id="agency-total-places" type="number" inputMode="numeric" min={agency.limit + 1} max={32767} value={places} onChange={(event) => setPlaces(event.target.value)} required />
            <button className="button button-secondary" disabled={busy}>Request more places</button>
          </form></details>}
        </section>
        <section className="panel stack agency-checks">
          <h2><ShieldCheck size={20} aria-hidden />Agency checks</h2>
          <dl>
            {([
              ["Email", agency.email_confirmed ?? agency.confirmed, "Confirmed", "Unconfirmed"],
              ["Publication consent", agency.consent, "Confirmed", "Needed"],
              ["Agency listing", agency.approved, "Reviewed", "Awaiting review"],
              ["Membership", active, "Active", "Inactive"],
            ] as const).map(([label, ok, done, waiting]) => <div key={label}>
              <dt>{label}</dt><dd data-ready={!!ok}>{ok ? <CheckCircle2 size={15} aria-hidden /> : <CircleDashed size={15} aria-hidden />}{ok ? done : waiting}</dd>
            </div>)}
          </dl>
          <Link href="/dashboard#verification">View account checks <ArrowUpRight size={16} aria-hidden /></Link>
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
    </>;
  }
}


function PersonForm({ agency, entry, busy, error, onSubmit, onCancel }: {
  agency: NonNullable<Workspace["agency"]>; entry: AgencyRosterEntry | null; busy: boolean;
  error: string; onSubmit: (data: object) => Promise<void>; onCancel: () => void;
}) {
  const [services, setServices] = useState<ListingService[] | null>(null);
  const [retry, setRetry] = useState(0);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    request<ListingService[]>("listing-services/", { signal: controller.signal })
      .then((items) => { if (!controller.signal.aborted) setServices(items.filter((item) => item.active)); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [retry]);
  const details = entry?.details;
  return <form className="roster-person" onSubmit={(event) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const list = (name: string) => String(data.get(name) ?? "").split(",").map((value) => value.trim()).filter(Boolean);
    void onSubmit({
      details: {
        gender: data.get("gender"), declared_age: data.get("age") ? Number(data.get("age")) : null,
        show_age: data.has("show_age"), languages: list("languages"), interests: list("interests"),
        availability: data.getAll("availability"), meeting_preferences: data.getAll("meeting_preferences"),
      },
      ...(services && { services: data.getAll("services") }),
      ...(entry && { entry_id: entry.id, revision: entry.revision }),
      display_name: data.get("display_name"), introduction: data.get("introduction"),
      contact_source: "agency",
      permission: data.has("permission"),
    });
  }}>
    <fieldset disabled={busy} className="stack">
      <legend>{entry ? "Edit listing" : "Add a roster listing"}</legend>
      <label>Display name<input name="display_name" maxLength={80} defaultValue={entry?.display_name} required /></label>
      <label>Introduction (optional)<textarea name="introduction" maxLength={1500} rows={4} defaultValue={entry?.introduction} /></label>
      <details className="roster-section">
        <summary>Profile details</summary>
        <div className="stack">
          <label>Gender<select name="gender" defaultValue={details?.gender || ""}>
            <option value="">Unspecified</option>
            {Object.entries(genders).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select></label>
          <label>Age<input name="age" type="number" min={18} max={120} inputMode="numeric" defaultValue={details?.declared_age ?? ""} /></label>
          <label className="roster-permission"><input name="show_age" type="checkbox" defaultChecked={details?.show_age} />Show age on the public profile</label>
          <label>Languages<input name="languages" placeholder="English, Swahili" defaultValue={details?.languages?.join(", ")} /></label>
          <label>Interests<input name="interests" placeholder="Travel, music" defaultValue={details?.interests?.join(", ")} /></label>
          <p>Separate entries with commas. Add up to 8 languages and 12 interests.</p>
        </div>
      </details>
      <details className="roster-section">
        <summary>Services &amp; availability</summary>
        <fieldset className="roster-options">
          <legend>Services</legend>
          {failed ? <button type="button" className="text-link" onClick={() => { setFailed(false); setRetry(retry + 1); }}>Retry loading services</button>
            : !services ? <p>Loading services…</p> : services.length ? services.map((service) =>
              <label key={service.id}><input type="checkbox" name="services" value={service.id} defaultChecked={entry?.services?.includes(service.id)} />{service.name}</label>)
              : <p>No approved services available.</p>}
        </fieldset>
        <fieldset className="roster-options">
          <legend>Meeting preferences</legend>
          {Object.entries(meetingOptions).map(([id, name]) => <label key={id}><input type="checkbox" name="meeting_preferences" value={id}
            defaultChecked={details?.meeting_preferences?.some((item) => item === id)} />{name}</label>)}
        </fieldset>
        <fieldset className="roster-options">
          <legend>Availability</legend>
          {["weekdays", "weekends", "evenings", "flexible"].map((item) => <label key={item}><input type="checkbox" name="availability" value={item}
            defaultChecked={details?.availability?.includes(item)} />{item[0].toUpperCase() + item.slice(1)}</label>)}
        </fieldset>
      </details>
      <p>All enquiries go through {agency.name}. {agency.contact_phone || "Add the agency number in settings first."}</p>

      {entry?.preview_position != null ? <p>Local preview only. This illustration cannot be published or verified.</p> : <>
      <label className="roster-permission"><input type="checkbox" name="permission" required />
        <span>I have this adult’s permission to publish their details and the selected number.</span></label>
      <p>{entry ? "Changes hide this listing until staff review it again." : "Save this profile first, then open Photos & videos on the roster. Staff verify age, identity and consent before publication."}</p></>}
      {error && <p role="alert" className="field-error">{error}</p>}
      <div className="roster-heading">
        <button className="button button-secondary" type="button" onClick={onCancel}>Cancel</button>
        <button className="button button-primary" type="submit">{busy ? "Saving…" : entry?.preview_position != null ? "Save preview" : "Save for review"}</button>
      </div>
    </fieldset>
  </form>;
}
