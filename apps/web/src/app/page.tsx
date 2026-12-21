import { previewPage, sampleCovers } from "@/lib/individual-preview";
import { randomInt } from "node:crypto";
import { ArrowRight, Shuffle, MapPin } from "lucide-react";
import type { Metadata } from "next";
import Image from "next/image";
import { DirectoryRetry } from "@/components/directory-retry";
import Link from "next/link";
import { Fragment } from "react";
import { FeaturedAgencyCards } from "@/components/featured-agencies";
import { ProfileCards } from "@/components/directory-results";
import { LocationFilter } from "@/components/location-filter";
import type { AgencyRosterPage, LocationCatalog, ProfilePage } from "@/lib/api";
import { directoryParams, readDirectoryFilters, searchHref, type DirectoryFilters } from "@/lib/directory";
import { publicRead, readSiteBrand } from "@/lib/public-api";

export async function generateMetadata(): Promise<Metadata> {
  const brand = await readSiteBrand();
  return {
    title: { absolute: `${brand.name} | Verified Escorts` },
    description: brand.description,
    alternates: { canonical: "/" },
  };
}

const destinations = [
  { country: "KE", cities: ["Nairobi", "Mombasa", "Ukunda", "Malindi", "Kiambu", "Kilifi", "Kisumu", "Machakos", "Eldoret", "Voi"] },
  { country: "UG", cities: ["Kampala", "Entebbe", "Jinja"] },
  { country: "TZ", cities: ["Dar es Salaam", "Arusha", "Mwanza"] },
  { country: "ZA", cities: ["Johannesburg", "Cape Town", "Durban"] },
];

const maxShuffleSeed = 2_147_483_647;

function listingLink(filters: DirectoryFilters, page: number, shuffle: number) {
  const params = directoryParams({...filters, page});
  if (page === 1) params.delete("page");
  if (filters.sort === "recent") params.delete("sort");
  if (shuffle) params.set("shuffle", String(shuffle));
  return searchHref(params, true);
}

