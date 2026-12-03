import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { notFound } from "next/navigation";
import { BadgeCheck, MapPin } from "lucide-react";
import { ProfileReport } from "@/components/profile-report";
import { ProfileOwnerLink } from "@/components/profile-owner-link";
import { TierBadge } from "@/components/tier-icons";
import { availabilityOptions, genders, languageLevels, meetingOptions, type PublicProfileDetail } from "@/lib/api";
import { publicRead } from "@/lib/public-api";
import "./profile.css";

export const metadata: Metadata = { title: "Public profile", robots: { index: false, follow: false } };

export default async function Profile({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(id)) notFound();
  const profile = await publicRead<PublicProfileDetail>(`profiles/${id}/`);
  if (!profile) notFound();
  const phone = profile.contact_phone;
  const places = [profile.area?.name, profile.area?.parent_name, profile.city.name, profile.city.country].filter(Boolean).join(", ");
  const facts = [
    { label: "Age", value: profile.age },
    { label: "Gender", value: profile.gender && genders[profile.gender] },
    { label: "Sexual orientation", value: profile.orientation },
    { label: "Ethnicity", value: profile.ethnicity },
    { label: "Location", value: places },
    { label: "Nearby areas", value: profile.nearby_areas?.join(", ") },
    { label: "Also available in", value: profile.additional_cities?.join(", ") },
    { label: "Availability", value: profile.availability?.map((value) => availabilityOptions[value]).join(", ") },
  ];

  return (
    <section className="wrap page content-page">
      <Link className="text-link" href="/discover">Back to discovery</Link>
      <div className="page-heading">
        <p className="eyebrow"><MapPin size={15} aria-hidden />{places}</p>
        <h1>{profile.display_name}</h1>
        <div className="profile-badges public-profile-badges">
          <p className="profile-verified"><BadgeCheck size={15} aria-hidden /> Verified profile</p>
          {profile.directory_tier && <TierBadge tier={profile.directory_tier} />}
        </div>
      </div>
      <div className="public-profile-layout">
        <div className="public-profile-content">
          {profile.introduction && <section><h2>About {profile.display_name}</h2><p className="profile-introduction">{profile.introduction}</p></section>}
          {!!profile.photos?.length && <section>
            <h2>Photos</h2>
            <div className="public-profile-gallery">{profile.photos.map((photo, index) => <Image key={photo.id}
              src={`/api/v1/photos/${photo.id}/file/`} alt={`${profile.display_name}, photo ${index + 1}`}
              width={320} height={320} unoptimized />)}</div>
          </section>}
          {!!profile.videos?.length && <section>
            <h2>Introduction videos</h2>
            <div className="public-profile-gallery">{profile.videos.map(({ id, title }) => <figure key={id}>
              <video controls preload="none" aria-label={title} src={`/api/v1/videos/${id}/file/`} />
              <figcaption>{title}</figcaption>
            </figure>)}</div>
          </section>}
          {!profile.introduction && !profile.photos?.length && !profile.videos?.length && <p>This profile has no introduction or media yet.</p>}
        </div>
        <aside className="public-profile-details" aria-label="Profile details">
          {phone && <section>
            <h2>Contact</h2>
            <div className="hero-actions">
              <a className="button button-secondary" href={`tel:${phone}`}>Call</a>
              <a className="button button-primary" href={`https://wa.me/${phone.replace(/^\+/, "")}`}>WhatsApp</a>
            </div>
          </section>}
          {!!profile.services?.length && <section>
            <h2>Services offered</h2>
            <ul>{profile.services.map((service) => <li key={service}>{service}</li>)}</ul>
            {!!profile.meeting_preferences?.length && <dl><div><dt>Meeting options</dt><dd>{profile.meeting_preferences.map((option) => meetingOptions[option]).join(", ")}</dd></div></dl>}
          </section>}
          <section>
            <h2>Profile details</h2>
            <dl>{facts.filter(({ value }) => value).map(({ label, value }) =>
              <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
          </section>
          {!!profile.languages?.length && <section>
            <h2>Languages spoken</h2>
            <dl>{profile.languages.map(({ name, level }) => <div key={name}><dt>{name}</dt><dd>{languageLevels[level]}</dd></div>)}</dl>
          </section>}
          {!!profile.interests?.length && <section>
            <h2>Social interests</h2>
            <ul>{profile.interests.map((interest) => <li key={interest}>{interest}</li>)}</ul>
          </section>}
          <ProfileOwnerLink id={id} />
        </aside>
      </div>
      <div className="public-profile-report"><ProfileReport id={id} /></div>
    </section>
  );
}
