import type { Metadata } from "next";
import Link from "next/link";
import { BadgeCheck, ExternalLink, Hand, LayoutPanelTop, UserRound } from "lucide-react";
import { HelpItem, HelpPage, PaymentWarning } from "@/components/help-page";
import { readSiteBrand } from "@/lib/public-api";

export const metadata: Metadata = { title: "Disclaimer", alternates: { canonical: "/disclaimer" } };

export default async function Disclaimer() {
  const brand = await readSiteBrand();
  return <HelpPage title="Disclaimer" operator={brand.operator}
    intro={`${brand.name} provides advertising software for adults aged 18 and over. Individuals and agencies publish their own ads.`}>
    <PaymentWarning />
    <div className="help-article">
      <HelpItem icon={LayoutPanelTop} title="Our role">
        <p>We provide the directory, review listings and respond to reports. We don’t act as an escort agency, represent advertisers, arrange meetings or collect money on their behalf. Membership fees pay for advertising space.</p>
      </HelpItem>
      <HelpItem icon={UserRound} title="Who is responsible for an ad?">
        <p>Each advertiser is responsible for the accuracy and legality of their ad and for having permission to use every name, contact detail, photo and video they publish. An agency must have each person’s separate consent.</p>
      </HelpItem>
      <HelpItem icon={BadgeCheck} title="What verification means">
        <p>A verification badge reflects checks on a listing. It cannot guarantee that every claim is true, that the person replying is the person pictured or that an interaction will be safe.</p>
      </HelpItem>
      <HelpItem icon={Hand} title="Consent is always a choice">
        <p>Publishing an ad is never consent to a meeting or any activity. Anyone can say no, change their mind or ask for their content to be removed. You can contact us directly even if an agency manages your listing.</p>
      </HelpItem>
      <HelpItem icon={ExternalLink} title="Calls, messages and external links">
        <p>When you call or message an advertiser, you deal with them directly. We cannot monitor private conversations, control third-party sites or reverse payments you send outside the directory.</p>
        <Link className="text-link" href="/safety">Read the safety guidance</Link>
      </HelpItem>
    </div>
  </HelpPage>;
}
