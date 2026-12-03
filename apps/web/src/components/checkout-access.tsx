"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { CreditCard } from "lucide-react";
import { request, type Session } from "@/lib/api";
import { membershipHref, type MembershipSelection } from "@/lib/membership";

export function CheckoutAccess({ selection, agency, fromOnboarding = false }: { selection: MembershipSelection; agency: boolean; fromOnboarding?: boolean }) {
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
      <div className="checkout-payment-status">
        <CreditCard size={20} aria-hidden />
        <div>
          <strong>Online payment is unavailable</strong>
          <p>You’re signed in. {fromOnboarding ? "Your plan is saved with your draft." : "You can return to your account while online payments are in development."}</p>
        </div>
      </div>
      <div className="hero-actions">
        <Link className="button button-primary" href={agency ? membershipHref("/onboarding", selection) : "/dashboard"}>
          {agency ? "Open agency setup" : "Open profile workspace"}
        </Link>
        <Link className="button button-secondary" href={fromOnboarding ? membershipHref("/onboarding", selection) : "/pricing"}>Change plan</Link>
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
