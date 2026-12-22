"use client";

import Link from "next/link";
import { ChevronRight, CircleCheck, KeyRound, LogOut, Mail, MapPin, ShieldCheck, Trash2, UserRound, UserRoundMinus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { type Account, type Draft, type Locations, type OnboardingSetup, genders, errorMessage, write } from "@/lib/api";
import { rememberMethod } from "@/lib/access-method";
import { resolvePublicProfileLink } from "@/lib/profile-links";

export function DashboardSettings({ signOut, unsavedChanges, account, onAccountChange, draft, setDraft, locations, onboarding, setOnboarding, agency, pending, act, setUnsavedChanges, formRevision, setFormRevision }: {
  account: Account;
  signOut: () => void;
  unsavedChanges: boolean;
  onAccountChange: (account: Account) => void;
  draft: Draft | null;
  setDraft: (draft: Draft | null) => void;
  locations: Locations | null;
  onboarding: OnboardingSetup | null;
  setOnboarding: (setup: OnboardingSetup | null) => void;
  agency: boolean;
  pending: boolean;
  act: (action: () => Promise<string>) => Promise<void>;
  setUnsavedChanges: (value: boolean) => void;
  formRevision: number;
  setFormRevision: (update: (revision: number) => number) => void;
}) {
  const savedArea = locations?.areas.find((area) => area.id === draft?.area);
  const [selectedCity, setSelectedCity] = useState(draft?.city ?? "");
  const [selectedNeighbourhood, setSelectedNeighbourhood] = useState(savedArea?.parent ?? savedArea?.id ?? "");
  const [selectedLocalArea, setSelectedLocalArea] = useState(savedArea?.parent ? savedArea.id : "");
  const areas = locations?.areas.filter((area) => area.city === selectedCity && !area.parent) ?? [];
  const localAreas = locations?.areas.filter((area) => area.city === selectedCity && area.parent === selectedNeighbourhood) ?? [];
  const profileCities = locations?.cities.filter((city) => !onboarding?.country || city.country === onboarding.country) ?? [];
  const agencyCities = locations?.cities.filter((city) => !onboarding?.country || city.country === onboarding.country) ?? [];
  const [agencyCity, setAgencyCity] = useState(onboarding?.agency_city ?? "");
  const agencyAreas = locations?.areas.filter((area) => area.city === agencyCity) ?? [];
  const [phoneChanged, setPhoneChanged] = useState(false);
  const [sharing, setSharing] = useState(Boolean(draft?.share_contact));
  const [showViber, setShowViber] = useState(Boolean(draft?.share_viber));
  const deletionDialog = useRef<HTMLDialogElement>(null);
  const [deletion, setDeletion] = useState<"profile" | "account">("profile");
  const [confirmationEmail, setConfirmationEmail] = useState("");
  const [deletionPending, setDeletionPending] = useState(false);
  const [deletionError, setDeletionError] = useState("");
  const [tab, setTab] = useState<"profile" | "account" | "report">("profile");
  const tabs = [
    ["profile", "Profile"],
    ["account", "Manage account"],
    ["report", "Report abuse"],
  ] as const;
  useEffect(() => () => setUnsavedChanges(false), [setUnsavedChanges]);

  function confirmDeletion(kind: "profile" | "account") {
    setDeletion(kind);
    setConfirmationEmail("");
    setDeletionError("");
    deletionDialog.current?.showModal();
  }

  async function moveToTrash() {
    if (deletionPending) return;
    setDeletionPending(true);
    setDeletionError("");
    try {
      if (deletion === "account") {
        await write("auth/delete-account/", { email: confirmationEmail.trim() }, "POST", account.email);
        rememberMethod(null);
        window.location.replace("/auth/login");
        return;
      }
      await write("profile/me/", {}, "DELETE", account.email);
      deletionDialog.current?.close();
      setDraft(null);
      onAccountChange({ ...account, profile_in_trash: true });
      setUnsavedChanges(false);
      setTab("profile");
    } catch (error) {
      setDeletionError(errorMessage(error));
    } finally {
      setDeletionPending(false);
    }
  }

  function resetProfile() {
    setAgencyCity(onboarding?.agency_city ?? "");
    setSelectedCity(draft?.city ?? "");
    setSelectedNeighbourhood(savedArea?.parent ?? savedArea?.id ?? "");
    setSelectedLocalArea(savedArea?.parent ? savedArea.id : "");
    setPhoneChanged(false);
    setSharing(Boolean(draft?.share_contact));
    setShowViber(Boolean(draft?.share_viber));
    setFormRevision((revision) => revision + 1);
    setUnsavedChanges(false);
  }

  const saveActions = <div className="settings-save">
    {unsavedChanges && <button type="button" className="button button-secondary" onClick={resetProfile}>Discard edits</button>}
    <button type="submit" className="button button-primary">{pending ? "Saving…" : "Save profile"}</button>
  </div>;

  return (
    <div className="workspace-settings">
      <div className="settings-tabs" role="tablist" aria-label="Settings" onKeyDown={(event) => {
        const index = tabs.findIndex(([id]) => id === tab);
        const next = {
          ArrowRight: (index + 1) % tabs.length,
          ArrowLeft: (index + tabs.length - 1) % tabs.length,
          Home: 0,
          End: tabs.length - 1,
        }[event.key];
        if (next === undefined) return;
        event.preventDefault();
        const [id] = tabs[next];
        setTab(id);
        event.currentTarget.querySelector<HTMLButtonElement>(`#settings-${id}`)?.focus();
      }}>
        {tabs.map(([id, label]) => (
          <button key={id} type="button" role="tab" id={`settings-${id}`} aria-selected={tab === id} aria-controls={`settings-panel-${id}`} tabIndex={tab === id ? 0 : -1} onClick={() => setTab(id)} aria-label={label}>
            <span className="settings-wide-label">{label}</span>
            <span className="settings-short-label">{id === "account" ? "Account" : id === "report" ? "Report" : "Profile"}</span>
          </button>
        ))}
      </div>
      <section hidden={tab !== "profile"} className="panel stack" role="tabpanel" id="settings-panel-profile" aria-labelledby="settings-profile">
        <h2 className="workspace-section-title" tabIndex={-1} data-page-title=""><UserRound size={19} aria-hidden />{agency ? "Agency profile" : "Profile"}</h2>
        {!locations && (agency || draft) && <p role="alert">Locations couldn’t load. Saved locations will be kept. <button type="button" className="text-link" disabled={pending || unsavedChanges} onClick={() => window.location.reload()}>Retry</button></p>}
        {agency ? (
          <form key={formRevision} className="stack" onChange={() => setUnsavedChanges(true)} onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            void act(async () => {
              const saved = await write<OnboardingSetup>("auth/onboarding/", {
                agency_name: data.get("agency_name"),
                agency_description: data.get("agency_description"),
                agency_website: data.get("agency_website") || "",
                agency_contact_phone: data.get("agency_contact_phone") || "",
                ...(locations && agencyCity !== (onboarding?.agency_city ?? "") ? { agency_city: agencyCity || null } : {}),
                ...(locations && (data.has("agency_area") || agencyCity !== (onboarding?.agency_city ?? ""))
                  ? { agency_area: data.get("agency_area") || null } : {}),
                agency_consent: data.has("agency_consent"),
              }, "PUT", account.email);
              setOnboarding(saved);
              setUnsavedChanges(false);
              setFormRevision((value) => value + 1);
              setAgencyCity(saved.agency_city ?? "");
              return "Agency profile saved.";
            });
          }}>
            <fieldset className="stack" disabled={pending}>
              <label>Agency name<input name="agency_name" maxLength={120} required defaultValue={onboarding?.agency_name} /></label>
              <label>Description<textarea name="agency_description" rows={4} maxLength={500} defaultValue={onboarding?.agency_description} /></label>
              <label>Website<input name="agency_website" type="url" placeholder="https://" defaultValue={onboarding?.agency_website} /></label>
              <label>WhatsApp<input name="agency_contact_phone" type="tel" autoComplete="tel" defaultValue={onboarding?.agency_contact_phone} /></label>
              <h3 className="settings-group"><MapPin size={18} aria-hidden />Location</h3>
              <label>City<select name="agency_city" value={agencyCity} onChange={(event) => setAgencyCity(event.target.value)} disabled={!locations}>
                <option value="">Choose a city</option>
                {agencyCities.map((city) => <option key={city.id} value={city.id}>{city.name}</option>)}
              </select></label>
              {agencyAreas.length > 0 && <label>Area<select key={agencyCity} name="agency_area" defaultValue={agencyCity === onboarding?.agency_city ? onboarding.agency_area ?? "" : ""}>
                <option value="">Optional</option>
                {onboarding?.agency_area && agencyCity === onboarding.agency_city && !agencyAreas.some(({ id }) => id === onboarding.agency_area) &&
                  <option value={onboarding.agency_area}>Previously selected area</option>}
                {agencyAreas.map((area) => <option key={area.id} value={area.id}>{area.name}</option>)}
              </select></label>}
              <label className="checkbox-label"><input type="checkbox" name="agency_consent" defaultChecked={onboarding?.agency_consent} /><span>I agree to publish the agency listing once it is eligible.</span></label>
              {saveActions}
            </fieldset>
          </form>
        ) : draft ? (
          <form key={formRevision} className="stack" onChange={() => setUnsavedChanges(true)} onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            void act(async () => {
              const city = data.get("city");
              const area = selectedLocalArea || selectedNeighbourhood;
              const phone = String(data.get("contact_phone") ?? "").trim();
              const areaChanged = Boolean(locations && (areas.length || selectedCity !== draft.city) && area !== (draft.area ?? ""));
              const saved = await write<Draft>("profile/me/", {
                display_name: data.get("display_name"),
                introduction: data.get("introduction"),
                gender: data.get("gender"),
                ...(data.has("show_age") !== Boolean(draft.show_age) ? { show_age: data.has("show_age") } : {}),
                ...(!phoneChanged && sharing !== Boolean(draft.share_contact) ? { share_contact: sharing } : {}),
                ...(!phoneChanged && showViber !== Boolean(draft.share_viber) ? { share_viber: showViber } : {}),
                ...(phone !== (draft.contact_phone ?? "") ? {
                  contact_phone: phone,
                  ...(!city && onboarding?.country ? { phone_country: onboarding.country } : {}),
                } : {}),
                ...(city !== null && city !== (draft.city ?? "") ? { city: city || null } : {}),
                ...(areaChanged ? { area: area || null } : {}),
              }, "PUT", account.email);
              const savedArea = locations?.areas.find((item) => item.id === saved.area);
              if (city !== null && city !== (draft.city ?? "")) {
                const nextMarket = locations?.cities.find(({ id }) => id === saved.city)?.country;
                setOnboarding(onboarding?.kind === "individual" && onboarding.selected_plan?.country !== nextMarket ? { ...onboarding, selected_plan: null } : onboarding);
              }
              setDraft(saved);
              setSharing(Boolean(saved.share_contact));
              setShowViber(Boolean(saved.share_viber));
              setPhoneChanged(false);
              setSelectedCity(saved.city ?? "");
              setSelectedNeighbourhood(savedArea?.parent ?? savedArea?.id ?? "");
              setSelectedLocalArea(savedArea?.parent ? savedArea.id : "");
              setUnsavedChanges(false);
              setFormRevision((revision) => revision + 1);
              return "Profile saved.";
            });
          }}>
            <fieldset className="stack" disabled={pending}>
              {draft.moderation_status === "approved" && <p className="settings-hint">{draft.edit_status === "pending" ? "Edits awaiting review. " : ""}Your approved details stay in use while edits are reviewed. Pausing and turning off sharing take effect immediately.</p>}
              {draft.moderation_status === "pending" && <p className="settings-hint">Resubmit your listing after editing details under review.</p>}
              <label>Display name<input name="display_name" maxLength={60} defaultValue={draft.display_name} /></label>
              <label>Introduction<textarea name="introduction" rows={4} maxLength={500} defaultValue={draft.introduction} /></label>
              <label>Gender<select name="gender" defaultValue={draft.gender ?? ""}>
                <option value="">Prefer not to say</option>
                {Object.entries(genders).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select></label>
              <h3 className="settings-group"><MapPin size={18} aria-hidden />Location</h3>
              <label>City<select name="city" value={selectedCity} onChange={(event) => { setSelectedCity(event.target.value); setSelectedNeighbourhood(""); setSelectedLocalArea(""); }} disabled={!locations}>
                <option value="">Choose a city</option>
                {draft.city && !profileCities.some((city) => city.id === draft.city) && <option value={draft.city}>Previously selected city</option>}
                {profileCities.map((city) => <option value={city.id} key={city.id}>{city.name}</option>)}
              </select></label>
              {areas.length > 0 && <label>Neighbourhood<select name="area" value={selectedNeighbourhood} onChange={(event) => { setSelectedNeighbourhood(event.target.value); setSelectedLocalArea(""); }}>
                <option value="">Optional</option>
                {areas.map((area) => <option key={area.id} value={area.id}>{area.name}</option>)}
              </select></label>}
              {localAreas.length > 0 && <label>Local area<select value={selectedLocalArea} onChange={(event) => setSelectedLocalArea(event.target.value)}>
                <option value="">Optional</option>
                {localAreas.map((area) => <option key={area.id} value={area.id}>{area.name}</option>)}
              </select></label>}
              <h3 className="settings-group"><ShieldCheck size={18} aria-hidden />Contact and privacy</h3>
              <label>WhatsApp<input name="contact_phone" type="tel" autoComplete="tel" defaultValue={draft.contact_phone}
                onChange={(event) => {
                  const changed = event.target.value.trim() !== (draft.contact_phone ?? "");
                  setPhoneChanged(changed);
                  if (changed) { setSharing(false); setShowViber(false); }
                  else { setSharing(Boolean(draft.share_contact)); setShowViber(Boolean(draft.share_viber)); }
                }} /></label>
              {phoneChanged && <p className="settings-hint">Save your new number before choosing whether to share it.</p>}
              <label className="settings-switch"><span>Show my age on the listing</span><input type="checkbox" name="show_age" defaultChecked={draft.show_age} /></label>
              {(draft.contact_phone || phoneChanged) && <label className="settings-switch"><span>Show calls and WhatsApp</span>
                <input type="checkbox" checked={sharing} disabled={phoneChanged || (!sharing && !selectedCity)} onChange={(event) => {
                  setSharing(event.target.checked);
                  if (!event.target.checked) setShowViber(false);
                }} /></label>}
              {sharing && <label className="settings-switch"><span>Show Viber Business</span>
                <input type="checkbox" checked={showViber} onChange={(event) => setShowViber(event.target.checked)} /></label>}
              {saveActions}
            </fieldset>
          </form>
        ) : account.profile_in_trash ? <p>Your profile is in Trash. <Link className="text-link" href="/contact">Contact support</Link> to request a restore.</p>
          : <Link className="button button-primary" href="/onboarding">Create listing</Link>}
        {!agency && draft && !unsavedChanges && <div className="account-rows">
          <Link href="/onboarding?edit=details">About you and services<ChevronRight size={17} aria-hidden /></Link>
          <Link href="/onboarding?edit=media">Media and publication<ChevronRight size={17} aria-hidden /></Link>
        </div>}
      </section>
      {tab === "account" && <section className="settings-account-panel" role="tabpanel" id="settings-panel-account" aria-labelledby="settings-account">
        <div className="panel stack account-security">
          <h2 className="workspace-section-title">Manage account</h2>
          <div className="settings-identity">
            <span aria-hidden>{account.email.slice(0, 1).toUpperCase()}</span>
            <div><p>{account.email}</p><small data-confirmed={Boolean(account.email_verified_at)}>{account.email_verified_at ? <CircleCheck size={15} aria-hidden /> : <Mail size={15} aria-hidden />}{account.email_verified_at ? "Email confirmed" : "Confirmation required"}</small></div>
          </div>
          <div className="account-rows">
            {!account.email_verified_at && <button type="button" disabled={pending} onClick={() => void act(async () => {
              await write("auth/verify/resend/", {}, "POST", account.email);
              return "Verification link requested. Check your email.";
            })}><Mail size={19} aria-hidden />Resend confirmation</button>}
            <Link href="/auth/forgot-password"><KeyRound size={19} aria-hidden />Change password<ChevronRight size={17} aria-hidden /></Link>
          </div>
        </div>
        {(agency ? onboarding?.agency_consent : draft?.publication_consent) && <details className="panel account-recovery">
          <summary><ShieldCheck size={18} aria-hidden />Withdraw publication consent<ChevronRight size={17} aria-hidden /></summary>
          <p className="settings-hint">This immediately hides your {agency ? "agency and its roster" : "profile"} and media. Your membership clock continues. You can give consent again in your listing settings.</p>
          <button type="button" className="button button-secondary" disabled={pending || unsavedChanges}
            onClick={() => act(async () => {
              await write("safety/withdraw/", { scope: agency ? "agency" : "profile" }, "POST", account.email);
              window.location.reload();
              return "Publication consent withdrawn.";
            })}>Withdraw consent and hide listing</button>
        </details>}
        <details className="panel account-recovery">
          <summary><Trash2 size={18} aria-hidden />Deletion and recovery<ChevronRight size={17} aria-hidden /></summary>
          <p className="settings-hint">Items in Trash are hidden immediately. You have 30 days to request a restore.</p>
          <div className="account-rows">
            {!agency && draft && <button type="button" className="danger" aria-haspopup="dialog" disabled={pending || unsavedChanges} onClick={() => confirmDeletion("profile")}>
              <Trash2 size={19} aria-hidden />Delete profile<ChevronRight size={17} aria-hidden />
            </button>}
            <button type="button" className="danger" aria-haspopup="dialog" disabled={pending || unsavedChanges} onClick={() => confirmDeletion("account")}>
              <UserRoundMinus size={19} aria-hidden />Delete account<ChevronRight size={17} aria-hidden />
            </button>
          </div>
        </details>
        {unsavedChanges && <p className="settings-hint">Save or discard your profile edits before signing out or deleting anything.</p>}
        <button type="button" className="settings-signout" disabled={pending || unsavedChanges} onClick={signOut}><LogOut size={19} aria-hidden />Sign out</button>
        <dialog className="agency-dialog listing-visibility-dialog" ref={deletionDialog} aria-labelledby="settings-delete-title"
          onCancel={(event) => { if (deletionPending) event.preventDefault(); }}>
          <form onSubmit={(event) => {
            event.preventDefault();
            void moveToTrash();
          }}>
            <h2 id="settings-delete-title">Delete your {deletion}?</h2>
            <p>{deletion === "account" ? "Your listing and media will be hidden, and you’ll be signed out immediately." : "Your listing and media will be hidden immediately. You can still sign in and access billing."}</p>
            <p>Contact support within 30 days to request a restore. {deletion === "account"
              ? "Pending payments may delay deletion. We retain financial records separately and keep safety reports and decisions for investigation."
              : "After that, your profile and its media will be permanently deleted."}</p>
            {deletion === "account" && <label>Confirm your account email
              <input type="email" value={confirmationEmail} required onChange={(event) => setConfirmationEmail(event.target.value)} disabled={deletionPending} />
            </label>}
            {deletionError && <p className="field-error" role="alert">{deletionError}</p>}
            <div className="listing-visibility-actions">
              <button type="button" className="button button-secondary" autoFocus disabled={deletionPending} onClick={() => deletionDialog.current?.close()}>Cancel</button>
              <button className="button listing-action-unpublish" disabled={deletionPending || (deletion === "account" && confirmationEmail.trim().toLowerCase() !== account.email.toLowerCase())}>
                {deletionPending ? "Moving to Trash…" : "Move to Trash"}
              </button>
            </div>
          </form>
        </dialog>
      </section>}
      {tab === "report" && <ReportAbuse accountEmail={account.email} />}
    </div>
  );
}

