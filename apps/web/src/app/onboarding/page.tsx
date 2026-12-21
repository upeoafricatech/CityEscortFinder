import type { Metadata } from "next";
import { Onboarding } from "@/components/onboarding";
import type { LocationCatalog } from "@/lib/api";
import { readMembershipCatalog } from "@/lib/membership-catalog";
import { readMembershipSelection } from "@/lib/membership";
import { publicRead, readSiteBrand } from "@/lib/public-api";
import "../auth/[mode]/auth.css";
import "./onboarding.css";

export const metadata: Metadata = { title: "Set up your listing", robots: { index: false, follow: false } };

export default async function OnboardingPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const selection = readMembershipSelection(params);
  const [brand, catalog, pricing] = await Promise.all([
    readSiteBrand(),
    publicRead<LocationCatalog>("location-catalog/").catch(() => null),
    readMembershipCatalog(),
  ]);
  const edit = params.edit === "details" || params.edit === "listing" || params.edit === "media" ? params.edit : undefined;
  return <Onboarding brandName={brand.name} brandLogo={brand.logo} catalog={catalog} plans={pricing.plans ?? []} preview={pricing.preview} initialSelection={selection} edit={edit} />;
}

