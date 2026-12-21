"use client";

import { MobileSearch } from "./mobile-search";
import Link from "next/link";
import { Building2, Globe2, MapPin, RotateCcw, Search, SlidersHorizontal } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { LocationPicker } from "@/components/location-picker";
import { genders, listingGenderChoices, request, type LocationCatalog } from "@/lib/api";
import { type DirectoryFilters, initialSelection, searchHref } from "@/lib/directory";

const countryOrder = new Map(["KE", "UG", "TZ", "ZA"].map((code, index) => [code, index]));

const emptySelection = { country: "", city: "", area: "", localArea: "" };

type FilterProps = {
  catalog: LocationCatalog;
  filters: DirectoryFilters;
  compact?: boolean;
  sidebar?: boolean;
};

export function LocationFilter(props: FilterProps) {
  return <>
    <MobileSearch home={!!props.sidebar} catalog={props.catalog} filters={props.filters}>
      {navigate => <FilterForm catalog={props.catalog} filters={props.filters} compact sidebar={props.sidebar} sheet={navigate} />}
    </MobileSearch>
    <FilterForm {...props} />
  </>;
}

function FilterForm({ catalog, filters, compact = false, sidebar = false, sheet }: FilterProps & { sheet?: (url: string) => void }) {
  const id = useId();
  const [selection, setSelection] = useState(() => initialSelection(catalog, filters));
  const [liveCatalog, setLiveCatalog] = useState<{ source: LocationCatalog; value: LocationCatalog }>();
  const catalogRequest = useRef<AbortController | null>(null);
  const locations = liveCatalog?.source === catalog ? liveCatalog.value : catalog;
  const [open, setOpen] = useState<keyof typeof emptySelection | null>(null);
  const [advanced, setAdvanced] = useState(Boolean(sheet || filters.q || filters.age_min || filters.age_max || filters.sort === "name"));
  const countries = [...locations.countries].sort((a, b) =>
    (countryOrder.get(a.code) ?? countryOrder.size) - (countryOrder.get(b.code) ?? countryOrder.size),
  );
  const country = locations.countries.find((item) => item.code === selection.country);
  const towns = locations.cities.filter((item) => item.country === selection.country);
  const areas = locations.areas.filter((item) => item.city === selection.city && !item.parent);
  const localAreas = locations.areas.filter((item) => item.parent === selection.area && item.city === selection.city);
  const [name, setName] = useState(filters.q);
  const [sort, setSort] = useState(filters.sort);
  const [gender, setGender] = useState(filters.gender);
  const [ageMin, setAgeMin] = useState(filters.age_min);
  const [ageMax, setAgeMax] = useState(filters.age_max);
  const [showAgeError, setShowAgeError] = useState(false);
  const ageError = showAgeError && ageMin && ageMax && Number(ageMin) > Number(ageMax);

  useEffect(() => () => catalogRequest.current?.abort(), [catalog]);

  function openCountries(visible: boolean) {
    setOpen(visible ? "country" : null);
    if (!visible) return;
    catalogRequest.current?.abort();
    const controller = new AbortController();
    catalogRequest.current = controller;
    request<LocationCatalog>("location-catalog/", { signal: controller.signal }).then((value) => {
      if (controller.signal.aborted) return;
      setLiveCatalog({ source: catalog, value });
      setSelection((current) => current.country && !value.countries.some(({ code }) => code === current.country)
        ? emptySelection : current);
    }).catch(() => {
      // Keep the server-rendered catalogue available if the refresh fails.
    });
  }

  const moreFilters = (
    <button type="button" className="filter-more" aria-expanded={advanced} aria-controls={`${id}-more`}
      onClick={() => setAdvanced(!advanced)}><SlidersHorizontal size={17} aria-hidden /> More filters</button>
  );

  return (
    <form action={sidebar ? "/#featured-listings" : "/escorts"} className={sheet ? "location-filter sheet-form" : "location-filter full-filter"} id={compact ? undefined : "location-search"} aria-labelledby={`${id}-title`} onSubmit={(event) => {
      if (ageMin && ageMax && Number(ageMin) > Number(ageMax)) {
        event.preventDefault();
        setAdvanced(true);
        setShowAgeError(true);
        event.currentTarget.querySelector<HTMLInputElement>('[name="age_max"]')?.focus();
        return;
      }
      if (sheet) {
        event.preventDefault();
        const query = new URLSearchParams();
        new FormData(event.currentTarget).forEach((value, key) => {
          if (typeof value === "string" && value.trim()) query.set(key, value.trim());
        });
        sheet(searchHref(query, sidebar));
      }
    }}>
      {sheet ? <h2 className="sr-only" id={`${id}-title`}>Search the directory</h2> : sidebar ? <h2 id={`${id}-title`}>Search the directory</h2> : (
        <div className="filter-heading">
          <div className="filter-title">
            <span className="filter-symbol"><MapPin size={20} aria-hidden /></span>
            <div><h2 id={`${id}-title`}>Search the directory</h2><p>Start with a country and narrow your search to a local area.</p></div>
          </div>
          {moreFilters}
        </div>
      )}
      {filters.tier && <input type="hidden" name="tier" value={filters.tier} />}
      {selection.country && <input type="hidden" name="country" value={selection.country} />}
      {selection.city && <input type="hidden" name="city" value={selection.city} />}
      {selection.area && <input type="hidden" name="area" value={selection.localArea || selection.area} />}
      {filters.region && !selection.city && locations.regions.some((region) =>
        String(region.id) === filters.region && region.country === selection.country) &&
        <input type="hidden" name="region" value={filters.region} />}
      <div className="cascade-grid">
        <LocationPicker label="Country" placeholder="Select a country" icon={Globe2} value={selection.country}
          open={open === "country"} onOpenChange={openCountries}
          options={[{ value: "", label: "All countries" }, ...countries.map(({ code, name }) => ({ value: code, label: name }))]}
          onChange={(code) => {
            if (code !== selection.country) setSelection({ ...emptySelection, country: code });
          }} />
        {towns.length > 0 && (
          <LocationPicker key={selection.country} label="City or town" placeholder="All cities and towns" icon={Building2}
            open={open === "city"} onOpenChange={(visible) => setOpen(visible ? "city" : null)}
            value={selection.city}
            options={[{ value: "", label: "All cities and towns" }, ...towns.map(({ id, name }) => ({ value: id, label: name }))]}
            onChange={(city) => {
              if (city !== selection.city) setSelection({ ...selection, city, area: "", localArea: "" });
            }} />
        )}
        {areas.length > 0 && (
          <LocationPicker key={selection.city} label="Neighbourhood" placeholder="All neighbourhoods" icon={MapPin}
            open={open === "area"} onOpenChange={(visible) => setOpen(visible ? "area" : null)}
            value={selection.area}
            options={[{ value: "", label: "All neighbourhoods" }, ...areas.map(({ id, name }) => ({ value: id, label: name }))]}
            onChange={(area) => setSelection({ ...selection, area, localArea: "" })} />
        )}
        {localAreas.length > 0 && (
          <LocationPicker key={selection.area} label="Local area" placeholder="All local areas" icon={MapPin}
            open={open === "localArea"} onOpenChange={(visible) => setOpen(visible ? "localArea" : null)}
            value={selection.localArea}
            options={[{ value: "", label: "All local areas" }, ...localAreas.map(({ id, name }) => ({ value: id, label: name }))]}
            onChange={(localArea) => setSelection({ ...selection, localArea })} />
        )}
        <label className="filter-gender">Gender
          <select name="gender" value={gender} onChange={(event) => setGender(event.target.value as typeof gender)}>
            <option value="">Any gender</option>
            {listingGenderChoices.map((value) => <option key={value} value={value}>{genders[value]}</option>)}
            {Object.entries(genders).filter(([value]) => value === gender && !listingGenderChoices.some((choice) => choice === value))
              .map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </div>
      {sidebar && !sheet && moreFilters}
      <div className="extra-filters" id={`${id}-more`} hidden={!advanced} onInvalid={() => setAdvanced(true)}>
        <label>Minimum age<input type="number" name="age_min" min={18} max={120} placeholder="18" value={ageMin} onChange={(event) => setAgeMin(event.target.value)} /></label>
        <label>Maximum age<input type="number" name="age_max" min={18} max={120} placeholder="Any age" value={ageMax} onChange={(event) => setAgeMax(event.target.value)}
          aria-invalid={Boolean(ageError)} aria-describedby={ageError ? `${id}-age-error` : undefined} /></label>
        {ageError && <p className="field-error filter-age-error" role="alert" id={`${id}-age-error`}>Maximum age must be at least the minimum age.</p>}
        <label>Profile name<input name="q" placeholder="Search by name" value={name} onChange={event => setName(event.target.value)} maxLength={60} /></label>
        <label>Sort by<select name="sort" value={sort} onChange={event => setSort(event.target.value)}><option value="recent">Recently created</option><option value="name">Name A–Z</option></select></label>
      </div>
      {sheet ? <>
        {country && !country.enabled && <p className="market-note">Public listings in {country.name} are currently closed.</p>}
        <div className="sheet-actions">
          <button type="button" className="filter-reset" onClick={() => {
            setName("");
            setSort("recent");
            setSelection(emptySelection);
            setOpen(null);
            setGender("");
            setAgeMin("");
            setAgeMax("");
            setShowAgeError(false);
          }}>Reset</button>
          <button className="button button-primary">Apply filters</button>
        </div>
      </> : <div className="filter-actions">
        <button className="button button-primary directory-submit"><Search size={19} aria-hidden /> Search profiles</button>
        {(selection.country || gender || advanced || ageMin || ageMax) && (
          <div className="filter-status">
            {country && !country.enabled && <p>Public profiles in {country.name} are currently closed.</p>}
            <Link className="filter-reset" href={sidebar ? "/#featured-listings" : filters.tier ? `/escorts?tier=${filters.tier}` : compact ? "/escorts" : "/"} onClick={() => {
              setName("");
              setSort("recent");
              setSelection(emptySelection);
              setOpen(null);
              setAdvanced(false);
              setGender("");
              setAgeMin("");
              setAgeMax("");
              setShowAgeError(false);
            }}><RotateCcw size={15} aria-hidden /> Clear filters</Link>
          </div>
        )}
      </div>}
    </form>
  );
}
