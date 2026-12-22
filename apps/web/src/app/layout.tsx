import type { CSSProperties, ReactNode } from "react";
import type { Metadata, Viewport } from "next";
import { readSiteBrand } from "@/lib/public-api";
import { cookies } from "next/headers";
import "@fontsource-variable/plus-jakarta-sans";
import "@fontsource-variable/manrope";
import { Footer, Header } from "@/components/chrome";
import { SiteAnnouncements } from "@/components/site-announcements";
import { PwaStatus } from "@/components/pwa";
import { AudienceMeasurement } from "@/components/audience-measurement";
import { NavigationIdentity } from "@/components/navigation-identity";
import { MobileTabs } from "@/components/mobile-tabs";
import "./globals.css";
import "./mobile.css";

export async function generateMetadata(): Promise<Metadata> {
  const brand = await readSiteBrand();
  return {
    verification: brand.verification ? { google: brand.verification } : undefined,
    metadataBase: new URL(brand.url),
    title: { default: brand.name, template: `%s | ${brand.name}` },
    description: brand.description,
    icons: { icon: brand.favicon, apple: brand.appIcon || brand.icon },
    manifest: "/manifest.webmanifest",
    openGraph: { siteName: brand.name, description: brand.description, type: "website" },
  };
}
export const viewport: Viewport = { viewportFit: "cover" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const [brand, jar] = await Promise.all([readSiteBrand(), cookies()]);
  const themeCookie = jar.get("directory-theme")?.value;
  const theme = themeCookie === "dark" || themeCookie === "light" ? themeCookie : brand.defaultTheme;
  const tokens = Object.fromEntries(Object.entries(brand.colors).map(([key, value]) => [`--brand-${key}`, value]));
  return (
    <html lang="en" data-theme={theme} data-system-theme={themeCookie === "system"} style={tokens as CSSProperties}>
      <body>
        <a className="skip-link" href="#main-content">Skip to content</a>
        <SiteAnnouncements />
        <NavigationIdentity>
          <Header name={brand.name} logo={brand.logo} defaultLight={theme === "light"} />
          <PwaStatus />
          <main id="main-content" tabIndex={-1}>{children}{brand.measurement && <AudienceMeasurement />}</main>
          <Footer name={brand.name} logo={brand.logo} />
          <MobileTabs />
        </NavigationIdentity>
      </body>
    </html>
  );
}
