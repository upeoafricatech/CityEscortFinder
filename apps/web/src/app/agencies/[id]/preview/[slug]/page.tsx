import { notFound, redirect } from "next/navigation";
import { DirectoryRetry } from "@/components/directory-retry";
import { localProfiles } from "@/lib/agency-preview";
import type { AgencyRosterPage } from "@/lib/api";
import { publicRead } from "@/lib/public-api";
import "@/components/agency-directory.css";

export const metadata = { title: "Local profile preview", robots: { index: false, follow: false } };

export default async function Preview({ params }: { params: Promise<{ id: string; slug: string }> }) {
  const { id, slug } = await params;
  if (id !== "1" || process.env.LOCAL_AGENCY_PREVIEW !== "bang-spot") notFound();
  const agency = await publicRead<AgencyRosterPage>("massage-agencies/1/").catch(() => undefined);
  if (agency === undefined) return <DirectoryRetry message="Agency temporarily unavailable." />;
  if (!agency) notFound();
  const people = await localProfiles(agency);
  const i = people.findIndex(p => p.name.toLowerCase() === slug);
  if (i < 0) notFound();
  redirect(people[i].href);
}
