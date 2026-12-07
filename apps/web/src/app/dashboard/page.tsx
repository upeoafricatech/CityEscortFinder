import type { Metadata } from "next";
import Link from "next/link";
import { cookies } from "next/headers";
import { ArrowUpRight, MapPin } from "lucide-react";
import { AccountDashboard } from "@/components/account-dashboard";
import { DashboardNotices } from "@/components/dashboard-notices";
import { ThemeSwitch } from "@/components/theme-switch";
import { brand } from "@/lib/brand";
import { readMembershipCatalog } from "@/lib/membership-catalog";
import "./dashboard.css";

export const metadata: Metadata = { title: "Dashboard", robots: { index: false, follow: false } };

export default async function Dashboard() {
  const [{ plans }, preferences] = await Promise.all([readMembershipCatalog(), cookies()]);
  const theme = preferences.get("directory-theme")?.value ?? brand.defaultTheme;
  return (
    <section className="account-dashboard">
      <header className="dashboard-bar">
        <Link className="dashboard-brand" href="/dashboard"><span><MapPin size={21} aria-hidden /></span>{brand.name}</Link>
        <div className="dashboard-bar-actions">
          <Link href="/" className="dashboard-directory" aria-label="View directory"><span>View directory</span> <ArrowUpRight size={16} aria-hidden /></Link>
          <DashboardNotices enabled={preferences.has("sessionid")} />
          <ThemeSwitch defaultLight={theme === "light"} />
        </div>
      </header>
      <AccountDashboard plans={plans ?? []} hasSessionCookie={preferences.has("sessionid")} />
    </section>
  );
}
