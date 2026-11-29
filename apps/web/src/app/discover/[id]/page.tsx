import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { MapPin } from "lucide-react";
import { ProfileReport } from "@/components/profile-report";
import { type PublicProfile } from "@/lib/api";
import { publicRead } from "@/lib/public-api";

export const metadata: Metadata = { title: "Public profile", robots: { index: false, follow: false } };

export default async function Profile({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(id)) notFound();
  const profile = await publicRead<PublicProfile>(`profiles/${id}/`);
  if (!profile) notFound();

  return (
    <section className="wrap page content-page">
      <Link className="text-link" href="/discover">Back to discovery</Link>
      <div className="page-heading"><p className="eyebrow"><MapPin size={15} aria-hidden />{[profile.area?.name, profile.area?.parent_name, profile.city.name, profile.city.country].filter(Boolean).join(", ")}</p><h1>{profile.display_name}{profile.age != null && <> · {profile.age}</>}</h1></div>
      {profile.introduction && <section className="panel"><h2>Introduction</h2><p className="profile-introduction">{profile.introduction}</p></section>}
      <ProfileReport id={id} />
    </section>
  );
}
