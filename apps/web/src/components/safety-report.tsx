"use client";

import { Flag } from "lucide-react";
import { useId, useRef, useState } from "react";
import { errorMessage, write } from "@/lib/api";
import "./safety-report.css";

type FileOption = { id: string; label: string };

export function ReportFields({ files, general = false }: { files?: FileOption[]; general?: boolean }) {
  return <>
    {!!files?.length && <label>Report about<select name="media_id" defaultValue="">
      <option value="">Entire listing</option>
      {files.map(file => <option key={file.id} value={file.id}>{file.label}</option>)}
    </select></label>}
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
    <label>{general ? "Listing name or link and what happened" : "Details (optional)"}
      <textarea name="details" maxLength={1000} rows={3} required={general} />
    </label>
    <p>Leave out ID numbers, documents and private contact details. Requests go to staff for review.</p>
  </>;
}

export function SafetyReport({ path = "safety/report/", name, files, member, compact, label }: {
  path?: string; name?: string; files?: FileOption[]; member?: number; compact?: boolean; label: string;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useId();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);

  return <>
    <button type="button" aria-haspopup="dialog" aria-label={label} className={compact ? "viewer-report" : "text-link safety-trigger"}
      onClick={() => {
        setSent(false);
        setError("");
        dialog.current?.querySelector("form")?.reset();
        dialog.current?.showModal();
      }}>
      <Flag size={17} aria-hidden />{!compact && label}
    </button>
    <dialog ref={dialog} className="safety-case" aria-labelledby={title} onKeyDown={event => event.stopPropagation()}
      onCancel={event => { if (busy) event.preventDefault(); }}>
      <h2 id={title}>{name ? "Report " + name : "Request help or removal"}</h2>
      {sent ? <div className="stack">
        <p role="status">Your report was received for review.</p>
        <button type="button" className="button button-primary" onClick={() => dialog.current?.close()}>Done</button>
      </div> : <form className="stack" onSubmit={async event => {
        event.preventDefault();
        if (busy) return;
        const data = new FormData(event.currentTarget);
        if (!data.get("media_id")) data.delete("media_id");
        setError("");
        setBusy(true);
        try {
          await write(path, { ...Object.fromEntries(data), person_id: member });
          setSent(true);
        } catch (failure) {
          setError(errorMessage(failure));
        } finally {
          setBusy(false);
        }
      }}>
        <ReportFields files={files} general={!name} />
        {error && <p role="alert" className="field-error">{error}</p>}
        <div className="safety-actions">
          <button type="button" className="button button-secondary" disabled={busy} onClick={() => dialog.current?.close()}>Cancel</button>
          <button className="button button-primary" disabled={busy}>{busy ? "Sending…" : "Send report"}</button>
        </div>
      </form>}
    </dialog>
  </>;
}
