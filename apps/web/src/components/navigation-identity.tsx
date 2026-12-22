"use client";

import { Plus } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { request, type Session } from "@/lib/api";

// Keep only the initials in navigation, never the email or session token.
// null means guest. An unknown session must not show a guest-only action.
type Identity = string | null | undefined;
const NavigationInitials = createContext<Identity>(undefined);

export function NavigationIdentity({ children }: { children: ReactNode }) {
  const path = usePathname();
  // These flows already provide their own account controls and session checks.
  const focused = /^\/(auth|onboarding|dashboard|checkout)(\/|$)/.test(path);
  const [initials, setInitials] = useState<Identity>();

  useEffect(() => {
    if (focused) return;
    let controller: AbortController | undefined;
    function refresh() {
      controller?.abort();
      if (document.hidden) {
        setInitials(undefined);
        return;
      }
      controller = new AbortController();
      const { signal } = controller;
      request<Session>("auth/session/", { signal }).then(({ account }) => {
        if (!signal.aborted) setInitials(account ? account.initials || account.email[0].toUpperCase() : null);
      }).catch(() => {
        // The dashboard can retry authentication when the session check failed.
        if (!signal.aborted) setInitials("");
      });
    }
    refresh();
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("pageshow", refresh);
    return () => {
      controller?.abort();
      setInitials(undefined);
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("pageshow", refresh);
    };
  }, [focused]);

  return <NavigationInitials.Provider value={focused ? undefined : initials}>{children}</NavigationInitials.Provider>;
}

export function useNavigationInitials() {
  return useContext(NavigationInitials);
}

export function DesktopAccount() {
  const initials = useNavigationInitials();
  if (initials === undefined) return null;
  if (initials === null) return <>
    <Link className="header-signin" href="/auth/login">Sign in</Link>
    <Link className="header-account" href="/onboarding" prefetch={false}>
      <Plus size={19} strokeWidth={2.5} aria-hidden />List profile
    </Link>
  </>;
  return <Link className="header-account header-dashboard" href="/dashboard" prefetch={false}>
    {initials && <span className="header-initials" aria-hidden>{initials}</span>}
    Dashboard
  </Link>;
}
