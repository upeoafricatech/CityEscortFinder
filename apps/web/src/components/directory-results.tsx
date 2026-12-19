import Image from "next/image";
import Link from "next/link";
import { BadgeCheck, MapPin, Play, Search } from "lucide-react";
import { CallIcon } from "@/components/call-icon";
import { TierBadge } from "@/components/tier-icons";
import type { ProfilePage, PublicProfile } from "@/lib/api";
import { publicProfileHref } from "@/lib/profile-links";

const countryNames = new Intl.DisplayNames(["en"], { type: "region" });

export function ProfileCards({ profiles }: { profiles: PublicProfile[] }) {
  return (
    <div className="directory-cards">
      {profiles.map((profile) => {
        const href = publicProfileHref(profile);
        const name = profile.display_name;
        const badgeTier = profile.badge_tier ?? profile.directory_tier;
        const country = countryNames.of(profile.city.country) ?? profile.city.country;
        const shortPlace = [profile.area?.name, profile.city.name].filter(Boolean).join(", ");
        const place = [profile.area?.name, profile.area?.parent_name, profile.city.name, country].filter(Boolean).join(", ");

        return <article className="public-directory-card" key={profile.id}>
          <Link prefetch={false} className="public-directory-card-media" href={profile.has_video ? `${href}#profile-videos` : href}
            aria-label={profile.has_video ? `Watch videos from ${name}` : `View ${name}’s profile`}>
            {profile.card_photo_id ? <Image src={`/api/v1/photos/${profile.card_photo_id}/file/`} alt="" fill unoptimized
              sizes="(max-width: 640px) 50vw, (max-width: 960px) 33vw, 260px" /> :
              <span className="public-directory-card-initial" aria-hidden>{Array.from(name.trim())[0]?.toUpperCase()}</span>}
            {profile.has_video && <span className="public-directory-card-play"><Play fill="currentColor" aria-hidden /></span>}
            {badgeTier && <span className="public-directory-card-badges"><TierBadge tier={badgeTier} /></span>}
          </Link>
          <div className="public-directory-card-info">
            <h3>
              <Link prefetch={false} href={href}>{name}</Link>{"\u00a0"}
              <BadgeCheck className="public-directory-card-check" size={16} role="img" aria-label="Verified listing" />
            </h3>
            <p><MapPin size={15} aria-hidden /><span className="full-place">{place}</span>
              <span className="short-place" title={place}>{shortPlace}</span></p>
            {profile.contact_phone && <a className="public-directory-card-call" href={`tel:${profile.contact_phone}`}>
              <CallIcon size={17} />{profile.contact_phone}
            </a>}
          </div>
        </article>;
      })}
    </div>
  );
}

export function EmptyDirectory({ profiles, filtered, missingPage, unavailable }: {
  profiles: ProfilePage | null; filtered: boolean; missingPage?: boolean; unavailable?: boolean;
}) {
  const heading = unavailable ? "Directory temporarily unavailable" : missingPage ? "Page unavailable" : "No public profiles found";
  const description = unavailable ? "Try again in a moment."
    : filtered ? "Try a broader location or clear your search."
    : "Approved profiles will appear here as they become available.";
  if (profiles?.results.length) return null;
  return (
    <div className="directory-empty">
      <span className="filter-symbol"><Search size={21} aria-hidden /></span>
      <div><h3>{heading}</h3><p>{description}</p></div>
      {filtered || missingPage ? <Link className="button button-secondary" href="/escorts">Clear filters</Link> : null}
    </div>
  );
}
