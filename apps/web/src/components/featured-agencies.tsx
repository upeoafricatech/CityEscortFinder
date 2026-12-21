import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import type { AgencyRosterPage } from "@/lib/api";
import { AgencySlider } from "./agency-slider";
import { localProfiles } from "@/lib/agency-preview";
import "./agency-directory.css";

export async function FeaturedAgencyCards({ agencies, directory = false }: {
  agencies: AgencyRosterPage[]; directory?: boolean;
}) {
  if (!agencies.length) return null;
  const previews = await Promise.all(agencies.map(localProfiles));
  return <section className="featured-agencies" aria-label="Agency listings">
    {!directory && <div className="featured-agencies-heading">
      <h2>Agencies</h2>
      <Link href="/agencies" className="text-link">All agencies <ArrowUpRight size={15} aria-hidden /></Link>
    </div>}
    <div className="diamond-grid">
      {agencies.map((agency, index) => {
        const preview = previews[index];
        const slides = [
          ...preview.map(({ name, href, photo, main }) => main ? { name, href, src:main } : { name, href, photo }),
          ...agency.roster.filter(p => p.card_photo_id).map(p => ({
            name: p.display_name, href: "/agencies/" + agency.id + "#profile-" + p.id, src: "/api/v1/photos/" + p.card_photo_id + "/file/",
          })),
          ...(agency.managed_roster ?? []).filter(p => p.main_photo).map(p => ({
            name: p.display_name, href: "/agencies/" + agency.id + "#person-" + p.id,
            src: "/api/v1/agency-media/" + p.main_photo + "/",
          })),
        ];
        return <article className="featured-agency" key={agency.id}>
          <AgencySlider phone={agency.contact?.calls ? agency.contact.phone : undefined} slides={slides} label={agency.name} href={"/agencies/" + agency.id}
            cover={agency.cover} location={[agency.location, agency.city.name].filter(Boolean).join(", ")}
            total={agency.roster_count + preview.length} preview={!!preview.length} />
        </article>;
      })}
    </div>
  </section>;
}
