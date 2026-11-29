import type { Metadata } from "next";
import Link from "next/link";
import { brand } from "@/lib/brand";

export const metadata: Metadata = { title: "Terms of Use", alternates: { canonical: "/terms" } };

export default function Terms() {
  return <section className="wrap page content-page">
    <header className="page-heading"><h1>Terms of Use</h1><p>Conditions for using the directory and publishing a listing.</p></header>
    <section className="panel stack"><h2>Eligibility and accounts</h2><p>{brand.name} is for adults aged 18 or older. Use accurate account and listing information, keep your sign-in credentials private, and use the directory for lawful adult social discovery.</p></section>
    <section className="panel stack"><h2>Listings and media</h2><p>Publish only content you have permission to share. Introduction videos must be non-explicit and show only the profile owner. Impersonation, harassment, exploitation, solicitation, and commercial sexual services are prohibited. Listings and videos can be restricted when they fail review or no longer meet publication requirements.</p></section>
    <section className="panel stack"><h2>Membership and reporting</h2><p>Membership fees cover directory listing access. Respect consent and boundaries. Report a concern using the form on the associated public profile.</p><Link className="text-link" href="/safety">Visit the safety centre</Link></section>
  </section>;
}
