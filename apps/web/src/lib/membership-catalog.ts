import "server-only";
import type { MembershipPlan } from "@/lib/api";
import { findMembershipOffer, type MembershipSelection } from "@/lib/membership";
import { publicRead, readPricingPreview } from "@/lib/public-api";

export async function readMembershipCatalog() {
  // Retry only this read. A transient failure must never resubmit a payment.
  const published = await publicRead<MembershipPlan[]>("pricing/")
    .catch(() => publicRead<MembershipPlan[]>("pricing/"))
    .catch(() => null);
  if (published?.length) return { plans: published, preview: false };
  const draft = await readPricingPreview<MembershipPlan[]>().catch(() => null);
  return draft?.length ? { plans: draft, preview: true } : { plans: published, preview: false };
}

export async function readMembershipQuote(selection: MembershipSelection) {
  const { plans, preview } = await readMembershipCatalog();
  const offer = findMembershipOffer(plans ?? [], selection);
  return offer ? { name: offer.plan.name, audience: offer.plan.audience, rate: offer.rate, preview } : null;
}

export type MembershipQuote = NonNullable<Awaited<ReturnType<typeof readMembershipQuote>>>;
