"use client";

import { BrandIdentity } from "./brand-identity";
import { ArrowLeft, MapPin } from "lucide-react";
import { useState } from "react";
import africa from "@/data/auth-africa.geo.json";
import locations from "@/data/auth-locations.geo.json";
import marketBorders from "@/data/auth-market-borders.geo.json";
import type { LocationCatalog } from "@/lib/api";

const markets = [
  { code: "KE", name: "Kenya" },
  { code: "UG", name: "Uganda" },
  { code: "TZ", name: "Tanzania" },
  { code: "ZA", name: "South Africa" },
];
const labels: Record<string, [number, number]> = {
  Nairobi: [-31, -8], Mombasa: [14, -3], Kisumu: [-28, 18], Jinja: [-34, -23],
  "Dar es Salaam": [12, 10], Johannesburg: [12, -6], "Cape Town": [-12, 5],
};
type Coordinate = number[];
type Bounds = [number, number, number, number];
type Town = { id: string; country: string; name: string };
type Place = { key: string; name: string; coordinate: Coordinate | undefined; parent?: string | null };
const continent: Bounds = [-20, -36.5, 54, 39];
const width = 560;
const height = 438;
const points = new Map(locations.features.map(({ properties, geometry }) => [
  [properties.country, properties.city, properties.area ?? ""].join("/"), geometry.coordinates,
]));
const polygons = africa.features.map(({ geometry, properties }) => ({
  ...properties,
  rings: (geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates) as Coordinate[][][],
}));
const detailedPolygons = new Map(marketBorders.features.map(({ geometry, properties }) => [
  properties.code,
  (geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates) as Coordinate[][][],
]));
const marketCodes = new Set(markets.map(({ code }) => code));
const markerShape = "M0 0C-1.75-2.3-6.5-5.65-6.5-10a6.5 6.5 0 0 1 13 0C6.5-5.65 1.75-2.3 0 0Z";

function fit(coordinates: Coordinate[], minimum: number, padding: number): Bounds {
  const xs = coordinates.map(([x]) => x);
  const ys = coordinates.map(([, y]) => y);
  const west = Math.min(...xs), east = Math.max(...xs), south = Math.min(...ys), north = Math.max(...ys);
  const x = (west + east) / 2, y = (south + north) / 2;
  const dx = Math.max((east - west) / 2 + padding, minimum);
  const dy = Math.max((north - south) / 2 + padding, minimum);
  return [x - dx, y - dy, x + dx, y + dy];
}

function projection([west, south, east, north]: Bounds) {
  const ratio = Math.cos((north + south) * Math.PI / 360);
  const scale = Math.min((width - 38) / ((east - west) * ratio), (height - 30) / (north - south));
  return ([lon, lat]: Coordinate) => [
    width / 2 + (lon - (west + east) / 2) * scale * ratio,
    height / 2 - (lat - (north + south) / 2) * scale,
  ];
}

function pointFor(town: Town, area = "") {
  return points.get([town.country, town.name, area].join("/"));
}

