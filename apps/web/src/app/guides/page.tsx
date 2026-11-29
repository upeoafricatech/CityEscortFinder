import type { Metadata } from "next";
import Link from "next/link";
import { BookOpen } from "lucide-react";

export const metadata: Metadata = { title: "Directory guides", alternates: { canonical: "/guides" } };

export default function Guides() {
  return (
    <section className="wrap page content-page">
      <header className="page-heading">
        <p className="eyebrow"><BookOpen size={16} aria-hidden /> Help</p>
        <h1>Directory guides</h1>
        <p>Find profiles and understand how listings work.</p>
      </header>
      <section className="panel stack">
        <h2>Find people in a local area</h2>
        <p>Choose a country and city or town. Pick a neighbourhood to see any smaller areas inside it. Select More filters to search by age range or profile name.</p>
        <Link href="/discover" className="text-link">Search the directory</Link>
      </section>
      <section className="panel stack">
        <h2>Prepare your listing</h2>
        <p>Set a display name and introduction, then choose the area you’re comfortable sharing. You can choose whether your verified age appears in your profile and age searches.</p>
        <p>Check your account for the status of verification, content review, and membership. You can pause your profile there at any time.</p>
        <Link href="/dashboard" className="text-link">Manage your profile</Link>
      </section>
      <section className="panel stack">
        <h2>Report a concern</h2>
        <p>Use the report form on a public profile to flag a concern directly to the moderation team.</p>
        <Link href="/safety" className="text-link">Visit the safety centre</Link>
      </section>
    </section>
  );
}
