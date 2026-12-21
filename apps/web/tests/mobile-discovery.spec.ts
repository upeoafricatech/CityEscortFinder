import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

test("city shortcuts, neighbourhood search and tab history use catalogue IDs", async ({ page, request }) => {
  const catalog = await (await request.get("/api/v1/location-catalog/")).json();
  const mombasa = catalog.cities.find((city: { name: string }) => city.name === "Mombasa");
  const area = catalog.areas.find((item: { name: string; city: string }) => item.name === "Kiembeni" && item.city === mombasa.id);
  await page.goto("/");
  const tabs = page.getByRole("navigation", { name: "Main tabs" });
  await expect(tabs.getByRole("link")).toHaveText(["Explore", "Videos", "List profile", "Agencies", "Account"]);
  await expect(page.getByRole("link", { name: "Mombasa", exact: true })).toHaveAttribute("href", `/?country=KE&city=${mombasa.id}#featured-listings`);
  await page.getByRole("button", { name: "City or neighbourhood" }).tap();
  const search = page.getByRole("searchbox", { name: "City or neighbourhood" });
  await search.fill("NoSuchPlace999");
  await expect(page.getByText(/No matches/)).toBeVisible();
  await search.fill("Kiembeni");
  await page.getByRole("dialog").getByRole("button", { name: /Kiembeni.*Mombasa/ }).first().tap();
  await expect(page).toHaveURL(`/?country=KE&city=${mombasa.id}&area=${area.id}#featured-listings`);
  await expect(page.getByRole("link", { name: "Remove Kiembeni" })).toBeVisible();
  if (!catalog.countries.find((item: { code: string }) => item.code === "KE").enabled) {
    await expect(page.getByText("Public listings in Kenya are currently closed.")).toBeVisible();
  }
  await tabs.getByText("Videos").tap();
  await expect(tabs.getByText("Videos")).toHaveAttribute("aria-current", "page");
  await tabs.getByText("Explore").tap();
  await expect(page.getByRole("link", { name: "Remove Kiembeni" })).toBeVisible();
  await page.getByRole("link", { name: "Remove Mombasa" }).tap();
  await expect(page).toHaveURL("/?country=KE#featured-listings");
  await tabs.getByText("Agencies").tap();
  await expect(page).toHaveURL("/agencies");
  await expect(tabs.getByText("Account")).toHaveAttribute("href", "/dashboard");
  await tabs.getByText("Account").tap();
  await expect(page).toHaveURL("/auth/login");
});

test("Back and Escape discard edits, Reset applies without losing tier", async ({ page }) => {
  await page.goto("/escorts?tier=vip&country=KE&gender=woman&q=Example");
  const open = page.getByRole("button", { name: "More filters" });
  const sheet = page.getByRole("dialog");
  await open.click();
  await sheet.getByLabel("Profile name").fill("Unsaved");
  await page.goBack();
  await expect(sheet).toHaveCount(0);
  await expect(open).toBeFocused();
  await open.click();
  await expect(sheet.getByLabel("Profile name")).toHaveValue("Example");
  await page.keyboard.press("Escape");
  await expect(sheet).toHaveCount(0);
  await open.click();
  await sheet.getByText("Reset").click();
  await expect(sheet.getByLabel("Profile name")).toHaveValue("");
  await expect(sheet.getByLabel("Gender")).toHaveValue("");
  await sheet.getByText("Apply filters").click();
  await expect(sheet).toHaveCount(0);
  await expect(page).toHaveURL(/\/escorts\?tier=vip(&sort=recent)?$/);
  await page.goBack();
  await expect(page).toHaveURL(/country=KE&gender=woman&q=Example/);
  await expect(sheet).toHaveCount(0);
});

test("short viewport, dark mode, sheet actions and tab scroll restoration", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 480 });
  await page.goto("/");
  if (await page.locator("html").getAttribute("data-theme") !== "dark") await page.getByRole("switch").tap();
  await page.getByRole("button", { name: "More filters" }).tap();
  const sheet = page.getByRole("dialog");
  await expect(sheet.getByText("Apply filters")).toBeInViewport({ ratio: 1 });
  await sheet.getByRole("button", { name: /^Country / }).tap();
  await expect(sheet.getByText("Apply filters")).toBeInViewport({ ratio: 1 });
  await sheet.getByLabel("Close").tap();
  await expect(sheet).toHaveCount(0);
  const tabs = page.getByRole("navigation", { name: "Main tabs" });
  await page.evaluate(() => window.scrollTo(0, 120));
  await tabs.getByText("Videos").tap();
  await expect(page).toHaveURL("/videos");
  await tabs.getByText("Explore").tap();
  await expect(page).toHaveURL("/");
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(120);
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});

test("short mobile menu keeps tabs clear and closes on outside tap", async ({ page }) => {
  await page.setViewportSize({width: 360, height: 520});
  await page.goto("/pricing");
  const nav = page.getByRole("navigation", {name: "Main navigation"});
  const toggle = nav.getByRole("button", {name: "Menu"});
  await toggle.tap();
  const resources = nav.getByText("Safety & more", { exact: true });
  await resources.tap();
  await expect(nav.getByRole("link", {name: "Guides"})).toHaveAttribute("href", "/guides");
  await expect(nav.getByRole("link", {name: "Our Blog"})).toHaveAttribute("href", "/blog");
  const menu = await nav.locator(".nav-links").boundingBox();
  const tabs = await page.getByRole("navigation", {name: "Main tabs"}).boundingBox();
  expect(menu!.y + menu!.height).toBeLessThanOrEqual(tabs!.y);
  await page.touchscreen.tap(5, 104);
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await toggle.tap();
  await expect(nav.getByRole("link", {name: "Guides"})).toHaveCount(0);
  await nav.getByRole("link", {name: "Locations"}).tap();
  await expect(page).toHaveURL("/locations");
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
});

test("device theme follows changes until a manual override", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await page.goto("/");
  await page.getByRole("button", { name: "Menu", exact: true }).tap();
  await page.getByText("Safety & more", { exact: true }).tap();
  await page.getByRole("checkbox", { name: "Use device theme" }).check();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.emulateMedia({ colorScheme: "light" });
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("switch", { name: "Light theme" }).tap();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});


test("guest listing action switches to account initials after sign in", async ({page}) => {
  let signedIn = false;
  await page.route("**/api/v1/auth/session/", route => route.fulfill({ json: {
    account: signedIn ? { email: "tester@example.invalid", initials: "DS" } : null,
  }}));
  await page.goto("/");
  const tabs = page.getByRole("navigation", { name: "Main tabs" });
  const create = tabs.getByRole("link", { name: "List profile" });
  await expect(create).toHaveAttribute("href", "/onboarding");
  await expect(page.locator(".browse-intro")).toHaveCSS("text-align", "center");
  for (const width of [320, 390, 430]) {
    await page.setViewportSize({width, height: 844});
    const box = (await create.boundingBox())!;
    expect(Math.abs(box.x + box.width / 2 - width / 2)).toBeLessThan(1);
    expect(await tabs.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
  }
  signedIn = true;
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await expect(tabs.locator(".tab-initials")).toHaveText("DS");
  await expect(create).toHaveCount(0);
  await expect(tabs.getByRole("link")).toHaveCount(4);
  await tabs.getByRole("link", {name: "Account"}).tap();
  await expect(page).toHaveURL(/\/dashboard/);
});
