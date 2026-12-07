"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { type Account, type Draft, type Locations, type OnboardingSetup, genders, errorMessage, write } from "@/lib/api";
import { resolvePublicProfileLink } from "@/lib/profile-links";

export function DashboardSettings({ account, onAccountChange, draft, setDraft, locations, onboarding, setOnboarding, agency, pending, act, setUnsavedChanges, formRevision, setFormRevision }: {
  account: Account;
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
  const agencyAreas = locations?.areas.filter((area) => area.city === agencyCity && !area.parent) ?? [];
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
        await write("auth/delete-account/", { email: confirmationEmail });
        window.location.replace("/auth/login");
        return;
      }
      await write("profile/me/", {}, "DELETE");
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
          <button key={id} type="button" role="tab" id={`settings-${id}`} aria-selected={tab === id} aria-controls={`settings-panel-${id}`} tabIndex={tab === id ? 0 : -1} onClick={() => setTab(id)}>{label}</button>
        ))}
      </div>
      <section hidden={tab !== "profile"} className="panel stack" role="tabpanel" id="settings-panel-profile" aria-labelledby="settings-profile">
        <h2 className="workspace-section-title" tabIndex={-1} data-page-title="">Profile</h2>
        {agency ? (
          <form key={onboarding?.agency_name} className="stack" onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            void act(async () => {
              const saved = await write<OnboardingSetup>("auth/onboarding/", {
                agency_name: data.get("agency_name"),
                agency_description: data.get("agency_description"),
                agency_website: data.get("agency_website") || "",
                agency_contact_phone: data.get("agency_contact_phone") || "",
                agency_city: data.get("agency_city") || null,
                agency_area: data.get("agency_area") || null,
                agency_consent: data.has("agency_consent"),
              });
              setOnboarding(saved);
              setAgencyCity(saved.agency_city ?? "");
              return "Agency profile saved.";
            });
          }}>
            <fieldset className="stack" disabled={pending}>
              <label>Agency name<input name="agency_name" maxLength={120} required defaultValue={onboarding?.agency_name} /></label>
              <label>Description<textarea name="agency_description" rows={4} maxLength={500} defaultValue={onboarding?.agency_description} /></label>
              <label>Website<input name="agency_website" type="url" placeholder="https://" defaultValue={onboarding?.agency_website} /></label>
              <label>WhatsApp<input name="agency_contact_phone" autoComplete="tel" defaultValue={onboarding?.agency_contact_phone} /></label>
              <label>City<select name="agency_city" value={agencyCity} onChange={(event) => setAgencyCity(event.target.value)} disabled={!locations}>
                <option value="">Choose a city</option>
                {agencyCities.map((city) => <option key={city.id} value={city.id}>{city.name}</option>)}
              </select></label>
              {agencyAreas.length > 0 && <label>Area<select name="agency_area" defaultValue={onboarding?.agency_area ?? ""}>
                <option value="">Optional</option>
                {agencyAreas.map((area) => <option key={area.id} value={area.id}>{area.name}</option>)}
              </select></label>}
              <label className="checkbox-label"><input type="checkbox" name="agency_consent" defaultChecked={onboarding?.agency_consent} /><span>I agree to publish the agency listing once it is eligible.</span></label>
              <button className="button button-primary">Save profile</button>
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
                show_age: data.has("show_age"),
                ...(phone !== (draft.contact_phone ?? "") ? {
                  contact_phone: phone,
                  ...(!city && onboarding?.country ? { phone_country: onboarding.country } : {}),
                } : {}),
                ...(city !== null && city !== (draft.city ?? "") ? { city: city || null } : {}),
                ...(areaChanged ? { area: area || null } : {}),
              }, "PUT");
              const savedArea = locations?.areas.find((item) => item.id === saved.area);
              if (city !== null && city !== (draft.city ?? "")) {
                const nextMarket = locations?.cities.find(({ id }) => id === saved.city)?.country;
                setOnboarding(onboarding?.kind === "individual" && onboarding.selected_plan?.country !== nextMarket ? { ...onboarding, selected_plan: null } : onboarding);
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
              {draft.moderation_status === "approved" && <p>Saving your name, introduction, gender or location sends the listing back for review.</p>}
              <label>Display name<input name="display_name" maxLength={60} defaultValue={draft.display_name} /></label>
              <label>Introduction<textarea name="introduction" rows={4} maxLength={500} defaultValue={draft.introduction} /></label>
              <label>Gender<select name="gender" defaultValue={draft.gender ?? ""}>
                <option value="">Prefer not to say</option>
                {Object.entries(genders).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select></label>
              <label className="checkbox-label"><input type="checkbox" name="show_age" defaultChecked={draft.show_age} /><span>Show my age on the listing.</span></label>
              <label>WhatsApp<input name="contact_phone" autoComplete="tel" defaultValue={draft.contact_phone} /></label>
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
              <button className="button button-primary">Save profile</button>
            </fieldset>
          </form>
        ) : account.profile_in_trash ? <p>Your profile is in Trash. <Link className="text-link" href="/contact">Contact support</Link> to request a restore.</p>
          : <Link className="button button-primary" href="/onboarding">Create listing</Link>}
      </section>
      {tab === "account" && <section className="panel stack" role="tabpanel" id="settings-panel-account" aria-labelledby="settings-account">
        <h2 className="workspace-section-title">Manage account</h2>
        <p>{account.email}</p>
        <p>{account.email_verified_at ? "Email confirmed." : "Email confirmation is still required."}</p>
        <div className="hero-actions">
          {!account.email_verified_at && <button type="button" className="button button-secondary" disabled={pending} onClick={() => void act(async () => {
            await write("auth/verify/resend/");
            return "Verification link requested. Check your email.";
          })}>Resend confirmation</button>}
          <Link className="button button-secondary" href="/auth/forgot-password">Change password</Link>
        </div>
        <div className="hero-actions">
          {!agency && draft && <button type="button" className="button button-secondary danger" aria-haspopup="dialog" disabled={pending} onClick={() => confirmDeletion("profile")}>Delete profile</button>}
          <button type="button" className="button button-secondary danger" aria-haspopup="dialog" disabled={pending} onClick={() => confirmDeletion("account")}>Delete account</button>
        </div>
        <dialog className="agency-dialog listing-visibility-dialog" ref={deletionDialog} aria-labelledby="settings-delete-title"
          onCancel={(event) => { if (deletionPending) event.preventDefault(); }}>
          <form onSubmit={(event) => {
            event.preventDefault();
            void moveToTrash();
          }}>
            <h2 id="settings-delete-title">Delete your {deletion}?</h2>
            <p>{deletion === "account" ? "Your listing and media will be hidden, and you’ll be signed out immediately." : "Your listing and media will be hidden immediately. You can still sign in and access billing."}</p>
            <p>Contact support within 30 days to request a restore. {deletion === "account"
              ? "After that, your account data, including receipts and billing preferences, will be permanently deleted."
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
      {tab === "report" && <ReportAbuse />}
    </div>
  );
}

function ReportAbuse() {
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
            const id = await resolvePublicProfileLink(String(data.get("profile") ?? ""));
            await write(`profiles/${id}/report/`, { reason: data.get("reason"), details: data.get("details") ?? "" });
            setSent(true);
          } catch (failure) {
            setError(errorMessage(failure));
          } finally {
            setBusy(false);
          }
        }}>
          <label>Public listing link<input name="profile" required placeholder="https://…/escorts/…" /></label>
          <label>Reason<select name="reason" required defaultValue="">
            <option value="" disabled>Choose a reason</option>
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
