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
        <p>Report a profile, agency or specific photo or video. You can request removal without an account, even if you cannot open the listing.</p>
        <Link className="text-link" href="/safety">Request help or removal</Link>
        <Link className="text-link" href="/privacy">Privacy and data requests</Link>
      </section>
    </section>
  );
}
