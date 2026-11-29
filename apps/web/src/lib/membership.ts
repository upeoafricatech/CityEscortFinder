import type { MembershipRate } from "@/lib/api";

export type MembershipSelection = { plan: string; country: string; days: number };

export function readMembershipSelection(params: Record<string, string | string[] | undefined>): MembershipSelection | null {
  const { plan, country, days } = params;
  if (typeof plan !== "string" || !/^[a-z0-9_-]{1,50}$/.test(plan)) return null;
  if (typeof country !== "string" || !/^[A-Z]{2}$/.test(country)) return null;
  if (typeof days !== "string" || !/^[1-9]\d{0,8}$/.test(days)) return null;
  return { plan, country, days: Number(days) };
}

export function membershipHref(path: "/checkout" | "/auth/login" | "/auth/register", selection: MembershipSelection) {
  const params = new URLSearchParams({ plan: selection.plan, country: selection.country, days: String(selection.days) });
  return `${path}?${params}`;
}

export function membershipAmount(rate: MembershipRate) {
  return `${rate.currency} ${Number(rate.amount).toLocaleString("en-KE", { maximumFractionDigits: 2 })}`;
}
