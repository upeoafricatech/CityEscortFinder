import type { Metadata } from "next";
import Link from "next/link";
import { CheckoutAccess } from "@/components/checkout-access";
import { MembershipTotal } from "@/components/membership-total";
import { readMembershipSelection } from "@/lib/membership";
import { readMembershipQuote } from "@/lib/membership-catalog";

export const metadata: Metadata = { title: "Review membership", robots: { index: false, follow: false } };

export default async function CheckoutPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const selection = readMembershipSelection(await searchParams);
  const quote = selection ? await readMembershipQuote(selection) : null;
  return (
    <section className="wrap page form-page">
      <header className="page-heading"><h1>Review membership</h1></header>
      {selection && quote ? (
        <>
          <MembershipTotal quote={quote} />
          <div className="panel"><CheckoutAccess selection={selection} agency={quote.audience === "organisation"} /></div>
        </>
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
