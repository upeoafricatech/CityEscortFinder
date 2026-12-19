import type { Metadata } from "next";
import { DirectoryRetry } from "@/components/directory-retry";
import Link from "next/link";
import { ArrowRight, MapPin } from "lucide-react";
import { LocationFilter } from "@/components/location-filter";
import type { LocationCatalog } from "@/lib/api";
import { defaultFilters, townLink } from "@/lib/directory";
import { publicRead } from "@/lib/public-api";

export const metadata: Metadata = { title: "Locations", alternates: { canonical: "/locations" } };

export default async function LocationsPage() {
  const catalog = await publicRead<LocationCatalog>("location-catalog/").catch(() => null);

  return (
    <section className="wrap directory-page">
      <div className="page-heading">
        <p className="eyebrow"><MapPin size={16} aria-hidden /> Location directory</p>
        <h1>Explore by location</h1>
        <p>Find major cities and towns by country.</p>
      </div>
      {catalog ? <LocationFilter catalog={catalog} filters={defaultFilters} compact /> :
        <DirectoryRetry message="Locations are temporarily unavailable." />}
      {catalog && catalog.countries.length > 0 && (
        <section className="directory-section">
          <div className="directory-section-heading"><h2>Browse by country</h2></div>
          <div className="country-grid">
            {catalog.countries.map((country) => (
              <details key={country.code} className="country-card">
                <summary>{country.name}{!country.enabled && <small>Listings closed</small>}</summary>
                <ul>
                  {catalog.cities.filter((city) => city.country === country.code).map((city) => (
                    <li key={city.id}><Link className="text-link" href={townLink(city)}>{city.name}<ArrowRight size={15} aria-hidden /></Link></li>
                  ))}
                </ul>
              </details>
            ))}
          </div>
        </section>
      )}
    </section>
  );
}
