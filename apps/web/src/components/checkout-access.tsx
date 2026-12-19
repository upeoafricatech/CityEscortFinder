"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useState } from "react";
import { CreditCard } from "lucide-react";
import { errorMessage, request, type BillingPreferences, type Session } from "@/lib/api";
import { membershipAmount, membershipHref, type MembershipSelection } from "@/lib/membership";

export function CheckoutAccess({ selection, agency, quotedAmount, offerEndsAt, fromOnboarding = false }: { selection: MembershipSelection; agency: boolean; quotedAmount: string; offerEndsAt?: string; fromOnboarding?: boolean }) {
  const [status, setStatus] = useState<"loading" | "guest" | "signed-in" | "unavailable">("loading");
  const [billingContact, setBillingContact] = useState<{ name: string; email: string } | null>(null);
  const [methods, setMethods] = useState<OfflineMethods>({ method: null });
  const [preferredMethod, setPreferredMethod] = useState<"paybill" | "till">("paybill");
  const till = (preferredMethod === "paybill" ? methods.paybill : methods.method) ?? methods.paybill ?? methods.method;
  const [tillUnavailable, setTillUnavailable] = useState(false);
  const [csrf, setCsrf] = useState("");
  const [endedOffer, setEndedOffer] = useState<string>();
  useEffect(() => {
    if (!offerEndsAt) return;
    const expiresAt = Date.parse(offerEndsAt);
    let timer: number | undefined;
    function schedule() {
      const remaining = expiresAt - Date.now();
      if (remaining <= 0) setEndedOffer(offerEndsAt);
      else timer = window.setTimeout(schedule, Math.min(remaining, 2_147_483_647));
    }
    timer = window.setTimeout(schedule, 0);
    return () => window.clearTimeout(timer);
  }, [offerEndsAt]);
  const { plan, country, days } = selection;

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const params = new URLSearchParams({ plan, country, days: String(days) });
    const isIndividual = !agency;
    Promise.allSettled([
      request<Session>("auth/session/", options),
      isIndividual ? request<BillingPreferences>("billing/me/preferences/", options) : null,
      isIndividual && country === "KE" ? request<OfflineMethods>(`billing/me/mpesa-till/?${params}`, options) : null,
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
      setMethods(account && payment.status === "fulfilled" && payment.value ? payment.value : { method: null });
      setTillUnavailable(Boolean(account && payment.status === "rejected"));
    });
    return () => controller.abort();
  }, [agency, plan, country, days]);

  if (status === "loading") return <p role="status">Checking your account…</p>;
  if (status === "unavailable") return <p role="alert">Your account status couldn’t load. Refresh the page to try again.</p>;
  const quoteChanged = (offerEndsAt && endedOffer === offerEndsAt) || (till && Number(till.amount) !== Number(quotedAmount));
  if (status === "signed-in") return (
    <div className="stack">
      {!methods.pending_reference && methods.paybill && methods.method && <label>Payment method
        <select value={preferredMethod} onChange={(event) => setPreferredMethod(event.target.value === "till" ? "till" : "paybill")}>
          <option value="paybill">Absa bank PayBill</option><option value="till">M-Pesa Business Till</option>
        </select>
      </label>}
      {methods.pending_reference ? <PaymentPending key={methods.pending_reference} reference={methods.pending_reference} csrf={csrf} /> : quoteChanged ? <div className="checkout-payment-status" role="status">
        <CreditCard size={20} aria-hidden />
        <div><strong>The price has changed</strong><p>Reload this page to review the current total. If you already paid, contact support with your transaction code.</p></div>
      </div> : till ? <TillPayment key={`${plan}:${country}:${days}:${"paybill" in till ? till.paybill + ":" + till.account : till.till}`} till={till} selection={selection} csrf={csrf}
        onSubmitted={(reference) => setMethods((current) => ({ ...current, pending_reference: reference }))} /> : <div className="checkout-payment-status">
        <CreditCard size={20} aria-hidden />
        <div>
          <strong>{tillUnavailable ? "Payment options couldn’t load" : "No payment method available for this selection"}</strong>
          <p>{tillUnavailable ? "Refresh to try again." : fromOnboarding ? "Your plan is saved with your draft." : "You can change your plan or return to your account."}</p>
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


type Quote = { amount: string; currency: string };
type Till = Quote & { till: string };
type BankPayBill = Quote & { paybill: string; account: string };
type OfflineMethods = { method: Till | null; paybill?: BankPayBill; pending_reference?: string };

function PaymentPending({ reference, csrf }: { reference: string; csrf: string }) {
  const [current, setCurrent] = useState(reference);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  async function correct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setSaving(true);
    setError("");
    try {
      const result = await request<{ reference: string }>("billing/me/mpesa-till/", {
        method: "PATCH", headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
        body: JSON.stringify({ previous: current, reference: new FormData(form).get("reference") }),
      });
      setCurrent(result.reference);
      form.reset();
      form.closest("details")?.removeAttribute("open");
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setSaving(false); }
  }
  return <div className="checkout-payment-status">
    <CreditCard size={20} aria-hidden />
    <div><strong>Payment awaiting verification</strong><p role="status">We’ve received transaction code {current}. Track your payment and receipt in <Link href="/dashboard?view=billing">Billing</Link>.</p>
      <details><summary>Correct transaction code</summary><form className="stack" onSubmit={correct}>
        <label>Correct M-Pesa transaction code<input name="reference" required minLength={8} maxLength={20} pattern="[A-Za-z0-9]{8,20}" autoComplete="off" autoCapitalize="characters" spellCheck={false} /></label>
        {error && <p role="alert">{error}</p>}
        <button className="button button-secondary" disabled={saving || !csrf}>{saving ? "Saving…" : "Update code"}</button>
      </form></details>
    </div>
  </div>;
}

function TillPayment({ till, selection, csrf, onSubmitted }: { till: Till | BankPayBill; selection: MembershipSelection; csrf: string; onSubmitted: (reference: string) => void }) {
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
        body: JSON.stringify({ ...selection, ...till, reference }),
      });
      onSubmitted(confirmation.reference);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="checkout-till" aria-labelledby="checkout-till-name">
      <h3 id="checkout-till-name">{"paybill" in till ? "Absa bank PayBill" : "M-Pesa Business Till"}</h3>
      <dl>
        {"paybill" in till ? <>
          <div><dt>PayBill business number</dt><dd>{till.paybill}</dd></div>
          <div><dt>Account number</dt><dd>{till.account}</dd></div>
        </> : <div><dt>Till number</dt><dd>{till.till}</dd></div>}
        <div><dt>Amount</dt><dd>{membershipAmount(till)}</dd></div>
      </dl>
      <p>{"paybill" in till ? "In M-Pesa, choose Pay Bill. Enter the business number, account number and exact amount shown above." : "In M-Pesa, choose Buy Goods and Services."} After you pay, enter the transaction code from your confirmation message.</p>
      <form className="stack" onSubmit={submit}>
        <label htmlFor="mpesa-reference">M-Pesa transaction code</label>
        <input id="mpesa-reference" name="reference" required minLength={8} maxLength={20} pattern="[A-Za-z0-9]{8,20}" autoComplete="off" autoCapitalize="characters" spellCheck={false} />
        {error && <p role="alert">{error}</p>}
        <button className="button button-primary" disabled={saving || !csrf}>{saving ? "Sending…" : "Send transaction code"}</button>
      </form>
    </section>
  );
}
