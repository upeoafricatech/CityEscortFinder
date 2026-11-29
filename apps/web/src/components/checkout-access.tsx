"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { request, type Session } from "@/lib/api";
import { membershipHref, type MembershipSelection } from "@/lib/membership";

export function CheckoutAccess({ selection, agency }: { selection: MembershipSelection; agency: boolean }) {
  const [status, setStatus] = useState<"loading" | "guest" | "signed-in" | "unavailable">("loading");
  useEffect(() => {
    const controller = new AbortController();
    request<Session>("auth/session/", { signal: controller.signal }).then(
      ({ account }) => { if (!controller.signal.aborted) setStatus(account ? "signed-in" : "guest"); },
      () => { if (!controller.signal.aborted) setStatus("unavailable"); },
    );
    return () => controller.abort();
  }, []);

  if (status === "loading") return <p role="status">Checking your account…</p>;
  if (status === "unavailable") return <p role="alert">Your account status couldn’t load. Refresh the page to try again.</p>;
  if (status === "signed-in") return (
    <div className="stack">
      <p>You’re signed in. Online payments and renewals are in development.</p>
      <div className="hero-actions">
        <Link className="button button-primary" href={agency ? "/contact" : "/dashboard"}>
          {agency ? "Ask about agency listings" : "Open profile workspace"}
        </Link>
        <Link className="button button-secondary" href="/pricing">Change plan</Link>
      </div>
    </div>
  );
  return (
    <div className="stack">
      <p>Sign in to review this plan with an existing account, or create a free account to get started.</p>
      <div className="hero-actions">
        <Link className="button button-primary" href={membershipHref("/auth/login", selection)}>Sign in</Link>
        <Link className="button button-secondary" href={membershipHref("/auth/register", selection)}>Create an account</Link>
      </div>
    </div>
  );
}
