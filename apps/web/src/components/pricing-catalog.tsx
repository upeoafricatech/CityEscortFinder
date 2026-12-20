"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, Check, Gem } from "lucide-react";
import type { MembershipPlan, MembershipRate } from "@/lib/api";
import { catalogMarkets, membershipAmount, membershipBenefits, membershipHref } from "@/lib/membership";
import { MembershipOptions } from "./membership-options";
import { AgencyRosterNote, MembershipPlanCard } from "./membership-plan-card";
import { useOfferClock } from "./pricing-offers";

function PlanLink({ plan, rate }: { plan: MembershipPlan; rate: MembershipRate }) {
  return (
    <MembershipPlanCard plan={plan} rate={rate} heading="h3">
      <Link className="onboarding-plan-choice" href={membershipHref("/checkout", { plan: plan.slug, country: rate.country, days: rate.duration_days })}>
        Select {plan.name} <ArrowRight size={16} aria-hidden />
      </Link>
    </MembershipPlanCard>
  );
}

function AgencyCard({ plan, rate }: { plan: MembershipPlan; rate: MembershipRate }) {
  return (
    <article className="pricing-agency" data-accent={plan.accent || undefined}>
      <div className="pricing-agency-detail">
        <h3><Gem size={26} aria-hidden /> {plan.name}</h3>
        <p>{plan.summary}</p>
        <ul>
          {(plan.features ?? membershipBenefits(plan.slug, true)).map((benefit) => <li key={benefit}><Check size={17} aria-hidden /> {benefit}</li>)}
        </ul>
        <AgencyRosterNote />
      </div>
      <div className="pricing-agency-rate">
        <p className="pricing-amount">
          {rate.offer && rate.base_amount && <del>{membershipAmount({ ...rate, amount: rate.base_amount })}</del>}
          <strong>{membershipAmount(rate)}</strong>
          <span>Per agency · {rate.duration_days} days</span>
        </p>
        <Link className="button pricing-agency-cta" href={membershipHref("/checkout", { plan: plan.slug, country: rate.country, days: rate.duration_days })}>
          Select {plan.name} <ArrowRight size={16} aria-hidden />
        </Link>
      </div>
    </article>
  );
}

export function PricingCatalog({ plans, preview }: { plans: MembershipPlan[]; preview: boolean }) {
  const rates = plans.flatMap((plan) => plan.rates);
  const [country, setCountry] = useState(rates.some((rate) => rate.country === "KE") ? "KE" : rates[0]?.country ?? "KE");
  const [chosenDuration, setDuration] = useState<number | null>(null);
  const markets = catalogMarkets(plans);
  const now = useOfferClock(plans, false);
  const marketName = markets.find(({ code }) => code === country)?.name ?? country;
  const countryOptions = plans.flatMap((plan) => {
    const available = plan.rates.filter((rate) => rate.country === country).map((rate) =>
      rate.offer && rate.base_amount && now >= Date.parse(rate.offer.ends_at)
        ? { ...rate, amount: rate.base_amount, offer: null }
        : rate);
    return available.length ? [{ plan, available }] : [];
  });
  const individual = countryOptions.filter(({ plan }) => plan.audience === "individual");
  const agency = countryOptions.filter(({ plan }) => plan.audience === "organisation");
  const durations = [...new Set(individual.flatMap(({ available }) => available.map((rate) => rate.duration_days)))].sort((a, b) => a - b);
  const duration = chosenDuration && durations.includes(chosenDuration) ? chosenDuration : durations[0];

  return (
    <>
      <div className="pricing-toolbar">
        <MembershipOptions markets={markets} market={country} onMarket={setCountry} durations={durations} duration={duration} onDuration={setDuration} />
      </div>
      {!countryOptions.length && <p className="pricing-market" role="status">Advertising rates for {marketName} are coming soon.</p>}
      {individual.length > 0 && (
        <section className="pricing-category" aria-labelledby="individual-pricing">
          <h2 id="individual-pricing" className="pricing-category-label">Individual plans</h2>
          <div className="onboarding-plan-grid" aria-live="polite">
            {individual.flatMap(({ plan, available }) => {
              const rate = available.find((item) => item.duration_days === duration);
              return rate ? [<PlanLink key={plan.slug} plan={plan} rate={rate} />] : [];
            })}
          </div>
        </section>
      )}
      {agency.length > 0 && (
        <section className="pricing-category" aria-labelledby="agency-pricing">
          <h2 id="agency-pricing" className="pricing-agency-label">Agency plans</h2>
          {agency.flatMap(({ plan, available }) => [...available]
            .sort((left, right) => left.duration_days - right.duration_days)
            .map((rate) => <AgencyCard key={`${plan.slug}-${rate.duration_days}`} plan={plan} rate={rate} />))}
        </section>
      )}
      {countryOptions.length > 0 && <p className="pricing-market">{marketName} pricing{preview ? " · Local preview" : ""}</p>}
    </>
  );
}
