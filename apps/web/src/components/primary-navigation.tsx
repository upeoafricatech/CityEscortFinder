"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useId, useRef, useState } from "react";
import { ChevronDown, Menu, Video, X } from "lucide-react";
import { DirectoryIcon, tierOptions } from "@/components/tier-icons";

const links = [
  { href: "/agencies", label: "Agencies" },
  { href: "/blog", label: "Our Blog" },
  { href: "/pricing", label: "Pricing" },
  { href: "/contact", label: "Contact Us" },
];

export function PrimaryNavigation() {
  const pathname = usePathname();
  const tier = useSearchParams().get("tier");
  const activeEscorts = pathname.startsWith("/discover") || pathname === "/videos";
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const toggle = useRef<HTMLButtonElement>(null);
  const escorts = useRef<HTMLDetailsElement>(null);
  const MenuIcon = open ? X : Menu;

  function close() {
    setOpen(false);
    if (escorts.current) escorts.current.open = false;
  }

  return (
    <nav className="escort-nav" aria-label="Main navigation" onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget)) close();
    }} onKeyDown={(event) => {
      if (event.key === "Escape" && open) {
        close();
        toggle.current?.focus();
      }
    }}>
      <button className="nav-toggle" type="button" ref={toggle} aria-label="Menu"
        aria-expanded={open} aria-controls={menuId} onClick={() => open ? close() : setOpen(true)}>
        <MenuIcon size={21} aria-hidden />
      </button>
      <div className="nav-links" id={menuId} data-open={open}>
        <Link href="/" aria-current={pathname === "/" ? "page" : undefined} onNavigate={close}>Home</Link>
        <details ref={escorts} key={pathname + tier} className="escort-nav-group" data-active={activeEscorts}
          onBlur={(event) => {
            if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false;
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape" && event.currentTarget.open) {
              event.stopPropagation();
              event.currentTarget.open = false;
              event.currentTarget.querySelector("summary")?.focus();
            }
          }}>
          <summary><span>Escorts</span><ChevronDown className="nav-chevron" size={15} aria-hidden /></summary>
          <div className="escorts-dropdown">
            <Link href="/discover" aria-current={pathname === "/discover" && !tier ? "page" : undefined} onNavigate={close}>
              <DirectoryIcon size={17} aria-hidden /> All escorts
            </Link>
            {Object.entries(tierOptions).map(([key, { label, icon: Icon }]) =>
              <Link key={key} href={`/discover?tier=${key}`} aria-current={pathname === "/discover" && tier === key ? "page" : undefined} onNavigate={close}>
                <Icon size={16} aria-hidden data-tier-icon={key} /> {label}
              </Link>
            )}
            <Link href="/videos" aria-current={pathname === "/videos" ? "page" : undefined} onNavigate={close}><Video size={17} aria-hidden /> Videos</Link>
          </div>
        </details>
        {links.map(({ href, label }) =>
          <Link key={href} href={href} aria-current={pathname === href || pathname.startsWith(`${href}/`) ? "page" : undefined} onNavigate={close}>
            {label}
          </Link>
        )}
      </div>
    </nav>
  );
}
