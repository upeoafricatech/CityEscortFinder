"use client";

import { Building2, Clapperboard, Compass, Plus, UserRound } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useNavigationInitials } from "./navigation-identity";
import { useLayoutEffect, useRef, useState } from "react";

const tabs = [
  { href: "/", label: "Explore", icon: Compass, paths: ["/", "/locations", "/escorts"] },
  { href: "/videos", label: "Videos", icon: Clapperboard, paths: ["/videos"] },
  { href: "/agencies", label: "Agencies", icon: Building2, paths: ["/agencies"] },
  { href: "/dashboard", label: "Account", icon: UserRound, paths: ["/dashboard"] },
];

const guestTabs = [...tabs.slice(0, 2), { href: "/onboarding", label: "List profile", icon: Plus }, ...tabs.slice(2)];

type Position = { url: string; top: number };

export function MobileTabs() {
  const path = usePathname();
  const active = tabs.find((tab) => tab.paths.includes(path));
  // Keep public tab state only while the layout is mounted. Never store account URLs.
  const [positions, setPositions] = useState<Record<string, Position>>({});
  const pending = useRef<Position | undefined>(undefined);
  useLayoutEffect(() => {
    const target = pending.current;
    pending.current = undefined;
    if (target?.url === location.pathname + location.search) {
      const frame = requestAnimationFrame(() => window.scrollTo(0, target.top));
      return () => cancelAnimationFrame(frame);
    }
  }, [path]);

  const hidden = path.startsWith("/auth/") || path.startsWith("/onboarding") ||
    path.startsWith("/checkout") || path.startsWith("/dashboard/");
  const initials = useNavigationInitials();

  if (hidden) return null;
  const guest = initials === null;
  return <nav className="mobile-tabs" aria-label="Main tabs" data-guest={guest}>
    {(guest ? guestTabs : tabs).map(({ href, label, icon: Icon }) => {
      const current = active?.href === href || (href === "/" && path.startsWith("/escorts/"))
        || (href === "/agencies" && path.startsWith("/agencies/"));
      const destination = current ? undefined : positions[href];
      return <Link key={href} href={destination?.url ?? href} prefetch={false}
        aria-current={current ? "page" : undefined} onNavigate={() => {
          if (active && active.href !== "/dashboard") {
            const position = { url: location.pathname + location.search, top: window.scrollY };
            setPositions((old) => ({ ...old, [active.href]: position }));
          }
          pending.current = destination;
        }}>
        {href === "/onboarding" ? <span className="tab-create"><Icon size={26} strokeWidth={2.5} aria-hidden /></span>
          : href === "/dashboard" && initials ? <span className="tab-initials" aria-hidden>{initials}</span>
          : <Icon size={22} aria-hidden />}
        {label}
      </Link>;
    })}
  </nav>;
}
