import Link from "next/link";
import { ArrowUpRight, BadgeCheck, MapPin, Search } from "lucide-react";
import { TierBadge } from "@/components/tier-icons";
import type { ProfilePage, PublicProfile } from "@/lib/api";

export function ProfileCards({ profiles }: { profiles: PublicProfile[] }) {
  return (
    <div className="directory-cards">
      {profiles.map((profile) => (
        <article key={profile.id} className="directory-card">
          <div className="directory-monogram" aria-hidden>{Array.from(profile.display_name.trim())[0]?.toUpperCase()}</div>
          <div className="directory-card-copy">
            <div className="profile-badges">
              <p className="profile-verified"><BadgeCheck size={15} aria-hidden /> Verified profile</p>
              {profile.directory_tier && <TierBadge tier={profile.directory_tier} />}
            </div>
            <h3><Link href={`/discover/${profile.id}`}>{profile.display_name}{profile.age != null && <> · {profile.age}</>}<ArrowUpRight size={17} aria-hidden /></Link></h3>
            <p className="card-place"><MapPin size={15} aria-hidden /> {[profile.area?.name, profile.area?.parent_name, profile.city.name, profile.city.country].filter(Boolean).join(", ")}</p>
          </div>
        </article>
      ))}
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
      {filtered || missingPage ? <Link className="button button-secondary" href="/discover">Clear filters</Link> : null}
    </div>
  );
}
