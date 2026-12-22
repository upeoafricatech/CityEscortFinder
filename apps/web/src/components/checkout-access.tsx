"use client";

import Image from "next/image";
import Link from "next/link";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { ArrowRight, Building2, CheckCircle2, CreditCard, Smartphone, Landmark, Store, Banknote, Copy, ChevronDown, LockKeyhole } from "lucide-react";
import { ApiError, errorMessage, request, write, type BillingPreferences, type AgencyWorkspaceData, type Session } from "@/lib/api";
import { membershipAmount, membershipHref, type MembershipSelection } from "@/lib/membership";

export function CheckoutAccess({ selection, agency, quotedAmount, offerEndsAt, paymentStep = false, fromOnboarding = false }: { paymentStep?: boolean; selection: MembershipSelection; agency: boolean; quotedAmount: string; offerEndsAt?: string; fromOnboarding?: boolean }) {
  const [status, setStatus] = useState<"loading" | "guest" | "signed-in" | "unavailable">("loading");
  const [billingContact, setBillingContact] = useState<{ name: string; email: string } | null>(null);
  const [studio, setStudio] = useState<AgencyWorkspaceData["agency"]>(null);
  const [email, setEmail] = useState("");
  const [methods, setMethods] = useState<OfflineMethods>({ method: null });
  const [open, setOpen] = useState(paymentStep || !agency);
  const [receipt, setReceipt] = useState("");
  const [tillUnavailable, setTillUnavailable] = useState(false);
  const revision = useRef(0);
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
      country === "KE" ? request<OfflineMethods>(`billing/me/mpesa-till/?${params}`, options) : null,
      agency ? request<AgencyWorkspaceData>("agency-workspace/", options) : null,
    ]).then(([session, preferences, payment, setup]) => {
      if (controller.signal.aborted) return;
      if (session.status === "rejected") {
        setStatus("unavailable");
        return;
      }
      const { account } = session.value;
      if (agency && account && setup.status === "rejected") {
        setStatus("unavailable");
        return;
      }
      setStudio(setup.status === "fulfilled" ? setup.value?.agency ?? null : null);
      setEmail(account?.email ?? "");
      setStatus(account ? "signed-in" : "guest");
      setBillingContact(account && preferences.status === "fulfilled" && preferences.value
        ? { name: preferences.value.billing_name, email: preferences.value.receipt_email || account.email }
        : null);
      setMethods(account && payment.status === "fulfilled" && payment.value ? payment.value : { method: null });
      setTillUnavailable(Boolean(account && payment.status === "rejected"));
    });
    return () => controller.abort();
  }, [agency, plan, country, days]);

  useEffect(() => {
    if (status !== "signed-in" || country !== "KE" || receipt) return;
    const controller = new AbortController();
    const params = new URLSearchParams({ plan, country, days: String(days) });
    let refreshing = false;
    async function refresh() {
      if (refreshing || document.hidden) return;
      refreshing = true;
      try {
        const version = revision.current;
        const options = { signal: controller.signal };
        const [session, latest] = await Promise.all([
          request<Session>("auth/session/", options),
          request<OfflineMethods>(`billing/me/mpesa-till/?${params}`, options).catch(() => null),
        ]);
        if (controller.signal.aborted) return;
        if (session.account?.email !== email) {
          window.location.replace("/dashboard");
          return;
        }
        if (version !== revision.current) return;
        if (!latest) throw new Error();
        if (methods.pending_reference && methods.pending_reference === latest.confirmed_reference)
          setReceipt(methods.pending_reference);
        setMethods(latest);
        setTillUnavailable(false);
      } catch {
        if (!controller.signal.aborted) setTillUnavailable(true);
      } finally { refreshing = false; }
    }
    const timer = window.setInterval(refresh, 15000);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("online", refresh);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("online", refresh);
    };
  }, [status, email, plan, country, days, receipt, methods.pending_reference, open, methods.stk_status]);
  function uncertain() {
    revision.current++;
    setTillUnavailable(true);
  }
  if (status === "loading") return <p role="status">Checking your account…</p>;
  if (status === "unavailable") return <p role="alert">Your account status couldn’t load. <button className="button button-secondary" onClick={() => window.location.reload()}>Try again</button></p>;
  const quoteChanged = offerEndsAt && endedOffer === offerEndsAt;
  const payment = receipt ? <p className="checkout-success" role="status">Payment confirmed. <Link href="/dashboard?view=billing">View receipt</Link></p>
    : methods.payment_hold ? <p role="status">{methods.payment_hold === "activation"
        ? "Payment received. Your membership is awaiting activation."
        : "A payment on this account is still being checked."} Please don’t pay again.{" "}
        <Link href="/dashboard?view=billing">View billing</Link> · <Link href="/contact">Contact support</Link></p>
    : methods.pending_reference ? <PaymentPending key={methods.pending_reference} reference={methods.pending_reference} email={email}
        onCorrect={(reference) => { revision.current++; setMethods((value) => ({ ...value, pending_reference: reference })); }} />
    : !open ? <button type="button" className="button pay-agency" onClick={() => setOpen(true)}>
        Pay now <ArrowRight size={18} aria-hidden /></button>
    : quoteChanged ? <p role="alert">This offer ended. Reload to check the price before paying.</p>
    : tillUnavailable ? <p role="alert">Check payment status before trying again. <button className="text-link" onClick={() => window.location.reload()}>Retry</button></p>
    : <MethodPicker methods={methods} selection={selection} email={email} amount={quotedAmount}
        onUncertain={uncertain}
        onSubmitted={(reference) => { revision.current++; setMethods((current) => ({ ...current, pending_reference: reference })); }}
        onPush={(stage) => { revision.current++; setMethods((current) => ({ ...current, stk_status: stage })); }} />;
  if (agency && status === "signed-in") {
    if (!studio) return <section className="agency-payment stack">
      <h2>Set up your agency</h2>
      <p>Save your agency details and submit your listing for review before payment.</p>
      <Link className="button button-primary" href={membershipHref("/onboarding", selection)}>Open agency setup</Link>
    </section>;
    if (studio.country !== country) return <p role="alert">Choose a plan in your agency’s country. <Link className="text-link" href="/pricing">View pricing</Link></p>;
    return <AgencyPayment studio={studio} email={email}
      payment={payment} open={open} onBack={() => setOpen(false)} pending={Boolean(receipt || methods.pending_reference || methods.payment_hold)} />;
  }
  if (status === "signed-in") return (
    <div className="stack">
      {payment}
      <div>
        {billingContact && <p>{billingContact.name && <><strong>{billingContact.name}</strong><br /></>}Receipt email: {billingContact.email}</p>}
        <Link className="text-link" href="/dashboard?view=billing">Manage billing details</Link>
      </div>
      <div className="hero-actions">
        <Link className="button button-primary" href="/dashboard">Open profile workspace</Link>
        <Link className="button button-secondary" href={fromOnboarding ? membershipHref("/onboarding", selection) : "/pricing"}>Change plan</Link>
      </div>
    </div>
  );
  return (
    <div className={agency ? "agency-payment stack" : "stack"}>
      {agency && <h2>Continue to checkout</h2>}
      <p>Sign in to review this plan with an existing account, or create a free account to get started.</p>
      <div className="hero-actions">
        <Link className="button button-primary" href={membershipHref("/auth/login", selection)}>Sign in</Link>
        <Link className="button button-secondary" href={membershipHref("/auth/register", selection)}>Create an account</Link>
      </div>
    </div>
  );
}


