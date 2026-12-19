import { readSiteBrand } from "@/lib/public-api";
import type { MetadataRoute } from "next";

export const dynamic = "force-dynamic";

export default async function manifest(): Promise<MetadataRoute.Manifest> {
  const brand = await readSiteBrand();
  return {
    id: "/", name: brand.name, short_name: brand.shortName, description: brand.description,
    start_url: "/", scope: "/", display: "standalone", lang: "en",
    background_color: brand.colors.ink, theme_color: brand.colors.ink,
    icons: brand.appIcon ? [
      { src: "/api/v1/brand/app-icon-192/", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: brand.appIcon, sizes: "512x512", type: "image/png", purpose: "any" },
    ] : [
      { src: brand.icon, sizes: "192x192", type: "image/png", purpose: "any" },
      { src: brand.largeIcon, sizes: "512x512", type: "image/png", purpose: "any" },
      { src: brand.maskableIcon, sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
