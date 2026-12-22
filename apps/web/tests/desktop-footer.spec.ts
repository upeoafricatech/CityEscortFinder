import { expect, test } from "@playwright/test";

test("desktop footer keeps essential actions, disclosures and privacy routes", async ({ page, baseURL }) => {
  for (const [width, theme] of [[1440, "light"], [1024, "dark"], [840, "light"]] as const) {
    await page.setViewportSize({ width, height: 800 });
    await page.context().addCookies([{ name: "directory-theme", value: theme, url: baseURL! }]);
    await page.goto("/disclaimer");
    const footer = page.getByRole("contentinfo");
    await expect(footer).toBeVisible();
    await expect(footer.getByRole("navigation", { name: "Legal and safety" }).getByRole("link"))
      .toHaveText(["Safety centre", "Privacy policy", "Terms of use", "Disclaimer"]);
    await expect(footer.getByRole("link", { name: "Install app" })).toHaveAttribute("href", "/install");
    await expect(footer.getByText("18+", { exact: true })).toBeVisible();
    await expect(footer.locator("p")).toContainText("advertising directory for adults aged 18 and over");
    await expect(footer.getByText(/DMCA Protected|GDPR certified/i)).toHaveCount(0);
    await expect(footer.locator('a[href="/blog"], a[href="/escorts"], a[href="/agencies"], a[href="/locations"], a[href="/pricing"], a[href="/guides"]')).toHaveCount(0);
    expect(await footer.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    expect(await footer.locator("a").evaluateAll(links => links.every(link => link.getBoundingClientRect().height >= 44))).toBe(true);
  }

  const footer = page.getByRole("contentinfo");
  const privacy = footer.getByRole("link", { name: /GDPR/ });
  await privacy.focus();
  await page.keyboard.press("Tab");
  await expect(footer.getByRole("link", { name: /DMCA/ })).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(privacy).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/privacy#data-rights$/);
  await expect(page.locator("#data-rights")).toBeInViewport();
  const resources = page.locator('#data-rights a[rel="noreferrer"]');
  await expect(resources.filter({ hasText: "GDPR" })).toHaveAttribute("href", /^https:\/\/commission\.europa\.eu\//);
  await expect(resources.filter({ hasText: "Kenya" })).toHaveAttribute("href", "https://odpc.go.ke/rights-of-a-data-subject/");
  await footer.getByRole("link", { name: /DMCA/ }).click();
  await expect(page).toHaveURL(/\/safety#copyright$/);
  await expect(page.locator("#copyright")).toBeInViewport();
  await expect(page.locator('#copyright a[rel="noreferrer"]')).toHaveAttribute("href", "https://www.copyright.gov/512/");
  await page.getByRole("link", { name: "removal form" }).click();
  await expect(page.locator("#removal")).toBeInViewport();
  await page.getByRole("button", { name: "Request help or removal" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator(".site-footer")).toBeHidden();
  await expect(page.locator(".mobile-tabs")).toBeVisible();
});

test("footer install arrow relays on hover and respects reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/contact");
  const install = page.locator(".footer-install");
  const arrows = install.locator(".install-arrows");
  await install.hover();
  await expect(arrows).toHaveCSS("animation-name", "install-relay");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(arrows).toHaveCSS("animation-name", "none");
  await install.click();
  await expect(page).toHaveURL(/\/install$/);
  await expect(page.locator(".help-app img")).toHaveJSProperty("complete", true);
  expect(await page.locator(".help-app img").evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
});

test("support channels and safety guidance work on narrow and wide screens", async ({ page, baseURL }) => {
  for (const [width, theme] of [[320, "dark"], [1280, "light"]] as const) {
    await page.context().addCookies([{ name: "directory-theme", value: theme, url: baseURL! }]);
    await page.setViewportSize({ width, height: 780 });
    for (const path of ["/contact", "/disclaimer", "/terms", "/privacy", "/safety", "/install"]) {
      await page.goto(path);
      const help = page.getByRole("complementary", { name: "Support options" });
      await expect(help.getByRole("link", { name: /WhatsApp/ })).toHaveAttribute("href", "https://wa.me/254775991666");
      await expect(help.getByRole("link", { name: /775 991 666/ })).toHaveAttribute("href", "tel:+254775991666");
      await expect(help.getByRole("link", { name: "support@cityescortfinder.com" })).toHaveAttribute("href", "mailto:support@cityescortfinder.com");
      expect(await help.locator("a").evaluateAll(links => links.every(link => link.getBoundingClientRect().height >= 44))).toBe(true);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), path).toBe(true);
      if (path === "/contact") await expect(help).toContainText("Guaranteed reply on WhatsApp");
      if (path === "/disclaimer" || path === "/safety") {
        await expect(page.getByRole("heading", { name: "Never send money in advance" })).toBeInViewport();
      }
      if (path === "/safety") {
        await expect(page.locator('a[href="tel:112"]')).toBeVisible();
        await expect(page.getByText(/Ask about a reversal/)).toBeVisible();
      }
    }
  }
});
