import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test("mobile navigation works at 320px without overflow", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 750 });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  const top = page.getByRole("navigation", { name: "Main navigation" });
  const hero = page.getByRole("heading", { name: "Find verified escorts near you" });
  await expect(hero).toBeVisible();
  const titleSize = await hero.evaluate((heading) => parseFloat(getComputedStyle(heading).fontSize));
  const menu = top.getByText("Escorts", { exact: true });
  const toggle = top.getByRole("button", { name: "Menu", exact: true });
  await expect(toggle).toBeVisible();
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect((await page.getByRole("banner").boundingBox())?.height).toBeLessThanOrEqual(70);
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await menu.click();
  await page.keyboard.press("Escape");
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await page.keyboard.press("Escape");
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(toggle).toBeFocused();
  await toggle.click();
  await menu.click();
  await top.getByRole("link", { name: "All escorts" }).click();
  const browse = page.getByRole("heading", { name: "Browse escorts" });
  await expect(browse).toBeVisible();
  expect(await browse.evaluate((heading) => parseFloat(getComputedStyle(heading).fontSize))).toBe(titleSize);
  await toggle.click();
  await menu.click();
  await top.getByRole("link", { name: "VIP", exact: true }).click();
  await expect(page.getByRole("heading", { name: "VIP escorts" })).toBeVisible();
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await toggle.click();
  await menu.click();
  await top.getByRole("link", { name: "VVIP", exact: true }).click();
  await expect(page.getByRole("heading", { name: "VVIP escorts" })).toBeVisible();
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await toggle.click();
  await menu.click();
  await top.getByRole("link", { name: "Videos" }).click();
  await expect(page.getByRole("heading", { name: "Escort videos" })).toBeVisible();

  await page.setViewportSize({ width: 736, height: 760 });
  await expect(top).toBeVisible();
  await toggle.click();
  await top.getByRole("link", { name: "Home" }).click();
  await expect(page.getByRole("heading", { name: "Search the directory" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(736);
  await page.setViewportSize({ width: 1131, height: 760 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1131);

  const account = page.getByRole("banner").getByRole("link", { name: "Account" });
  const accountColor = await account.evaluate((element) => getComputedStyle(element).backgroundColor);
  await account.hover();
  await expect.poll(() => account.evaluate((element) => getComputedStyle(element).backgroundColor)).not.toBe(accountColor);
  await expect(account).toHaveCSS("transform", "matrix(1, 0, 0, 1, 0, -2)");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(account).toHaveCSS("transform", "none");
});

test("registration, validation, private draft persistence, deletion and sign out", async ({ page }) => {
  await page.goto("/auth/register");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Enter a valid email address.")).toBeVisible();
  await page.getByLabel("Email address").fill(`test-${randomUUID()}@example.test`);
  await page.getByLabel("Password", { exact: true }).fill("morning-trail-amethyst-2321");
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Profile workspace" })).toBeVisible({ timeout: 15_000 });
  await page.getByLabel("Display name").fill("Test draft");
  await page.getByLabel("Introduction").fill("Hiking and long walks.");
  await page.getByLabel(/I consent/).check();
  await page.getByLabel("Allow visibility when eligible").check();
  await page.getByRole("button", { name: "Save draft" }).click();
  await expect(page.getByText("Profile saved.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Private profile" })).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Display name")).toHaveValue("Test draft");
  await page.getByRole("button", { name: "Delete profile", exact: true }).click();
  await page.getByRole("button", { name: "Yes, delete profile" }).click();
  await expect(page.getByText("Profile deleted.")).toBeVisible();
  await expect(page.getByLabel("Display name")).toHaveValue("");
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in to manage your profile" })).toBeVisible();
});

test("theme persists and manifest declares installable icon sizes", async ({ page, request }) => {
  await page.goto("/");
  const theme = page.getByRole("switch", { name: "Light theme" });
  await expect(theme).toBeVisible();
  const oppositeTheme = await page.locator("html").getAttribute("data-theme") === "light" ? "dark" : "light";
  await theme.focus();
  await page.keyboard.press("Space");
  await expect(page.locator("html")).toHaveAttribute("data-theme", oppositeTheme);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", oppositeTheme);

  const manifest = await (await request.get("/manifest.webmanifest")).json();
  expect(manifest.display).toBe("standalone");
  expect(manifest.icons).toEqual(expect.arrayContaining([expect.objectContaining({ sizes: "512x512", purpose: "maskable" })]));
  for (const icon of manifest.icons) expect((await request.get(icon.src)).ok()).toBeTruthy();
});

test("production web serves an offline shell without caching profile or account responses", async ({ page, context }) => {
  test.skip(process.env.PLAYWRIGHT_VERIFY_OFFLINE !== "1", "Requires the production web image.");
  await page.goto("/");
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null);
  await page.goto("/discover");
  await page.goto("/dashboard");
  const cachedPaths = await page.evaluate(async () => {
    const cachesList = await Promise.all((await caches.keys()).map((key) => caches.open(key)));
    const requests = (await Promise.all(cachesList.map((cache) => cache.keys()))).flat();
    return requests.map((request) => new URL(request.url).pathname);
  });
  expect(cachedPaths).toEqual(["/offline.html"]);
  await context.setOffline(true);
  await page.goto("/locations");
  await expect(page.getByRole("heading", { name: "You’re offline" })).toBeVisible();
});


