import type { Metadata } from "next";
import Link from "next/link";
import { DirectoryIcon, tierOptions } from "@/components/tier-icons";
import { EmptyDirectory, ProfileCards } from "@/components/directory-results";
import { LocationFilter } from "@/components/location-filter";
import type { LocationCatalog, ProfilePage } from "@/lib/api";
import { directoryParams, readDirectoryFilters } from "@/lib/directory";
import { publicRead } from "@/lib/public-api";

const directoryChoices = [
  { key: "", label: "All escorts", icon: DirectoryIcon },
  ...Object.entries(tierOptions).map(([key, option]) => ({ key, ...option })),
];

export async function generateMetadata({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}): Promise<Metadata> {
  const { tier } = readDirectoryFilters(await searchParams);
  return {
    title: tier ? `${tier.toUpperCase()} Escorts` : "Browse Escorts",
    alternates: { canonical: tier ? `/discover?tier=${tier}` : "/discover" },
  };
}

export default async function Discover({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const filters = readDirectoryFilters(await searchParams);
  const invalidAgeRange = filters.age_min && filters.age_max && Number(filters.age_min) > Number(filters.age_max);
  const [locations, result] = await Promise.all([
    publicRead<LocationCatalog>("location-catalog/").catch(() => null),
    invalidAgeRange ? Promise.resolve({ profiles: null, unavailable: false }) : publicRead<ProfilePage>(`profiles/?${directoryParams(filters)}`).then((profiles) => ({ profiles, unavailable: false }))
      .catch(() => ({ profiles: null, unavailable: true })),
  ]);
  const { profiles, unavailable } = result;
  const filtered = Boolean(filters.tier || filters.country || filters.region || filters.city || filters.area || filters.q || filters.gender || filters.age_min || filters.age_max);
  function pageLink(page: number) {
    return `/discover?${directoryParams({ ...filters, page })}`;
  }

  const browseParams = new URLSearchParams(directoryParams({ ...filters, tier: "", page: 1 }));
  browseParams.delete("page");

  return (
    <section className="wrap directory-page">
      <div className="page-heading">
        <h1>{filters.tier ? `${filters.tier.toUpperCase()} escorts` : "Browse escorts"}</h1>
        <p>Browse verified escorts by city, neighbourhood, or local area.</p>
      </div>
      <nav className="tier-navigation" aria-label="Escort tiers">
        {directoryChoices.map(({ key, label, icon: Icon }) => {
          const query = new URLSearchParams(browseParams);
          if (key) query.set("tier", key);
          return <Link key={key} className="button button-secondary" href={`/discover?${query}`} aria-current={filters.tier === key ? "page" : undefined}>
            <Icon size={17} aria-hidden data-tier-icon={key || undefined} /> {label}
          </Link>;
        })}
      </nav>
      {locations && <LocationFilter key={directoryParams(filters).toString()} catalog={locations} filters={filters} compact />}
      <section className="directory-section">
        <div className="directory-section-heading">
          <h2>{filtered ? "Search results" : "Browse profiles"}</h2>
          {profiles && <p>{profiles.count.toLocaleString("en")} {profiles.count === 1 ? "profile" : "profiles"}</p>}
        </div>
        {invalidAgeRange ? <p className="notice field-error" role="alert">Maximum age must be at least the minimum age.</p> : profiles?.results.length ? <ProfileCards profiles={profiles.results} /> :
          <EmptyDirectory profiles={profiles} filtered={filtered} missingPage={!profiles && filters.page > 1} unavailable={unavailable} />}
        {(profiles?.previous || profiles?.next) && (
          <nav className="pagination" aria-label="Directory pages">
            {profiles.previous && <Link className="button button-secondary" href={pageLink(filters.page - 1)}>Previous page</Link>}
            <span>Page {filters.page}</span>
            {profiles.next && <Link className="button button-secondary" href={pageLink(filters.page + 1)}>Next page</Link>}
          </nav>
        )}
      </section>
    </section>
  );
}
