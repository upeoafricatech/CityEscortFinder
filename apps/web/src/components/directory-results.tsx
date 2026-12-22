import Image from "next/image";
import Link from "next/link";
import { BadgeCheck, MapPin, Search } from "lucide-react";
import { GenderIcon, VideoIndicator } from "./profile-indicators";
import { CallIcon } from "@/components/call-icon";
import { TierBadge } from "@/components/tier-icons";
import { genders, type ProfilePage, type PublicProfile } from "@/lib/api";
import { publicProfileHref } from "@/lib/profile-links";

const countryNames = new Intl.DisplayNames(["en"], { type: "region" });

export function ProfileCards({ profiles }: { profiles: PublicProfile[] }) {
  return (
    <div className="directory-cards">
      {profiles.map((profile) => {
        const href = profile.local_preview ? "/preview/individuals/" + profile.id : publicProfileHref(profile);
        const name = profile.display_name;
        const badgeTier = profile.badge_tier ?? profile.directory_tier;
        const country = countryNames.of(profile.city.country) ?? profile.city.country;
        const shortPlace = [profile.area?.name, profile.city.name].filter(Boolean).join(", ");
        const place = [profile.area?.name, profile.area?.parent_name, profile.city.name, country].filter(Boolean).join(", ");

        return <Link key={profile.id} href={href} prefetch={false} draggable={false}
          className="public-directory-card" data-tier={badgeTier || "regular"}
          aria-label={[`View ${name}’s profile`, profile.gender && genders[profile.gender], profile.is_new && "New", badgeTier?.toUpperCase(), profile.has_video && "Video available"].filter(Boolean).join(", ")}>
          <div className="public-directory-card-media">
            {profile.card_photo_id ? <Image src={profile.local_preview ? `/preview-media/${profile.id}.webp` : `/api/v1/photos/${profile.card_photo_id}/file/`} alt="" fill unoptimized
              sizes="(max-width: 640px) 50vw, (max-width: 960px) 33vw, 260px" /> :
              <span className="public-directory-card-initial" aria-hidden>{Array.from(name.trim())[0]?.toUpperCase()}</span>}
            <span className="card-view" aria-hidden>View</span>
            <GenderIcon gender={profile.gender} />
            {profile.has_video && <VideoIndicator />}
            <span className="public-directory-card-badges">
              {profile.is_new && <span className="card-new">NEW</span>}
              {badgeTier && <TierBadge tier={badgeTier} />}
            </span>
          </div>
          <div className="public-directory-card-info">
            <h3>
              <span>{name}</span>{"\u00a0"}
              {profile.local_preview ? <small style={{fontSize:".65rem",fontWeight:600}}>Preview</small> :
                <BadgeCheck className="public-directory-card-check" size={16} role="img" aria-label="Verified listing" />}
            </h3>
            <p><MapPin size={15} aria-hidden /><span className="full-place">{place}</span>
              <span className="short-place" title={place}>{shortPlace}</span></p>
            {profile.contact_phone && <span className="public-directory-card-call">
              <CallIcon size={17} />{profile.contact_phone}
            </span>}
          </div>
        </Link>;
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