test("searchable location fields reveal progressively and reset dependent selections", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 820 });
  await page.goto("/");
  const filter = page.getByRole("form", { name: "Search the directory" });
  const country = filter.getByRole("button", { name: /^Country / });
  const town = filter.getByRole("button", { name: /^City or town / });
  const area = filter.getByRole("button", { name: /^Neighbourhood / });
  await expect(town).toHaveCount(0);
  await expect(area).toHaveCount(0);
  await country.click();
  const countries = filter.getByRole("list", { name: "Country choices" });
  await expect(filter.getByRole("searchbox", { name: "Search country" })).toHaveAttribute("placeholder", "Search");
  await expect(countries.getByRole("button")).toHaveText(["All countries", "Kenya", "Uganda", "Tanzania", "South Africa"]);
  await countries.getByRole("button", { name: "Kenya", exact: true }).click();

  await expect(town).toBeVisible();
  await expect(area).toHaveCount(0);
  await town.click();
  const citySearch = filter.getByRole("searchbox", { name: "Search city or town" });
  await citySearch.fill("momb");
  await citySearch.press("ArrowDown");
  await expect(filter.getByRole("button", { name: "Mombasa", exact: true })).toBeFocused();
  await page.keyboard.press("Enter");
  await area.click();
  const areaSearch = filter.getByRole("searchbox", { name: "Search neighbourhood" });
  await areaSearch.fill("Bamb");
  await areaSearch.press("Enter");
  const local = filter.getByRole("button", { name: /^Local area / });
  await expect(local).toBeVisible();
  await local.click();
  await filter.getByRole("button", { name: "Kiembeni", exact: true }).click();
  await filter.getByRole("combobox", { name: "Gender" }).selectOption("woman");
  await filter.getByRole("button", { name: "More filters" }).click();
  await filter.getByRole("spinbutton", { name: "Minimum age" }).fill("30");
  await filter.getByRole("spinbutton", { name: "Maximum age" }).fill("25");
  await filter.getByRole("button", { name: "Search profiles" }).click();
  await expect(filter.getByRole("alert")).toHaveText("Maximum age must be at least the minimum age.");
  await filter.getByRole("spinbutton", { name: "Maximum age" }).fill("40");
  await filter.getByRole("button", { name: "Search profiles" }).click();
  await expect(page).toHaveURL(/\/discover\?country=KE&city=[^&]+&area=/);
  await expect(page.getByRole("heading", { name: "Search results" })).toBeVisible();
  await expect(area).toHaveAccessibleName("Neighbourhood Bamburi");
  await expect(local).toHaveAccessibleName("Local area Kiembeni");
  await expect(filter.getByRole("combobox", { name: "Gender" })).toHaveValue("woman");
  await expect(filter.getByRole("spinbutton", { name: "Minimum age" })).toHaveValue("30");
  await expect(filter.getByRole("spinbutton", { name: "Maximum age" })).toHaveValue("40");

  await country.click();
  await filter.getByRole("button", { name: "Uganda", exact: true }).click();
  await expect(town).toHaveAccessibleName("City or town All cities and towns");
  await expect(area).toHaveCount(0);
  await expect(local).toHaveCount(0);
  await town.click();
  await citySearch.fill("Kamp");
  await citySearch.press("Enter");
  await expect(area).toBeVisible();
  await area.click();
  await areaSearch.fill("Ntin");
  await expect(filter.getByRole("button", { name: "Ntinda", exact: true })).toBeVisible();
  await areaSearch.press("Escape");
  await expect(area).toBeFocused();

  for (const [market, city] of [["Tanzania", "Dar es Salaam"], ["South Africa", "Cape Town"]]) {
    await country.click();
    await filter.getByRole("button", { name: market, exact: true }).click();
    await town.click();
    await expect(filter.getByRole("button", { name: city, exact: true })).toBeVisible();
    await citySearch.press("Escape");
  }
});


