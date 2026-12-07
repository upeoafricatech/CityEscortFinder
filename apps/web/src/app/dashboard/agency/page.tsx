import type { Metadata } from "next";
import Link from "next/link";
import { AgencyWorkspace } from "@/components/agency-workspace";
import "../dashboard.css";

export const metadata: Metadata = { title: "Agency workspace", robots: { index: false, follow: false } };

export default function AgencyWorkspacePage() {
  return <main className="wrap directory-page">
    <Link href="/dashboard" className="text-link">Back to dashboard</Link>
    <AgencyWorkspace />
  </main>;
}