type Studio = NonNullable<AgencyWorkspaceData["agency"]>;

function AgencyPayment({ open, onBack, studio, email, payment, pending }: {
  open: boolean; onBack: () => void; studio: Studio; email: string;
  payment: React.ReactNode; pending: boolean;
}) {
  const quote = studio.capacity;
  return <>
    <section className="agency-payment stack" aria-label="Agency payment">
      <header><CreditCard aria-hidden size={22} /><h2>Payment</h2></header>
      <div className="checkout-buyer"><strong>{studio.name}</strong><span>{email}</span></div>
      {studio.membership_end && !pending && <div className="checkout-success" role="status">
        <CheckCircle2 aria-hidden size={20} /> Active until {new Date(studio.membership_end).toLocaleDateString("en-GB", {dateStyle:"medium", timeZone:"Africa/Nairobi"})}. Renewal adds time after your current term.
      </div>}
      {payment}
      {open && !pending && <button type="button" className="text-link" onClick={onBack}>Back to summary</button>}
      {quote && ["requested", "quoted", "accepted"].includes(quote.status) && <p className="checkout-extra">
        <strong>{quote.requested_limit} places requested</strong><br />
        {quote.quoted_amount ? `${membershipAmount({amount:quote.quoted_amount, currency:quote.currency})} extra, billed separately.` : "Your quote is pending. Extra places are billed separately."}
      </p>}

      <Link className="agency-workspace-link" href="/dashboard/agency"><Building2 size={18} aria-hidden />Go to workspace</Link>
      <small>Payment activates membership after verification. Listing approval is separate.</small>
    </section>
  </>;
}

