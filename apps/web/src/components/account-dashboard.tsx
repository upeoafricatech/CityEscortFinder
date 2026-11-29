"use client";

import { VideoDashboard } from "@/components/video-dashboard";
import Link from "next/link";
import { useEffect, useState } from "react";
import { LockKeyhole, ShieldCheck } from "lucide-react";
import { type Account, type Draft, type Locations, type Session, errorMessage, genders, request, write } from "@/lib/api";

type DashboardState =
  | { status: "loading" | "guest" | "unavailable" }
  | { status: "ready"; account: Account; draft: Draft | null; locations: Locations | null };

export function AccountDashboard() {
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
      const [draft, locations] = await Promise.all([
        request<Draft | null>("profile/me/", init),
        request<Locations>("locations/", init).catch(() => null),
      ]);
      if (!controller.signal.aborted) setState({ status: "ready", account: session.account, draft, locations });
    }
    load().catch(() => { if (!controller.signal.aborted) setState({ status: "unavailable" }); });
    return () => controller.abort();
  }, []);

  if (state.status === "loading") return <div className="panel" role="status">Loading your account…</div>;
  if (state.status === "guest") return <div className="empty-state"><LockKeyhole size={24} aria-hidden /><h2>Sign in to manage your profile</h2><div className="hero-actions"><Link className="button button-primary" href="/auth/login">Sign in</Link><Link className="button button-secondary" href="/auth/register">Create an account</Link></div></div>;
  if (state.status !== "ready") return <div className="panel" role="alert">Your account couldn’t load. Refresh the page to try again.</div>;
  return <DraftWorkspace account={state.account} initialDraft={state.draft} locations={state.locations} onLogout={() => setState({ status: "guest" })} />;
}

function DraftWorkspace({ account, initialDraft, locations, onLogout }: {
  account: Account; initialDraft: Draft | null; locations: Locations | null; onLogout: () => void;
}) {
  const [draft, setDraft] = useState(initialDraft);
  const [selectedCity, setSelectedCity] = useState(initialDraft?.city ?? "");
  const savedArea = locations?.areas.find((area) => area.id === initialDraft?.area);
  const [selectedNeighbourhood, setSelectedNeighbourhood] = useState(savedArea?.parent ?? savedArea?.id ?? "");
  const [selectedLocalArea, setSelectedLocalArea] = useState(savedArea?.parent ? savedArea.id : "");
  const areas = locations?.areas.filter((area) => area.city === selectedCity && !area.parent) ?? [];
  const localAreas = locations?.areas.filter((area) => area.city === selectedCity && area.parent === selectedNeighbourhood) ?? [];
  const [pending, setPending] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean } | null>(null);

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
    <>
      {feedback && <p className={`notice ${feedback.error ? "field-error" : "success-text"}`} role={feedback.error ? "alert" : "status"}>{feedback.message}</p>}
      <div className="dashboard-grid">
        <div className="panel stack">
          <h2>Personal details</h2>
          <form key={draft?.id || "new"} className="stack" onSubmit={(event) => {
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
              setDraft(await write<Draft>("profile/me/", update, "PUT"));
              return "Profile saved.";
            });
          }}>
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
                  setSelectedCity("");
                  setSelectedNeighbourhood("");
                  setSelectedLocalArea("");
                  return "Profile deleted.";
                })}>Yes, delete profile</button>
              </div>
            </div>
          ) : <button className="plain-button danger" disabled={pending} onClick={() => setConfirmDelete(true)}>Delete profile</button>)}
        </div>
        <aside className="panel stack status-panel">
          <ShieldCheck size={24} aria-hidden />
          <h2>{draft?.published ? "Public profile" : "Private profile"}</h2>
          <dl className="status-list">
            <div><dt>Email</dt><dd>{account.email_verified_at ? "Confirmed" : "Confirmation required"}</dd></div>
            <div><dt>Adult age</dt><dd>{draft?.age_verified_at ? "Verified" : "Pending verification"}</dd></div>
            <div><dt>Identity</dt><dd>{draft?.identity_verified_at ? "Verified" : "Pending verification"}</dd></div>
            <div><dt>Review</dt><dd>{draft?.moderation_status || "draft"}</dd></div>
            <div><dt>Membership</dt><dd>{draft?.active_membership ? "Active" : "Inactive"}</dd></div>
          </dl>
          <Link className="button button-secondary" href="/pricing">{draft?.active_membership ? "Review renewal plans" : "Choose a membership"}</Link>
          {!account.email_verified_at && <button className="button button-secondary" disabled={pending} onClick={() => void act(async () => {
            await write("auth/verify/resend/");
            return "Verification link requested. Check your email.";
          })}>Resend confirmation email</button>}
          <button className="button button-secondary" disabled={pending} onClick={() => void act(async () => {
            await write("auth/logout/");
            onLogout();
            return "Signed out.";
          })}>Sign out</button>
        </aside>
      </div>
      {draft && <VideoDashboard uploadsEnabled={draft.video_uploads_enabled} canUpload={Boolean(account.email_verified_at && draft.age_verified_at && draft.identity_verified_at)} />}
    </>
  );
}
