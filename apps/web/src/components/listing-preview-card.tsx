import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, BadgeCheck, MapPin } from "lucide-react";
import { TierBadge } from "@/components/tier-icons";
import type { DirectoryTier } from "@/lib/api";
import "./listing-preview-card.css";

export function ListingPreviewCard({ name, place, photo, tier, verified, href, age }: {
  name: string; place?: string; photo?: string; tier?: DirectoryTier | "";
  verified?: boolean; href?: string; age?: number | null;
}) {
  const title = age == null ? name : `${name} · ${age}`;
  return (
    <div className="listing-preview">
      <div className="listing-preview-photo" data-tier={tier || undefined}>
        <span aria-hidden>{Array.from(name.trim())[0]?.toUpperCase()}</span>
        {photo && <Image src={photo} alt="" fill unoptimized sizes="(max-width: 620px) 100vw, 320px" />}
        {tier && <div className="listing-preview-tier"><TierBadge tier={tier} /></div>}
      </div>
      <div className="listing-preview-copy">
        <h3>{href ? <Link href={href}>{title}<ArrowUpRight size={16} aria-hidden /></Link> : title}</h3>
        {place && <p><MapPin size={15} aria-hidden />{place}</p>}
        {verified && <p className="listing-preview-verified"><BadgeCheck size={15} aria-hidden />Verified profile</p>}
      </div>
    </div>
  );
}
