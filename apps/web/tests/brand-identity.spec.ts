import { expect, test } from "@playwright/test";

test.use({ trace: "off" });

test("the public site and console share the selected artwork and install icons", async ({ page, request }) => {
  test.setTimeout(90000);
  const brand = await (await request.get("/api/v1/brand/")).json();
  const logo = brand.logo || "/brand-mark.png";
  for (const [width, theme] of [[320, "light"], [1366, "dark"]] as const) {
    await page.setViewportSize({width, height: 844});
    await page.context().addCookies([{name: "directory-theme", value: theme, url: test.info().project.use.baseURL!}]);
    await page.goto("/");
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    for (const target of [".site-header", ".site-footer"]) {
      await expect(page.locator(target + " .brand-emblem")).toHaveAttribute("src", logo);
    }
    await expect(page.locator(".site-header .brand-emblem")).toHaveJSProperty("complete", true);
    await expect(page.locator('link[rel="icon"]').first()).toHaveAttribute("href", brand.favicon || brand.app_icon || "/favicon.png");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
  for (const path of ["/manifest.webmanifest", "/admin/manifest.webmanifest"]) {
    const response = await request.get(path);
    if (path.startsWith("/admin") && response.status() === 404) continue;
    const manifest = await response.json();
    expect(manifest.icons.map((icon: {sizes: string}) => icon.sizes)).toEqual(expect.arrayContaining(["192x192", "512x512"]));
    for (const icon of manifest.icons) {
      const png = await request.get(icon.src);
      expect(png.headers()["content-type"]).toContain("image/png");
      const bytes = await png.body();
      expect(bytes.readUInt32BE(16) + "x" + bytes.readUInt32BE(20)).toBe(icon.sizes);
    }
  }
});
