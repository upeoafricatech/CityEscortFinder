import type { Metadata } from "next";
import Link from "next/link";
import { CheckoutAccess } from "@/components/checkout-access";
import { MembershipTotal } from "@/components/membership-total";
import { readMembershipSelection } from "@/lib/membership";
import { readMembershipQuote } from "@/lib/membership-catalog";
import "./checkout.css";

export const metadata: Metadata = { title: "Review membership", robots: { index: false, follow: false } };

export default async function CheckoutPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const selection = readMembershipSelection(params);
  const quote = selection ? await readMembershipQuote(selection) : null;
  return (
    <section className="wrap page form-page">
      <header className="page-heading"><h1>Review membership</h1></header>
      {selection && quote ? (
        <div className="checkout-review">
          <MembershipTotal quote={quote} />
          <section className="panel checkout-payment" aria-labelledby="checkout-payment-title">
            <h2 id="checkout-payment-title">Payment</h2>
            <CheckoutAccess selection={selection} quotedAmount={quote.rate.amount} offerEndsAt={quote.rate.offer?.ends_at} agency={quote.audience === "organisation"} fromOnboarding={params.from === "onboarding"} />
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