export default async function Home({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const filters = readDirectoryFilters(params);
  const { page, city, region, country, q, age_min, age_max, gender, tier, area } = filters;
  const filtered = Boolean(city || country || region || area || tier || gender || q || age_min || age_max || filters.sort === "name");
  const seed = typeof params.shuffle === "string" && /^\d{1,10}$/.test(params.shuffle) ? Number(params.shuffle) : 0;
  const shuffle = seed <= maxShuffleSeed ? seed : 0;
  const nextShuffle = (shuffle + randomInt(1, maxShuffleSeed) - 1) % maxShuffleSeed + 1;
  const query = directoryParams(filters);
  query.set("tier", tier || "all");
  if (shuffle) query.set("shuffle", String(shuffle));
  const [brand, catalog, live, agencies] = await Promise.all([
    readSiteBrand(),
    publicRead<LocationCatalog>("location-catalog/?covers=1").catch(() => null),
    publicRead<ProfilePage>(`profiles/featured/?${query}`).catch(() => undefined),
    page === 1 && !(area || gender || age_min || age_max || tier) ? publicRead<AgencyRosterPage[]>("massage-agencies/featured/").catch(() => null) : null,
  ]);
  const listings = page === 1 && live ? await previewPage(live, catalog, filters) : live;
  const matchingAgencies = (agencies ?? []).filter(a =>
    (!city || a.city.id === city) && (!region || String(a.city.region_id) === region) &&
    (!country || a.city.country === country) && (!q || a.name.toLowerCase().includes(q.toLowerCase())));
  const closed = catalog?.countries.find(item => item.code === country && !item.enabled);
  const markets = destinations.flatMap((destination) => {
    const country = catalog?.countries.find((item) => item.code === destination.country);
    if (!country) return [];
    const cities = destination.cities.flatMap((name) =>
      catalog?.cities.find((city) => city.country === country.code && city.name === name) ?? [],
    );
    return [{ country, cities }];
  });

  const covers = await sampleCovers();
  const shortcuts = ["Nairobi", "Mombasa", "Kisumu"].flatMap(name =>
    catalog?.cities.find(city => city.name === name && city.country === "KE") ?? []);
  const kenyaOpen = catalog?.countries.some(country => country.code === "KE" && country.enabled);
  const outage = !catalog && listings === undefined;
  return (
    <div className="home-layout">
      <section className="home-intro">
        <h1>{["Find verified escorts", "Find your city. Meet someone new."].includes(brand.tagline) ? "Find verified escorts near you" : brand.tagline}</h1>
        <p className="home-destinations">
          {brand.name} helps you find verified escorts near you. Browse {markets.length ? markets.map(({ country, cities }, index) => (
            <Fragment key={country.code}>
              {index > 0 && (index === markets.length - 1 ? ", and " : ", ")}
              <Link href={`/?country=${country.code}#featured-listings`}>{country.name}</Link>
              {cities.length > 0 && <>, including {cities.map((city, cityIndex) => (
                <Fragment key={city.id}>
                  {cityIndex > 0 && (cityIndex === cities.length - 1 ? " and " : ", ")}<Link href={`/?country=${city.country}&city=${city.id}#featured-listings`}>{city.name}</Link>
                </Fragment>
              ))}</>}
            </Fragment>
          )) : "Kenya, Uganda, Tanzania and South Africa"}. Pick a city or town, then narrow your search to the neighbourhood you know.
        </p>
        <Link className="button button-primary home-listing-signup" href="/onboarding">
          List your profile <ArrowRight size={16} aria-hidden />
        </Link>
      </section>

      <aside className="home-filters" aria-label="Location filters">
        {catalog ? <LocationFilter catalog={catalog} key={query.toString()} filters={filters} sidebar /> :
          <DirectoryRetry message={outage ? "We couldn’t load locations or listings." : "Location search is temporarily unavailable."} />}
      </aside>

      {catalog && <section className="city-shortcuts" aria-label="Explore by city">
        <div className="city-heading"><h2>Explore by city</h2>
          <Link href="/locations">All locations <ArrowRight size={16} aria-hidden /></Link>
        </div>
        {shortcuts.length > 0 && <>
          <div className="city-photos">
            {shortcuts.map(city => <Link key={city.id} href={`/?country=${city.country}&city=${city.id}#featured-listings`} prefetch={false}>
              <Image unoptimized={covers.has(city.name) || !!city.cover_photo_id} src={covers.has(city.name) ? `/preview-media/${covers.get(city.name)}.webp` : city.cover_photo_id ? `/api/v1/photos/${city.cover_photo_id}/file/` : `/destinations/${city.name.toLowerCase()}.webp`} fill alt="" sizes="33vw" loading="eager" />
              <span><MapPin size={14} aria-hidden />{city.name}</span>
            </Link>)}
          </div>
          {!kenyaOpen && <p>Listings in Kenya are currently closed.</p>}
        </>}
      </section>}

      <section className="home-content" id="featured-listings" aria-label="Escort listings">
        {filtered && <div className="home-listing-toolbar">
          <h2>Search results</h2>
          <Link className="text-link" href="/#featured-listings">Clear filters</Link>
        </div>}
        {closed && <p>Public listings in {closed.name} are currently closed.</p>}
        <FeaturedAgencyCards agencies={matchingAgencies} action={listings && listings.count > 1 && filters.sort !== "name" &&
          <Link className="home-shuffle" href={listingLink(filters, 1, nextShuffle)} prefetch={false}>
            <Shuffle size={16} aria-hidden /> Shuffle
          </Link>
        } />
        {outage ? null : listings?.results.length ? <ProfileCards profiles={listings.results} /> :
          listings === undefined ? <DirectoryRetry message="Listings are temporarily unavailable." /> :
          listings === null ? <p>Page unavailable. <Link className="text-link" href={listingLink(filters, 1, shuffle)}>Back to the first page</Link></p> :
          <div className="home-empty"><h3>{filtered ? "No matching profiles" : "No individual listings yet."}</h3>
            <p>{filtered ? "Try a different name or location." : "Approved listings will appear here when available."}</p></div>}
        {(listings?.previous || listings?.next) && (
          <nav className="pagination" aria-label="Listing pages">
            {listings.previous && <Link className="button button-secondary" href={listingLink(filters, page - 1, shuffle)}>Previous page</Link>}
            <span aria-current="page">Page {page}</span>
            {listings.next && <Link className="button button-secondary" href={listingLink(filters, page + 1, shuffle)}>Next page</Link>}
          </nav>
        )}
      </section>
    </div>
  );
}
