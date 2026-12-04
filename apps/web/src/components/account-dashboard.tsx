"use client";

import { VideoDashboard } from "@/components/video-dashboard";
import { ListingPreviewCard } from "@/components/listing-preview-card";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { ArrowRight, ArrowUpRight, Clock3, CreditCard, FileText, Images, LayoutDashboard, LockKeyhole, LogOut, Pencil, Settings, ShieldCheck } from "lucide-react";
import { type Account, type Announcement, type Draft, type Locations, type MembershipPlan, type OnboardingSetup, type Session, errorMessage, genders, request, write } from "@/lib/api";
import { findMembershipOffer, membershipAmount, membershipHref } from "@/lib/membership";

type DashboardState =
  | { status: "loading" | "guest" | "unavailable" }
  | { status: "ready"; account: Account; draft: Draft | null; locations: Locations | null; onboarding: OnboardingSetup | null; announcements: Announcement[] };

export function AccountDashboard({ plans }: { plans: MembershipPlan[] }) {
  const [state, setState] = useState<DashboardState>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    const init = { signal: controller.signal };
    async function load() {
      const session = await request<Session>("auth/session/", init);
      if (!session.account) {
        setState({ status: "guest" });
        return;
      }
      const [draft, locations, onboarding, announcements] = await Promise.all([
        request<Draft | null>("profile/me/", init),
        request<Locations>("location-catalog/", init).catch(() => null),
        request<OnboardingSetup>("auth/onboarding/", init).catch(() => null),
        request<Announcement[]>("announcements/?audience=dashboard", init).catch(() => []),
      ]);
      if (!controller.signal.aborted) setState({ status: "ready", account: session.account, draft, locations, onboarding, announcements });
    }
    load().catch(() => { if (!controller.signal.aborted) setState({ status: "unavailable" }); });
    return () => controller.abort();
  }, []);

  if (state.status === "loading") return <div className="dashboard-entry panel" role="status"><h1>Dashboard</h1><p>Loading your account…</p></div>;
  if (state.status === "guest") return <div className="dashboard-entry empty-state"><LockKeyhole size={24} aria-hidden /><h1>Sign in to manage your profile</h1><div className="hero-actions"><Link className="button button-primary" href="/auth/login">Sign in</Link><Link className="button button-secondary" href="/auth/register">Create an account</Link></div></div>;
  if (state.status !== "ready") return <div className="dashboard-entry panel" role="alert"><h1>Dashboard</h1><p>Your account couldn’t load. Refresh the page to try again.</p></div>;
  return <DraftWorkspace account={state.account} initialDraft={state.draft} locations={state.locations} onboarding={state.onboarding} announcements={state.announcements} plans={plans} onLogout={() => setState({ status: "guest" })} />;
}

const reviewLabels = { draft: "Draft", pending: "In review", approved: "Approved", rejected: "Needs changes", restricted: "Restricted" };
function subscribeClock(notify: () => void) {
  const timer = window.setInterval(notify, 1000);
  window.addEventListener("focus", notify);
  return () => { window.clearInterval(timer); window.removeEventListener("focus", notify); };
}
const readClock = () => Math.floor(Date.now() / 1000) * 1000;
const serverClock = () => 0;
const idleClock = () => () => {};

function timeRemaining(milliseconds: number) {
  const minutes = Math.max(1, Math.ceil(milliseconds / 60_000));
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor((minutes % 1440) / 60);
  return days > 0 ? `${days}d ${hours}h` : hours > 0 ? `${hours}h ${minutes % 60}m` : `${minutes}m`;
}
const dashboardSections = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "listings", label: "Listings", icon: FileText },
  { id: "membership", label: "Membership", icon: CreditCard },
  { id: "settings", label: "Settings", icon: Settings },
] as const;
type DashboardSection = (typeof dashboardSections)[number]["id"];

