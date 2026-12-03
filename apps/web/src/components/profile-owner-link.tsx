"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { request, type Draft, type Session } from "@/lib/api";

export function ProfileOwnerLink({ id }: { id: string }) {
  const [ownedId, setOwnedId] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    request<Session>("auth/session/", options).then((session) =>
      session.account ? request<Draft | null>("profile/me/", options) : null,
    ).then((draft) => {
      if (!controller.signal.aborted) setOwnedId(draft?.id ?? null);
    }).catch(() => {});
    return () => controller.abort();
  }, []);
  return ownedId === id && <Link className="button button-secondary" href="/onboarding?edit=details">Add or edit profile details</Link>;
}
