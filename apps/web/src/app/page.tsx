import { randomInt } from "node:crypto";
import { ArrowRight, Shuffle, MapPin, CirclePlus } from "lucide-react";
import type { Metadata } from "next";
import Image from "next/image";
import { DirectoryRetry } from "@/components/directory-retry";
import Link from "next/link";
import { Fragment } from "react";
import { FeaturedAgencyCards } from "@/components/featured-agencies";
import { ProfileCards } from "@/components/directory-results";
import { LocationFilter } from "@/components/location-filter";
import { tierOptions } from "@/components/tier-icons";
import type { AgencyRosterPage, DirectoryTier, LocationCatalog, ProfilePage } from "@/lib/api";
import { defaultFilters, readDirectoryFilters, townLink } from "@/lib/directory";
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
  const [brand, catalog, listings, agencies] = await Promise.all([
    readSiteBrand(),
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
              <Link href={`/escorts?country=${country.code}`}>{country.name}</Link>
              {cities.length > 0 && <>, including {cities.map((city, cityIndex) => (
                <Fragment key={city.id}>
                  {cityIndex > 0 && (cityIndex === cities.length - 1 ? " and " : ", ")}<Link href={townLink(city)}>{city.name}</Link>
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
        {catalog ? <LocationFilter catalog={catalog} filters={{ ...defaultFilters, tier }} sidebar /> :
          <DirectoryRetry message={outage ? "We couldn’t load locations or listings." : "Location search is temporarily unavailable."} />}
      </aside>

      {catalog && <section className="city-shortcuts" aria-label="Explore by city">
        <div className="city-heading"><h2>Explore by city</h2>
          <Link href="/locations">All locations <ArrowRight size={16} aria-hidden /></Link>
        </div>
        {shortcuts.length > 0 && <>
          <div className="city-photos">
            {shortcuts.map(city => <Link key={city.id} href={townLink(city) + (tier ? `&tier=${tier}` : "")} prefetch={false}>
              <Image src={`/destinations/${city.name.toLowerCase()}.webp`} fill alt="" sizes="33vw" loading="eager" />
              <span><MapPin size={14} aria-hidden />{city.name}</span>
            </Link>)}
          </div>
          {!kenyaOpen && <p>Listings in Kenya are currently closed.</p>}
        </>}
      </section>}

      <section className="home-content" id="featured-listings" aria-label="Escort listings">
        <FeaturedAgencyCards agencies={agencies ?? []} />
        {listings && <div className="home-listing-toolbar" data-single={listings.count < 2}>
          <h2 className="mobile-heading">Directory</h2>
          <p className="home-listing-count">
            {shown > 1 ? `${count.format(from)}–${count.format(through)}` : count.format(from)} of {count.format(listings.count)} {listings.count === 1 ? "listing" : "listings"}
          </p>
          <div className="home-listing-actions">
            <Link className="home-shuffle" href={listingLink(1, tier, nextShuffle)} prefetch={false}>
              <Shuffle size={16} aria-hidden /> Shuffle
            </Link>
            <nav className="home-tier-switch" aria-label="Listing tier">
              <Link href={listingLink(1, "", shuffle)} aria-current={tier ? undefined : "true"}>All</Link>
              {(["vvip", "vip"] as const).map((value) => {
                const { label, icon: Icon } = tierOptions[value];
                return (
                  <Link key={value} href={listingLink(1, value, shuffle)} aria-current={tier === value ? "true" : undefined}>
                    <Icon size={15} aria-hidden data-tier-icon={value} /> {label}
                  </Link>
                );
              })}
            </nav>
          </div>
        </div>}
        {outage ? null : listings?.results.length ? <ProfileCards profiles={listings.results} /> :
          listings === undefined ? <DirectoryRetry message="Listings are temporarily unavailable." /> :
          listings === null ? <p>Page unavailable. <Link className="text-link" href={listingLink(1, tier, shuffle)}>Back to the first page</Link></p> :
          <div className="home-empty"><h3>{tier ? `No ${tierOptions[tier].label} listings yet.` : "No public listings yet."}</h3>
            <p>Approved listings will appear here when available.</p></div>}
        {(listings?.previous || listings?.next) && (
          <nav className="pagination" aria-label="Listing pages">
            {listings.previous && <Link className="button button-secondary" href={listingLink(page - 1, tier, shuffle)}>Previous page</Link>}
            <span aria-current="page">Page {page}</span>
            {listings.next && <Link className="button button-secondary" href={listingLink(page + 1, tier, shuffle)}>Next page</Link>}
          </nav>
        )}
        <Link className="mobile-signup" href="/onboarding"><CirclePlus size={20} aria-hidden />List your profile<ArrowRight size={17} aria-hidden /></Link>
      </section>
    </div>
  );
}
