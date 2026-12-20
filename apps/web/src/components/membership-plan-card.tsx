import type { ReactNode } from "react";
import { Check } from "lucide-react";
import type { MembershipPlan, MembershipRate } from "@/lib/api";
import { membershipAmount, membershipBenefits } from "@/lib/membership";
import { MembershipPerks, MembershipTierIcon } from "./membership-perks";
import "./membership-plan-card.css";

export function AgencyRosterNote() {
  return (
    <aside className="agency-roster-note">
      <strong>More than 10 escorts?</strong>
      <span>Enter your total roster size on the <b>Choose a plan</b> step during setup to request a custom quote before publication.</span>
    </aside>
  );
}

export function MembershipPlanCard({ plan, rate, selected = false, heading: Heading = "h2", roster, children }: {
  plan: MembershipPlan;
  rate: MembershipRate;
  selected?: boolean;
  heading?: "h2" | "h3";
  roster?: ReactNode;
  children: ReactNode;
}) {
  const popular = plan.featured;
  const icon = plan.audience === "organisation" ? "agency-diamond" : plan.directory_tier || plan.slug;
  const features = plan.features ?? membershipBenefits(plan.slug, plan.audience === "organisation");
  return (
    <article className="onboarding-plan-card" data-plan={plan.slug} data-accent={plan.accent || undefined} data-selected={selected} data-featured={popular}>
      <div className="onboarding-plan-heading">
        <Heading><MembershipTierIcon plan={icon} /> {plan.name}</Heading>
        {popular && <span>Most popular</span>}
      </div>
      <p className="onboarding-plan-price">{rate.offer && rate.base_amount && <del>{membershipAmount({ ...rate, amount: rate.base_amount })}</del>}
        <strong>{membershipAmount(rate)}</strong> <span>/ {rate.duration_days} days</span></p>
      <p>{plan.summary}</p>
      {children}
      {features.length > 0 && <ul aria-label={`Included with ${plan.name}`}>
        {features.map((benefit) => (
          <li key={benefit}><Check size={15} aria-hidden />{benefit}</li>
        ))}
      </ul>}
      {plan.audience === "organisation" ? (roster ?? <AgencyRosterNote />) : <MembershipPerks bonusDays={plan.bonus_days ?? 0} />}
    </article>
  );
}
