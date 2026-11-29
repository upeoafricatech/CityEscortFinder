import "server-only";
import type { MembershipPlan } from "@/lib/api";
import type { MembershipSelection } from "@/lib/membership";
import { publicRead, readPricingPreview } from "@/lib/public-api";

export async function readMembershipCatalog() {
  const [published, draft] = await Promise.all([
    publicRead<MembershipPlan[]>("pricing/").catch(() => null),
    readPricingPreview<MembershipPlan[]>().catch(() => null),
  ]);
  return draft?.length ? { plans: draft, preview: true } : { plans: published, preview: false };
}

export async function readMembershipQuote(selection: MembershipSelection) {
  const { plans, preview } = await readMembershipCatalog();
  const plan = plans?.find(({ slug }) => slug === selection.plan);
  const rate = plan?.rates.find(({ country, duration_days }) => country === selection.country && duration_days === selection.days);
  return plan && rate ? { name: plan.name, audience: plan.audience, rate, preview } : null;
}

export type MembershipQuote = NonNullable<Awaited<ReturnType<typeof readMembershipQuote>>>;
