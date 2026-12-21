import { BrandIdentity } from "@/components/brand-identity";
import { readSiteBrand } from "@/lib/public-api";
import type { Metadata } from "next";
import Link from "next/link";
import { cookies } from "next/headers";
import { AgencyWorkspace } from "@/components/agency-workspace";
import { ThemeSwitch } from "@/components/theme-switch";
import "../../onboarding/onboarding.css";
import "../dashboard.css";
import "../dashboard-mobile.css";

export const metadata: Metadata = { title: "Agency dashboard", robots: { index: false, follow: false } };

export default async function AgencyDashboard() {
  const [preferences, brand] = await Promise.all([cookies(), readSiteBrand()]);
  const theme = preferences.get("directory-theme")?.value ?? brand.defaultTheme;
  return (
    <section className="account-dashboard">
      <AgencyWorkspace
        brand={<Link className="dashboard-brand" href="/dashboard"><BrandIdentity name={brand.name} logo={brand.logo} size={34} /></Link>}
        theme={<ThemeSwitch defaultLight={theme === "light"} />} />
    </section>
  );
}
