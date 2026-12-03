import { Award, ChevronDown, Crown, Gem, Medal, Tag } from "lucide-react";
import "./membership-perks.css";

const icons: Readonly<Record<string, typeof Tag>> = {
  regular: Medal,
  vip: Crown,
  vvip: Award,
  "agency-diamond": Gem,
};

export function MembershipTierIcon({ plan }: { plan: string }) {
  const Icon = Object.hasOwn(icons, plan) ? icons[plan] : Tag;
  return <Icon size={21} aria-hidden />;
}

export function MembershipPerks({ plan, preview }: { plan: string; preview: boolean }) {
  if (plan !== "vip" && plan !== "vvip") return null;
  return (
    <details className="membership-perks">
      <summary>See more <ChevronDown size={15} aria-hidden /></summary>
      <p className="membership-perks-label">Planned benefits</p>
      <ul>
        <li>{plan === "vip" ? 3 : 5} free listing days after the paid term</li>
        <li>Boosted promotion on participating platforms</li>
        <li>Early access to beta features</li>
        <li>Listing performance metrics</li>
      </ul>
      {preview && <p className="membership-perks-label">Escrow access under review</p>}
    </details>
  );
}
