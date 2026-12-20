import "server-only";
import { headers } from "next/headers";
import type { AgencyRosterPage } from "./api";

import { readLocalRoster } from "./public-api";

export async function localProfiles(agency: AgencyRosterPage) {
  const cover = agency.cover;
  if (process.env.LOCAL_AGENCY_PREVIEW !== "bang-spot" || agency.id !== 1 ||
      agency.name !== "Bang Spot" || !cover?.illustrated ||
      cover.id !== "ea38e27a-26ca-4621-9c47-bc3472ac543b") return [];
  const host = (await headers()).get("host") ?? "";
  if (!/^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/i.test(host)) return [];
  const rows = await readLocalRoster().catch(() => null);
  const url = (item: {id:string}) => "/api/v1/local-agency-media/" + item.id + "/";
  return (rows ?? []).map(({ name, gender, position, media }) => {
    const main = media.find(item => item.kind === "main");
    return {
    main: main && url(main),
    photos: [...(main ? [url(main)] : []), ...media.filter(item => item.kind === "portfolio").map(url)],
    videos: media.filter(item => item.kind === "video").map(url),
    name, gender, photo: { ...cover, position },
    href: "/agencies/1#preview-" + encodeURIComponent(name.toLowerCase()),
    };
  });
}
