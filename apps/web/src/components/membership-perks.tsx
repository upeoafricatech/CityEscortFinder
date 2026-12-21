import { ChevronDown, Gem, Medal, Tag } from "lucide-react";
import { tierOptions } from "./tier-icons";
import "./membership-perks.css";

const icons: Readonly<Record<string, typeof Tag>> = {
  regular: Medal,
  vip: tierOptions.vip.icon,
  vvip: tierOptions.vvip.icon,
  "agency-diamond": Gem,
};

export function MembershipTierIcon({ plan }: { plan: string }) {
  const Icon = Object.hasOwn(icons, plan) ? icons[plan] : Tag;
  return <Icon size={21} aria-hidden />;
}

export function MembershipPerks({ bonusDays }: { bonusDays: number }) {
  if (!bonusDays) return null;
  return (
    <details className="membership-perks">
      <summary>See more <ChevronDown size={15} aria-hidden /></summary>
      <p>{bonusDays} free listing days per paid term. Activate them from your dashboard.</p>
    </details>
  );
}
