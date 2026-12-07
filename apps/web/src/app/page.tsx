import { randomInt } from "node:crypto";
import { Shuffle } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Fragment } from "react";
import { FeaturedAgencyCards } from "@/components/featured-agencies";
import { ProfileCards } from "@/components/directory-results";
import { LocationFilter } from "@/components/location-filter";
import { tierOptions } from "@/components/tier-icons";
import type { AgencyRosterPage, DirectoryTier, LocationCatalog, ProfilePage } from "@/lib/api";
import { brand } from "@/lib/brand";
import { defaultFilters, readDirectoryFilters, townLink } from "@/lib/directory";
import { publicRead } from "@/lib/public-api";

export const metadata: Metadata = {
  title: { absolute: `${brand.name} | Verified Escorts` },
  description: `${brand.name} helps you browse verified escorts by city and neighbourhood in Kenya, Uganda, Tanzania and South Africa.`,
  alternates: { canonical: "/" },
};

const destinations = [
  { country: "KE", cities: ["Nairobi", "Mombasa", "Ukunda", "Malindi", "Kiambu", "Kilifi", "Kisumu", "Machakos", "Eldoret", "Voi"] },
  { country: "UG", cities: ["Kampala", "Entebbe", "Jinja"] },
  { country: "TZ", cities: ["Dar es Salaam", "Arusha", "Mwanza"] },
  { country: "ZA", cities: ["Johannesburg", "Cape Town", "Durban"] },
];

const maxShuffleSeed = 2_147_483_647;
const listingPageSize = 100;

function listingLink(page: number, tier: DirectoryTier | "", shuffle: number) {
  const params = new URLSearchParams();
  if (page !== 1) params.set("page", String(page));
  if (tier) params.set("tier", tier);
  if (shuffle) params.set("shuffle", String(shuffle));
  const query = params.toString();
  return `/${query ? `?${query}` : ""}#featured-listings`;
}

export default async function Home({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const { page, tier } = readDirectoryFilters(params);
  const seed = typeof params.shuffle === "string" && /^\d{1,10}$/.test(params.shuffle) ? Number(params.shuffle) : 0;
  const shuffle = seed <= maxShuffleSeed ? seed : 0;
  const nextShuffle = (shuffle + randomInt(1, maxShuffleSeed) - 1) % maxShuffleSeed + 1;
  const query = new URLSearchParams({ page: String(page), tier: tier || "all" });
  if (shuffle) query.set("shuffle", String(shuffle));
  const [catalog, listings, agencies] = await Promise.all([
    publicRead<LocationCatalog>("location-catalog/").catch(() => null),
    publicRead<ProfilePage>(`profiles/featured/?${query}`).catch(() => undefined),
    page === 1 && !tier ? publicRead<AgencyRosterPage[]>("massage-agencies/featured/").catch(() => null) : null,
  ]);
  const shown = listings?.results.length ?? 0;
  const offset = (page - 1) * listingPageSize;
  const count = new Intl.NumberFormat("en-KE");
  const from = shown ? offset + 1 : 0;
  const through = shown ? offset + shown : 0;
  const markets = destinations.flatMap((destination) => {
    const country = catalog?.countries.find((item) => item.code === destination.country);
    if (!country) return [];
    const cities = destination.cities.flatMap((name) =>
      catalog?.cities.find((city) => city.country === country.code && city.name === name) ?? [],
    );
    return [{ country, cities }];
  });

  return (
    <div className="home-layout">
      <section className="home-intro">
        <h1>{["Find verified escorts", "Find your city. Meet someone new."].includes(brand.tagline) ? "Find verified escorts near you" : brand.tagline}</h1>
        <p className="home-destinations">
          {brand.name} helps you find verified escorts near you. Browse {markets.length ? markets.map(({ country, cities }, index) => (
            <Fragment key={country.code}>
              {index > 0 && (index === markets.length - 1 ? ", and " : ", ")}
              <Link href={`/escorts?country=${country.code}`}>{country.name}</Link>
              {cities.length > 0 && <>, including {cities.map((city, cityIndex) => (
                <Fragment key={city.id}>
                  {cityIndex > 0 && (cityIndex === cities.length - 1 ? " and " : ", ")}<Link href={townLink(city)}>{city.name}</Link>
                </Fragment>
              ))}</>}
            </Fragment>
          )) : "Kenya, Uganda, Tanzania and South Africa"}. Pick a city or town, then narrow your search to the neighbourhood you know.
        </p>
      </section>

      <aside className="home-filters" aria-label="Location filters">
        {catalog ? <LocationFilter catalog={catalog} filters={defaultFilters} sidebar /> :
          <p role="status">Location search is temporarily unavailable.</p>}
      </aside>

      <section className="home-content" id="featured-listings" aria-label="Escort listings">
        <FeaturedAgencyCards agencies={agencies ?? []} />
        <div className="home-listing-toolbar">
          {listings && (
            <p className="home-listing-count">
              {shown > 1 ? `${count.format(from)}–${count.format(through)}` : count.format(from)} of {count.format(listings.count)} {listings.count === 1 ? "listing" : "listings"}
            </p>
          )}
          <div className="home-listing-actions">
            <Link className="home-shuffle" href={listingLink(1, tier, nextShuffle)} prefetch={false}>
              <Shuffle size={16} aria-hidden /> Shuffle
            </Link>
            <nav className="home-tier-switch" aria-label="Listing tier">
              <Link href={listingLink(1, "", shuffle)} aria-current={tier ? undefined : "true"}>All</Link>
              {(["vip", "vvip"] as const).map((value) => {
                const { label, icon: Icon } = tierOptions[value];
                return (
                  <Link key={value} href={listingLink(1, value, shuffle)} aria-current={tier === value ? "true" : undefined}>
                    <Icon size={15} aria-hidden data-tier-icon={value} /> {label}
                  </Link>
                );
              })}
            </nav>
          </div>
        </div>
        {listings?.results.length ? <ProfileCards profiles={listings.results} /> :
          listings === undefined ? <p role="status">Listings are temporarily unavailable.</p> :
          listings === null ? <p>Page unavailable. <Link className="text-link" href={listingLink(1, tier, shuffle)}>Back to the first page</Link></p> :
          <p>{tier ? `No ${tierOptions[tier].label} listings yet.` : "No public listings yet."}</p>}
        {(listings?.previous || listings?.next) && (
          <nav className="pagination" aria-label="Listing pages">
            {listings.previous && <Link className="button button-secondary" href={listingLink(page - 1, tier, shuffle)}>Previous page</Link>}
            <span aria-current="page">Page {page}</span>
            {listings.next && <Link className="button button-secondary" href={listingLink(page + 1, tier, shuffle)}>Next page</Link>}
          </nav>
        )}
      </section>
    </div>
  );
}
