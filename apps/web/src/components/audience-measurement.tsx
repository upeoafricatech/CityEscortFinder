"use client";

import { usePathname } from "next/navigation";
import { useState, useSyncExternalStore } from "react";

const preferenceKey = "directory-audience-measurement";
const preferenceEvent = "directory-measurement-change";
const pages: Record<string, string> = { "/": "home", "/pricing": "pricing", "/guides": "guides" };

function isAllowed() {
  try {
    return localStorage.getItem(preferenceKey) === "allow";
  } catch {
    return false;
  }
}

function subscribe(listener: () => void) {
  window.addEventListener("storage", listener);
  window.addEventListener(preferenceEvent, listener);
  return () => {
    window.removeEventListener("storage", listener);
    window.removeEventListener(preferenceEvent, listener);
  };
}

export function AudienceMeasurement() {
  const path = usePathname();
  const allowed = useSyncExternalStore(subscribe, isAllowed, () => false);
  const [error, setError] = useState("");
  if (path === "/privacy") {
    return <section className="wrap panel stack" aria-labelledby="measurement-choice" style={{marginBlock:"1rem"}}>
      <h2 id="measurement-choice">Audience measurement</h2>
      <p>Allow this browser to count visits to Home, Pricing and Guides through Google Tag Manager. You can change this choice here at any time.</p>
      <label><input type="checkbox" checked={allowed} onChange={(event) => {
        try {
          localStorage.setItem(preferenceKey, event.target.checked ? "allow" : "deny");
          window.dispatchEvent(new Event(preferenceEvent));
          setError("");
        } catch { setError("Your browser could not save this preference."); }
      }} /> Allow audience measurement</label>
      {error && <p role="status">{error}</p>}
    </section>;
  }
  const page = pages[path];
  if (!allowed || !page) return null;
  return <iframe key={page} hidden title="Audience measurement" referrerPolicy="no-referrer"
    sandbox="allow-scripts" src={`/api/v1/measurement/${page}/`} />;
}
