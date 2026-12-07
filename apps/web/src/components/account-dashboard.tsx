"use client";

import { DashboardMembership } from "@/components/dashboard-membership";
import { DashboardBilling } from "@/components/dashboard-billing";
import { DashboardInboxPage } from "@/components/dashboard-notices";
import { DashboardSettings } from "@/components/dashboard-settings";
import { VideoDashboard } from "@/components/video-dashboard";
import { ListingPreviewCard } from "@/components/listing-preview-card";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore, type CSSProperties } from "react";
import { ArrowRight, ArrowUpRight, Building2, Clock3, CreditCard, Eye, EyeOff, FileText, Images, LayoutDashboard, LockKeyhole, LogOut, Pencil, ReceiptText, Settings, ShieldCheck } from "lucide-react";
import { type Account, type Draft, type Locations, type MembershipPlan, type OnboardingSetup, type Session, errorMessage, request, write } from "@/lib/api";
import { findMembershipOffer, membershipAmount, membershipHref } from "@/lib/membership";
import { publicProfileHref } from "@/lib/profile-links";

type DashboardState =
  | { status: "loading" | "guest" | "unavailable" }
  | { status: "ready"; account: Account; draft: Draft | null; locations: Locations | null; onboarding: OnboardingSetup | null };

export function AccountDashboard({ plans, hasSessionCookie }: { plans: MembershipPlan[]; hasSessionCookie: boolean }) {
  const [state, setState] = useState<DashboardState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  const activeEmail = useRef<string | null>(null);
  const updateAccount = useCallback((account: Account | null) => {
    if (account && activeEmail.current !== account.email) {
      setState({ status: "loading" });
      setAttempt((previous) => previous + 1);
      return;
    }
    setState((current) => {
      if (current.status !== "ready") return current;
      if (!account) return { status: "guest" };
      return current.account.email === account.email && current.account.email_verified_at === account.email_verified_at
        && current.account.profile_in_trash === account.profile_in_trash
        ? current : { ...current, account };
    });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const init = { signal: controller.signal };
    const loadData = () => Promise.allSettled([
      request<Draft | null>("profile/me/", init),
      request<Locations>("location-catalog/", init),
      request<OnboardingSetup>("auth/onboarding/", init),
    ]);
    async function load() {
      // Django authenticates each request. The cookie only tells us when to start them.
      const pendingData = hasSessionCookie ? loadData() : null;
      const session = await request<Session>("auth/session/", init);
      if (controller.signal.aborted) return;
      if (!session.account) {
        const consoleSession = await fetch("/admin/session/", { ...init, cache: "no-store" })
          .then((response) => response.ok ? response.json() : null)
          .catch(() => null);
        if (controller.signal.aborted) return;
        if (consoleSession?.signed_in === true || session.owner_sign_in_required) {
          window.location.replace(consoleSession?.signed_in === true ? "/admin/" : "/admin/login/");
          return;
        }
        controller.abort();
        setState({ status: "guest" });
        return;
      }
      const [draft, locations, onboarding] = await (pendingData ?? loadData());
      if (draft.status === "rejected") throw draft.reason;
      if (controller.signal.aborted) return;
      activeEmail.current = session.account.email;
      setState({
        status: "ready", account: session.account, draft: draft.value,
        locations: locations.status === "fulfilled" ? locations.value : null,
        onboarding: onboarding.status === "fulfilled" ? onboarding.value : null,
      });
    }
    load().catch(() => { if (!controller.signal.aborted) setState({ status: "unavailable" }); });
    return () => controller.abort();
  }, [attempt, hasSessionCookie]);

  if (state.status === "loading") return <div className="dashboard-entry panel" role="status"><h1>Dashboard</h1><p>Loading your account…</p></div>;
  if (state.status === "guest") return <div className="dashboard-entry empty-state"><LockKeyhole size={24} aria-hidden /><h1>Sign in to manage your profile</h1><div className="hero-actions"><Link className="button button-primary" href="/auth/login">Sign in</Link><Link className="button button-secondary" href="/auth/register">Create an account</Link></div></div>;
  if (state.status !== "ready") return <div className="dashboard-entry panel">
    <h1>Dashboard</h1>
    <p role="alert">Your account couldn’t load. Check your connection and try again.</p>
    <button className="button button-secondary" type="button" onClick={() => {
      setState({ status: "loading" });
      setAttempt((previous) => previous + 1);
    }}>Try again</button>
  </div>;
  return <DraftWorkspace account={state.account} onAccountChange={updateAccount} initialDraft={state.draft} locations={state.locations} onboarding={state.onboarding} plans={plans} />;
}

