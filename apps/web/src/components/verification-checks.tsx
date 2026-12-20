"use client";

import Link from "next/link";
import { useState } from "react";
import { CircleCheck, Clock3, Mail, RefreshCw, ShieldCheck } from "lucide-react";
import { checkAccount, errorMessage, request, write, type Account, type Draft, type Session } from "@/lib/api";
import "./verification-checks.css";

type Checks = Pick<Draft, "age_verified_at" | "identity_verified_at" | "photo_uploads_enabled" | "video_uploads_enabled">;

export function VerificationChecks({ account, details, agency, disabled, onChange }: {
  account: Account;
  details: Checks | null;
  agency: boolean;
  disabled: boolean;
  onChange: (account: Account, checks: Checks | null) => void;
}) {
  const [busy, setBusy] = useState<"resend" | "refresh" | null>(null);
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null);
  const confirmed = Boolean(account.email_verified_at);
  const rows = [
    { label: "Email", done: confirmed, status: confirmed ? "Confirmed" : "Confirm email" },
    ...(!agency && details ? [
      { label: "Adult age", done: !!details.age_verified_at, status: details.age_verified_at ? "Verified" : "Pending verification" },
      { label: "Identity", done: !!details.identity_verified_at, status: details.identity_verified_at ? "Verified" : "Pending verification" },
    ] : []),
  ];

  async function run(action: "refresh" | "resend") {
    if (busy || disabled) return;
    setBusy(action);
    setNotice(null);
    try {
      if (action === "resend") {
        await write("auth/verify/resend/", {}, "POST", account.email);
        setNotice({ text: "Confirmation email requested. Check your inbox and spam folder." });
      } else {
        const [session, profile] = await Promise.all([
          request<Session>("auth/session/"),
          !agency && details ? request<Draft | null>("profile/me/") : null,
        ]);
        const current = checkAccount(session, account.email);
        // Refresh only verification fields. Never replace in-progress edits with the server draft.
        onChange(current, profile ? {
          age_verified_at: profile.age_verified_at,
          identity_verified_at: profile.identity_verified_at,
          photo_uploads_enabled: profile.photo_uploads_enabled,
          video_uploads_enabled: profile.video_uploads_enabled,
        } : null);
        setNotice({ text: current.email_verified_at ? "Verification status updated." : "Your email still needs confirmation." });
      }
    } catch (error) {
      setNotice({ text: errorMessage(error), error: true });
    } finally {
      setBusy(null);
    }
  }

  return <section className="verification-checks" aria-label="Verification">
    <h2><ShieldCheck size={20} aria-hidden /> Verification</h2>
    <dl>
      {rows.map(({ label, done, status }) => <div key={label}>
        <dt>{label}</dt>
        <dd data-done={done || undefined}>
          {done ? <CircleCheck size={16} aria-hidden /> : <Clock3 size={16} aria-hidden />}{status}
        </dd>
      </div>)}
    </dl>
    {!confirmed ? <p>Open the link sent to <strong>{account.email}</strong>, then check again here. You can save your draft while you wait.</p>
      : !agency && details && (!details.age_verified_at || !details.identity_verified_at) &&
        <p>Staff verify age and identity separately. <Link href="/contact" target="_blank" rel="noopener">Ask support about next steps</Link>. Keep identity documents out of email and listing photos.</p>}
    <div className="verification-actions">
      {!confirmed && <button type="button" className="button button-secondary" disabled={disabled || !!busy} onClick={() => void run("resend")}>
        <Mail size={16} aria-hidden />{busy === "resend" ? "Requesting…" : "Resend confirmation email"}
      </button>}
      <button type="button" className="text-link" disabled={disabled || !!busy} onClick={() => void run("refresh")}>
        <RefreshCw size={16} aria-hidden />{busy === "refresh" ? "Checking…" : "Check again"}
      </button>
    </div>
    {notice && <p role={notice.error ? "alert" : "status"}>{notice.text}</p>}
  </section>;
}