test("pricing stays in the header and legal pages are linked from the footer", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Main navigation" });
  await nav.getByRole("button", { name: "Menu", exact: true }).click();
  await nav.getByRole("link", { name: "Pricing" }).click();
  await expect(page.getByRole("heading", { name: "Advertise on CityEscortFinder" })).toBeVisible();
  const legal = page.getByRole("navigation", { name: "Legal and safety" });
  for (const [label, heading] of [
    ["Safety", "Safety centre"],
    ["Privacy Policy", "Privacy Policy"],
    ["Terms of Use", "Terms of Use"],
    ["Disclaimer", "Disclaimer"],
  ]) {
    await expect(nav.getByRole("link", { name: label, exact: true })).toHaveCount(0);
    await legal.getByRole("link", { name: label, exact: true }).click();
    await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
  }
});


test("browse stays concise and the header links reach the renamed Agencies page and blog", async ({ page, request }) => {
  await page.goto("/discover?tier=vvip");
  await expect(page.getByRole("heading", { name: "VVIP escorts" })).toBeVisible();
  await expect(page.getByText("Browse verified escorts by city, neighbourhood, or local area.")).toBeVisible();
  await expect(page.getByText("Escort directory", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Kiembeni", exact: true })).toHaveCount(0);

  const nav = page.getByRole("navigation", { name: "Main navigation" });
  await expect(nav.locator(".nav-links > a svg")).toHaveCount(0);
  await nav.getByText("Escorts", { exact: true }).click();
  const vip = nav.getByRole("link", { name: "VIP", exact: true });
  const vvip = nav.getByRole("link", { name: "VVIP", exact: true });
  await expect(vip.locator("svg")).toHaveCSS("color", "rgb(148, 96, 26)");
  await expect(vvip.locator("svg")).toHaveCSS("color", "rgb(40, 101, 166)");
  await expect(vip.locator("..")).toHaveCSS("border-top-left-radius", "0px");
  const homeSize = await nav.getByRole("link", { name: "Home" }).evaluate((item) => parseFloat(getComputedStyle(item).fontSize));
  expect(await vip.evaluate((item) => parseFloat(getComputedStyle(item).fontSize))).toBeLessThan(homeSize);

  const legacy = await request.get("/massage-agencies?page=2", { maxRedirects: 0 });
  expect(legacy.status()).toBe(308);
  const redirect = new URL(legacy.headers()["location"], page.url());
  expect(redirect.pathname + redirect.search).toBe("/agencies?page=2");
  await nav.getByRole("link", { name: "Agencies", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Agencies", exact: true })).toBeVisible();
  await nav.getByRole("link", { name: "Our Blog" }).click();
  await expect(page.getByRole("heading", { name: "No articles yet" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Read article" })).toHaveCount(0);
  expect((await request.get("/blog/browse-escorts-by-neighbourhood")).status()).toBe(404);
  await nav.getByRole("link", { name: "Contact Us" }).click();
  await expect(page.getByRole("heading", { name: "Contact Us" })).toBeVisible();
});

test("local pricing preview switches durations and keeps the agency plan monthly", async ({ page, request }) => {
  test.skip(process.env.PLAYWRIGHT_PRICING_PREVIEW !== "1", "Requires the seeded local pricing preview");
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto("/");
  const titleSize = await page.getByRole("heading", { name: "Find verified escorts near you" }).evaluate((heading) => getComputedStyle(heading).fontSize);
  await page.goto("/pricing");
  await expect(page.getByRole("heading", { name: "Advertise on CityEscortFinder" })).toHaveCSS("font-size", titleSize);
  const durations = page.getByRole("group", { name: "Listing duration" });
  const individual = page.getByRole("region", { name: "Individual plans" });
  const agency = page.getByRole("region", { name: "Agency plans" });
  await expect(individual.getByRole("article")).toHaveCount(4);
  await expect(durations.getByRole("button", { name: "7 days" })).toHaveAttribute("aria-pressed", "true");
  await expect(individual.getByText("KES 450", { exact: true })).toBeVisible();
  await expect(individual.getByText(/standard directory profile/)).toBeVisible();
  await durations.getByRole("button", { name: "30 days" }).click();
  await expect(individual.getByText("KES 1,500", { exact: true })).toBeVisible();
  await expect(agency.getByText("KES 14,000", { exact: true })).toBeVisible();
  await expect(agency.getByText("One business listing in the Agencies directory")).toBeVisible();
  expect((await individual.boundingBox())!.y).toBeLessThan((await agency.boundingBox())!.y);
  const regular = individual.getByRole("article").filter({ has: page.getByRole("heading", { name: "Regular", exact: true }) });
  await expect(regular.getByText("Pause visibility at any time")).toBeVisible();
  await expect(regular.getByRole("link", { name: "Select Regular" })).toHaveAttribute("href", "/checkout?plan=regular&country=KE&days=30");
  await expect(regular.locator(".pricing-plan-head")).toHaveCSS("background-image", /linear-gradient/);
  await expect(agency.getByRole("article")).toHaveCSS("border-top-left-radius", "0px");
  await expect(agency.getByRole("link", { name: "Select Agency Diamond" })).toHaveCSS("border-top-left-radius", "0px");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await page.getByText("How do I pay for a plan?", { exact: true }).click();
  await expect(page.getByText(/Online checkout is in development. You can create your profile now and save it as a draft/)).toBeVisible();
  await page.getByText("Can I edit or pause my ad?", { exact: true }).click();
  await expect(page.getByText(/Changes to reviewed profile details must be approved again/)).toBeVisible();
  const pricingSurface = page.locator(".advertising");
  const initialColor = await pricingSurface.evaluate((element) => getComputedStyle(element).backgroundColor);
  await page.getByRole("switch", { name: "Light theme" }).click();
  await expect(pricingSurface).not.toHaveCSS("background-color", initialColor);
  expect((await request.get("/internal/pricing-preview/")).status()).toBe(404);
  expect(await (await request.get("/api/v1/pricing/")).json()).toEqual([]);
});


test("homepage places filters beside the hero on desktop and stacks them on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 850 });
  await page.goto("/");
  const hero = page.getByRole("heading", { name: "Find verified escorts" });
  const sidebar = page.getByRole("complementary", { name: "Location filters" });
  await expect(sidebar.getByRole("form", { name: "Search the directory" })).toBeVisible();
  await expect(page.getByRole("banner")).toHaveCSS("background-color", "rgb(38, 11, 57)");
  await expect(sidebar).toHaveCSS("background-color", "rgb(214, 0, 98)");
  await expect(sidebar.getByRole("button", { name: /^Country / })).toHaveCSS("border-top-left-radius", "0px");
  await expect(sidebar.getByRole("button", { name: "Search profiles" })).toHaveCSS("border-top-left-radius", "0px");
  const desktopHero = await hero.boundingBox();
  const desktopSidebar = await sidebar.boundingBox();
  expect(desktopSidebar!.x).toBe(0);
  expect(desktopSidebar!.x + desktopSidebar!.width).toBeLessThan(desktopHero!.x);
  await expect(page.getByRole("switch", { name: "Light theme" })).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  expect(desktopSidebar!.y).toBeLessThan(desktopHero!.y);
  const country = await sidebar.getByRole("button", { name: /^Country / }).boundingBox();
  const genderControl = sidebar.getByRole("combobox", { name: "Gender" });
  const gender = await genderControl.boundingBox();
  expect(gender!.y).toBeGreaterThan(country!.y);
  await expect(genderControl.locator("option")).toHaveText([
    "Any gender", "Woman", "Man", "Trans woman", "Trans man", "Non-binary", "Another identity",
  ]);

  await page.setViewportSize({ width: 890, height: 850 });
  const narrowDesktopHero = await hero.boundingBox();
  const narrowDesktopSidebar = await sidebar.boundingBox();
  expect(narrowDesktopSidebar!.x + narrowDesktopSidebar!.width).toBeLessThan(narrowDesktopHero!.x);

  await page.setViewportSize({ width: 390, height: 850 });
  const mobileHero = await hero.boundingBox();
  const mobileSidebar = await sidebar.boundingBox();
  expect(mobileSidebar!.y).toBeGreaterThan(mobileHero!.y + mobileHero!.height);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);

  await page.setViewportSize({ width: 320, height: 850 });
  const actions = page.getByRole("region", { name: "Escort listings" }).locator(".home-listing-actions");
  await expect(actions.getByRole("link", { name: "Shuffle" })).toBeVisible();
  const mobileActions = await actions.boundingBox();
  expect(mobileActions!.x + mobileActions!.width).toBeLessThanOrEqual(320);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});


test("homepage country and city links select real directory filters", async ({ page, request }) => {
  await page.goto("/");
  const listings = page.getByRole("region", { name: "Escort listings" });
  await expect(listings.locator(".home-listing-count")).toHaveText(/\d[\d,]*(?:–[\d,]+)? of [\d,]+ listings?/);
  const tiers = listings.getByRole("navigation", { name: "Listing tier" });
  await expect(tiers.getByRole("link", { name: "All" })).toHaveAttribute("aria-current", "true");
  await tiers.getByRole("link", { name: "VVIP", exact: true }).click();
  await expect(tiers.getByRole("link", { name: "VVIP", exact: true })).toHaveAttribute("aria-current", "true");
  await listings.getByRole("link", { name: "Shuffle" }).click();
  await expect(page).toHaveURL(/tier=vvip&shuffle=\d+#featured-listings$/);
  await expect(tiers.getByRole("link", { name: "All" })).toHaveAttribute("href", /\/\?shuffle=\d+#featured-listings$/);
  await expect(page.locator(".home-destinations")).toHaveText(/^CityEscortFinder helps you find verified escorts near you/);
  await expect(page.locator(".home-destinations").getByRole("link", { name: "Kenya" })).toHaveCSS("font-weight", "400");
  await expect(page).toHaveTitle(/^CityEscortFinder/);
  const response = await request.get("/api/v1/location-catalog/");
  expect(response.ok()).toBeTruthy();
  const { cities } = await response.json() as { cities: { name: string; country: string; id: string }[] };
  const destinations = [
    { name: "Kenya", code: "KE", towns: ["Nairobi", "Mombasa", "Ukunda", "Malindi", "Kiambu", "Kilifi", "Kisumu", "Machakos", "Eldoret", "Voi"] },
    { name: "Uganda", code: "UG", towns: ["Kampala", "Entebbe", "Jinja"] },
    { name: "Tanzania", code: "TZ", towns: ["Dar es Salaam", "Arusha", "Mwanza"] },
    { name: "South Africa", code: "ZA", towns: ["Johannesburg", "Cape Town", "Durban"] },
  ];
  for (const { name, code, towns } of destinations) {
    await expect(page.getByRole("link", { name, exact: true })).toHaveAttribute("href", `/discover?country=${code}`);
    for (const town of towns) {
      const city = cities.find((item) => item.country === code && item.name === town);
      expect(city).toBeDefined();
      await expect(page.getByRole("link", { name: town, exact: true })).toHaveAttribute("href", `/discover?country=${code}&city=${city!.id}`);
    }
  }
  await page.getByRole("link", { name: "Jinja", exact: true }).click();
  await expect(page.getByRole("button", { name: "Country Uganda" })).toBeVisible();
  await expect(page.getByRole("button", { name: "City or town Jinja" })).toBeVisible();
});

test("selected published-catalog identifiers preserve the checkout total through account access", async ({ page }) => {
  test.skip(process.env.PLAYWRIGHT_PRICING_PREVIEW !== "1", "Requires the seeded local pricing preview");
  await page.goto("/pricing");
  await page.getByRole("button", { name: "15 days" }).click();
  await page.getByRole("link", { name: "Select VIP", exact: true }).click();
  const checkout = "/checkout?plan=vip&country=KE&days=15";
  const quote = page.getByRole("region", { name: "Selected membership" });
  await expect(page).toHaveURL(new RegExp(checkout.replace("?", "\\?") + "$"));
  await expect(quote.getByText("KES 1,950")).toBeVisible();
  await page.getByRole("link", { name: "Create an account" }).click();
  await expect(quote.getByText("KES 1,950")).toBeVisible();
  const email = `test-${randomUUID()}@example.test`;
  const password = "morning-trail-amethyst-2321";
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(/You’re signed in/)).toBeVisible();
  await expect(quote.getByText("KES 1,950")).toBeVisible();
  await page.getByRole("link", { name: "Open profile workspace" }).click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in to manage your profile" })).toBeVisible();
  await page.goto(checkout + "&amount=1");
  await page.getByRole("link", { name: "Sign in", exact: true }).click();
  await expect(quote.getByText("KES 1,950")).toBeVisible();
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText(/You’re signed in/)).toBeVisible();
  await expect(quote.getByText("KES 1,950")).toBeVisible();
  await page.goto("/checkout?plan=prime-vip&country=KE&days=7");
  await expect(page.getByRole("heading", { name: "Choose an available plan" })).toBeVisible();
});

test("route audit checks shared centered titles and responsive widths", async ({ page }) => {
  test.setTimeout(120_000);
  const routes = [
    "/pricing", "/discover", "/discover?tier=vip", "/discover?tier=vvip",
    "/discover/00000000-0000-4000-8000-000000000001", "/agencies", "/videos",
    "/blog", "/contact", "/locations", "/guides", "/install", "/safety", "/privacy",
    "/terms", "/disclaimer", "/checkout", "/dashboard", "/auth/login",
    "/auth/register", "/auth/forgot-password", "/auth/reset-password", "/auth/verify",
  ];
  const widths = [320, 1440];
  const expected = new Map<number, { size: string; family: string }>();
  for (const width of widths) {
    await page.setViewportSize({ width, height: 820 });
    await page.goto("/");
    expected.set(width, await page.locator("main h1").evaluate((heading) => {
      const style = getComputedStyle(heading);
      return { size: style.fontSize, family: style.fontFamily };
    }));
  }
  for (const route of routes) {
    await page.goto(route);
    const title = page.locator("main h1");
    await expect(title, route).toHaveCount(1);
    for (const width of widths) {
      await page.setViewportSize({ width, height: 820 });
      await expect(title, route).toHaveCSS("font-size", expected.get(width)!.size);
      await expect(title, route).toHaveCSS("font-family", expected.get(width)!.family);
      await expect(title, route).toHaveCSS("text-align", "center");
      expect(await page.evaluate(() => document.documentElement.scrollWidth), route).toBeLessThanOrEqual(width);
    }
  }
});