type Quote = { amount: string; currency: string };
type Till = Quote & { till: string };
type BankPayBill = Quote & { paybill: string; account: string };
type Offline = Quote & { offline: string };
type OfflineMethods = { payment_hold?: "activation" | "pending"; icons?: Partial<Record<Method, string>>; method: Till | null; paybill?: BankPayBill; absa?: Quote & { absa_account: string; absa_beneficiary: string }; offline?: Offline; sandbox?: boolean; stk?: Quote; stk_status?: string;
  pending_reference?: string; confirmed_reference?: string; rejection?: string };

function PaymentPending({ reference, email, onCorrect }: { reference: string; email: string; onCorrect: (value: string) => void }) {
  const [current, setCurrent] = useState(reference);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  async function correct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setSaving(true);
    setError("");
    try {
      const result = await write<{ reference: string }>("billing/me/mpesa-till/",
        { previous: current, reference: new FormData(form).get("reference") }, "PATCH", email);
      setCurrent(result.reference);
      onCorrect(result.reference);
      form.reset();
      form.closest("details")?.removeAttribute("open");
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setSaving(false); }
  }
  return <div className="checkout-payment-status">
    <CreditCard size={20} aria-hidden />
    <div><strong>Payment awaiting verification</strong><p role="status">We’ve received transaction code {current}. Track your payment and receipt in <Link href="/dashboard?view=billing">Billing</Link>.</p>
      <details><summary>Correct transaction code</summary><form className="stack" onSubmit={correct}>
        <label>Correct transaction code<input name="reference" required minLength={8} maxLength={20} pattern="[A-Za-z0-9]{8,20}" autoComplete="off" autoCapitalize="characters" spellCheck={false} /></label>
        {error && <p role="alert">{error}</p>}
        <button className="button button-secondary" disabled={saving || !email}>{saving ? "Saving…" : "Update code"}</button>
      </form></details>
    </div>
  </div>;
}


const choices = [
  ["stk", "M-Pesa STK Push", "Prompt on your phone", Smartphone],
  ["method", "M-Pesa Till", "Buy Goods and Services", Store],
  ["paybill", "Bank PayBill", "M-Pesa to bank account", Landmark],
  ["absa", "Absa transfer", "Direct to the company bank account", Landmark],
  ["offline", "Offline payment", "Transfer and send a reference", Banknote],
] as const;
type Method = typeof choices[number][0];

