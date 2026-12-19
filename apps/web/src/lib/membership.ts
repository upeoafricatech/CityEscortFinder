import type { MembershipPlan, MembershipRate } from "@/lib/api";

export type MembershipSelection = { plan: string; country: string; days: number };

export function findMembershipOffer(plans: MembershipPlan[], selection: MembershipSelection) {
  const plan = plans.find(({ slug }) => slug === selection.plan);
  const rate = plan?.rates.find(({ country, duration_days }) => country === selection.country && duration_days === selection.days);
  return plan && rate ? { plan, rate } : null;
}

export const membershipMarkets = [
  { code: "KE", name: "Kenya", currency: "KSh" },
  { code: "UG", name: "Uganda", currency: "UGX" },
  { code: "TZ", name: "Tanzania", currency: "TSh" },
  { code: "ZA", name: "South Africa", currency: "Rand" },
] as const;

export function catalogMarkets(plans: MembershipPlan[]) {
  const markets = new Map<string, { code: string; name: string; currency: string }>(
    membershipMarkets.map((market) => [market.code, market]),
  );
  for (const { rates } of plans) {
    for (const rate of rates) {
      if (!markets.has(rate.country)) markets.set(rate.country, { code: rate.country, name: rate.country_name, currency: rate.currency });
    }
  }
  return [...markets.values()];
}

export function membershipBenefits(plan: string, agency = false) {
  if (agency) return ["One business listing in the Agencies directory", "Agency description and location", "Optional business website link"];
  const placement: Record<string, string> = {
    regular: "Standard city directory placement",
    vip: "VIP directory and homepage priority",
    vvip: "VVIP directory and placement above VIP",
  };
  return [placement[plan] ?? "City directory listing", "Edit your profile from your account", "Pause visibility at any time"];
}

export function readMembershipSelection(params: Record<string, string | string[] | undefined>): MembershipSelection | null {
  const { plan, country, days } = params;
  if (typeof plan !== "string" || !/^[a-z0-9_-]{1,50}$/.test(plan)) return null;
  if (typeof country !== "string" || !/^[A-Z]{2}$/.test(country)) return null;
  if (typeof days !== "string" || !/^[1-9]\d{0,8}$/.test(days)) return null;
  return { plan, country, days: Number(days) };
}

export function membershipHref(path: "/checkout" | "/onboarding" | "/auth/login" | "/auth/register", selection: MembershipSelection) {
  const params = new URLSearchParams({ plan: selection.plan, country: selection.country, days: String(selection.days) });
  return `${path}?${params}`;
}

export function membershipAmount(rate: Pick<MembershipRate, "currency" | "amount">) {
  return `${rate.currency} ${Number(rate.amount).toLocaleString("en-KE", { maximumFractionDigits: 2 })}`;
}
