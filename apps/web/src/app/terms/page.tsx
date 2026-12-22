import type { Metadata } from "next";
import Link from "next/link";
import { Building2, CircleUserRound, CreditCard, FileImage, Hand, ShieldCheck } from "lucide-react";
import { HelpItem, HelpPage } from "@/components/help-page";
import { readSiteBrand } from "@/lib/public-api";

export const metadata: Metadata = { title: "Terms of Use", alternates: { canonical: "/terms" } };

export default async function Terms() {
  const brand = await readSiteBrand();
  return <HelpPage title="Terms of Use" operator={brand.operator}
    intro={`${brand.name} provides the software for an adult advertising directory. These rules apply to visitors, individual advertisers and agencies.`}>
    <div className="help-article">
      <HelpItem icon={CircleUserRound} title="Adults only">
        <p>You must be at least 18 to use this directory. Use it only where lawful. Keep account information accurate and your login private. Use a public name that doesn’t impersonate someone else.</p>
      </HelpItem>
      <HelpItem icon={FileImage} title="Your ads and media">
        <p>You are responsible for the claims, contact details and media in your ads. Only advertise lawful services. Publish only material you have the right and permission to use. Introduction videos must be non-explicit and show only the adult listed.</p>
      </HelpItem>
      <HelpItem icon={Building2} title="Agency listings">
        <p>Obtain separate, voluntary permission from each adult before publishing their profile, contact information, photos or videos. Respect any withdrawal immediately. Each person can request removal from us directly, without going through the agency.</p>
      </HelpItem>
      <HelpItem icon={Hand} title="Consent and conduct">
        <p>An ad or a reply is never consent to a meeting or activity. Respect boundaries and stop when asked. We prohibit harassment, coercion, exploitation, fraud, impersonation, underage content and sharing someone’s private information without permission.</p>
      </HelpItem>
      <HelpItem icon={CreditCard} title="Advertising memberships">
        <p>Fees cover advertising for the selected term. Payment does not guarantee publication, enquiries or a specific outcome. Eligibility, verification, consent and moderation are separate checks. Withdrawing consent hides your ad while the membership term continues.</p>
        <p>We don’t broker meetings or collect payments for advertisers. Never send an advertiser an advance payment.</p>
      </HelpItem>
      <HelpItem icon={ShieldCheck} title="Review and enforcement">
        <p>We review ads and reports. We may restrict listings or media that fail review, break these rules or lose permission to appear. If you believe a decision is wrong, contact support with the listing name and the decision you want reviewed.</p>
        <Link className="text-link" href="/safety">Visit the safety centre</Link>
      </HelpItem>
    </div>
  </HelpPage>;
}
