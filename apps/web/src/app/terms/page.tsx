import { readSiteBrand } from "@/lib/public-api";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Terms of Use", alternates: { canonical: "/terms" } };

export default async function Terms() {
  const brand = await readSiteBrand();
  return <section className="wrap page content-page">
    <header className="page-heading"><h1>Terms of Use</h1><p>Conditions for using the directory and publishing a listing.</p>{brand.operator && <p>Operated by {brand.operator}.</p>}</header>
    <section className="panel stack"><h2>Eligibility and accounts</h2><p>{brand.name} is for adults aged 18 or older. Use accurate account and listing information and keep your sign-in credentials private.</p></section>
    <section className="panel stack"><h2>Listings and media</h2><p>List services only where permitted and publish only content you have permission to share. Introduction videos must be non-explicit and show only the profile owner. The directory prohibits impersonation, harassment, and exploitation. Listings and videos can be restricted when they fail review or no longer meet publication requirements.</p></section>
    <section className="panel stack"><h2>Agency listings</h2><p>Agencies must have independent permission from each adult they list, including permission to publish their photos and videos. Anyone listed can withdraw consent directly through the safety centre.</p></section>
    <section className="panel stack"><h2>Membership and reporting</h2><p>Membership fees cover directory advertising. Payment does not guarantee publication. Eligibility, verification, consent and moderation are checked separately. Withdrawing publication consent hides your listing while the membership term continues.</p><Link className="text-link" href="/safety">Visit the safety centre</Link></section>
  </section>;
}