const reviewLabels = { draft: "Draft", pending: "In review", approved: "Approved", rejected: "Needs changes", restricted: "Restricted" };
const publicationReasons: Record<string, string> = {
  name: "Display name needed",
  location: "Location needs attention",
  market: "Awaiting market opening",
  email: "Email confirmation needed",
  adult_policy: "Adult policy acceptance needed",
  consent: "Publication consent needed",
};
function subscribeClock(notify: () => void) {
  const timer = window.setInterval(notify, 1000);
  window.addEventListener("focus", notify);
  return () => { window.clearInterval(timer); window.removeEventListener("focus", notify); };
}
const readClock = () => Math.floor(Date.now() / 1000) * 1000;
const serverClock = () => 0;
const idleClock = () => () => {};

const dayMs = 24 * 60 * 60 * 1000;
const renewalWindow = 3 * dayMs;

function countdownUnits(seconds: number) {
  return [
    ["Days", Math.floor(seconds / 86_400)],
    ["Hours", Math.floor(seconds / 3600) % 24],
    ["Minutes", Math.floor(seconds / 60) % 60],
    ["Seconds", seconds % 60],
  ] as const;
}

function MembershipCountdown({ remaining, termDays }: { remaining: number; termDays: number }) {
  const seconds = Math.max(0, Math.ceil(remaining / 1000));
  const [tick, setTick] = useState<{ seconds: number; previous: number | null }>({ seconds, previous: null });
  if (tick.seconds !== seconds) {
    setTick({ seconds, previous: tick.seconds === seconds + 1 ? tick.seconds : null });
  }
  const fadeWindow = (Math.max(termDays, 4) - 3) * dayMs;
  const progress = Math.max(0, Math.min(1, 1 - (remaining - renewalWindow) / fadeWindow));
  const tone = progress < 0.5 ? "green" : "amber";
  const mix = Math.round((progress < 0.5 ? progress : progress - 0.5) * 2000) / 10;
  const previousUnits = tick.previous === null ? null : countdownUnits(tick.previous);
  return <dl className="workspace-countdown" role="timer" aria-label="Membership time remaining"
    data-tone={remaining <= renewalWindow ? "red" : tone} style={{ "--countdown-mix": `${mix}%` } as CSSProperties}>
    {countdownUnits(seconds).map(([label, value], index) => {
      const previous = previousUnits?.[index][1];
      const rolling = previous !== undefined && previous !== value;
      return <div key={label}>
        <dt>{label}</dt>
        <dd>
          <span className="countdown-number" key={value} data-rolling={rolling}>
            <span className="countdown-current">{String(value).padStart(2, "0")}</span>
            {rolling && <span className="countdown-previous" aria-hidden="true">{String(previous).padStart(2, "0")}</span>}
          </span>
        </dd>
      </div>;
    })}
  </dl>;
}
const dashboardSections = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "listings", label: "Listings", icon: FileText },
  { id: "membership", label: "Membership", icon: CreditCard },
  { id: "billing", label: "Billing", icon: ReceiptText },
  { id: "settings", label: "Settings", icon: Settings },
] as const;
type DashboardSection = (typeof dashboardSections)[number]["id"] | "notifications";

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

