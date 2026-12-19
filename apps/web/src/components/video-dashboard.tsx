"use client";

import { useEffect, useState } from "react";
import { ApiError, checkAccount, errorMessage, request, type Session, write } from "@/lib/api";

type Clip = { id: string; title: string; status: "pending" | "approved" | "rejected" };
const labels = { pending: "Pending review", approved: "Approved", rejected: "Rejected" };

export function VideoDashboard({ accountEmail, canUpload, uploadsEnabled }: { accountEmail: string; canUpload: boolean; uploadsEnabled: boolean }) {
  const [clips, setClips] = useState<Clip[] | null>(null);
  const [feedback, setFeedback] = useState<{ text: string; error: boolean } | null>(null);
  const [pending, setPending] = useState(false);
  const [removing, setRemoving] = useState<string | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (pending) return;
    const controller = new AbortController();
    let checking = false;
    async function refresh() {
      if (checking || document.hidden) return;
      checking = true;
      try {
        const current = await request<Clip[]>("profile/me/videos/", { signal: controller.signal });
        if (!controller.signal.aborted) {
          setClips(current);
          setLoadFailed(false);
        }
      } catch {
        if (!controller.signal.aborted) setLoadFailed(true);
      } finally {
        checking = false;
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 15_000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [attempt, pending]);

  async function act(action: () => Promise<void>) {
    setPending(true);
    setFeedback(null);
    try {
      await action();
    } catch (error) {
      const field = error instanceof ApiError
        ? Object.values(error.fields).find((value) => Array.isArray(value) && typeof value[0] === "string")
        : undefined;
      setFeedback({ text: Array.isArray(field) ? field[0] : errorMessage(error), error: true });
    } finally {
      setPending(false);
    }
  }

  return <section className="panel stack video-dashboard">
    <h2>Profile videos</h2>
    {loadFailed ? <div className="stack">
      <p role="alert">Videos couldn’t be refreshed.</p>
      <button type="button" className="button button-secondary" onClick={() => { setLoadFailed(false); setAttempt((value) => value + 1); }}>Retry videos</button>
    </div> : !clips && <p role="status">Loading videos…</p>}
    {feedback && <p role={feedback.error ? "alert" : "status"} className={feedback.error ? "field-error" : "success-text"}>{feedback.text}</p>}
    {clips?.length ? <ul>{clips.map((clip) => <li key={clip.id}>
      <div><strong>{clip.title}</strong><p>{labels[clip.status]}</p></div>
      {removing === clip.id ? <div className="hero-actions">
        <button type="button" className="button button-secondary" onClick={() => setRemoving(null)} disabled={pending}>Cancel</button>
        <button type="button" className="button button-secondary danger" disabled={pending} onClick={() => void act(async () => {
          await write(`profile/me/videos/${clip.id}/`, {}, "DELETE", accountEmail);
          setClips((current) => current?.filter((item) => item.id !== clip.id) ?? null);
          setRemoving(null);
          setFeedback({ text: "Video removed.", error: false });
        })}>Confirm removal</button>
      </div> : <button type="button" className="plain-button" disabled={pending} onClick={() => setRemoving(clip.id)}>Remove</button>}
    </li>)}</ul> : null}
    {uploadsEnabled && canUpload && clips && clips.length < 3 ? (
      <form className="stack" onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = new FormData(form);
        data.set("consent", data.has("consent") ? "true" : "false");
        void act(async () => {
          const session = await request<Session>("auth/session/");
          checkAccount(session, accountEmail);
          const clip = await request<Clip>("profile/me/videos/", {
            method: "POST", body: data, headers: { "X-CSRFToken": session.csrf_token },
          });
          setClips((current) => [clip, ...(current ?? [])]);
          setFeedback({ text: "Video submitted for review.", error: false });
          form.reset();
        });
      }}>
        <p>Upload a non-explicit introduction clip in MP4 format. Maximum 30 seconds and 8 MB.</p>
        <label>Video title<input name="title" required maxLength={80} /></label>
        <label>MP4 video<input type="file" name="video" accept="video/mp4,.mp4" required /></label>
        <label className="checkbox-label"><input type="checkbox" name="consent" required /><span>I appear alone in this clip and consent to publication after review.</span></label>
        <button className="button button-primary" disabled={pending}>Submit video</button>
      </form>
    ) : !uploadsEnabled ? <p>Video uploads are currently unavailable.</p> : !canUpload ? <p>Verify your email, age, and identity to submit a video.</p> : clips?.length === 3 ? <p>Remove a video to submit another.</p> : null}
  </section>;
}
