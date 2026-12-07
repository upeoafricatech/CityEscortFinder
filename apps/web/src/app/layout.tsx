import type { CSSProperties, ReactNode } from "react";
import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import "@fontsource-variable/plus-jakarta-sans";
import "@fontsource-variable/manrope";
import { Footer, Header } from "@/components/chrome";
import { SiteAnnouncements } from "@/components/site-announcements";
import { PwaStatus } from "@/components/pwa";
import { brand } from "@/lib/brand";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(brand.url),
  title: { default: brand.name, template: `%s | ${brand.name}` },
  description: brand.description,
  icons: { icon: brand.icon, apple: brand.icon },
  manifest: "/manifest.webmanifest",
  openGraph: { siteName: brand.name, description: brand.description, type: "website" },
};
export const viewport: Viewport = { viewportFit: "cover" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const themeCookie = (await cookies()).get("directory-theme")?.value;
  const theme = themeCookie === "dark" || themeCookie === "light" ? themeCookie : brand.defaultTheme;
  const tokens = Object.fromEntries(Object.entries(brand.colors).map(([key, value]) => [`--brand-${key}`, value]));
  return (
    <html lang="en" data-theme={theme} style={tokens as CSSProperties}>
      <body>
        <a className="skip-link" href="#main-content">Skip to content</a>
        <SiteAnnouncements />
        <Header defaultLight={theme === "light"} />
        <PwaStatus />
        <main id="main-content" tabIndex={-1}>{children}</main>
        <Footer />
      </body>
    </html>
  );
}
