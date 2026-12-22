import type { Metadata } from "next";
import { Copyright, Flag, Hand, Landmark, LockKeyhole, ShieldAlert } from "lucide-react";
import { SafetyReport } from "@/components/safety-report";
import { HelpItem, HelpPage, PaymentWarning } from "@/components/help-page";

export const metadata: Metadata = { title: "Safety centre", alternates: { canonical: "/safety" } };

export default function Safety() {
  return <HelpPage title="Safety centre" view="safety"
    intro="Protect yourself, report a listing or ask us to take down content that features you.">
    <PaymentWarning />
    <div className="help-article">
      <HelpItem id="removal" icon={Flag} title="Report an ad or request removal">
        <p>Report impersonation, suspected fraud, harassment, exploitation, a possible underage listing or content shared without permission. You can report a person, agency, photo or video without signing in.</p>
        <p>Give us the listing name or link and a short description, even if the ad has disappeared. For payment requests, choose “Other”. Leave out ID documents, banking details and private images.</p>
        <SafetyReport label="Request help or removal" />
      </HelpItem>
      <HelpItem icon={ShieldAlert} title="If someone threatens you">
        <p>Move to a safe place and tell someone you trust. In immediate danger in Kenya, call <a href="tel:999">999</a> or <a href="tel:112">112</a>. Outside Kenya, contact your local emergency services. Our support team handles platform reports and cannot dispatch emergency help.</p>
      </HelpItem>
      <HelpItem icon={Landmark} title="Already sent money?">
        <p>Contact your bank or mobile money provider immediately through its official channels. Ask about a reversal and keep the transaction reference for them. Recovery is not guaranteed. Don’t pay anyone who asks for another fee to return your money.</p>
      </HelpItem>
      <HelpItem icon={LockKeyhole} title="Protect your privacy">
        <p>Keep your address, live location, passwords, M-Pesa PIN and one-time codes private. Don’t approve unexpected payment prompts. If you feel pressured, end the conversation. If you meet someone, choose a public place, tell a trusted person and keep your own way home.</p>
      </HelpItem>
      <HelpItem icon={Hand} title="Withdraw your consent">
        <p>In your dashboard, open Settings → Account and withdraw publication consent to hide your own listing. If an agency manages the ad, choose “Withdraw my consent” in the report form. You don’t need the agency’s permission to contact us.</p>
      </HelpItem>
      <HelpItem id="copyright" icon={Copyright} title="Copyright and DMCA information">
        <p>If someone has used your work without permission, choose “Other” in the <a href="#removal">removal form</a>. Include the listing link and describe your original work. This starts a platform review.</p>
        <a className="text-link" href="https://www.copyright.gov/512/" rel="noreferrer">U.S. Copyright Office guidance on DMCA notices</a>
      </HelpItem>
    </div>
  </HelpPage>;
}
