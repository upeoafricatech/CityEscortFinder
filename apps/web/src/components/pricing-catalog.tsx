"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, Award, Check, Crown, Gem, Medal, Star, Tag } from "lucide-react";
import type { MembershipPlan, MembershipRate } from "@/lib/api";
import { membershipAmount, membershipHref } from "@/lib/membership";

const planIcons: Readonly<Record<string, typeof Tag>> = {
  regular: Medal,
  prime: Star,
  vip: Crown,
  vvip: Award,
  "agency-diamond": Gem,
};

function Rate({ rate, agency = false }: { rate: MembershipRate; agency?: boolean }) {
  return (
    <p className="pricing-amount">
      <strong>{membershipAmount(rate)}</strong>
      <span>{agency ? "Per agency for " : "For "}{rate.duration_days} days</span>
    </p>
  );
}

function PlanCard({ plan, rate }: { plan: MembershipPlan; rate: MembershipRate }) {
  const Icon = Object.hasOwn(planIcons, plan.slug) ? planIcons[plan.slug] : Tag;
  return (
    <article className="pricing-plan" data-plan={plan.slug} data-featured={plan.featured}>
      <div className="pricing-plan-head">
        <p className="pricing-plan-label">{plan.featured ? "Featured plan" : ""}</p>
        <h3><Icon size={22} aria-hidden /> {plan.name}</h3>
        <Rate rate={rate} />
      </div>
      <div className="pricing-plan-body">
        <p>{plan.summary}</p>
        <ul>
          <li><Check size={16} aria-hidden /> City and neighbourhood listing</li>
          <li><Check size={16} aria-hidden /> Edit your profile in your account</li>
          <li><Check size={16} aria-hidden /> Pause visibility at any time</li>
        </ul>
        <Link className="button pricing-profile-cta" href={membershipHref("/checkout", { plan: plan.slug, country: rate.country, days: rate.duration_days })}>
          Select {plan.name} <ArrowRight size={16} aria-hidden />
        </Link>
      </div>
    </article>
  );
}

function AgencyCard({ plan, rate }: { plan: MembershipPlan; rate: MembershipRate }) {
  return (
    <article className="pricing-agency">
      <div className="pricing-agency-detail">
        <h3><Gem size={26} aria-hidden /> {plan.name}</h3>
        <p>{plan.summary}</p>
        <ul>
          <li><Check size={17} aria-hidden /> One business listing in the Agencies directory</li>
          <li><Check size={17} aria-hidden /> Your agency name, city and public description</li>
          <li><Check size={17} aria-hidden /> A link to your business website, if you provide one</li>
        </ul>
      </div>
      <div className="pricing-agency-rate">
        <Rate rate={rate} agency />
        <Link className="button pricing-agency-cta" href={membershipHref("/checkout", { plan: plan.slug, country: rate.country, days: rate.duration_days })}>
          Select {plan.name} <ArrowRight size={16} aria-hidden />
        </Link>
      </div>
    </article>
  );
}

export function PricingCatalog({ plans, preview }: { plans: MembershipPlan[]; preview: boolean }) {
  const rates = plans.flatMap((plan) => plan.rates);
  const countries = [...new Map(rates.map((rate) => [rate.country, rate.country_name])).entries()]
    .sort((a, b) => a[1].localeCompare(b[1]));
  const [country, setCountry] = useState(countries.find(([code]) => code === "KE")?.[0] ?? countries[0]?.[0] ?? "");
  const [chosenDuration, setDuration] = useState<number | null>(null);
  const countryOptions = plans.flatMap((plan) => {
    const available = plan.rates.filter((rate) => rate.country === country);
    return available.length ? [{ plan, available }] : [];
  });
  const individual = countryOptions.filter(({ plan }) => plan.audience === "individual");
  const agency = countryOptions.filter(({ plan }) => plan.audience === "organisation");
  const durations = [...new Set(individual.flatMap(({ available }) => available.map((rate) => rate.duration_days)))].sort((a, b) => a - b);
  const duration = chosenDuration && durations.includes(chosenDuration) ? chosenDuration : durations[0];

  return (
    <>
      <div className="pricing-toolbar">
        {countries.length > 1 && (
          <label>Country <select value={country} onChange={(event) => setCountry(event.target.value)}>
            {countries.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
          </select></label>
        )}
        {durations.length > 0 && (
          <div className="pricing-duration" role="group" aria-label="Listing duration">
            {durations.map((days) => (
              <button type="button" key={days} aria-pressed={duration === days} onClick={() => setDuration(days)}>{days} days</button>
            ))}
          </div>
        )}
      </div>
      {individual.length > 0 && (
        <section className="pricing-category" aria-labelledby="individual-pricing">
          <h2 id="individual-pricing" className="pricing-category-label">Individual plans</h2>
          <div className="pricing-grid" aria-live="polite">
            {individual.flatMap(({ plan, available }) => {
              const rate = available.find((item) => item.duration_days === duration);
              return rate ? [<PlanCard key={plan.slug} plan={plan} rate={rate} />] : [];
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
      <p className="pricing-market">{countries.find(([code]) => code === country)?.[1]} pricing{preview ? " · Local preview for owner review" : ""}</p>
    </>
  );
}
