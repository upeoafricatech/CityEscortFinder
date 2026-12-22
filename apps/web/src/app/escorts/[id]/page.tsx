import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { notFound, permanentRedirect } from "next/navigation";
import { Suspense } from "react";
import { ArrowLeft, BadgeCheck, CircleCheck, Flag, Mail, Phone, Star, TriangleAlert, Video } from "lucide-react";
import { PublicClip } from "@/components/public-clip";
import { DirectoryRetry } from "@/components/directory-retry";
import { ProfileIntroduction } from "@/components/profile-introduction";
import { ProfileOwnerLink } from "@/components/profile-owner-link";
import { ProfileFeedback } from "@/components/profile-report";
import { ProfileCards } from "@/components/directory-results";
import { PublicProfileGallery } from "@/components/public-profile-gallery";
import { PublicProfilePhone } from "@/components/public-profile-phone";
import { PublicProfileShare } from "@/components/public-profile-share";
import { TierBadge } from "@/components/tier-icons";
import { profileWhatsApp } from "@/lib/profile-whatsapp";
import { WhatsAppIcon } from "@/components/whatsapp-icon";
import { availabilityOptions, genders, languageLevels, meetingOptions, type ProfilePage, type PublicProfileDetail } from "@/lib/api";
import { publicRead } from "@/lib/public-api";
import { publicProfileEndpoint, publicProfileHref, slugProfileKey, uuidProfileKey } from "@/lib/profile-links";
import "./profile.css";

export const metadata: Metadata = { title: "Public profile", robots: { index: false, follow: false } };

