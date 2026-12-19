"use client";

import { useEffect, useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";
import * as Switch from "@radix-ui/react-switch";

const event = "directory-theme";
const subscribe = (callback: () => void) => {
  window.addEventListener(event, callback);
  return () => window.removeEventListener(event, callback);
};
const read = () => document.documentElement.dataset.theme === "light";

const followsSystem = () => document.documentElement.dataset.systemTheme === "true";
const preference = "(prefers-color-scheme: dark)";

function updateTheme(value: "dark" | "light" | "system") {
  const root = document.documentElement;
  root.dataset.systemTheme = String(value === "system");
  root.dataset.theme = value === "system" ? (matchMedia(preference).matches ? "dark" : "light") : value;
  document.cookie = `directory-theme=${value}; path=/; max-age=31536000; SameSite=Lax${location.protocol === "https:" ? "; Secure" : ""}`;
  window.dispatchEvent(new Event(event));
}

export function SystemTheme() {
  const system = useSyncExternalStore(subscribe, followsSystem, () => false);
  useEffect(() => {
    if (!system) return;
    const media = matchMedia(preference);
    const sync = () => {
      document.documentElement.dataset.theme = media.matches ? "dark" : "light";
      window.dispatchEvent(new Event(event));
    };
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, [system]);

  return <label className="mobile-extra system-theme">
    <input type="checkbox" checked={system} onChange={e => updateTheme(e.target.checked ? "system" : read() ? "light" : "dark")} />
    Use device theme
  </label>;
}

export function ThemeSwitch({ defaultLight }: { defaultLight: boolean }) {
  const light = useSyncExternalStore(subscribe, read, () => defaultLight);
  return (
    <Switch.Root className="theme-switch" aria-label="Light theme" checked={light}
      onCheckedChange={checked => updateTheme(checked ? "light" : "dark")}>
      {light ? <Sun size={19} aria-hidden /> : <Moon size={19} aria-hidden />}
    </Switch.Root>
  );
}
