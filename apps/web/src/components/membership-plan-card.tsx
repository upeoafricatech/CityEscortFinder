import type { ReactNode } from "react";
import { Check } from "lucide-react";
import type { MembershipPlan, MembershipRate } from "@/lib/api";
import { membershipAmount, membershipBenefits } from "@/lib/membership";
import { MembershipPerks, MembershipTierIcon } from "./membership-perks";
import "./membership-plan-card.css";

export function MembershipPlanCard({ plan, rate, selected = false, heading: Heading = "h2", children }: {
  plan: MembershipPlan;
  rate: MembershipRate;
  selected?: boolean;
  heading?: "h2" | "h3";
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
      <MembershipPerks bonusDays={plan.bonus_days ?? 0} />
    </article>
  );
}
