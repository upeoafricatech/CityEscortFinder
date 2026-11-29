import type { Metadata } from "next";
import { ShieldCheck } from "lucide-react";

export const metadata: Metadata = { title: "Safety centre" };

export default function Safety() {
  return (
    <section className="wrap page content-page">
      <div className="page-heading"><p className="eyebrow"><ShieldCheck size={15} aria-hidden /> Community safety</p><h1>Safety centre</h1><p>How to protect your privacy and report a concern.</p></div>
      <section className="panel"><h2>Keep your information private</h2><p>Avoid publishing home addresses, identity documents, or personal financial information. You can pause your profile from your account.</p></section>
      <section className="panel"><h2>Respect consent and boundaries</h2><p>Only share material you have permission to publish. Impersonation, harassment, exploitation, solicitation, and commercial sexual services are prohibited.</p></section>
      <section className="panel"><h2>Report a public profile</h2><p>Use the report form on the profile page to flag suspected impersonation, consent violations, underage accounts, or exploitation. Leave sensitive personal information out of the report.</p></section>
    </section>
  );
}
