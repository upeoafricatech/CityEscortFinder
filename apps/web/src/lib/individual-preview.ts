import "server-only";
import { cache } from "react";
import { readApi } from "./public-api";
import { headers } from "next/headers";
import type { LocationCatalog, ProfilePage, PublicProfile } from "./api";
import type { DirectoryFilters } from "./directory";

export async function previewEnabled() {
  if (process.env.LOCAL_INDIVIDUAL_PREVIEW !== "cards") return false;
  return /^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/i.test((await headers()).get("host") ?? "");
}

type Sample = Pick<PublicProfile, "id" | "gender" | "age" | "directory_tier" | "display_name" | "is_new" | "contact_phone"> &
  { town: string; areaName: string; has_video: boolean; city_cover: boolean };

const readSamples = cache(async () => await readApi<Sample[]>("/internal/local-cards/") ?? []);

export async function previewVideos(query: string) {
  if (!await previewEnabled()) return [];
  return (await readSamples()).filter(row => row.has_video && /^sample-[a-z]+$/.test(row.id) &&
    [row.display_name, row.town].join(" ").toLowerCase().includes(query.toLowerCase()))
    .map(row => ({ id: row.id, profile_id: row.id, display_name: row.display_name, city: row.town,
      title: "Local preview", poster_id: row.id, preview: true, whatsapp: null }));
}

export async function sampleCovers() {
  if (!await previewEnabled()) return new Map<string, string>();
  return new Map((await readSamples()).filter(row => row.city_cover).map(row => [row.town, row.id]));
}

export async function samples(catalog: LocationCatalog | null): Promise<PublicProfile[]> {
  if (!catalog?.countries.some(c => c.code === "KE" && c.enabled) || !(await previewEnabled())) return [];
  const rows = await readSamples();
  return rows.flatMap(({town,areaName,...item}): PublicProfile[] => {
    const city = catalog.cities.find(c => c.country === "KE" && c.name === town);
    if (!city || !/^sample-[a-z]+$/.test(item.id)) return [];
    const area = catalog.areas.find(a => a.city === city.id && a.name === areaName) ?? null;
    return [{ ...item, city, area, introduction: "Fictional local preview",
      card_photo_id: item.id, local_preview: true }];
  });
}

export async function previewPage(page: ProfilePage | null, catalog: LocationCatalog | null,
  filters?: DirectoryFilters) {
  if (!page || page.previous || page.next) return page;
  const demo = (await samples(catalog)).filter(p => !filters || (
    (!filters.tier || filters.tier === p.directory_tier) &&
    (!filters.country || filters.country === p.city.country) &&
    (!filters.city || filters.city === p.city.id) &&
    (!filters.area || filters.area === p.area?.id) &&
    (!filters.region || filters.region === String(p.city.region_id)) &&
    (!filters.gender || filters.gender === p.gender) &&
    (!filters.age_min || Number(filters.age_min) <= Number(p.age)) &&
    (!filters.age_max || Number(filters.age_max) >= Number(p.age)) &&
    [p.display_name, p.city.name, p.area?.name].join(" ").toLowerCase().includes(filters.q.toLowerCase())
  ));
  if (!demo.length) return page;
  const rank = (p: PublicProfile) => ({vvip:0, vip:1, "":2})[p.badge_tier ?? p.directory_tier];
  const results = [...page.results, ...demo].sort((a,b) => filters?.sort === "name"
    ? a.display_name.localeCompare(b.display_name) : rank(a) - rank(b));
  return { ...page, count: page.count + demo.length, results };
}