function MethodPicker({ methods, selection, email, amount, onUncertain, onSubmitted, onPush }: {
  methods: OfflineMethods; selection: MembershipSelection; email: string; amount: string;
  onUncertain: () => void; onSubmitted: (reference: string) => void; onPush: (stage: string) => void;
}) {
  const [picked, setPicked] = useState<Method | null>(null);
  const available = picked ? methods[picked] : null;
  const [expanded, setExpanded] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");
  const [sentPrompt, setSentPrompt] = useState(false);
  const sandbox = methods.sandbox;
  const processing = ["pending", "starting"].includes(methods.stk_status ?? "");
  const selected = choices.find(([id]) => id === picked);
  const showMethods = expanded || !available;
  const hasOptions = !!(methods.method || methods.paybill || methods.absa || methods.offline || methods.stk);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !available) return;
    const form = new FormData(event.currentTarget);
    const push = picked === "stk";
    setBusy(true);
    setError("");
    try {
      const result = await write<{ reference: string; status: string }>(push ? "billing/me/stk/" : "billing/me/mpesa-till/",
        { ...selection, ...available, ...(push ? { phone: String(form.get("phone")).replace(/[ +()-]/g, "").replace(/^0/, "254") } : { reference: form.get("reference") }) },
        "POST", email);
      if (push) { setSentPrompt(true); onPush(result.status); }
      else onSubmitted(result.reference);
    } catch (failure) {
      if (!(failure instanceof ApiError) || failure.status >= 500) onUncertain();
      else setError(errorMessage(failure));
    }
    finally { setBusy(false); }
  }
  function number(label: string, value: string) {
    return <div className="payment-number"><div><small>{label}</small><strong>{value}</strong></div>
      <button type="button" aria-label={`Copy ${label}`} onClick={async () => {
        try { await navigator.clipboard.writeText(value); setCopied(label); }
        catch { setError("Select the number and copy it manually."); }
      }}>{copied === label ? <CheckCircle2 size={18} /> : <Copy size={18} />}</button></div>;
  }
  if (methods.stk_status === "review") return <p role="alert">We couldn’t confirm this payment. Contact support before paying again.</p>;
  if (sentPrompt && methods.stk_status === "confirmed") return <p className="checkout-success" role="status">
    {sandbox ? "Sandbox payment" : "Payment"} confirmed. <Link href="/dashboard?view=billing">View receipt</Link></p>;
  if (processing) return <p role="status">Check your phone for the M-Pesa prompt. Confirm the amount there. We’ll update this card automatically.</p>;
  return <section className="method-picker" aria-label="Payment method">
    {methods.rejection && <p className="field-error" role="alert">Reference declined. {methods.rejection}</p>}
    {methods.stk_status === "confirmed" && <p role="status">Previous M-Pesa payment confirmed. <Link href="/dashboard?view=billing">View receipt</Link></p>}
    {methods.stk_status === "failed" && <p role="alert">Payment cancelled or declined. You can try again.</p>}
    <div className="method-heading"><strong>Payment method</strong>{available && !showMethods &&
      <button type="button" className="text-link" disabled={busy} onClick={() => setExpanded(true)}>Change <ChevronDown size={16} /></button>}</div>
    {showMethods ? <div className="method-options">
      {choices.map(([id, title, hint, Icon]) => {
        const active = !!methods[id];
        return <button key={id} type="button" className={`method-choice option-${id}`} disabled={!active || busy}
          aria-label={title} aria-pressed={active && picked === id}
          onClick={() => { setPicked(id); setExpanded(false); setCopied(""); setError(""); }}>
          <span className="method-icon">{methods.icons?.[id] ? <Image unoptimized width={36} height={36} src={methods.icons[id]} alt="" style={{objectFit:"contain",background:"white",borderRadius:8}} /> : <Icon size={21} aria-hidden />}</span>
          <span><strong>{title}</strong><small>{active ? id === "stk" && sandbox ? "Sandbox test only" : hint : "Unavailable"}</small></span>
          {active ? <ArrowRight size={17} aria-hidden /> : <LockKeyhole size={15} aria-hidden />}
        </button>;
      })}
      {!hasOptions && <p role="status">No payment method available for this selection</p>}
    </div> : Number(available.amount) !== Number(amount) ? <p role="alert">The price has changed. Reload before paying.</p> :
      <form className="method-detail" key={JSON.stringify(available)} onSubmit={submit}>
        <div className="payment-due"><strong>{selected?.[1]}</strong><strong>{membershipAmount(available)}</strong></div>
        {"till" in available && <>{number("Till number", String(available.till))}<p>In M-Pesa, select Buy Goods and Services. Confirm the recipient and amount before paying.</p></>}
        {"paybill" in available && <>{number("PayBill business number", String(available.paybill))}
          {number((available as BankPayBill).account.endsWith("#") ? "Account shortcode" : "Account number", (available as BankPayBill).account)}
          <p>In M-Pesa, select Pay Bill and enter the account exactly as shown, including any leading zeros or final #.</p></>}
        {"absa_account" in available && "absa_beneficiary" in available && <>
          {number("Absa Bank Kenya · Account number", String(available.absa_account))}
          {number("Account name", String(available.absa_beneficiary))}
          <p>Check the name and send the exact amount in KES. Submit the bank reference below. Membership starts after we verify the deposit.</p>
        </>}
        {"offline" in available && <p className="offline-note">{String(available.offline)}</p>}
        {picked === "stk" ? <label>{sandbox ? "Sandbox phone number" : "M-Pesa phone number"}<input type="tel" inputMode="tel" name="phone" required pattern="(?:0|[+]?254)[17][0-9]{8}" placeholder="2547XXXXXXXX" /></label>
          : <label>{picked === "offline" || picked === "absa" ? "Payment reference" : "M-Pesa transaction code"}
            <input name="reference" required minLength={8} maxLength={20} pattern="[A-Za-z0-9]{8,20}"
              placeholder="8–20 letters or numbers" autoComplete="off" autoCapitalize="characters" spellCheck={false} /></label>}
        {error && <p className="field-error" role="alert">{error}</p>}
        <button className="button pay-agency" disabled={busy || !email}>{busy ? "Sending…" : picked === "stk" ? sandbox ? "Send test prompt" : "Send M-Pesa prompt" :
          picked === "offline" || picked === "absa" ? "Submit reference" : "Send transaction code"}</button>
      </form>}
  </section>;
}
