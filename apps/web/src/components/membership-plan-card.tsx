import type { ReactNode } from "react";
import { Check } from "lucide-react";
import type { MembershipPlan, MembershipRate } from "@/lib/api";
import { membershipAmount, membershipBenefits } from "@/lib/membership";
import { MembershipPerks, MembershipTierIcon } from "./membership-perks";
import "./membership-plan-card.css";

export function MembershipPlanCard({ plan, rate, preview, selected = false, heading: Heading = "h2", children }: {
  plan: MembershipPlan;
  rate: MembershipRate;
  preview: boolean;
  selected?: boolean;
  heading?: "h2" | "h3";
  children: ReactNode;
}) {
  const popular = plan.slug === "vip" && plan.featured;
  return (
    <article className="onboarding-plan-card" data-plan={plan.slug} data-selected={selected} data-featured={popular}>
      <div className="onboarding-plan-heading">
        <Heading><MembershipTierIcon plan={plan.slug} /> {plan.name}</Heading>
        {popular && <span>Most popular</span>}
      </div>
      <p className="onboarding-plan-price"><strong>{membershipAmount(rate)}</strong> <span>/ {rate.duration_days} days</span></p>
      <p>{plan.summary}</p>
      {children}
      <ul aria-label={`Included with ${plan.name}`}>
        {membershipBenefits(plan.slug, plan.audience === "organisation").map((benefit) => (
          <li key={benefit}><Check size={15} aria-hidden />{benefit}</li>
        ))}
      </ul>
      <MembershipPerks plan={plan.slug} preview={preview} bonusDays={plan.bonus_days ?? 0} />
    </article>
  );
}