export default async function Profile({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!slugProfileKey.test(id)) notFound();
  const profile = await publicRead<PublicProfileDetail>(publicProfileEndpoint(id)).catch(() => undefined);
  if (profile === undefined) return <DirectoryRetry message="Profile temporarily unavailable." />;
  if (!profile) notFound();
  if (uuidProfileKey.test(id) && profile.slug) permanentRedirect(publicProfileHref(profile));

  const { age, area, contact_phone: phone, display_name: name } = profile;
  const badgeTier = profile.badge_tier ?? profile.directory_tier;
  const country = new Intl.DisplayNames(["en"], { type: "region" }).of(profile.city.country) ?? profile.city.country;
  const locality = [profile.area?.name, profile.area?.parent_name, profile.city.name].filter(Boolean).join(", ");
  const countryHref = `/escorts?country=${encodeURIComponent(profile.city.country)}`;
  const cityHref = `${countryHref}&city=${encodeURIComponent(profile.city.id)}`;
  const locations = [{ name: profile.city.name, href: cityHref }];
  if (area?.parent && area.parent_name) {
    locations.unshift({ name: area.parent_name, href: `${cityHref}&area=${encodeURIComponent(area.parent)}` });
  }
  if (area) locations.unshift({ name: area.name, href: `${cityHref}&area=${encodeURIComponent(area.id)}` });
  const photos = profile.photos ?? [];
  const videos = profile.videos ?? [];
  const reviews = profile.reviews;
  const average = reviews?.average ?? 0;
  const reviewCount = reviews?.count ?? 0;
  const facts = [
    { label: "Availability", value: profile.availability?.map((value) => availabilityOptions[value]).join(", ") },
    { label: "Ethnicity", value: profile.ethnicity },
    { label: "Nationality", value: profile.nationality },
    { label: "Bust size", value: profile.bust_size },
    { label: "Body type", value: profile.body_type },
    { label: "Gender", value: profile.gender && genders[profile.gender] },
    { label: "Sexual orientation", value: profile.orientation },
    { label: "Meeting options", value: profile.meeting_preferences?.map((option) => meetingOptions[option]).join(", ") },
    { label: "Nearby areas", value: profile.nearby_areas?.join(", ") },
    { label: "Also available in", value: profile.additional_cities?.join(", ") },
  ].filter(({ value }) => value);
  const escortLabel = profile.gender === "woman" ? "Female escort" : profile.gender === "man" ? "Male escort" : "Escort";

  return (
    <article className="wrap page public-profile-page">
      <nav className="profile-bar" aria-label="Profile navigation">
        <Link href="/escorts"><ArrowLeft size={19} aria-hidden />Directory</Link>
        <a href="#report-profile" aria-label="Go to reporting"><Flag size={18} aria-hidden /></a>
        <PublicProfileShare name={name} />
      </nav>
      <nav className="public-profile-breadcrumbs" aria-label="Breadcrumb">
        <Link href="/escorts">Escorts</Link>
        <Link href={countryHref}>{country}</Link>
        <Link href={cityHref}>{profile.city.name}</Link>
        <span aria-current="page">{name}</span>
      </nav>
      <header className="public-profile-header">
        <div className="public-profile-identity">
          <div className="public-profile-name">
            {profile.card_photo_id && <Image className="public-profile-avatar" src={`/api/v1/photos/${profile.card_photo_id}/file/`}
              alt="" width={56} height={56} unoptimized />}
            <div>
              <h1>{name}{"\u00a0"}<BadgeCheck className="public-profile-name-check" size={22} aria-hidden /></h1>
              <Link className="public-profile-location" href={cityHref}>{locality}</Link>
            </div>
          </div>
          <div className="public-profile-badges">
            {badgeTier && <TierBadge tier={badgeTier} />}
            <span className="public-profile-reviewed" title="Profile verified">Verified</span>
          </div>
        </div>
        <PublicProfileShare name={name} />
        {(phone || age != null) && <div className="public-profile-tools">
          {phone && <ContactLinks phone={phone} name={name} />}
          {age != null && <p className="public-profile-age"><strong>{age}</strong><span>years</span></p>}
        </div>}
      </header>

      {photos.length > 0 && <div className="public-profile-media">
        <PublicProfileGallery key={profile.id} name={name} photos={photos} />
      </div>}
      <div className="profile-quick-actions">
        {phone && <>
          <a className="button button-primary" href={`tel:${phone}`}><Phone size={17} aria-hidden />Call</a>
          <a className="button button-secondary" href={profileWhatsApp(phone, name)} rel="noreferrer"><WhatsAppIcon size={19} />WhatsApp</a>
        </>}
        {profile.contact_email && !phone && <a className="button button-primary" href={`mailto:${encodeURIComponent(profile.contact_email).replace("%40", "@")}`}><Mail size={17} aria-hidden />Email</a>}
        {!!videos.length && <a className="button button-secondary" href="#profile-videos"><Video size={18} aria-hidden />Videos</a>}
      </div>

      <section className="public-profile-about">
        <h2>About me</h2>
        <p className="public-profile-summary">
          {age != null ? `${age}-year-old ${escortLabel.toLowerCase()}` : escortLabel} in{" "}
          {locations.map(({ href, name: place }, index) => <span key={href}>
            {index > 0 && ", "}<Link href={href}>{place}</Link>
          </span>)}
        </p>
        {profile.introduction && <ProfileIntroduction text={profile.introduction} />}
      </section>

      {videos.length > 0 && <section className="public-profile-media" id="profile-videos" aria-labelledby="profile-video-heading">
        <h2 id="profile-video-heading">Videos</h2>
        <div className="public-profile-videos">{videos.map(({ id, title }) => <figure key={id}>
          <PublicClip id={id} title={title} poster={profile.card_photo_id} />
          <figcaption>{title}</figcaption>
        </figure>)}</div>
      </section>}

      <div className="public-profile-layout">
        <aside className="public-profile-details" aria-label="Profile details">
          <section className="public-profile-facts" aria-label="Rating and profile details">
            <div className="public-profile-rating">
              <ReviewStars rating={average} />
              <strong>Escort rating</strong>
              <p>{reviewCount ? `${average.toFixed(1)} out of 5 · ${reviewCount} ${reviewCount === 1 ? "review" : "reviews"}` : "No reviews yet"}</p>
            </div>
            {facts.length > 0 && <dl>{facts.map(({ label, value }) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>}
          </section>
          {!!profile.languages?.length && <section className="public-profile-languages">
            <h2>Languages</h2>
            <dl>{profile.languages.map(({ name, level }) => <div key={name}><dt>{name}:</dt><dd>{languageLevels[level]}</dd></div>)}</dl>
          </section>}
          <section className="public-profile-contact-info">
            <h2>Contact and location</h2>
            <dl>
              {profile.area && <div><dt>Area:</dt><dd>{profile.area.name}</dd></div>}
              <div><dt>City / Town:</dt><dd><Link href={cityHref}>{profile.city.name}</Link></dd></div>
              <div><dt>Country:</dt><dd><Link href={countryHref}>{country}</Link></dd></div>
              {phone && <>
                <div><dt>Phone:</dt><dd><PublicProfilePhone phone={phone} /></dd></div>
                <div><dt>Text me:</dt><dd className="public-profile-messengers">
                  <ProfileWhatsApp phone={phone} name={name} />
                  {profile.viber_phone && <ProfileViber phone={profile.viber_phone} />}
                </dd></div>
              </>}
            </dl>
            {profile.contact_email && <p className="public-profile-email-row">
              <a className="public-profile-email" href={`mailto:${encodeURIComponent(profile.contact_email).replace("%40", "@")}`}>
                <Mail size={17} aria-hidden />Send me an email
              </a>
            </p>}
            <p className="public-profile-deposit-note">
              <TriangleAlert size={15} aria-hidden />
              <span>Skip advance deposits. <a href="#report-profile">Report profiles</a> that ask for one.</span>
            </p>
          </section>
          <ProfileOwnerLink id={profile.id} />
        </aside>

        <div className="public-profile-content">
          {!!profile.services?.length && <section>
            <h2>Services</h2>
            <ul className="public-profile-services">{profile.services.map((service) => <li key={service}>
              <CircleCheck className="public-profile-service-check" size={16} aria-hidden />{service}
            </li>)}</ul>
          </section>}
          {!!profile.interests?.length && <section>
            <h2>Social interests</h2>
            <ul className="public-profile-services">{profile.interests.map((interest) => <li key={interest}>{interest}</li>)}</ul>
          </section>}
        </div>
      </div>
      <section className="public-profile-reviews" aria-labelledby="profile-reviews-heading">
        <h2 id="profile-reviews-heading">Reviews</h2>
        <ProfileFeedback id={profile.id} name={name} files={[
          ...photos.map(({ id }, i) => ({ id, label: "Photo " + (i + 1) })),
          ...videos.map(({ id, title }, i) => ({ id, label: "Video " + (i + 1) + " · " + title })),
        ]} />
        {!reviewCount && <p className="public-profile-review-empty">No reviews yet. If you’ve met {name} in person, you can add a review.</p>}
        {!!reviews?.recent.length && <ol className="public-profile-review-list">
          {reviews.recent.map((review) => <li key={review.id}>
            <div className="public-profile-review-meta">
              <ReviewStars rating={review.rating} />
              <span>{review.rating} out of 5</span>
              <time dateTime={review.created_at}>{new Intl.DateTimeFormat("en", { dateStyle: "medium", timeZone: "Africa/Nairobi" }).format(new Date(review.created_at))}</time>
            </div>
            <p>{review.comment}</p>
          </li>)}
        </ol>}
      </section>
      <Suspense fallback={null}>
        <MoreProfiles profileId={profile.id} countryCode={profile.city.country} country={country} countryHref={countryHref} />
      </Suspense>
    </article>
  );
}

function ReviewStars({ rating }: { rating: number }) {
  return <div className="public-profile-stars" aria-hidden="true">
    {[1, 2, 3, 4, 5].map((value) => <span key={value}>
      <Star />
      <span className="public-profile-star-fill" style={{ width: `${Math.min(1, Math.max(0, rating - value + 1)) * 100}%` }}>
        <Star fill="currentColor" />
      </span>
    </span>)}
  </div>;
}

async function MoreProfiles({ profileId, countryCode, country, countryHref }: {
  profileId: string; countryCode: string; country: string; countryHref: string;
}) {
  const result = await publicRead<ProfilePage>(`profiles/?country=${encodeURIComponent(countryCode)}&tier=all`).catch(() => null);
  const profiles = result?.results?.filter(({ id }) => id !== profileId).slice(0, 8) ?? [];
  if (!profiles.length) return null;

  return <section className="public-profile-related" aria-labelledby="profile-related-heading">
    <h2 id="profile-related-heading">More profiles in {country}</h2>
    <ProfileCards profiles={profiles} />
    <Link href={countryHref}>Explore escorts in {country}</Link>
  </section>;
}

type ProfileContact = { phone: string; name: string };

function ContactLinks({ phone, name }: ProfileContact) {
  return <div className="public-profile-contact" role="group" aria-label="Contact options">
    <div className="public-profile-contact-channel">
      <span className="public-profile-channel-label">text me</span>
      <ProfileWhatsApp phone={phone} name={name} />
    </div>
    <div className="public-profile-contact-channel">
      <span className="public-profile-channel-label">call me</span>
      <PublicProfilePhone phone={phone} showIcon />
    </div>
  </div>;
}

function ProfileWhatsApp({ phone, name }: ProfileContact) {
  return <a className="public-profile-whatsapp" href={profileWhatsApp(phone, name)} aria-label="WhatsApp" title="WhatsApp" rel="noreferrer">
    <WhatsAppIcon size={36} />
  </a>;
}

function ProfileViber({ phone }: { phone: string }) {
  return <a className="public-profile-viber" href={`https://viber.me/${phone.slice(1)}`} aria-label="Viber" title="Viber">
    <svg viewBox="0 0 28 28" width="32" height="32" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M7 22c-3-1-4-4-4-9C3 5 6 3 14 3s11 2 11 10-3 10-10 10h-3l-5 4z" />
      <path d="M14.5 7.4a6 6 0 0 1 6 6m-6-3.2a3.2 3.2 0 0 1 3.2 3.2" />
      <path d="M10.4 8.8c-.5-.5-1-.3-1.5.1-1.3 1-1.5 2.3-.6 4 1.3 2.8 3.6 5.1 6.4 6.4 1.7.8 3 .7 4-.6.4-.5.6-1 .1-1.5l-2.4-1.7c-.6-.4-.9.1-1.4.5-.7.8-1.7 0-2.6-1-.9-.9-1.8-1.9-1-2.6.5-.5.9-.8.5-1.4z" fill="currentColor" stroke="none" />
    </svg>
  </a>;
}
