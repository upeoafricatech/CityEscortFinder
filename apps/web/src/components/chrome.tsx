import Image from "next/image";
import Link from "next/link";
import { Suspense } from "react";
import { MapPin, UserRound } from "lucide-react";
import { PrimaryNavigation } from "./primary-navigation";
import { ThemeSwitch } from "./theme-switch";

type Identity = { name: string; logo?: string };

function BrandLink({ name, logo }: Identity) {
  return (
    <Link className="brand" href="/">
      {logo ? <Image unoptimized src={logo} alt="" width={36} height={36} style={{objectFit:"contain"}} /> : <span className="brand-mark"><MapPin size={23} aria-hidden /></span>}
      <span className="brand-name">{name}</span>
    </Link>
  );
}

export function Header({ defaultLight, logo, name }: Identity & { defaultLight: boolean }) {
  return (
    <header className="site-header">
      <div className="wrap header-inner">
        <BrandLink name={name} logo={logo} />
        <Suspense><PrimaryNavigation /></Suspense>
        <div className="header-actions">
          <ThemeSwitch defaultLight={defaultLight} />
          <Link className="header-account" href="/dashboard" aria-label="Account"><UserRound size={17} aria-hidden /><span>Account</span></Link>
        </div>
      </div>
    </header>
  );
}

export function Footer({ logo, name, description }: Identity & { description: string }) {
  return (
    <>
      <footer className="site-footer">
        <div className="wrap footer-inner">
          <div className="footer-brand"><BrandLink name={name} logo={logo} /><p>{description}</p></div>
          <nav className="footer-links" aria-label="Footer navigation">
            <Link href="/escorts">Escorts</Link>
            <Link href="/locations">Locations</Link>
            <Link href="/install">Install app</Link>
            <Link href="/pricing">Pricing</Link>
            <Link href="/guides">Guides</Link>
            <Link href="/agencies">Agencies</Link>
            <Link href="/blog">Our Blog</Link>
            <Link href="/contact">Contact Us</Link>
          </nav>
          <nav className="footer-links footer-legal" aria-label="Legal and safety">
            <Link href="/safety">Safety</Link>
            <Link href="/privacy">Privacy Policy</Link>
            <Link href="/terms">Terms of Use</Link>
            <Link href="/disclaimer">Disclaimer</Link>
          </nav>
          <p className="footer-age">For adults aged 18 and over.</p>
        </div>
      </footer>
    </>
  );
}
