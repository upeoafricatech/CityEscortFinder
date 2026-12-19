"use client";

import { useEffect, useState } from "react";
import { Tag } from "lucide-react";
import type { MembershipPlan } from "@/lib/api";

export function useOfferClock(plans: MembershipPlan[], tick: boolean) {
  const [now, setNow] = useState(0);
  const nextEnd = Math.min(...plans.flatMap(({ rates }) => rates.flatMap(({ offer }) =>
    offer && Date.parse(offer.ends_at) > now ? [Date.parse(offer.ends_at)] : [])));
  useEffect(() => {
    if (!Number.isFinite(nextEnd)) return;
    const delay = Math.max(0, nextEnd - Date.now());
    const timer = window.setTimeout(() => setNow(Date.now()), tick ? Math.min(delay, 1000) : Math.min(delay, 2_147_483_647));
    return () => window.clearTimeout(timer);
  }, [nextEnd, now, tick]);
  return now;
}

function countdown(end: string, now: number) {
  const seconds = Math.max(0, Math.ceil((Date.parse(end) - now) / 1000));
  const days = Math.floor(seconds / 86400);
  const clock = [Math.floor(seconds / 3600) % 24, Math.floor(seconds / 60) % 60, seconds % 60]
    .map((value) => String(value).padStart(2, "0")).join(":");
  return `${days ? `${days}d ` : ""}${clock}`;
}

export function PricingOfferBanner({ plans }: { plans: MembershipPlan[] }) {
  const now = useOfferClock(plans, true);
  const offers = plans.flatMap((plan) => {
    const rates = plan.rates.filter(({ offer }) => offer && Date.parse(offer.ends_at) > now);
    const offer = rates[0]?.offer;
    return offer ? [{ plan, offer, markets: [...new Set(rates.map(({ country_name }) => country_name))] }] : [];
  });
  if (!offers.length) return null;
  return (
    <aside className="pricing-offer-banner" aria-label="Limited-time pricing offers">
      <div className="wrap">
        {offers.map(({ plan, offer, markets }) => (
          <div className="pricing-offer-line" key={plan.slug}>
            <Tag size={19} aria-hidden />
            <p><strong>{offer.title || plan.name}</strong><span>{offer.percent}% off {offer.title ? plan.name : ""} · {markets.join(", ")}</span></p>
            <time dateTime={offer.ends_at}>{now ? `Ends in ${countdown(offer.ends_at, now)}` : "Limited time"}</time>
            <a href="#advertising-plans">See plans</a>
          </div>
        ))}
      </div>
    </aside>
  );
}