function ReportAbuse({ accountEmail }: { accountEmail: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  return (
    <section className="panel stack" role="tabpanel" id="settings-panel-report" aria-labelledby="settings-report">
      <h2 className="workspace-section-title">Report abuse</h2>
      {sent ? <p className="success-text" role="status">Your report was received.</p> : (
        <form className="stack" onSubmit={async (event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          setBusy(true);
          setError("");
          try {
            const source = String(data.get("profile") ?? "").trim();
            const agency = source.match(/\/agencies\/([1-9]\d{0,17})\/?(?:[?#].*)?$/)?.[1];
            const endpoint = agency ? "massage-agencies/" + agency : "profiles/" + await resolvePublicProfileLink(source);
            await write(endpoint + "/report/", { reason: data.get("reason"), details: data.get("details") ?? "" }, "POST", accountEmail);
            setSent(true);
          } catch (failure) {
            setError(errorMessage(failure));
          } finally {
            setBusy(false);
          }
        }}>
          <p className="settings-hint">Use a profile or agency link. If the listing is gone, visit the <Link className="text-link" href="/safety">Safety centre</Link>.</p>
          <label>Public listing link<input name="profile" required placeholder="https://…/escorts/…" /></label>
          <label>Reason<select name="reason" required defaultValue="">
            <option value="" disabled>Choose a reason</option>
            <option value="withdraw">Withdraw my consent</option>
            <option value="removal">Request urgent removal</option>
            <option value="impersonation">Impersonation</option>
            <option value="consent">Consent violation</option>
            <option value="underage">Suspected underage profile</option>
            <option value="exploitation">Suspected exploitation</option>
            <option value="other">Other</option>
          </select></label>
          <label>Details<textarea name="details" maxLength={1000} rows={3} /></label>
          <button className="button button-primary" disabled={busy}>{busy ? "Sending…" : "Send report"}</button>
          {error && <p className="field-error" role="alert">{error}</p>}
        </form>
      )}
    </section>
  );
}
