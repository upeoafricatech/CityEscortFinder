import { membershipAmount } from "@/lib/membership";
import type { MembershipQuote } from "@/lib/membership-catalog";

export function MembershipTotal({ quote }: { quote: MembershipQuote }) {
  return (
    <section className="panel membership-total" aria-label="Selected membership">
      <h2>{quote.name}</h2>
      <p>{quote.rate.country_name} · {quote.rate.duration_days} days</p>
      <dl><div><dt>Checkout total</dt><dd>{membershipAmount(quote.rate)}</dd></div></dl>
      {quote.rate.offer && quote.rate.base_amount && <p>{quote.rate.offer.percent}% off the regular rate of {membershipAmount({ ...quote.rate, amount: quote.rate.base_amount })}.</p>}
      {quote.preview && <p className="membership-preview">Draft rate shown in the local preview.</p>}
    </section>
  );
}
