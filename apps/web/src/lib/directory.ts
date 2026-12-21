import { genders, type City, type DirectoryTier, type Gender, type LocationCatalog } from "@/lib/api";

const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;

function ageFilter(value: string | string[] | undefined) {
  return typeof value === "string" && /^\d{2,3}$/.test(value) && Number(value) >= 18 && Number(value) <= 120 ? value : "";
}

export function readDirectoryFilters(params: Record<string, string | string[] | undefined>) {
  const { country, region, city, area, q, sort, page, gender, age_min, age_max, tier } = params;
  const selectedGender: Gender | "" = typeof gender === "string" && Object.hasOwn(genders, gender) ? gender as Gender : "";
  const directoryTier: DirectoryTier | "" = tier === "vip" || tier === "vvip" ? tier : "";
  return {
    tier: directoryTier,
    country: typeof country === "string" && /^[a-z]{2}$/i.test(country) ? country.toUpperCase() : "",
    region: typeof region === "string" && /^[1-9]\d{0,14}$/.test(region) ? region : "",
    city: typeof city === "string" && uuid.test(city) ? city.toLowerCase() : "",
    area: typeof area === "string" && uuid.test(area) ? area.toLowerCase() : "",
    gender: selectedGender,
    age_min: ageFilter(age_min),
    age_max: ageFilter(age_max),
    q: typeof q === "string" ? q.trim().slice(0, 60) : "",
    sort: sort === "name" ? "name" : "recent",
    page: typeof page === "string" && /^\d{1,7}$/.test(page) ? Math.max(1, Number(page)) : 1,
  };
}

export const defaultFilters = readDirectoryFilters({});
export type DirectoryFilters = ReturnType<typeof readDirectoryFilters>;

export function directoryParams(filters: DirectoryFilters) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) query.set(key, String(value));
  }
  return query;
}

export function searchHref(query: URLSearchParams, home: boolean) {
  const suffix = query.size ? `?${query}` : "";
  return home ? `/${suffix}#featured-listings` : `/escorts${suffix}`;
}

export function townLink(city: City) {
  return `/escorts?country=${city.country}&city=${city.id}`;
}

export function initialSelection(catalog: LocationCatalog, filters: DirectoryFilters) {
  const area = catalog.areas.find((item) => item.id === filters.area);
  const city = catalog.cities.find((item) => item.id === (filters.city || area?.city));
  const country = catalog.countries.find((item) =>
    item.code === (filters.country || city?.country || catalog.regions.find((region) => String(region.id) === filters.region)?.country),
  );
  const selectedCity = city?.country === country?.code ? city : undefined;
  const selectedArea = area?.city === selectedCity?.id ? area : undefined;
  return {
    country: country?.code || "",
    city: selectedCity?.id || "",
    area: selectedArea?.parent ?? selectedArea?.id ?? "",
    localArea: selectedArea?.parent ? selectedArea.id : "",
  };
}
