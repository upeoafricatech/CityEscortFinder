import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, Video } from "lucide-react";
import { PublicClip } from "@/components/public-clip";
import { PublicProfileGallery } from "@/components/public-profile-gallery";
import { TierBadge } from "@/components/tier-icons";
import type { LocationCatalog } from "@/lib/api";
import { previewEnabled, samples } from "@/lib/individual-preview";
import { publicRead } from "@/lib/public-api";
import "../../../escorts/[id]/profile.css";

export const metadata = { title:"Local profile preview", robots:{ index:false, follow:false } };

export default async function Preview({params}: {params:Promise<{id:string}>}) {
  if (!await previewEnabled()) notFound();
  const {id} = await params;
  const catalog = await publicRead<LocationCatalog>("location-catalog/");
  const person = (await samples(catalog)).find(p => p.id === id);
  if (!person) notFound();
  const {display_name:name, directory_tier:tier} = person;
  return <article className="wrap page public-profile-page">
    <nav className="profile-bar">
      <Link href="/#featured-listings"><ArrowLeft size={18} aria-hidden />Home</Link>
      <Link href="/escorts">All escorts</Link>
    </nav>
    <header className="public-profile-header">
      <div className="public-profile-identity">
        <div className="public-profile-name"><div>
          <h1>{name}</h1>
          <p>{[person.area?.name, person.city.name, "Kenya"].filter(Boolean).join(", ")} · {person.age} years</p>
        </div></div>
        <div className="public-profile-badges">
          {tier ? <TierBadge tier={tier} /> : <span>Regular</span>}
          {person.is_new && <span className="card-new">NEW</span>}
        </div>
      </div>
      <p>Fictional local preview · {person.contact_phone} · Calls disabled</p>
    </header>
    <div className="public-profile-media">
      <PublicProfileGallery name={name} photos={[{id}]} preview />
    </div>
    {person.has_video && <><div className="profile-quick-actions">
      <a className="button button-secondary" href="#profile-videos"><Video size={18} aria-hidden />Videos</a>
    </div>
    <section className="public-profile-media" id="profile-videos">
      <h2>Videos</h2>
      <div className="public-profile-videos"><figure>
        <PublicClip id={id} title={name + " · Portrait preview"} preview />
      </figure></div>
    </section></>}
  </article>;
}
