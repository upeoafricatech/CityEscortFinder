import { SafetyReport } from "@/components/safety-report";
import type { Metadata } from "next";
import { ShieldCheck } from "lucide-react";

export const metadata: Metadata = { title: "Safety centre" };

export default function Safety() {
  return (
    <section className="wrap page content-page">
      <div className="page-heading"><p className="eyebrow"><ShieldCheck size={15} aria-hidden /> Community safety</p><h1>Safety centre</h1><p>How to protect your privacy and report a concern.</p></div>
      <section className="panel stack">
        <h2>Withdraw consent or request removal</h2>
        <p>You can report a listing, agency, photo or video without signing in or contacting the agency. Include the name or link even if the page has disappeared.</p>
        <p>To hide your own listing immediately, choose Withdraw publication consent in Dashboard → Settings → Account.</p>
        <SafetyReport label="Request help or removal" />
      </section>
      <section className="panel"><h2>Keep your information private</h2><p>Avoid publishing home addresses, identity documents, or personal financial information. You can pause your profile from your account.</p></section>
      <section className="panel"><h2>Respect consent and boundaries</h2><p>Share only material you have permission to publish. Report impersonation, harassment, exploitation, or listings involving anyone under 18.</p></section>
      <section className="panel"><h2>Report a public profile</h2><p>Use the report form on the profile page to flag suspected impersonation, consent violations, underage accounts, or exploitation. Leave sensitive personal information out of the report.</p></section>
    </section>
  );
}
