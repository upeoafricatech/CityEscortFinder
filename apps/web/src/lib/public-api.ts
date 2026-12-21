import "server-only";
import { cache } from "react";
import { brand } from "./brand";

type PublicBrand = {
  name: string;
  shortName: string;
  operator: string;
  privacyEmail: string;
  description: string;
  tagline: string;
  app_icon: string;
  primary: string;
  darkAccent: string;
  supportEmail: string;
  verification: string;
  logo: string;
  favicon: string;
  measurement: boolean;
};

export const readBrand = cache(() => publicRead<PublicBrand>("brand/").catch(() => null));

export const readSiteBrand = cache(async () => {
  const saved = await readBrand();
  return {
    ...brand,
    name: saved?.name || brand.name,
    shortName: saved?.shortName || saved?.name?.slice(0, 16) || brand.shortName,
    description: saved?.description || brand.description,
    tagline: saved?.tagline || brand.tagline,
    operator: saved?.operator || "",
    privacyEmail: saved?.privacyEmail || "",
    logo: saved?.logo || brand.logo,
    appIcon: saved?.app_icon || "",
    favicon: saved?.favicon || saved?.app_icon || brand.favicon,
    verification: saved?.verification,
    measurement: saved?.measurement,
    colors: { ...brand.colors, primary: saved?.primary || brand.colors.primary, rose: saved?.darkAccent || brand.colors.rose },
  };
});

export async function publicRead<T>(path: string): Promise<T | null> {
  return readApi<T>(`/api/v1/${path}`);
}

export async function readPricingPreview<T>(): Promise<T | null> {
  if (process.env.PRICING_PREVIEW !== "1") return null;
  return readApi<T>("/internal/pricing-preview/");
}

export async function readApi<T>(path: string): Promise<T | null> {
  const origin = process.env.API_INTERNAL_URL || "http://127.0.0.1:8000";
  const response = await fetch(`${origin}${path}`, {
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error("Public directory request failed.");
  return response.json();
}

export function readLocalRoster() {
  return readApi<{ name: string; gender: import("./api").Gender | ""; position: number; media: { id: string; kind: "main" | "portfolio" | "video" }[] }[]>("/internal/local-agency/");
}
