import type { MetadataRoute } from "next";

export const dynamic = "force-dynamic";

export default function robots(): MetadataRoute.Robots {
  const indexingEnabled = process.env.ALLOW_PUBLIC_INDEXING === "1";
  return { rules: { userAgent: "*", disallow: indexingEnabled ? ["/auth/", "/dashboard", "/api/", "/admin/", "/discover/"] : "/" } };
}
