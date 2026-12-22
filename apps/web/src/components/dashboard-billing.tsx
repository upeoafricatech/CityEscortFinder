"use client";

import { ArrowLeft, ArrowRight, ChevronDown, Download, ReceiptText } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { errorMessage, request, write, type BillingPreferences, type MembershipReceipt } from "@/lib/api";

type PendingPayment = Pick<MembershipReceipt, "reference" | "plan" | "amount" | "currency"> & { submitted_at: string };
type Prompt = Omit<PendingPayment, "reference"> & { sandbox: boolean; stage: "starting" | "pending" | "review" | "activation" };
type Receipts = { prompts?: Prompt[]; results: MembershipReceipt[]; pending?: PendingPayment[]; next: string | null; previous: string | null };
const receiptDate = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "Africa/Nairobi" });
const receiptAmount = new Intl.NumberFormat("en", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function amountLabel(currency: string, amount: string) {
  return `${currency} ${receiptAmount.format(Number(amount))}`;
}

function ReceiptPrinter({ receipt }: { receipt: MembershipReceipt }) {
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");
  const [attempt, retry] = useState(0);
  const url = `/api/v1/billing/me/receipts/${receipt.id}/png/`;
  return (
    <div className="receipt-printer">
      {state === "failed" ? (
        <button type="button" className="button button-secondary" onClick={() => { setState("loading"); retry(attempt + 1); }}>
          Preview unavailable · Retry
        </button>
      ) : (
        <div className="receipt-slot">
          {state === "loading" && <p role="status">Preparing receipt…</p>}
          {/* Same-origin private image must bypass the Next image cache. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img key={attempt} hidden={state !== "ready"} src={url} alt={`Receipt for ${receipt.reference}, paid by ${receipt.payment_method}`}
            onLoad={() => setState("ready")} onError={() => setState("failed")} />
        </div>
      )}
      <p>Payment acknowledgement only. This is not an eTIMS tax invoice. The QR code contains only the receipt ID.</p>
      {state !== "loading" && <a className="button button-primary billing-download" href={url} download={`receipt-${receipt.id}.png`}>
        <Download size={16} aria-hidden /> Download PNG
      </a>}
    </div>
  );
}

export function DashboardBilling({ accountEmail, membershipLink }: { accountEmail: string; membershipLink: ReactNode }) {
  const [opened, setOpened] = useState<number | null>(null);
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [receipts, setReceipts] = useState<Receipts | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    request<Receipts>(`billing/me/receipts/?page=${page}`, { signal: controller.signal }).then(
      (result) => { if (!controller.signal.aborted) { setReceipts(result); setFailed(false); } },
      () => { if (!controller.signal.aborted) setFailed(true); },
    );
    return () => controller.abort();
  }, [page, retry]);

  useEffect(() => {
    if (!receipts?.prompts?.length && !receipts?.pending?.length) return;
    function refresh() {
      if (!document.hidden) setRetry(value => value + 1);
    }
    const timer = window.setInterval(refresh, 30000);
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("online", refresh);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("online", refresh);
    };
  }, [receipts]);

  function changePage(next: number) {
    setReceipts(null);
    setPage(next);
  }

  return (
    <div className="workspace-billing">
      <header className="billing-heading">
        <h2 className="workspace-section-title" tabIndex={-1} data-page-title="">Billing</h2>
        {membershipLink}
      </header>
      <div className="billing-grid">
        <section className="panel billing-receipts" aria-labelledby="billing-receipts-title">
          {!!receipts?.prompts?.length && <section aria-label="M-Pesa payment status" aria-live="polite">
            <h3>M-Pesa Express</h3>
            <ul className="billing-receipt-list">{receipts.prompts.map(prompt => (
              <li key={prompt.submitted_at}>
                <strong>{prompt.sandbox && "Sandbox · "}{prompt.plan} · {amountLabel(prompt.currency, prompt.amount)}</strong>
                <p>{prompt.stage === "activation" ? "Payment received. Membership activation is pending."
                  : prompt.stage === "review" ? "Your payment is under review." : "Waiting for payment confirmation."}</p>
                <p>Please don’t pay again. <time dateTime={prompt.submitted_at}>{receiptDate.format(new Date(prompt.submitted_at))}</time></p>
              </li>
            ))}</ul>
          </section>}
          {!!receipts?.pending?.length && <section aria-label="Payments awaiting verification">
            <h3>Awaiting payment verification</h3>
            <p>We’ll issue a receipt once we match your payment. You can leave this page.</p>
            <ul className="billing-receipt-list">{receipts.pending.map((payment) => (
              <li key={payment.reference}>
                <strong>{payment.plan} · {amountLabel(payment.currency, payment.amount)}</strong>
                <p>{payment.reference} · <time dateTime={payment.submitted_at}>{receiptDate.format(new Date(payment.submitted_at))}</time></p>
              </li>
            ))}</ul>
          </section>}
          <h3 id="billing-receipts-title"><ReceiptText size={19} aria-hidden /> Receipts</h3>
          {failed ? (
            <div className="billing-state">
              <p role="alert">Your receipts couldn’t load.</p>
              <button className="button button-secondary" onClick={() => { setFailed(false); setRetry(retry + 1); }}>Try again</button>
            </div>
          ) : !receipts ? <p role="status">Loading receipts…</p> : receipts.results.length ? (
            <>
              <ul className="billing-receipt-list">
                {receipts.results.map((receipt) => (
                  <li key={receipt.id}>
                    <details name="billing-receipt" onToggle={(event) => {
                      const open = event.currentTarget.open;
                      setOpened((current) => open ? receipt.id : current === receipt.id ? null : current);
                    }}>
                      <summary>
                        <span><strong>{receipt.plan || "Membership"}</strong><time dateTime={receipt.paid_at}>{receiptDate.format(new Date(receipt.paid_at))}</time></span>
                        <strong>{amountLabel(receipt.currency, receipt.amount)}</strong>
                        <ChevronDown size={16} aria-hidden />
                      </summary>
                      <dl>
                        <div><dt>Reference</dt><dd>{receipt.reference}</dd></div>
                        <div><dt>Method</dt><dd>{receipt.payment_method}</dd></div>
                        <div><dt>Market</dt><dd>{receipt.country}</dd></div>
                        <div><dt>Membership term</dt><dd>{receipt.term_days} days</dd></div>
                        {receipt.refunded_at && <div><dt>Refund</dt><dd>{amountLabel(receipt.currency, receipt.refunded_amount)} · {receiptDate.format(new Date(receipt.refunded_at))}</dd></div>}
                      </dl>
                      {opened === receipt.id && <ReceiptPrinter receipt={receipt} />}
                    </details>
                  </li>
                ))}
              </ul>
              {(receipts.previous || receipts.next) && <nav className="billing-pagination" aria-label="Receipt pages">
                <button className="button button-secondary" type="button" disabled={!receipts.previous} onClick={() => changePage(page - 1)}><ArrowLeft size={15} aria-hidden /> Previous</button>
                <button className="button button-secondary" type="button" disabled={!receipts.next} onClick={() => changePage(page + 1)}>Next <ArrowRight size={15} aria-hidden /></button>
              </nav>}
            </>
          ) : <p>Your receipts will appear here after a membership payment is confirmed.</p>}
        </section>
        <CheckoutPreferencesForm accountEmail={accountEmail} />
      </div>
    </div>
  );
}

function CheckoutPreferencesForm({ accountEmail }: { accountEmail: string }) {
  const [preferences, setPreferences] = useState<BillingPreferences | null>(null);
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ text: string; error?: boolean } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    request<BillingPreferences>("billing/me/preferences/", { signal: controller.signal }).then(
      (result) => { if (!controller.signal.aborted) setPreferences(result); },
      () => { if (!controller.signal.aborted) setFailed(true); },
    );
    return () => controller.abort();
  }, [retry]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setSaving(true);
    setFeedback(null);
    try {
      setPreferences(await write<BillingPreferences>("billing/me/preferences/", fields, "PUT", accountEmail));
      setFeedback({ text: "Checkout preferences saved." });
    } catch (error) {
      setFeedback({ text: errorMessage(error), error: true });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="panel billing-preferences" aria-labelledby="billing-preferences-title">
      <h3 id="billing-preferences-title">Checkout preferences</h3>
      {failed ? (
        <div className="billing-state">
          <p role="alert">Your checkout preferences couldn’t load.</p>
          <button className="button button-secondary" onClick={() => { setFailed(false); setRetry(retry + 1); }}>Try again</button>
        </div>
      ) : preferences ? (
        <form className="billing-form" onSubmit={save}>
          <label>Billing name<input name="billing_name" autoComplete="name" maxLength={120} value={preferences.billing_name} onChange={(event) => setPreferences({ ...preferences, billing_name: event.target.value })} disabled={saving} /></label>
          <label>Receipt email<input name="receipt_email" type="email" autoComplete="email" maxLength={254} placeholder={accountEmail} value={preferences.receipt_email} onChange={(event) => setPreferences({ ...preferences, receipt_email: event.target.value })} disabled={saving} aria-describedby="receipt-email-help" /></label>
          <p id="receipt-email-help">Leave this blank to use your account email at checkout.</p>
          <button className="button button-primary" disabled={saving}>{saving ? "Saving…" : "Save preferences"}</button>
          {feedback && <p role={feedback.error ? "alert" : "status"} className={feedback.error ? "field-error" : "success-text"}>{feedback.text}</p>}
        </form>
      ) : <p role="status">Loading checkout preferences…</p>}
    </section>
  );
}