function DraftWorkspace({ account, onAccountChange, initialDraft, locations, onboarding: initialOnboarding, plans }: {
  account: Account; onAccountChange: (account: Account | null) => void; initialDraft: Draft | null; locations: Locations | null; onboarding: OnboardingSetup | null; plans: MembershipPlan[];
}) {
  const [draft, updateDraft] = useState(initialDraft);
  const [onboarding, setOnboarding] = useState(initialOnboarding);
  const [pending, setPending] = useState(false);
  const visibilityDialog = useRef<HTMLDialogElement>(null);
  const [pausing, setPausing] = useState(false);
  const [visibilityError, setVisibilityError] = useState("");
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean } | null>(null);
  const [unsavedChanges, setUnsavedChanges] = useState(false);
  const [formRevision, setFormRevision] = useState(0);
  const membershipRevision = useRef(0);
  function setDraft(saved: Draft | null) {
    membershipRevision.current += 1;
    updateDraft(saved);
  }
  const requestedView = useSearchParams().get("view");
  const section = requestedView === "notifications" ? { id: "notifications" } as const
    : dashboardSections.find(({ id }) => id === requestedView) ?? dashboardSections[0];
  const overview = section.id === "overview";
  const heading = useRef<HTMLHeadingElement>(null);
  const lastSection = useRef(section.id);
  useEffect(() => {
    if (lastSection.current === section.id) return;
    lastSection.current = section.id;
    const target = section.id === "overview" ? heading.current : document.querySelector<HTMLElement>("[data-page-title]");
    target?.focus();
  }, [section.id]);
  const canSubmit = Boolean(!unsavedChanges && account.email_verified_at && draft?.display_name && draft.city);
  const agency = onboarding?.kind === "organisation";
  const hasListing = !account.profile_in_trash && Boolean(agency || draft || (onboarding && onboarding.step !== 0));
  const cityId = agency ? onboarding?.agency_city : draft?.city;
  const listingCity = locations?.cities.find(({ id }) => id === cityId);
  const listingArea = locations?.areas.find(({ id, city }) => id === (agency ? onboarding?.agency_area : draft?.area) && city === cityId);
  const market = (cityId ? listingCity?.country ?? onboarding?.country : null) ?? null;
  const marketName = locations?.countries.find(({ code }) => code === market)?.name;
  const place = [listingArea?.name, listingArea?.parent_name, listingCity?.name, marketName].filter(Boolean).join(", ");
  const savedSelection = onboarding?.selected_plan ?? null;
  const listingName = (agency ? onboarding?.agency_name : draft?.display_name)?.trim() || (agency ? "Untitled agency" : "Untitled profile");
  const paymentAllowed = agency || draft?.moderation_status !== "restricted";
  const paidEnd = !agency ? draft?.membership_ends_at : null;
  const overrideEnd = !agency && draft?.publication_payment_override ? draft.publication_override_ends_at : null;
  const runClock = Boolean((draft?.active_membership && paidEnd) || overrideEnd);
  const now = useSyncExternalStore(runClock ? subscribeClock : idleClock, runClock ? readClock : serverClock, serverClock);
  const membershipActive = Boolean(!agency && draft?.active_membership && (!paidEnd || now < Date.parse(paidEnd)));
  const paidPlan = membershipActive ? draft?.paid_plan : null;
  const selection = paidPlan?.slug ? { country: paidPlan.country, days: paidPlan.days, plan: paidPlan.slug } : savedSelection;
  const offer = selection && selection.country === market ? findMembershipOffer(plans, selection) : null;
  const plan = offer?.plan.audience === (agency ? "organisation" : "individual") ? offer : null;
  const ownerAuthorized = Boolean(!agency && draft?.publication_payment_override && (!overrideEnd || now < Date.parse(overrideEnd)));
  const hasPublicationAccess = membershipActive || ownerAuthorized;
  const deadline = membershipActive ? paidEnd : overrideEnd ?? paidEnd;
  const endsAt = deadline ? Date.parse(deadline) : 0;
  const expiredPublication = Boolean(endsAt && !hasPublicationAccess);
  const showCountdown = hasPublicationAccess && Boolean(membershipActive ? paidEnd : overrideEnd);
  const renewalDue = showCountdown && now > 0 && endsAt - now <= renewalWindow;
  const publicationProfile = !agency ? draft?.id : undefined;
  useEffect(() => {
    const controller = new AbortController();
    let checking = false;
    async function refreshPublication() {
      if (checking || document.hidden) return;
      checking = true;
      const revision = membershipRevision.current;
      try {
        const options = { signal: controller.signal };
        const [session, profile] = await Promise.allSettled([
          request<Session>("auth/session/", options),
          publicationProfile || account.profile_in_trash ? request<Draft | null>("profile/me/", options) : Promise.resolve(null),
        ]);
        if (controller.signal.aborted) return;
        if (session.status === "fulfilled") {
          onAccountChange(session.value.account);
          if (session.value.account?.email !== account.email) return;
        }
        if (profile.status !== "fulfilled" || revision !== membershipRevision.current) return;
        const current = profile.value;
        if (account.profile_in_trash && session.status === "fulfilled" && !session.value.account?.profile_in_trash) {
          if (current) updateDraft(current);
          else setOnboarding((setup) => setup?.kind === "individual" ? { ...setup, step: 0, selected_plan: null } : setup);
          return;
        }
        if (!publicationProfile) return;
        if (!current) {
          updateDraft((saved) => saved?.id === publicationProfile ? null : saved);
          if (session.status === "fulfilled" && !session.value.account?.profile_in_trash) {
            setOnboarding((setup) => setup?.kind === "individual" ? { ...setup, step: 0, selected_plan: null } : setup);
          }
          return;
        }
        if (current.id !== publicationProfile) return;
        updateDraft((saved) => saved?.id === publicationProfile ? {
          ...saved,
          main_photo_status: current.main_photo_status,
          photos_pending_review: current.photos_pending_review,
          moderation_status: current.moderation_status,
          published: current.published,
          publication_ready: current.publication_ready,
          publication_blockers: current.publication_blockers,
          active_membership: current.active_membership,
          membership_ends_at: current.membership_ends_at,
          paid_plan: current.paid_plan,
          membership_bonus: current.membership_bonus,
          publication_payment_override: current.publication_payment_override,
          publication_override_ends_at: current.publication_override_ends_at,
          card_photo_id: current.card_photo_id,
          directory_tier: current.directory_tier,
          paused: current.paused,
          age: current.age,
          age_verified_at: current.age_verified_at,
          identity_verified_at: current.identity_verified_at,
          video_uploads_enabled: current.video_uploads_enabled,
        } : saved);
      } catch {
        // A later check can recover from a temporary connection failure.
      } finally {
        checking = false;
      }
    }
    const timer = window.setInterval(refreshPublication, 15_000);
    window.addEventListener("focus", refreshPublication);
    document.addEventListener("visibilitychange", refreshPublication);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      window.removeEventListener("focus", refreshPublication);
      document.removeEventListener("visibilitychange", refreshPublication);
    };
  }, [publicationProfile, onAccountChange, account.email, account.profile_in_trash]);
  const agencyListing = agency ? onboarding?.agency_listing : null;
  const agencyStatus = { live: "Live", consent_needed: "Publication consent needed", approved: "Approved · private", pending: "Awaiting review" };
  const live = agency ? agencyListing?.status === "live" : Boolean(draft?.published && hasPublicationAccess);
  let listingStatus = agencyListing ? agencyStatus[agencyListing.status] : agency || !draft ? "Draft" : reviewLabels[draft.moderation_status];
  const listingHref = live ? agencyListing ? `/agencies/${agencyListing.id}` : draft ? publicProfileHref(draft) : undefined : undefined;
  if (draft && !agency && draft.moderation_status === "approved") {
    const blocker = draft.publication_blockers?.find((reason) => publicationReasons[reason]);
    if (live) listingStatus = "Live";
    else if (expiredPublication) listingStatus = "Unpublished";
    else if (blocker) listingStatus = publicationReasons[blocker];
    else if (!hasPublicationAccess) listingStatus = "Awaiting payment";
    else if (draft.main_photo_status === "pending") listingStatus = "Awaiting photo review";
    else if (draft.main_photo_status === "rejected") listingStatus = "Main photo needs changes";
    else if (draft.paused) listingStatus = "Paused";
    else listingStatus = "Approved · private";
  }
  const membershipStatus = membershipActive ? "Active" : ownerAuthorized ? "Owner authorized" : expiredPublication ? "Expired" : plan ? "Plan selected" : "Inactive";
  const bonus = membershipActive ? draft?.membership_bonus : null;
  const bonusAction = bonus && !bonus.claimed && <button type="button" className="button button-secondary" disabled={pending}
    onClick={() => void act(async () => {
      const updated = await write<Draft>("profile/me/membership-bonus/", { receipt_id: bonus.receipt_id });
      setDraft(updated);
      return `${bonus.days} free days added to your membership.`;
    })}>Activate {bonus.days} free days</button>;
  const previewTier = plan?.plan.slug === "vip" || plan?.plan.slug === "vvip" ? plan.plan.slug : undefined;
  const listingTier = membershipActive ? draft?.directory_tier : previewTier;
  const checkoutHref = plan && selection ? membershipHref("/checkout", selection) : "/onboarding";
  const publishRequiresRenewal = expiredPublication && draft?.moderation_status === "approved";
  const paymentLabel = publishRequiresRenewal ? "Publish listing" : renewalDue ? "Renew membership" : plan ? "Pay now" : "Choose a plan";
  const showPaymentAction = paymentAllowed && (!hasPublicationAccess || renewalDue);
  const planName = paidPlan?.name ?? (plan ? plan.plan.name : selection ? "Saved plan unavailable" : "No plan selected");
  const planDays = paidPlan?.days ?? plan?.rate.duration_days;
  const planDetail = planDays ? `${planDays} days` : selection ? "Choose a currently available plan." : "Continue setup to choose your plan.";
  const planPrice = paidPlan ? (paidPlan.amount === null ? null : membershipAmount({ amount: paidPlan.amount, currency: paidPlan.currency }))
    : plan ? membershipAmount(plan.rate) : null;
  const accountVerified = Boolean(!agency && account.email_verified_at && draft?.age_verified_at && draft.identity_verified_at);

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const firstName = draft?.display_name.trim().split(/\s+/)[0];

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

  async function saveVisibility() {
    setPending(true);
    setFeedback(null);
    setVisibilityError("");
    try {
      const saved = await write<Draft>("profile/me/", { paused: pausing }, "PUT");
      setDraft(saved);
      setFormRevision((revision) => revision + 1);
      visibilityDialog.current?.close();
      setFeedback({ message: saved.published ? "Your listing is live again." : saved.paused ? "Your listing is paused." : "Visibility saved. Your listing will appear when it’s eligible." });
    } catch (error) {
      setVisibilityError(errorMessage(error));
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
          window.location.replace("/auth/login");
          return "Signed out.";
        })}><LogOut size={18} aria-hidden /> <span>Sign out</span></button>
      </aside>
      <div className="workspace">
      {overview && <header className="workspace-header" data-greeting>
        <h1 ref={heading} tabIndex={-1}>{firstName ? `${greeting}, ${firstName}` : greeting}</h1>
      </header>}
      {feedback && <p className={`notice ${feedback.error ? "field-error" : "success-text"}`} role={feedback.error ? "alert" : "status"}>{feedback.message}</p>}
      {overview && <div className="workspace-summary">
        <div className="workspace-listing-summary">
          <DashboardLink section="listings">
            <FileText size={19} aria-hidden />
            <div><span>Listing status</span><strong data-live={live && hasListing}>{account.profile_in_trash ? "In Trash" : hasListing ? listingStatus : "No listing"}</strong></div>
            <ArrowRight size={16} aria-hidden />
          </DashboardLink>
        </div>
        <DashboardLink section="membership"><CreditCard size={19} aria-hidden /><div><span>Membership</span><strong>{membershipStatus}</strong></div><ArrowRight size={16} aria-hidden /></DashboardLink>
        <DashboardLink section="settings"><ShieldCheck size={19} aria-hidden /><div><span>Account checks</span><strong>{!account.email_verified_at ? "Verify email" : !agency && draft?.age_verified_at && draft.identity_verified_at ? "Verified" : "Email confirmed"}</strong></div><ArrowRight size={16} aria-hidden /></DashboardLink>
      </div>}
      <div className="workspace-grid" data-view={section.id}>
        <div className="workspace-listings" hidden={!overview && section.id !== "listings"}>
          <h2 className="workspace-section-title" tabIndex={-1} data-page-title={section.id === "listings" ? "" : undefined}>Your listing</h2>
          {hasListing ? (
            <section className="panel listing-card" aria-label={agency ? "Agency listing" : "Individual listing"}>
              <header className="listing-card-header">
                <p>{agency ? "Agency listing" : live ? "Public listing" : "Listing preview"}</p>
                <span className="listing-card-status" data-live={listingStatus === "Live"}>{listingStatus}</span>
              </header>
              <div className="listing-card-body">
              <ListingPreviewCard name={listingName} place={place} tier={listingTier} age={agency ? null : draft?.age} verified={accountVerified}
                phone={agency ? onboarding?.agency_contact_phone : draft?.contact_phone}
                photo={!agency && draft?.card_photo_id ? `/api/v1/profile/me/photos/${draft.card_photo_id}/` : undefined}
                href={listingHref} />
              <div className="listing-card-management">
              <div className="listing-card-plan">
                <CreditCard size={19} aria-hidden />
                <div>
                  <strong>{planName}</strong>
                  <p>{planDetail}</p>
                </div>
                {planPrice && <strong className="listing-card-price">{planPrice}</strong>}
              </div>
              {showCountdown && endsAt > 0 && <div className="listing-card-countdown">
                <strong><Clock3 size={17} aria-hidden />{live ? "Time left live" : "Membership time left"}</strong>
                {now > 0 && <MembershipCountdown remaining={endsAt - now} termDays={planDays ?? 7} />}
                <p>Ends <time dateTime={deadline ?? undefined}>{new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(endsAt)}</time></p>
                {bonus && (bonus.claimed ? <p>{bonus.days} free days added</p> : bonusAction)}
              </div>}
              {publishRequiresRenewal && <p className="listing-visibility-note">Your membership expired. Renew to publish your listing again.</p>}
              {hasPublicationAccess && draft?.photos_pending_review && draft.moderation_status !== "restricted" && <p className="listing-visibility-note">{draft.main_photo_status === "pending" ? (membershipActive ? "Membership is active. Your main photo is awaiting review." : "Your main photo is awaiting review.") : "Some photos are awaiting review."}</p>}
              {showCountdown && !live && !draft?.photos_pending_review && <p className="listing-visibility-note">{draft?.publication_ready && draft.paused ? "Your listing is hidden. The countdown still runs." : "Your term is active. Check your listing status for the remaining publication steps."}</p>}
              {ownerAuthorized && !membershipActive && !overrideEnd && <p className="listing-visibility-note">The owner authorized publication. No end date is recorded.</p>}
              <footer className="listing-card-actions">
                <Link className="button listing-action-edit" href={onboarding?.step === 5 ? "/onboarding?edit=listing" : "/onboarding"}><Pencil size={16} aria-hidden /> <span>Edit listing</span></Link>
                {agency && <Link className="button listing-action-agency" href="/dashboard/agency"><Building2 size={16} aria-hidden /> <span>Agency workspace</span></Link>}
                {showPaymentAction && (publishRequiresRenewal || renewalDue) && !plan ? (
                  <DashboardLink section="membership" className="button button-primary">
                    <CreditCard size={16} aria-hidden /> <span>{paymentLabel}</span>
                  </DashboardLink>
                ) : showPaymentAction && (
                  <Link className="button button-primary" href={checkoutHref}>
                    <CreditCard size={16} aria-hidden /> <span>{paymentLabel}</span>
                  </Link>
                )}
                {hasPublicationAccess && draft?.publication_ready && (live || draft.paused) && <button type="button" aria-haspopup="dialog" className={`button ${live ? "listing-action-unpublish" : "listing-action-publish"}`} disabled={pending} onClick={() => {
                  setPausing(live);
                  setVisibilityError("");
                  visibilityDialog.current?.showModal();
                }}>{live ? <EyeOff size={16} aria-hidden /> : <Eye size={16} aria-hidden />} <span>{live ? "Pause listing" : "Resume listing"}</span></button>}
              </footer>
              <dialog className="agency-dialog listing-visibility-dialog" ref={visibilityDialog}
                aria-labelledby="listing-visibility-title" aria-describedby="listing-visibility-copy"
                onCancel={(event) => { if (pending) event.preventDefault(); }}>
                <form onSubmit={(event) => { event.preventDefault(); if (!pending) void saveVisibility(); }}>
                  <h2 id="listing-visibility-title">{pausing ? "Pause your listing?" : "Resume your listing?"}</h2>
                  <p id="listing-visibility-copy">{pausing
                    ? "Your listing and its media will be hidden from the directory right away. Your term keeps counting down, and you can resume any time before it ends."
                    : "Your listing and approved media will be visible again for the time left on your current term."}</p>
                  {visibilityError && <p className="field-error" role="alert">{visibilityError}</p>}
                  <div className="listing-visibility-actions">
                    <button type="button" className="button button-secondary" autoFocus disabled={pending} onClick={() => visibilityDialog.current?.close()}>Cancel</button>
                    <button className={`button ${pausing ? "listing-action-unpublish" : "listing-action-publish"}`} disabled={pending}>
                      {pending ? "Saving…" : pausing ? "Pause listing" : "Resume listing"}
                    </button>
                  </div>
                </form>
              </dialog>
              {(!agency && draft || listingHref) && <div className="listing-card-links">
                {!agency && draft && <Link className="text-link" href="/onboarding?edit=media"><Images size={16} aria-hidden /> Manage media</Link>}
                {listingHref && <Link className="text-link" href={listingHref}>View public listing <ArrowUpRight size={16} aria-hidden /></Link>}
              </div>}
              </div>
              </div>
            </section>
          ) : (
            <section className="panel workspace-empty">
              <span className="listing-card-icon"><FileText size={24} aria-hidden /></span>
              {account.profile_in_trash ? <>
                <h3>Your listing is in Trash</h3>
                <p>Contact support within 30 days of deletion to request a restore.</p>
                <Link className="text-link" href="/contact">Contact support <ArrowRight size={16} aria-hidden /></Link>
              </> : <>
                <h3>Create your first listing</h3>
                <p>Start with a private draft and publish when it’s eligible.</p>
                <Link className="button button-primary" href="/onboarding">Create listing <ArrowRight size={16} aria-hidden /></Link>
              </>}
            </section>
          )}
          {section.id === "listings" && draft && <VideoDashboard uploadsEnabled={draft.video_uploads_enabled} canUpload={Boolean(account.email_verified_at && draft.age_verified_at && draft.identity_verified_at)} />}
          {overview && (!agency || draft) && <DashboardLink section="settings" className="text-link">Profile settings <ArrowRight size={15} aria-hidden /></DashboardLink>}
        </div>
        {section.id === "membership" && <>
          <DashboardMembership plans={plans} market={market} selection={selection} hasCurrentTerm={hasPublicationAccess} renewalDue={renewalDue} paymentAllowed={paymentAllowed} agency={agency} locations={locations} onUpgraded={setOnboarding} />
          <DashboardLink section="billing" className="button button-secondary workspace-billing-link"><ReceiptText size={16} aria-hidden /> View billing and receipts</DashboardLink>
        </>}
        {section.id === "billing" && <DashboardBilling accountEmail={account.email} membershipLink={
          <DashboardLink section="membership" className="text-link billing-membership-link">Membership options <ArrowUpRight size={15} aria-hidden /></DashboardLink>
        } />}
        {section.id === "notifications" && <DashboardInboxPage />}
        {section.id === "settings" && <DashboardSettings account={account} onAccountChange={onAccountChange} draft={draft} setDraft={setDraft} locations={locations} onboarding={onboarding} setOnboarding={setOnboarding} agency={agency} pending={pending} act={act} setUnsavedChanges={setUnsavedChanges} formRevision={formRevision} setFormRevision={setFormRevision} />}
        <aside className="panel stack workspace-status" hidden={!overview}>
          <h2><ShieldCheck size={20} aria-hidden /> Verification</h2>
          <dl className="status-list">
            <div><dt>Email</dt><dd>{account.email_verified_at ? "Confirmed" : "Confirmation required"}</dd></div>
            {agency ? <div><dt>Publication consent</dt><dd>{onboarding?.agency_consent ? "Confirmed" : "Not confirmed"}</dd></div> : <>
            <div><dt>Adult age</dt><dd>{draft?.age_verified_at ? "Verified" : "Pending verification"}</dd></div>
            <div><dt>Identity</dt><dd>{draft?.identity_verified_at ? "Verified" : "Pending verification"}</dd></div>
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
