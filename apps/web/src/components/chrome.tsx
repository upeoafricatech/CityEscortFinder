import { BrandIdentity } from "./brand-identity";
import Link from "next/link";
import { Suspense } from "react";
import { Copyright, Shield } from "lucide-react";
import { DesktopAccount } from "./navigation-identity";
import { PrimaryNavigation } from "./primary-navigation";
import { ThemeSwitch } from "./theme-switch";

type Identity = { name: string; logo: string };

function BrandLink({ name, logo }: Identity) {
  return (
    <Link className="brand" href="/">
      <BrandIdentity name={name} logo={logo} />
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
          <DesktopAccount />
        </div>
      </div>
    </header>
  );
}

export function Footer({ logo, name }: Identity) {
  return (
    <footer className="site-footer">
      <div className="wrap">
        <div className="footer-toolbar">
          <BrandLink name={name} logo={logo} />
          <nav className="footer-legal" aria-label="Legal and safety">
            <Link href="/safety">Safety centre</Link>
            <Link href="/privacy">Privacy policy</Link>
            <Link href="/terms">Terms of use</Link>
            <Link href="/disclaimer">Disclaimer</Link>
          </nav>
          <Link className="footer-install" href="/install">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
              <svg x="3" y="1" width="18" height="16" viewBox="0 0 18 16" overflow="hidden">
                <g className="install-arrows"><path d="M9 -14v12m-5-5 5 5 5-5M9 2v12m-5-5 5 5 5-5" /></g>
              </svg>
              <path d="M3 16v3a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-3" />
            </svg>
            Install app
          </Link>
        </div>
        <div className="footer-notice">
          <div className="footer-rights">
            <span className="footer-age">18+</span>
            <Link href="/privacy#data-rights" aria-label="GDPR information and data requests">
              <Shield size={18} aria-hidden />GDPR
            </Link>
            <Link href="/safety#copyright" aria-label="DMCA information and copyright reports">
              <Copyright size={18} aria-hidden />DMCA
            </Link>
          </div>
          <p>{name} is an advertising directory for adults aged 18 and over. We don’t operate an escort agency, arrange bookings or handle payments for services. Advertisers are responsible for their listings. Use your judgment when contacting them or following external links.</p>
        </div>
      </div>
    </footer>
  );
}
