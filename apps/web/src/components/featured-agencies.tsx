import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, Building2, MapPin } from "lucide-react";
import type { AgencyRosterPage } from "@/lib/api";
import "./agency-directory.css";

export function FeaturedAgencyCards({ agencies }: { agencies: AgencyRosterPage[] }) {
  if (!agencies.length) return null;
  return <section className="featured-agencies" aria-labelledby="featured-agencies-heading">
    <div className="featured-agencies-heading">
      <h2 id="featured-agencies-heading">Agencies</h2>
      <Link href="/agencies" className="text-link">All agencies <ArrowUpRight size={15} aria-hidden /></Link>
    </div>
    <div className="featured-agencies-grid">
      {agencies.map((agency) => <article className="featured-agency" key={agency.id}>
        <Link className="featured-agency-link" href={'/agencies/' + agency.id}>
          <div className="featured-agency-roster" aria-hidden>
            {agency.roster.slice(0, 3).map((profile) => <div key={profile.id}>
              {profile.card_photo_id
                ? <Image src={'/api/v1/photos/' + profile.card_photo_id + '/file/'} alt="" fill unoptimized sizes="(max-width: 680px) 25vw, 105px" />
                : <Building2 size={22} />}
            </div>)}
          </div>
          <div className="featured-agency-copy">
            <h3>{agency.name} <ArrowUpRight size={15} aria-hidden /></h3>
            <p><MapPin size={14} aria-hidden />{[agency.location, agency.city.name].filter(Boolean).join(", ")}</p>
            <span>{agency.roster_count} public {agency.roster_count === 1 ? "listing" : "listings"}</span>
          </div>
        </Link>
      </article>)}
    </div>
  </section>;
}
