import { SafetyReport } from "@/components/safety-report";
import { localProfiles } from "@/lib/agency-preview";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { DirectoryRetry } from "@/components/directory-retry";
import { PublicProfileShare } from "@/components/public-profile-share";
import { ExternalLink, Gem, Images, Info, MapPin, Users, Video } from "lucide-react";
import { AgencyGallery } from "@/components/agency-gallery";
import { AgencyContact, AgencySelection, type Selection } from "@/components/agency-selection";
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
  const agency = await readAgency(id).catch(() => undefined);
  if (agency === undefined) return <DirectoryRetry message="Agency temporarily unavailable." />;
  if (!agency) notFound();
  const preview = await localProfiles(agency);
  const gallery = agency.gallery?.filter(p => !preview.length || p.id !== agency.cover?.id);
  const managed = agency.managed_roster ?? [];
  const people: Selection[] = [
    ...preview.map(p => ({
      key: p.href.split("#")[1], name: p.name, gender: p.gender,
      portrait: p.main ? undefined : p.photo, photos: p.photos, videos: p.videos, preview: true,
    })),
    ...agency.roster.map(p => ({
      key: "profile-" + p.id, name: p.display_name, gender: p.gender,
      photos: p.card_photo_id ? ["/api/v1/photos/" + p.card_photo_id + "/file/"] : [],
      videos: (p.videos ?? []).map(id => `/api/v1/videos/${id}/file/`),
    })),
    ...managed.map(p => ({
      key: "person-" + p.id, name: p.display_name, gender: p.details?.gender ?? "",
      photos: [p.main_photo, ...(p.photos ?? [])].filter(Boolean).map(file => "/api/v1/agency-media/" + file + "/"),
      videos: (p.videos ?? []).map(file => "/api/v1/agency-media/" + file + "/"),
    })),
  ];
  const videos = people.reduce((n,p) => n + p.videos.length, 0);
  const count = people.reduce((n,p) => n + p.photos.length + Number(!!p.portrait), 0) + (gallery?.length ?? 0);
  const tags = [...new Set([...(agency.amenities ?? []), ...managed.flatMap(p => p.services ?? [])])];
  const contact = <AgencyContact name={agency.name} contact={agency.contact} />;
  return <section className="wrap directory-page agency-page agency-showcase">
    <div className="agency-bar">
      <nav className="agency-crumbs" aria-label="Breadcrumb">
        <Link href="/">Home</Link><span aria-hidden>›</span>
        <Link href="/agencies">Agencies</Link><span aria-hidden>›</span>
        <span aria-current="page">{agency.name}</span>
      </nav>
      <PublicProfileShare name={agency.name} label="Share this agency" />
    </div>
    <AgencySelection agencyId={id} people={people} name={agency.name} contact={agency.contact} intro={
      <div className="diamond-intro">
        <div className="agency-title">
          <p><Gem size={17} aria-hidden /> Diamond agency</p>
          <h1>{agency.name}</h1>
          <p><MapPin size={16} aria-hidden />{[agency.location, agency.city.name].filter(Boolean).join(", ")}</p>
        </div>
        {agency.description && <p className="diamond-description">{agency.description}</p>}
        <div className="diamond-stats">
          <span><Users size={14} aria-hidden />{people.length} {people.length === 1 ? "escort" : "escorts"}</span>
          <span><Images size={14} aria-hidden />{count} {count === 1 ? "photo" : "photos"}</span>
          {videos > 0 && <span><Video size={15} aria-hidden />{videos} {videos === 1 ? "video" : "videos"}</span>}
          {!!preview.length && <span>Fictional preview</span>}
        </div>
        {contact}
      </div>
    } />
    <section className="agency-about">
      <SafetyReport name={agency.name} label="Report agency or request removal" path={"massage-agencies/" + id + "/report/"}
        files={gallery?.map(({ id }, i) => ({ id, label: "Gallery photo " + (i + 1) }))} />
      <h2><Info size={20} aria-hidden /> About {agency.name}</h2>
      {agency.description && <p>{agency.description}</p>}
      {agency.opening_hours && <p><strong>Opening hours</strong> {agency.opening_hours}</p>}
      {!!tags.length && <ul>{tags.map(tag => <li key={tag}>{tag}</li>)}</ul>}
      {agency.website?.startsWith("https://") && <a className="text-link" href={agency.website} rel="noreferrer">Visit website <ExternalLink size={15} aria-hidden /></a>}
    </section>
    {!!gallery?.length && <AgencyGallery photos={gallery} />}
    {agency.contact && <section className="agency-enquiry">
      <div><h2>Contact {agency.name}</h2><p>For enquiries, contact the agency directly.</p></div>
      {contact}
    </section>}
  </section>;
}
