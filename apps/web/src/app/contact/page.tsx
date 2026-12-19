import type { Metadata } from "next";
import Link from "next/link";
import { Mail } from "lucide-react";
import { brand } from "@/lib/brand";
import { readBrand } from "@/lib/public-api";

export const metadata: Metadata = { title: "Contact Us", alternates: { canonical: "/contact" } };

export default async function Contact() {
  const supportEmail = (await readBrand())?.supportEmail || brand.contact;
  return (
    <section className="wrap page content-page">
      <header className="page-heading">
        <p className="eyebrow"><Mail size={16} aria-hidden /> Support</p>
        <h1>Contact Us</h1>
        <p>Get help with your account, a listing, or a safety concern.</p>
      </header>
      {supportEmail && <section className="panel stack">
        <h2>General enquiries</h2>
        <p>For account or membership questions, email the support team.</p>
        <a className="text-link" href={`mailto:${supportEmail}`}>{supportEmail}</a>
      </section>}
      <section className="panel stack">
        <h2>Account and listing help</h2>
        <p>Use your dashboard to check verification and membership status, change draft details, or pause your profile.</p>
        <Link className="text-link" href="/dashboard">Open your account</Link>
      </section>
      <section className="panel stack">
        <h2>Profile and safety reports</h2>
        <p>Open the public profile and choose Report profile to send a concern to moderation.</p>
        <Link className="text-link" href="/safety">See reporting guidance</Link>
      </section>
    </section>
  );
}
