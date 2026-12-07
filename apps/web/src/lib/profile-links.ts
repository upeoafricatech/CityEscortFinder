import { request, type PublicProfile } from "./api";

export const uuidProfileKey = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
export const slugProfileKey = /^[\p{L}\p{N}_-]{1,80}$/u;

export function publicProfileHref(profile: { id: string; slug?: string | null }) {
  return `/escorts/${encodeURIComponent(profile.slug || profile.id)}`;
}

export function publicProfileEndpoint(key: string) {
  return uuidProfileKey.test(key) ? `profiles/${key.toLowerCase()}/` : `profiles/by-slug/${encodeURIComponent(key)}/`;
}

export async function resolvePublicProfileLink(source: string) {
  const trimmed = source.trim();
  if (uuidProfileKey.test(trimmed)) return trimmed.toLowerCase();
  const encoded = trimmed.match(/\/(?:escorts|discover)\/([^/?#]+)\/?(?:[?#].*)?$/)?.[1];
  if (!encoded) throw new Error("Paste a public listing link.");
  const key = decodeURIComponent(encoded);
  if (uuidProfileKey.test(key)) return key.toLowerCase();
  if (!slugProfileKey.test(key)) throw new Error("Paste a public listing link.");
  return (await request<PublicProfile>(publicProfileEndpoint(key))).id;
}
