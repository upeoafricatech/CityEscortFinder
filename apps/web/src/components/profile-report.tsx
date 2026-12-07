"use client";

import { CirclePlus, Flag, Star } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { errorMessage, write } from "@/lib/api";

type Mode = "review" | "report";

export function ProfileFeedback({ id, name }: { id: string; name: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState<Mode | null>(null);
  const [rating, setRating] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const isReview = mode === "review";

  useEffect(() => {
    if (mode && dialog.current && !dialog.current.open) dialog.current.showModal();
  }, [mode]);

  function open(nextMode: Mode) {
    setMode(nextMode);
    setRating(0);
    setError("");
    setSent(false);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    const payload = isReview
      ? { rating, comment: fields.get("comment"), met_in_person: fields.has("met_in_person") }
      : Object.fromEntries(fields);
    setBusy(true);
    setError("");
    try {
      await write(`profiles/${id}/${isReview ? "reviews" : "report"}/`, payload);
      setSent(true);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="public-profile-feedback-actions">
      <button className="public-profile-feedback-button" type="button" onClick={() => open("review")}>
        <CirclePlus size={14} aria-hidden /> Add review
      </button>
      <button id="report-profile" className="public-profile-feedback-button public-profile-report-button" type="button" onClick={() => open("report")}>
        <Flag size={14} aria-hidden /> Report Profile
      </button>
      <dialog ref={dialog} className="public-profile-feedback-dialog" aria-labelledby="profile-feedback-title"
        onCancel={(event) => { if (busy) event.preventDefault(); }}
        onClose={() => setMode(null)}>
        <h2 id="profile-feedback-title">{isReview ? "Add a review" : "Report this profile"}</h2>
        {sent ? <>
          <p role="status">{isReview ? "Your review was submitted for moderation." : "Your report was received."}</p>
          <div className="public-profile-dialog-actions">
            <button className="button button-primary" type="button" onClick={() => dialog.current?.close()}>Done</button>
          </div>
        </> : <form key={mode} onSubmit={submit}>
          <p>{isReview
            ? <>Share your firsthand experience with {name}. Your review is anonymous.</>
            : <>Tell us what you noticed on {name}’s profile. Your report is sent privately to our moderation team.</>}</p>
          {isReview ? <>
            <fieldset className="public-profile-rating-input">
              <legend>Your rating</legend>
              {[1, 2, 3, 4, 5].map((value) => <label key={value}>
                <input type="radio" name="rating" value={value} checked={rating === value}
                  onChange={() => setRating(value)} required aria-label={`${value} ${value === 1 ? "star" : "stars"}`} />
                <Star size={26} fill={rating >= value ? "currentColor" : "none"} aria-hidden />
              </label>)}
            </fieldset>
            <label>Your review<textarea name="comment" maxLength={1000} rows={4} required /></label>
            <label className="public-profile-feedback-check">
              <input type="checkbox" name="met_in_person" required /> I met this person in person.
            </label>
            <p className="public-profile-dialog-hint">Reviews are checked before publication. Leave out names, phone numbers, and other private details.</p>
          </> : <>
            <label>Reason<select name="reason" required defaultValue="">
              <option value="" disabled>Choose a reason</option>
              <option value="impersonation">Impersonation</option>
              <option value="consent">Consent violation</option>
              <option value="underage">Suspected underage profile</option>
              <option value="exploitation">Suspected exploitation</option>
              <option value="other">Other</option>
            </select></label>
            <label>Details (optional)<textarea name="details" maxLength={1000} rows={4} /></label>
          </>}
          {error && <p className="field-error" role="alert">{error}</p>}
          <div className="public-profile-dialog-actions">
            <button className="button button-secondary" type="button" disabled={busy} onClick={() => dialog.current?.close()}>Cancel</button>
            <button className="button button-primary" disabled={busy}>{busy ? "Sending…" : isReview ? "Submit review" : "Send report"}</button>
          </div>
        </form>}
      </dialog>
    </div>
  );
}