function draw(bounds: Bounds, detailedCountry = "") {
  const project = projection(bounds);
  const paths = polygons.map(({ code, name, rings }) => ({
    code, name, path: (code === detailedCountry ? detailedPolygons.get(code) ?? rings : rings).flatMap((polygon) => polygon.map((ring) =>
      ring.map((coordinate, index) => {
        const [x, y] = project(coordinate);
        return `${index ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
      }).join("") + "Z")).join(""),
  }));
  return { project, paths };
}

const africaDrawing = draw(continent);
const marketDrawings = new Map(polygons.filter(({ code }) => marketCodes.has(code))
  .map(({ code, rings }) => [code, draw(fit(rings.flat(2), .1, .25), code)]));

export function AccountLocationMap({ catalog, brandName, brandLogo }: { catalog: LocationCatalog | null; brandName: string; brandLogo: string }) {
  const towns = catalog?.cities ?? locations.features.flatMap(({ properties }) => properties.area === null
    ? [{ id: properties.country + "/" + properties.city, country: properties.country, name: properties.city }]
    : []);
  const [country, setCountry] = useState("");
  const [townId, setTownId] = useState("");
  const [peekCountry, setPeekCountry] = useState("");
  const [peekTownId, setPeekTownId] = useState("");
  const [focusedArea, setFocusedArea] = useState("");
  const town = towns.find(({ id }) => id === townId);
  const previewTown = town ?? towns.find(({ id }) => id === peekTownId);
  const displayedCountry = previewTown?.country || country || peekCountry;
  const countryTowns = towns.filter((entry) => entry.country === displayedCountry);
  const featured = towns.filter(({ name }) => Object.hasOwn(labels, name));
  const visibleTowns = displayedCountry ? countryTowns : featured;
  const mapTowns = country ? countryTowns : peekCountry
    ? [...towns.filter(({ country, name }) => country === peekCountry && !Object.hasOwn(labels, name)), ...featured]
    : featured;
  const areas: Place[] = previewTown
    ? catalog ? catalog.areas.filter(({ city }) => city === previewTown.id).map(({ id, name, parent_name }) => ({
      key: id, name, parent: parent_name, coordinate: pointFor(previewTown, name),
    })) : locations.features.flatMap(({ properties, geometry }) =>
      properties.country === previewTown.country && properties.city === previewTown.name && properties.area
        ? [{ key: properties.area, name: properties.area, coordinate: geometry.coordinates }] : [])
    : [];
  const townPoint = town && pointFor(town);
  const areaPoints = town ? areas.flatMap(({ coordinate }) => coordinate ? [coordinate] : []) : [];
  const drawing = townPoint ? draw(fit([townPoint, ...areaPoints], .04, .023), town.country)
    : marketDrawings.get(country) ?? africaDrawing;
  const countryName = markets.find(({ code }) => code === displayedCountry)?.name;
  const pinpoint = (value: Town) => { setCountry(value.country); setTownId(value.id); setFocusedArea(""); };
  const goToCountry = (code: string) => { setCountry(code); setTownId(""); setPeekTownId(""); setPeekCountry(""); setFocusedArea(""); };

  const markers: Place[] = town && townPoint ? [
    { key: town.id, name: town.name, coordinate: townPoint || undefined }, ...areas,
  ] : mapTowns.map((entry) => ({ key: entry.id, name: entry.name, coordinate: pointFor(entry) }));

  return (
    <section className="account-map" aria-label="Explore locations">
      <div className="account-map-header">
        <div><p className="account-map-kicker"><BrandIdentity name={brandName} logo={brandLogo} size={22} /></p><h2>Explore the map</h2></div>
        {(country || town) && <button type="button" className="account-map-back" onClick={() => goToCountry(town ? town.country : "")}>
          <ArrowLeft size={15} aria-hidden /> {town ? "Towns" : "Africa"}
        </button>}
      </div>
      <div className="account-map-markets" role="group" aria-label="Countries">
        {markets.map(({ code, name }) => (
          <button key={code} type="button" aria-pressed={country === code} data-preview={displayedCountry === code}
            onMouseEnter={() => { if (!country) { setPeekCountry(code); setPeekTownId(""); } }}
            onClick={() => goToCountry(country === code && !town ? "" : code)}>{name}</button>
        ))}
      </div>
      <div className="account-map-stage">
        <svg viewBox={`0 0 ${width} ${height}`} role="img" data-local={Boolean(town)} aria-label={town?.name ?? (country ? countryName : "Map of Africa with featured cities")}>
          <g aria-hidden="true">
            {drawing.paths.map(({ code, name, path }) => code === "water"
              ? <path key={`water-${name}`} d={path} className="map-water" fillRule="evenodd" />
              : (
              <path key={name} d={path} fillRule="evenodd" className="map-country"
                data-market={marketCodes.has(code)} data-selected={displayedCountry === code}
                onPointerEnter={(event) => {
                  if (event.pointerType === "mouse" && !country && marketCodes.has(code)) { setPeekCountry(code); setPeekTownId(""); }
                }}
                onClick={marketCodes.has(code) ? () => goToCountry(code) : undefined} />
            ))}
            {markers.map(({ key, name, coordinate }) => {
              if (!coordinate) return null;
              const [x, y] = drawing.project(coordinate);
              if (x < 8 || x > width - 8 || y < 18 || y > height - 8) return null;
              const featuredLabel = !country ? labels[name] : undefined;
              const selected = key === (focusedArea || previewTown?.id);
              const label = featuredLabel ?? (selected ? [10, -10] : undefined);
              const entry = towns.find(({ id }) => id === key);
              return (
                <g key={key} transform={`translate(${x},${y})`} className="map-marker" data-selected={selected}
                  onPointerEnter={(event) => {
                    if (event.pointerType !== "mouse") return;
                    if (entry) setPeekTownId(entry.id);
                    else setFocusedArea(key);
                  }}
                  onClick={() => entry ? pinpoint(entry) : setFocusedArea(key)}>
                  <title>{name}</title>
                  <circle className="map-marker-hit" cx="0" cy="-8" r="11" />
                  {featuredLabel && <line x1="0" y1="-8" x2={featuredLabel[0] + (featuredLabel[0] < 0 ? 4 : -4)} y2={featuredLabel[1] - 4} />}
                  <path d={markerShape} />
                  <circle className="map-marker-center" cx="0" cy="-10" r="2" />
                  {label && <text x={label[0]} y={label[1]} textAnchor={label[0] < 0 ? "end" : "start"}>{name}</text>}
                </g>
              );
            })}
          </g>
        </svg>
        <span className="account-map-current">{town?.name ?? (country ? countryName : "Africa")}</span>
      </div>
      <div className="account-map-directory">
        <h3>{previewTown ? `Neighbourhoods in ${previewTown.name}` : countryName ? `Cities and towns in ${countryName}` : "Featured cities"}</h3>
        {previewTown && !town && <div className="account-map-links">
          <button type="button" className="account-map-drill" onClick={() => pinpoint(previewTown)}>Zoom to {previewTown.name}</button>
          <button type="button" className="account-map-drill" onClick={() => setPeekTownId("")}>Show towns</button>
        </div>}
        {previewTown ? areas.length ? (
          <ul className="account-map-list" aria-label="Neighbourhoods">
            {areas.map(({ key, name, parent, coordinate }) => (
              <li key={key}>{town && coordinate
                ? <button type="button" aria-pressed={focusedArea === key} onFocus={() => setFocusedArea(key)} onClick={() => setFocusedArea(key)}><MapPin size={13} aria-hidden />{name}</button>
                : <span>{name}</span>}{parent && <small>{parent}</small>}</li>
            ))}
          </ul>
        ) : <p>No neighbourhoods listed.</p> : (
          <ul className="account-map-list" aria-label="Cities and towns">
            {visibleTowns.map((entry) => <li key={entry.id}><button type="button" onClick={() => pinpoint(entry)}>
              {pointFor(entry) && <MapPin size={13} aria-hidden />}{entry.name}
            </button></li>)}
          </ul>
        )}
      </div>
    </section>
  );
}
