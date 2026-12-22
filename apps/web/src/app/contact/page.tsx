import type { Metadata } from "next";
import Link from "next/link";
import { BadgeCheck, CreditCard, Flag, KeyRound, Smartphone, UserRoundCheck } from "lucide-react";
import { HelpItem, HelpPage } from "@/components/help-page";

export const metadata: Metadata = { title: "Contact Us", alternates: { canonical: "/contact" } };

export default function Contact() {
  return <HelpPage title="Contact Us" view="contact"
    intro="Get help with your account, an ad or a payment. Our team supports the platform and cannot arrange meetings or contact advertisers on your behalf.">
    <div className="help-article">
      <HelpItem icon={Flag} title="What can I report?">
        <p>Tell us about fake profiles, stolen photos, threats, harassment, requests for money in advance, suspected exploitation or anyone who may be under 18. You can also withdraw consent for an agency listing directly.</p>
        <p>Use the report button on the ad or the safety centre. Include a listing link or name and what happened. For immediate danger, contact emergency services first.</p>
        <Link className="text-link" href="/safety">Open the safety centre</Link>
      </HelpItem>
      <HelpItem icon={KeyRound} title="Sign-in and account recovery">
        <p>Tell us whether you used Google or email and what went wrong. We can help with missing verification emails, password resets and account access. Never send passwords or one-time codes.</p>
      </HelpItem>
      <HelpItem icon={BadgeCheck} title="Ads, verification and media">
        <p>For help with a pending review, hidden listing, agency roster or failed upload, include your public listing name and the message you saw. Keep identity documents and private photos out of email and WhatsApp.</p>
      </HelpItem>
      <HelpItem icon={CreditCard} title="Membership and billing">
        <p>If a payment hasn’t appeared or you need a receipt, tell us the plan, payment method and date. Never share your PIN or full bank details. We can check directory membership payments only. Never send an advertiser money in advance.</p>
      </HelpItem>
      <HelpItem icon={UserRoundCheck} title="Privacy and removal">
        <p>You can ask to access, correct or remove your information, even if someone else created the listing.</p>
        <Link className="text-link" href="/privacy#data-rights">Privacy and data requests</Link>
      </HelpItem>
      <HelpItem icon={Smartphone} title="App and device support">
        <p>If a page won’t load or the app won’t install, tell us your device, browser and the steps that led to the problem. Remove personal information from screenshots before sharing them.</p>
        <Link className="text-link" href="/install">Installation guide</Link>
      </HelpItem>
    </div>
  </HelpPage>;
}
