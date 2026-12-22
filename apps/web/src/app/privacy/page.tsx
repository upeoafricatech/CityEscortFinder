import type { Metadata } from "next";
import Link from "next/link";
import { Cookie, Eye, FileLock2, Hand, KeyRound, UserRoundCheck } from "lucide-react";
import { HelpItem, HelpPage } from "@/components/help-page";
import { readSiteBrand } from "@/lib/public-api";

export const metadata: Metadata = { title: "Privacy Policy", alternates: { canonical: "/privacy" } };

export default async function PrivacyPolicy() {
  const brand = await readSiteBrand();
  return <HelpPage title="Privacy Policy" operator={brand.operator}
    intro={`What ${brand.name} uses to run the directory, what visitors can see and how to control your information.`}>
    <div className="help-article">
      <HelpItem icon={KeyRound} title="Account and verification details">
        <p>We use your sign-in information and email to secure your account and help you recover access. Your login email, verification records, drafts and media awaiting approval stay out of public listings. Staff use review information to check eligibility and investigate reports.</p>
      </HelpItem>
      <HelpItem icon={Eye} title="What visitors can see">
        <p>A published ad can show your public name, introduction, general location, languages, interests, gender, availability, approved photos and videos. You can choose to display your verified age, sexual orientation, ethnicity and contact details.</p>
        <p>When you contact an advertiser or support through WhatsApp, phone or email, the provider handles that communication. The recipient may see your number, name or email address.</p>
      </HelpItem>
      <HelpItem icon={Hand} title="Consent and removal">
        <p>To hide your listing, open Settings → Account in your dashboard and withdraw publication consent. Your membership term continues. You can request removal of an agency ad, photo or video without signing in or contacting the agency. Removing content here cannot recall copies other people have saved.</p>
      </HelpItem>
      <HelpItem icon={Cookie} title="Cookies and device preferences">
        <p>We use cookies for sign-in, form security and your theme preference. If audience measurement is available, you can manage it on this page. Installing the app adds an icon that other people using your device may see.</p>
      </HelpItem>
      <HelpItem icon={FileLock2} title="Records after deletion">
        <p>Pending transactions can delay account deletion. We retain restricted payment and refund records separately for financial record keeping. We may retain safety reports and review decisions to investigate abuse and document actions taken.</p>
      </HelpItem>
      <HelpItem icon={UserRoundCheck} title="Access, correction and deletion" id="data-rights">
        <p>Contact {brand.operator || "our privacy team"} to request a copy of your information, correct it, object to its use or request deletion. Describe the request and include a public listing link if relevant. Don’t attach identity documents.</p>
        {brand.privacyEmail ? <a className="text-link" href={"mailto:" + brand.privacyEmail}>{brand.privacyEmail}</a> : <Link className="text-link" href="/contact">Contact support</Link>}
        <a className="text-link" href="https://odpc.go.ke/rights-of-a-data-subject/" rel="noreferrer">Data protection rights in Kenya</a>
        <a className="text-link" href="https://commission.europa.eu/law/law-topic/data-protection/information-individuals_en" rel="noreferrer">GDPR rights explained by the European Commission</a>
      </HelpItem>
    </div>
  </HelpPage>;
}
