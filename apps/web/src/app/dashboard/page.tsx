import Image from "next/image";
import { readSiteBrand } from "@/lib/public-api";
import type { Metadata } from "next";
import Link from "next/link";
import { cookies } from "next/headers";
import { MapPin } from "lucide-react";
import { AccountDashboard } from "@/components/account-dashboard";
import { ThemeSwitch } from "@/components/theme-switch";
import { readMembershipCatalog } from "@/lib/membership-catalog";
import "./dashboard.css";
import "./dashboard-mobile.css";

export const metadata: Metadata = { title: "Dashboard", robots: { index: false, follow: false } };

export default async function Dashboard() {
  const [{ plans }, preferences, brand] = await Promise.all([readMembershipCatalog(), cookies(), readSiteBrand()]);
  const theme = preferences.get("directory-theme")?.value ?? brand.defaultTheme;
  return (
    <section className="account-dashboard">
      <AccountDashboard plans={plans ?? []} hasSessionCookie={preferences.has("sessionid")}
        brand={<Link className="dashboard-brand" href="/dashboard">{brand.logo ? <Image unoptimized src={brand.logo} width={32} height={32} alt="" style={{objectFit:"contain"}} /> : <span><MapPin size={21} aria-hidden /></span>}{brand.name}</Link>}
        theme={<ThemeSwitch defaultLight={theme === "light"} />} />
    </section>
  );
}
