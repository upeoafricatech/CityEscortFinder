"use client";

import { MapPin, Search, SlidersHorizontal, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState, useTransition } from "react";
import { createPortal } from "react-dom";
import { genders, type LocationCatalog } from "@/lib/api";
import { directoryParams, searchHref, type DirectoryFilters } from "@/lib/directory";

type Props = { home: boolean; catalog: LocationCatalog; filters: DirectoryFilters };
type Mode = "places" | "filters";

function results(home: boolean, filters: DirectoryFilters, patch: Partial<DirectoryFilters>) {
  const query = directoryParams({ ...filters, ...patch, page: 1 });
  query.delete("page");
  if (query.get("sort") === "recent") query.delete("sort");
  return searchHref(query, home);
}

function Chips({ home, catalog, filters: f }: Props) {
  const chips: [string, Partial<DirectoryFilters>][] = [];
  if (f.country) chips.push([catalog.countries.find(c => c.code === f.country)?.name ?? f.country,
    { country: "", region: "", city: "", area: "" }]);
  if (f.region) chips.push([catalog.regions.find(r => String(r.id) === f.region)?.name ?? "Region", { region: "" }]);
  if (f.city) chips.push([catalog.cities.find(c => c.id === f.city)?.name ?? "City", { city: "", area: "" }]);
  if (f.area) chips.push([catalog.areas.find(a => a.id === f.area)?.name ?? "Area", { area: "" }]);
  if (f.gender) chips.push([genders[f.gender], { gender: "" }]);
  if (f.age_min || f.age_max) chips.push([f.age_max ? `Age ${f.age_min || 18}–${f.age_max}` : `Age ${f.age_min}+`, { age_min: "", age_max: "" }]);
  if (f.q) chips.push([f.q, { q: "" }]);
  if (f.sort === "name") chips.push(["Name A–Z", { sort: "recent" }]);
  return chips.length ? <nav className="search-chips" aria-label="Applied filters">
    {chips.map(([label, patch]) => <Link key={Object.keys(patch)[0]} href={results(home, f, patch)}
      aria-label={`Remove ${label}`} prefetch={false}>{label}<X size={15} aria-hidden /></Link>)}
  </nav> : null;
}

function Places({ home, catalog, filters, navigate }: Props & { navigate: (url: string) => void }) {
  const [query, setQuery] = useState("");
  const term = query.trim().toLowerCase();
  const towns = new Map(catalog.cities.map(city => [city.id, city]));
  const countries = new Map(catalog.countries.map(country => [country.code, country]));
  const matches = [
    ...catalog.cities.filter(city => city.name.toLowerCase().includes(term))
      .map(city => ({ city, name: city.name, area: "", detail: city.region })),
    ...catalog.areas.filter(area => area.name.toLowerCase().includes(term))
      .map(area => ({ city: towns.get(area.city), area: area.id, name: area.name, detail: area.parent_name })),
  ];
  return <div className="place-search">
    <input type="search" aria-label="City or neighbourhood" placeholder="City or neighbourhood"
      value={query} onChange={e => setQuery(e.target.value)} />
    <div className="place-results">
      {!matches.length && <p role="status">No matches. Try a different city or neighbourhood.</p>}
      {matches.slice(0, 40).map(({ city, name, area, detail }) => city && (
        <button key={area || city.id} onClick={() => navigate(results(home, filters,
          { country: city.country, region: "", city: city.id, area }))}>
          <MapPin size={18} aria-hidden /><span>{name}
            <small>{[detail, area && city.name, countries.get(city.country)?.name].filter(Boolean).join(", ")}</small>
          </span>
          {!countries.get(city.country)?.enabled && <small>Closed</small>}
        </button>
      ))}
      {matches.length > 40 && <p>Type more to narrow the results.</p>}
    </div>
  </div>;
}

export function MobileSearch({ home, catalog, filters, children }: Props & { children: (navigate: (url: string) => void) => ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState<Mode | null>(null);
  const router = useRouter();
  const [pending, start] = useTransition();

  function open(next: Mode) {
    history.pushState({ directorySheet: true }, "", location.href);
    setMode(next);
  }

  function navigate(url: string) {
    start(() => {
      router.replace(url);
      setMode(null);
    });
  }

  useEffect(() => {
    if (!mode) return;
    const panel = dialog.current!;
    const viewport = window.visualViewport;
    function resize() {
      if (viewport) {
        panel.style.setProperty("--view-height", `${viewport.height}px`);
        panel.style.bottom = `${Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop)}px`;
      }
    }
    const dismiss = () => setMode(null);
    window.addEventListener("popstate", dismiss);
    viewport?.addEventListener("resize", resize);
    viewport?.addEventListener("scroll", resize);
    resize();
    const opener = document.activeElement;
    panel.showModal();
    if (mode === "places") panel.querySelector("input")?.focus();
    return () => {
      panel.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true });
      window.removeEventListener("popstate", dismiss);
      viewport?.removeEventListener("resize", resize);
      viewport?.removeEventListener("scroll", resize);
    };
  }, [mode]);

  return <div className="mobile-search">
    <div className="browse-intro">
      <h2>Browse Escorts &amp; Call Girls</h2>
      <p>Filter by town or search for a name.</p>
    </div>
    <div className="search-line">
      <button aria-haspopup="dialog" onClick={() => open("places")}><Search size={20} aria-hidden />City or neighbourhood</button>
      <button aria-haspopup="dialog" aria-label="More filters" onClick={() => open("filters")}><SlidersHorizontal size={21} aria-hidden /></button>
    </div>
    <Chips home={home} catalog={catalog} filters={filters} />
    {mode && createPortal(<dialog ref={dialog} className="search-sheet" aria-labelledby="sheet-heading"
      aria-busy={pending} onCancel={event => { event.preventDefault(); history.back(); }}
      onClick={event => { if (event.target === event.currentTarget) history.back(); }}>
      <div className="sheet-inner">
        <div className="sheet-heading">
          <h2 id="sheet-heading">{pending ? "Searching…" : mode === "places" ? "Find a location" : "Filters"}</h2>
          <button aria-label="Close" onClick={() => history.back()}><X size={21} aria-hidden /></button>
        </div>
        {mode === "places" ? <Places home={home} catalog={catalog} filters={filters} navigate={navigate} /> : children(navigate)}
      </div>
    </dialog>, document.body)}
  </div>;
}
