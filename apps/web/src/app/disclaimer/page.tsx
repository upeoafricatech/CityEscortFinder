import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Disclaimer", alternates: { canonical: "/disclaimer" } };

export default function Disclaimer() {
  return <section className="wrap page content-page">
    <header className="page-heading"><h1>Disclaimer</h1><p>What directory listings and verification tell you.</p></header>
    <section className="panel stack"><h2>Profile information</h2><p>Members supply their display names, introductions, and location choices. Verification covers the account checks required for publication. It cannot guarantee the accuracy of every profile statement or the outcome of an interaction.</p></section>
    <section className="panel stack"><h2>Use your own judgment</h2><p>Keep personal information private, respect boundaries, and report suspected impersonation, exploitation, consent violations, or underage activity.</p><Link className="text-link" href="/safety">Read the safety guidance</Link></section>
  </section>;
}
