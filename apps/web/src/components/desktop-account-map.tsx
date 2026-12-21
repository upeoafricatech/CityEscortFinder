"use client";

import dynamic from "next/dynamic";
import { useEffect, useState, useSyncExternalStore } from "react";
import { request, type LocationCatalog } from "@/lib/api";

const MapPanel = dynamic(() => import("./account-location-map").then((module) => module.AccountLocationMap));
const desktop = "(min-width: 840px)";

function subscribe(listener: () => void) {
  const query = window.matchMedia(desktop);
  query.addEventListener("change", listener);
  return () => query.removeEventListener("change", listener);
}

export function DesktopAccountMap({ brandName, brandLogo }: { brandName: string; brandLogo: string }) {
  const visible = useSyncExternalStore(subscribe, () => window.matchMedia(desktop).matches, () => false);
  const [catalog, setCatalog] = useState<LocationCatalog | null>();
  useEffect(() => {
    if (!visible || catalog !== undefined) return;
    const controller = new AbortController();
    request<LocationCatalog>("location-catalog/", { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setCatalog(data); })
      .catch(() => { if (!controller.signal.aborted) setCatalog(null); });
    return () => controller.abort();
  }, [visible, catalog]);

  if (!visible || catalog === undefined) return null;
  return <MapPanel catalog={catalog} brandName={brandName} brandLogo={brandLogo} />;
}
