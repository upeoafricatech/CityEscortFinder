import type { MetadataRoute } from "next";
import { brand } from "@/lib/brand";

export const dynamic = "force-dynamic";

export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/", name: brand.name, short_name: brand.shortName, description: brand.description,
    start_url: "/", scope: "/", display: "standalone", lang: "en",
    background_color: brand.colors.ink, theme_color: brand.colors.ink,
    icons: [
      { src: brand.icon, sizes: "192x192", type: "image/png", purpose: "any" },
      { src: brand.largeIcon, sizes: "512x512", type: "image/png", purpose: "any" },
      { src: brand.maskableIcon, sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
