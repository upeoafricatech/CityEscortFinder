import type { Metadata } from "next";
import Link from "next/link";
import { Building2, ExternalLink, MapPin } from "lucide-react";
import type { City } from "@/lib/api";
import { publicRead } from "@/lib/public-api";

export const metadata: Metadata = {
  title: "Agencies",
  description: "Browse approved professional agencies by city.",
  alternates: { canonical: "/agencies" },
};

type AgencyPage = {
  next: string | null;
  previous: string | null;
  results: { id: number; name: string; description: string; website: string; city: City }[];
};

export default async function Agencies({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { page } = await searchParams;
  const current = typeof page === "string" && /^\d{1,7}$/.test(page) ? Math.max(1, Number(page)) : 1;
  const list = await publicRead<AgencyPage>(`massage-agencies/?page=${current}`).catch(() => null);

  return <section className="wrap directory-page">
    <header className="page-heading">
      <p className="eyebrow"><Building2 size={17} aria-hidden /> Business directory</p>
      <h1>Agencies</h1>
      <p>Browse approved professional agencies and studios.</p>
    </header>
    {list?.results.length ? <div className="editorial-grid">
      {list.results.map(({ id, name, description, website, city }) => <article key={id} className="panel stack">
        <h2>{name}</h2>
        <p className="editorial-location"><MapPin size={16} aria-hidden />{city.name}, {city.country}</p>
        {description && <p>{description}</p>}
        {website && <a className="text-link" href={website}>Visit agency website <ExternalLink size={15} aria-hidden /></a>}
      </article>)}
    </div> : <section className="empty-state">
      <h2>{!list && current > 1 ? "Page unavailable" : !list ? "Agency directory temporarily unavailable" : "No agencies listed yet"}</h2>
      {current > 1 ? <Link className="text-link" href="/agencies">Back to agencies</Link> :
        <p>Professional agencies can <Link className="text-link" href="/contact">contact us</Link> about joining the directory.</p>}
    </section>}
    {(list?.next || list?.previous) && <nav className="pagination" aria-label="Agency pages">
      {list.previous && <Link className="button button-secondary" href={`/agencies?page=${current - 1}`}>Previous page</Link>}
      {list.next && <Link className="button button-secondary" href={`/agencies?page=${current + 1}`}>Next page</Link>}
    </nav>}
  </section>;
}
