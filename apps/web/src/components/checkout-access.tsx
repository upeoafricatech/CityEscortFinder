"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useState } from "react";
import { CreditCard } from "lucide-react";
import { errorMessage, request, type BillingPreferences, type Session } from "@/lib/api";
import { membershipAmount, membershipHref, type MembershipSelection } from "@/lib/membership";

export function CheckoutAccess({ selection, agency, fromOnboarding = false }: { selection: MembershipSelection; agency: boolean; fromOnboarding?: boolean }) {
  const [status, setStatus] = useState<"loading" | "guest" | "signed-in" | "unavailable">("loading");
  const [billingContact, setBillingContact] = useState<{ name: string; email: string } | null>(null);
  const [till, setTill] = useState<Till | null>(null);
  const [tillUnavailable, setTillUnavailable] = useState(false);
  const [csrf, setCsrf] = useState("");
  const { plan, country, days } = selection;

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const params = new URLSearchParams({ plan, country, days: String(days) });
    const isIndividual = !agency;
    Promise.allSettled([
      request<Session>("auth/session/", options),
      isIndividual ? request<BillingPreferences>("billing/me/preferences/", options) : null,
      isIndividual && country === "KE" ? request<{ method: Till | null }>(`billing/me/mpesa-till/?${params}`, options) : null,
    ]).then(([session, preferences, payment]) => {
      if (controller.signal.aborted) return;
      if (session.status === "rejected") {
        setStatus("unavailable");
        return;
      }
      const { account, csrf_token } = session.value;
      setStatus(account ? "signed-in" : "guest");
      setCsrf(csrf_token);
      setBillingContact(account && preferences.status === "fulfilled" && preferences.value
        ? { name: preferences.value.billing_name, email: preferences.value.receipt_email || account.email }
        : null);
      setTill(account && payment.status === "fulfilled" ? payment.value?.method ?? null : null);
      setTillUnavailable(Boolean(account && payment.status === "rejected"));
    });
    return () => controller.abort();
  }, [agency, plan, country, days]);

  if (status === "loading") return <p role="status">Checking your account…</p>;
  if (status === "unavailable") return <p role="alert">Your account status couldn’t load. Refresh the page to try again.</p>;
  if (status === "signed-in") return (
    <div className="stack">
      {till ? <TillPayment key={`${plan}:${country}:${days}:${till.till}`} till={till} selection={selection} csrf={csrf} /> : <div className="checkout-payment-status">
        <CreditCard size={20} aria-hidden />
        <div>
          <strong>{tillUnavailable ? "Payment options couldn’t load" : "Online payment is unavailable"}</strong>
          <p>{tillUnavailable ? "Refresh to try again." : fromOnboarding ? "Your plan is saved with your draft." : "You can return to your account while online payments are in development."}</p>
        </div>
      </div>}
      {!agency && <div>
        {billingContact && <p>{billingContact.name && <><strong>{billingContact.name}</strong><br /></>}Receipt email: {billingContact.email}</p>}
        <Link className="text-link" href="/dashboard?view=billing">Manage billing details</Link>
      </div>}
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


type Till = { till: string; amount: string; currency: string };

function TillPayment({ till, selection, csrf }: { till: Till; selection: MembershipSelection; csrf: string }) {
  const [submitted, setSubmitted] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const reference = new FormData(event.currentTarget).get("reference");
    setSaving(true);
    setError("");
    try {
      const confirmation = await request<{ reference: string }>("billing/me/mpesa-till/", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
        body: JSON.stringify({ ...selection, reference, till: till.till, amount: till.amount }),
      });
      setSubmitted(confirmation.reference);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setSaving(false);
    }
  }

  if (submitted) return <div className="checkout-payment-status" role="status">
    <CreditCard size={20} aria-hidden />
    <div><strong>Payment awaiting verification</strong><p>We’ve received transaction code {submitted}. Your receipt will appear in Billing once the payment is verified.</p></div>
  </div>;

  return (
    <section className="checkout-till" aria-labelledby="checkout-till-name">
      <h3 id="checkout-till-name">M-Pesa Business Till</h3>
      <dl>
        <div><dt>Till number</dt><dd>{till.till}</dd></div>
        <div><dt>Amount</dt><dd>{membershipAmount(till)}</dd></div>
      </dl>
      <p>In M-Pesa, choose Buy Goods and Services. After you pay, enter the transaction code from your confirmation message.</p>
      <form className="stack" onSubmit={submit}>
        <label htmlFor="mpesa-reference">M-Pesa transaction code</label>
        <input id="mpesa-reference" name="reference" required minLength={8} maxLength={20} pattern="[A-Za-z0-9]{8,20}" autoComplete="off" autoCapitalize="characters" spellCheck={false} />
        {error && <p role="alert">{error}</p>}
        <button className="button button-primary" disabled={saving || !csrf}>{saving ? "Sending…" : "Send transaction code"}</button>
      </form>
    </section>
  );
}
