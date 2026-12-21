import { previewPage } from "@/lib/individual-preview";
import type { Metadata } from "next";
import { DirectoryRetry } from "@/components/directory-retry";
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
    alternates: { canonical: tier ? `/escorts?tier=${tier}` : "/escorts" },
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
  const { unavailable } = result;
  const profiles = filters.page === 1 ? await previewPage(result.profiles, locations, filters) : result.profiles;
  const city = filters.city || locations?.areas.find(area => area.id === filters.area)?.city;
  const country = filters.country || locations?.cities.find(item => item.id === city)?.country
    || locations?.regions.find(region => String(region.id) === filters.region)?.country;
  const closed = locations?.countries.find(item => item.code === country && !item.enabled);
  const outage = !locations && unavailable;
  const filtered = Boolean(filters.tier || filters.country || filters.region || filters.city || filters.area || filters.q || filters.gender || filters.age_min || filters.age_max);
  function pageLink(page: number) {
    return `/escorts?${directoryParams({ ...filters, page })}`;
  }

  const browseParams = new URLSearchParams(directoryParams({ ...filters, tier: "", page: 1 }));
  browseParams.delete("page");

  return (
    <section className="wrap directory-page">
      <div className="page-heading">
        <h1>{filters.tier ? `${filters.tier.toUpperCase()} escorts` : "Browse escorts"}</h1>
        <p>Browse verified escorts by city, neighbourhood, or local area.</p>
      </div>
      {!outage && <nav className="tier-navigation" aria-label="Escort tiers">
        {directoryChoices.map(({ key, label, icon: Icon }) => {
          const query = new URLSearchParams(browseParams);
          if (key) query.set("tier", key);
          return <Link key={key} className="button button-secondary" href={`/escorts?${query}`} aria-current={filters.tier === key ? "page" : undefined}>
            <Icon size={17} aria-hidden data-tier-icon={key || undefined} /> {label}
          </Link>;
        })}
      </nav>}
      {locations ? <LocationFilter key={directoryParams(filters).toString()} catalog={locations} filters={filters} compact /> :
        <DirectoryRetry message={outage ? "We couldn’t load locations or listings." : "Location search is temporarily unavailable."} />}
      {!outage && <section className="directory-section">
        <div className="directory-section-heading">
          <h2>{filtered ? "Search results" : "Browse profiles"}</h2>
          {profiles && <p>{profiles.count.toLocaleString("en")} {profiles.count === 1 ? "profile" : "profiles"}</p>}
        </div>
        {invalidAgeRange ? <p className="notice field-error" role="alert">Maximum age must be at least the minimum age.</p> : unavailable ? <DirectoryRetry message="Listings are temporarily unavailable." /> :
          closed ? <div className="directory-empty"><p>Public listings in {closed.name} are currently closed.</p>
            <Link className="button button-secondary" href="/locations">Other locations</Link></div> : profiles?.results.length ? <ProfileCards profiles={profiles.results} /> :
          <EmptyDirectory profiles={profiles} filtered={filtered} missingPage={!profiles && filters.page > 1} unavailable={unavailable} />}
        {(profiles?.previous || profiles?.next) && (
          <nav className="pagination" aria-label="Directory pages">
            {profiles.previous && <Link className="button button-secondary" href={pageLink(filters.page - 1)}>Previous page</Link>}
            <span>Page {filters.page}</span>
            {profiles.next && <Link className="button button-secondary" href={pageLink(filters.page + 1)}>Next page</Link>}
          </nav>
        )}
      </section>}
    </section>
  );
}
