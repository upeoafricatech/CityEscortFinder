import { readSiteBrand } from "@/lib/public-api";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Privacy Policy", alternates: { canonical: "/privacy" } };

export default async function PrivacyPolicy() {
  const brand = await readSiteBrand();
  return <section className="wrap page content-page">
    <header className="page-heading"><h1>Privacy Policy</h1><p>How {brand.name} handles account, listing, and media information.</p>{brand.operator && <p>Operated by {brand.operator}.</p>}</header>
    <section className="panel stack"><h2>Account information</h2><p>We use your email and sign-in information to operate and protect your account. The site uses session and security cookies for sign-in and form protection, and a preference cookie for your chosen theme.</p></section>
    <section className="panel stack"><h2>Public listings and media</h2><p>Eligible listings can show your display name, introduction, general locations, languages, interests, gender, availability and optional verified age. Sexual orientation, ethnicity and your WhatsApp number appear only when you choose to share them. Approved photos and introduction videos may appear on an eligible listing. Self-reported age, verification details, drafts and pending media stay private.</p></section>
    <section className="panel stack">
      <h2>Withdrawal and removal</h2>
      <p>To hide your listing, open Settings in your dashboard, choose Account and withdraw publication consent. Your membership clock continues. Removing a listing cannot recall copies already saved by others.</p>
      <p>If an agency manages your photos, videos or listing, you can request removal directly without signing in or contacting the agency. Please leave identity documents out of reports.</p>
      <Link className="text-link" href="/safety">Request help or removal</Link>
    </section>
    <section className="panel stack">
      <h2>Your data and records</h2>
      <p>After account deletion, we keep restricted payment and refund records separate from your account. Safety reports and decision histories may also be retained to investigate abuse. Pending transactions may delay final deletion.</p>
      <p>Use your account to manage optional details and media. For access, correction or deletion requests, contact {brand.operator || "the privacy team"}.</p>
      {brand.privacyEmail ? <a className="text-link" href={"mailto:" + brand.privacyEmail}>{brand.privacyEmail}</a> : <Link className="text-link" href="/contact">Contact support</Link>}
    </section>
  </section>;
}
