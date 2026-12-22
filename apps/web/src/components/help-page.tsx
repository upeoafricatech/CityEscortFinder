import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowUpRight, CircleAlert, Flag, Headphones, Mail, Phone, type LucideIcon } from "lucide-react";
import { readSiteBrand } from "@/lib/public-api";
import { WhatsAppIcon } from "./whatsapp-icon";
import "./help-page.css";

type HelpProps = {
  title: string;
  intro: string;
  children: ReactNode;
  view?: "contact" | "safety" | "policy" | "install";
  operator?: string;
};

export async function HelpPage({ title, intro, children, view = "policy", operator }: HelpProps) {
  const { contact, hotline } = await readSiteBrand();
  const phone = hotline.replaceAll(" ", "");
  const hasSupport = !!(contact || phone);
  const sidebar = (
    <aside className="help-aside" aria-label="Support options">
      {hasSupport && <section className="help-support">
        <h2><Headphones size={22} aria-hidden />Platform support</h2>
        {phone && <>
          <p>WhatsApp and calls</p>
          <a className="help-phone" href={"tel:" + phone}><Phone size={19} aria-hidden />{hotline}</a>
          <a className="help-chat" href={"https://wa.me/" + phone.slice(1)} rel="noreferrer" target="_blank">
            <WhatsAppIcon size={21} />Chat on WhatsApp<ArrowUpRight size={16} aria-hidden />
          </a>
          <p className="help-reply">Guaranteed reply on WhatsApp</p>
        </>}
        {contact && <a className="help-mail" href={"mailto:" + contact}><Mail size={17} aria-hidden /><span>{contact}</span></a>}
      </section>}
      {view !== "safety" && <section className="help-report">
        <h2>Report a concern</h2>
        <p>Flag a listing or ask us to remove your content. No sign-in required.</p>
        <Link href="/safety" className="text-link"><Flag size={16} aria-hidden />Request help or removal</Link>
      </section>}
      {view !== "contact" && <Link className="help-more" href="/contact">Contact and support<ArrowUpRight size={16} aria-hidden /></Link>}
    </aside>
  );
  return (
    <div className="wrap help-page">
      <header className="page-heading">
        <h1>{title}</h1>
        <p>{intro}</p>
        {operator && <p className="help-operator">Operated by {operator}</p>}
      </header>
      <div className="help-layout">
        {view === "contact" && sidebar}
        <div className="help-content">{children}</div>
        {view !== "contact" && sidebar}
      </div>
    </div>
  );
}

export function HelpItem({ icon: Icon, title, id, children }: {
  icon: LucideIcon; title: string; id?: string; children: ReactNode;
}) {
  return <section className="help-item" id={id}>
    <Icon size={21} aria-hidden />
    <div><h2>{title}</h2>{children}</div>
  </section>;
}

export function PaymentWarning() {
  return <section className="help-warning">
    <CircleAlert size={23} aria-hidden />
    <div>
      <h2>Never send money in advance</h2>
      <p>Don’t send an escort or agency a deposit, transport fare or “verification fee”, even for a verified listing. If someone pressures you to pay, stop the conversation and report the ad.</p>
    </div>
  </section>;
}
