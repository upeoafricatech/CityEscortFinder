"use client";

import { useState } from "react";
import { errorMessage, write } from "@/lib/api";

export function ProfileReport({ id }: { id: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);

  return (
    <details className="panel">
      <summary>Report this profile</summary>
      {sent ? <p className="success-text" role="status">Your report was received.</p> : (
        <form className="stack report-form" onSubmit={async (event) => {
          event.preventDefault();
          const fields = new FormData(event.currentTarget);
          setBusy(true);
          setError("");
          try {
            await write(`profiles/${id}/report/`, Object.fromEntries(fields));
            setSent(true);
          } catch (failure) {
            setError(errorMessage(failure));
          } finally {
            setBusy(false);
          }
        }}>
          <label>Reason<select name="reason" required defaultValue=""><option value="" disabled>Choose a reason</option><option value="impersonation">Impersonation</option><option value="consent">Consent violation</option><option value="underage">Suspected underage profile</option><option value="exploitation">Suspected exploitation</option><option value="other">Other</option></select></label>
          <label>Details (optional)<textarea name="details" maxLength={1000} rows={3} /></label>
          <button className="button button-primary" disabled={busy}>{busy ? "Sending…" : "Send report"}</button>
          {error && <p className="field-error" role="alert">{error}</p>}
        </form>
      )}
    </details>
  );
}
