import Link from "next/link";
import { Search } from "lucide-react";
import { ListingPreviewCard } from "@/components/listing-preview-card";
import type { ProfilePage, PublicProfile } from "@/lib/api";

export function ProfileCards({ profiles }: { profiles: PublicProfile[] }) {
  return (
    <div className="directory-cards">
      {profiles.map((profile) => (
        <article key={profile.id}>
          <ListingPreviewCard name={profile.display_name} age={profile.age} tier={profile.directory_tier} verified
            href={`/discover/${profile.id}`} photo={profile.card_photo_id ? `/api/v1/photos/${profile.card_photo_id}/file/` : undefined}
            place={[profile.area?.name, profile.area?.parent_name, profile.city.name, profile.city.country].filter(Boolean).join(", ")} />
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
