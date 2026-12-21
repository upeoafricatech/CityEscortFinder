const color = (value: string | undefined, fallback: string) =>
  value && /^#[0-9a-f]{6}$/i.test(value) ? value : fallback;

export const brand = {
  name: process.env.APP_NAME || "CityEscortFinder",
  shortName: process.env.APP_SHORT_NAME || "CityEscort",
  description: process.env.APP_DESCRIPTION || "A consent-first social directory for adults.",
  tagline: process.env.APP_TAGLINE || "Find verified escorts",
  directoryDescription: "Browse verified escorts by city, town, or neighbourhood.",
  url: process.env.APP_BASE_URL || "http://localhost:3000",
  contact: process.env.SUPPORT_EMAIL || "",
  logo: "/brand-mark.png",
  favicon: "/favicon.png",
  icon: process.env.APP_ICON_URL || "/icon-192.png",
  largeIcon: process.env.APP_LARGE_ICON_URL || "/icon-512.png",
  maskableIcon: process.env.APP_MASKABLE_ICON_URL || "/maskable-512.png",
  defaultTheme: process.env.APP_THEME === "dark" ? "dark" : "light",
  colors: {
    ink: color(process.env.BRAND_BACKGROUND, "#0b0b0f"),
    secondary: color(process.env.BRAND_SECONDARY_BACKGROUND, "#111118"),
    surface: color(process.env.BRAND_SURFACE, "#17171f"),
    primary: color(process.env.BRAND_PRIMARY, "#be185d"),
    rose: color(process.env.BRAND_ACCENT, "#f472b6"),
    text: color(process.env.BRAND_TEXT, "#f5f5f7"),
    muted: color(process.env.BRAND_MUTED, "#9696a5"),
    border: color(process.env.BRAND_BORDER, "#292932"),
    success: color(process.env.BRAND_SUCCESS, "#22c55e"),
    error: color(process.env.BRAND_ERROR, "#ef4444"),
    warning: color(process.env.BRAND_WARNING, "#f59e0b"),
  },
};
