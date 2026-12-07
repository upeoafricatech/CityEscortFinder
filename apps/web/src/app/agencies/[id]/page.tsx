import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Building2, ExternalLink, MapPin } from "lucide-react";
import { ProfileCards } from "@/components/directory-results";
import type { AgencyRosterPage } from "@/lib/api";
import { publicRead } from "@/lib/public-api";
import "@/components/agency-directory.css";

async function readAgency(id: string) {
  if (!/^[1-9][0-9]{0,17}$/.test(id)) return null;
  return publicRead<AgencyRosterPage>("massage-agencies/" + id + "/");
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const agency = await readAgency(id).catch(() => null);
  return agency ? {
    title: agency.name + " · " + agency.city.name,
    description: agency.description || "Browse the public roster for " + agency.name + ".",
    alternates: { canonical: "/agencies/" + id },
  } : { title: "Agency", robots: { index: false, follow: false } };
}

export default async function AgencyDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const agency = await readAgency(id);
  if (!agency) notFound();
  return <section className="wrap directory-page agency-page">
    <Link className="text-link" href="/agencies">All agencies</Link>
    <header className="agency-page-header">
      <div>
        <p><Building2 size={17} aria-hidden /> Agency</p>
        <h1>{agency.name}</h1>
        <p><MapPin size={16} aria-hidden />{[agency.location, agency.city.name, agency.city.country].filter(Boolean).join(", ")}</p>
      </div>
      {agency.website && <a className="button button-secondary" href={agency.website}>Visit website <ExternalLink size={15} aria-hidden /></a>}
    </header>
    {agency.description && <p className="agency-page-about">{agency.description}</p>}
    <section aria-labelledby="agency-roster-heading">
      <h2 id="agency-roster-heading">Roster <span className="agency-roster-total">{agency.roster_count}</span></h2>
      {agency.roster.length ? <ProfileCards profiles={agency.roster} /> : <p>No public roster listings yet.</p>}
    </section>
  </section>;
}
