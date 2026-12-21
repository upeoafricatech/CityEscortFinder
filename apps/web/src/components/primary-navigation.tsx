"use client";

import { SystemTheme } from "./theme-switch";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { ChevronDown, Download, MapPin, Menu, MessageCircle, ShieldCheck, Tag, Video, X } from "lucide-react";
import { DirectoryIcon, tierOptions } from "@/components/tier-icons";

const secondary = [
  ["Safety", "/safety"], ["Guides", "/guides"], ["Our Blog", "/blog"], ["Privacy Policy", "/privacy"],
  ["Terms of Use", "/terms"], ["Disclaimer", "/disclaimer"],
];

const links = [
  { href: "/agencies", label: "Agencies", className: "tab-destination" },
  { href: "/blog", label: "Our Blog", className: "desktop-blog" },
  { href: "/locations", label: "Locations", className: "mobile-extra", icon: MapPin },
  { href: "/pricing", label: "Pricing", icon: Tag },
  { href: "/contact", label: "Contact Us", icon: MessageCircle },
];

export function PrimaryNavigation() {
  const pathname = usePathname();
  const tier = useSearchParams().get("tier");
  const activeEscorts = pathname.startsWith("/escorts") || pathname === "/videos";
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const toggle = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const MenuIcon = open ? X : Menu;

  function close() {
    setOpen(false);
    panel.current?.querySelectorAll("details").forEach(group => { group.open = false; });
  }

  function dismissGroup(event: KeyboardEvent<HTMLDetailsElement>) {
    if (event.key !== "Escape" || !event.currentTarget.open) return;
    event.stopPropagation();
    event.currentTarget.open = false;
    event.currentTarget.querySelector("summary")?.focus();
  }

  useEffect(() => {
    if (!open) return;
    function outside(event: PointerEvent) {
      if (event.target instanceof Node && !toggle.current?.closest("nav")?.contains(event.target)) close();
    }
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);

  return (
    <nav className="escort-nav" aria-label="Main navigation" onBlur={(event) => {
      if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) close();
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
      <div className="nav-links" ref={panel} id={menuId} data-open={open}>
        <Link className="tab-destination" href="/" aria-current={pathname === "/" ? "page" : undefined} onNavigate={close}>Home</Link>
        <details name={menuId} key={pathname + tier} className="escort-nav-group" data-active={activeEscorts}
          onBlur={(event) => {
            if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false;
          }}
          onKeyDown={dismissGroup}>
          <summary><DirectoryIcon className="menu-icon" size={19} aria-hidden /><span>Escorts</span><ChevronDown className="nav-chevron" size={15} aria-hidden /></summary>
          <div className="escorts-dropdown">
            <Link href="/escorts" aria-current={pathname === "/escorts" && !tier ? "page" : undefined} onNavigate={close}>
              <DirectoryIcon size={17} aria-hidden /> All escorts
            </Link>
            {Object.entries(tierOptions).map(([key, { label, icon: Icon }]) =>
              <Link key={key} href={`/escorts?tier=${key}`} aria-current={pathname === "/escorts" && tier === key ? "page" : undefined} onNavigate={close}>
                <Icon size={16} aria-hidden data-tier-icon={key} /> {label}
              </Link>
            )}
            <Link className="tab-destination" href="/videos" aria-current={pathname === "/videos" ? "page" : undefined} onNavigate={close}><Video size={17} aria-hidden /> Videos</Link>
          </div>
        </details>
        {links.map(({ href, label, className, icon: Icon }) =>
          <Link key={href} href={href} className={className} aria-current={pathname === href || pathname.startsWith(`${href}/`) ? "page" : undefined} onNavigate={close}>
            {Icon && <Icon className="menu-icon" size={19} aria-hidden />}{label}
          </Link>
        )}
        <details className="mobile-extra nav-resources" name={menuId} onKeyDown={dismissGroup}>
          <summary><ShieldCheck className="menu-icon" size={19} aria-hidden />Safety &amp; more<ChevronDown className="nav-chevron" size={15} aria-hidden /></summary>
          <div className="menu-resources">
            {secondary.map(([label, href]) => (
              <Link key={href} href={href} onNavigate={close}
                aria-current={pathname === href || pathname.startsWith(`${href}/`) ? "page" : undefined}>{label}</Link>
            ))}
            <SystemTheme />
            <p>For adults aged 18 and over.</p>
          </div>
        </details>
        <Link className="mobile-extra menu-install" href="/install" onNavigate={close}>
          <Download size={18} aria-hidden />Install app
        </Link>
      </div>
    </nav>
  );
}
