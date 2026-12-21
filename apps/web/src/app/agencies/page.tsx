import type { Metadata } from "next";
import { CollectionSearch, collectionParams } from "@/components/collection-search";
import { DirectoryRetry } from "@/components/directory-retry";
import "../collections.css";
import Link from "next/link";
import { FeaturedAgencyCards } from "@/components/featured-agencies";
import { Building2 } from "lucide-react";
import type { AgencyRosterPage } from "@/lib/api";
import { publicRead } from "@/lib/public-api";

export const metadata: Metadata = {
  title: "Agencies",
  description: "Browse approved professional agencies by city.",
  alternates: { canonical: "/agencies" },
};

type AgencyPage = {
  next: string | null;
  previous: string | null;
  results: AgencyRosterPage[];
};

export default async function Agencies({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { current, query, params } = collectionParams(await searchParams);
  const list = await publicRead<AgencyPage>(`massage-agencies/?cards=1&${params(current)}`).catch(() => undefined);

  return <section className="wrap directory-page collection-page">
    <nav className="agency-crumbs" aria-label="Breadcrumb">
      <Link href="/">Home</Link><span aria-hidden>›</span><span aria-current="page">Agencies</span>
    </nav>
    <header className="page-heading">
      <p className="eyebrow"><Building2 size={17} aria-hidden /> Business directory</p>
      <h1>Agencies</h1>
      <p>Browse approved professional agencies and studios.</p>
    </header>
    <CollectionSearch path="/agencies" query={query} label="Agency or city" />
    {list === undefined ? <DirectoryRetry message="Agencies are temporarily unavailable." /> : list?.results.length ? <FeaturedAgencyCards agencies={list.results} directory /> : <section className="empty-state">
      <Building2 size={30} aria-hidden />
      <h2>{!list ? "Page unavailable" : query ? "No matching agencies" : "No agencies listed yet"}</h2>
      {current > 1 || query ? <Link className="text-link" href="/agencies">All agencies</Link> :
        <Link className="text-link" href="/contact">Ask about listing an agency</Link>}
    </section>}
    {(list?.next || list?.previous) && <nav className="pagination" aria-label="Agency pages">
      {list.previous && <Link className="button button-secondary" href={`/agencies?${params(current - 1)}`}>Previous page</Link>}
      <span>Page {current}</span>
      {list.next && <Link className="button button-secondary" href={`/agencies?${params(current + 1)}`}>Next page</Link>}
    </nav>}
  </section>;
}
