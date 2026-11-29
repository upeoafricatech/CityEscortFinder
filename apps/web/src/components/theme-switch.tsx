"use client";

import { useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";
import * as Switch from "@radix-ui/react-switch";

const event = "directory-theme";
const subscribe = (callback: () => void) => {
  window.addEventListener(event, callback);
  return () => window.removeEventListener(event, callback);
};
const read = () => document.documentElement.dataset.theme === "light";

export function ThemeSwitch({ defaultLight }: { defaultLight: boolean }) {
  const light = useSyncExternalStore(subscribe, read, () => defaultLight);
  return (
    <Switch.Root className="theme-switch" aria-label="Light theme" checked={light}
      onCheckedChange={(checked) => {
        const theme = checked ? "light" : "dark";
        document.documentElement.dataset.theme = theme;
        document.cookie = `directory-theme=${theme}; path=/; max-age=31536000; SameSite=Lax${location.protocol === "https:" ? "; Secure" : ""}`;
        window.dispatchEvent(new Event(event));
      }}>
      {light ? <Sun size={19} aria-hidden /> : <Moon size={19} aria-hidden />}
    </Switch.Root>
  );
}
