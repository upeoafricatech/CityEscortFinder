import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, BadgeCheck, MapPin, Phone } from "lucide-react";
import { TierBadge } from "@/components/tier-icons";
import type { DirectoryTier } from "@/lib/api";
import { profileWhatsApp } from "@/lib/profile-whatsapp";
import { WhatsAppIcon } from "@/components/whatsapp-icon";
import "./listing-preview-card.css";

export function ListingPreviewCard({ name, place, photo, tier, verified, href, age, phone }: {
  name: string; place?: string; photo?: string; tier?: DirectoryTier | "";
  verified?: boolean; href?: string; age?: number | null; phone?: string | null;
}) {
  const title = age == null ? name : `${name} · ${age}`;
  const digits = phone?.replace(/\D/g, "");
  const contact = digits && /^[1-9]\d{6,14}$/.test(digits) ? digits : null;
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
        {contact && <div className="listing-preview-contact">
          <a href={profileWhatsApp(contact, name)} rel="noreferrer" aria-label={`WhatsApp ${phone}`}>
            <WhatsAppIcon />
          </a>
          <a href={`tel:+${contact}`} aria-label={`Call ${phone}`}><Phone size={17} aria-hidden /></a>
          <span>{phone}</span>
        </div>}
        {verified && <p className="listing-preview-verified"><BadgeCheck size={15} aria-hidden />Verified profile</p>}
      </div>
    </div>
  );
}
