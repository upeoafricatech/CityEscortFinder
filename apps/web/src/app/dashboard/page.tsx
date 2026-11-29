import type { Metadata } from "next";
import { AccountDashboard } from "@/components/account-dashboard";

export const metadata: Metadata = { title: "Your account", robots: { index: false, follow: false } };

export default function Dashboard() {
  return (
    <section className="wrap page">
      <div className="page-heading"><p className="eyebrow">Your account</p><h1>Profile workspace</h1><p>Manage your draft and public visibility.</p></div>
      <AccountDashboard />
    </section>
  );
}