function DashboardLink({ section, children, className, current }: {
  section: DashboardSection;
  children: React.ReactNode;
  className?: string;
  current?: boolean;
}) {
  const href = section === "overview" ? "/dashboard" : `/dashboard?view=${section}`;
  return <Link href={href} className={className} aria-current={current ? "page" : undefined} onNavigate={(event) => {
    event.preventDefault();
    if (location.pathname + location.search !== href) history.pushState(null, "", href);
  }}>{children}</Link>;
}

function DraftWorkspace({ account, initialDraft, locations, onboarding: initialOnboarding, announcements, plans, onLogout }: {
  account: Account; initialDraft: Draft | null; locations: Locations | null; onboarding: OnboardingSetup | null; announcements: Announcement[]; plans: MembershipPlan[]; onLogout: () => void;
}) {
  const [draft, setDraft] = useState(initialDraft);
  const [onboarding, setOnboarding] = useState(initialOnboarding);
  const [selectedCity, setSelectedCity] = useState(initialDraft?.city ?? "");
  const savedArea = locations?.areas.find((area) => area.id === initialDraft?.area);
  const [selectedNeighbourhood, setSelectedNeighbourhood] = useState(savedArea?.parent ?? savedArea?.id ?? "");
  const [selectedLocalArea, setSelectedLocalArea] = useState(savedArea?.parent ? savedArea.id : "");
  const areas = locations?.areas.filter((area) => area.city === selectedCity && !area.parent) ?? [];
  const localAreas = locations?.areas.filter((area) => area.city === selectedCity && area.parent === selectedNeighbourhood) ?? [];
  const [pending, setPending] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean } | null>(null);
  const [unsavedChanges, setUnsavedChanges] = useState(false);
  const [formRevision, setFormRevision] = useState(0);
  const requestedView = useSearchParams().get("view");
  const section = dashboardSections.find(({ id }) => id === requestedView) ?? dashboardSections[0];
  const overview = section.id === "overview";
  const heading = useRef<HTMLHeadingElement>(null);
  const lastSection = useRef(section.id);
  useEffect(() => {
    if (lastSection.current === section.id) return;
    lastSection.current = section.id;
    heading.current?.focus();
  }, [section.id]);
  const canSubmit = Boolean(!unsavedChanges && account.email_verified_at && draft?.display_name && draft.city);
  const agency = onboarding?.kind === "organisation";
  const hasListing = Boolean(agency || draft || (onboarding && onboarding.step !== 0));
  const cityId = agency ? onboarding?.agency_city : draft?.city;
  const listingCity = locations?.cities.find(({ id }) => id === cityId);
  const listingArea = locations?.areas.find(({ id, city }) => id === (agency ? onboarding?.agency_area : draft?.area) && city === cityId);
  const market = cityId ? listingCity?.country ?? onboarding?.country : null;
  const marketName = locations?.countries.find(({ code }) => code === market)?.name;
  const place = [listingArea?.name, listingArea?.parent_name, listingCity?.name, marketName].filter(Boolean).join(", ");
  const selection = onboarding?.selected_plan;
  const offer = selection && selection.country === market ? findMembershipOffer(plans, selection) : null;
  const plan = offer?.plan.audience === (agency ? "organisation" : "individual") ? offer : null;
  const listingName = (agency ? onboarding?.agency_name : draft?.display_name)?.trim() || (agency ? "Untitled agency" : "Untitled profile");
  const paymentAllowed = agency || draft?.moderation_status !== "restricted";
  const endsAt = !agency && draft?.membership_ends_at ? Date.parse(draft.membership_ends_at) : 0;
  const runClock = Boolean(endsAt && draft?.active_membership);
  const now = useSyncExternalStore(runClock ? subscribeClock : idleClock, runClock ? readClock : serverClock, serverClock);
  const membershipExpired = Boolean(endsAt && (!draft?.active_membership || now >= endsAt));
  const membershipActive = Boolean(!agency && draft?.active_membership && !membershipExpired);
  const live = Boolean(!agency && draft?.published && !membershipExpired);
  const listingStatus = agency || !draft ? "Draft" : live ? "Live" : membershipExpired ? "Expired"
    : membershipActive && draft.paused && draft.publication_ready ? "Unpublished" : reviewLabels[draft.moderation_status];
  const previewTier = plan?.plan.slug === "vip" || plan?.plan.slug === "vvip" ? plan.plan.slug : undefined;
  const listingTier = membershipActive ? draft?.directory_tier : previewTier;
  const checkoutHref = plan && selection ? membershipHref("/checkout", selection) : "/onboarding";
  const paymentLabel = membershipActive || membershipExpired ? "Renew membership" : plan ? "Pay now" : "Choose a plan";
  const planName = plan ? plan.plan.name : selection ? "Saved plan unavailable" : "No plan selected";
  const planDetail = plan ? `${plan.rate.duration_days} days` : selection ? "Choose a currently available plan." : "Continue setup to choose your plan.";

  async function act(action: () => Promise<string>) {
    setPending(true);
    setFeedback(null);
    try {
      setFeedback({ message: await action() });
    } catch (error) {
      setFeedback({ message: errorMessage(error), error: true });
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="dashboard-shell">
      <aside className="dashboard-rail">
        <nav aria-label="Dashboard">
          {dashboardSections.map(({ id, label, icon: Icon }) => (
            <DashboardLink key={id} section={id} current={section.id === id}><Icon size={19} aria-hidden />{label}</DashboardLink>
          ))}
        </nav>
        <button type="button" className="dashboard-signout" aria-label="Sign out" disabled={pending} onClick={() => void act(async () => {
          await write("auth/logout/");
          onLogout();
          return "Signed out.";
        })}><LogOut size={18} aria-hidden /> <span>Sign out</span></button>
      </aside>
      <div className="workspace">
      {announcements.length > 0 && <section className="dashboard-announcements" aria-label="Announcements">
        {announcements.map((item) => <article key={item.id}><strong>{item.title}</strong><p>{item.message}</p>{item.link ? <a href={item.link}>{item.link_label || "Open"}</a> : null}</article>)}
      </section>}
      <header className="workspace-header">
        <h1 ref={heading} tabIndex={-1}>{section.label}</h1>
        {overview && <p>Check your listing and see what’s ready to publish.</p>}
      </header>
      {feedback && <p className={`notice ${feedback.error ? "field-error" : "success-text"}`} role={feedback.error ? "alert" : "status"}>{feedback.message}</p>}
      {overview && <div className="workspace-summary">
        <DashboardLink section="listings"><FileText size={19} aria-hidden /><div><span>Listing status</span><strong>{hasListing ? listingStatus : "No listing"}</strong></div><ArrowRight size={16} aria-hidden /></DashboardLink>
        <DashboardLink section="membership"><CreditCard size={19} aria-hidden /><div><span>Membership</span><strong>{membershipActive ? "Active" : membershipExpired ? "Expired" : plan ? "Plan selected" : "Inactive"}</strong></div><ArrowRight size={16} aria-hidden /></DashboardLink>
        <DashboardLink section="settings"><ShieldCheck size={19} aria-hidden /><div><span>Account checks</span><strong>{!account.email_verified_at ? "Verify email" : !agency && draft?.age_verified_at && draft.identity_verified_at ? "Verified" : "Email confirmed"}</strong></div><ArrowRight size={16} aria-hidden /></DashboardLink>
      </div>}
      <div className="workspace-grid" data-view={section.id}>
        <div className="workspace-listings" hidden={!overview && section.id !== "listings"}>
          <h2>Your listing</h2>
          {hasListing ? (
            <section className="panel listing-card" aria-label={agency ? "Agency listing draft" : "Individual listing"}>
              <header className="listing-card-header">
                <p>{agency ? "Agency listing" : live ? "Public listing" : "Listing preview"}</p>
                <span className="listing-card-status" data-live={listingStatus === "Live"}>{listingStatus}</span>
              </header>
              <div className="listing-card-body">
              <ListingPreviewCard name={listingName} place={place} tier={listingTier} age={agency ? null : draft?.age} verified={live}
                photo={!agency && draft?.card_photo_id ? `/api/v1/profile/me/photos/${draft.card_photo_id}/` : undefined}
                href={live && draft ? `/discover/${draft.id}` : undefined} />
              <div className="listing-card-management">
              <div className="listing-card-plan">
                <CreditCard size={19} aria-hidden />
                <div>
                  <strong>{planName}</strong>
                  <p>{planDetail}</p>
                </div>
                {plan && <strong className="listing-card-price">{membershipAmount(plan.rate)}</strong>}
              </div>
              {membershipActive && endsAt > 0 && <div className="listing-card-countdown">
                <Clock3 size={18} aria-hidden />
                <div><strong>{live ? "Time left live" : "Membership time left"}</strong>
                  <p>{now > 0 ? timeRemaining(endsAt - now) : "Checking expiry…"} · Ends <time dateTime={draft?.membership_ends_at ?? undefined}>{new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(endsAt)}</time></p>
                </div>
              </div>}
              {membershipActive && !live && <p className="listing-visibility-note">{draft?.publication_ready ? "Membership time continues while the listing is unpublished." : "Membership is active. Verification, approval and publication consent are required to go live."}</p>}
              <footer className="listing-card-actions">
                <Link className="button button-secondary" href={onboarding?.step === 5 ? "/onboarding?edit=listing" : "/onboarding"}><Pencil size={16} aria-hidden /> Edit listing</Link>
                {paymentAllowed && <Link className="button button-primary" href={checkoutHref}>
                  {paymentLabel} <ArrowRight size={16} aria-hidden />
                </Link>}
                {membershipActive && draft?.publication_ready && (live || draft.paused) && <button type="button" className="button button-secondary" disabled={pending} onClick={() => void act(async () => {
                  const saved = await write<Draft>("profile/me/", { paused: live }, "PUT");
                  setDraft(saved);
                  setFormRevision((revision) => revision + 1);
                  return saved.published ? "Listing published." : saved.paused ? "Listing unpublished." : "Visibility saved. Your listing will appear when it’s eligible.";
                })}>{live ? "Unpublish" : "Publish listing"}</button>}
              </footer>
              {membershipActive && draft && <div className="listing-card-links">
                <Link className="text-link" href="/onboarding?edit=media"><Images size={16} aria-hidden /> Manage media</Link>
                {live && <Link className="text-link" href={`/discover/${draft.id}`}>View public listing <ArrowUpRight size={16} aria-hidden /></Link>}
              </div>}
              </div>
              </div>
            </section>
          ) : (
            <section className="panel workspace-empty">
              <span className="listing-card-icon"><FileText size={24} aria-hidden /></span>
              <h3>Create your first listing</h3>
              <p>Start with a private draft and publish when it’s eligible.</p>
              <Link className="button button-primary" href="/onboarding">Create listing <ArrowRight size={16} aria-hidden /></Link>
            </section>
          )}
          {section.id === "listings" && draft && <VideoDashboard uploadsEnabled={draft.video_uploads_enabled} canUpload={Boolean(account.email_verified_at && draft.age_verified_at && draft.identity_verified_at)} />}
          {overview && (!agency || draft) && <DashboardLink section="settings" className="text-link">Profile settings <ArrowRight size={15} aria-hidden /></DashboardLink>}
        </div>
        {section.id === "membership" && <section className="panel stack workspace-membership">
          <h2>{membershipActive ? "Active membership" : "Selected plan"}</h2>
          <div className="listing-card-plan">
            <CreditCard size={19} aria-hidden /><div><strong>{planName}</strong><p>{planDetail}</p></div>
            {plan && <strong className="listing-card-price">{membershipAmount(plan.rate)}</strong>}
          </div>
          {paymentAllowed && <div className="hero-actions">
            {hasListing && <Link className="button button-primary" href={checkoutHref}>{paymentLabel}<ArrowRight size={16} aria-hidden /></Link>}
            <Link className="button button-secondary" href="/pricing">Compare plans</Link>
          </div>}
        </section>}
        {(!agency || draft) && <section className="panel workspace-tools" hidden={section.id !== "settings"}>
            <h2>Profile settings</h2>
            <div className="stack workspace-tools-content">
              {!locations && <p role="status">Locations couldn’t load. Refresh the page to choose a town.</p>}
              {draft?.moderation_status === "approved" && (
                <p>Changing your name, introduction, gender or location sends your listing back to draft for review.</p>
              )}
              <form key={formRevision} className="stack" onChange={() => setUnsavedChanges(true)} onSubmit={(event) => {
                event.preventDefault();
                const data = new FormData(event.currentTarget);
                void act(async () => {
                  const city = data.get("city");
                  const area = selectedLocalArea || selectedNeighbourhood;
                  const areaChanged = Boolean(locations && (areas.length || selectedCity !== draft?.city) && area !== (draft?.area ?? ""));
                  const update = {
                    display_name: data.get("display_name"),
                    introduction: data.get("introduction"),
                    gender: data.get("gender"),
                    show_age: data.has("show_age"),
                    publication_consent: data.has("publication_consent"),
                    paused: !data.has("allow_visibility"),
                    ...(city !== null && city !== (draft?.city ?? "") ? { city: city || null } : {}),
                    ...(areaChanged ? { area: area || null } : {}),
                  };
                  const saved = await write<Draft>("profile/me/", update, "PUT");
                  const savedArea = locations?.areas.find((item) => item.id === saved.area);
                  if (city !== null && city !== (draft?.city ?? "")) {
                    const nextMarket = locations?.cities.find(({ id }) => id === saved.city)?.country;
                    setOnboarding((current) => current?.kind === "individual" && current.selected_plan?.country !== nextMarket
                      ? { ...current, selected_plan: null } : current);
                  }
                  setDraft(saved);
                  setSelectedCity(saved.city ?? "");
                  setSelectedNeighbourhood(savedArea?.parent ?? savedArea?.id ?? "");
                  setSelectedLocalArea(savedArea?.parent ? savedArea.id : "");
                  setUnsavedChanges(false);
                  setFormRevision((revision) => revision + 1);
                  return "Profile saved.";
                });
              }}>
                <fieldset className="stack" disabled={pending}>
                  <label>Display name<input name="display_name" maxLength={60} defaultValue={draft?.display_name} /></label>
                  <label>Introduction<textarea name="introduction" rows={4} maxLength={500} defaultValue={draft?.introduction} /></label>
                  <label>Gender (optional)
                    <select name="gender" defaultValue={draft?.gender ?? ""}>
                      <option value="">Prefer not to say</option>
                      {Object.entries(genders).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                    </select>
                  </label>
                  <label className="checkbox-label"><input type="checkbox" name="show_age" defaultChecked={draft?.show_age} /><span>Show my age after verification and include my profile in age-range searches.</span></label>
                  <label>City or town<select name="city" value={selectedCity} onChange={(event) => {
                    setSelectedCity(event.target.value);
                    setSelectedNeighbourhood("");
                    setSelectedLocalArea("");
                  }} disabled={!locations}>
                    <option value="">Choose a city</option>
                    {draft?.city && !locations?.cities.some((city) => city.id === draft.city) && <option value={draft.city}>Previously selected city (currently unavailable)</option>}
                    {locations?.cities.map((city) => <option value={city.id} key={city.id}>{city.name}, {city.country}</option>)}
                  </select></label>
                  {areas.length > 0 && (
                    <label>Neighbourhood (optional)
                      <select name="area" value={selectedNeighbourhood} onChange={(event) => {
                        setSelectedNeighbourhood(event.target.value);
                        setSelectedLocalArea("");
                      }}>
                        <option value="">Select a neighbourhood</option>
                        {areas.map((area) => <option key={area.id} value={area.id}>{area.name}</option>)}
                      </select>
                    </label>
                  )}
                  {localAreas.length > 0 && (
                    <label>Local area (optional)
                      <select value={selectedLocalArea} onChange={(event) => setSelectedLocalArea(event.target.value)}>
                        <option value="">Select a local area</option>
                        {localAreas.map((area) => <option key={area.id} value={area.id}>{area.name}</option>)}
                      </select>
                    </label>
                  )}
                  <label className="checkbox-label"><input type="checkbox" name="publication_consent" defaultChecked={draft?.publication_consent} /><span>I consent to publishing my approved profile once all requirements are met.</span></label>
                  <label className="checkbox-label"><input type="checkbox" name="allow_visibility" defaultChecked={draft ? !draft.paused : false} /><span>Allow visibility when eligible</span></label>
                  <button className="button button-primary" disabled={pending}>Save draft</button>
                </fieldset>
              </form>
              {draft && (confirmDelete ? (
                <div className="stack" role="group" aria-label="Confirm draft deletion">
                  <p>Delete the profile and its saved details?</p>
                  <div className="hero-actions">
                    <button className="button button-secondary" disabled={pending} onClick={() => setConfirmDelete(false)}>Cancel</button>
                    <button className="button button-secondary danger" disabled={pending} onClick={() => void act(async () => {
                      await write("profile/me/", {}, "DELETE");
                      setConfirmDelete(false);
                      setDraft(null);
                      setOnboarding((current) => current?.kind === "individual" ? { ...current, step: 0, selected_plan: null } : current);
                      setUnsavedChanges(false);
                      setFormRevision((revision) => revision + 1);
                      setSelectedCity("");
                      setSelectedNeighbourhood("");
                      setSelectedLocalArea("");
                      return "Profile deleted.";
                    })}>Yes, delete profile</button>
                  </div>
                </div>
              ) : <button className="plain-button danger" disabled={pending} onClick={() => setConfirmDelete(true)}>Delete profile</button>)}
            </div>
          </section>}
        <aside className="panel stack workspace-status" hidden={!overview && section.id !== "settings"}>
          <h2><ShieldCheck size={20} aria-hidden /> {overview ? "Verification" : agency ? "Agency status" : draft?.published ? "Public profile" : "Private profile"}</h2>
          {!overview && <p className="workspace-email">{account.email}</p>}
          <dl className="status-list">
            <div><dt>Email</dt><dd>{account.email_verified_at ? "Confirmed" : "Confirmation required"}</dd></div>
            {agency ? <div><dt>Publication consent</dt><dd>{onboarding?.agency_consent ? "Confirmed" : "Not confirmed"}</dd></div> : <>
            <div><dt>Adult age</dt><dd>{draft?.age_verified_at ? "Verified" : "Pending verification"}</dd></div>
            <div><dt>Identity</dt><dd>{draft?.identity_verified_at ? "Verified" : "Pending verification"}</dd></div>
            {!overview && <div><dt>Review</dt><dd>{draft ? reviewLabels[draft.moderation_status] : "Draft"}</dd></div>}
            </>}
          </dl>
          {!agency && draft?.moderation_status === "draft" && (
            <>
              {!canSubmit && <p>{unsavedChanges
                ? "Save your changes before submitting."
                : "Confirm your email and save a display name and town to submit your draft."}</p>}
              <button className="button button-secondary" disabled={pending || !canSubmit} onClick={() => void act(async () => {
                setDraft(await write<Draft>("profile/me/submit/"));
                return "Profile submitted for review.";
              })}>Submit for review</button>
            </>
          )}
          {!agency && draft?.moderation_status === "rejected" && <p>Revise your draft and save it before submitting again.</p>}
          {agency && <Link className="text-link" href="/contact">Agency support</Link>}
          {!account.email_verified_at && <button className="button button-secondary" disabled={pending} onClick={() => void act(async () => {
            await write("auth/verify/resend/");
            return "Verification link requested. Check your email.";
          })}>Resend confirmation email</button>}
        </aside>
      </div>
      </div>
    </div>
  );
}
