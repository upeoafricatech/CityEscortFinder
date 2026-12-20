import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Gem, UsersRound } from "lucide-react";
import { CheckoutAccess } from "@/components/checkout-access";
import { MembershipTotal } from "@/components/membership-total";
import { membershipAmount, membershipHref, readMembershipSelection } from "@/lib/membership";
import { readMembershipQuote } from "@/lib/membership-catalog";
import "./checkout.css";

export const metadata: Metadata = { title: "Review membership", robots: { index: false, follow: false } };

export default async function CheckoutPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const selection = readMembershipSelection(params);
  const quote = selection ? await readMembershipQuote(selection) : null;
  const paymentStep = params.step === "payment";
  if (selection && quote?.audience === "organisation") return (
    <section className="wrap agency-checkout">
      <Link className="checkout-back" href={paymentStep ? membershipHref("/checkout", selection) : "/pricing"}>
        <ArrowLeft size={17} aria-hidden /> {paymentStep ? "Review membership" : "Pricing"}
      </Link>
      <h1>{paymentStep ? "Choose payment method" : "Agency checkout"}</h1>
      <div className="agency-checkout-grid">
        <section className="diamond-summary" aria-label="Selected membership">
          <div className="diamond-heading">
            <Gem size={32} aria-hidden />
            <div><h2>{quote.name}</h2><p>{quote.rate.country_name} · {quote.rate.duration_days} days</p></div>
          </div>
          <dl>
            <div><dt>Agency listing</dt><dd>{membershipAmount(quote.rate)}</dd></div>
            <div><dt><UsersRound size={16} aria-hidden /> 10 roster places</dt><dd>Included</dd></div>
            <div><dt>Checkout total</dt><dd>{membershipAmount(quote.rate)}</dd></div>
          </dl>
          {quote.preview && <p>Local preview price</p>}
        </section>
        <CheckoutAccess key={selection.plan + selection.country + paymentStep} paymentStep={paymentStep} selection={selection} quotedAmount={quote.rate.amount}
          offerEndsAt={quote.rate.offer?.ends_at} agency fromOnboarding={params.from === "onboarding"} />
      </div>
    </section>
  );
  return (
    <section className="wrap page form-page">
      <header className="page-heading"><h1>Review membership</h1></header>
      {selection && quote ? (
        <div className="checkout-review">
          <MembershipTotal quote={quote} />
          <section className="panel checkout-payment" aria-labelledby="checkout-payment-title">
            <h2 id="checkout-payment-title">Payment</h2>
            <CheckoutAccess selection={selection} quotedAmount={quote.rate.amount} offerEndsAt={quote.rate.offer?.ends_at} agency={false} fromOnboarding={params.from === "onboarding"} />
          </section>
        </div>
      ) : (
        <div className="empty-state">
          <h2>Choose an available plan</h2>
          <p>See current plans and durations on the pricing page.</p>
          <Link className="button button-primary" href="/pricing">View pricing</Link>
        </div>
      )}
    </section>
  );
}
