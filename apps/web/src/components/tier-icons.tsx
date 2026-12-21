import { Crown, Award, UsersRound } from "lucide-react";
import type { DirectoryTier } from "@/lib/api";

export const tierOptions = {
  vip: { label: "VIP", icon: Crown },
  vvip: { label: "VVIP", icon: Award },
} satisfies Record<DirectoryTier, { label: string; icon: typeof Crown }>;

export function TierBadge({ tier }: { tier: DirectoryTier }) {
  const { label, icon: Icon } = tierOptions[tier];
  return <span className="tier-badge" data-tier={tier}><Icon size={15} aria-hidden data-tier-icon={tier} />{label}</span>;
}

export { UsersRound as DirectoryIcon };
