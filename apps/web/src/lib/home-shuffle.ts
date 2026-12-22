import "server-only";
import { createHash, randomInt } from "node:crypto";
import type { ProfilePage, PublicProfile } from "./api";

export const maxShuffleSeed = 2_147_483_647;

// Use stable IDs so reloading a shuffled URL preserves the same order.
export function seededOrder<T>(rows: T[], seed: number, key: (row: T) => string | number) {
  if (!seed || rows.length < 2) return rows;
  return rows.map(row => ({
    row, score: createHash("sha256").update(seed + ":" + key(row)).digest(),
  })).sort((a, b) => a.score.compare(b.score)).map(({ row }) => row);
}

export function homeGroups(page: ProfilePage | null | undefined, seed: number) {
  // Django shuffles the entire eligible set before pagination. Never reorder a
  // slice separately or move a card across a page boundary on the client.
  if (!page || page.previous || page.next) return [];
  const tiers: Record<"vvip" | "vip" | "", PublicProfile[]> = { vvip: [], vip: [], "": [] };
  for (const profile of page.results) {
    tiers[profile.badge_tier ?? profile.directory_tier].push(profile);
  }
  return [tiers.vvip, tiers.vip, tiers[""]].map(rows => seededOrder(rows, seed, row => row.id));
}

type Card = { id: string | number };

export function nextShuffleSeed(current: number, groups: Card[][]) {
  // Two-card tiers otherwise frequently look stuck. Reject repeats for small
  // groups, bounding work independently of the size of the directory.
  const small = groups.filter(group => group.length > 1 && group.length <= 6);
  let candidate: number;
  let attempts = 0;
  do {
    candidate = (current + randomInt(1, maxShuffleSeed) - 1) % maxShuffleSeed + 1;
    attempts++;
  } while (attempts < 96 && small.some(group =>
    seededOrder(group, candidate, row => row.id).every((row, i) => row === group[i])
  ));
  return candidate;
}
