import { randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";

async function openEmail(page: Page) {
  const email = page.getByLabel("Email address");
  const switcher = page.getByRole("button", { name: "Use email instead" });
  await expect(email.or(switcher)).toBeVisible();
  if (await switcher.isVisible()) await switcher.click();
  await expect(email).toBeVisible();
}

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
  const toggleSize = await toggle.boundingBox();
  expect(toggleSize?.width).toBeGreaterThanOrEqual(44);
  expect(toggleSize?.height).toBeGreaterThanOrEqual(44);
  const filterSize = await page.getByRole("button", { name: "More filters" }).boundingBox();
  expect(filterSize?.height).toBeGreaterThanOrEqual(44);
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect((await page.getByRole("banner").boundingBox())?.height).toBeLessThanOrEqual(70);
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await expect(top.getByRole("link")).toHaveText(["Locations", "Pricing", "Contact Us", "Install app"]);
  await expect(top.locator("summary:visible")).toHaveCount(2);
  await expect(top.locator(".nav-links")).toBeInViewport({ ratio: 1 });
  await menu.click();
  await expect(top.getByRole("link", { name: "Videos" })).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await page.keyboard.press("Escape");
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(toggle).toBeFocused();
  await toggle.click();
  await menu.click();
  await top.getByRole("link", { name: "All escorts" }).click();
  const browse = page.getByRole("heading", { level: 1, name: "Browse escorts", exact: true });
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
  const tabs = page.getByRole("navigation", { name: "Main tabs" });
  await tabs.getByRole("link", { name: "Videos" }).click();
  await expect(page.getByRole("heading", { name: "Escort videos" })).toBeVisible();

  await page.setViewportSize({ width: 736, height: 760 });
  await expect(top).toBeVisible();
  await page.getByRole("banner").locator(".brand").click();
  await expect(page.getByRole("button", { name: "City or neighbourhood" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(736);
  await page.setViewportSize({ width: 1131, height: 760 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1131);

  const account = page.getByRole("banner").getByRole("link", { name: "List profile" });
  const accountColor = await account.evaluate((element) => getComputedStyle(element).backgroundColor);
  await account.hover();
  await expect.poll(() => account.evaluate((element) => getComputedStyle(element).backgroundColor)).not.toBe(accountColor);
  await expect(account).toHaveCSS("transform", "matrix(1, 0, 0, 1, 0, -2)");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(account).toHaveCSS("transform", "none");
});

test("desktop listing and login open one centered form without a map", async ({ page }) => {
  const locations: string[] = [];
  page.on("request", request => {
    if (request.url().includes("/api/v1/location-catalog/")) locations.push(request.url());
  });
  await page.goto("/");
  const header = page.getByRole("banner");
  await expect(header.getByRole("link", { name: "List profile" })).toHaveAttribute("href", "/onboarding");
  await expect(page.locator(".home-intro a[href='/onboarding']")).toHaveCount(0);
  await header.getByRole("link", { name: "Sign in" }).click();
  const tabs = page.getByRole("navigation", { name: "Account access" });
  for (const path of ["/auth/login", "/auth/register", "/onboarding"]) {
    if (path === "/auth/register") await tabs.getByRole("link", { name: "Create an account" }).click();
    if (path === "/onboarding") {
      await header.locator(".brand").click();
      await header.getByRole("link", { name: "List profile" }).click();
    }
    await expect(page).toHaveURL(new RegExp(path + "$"));
    await expect(tabs).toBeVisible();
    await expect(page.locator(".account-map")).toHaveCount(0);
    await expect(page.locator(".account-entry")).toHaveCSS("border-radius", "0px");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(path === "/auth/login" ? "Sign in" : "Create your account");
    await openEmail(page);
    for (const width of [840, 1366]) {
      await page.setViewportSize({ width, height: 810 });
      const form = await tabs.boundingBox();
      expect(Math.abs(form!.x + form!.width / 2 - width / 2)).toBeLessThan(1);
    }
  }
  expect(locations).toEqual([]);
});

test("desktop header follows member and guest sessions without disclosing email", async ({ page }) => {
  let initials = "DS";
  await page.route("**/api/v1/auth/session/", route => route.fulfill({ json: {
    account: initials ? { initials, email: "private@example.invalid" } : null,
  }}));
  await page.goto("/");
  const header = page.getByRole("banner");
  const dashboard = header.getByRole("link", { name: "Dashboard" });
  const listing = header.getByRole("link", { name: "List profile" });
  await expect(dashboard).toHaveAttribute("href", "/dashboard");
  await expect(dashboard).toContainText("DS");
  await expect(header).not.toContainText("private@example.invalid");
  await expect(listing).toHaveCount(0);
  initials = "BS";
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await expect(dashboard).toContainText("BS");
  initials = "";
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await expect(dashboard).toHaveCount(0);
  await expect(listing).toBeVisible();
  for (const width of [840, 960, 961, 1024, 1120, 1440]) {
    await page.setViewportSize({ width, height: 820 });
    await expect(listing).toBeVisible();
    expect(await header.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    const nav = await header.getByRole("navigation").boundingBox();
    const theme = await header.getByRole("switch").boundingBox();
    expect(nav!.x + nav!.width).toBeLessThanOrEqual(theme!.x);
  }
});

test("signup initializes Google's button after confirming age and terms", async ({ page }) => {
  await page.route("**/api/v1/auth/session/", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...await response.json(), google_available: true } });
  });
  await page.route("https://accounts.google.com/gsi/client", (route) => route.fulfill({
    contentType: "application/javascript",
    body: `
      let config;
      window.google = { accounts: { id: {
        initialize(options) { config = options; },
        renderButton(element, options) {
          const button = document.createElement("button");
          button.textContent = options.text === "signup_with" ? "Sign up with Google" : "Sign in with Google";
          button.addEventListener("click", () => config.callback({ credential: "fixture-" + config.nonce }));
          element.append(button);
        }
      } } };
    `,
  }));
  await page.route("**/api/v1/auth/google/prepare/", async (route) => {
    expect(route.request().headers()["x-csrftoken"]).toBeTruthy();
    expect(route.request().postDataJSON()).toEqual({ register: true, adult_policy: true, terms_accepted: true });
    await route.fulfill({ json: { client_id: "browser-test", nonce: "server-nonce" } });
  });
  await page.route("**/api/v1/auth/google/credential/", async (route) => {
    expect(route.request().postDataJSON()).toEqual({ credential: "fixture-server-nonce" });
    await route.fulfill({ json: { next: "/onboarding" } });
  });
  await page.goto("/auth/register");
  await expect(page.getByText("Confirm both options above to continue with Google.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Disclaimer", exact: true }).first()).toHaveAttribute("href", "/disclaimer");
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await expect(page.getByRole("button", { name: "Sign up with Google" })).toBeDisabled();
  await page.getByRole("checkbox", { name: /Terms of Use/ }).check();
  await expect(page.getByRole("button", { name: "Sign up with Google" })).toBeEnabled();
  await expect(page.getByText("Opening Google sign-in…")).toBeHidden();
  await page.getByRole("button", { name: "Sign up with Google" }).click();
  await expect(page).toHaveURL(/\/onboarding$/);
  await page.unrouteAll({ behavior: "wait" });
});

test("registration, validation, private draft persistence, deletion and sign out", async ({ page }) => {
  await page.goto("/auth/register");
  await openEmail(page);
  await expect(page.getByLabel("Email address")).toHaveAttribute("placeholder", "you@example.com");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Enter a valid email address.")).toBeVisible();
  await page.getByLabel("Email address").fill(`test-${randomUUID()}@example.test`);
  await page.getByLabel("Password", { exact: true }).fill("morning-trail-amethyst-2321");
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await page.getByRole("checkbox", { name: /Terms of Use/ }).check();
  await page.getByLabel("Public username").fill("Sky Rose");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL("/onboarding", { timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Set up your listing" })).toBeVisible();
  const next = page.getByRole("button", { name: "Continue", exact: true });
  await next.click();
  const country = page.getByRole("button", { name: /^Country/ });
  if (!(await page.getByRole("textbox", { name: "WhatsApp number" }).isVisible())) {
    await country.click();
    await page.getByRole("button", { name: "Kenya", exact: true }).click();
  }
  await page.getByRole("textbox", { name: "WhatsApp number" }).fill("+254700000000");
  await next.click();
  await expect(page.getByLabel("Display name")).toHaveValue("Sky Rose");
  await page.getByLabel("Display name").fill("Test draft");
  await page.getByRole("button", { name: "Save and exit" }).click();
  await expect(page.getByRole("heading", { name: /^Good (morning|afternoon|evening)/ })).toBeVisible({ timeout: 15_000 });
  await page.getByRole("link", { name: "Profile settings", exact: true }).click();
  await page.getByLabel("Introduction").fill("Hiking and long walks.");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Profile saved.")).toBeVisible();
  const navigation = page.getByRole("navigation", { name: "Dashboard" });
  await navigation.getByRole("link", { name: "Listings", exact: true }).click();
  const listing = page.getByRole("region", { name: "Individual listing" });
  await expect(listing.getByRole("heading", { name: "Test draft" })).toBeVisible();
  await expect(listing.getByText("Draft", { exact: true })).toBeVisible();
  await expect(listing.getByRole("link", { name: "Choose a plan" })).toHaveAttribute("href", "/onboarding");
  await navigation.getByRole("link", { name: "Settings", exact: true }).click();
  await page.reload();
  await expect(page.getByLabel("Display name")).toHaveValue("Test draft");
  await page.getByRole("tab", { name: "Manage account" }).click();
  await page.getByText("Deletion and recovery", { exact: true }).click();
  await page.getByRole("button", { name: "Delete profile", exact: true }).click();
  const deletion = page.getByRole("dialog", { name: "Delete your profile?" });
  await expect(deletion.getByText(/within 30 days/)).toBeVisible();
  await deletion.getByRole("button", { name: "Move to Trash" }).click();
  await expect(page.getByText("Your profile is in Trash.", { exact: false })).toBeVisible();
  await navigation.getByRole("link", { name: "Overview", exact: true }).click();
  await expect(listing).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Your listing is in Trash" })).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/auth\/login$/);
  await openEmail(page);
});

test("dashboard profile deletion preserves sign-in and account deletion signs out", async ({ page }) => {
  const email = "account-trash@example.test";
  let requested = false;
  let profileDeleted = false;
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({
    json: { account: { email, email_verified_at: null, profile_in_trash: profileDeleted }, csrf_token: "test" },
  }));
  const profile = { id: "trash-fixture", display_name: "Trash fixture", moderation_status: "draft", paused: true };
  await page.route("**/api/v1/profile/me/", (route) => {
    if (route.request().method() === "DELETE") {
      profileDeleted = true;
      return route.fulfill({ status: 204 });
    }
    return route.fulfill({ json: profileDeleted ? null : profile });
  });
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({ json: null }));
  await page.route("**/api/v1/auth/delete-account/", (route) => {
    expect(route.request().method()).toBe("POST");
    expect(route.request().postDataJSON()).toEqual({ email });
    requested = true;
    return route.fulfill({ status: 204 });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/dashboard?view=settings");
  await page.getByRole("tab", { name: "Manage account" }).click();
  await page.getByText("Deletion and recovery", { exact: true }).click();
  await page.getByRole("button", { name: "Delete profile" }).click();
  const profileDialog = page.getByRole("dialog", { name: "Delete your profile?" });
  await expect(profileDialog.getByText(/still sign in and access billing/)).toBeVisible();
  await profileDialog.getByRole("button", { name: "Move to Trash" }).click();
  await expect(page.getByText("Your profile is in Trash.", { exact: false })).toBeVisible();
  expect(profileDeleted).toBe(true);
  await page.getByRole("tab", { name: "Manage account" }).click();
  await page.getByText("Deletion and recovery", { exact: true }).click();
  await page.getByRole("button", { name: "Delete account" }).click();
  const dialog = page.getByRole("dialog", { name: "Delete your account?" });
  await expect(dialog.getByText(/within 30 days/)).toBeVisible();
  await dialog.getByLabel("Confirm your account email").fill("wrong@example.test");
  await expect(dialog.getByRole("button", { name: "Move to Trash" })).toBeDisabled();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  expect(requested).toBe(false);
  await page.getByRole("button", { name: "Delete account" }).click();
  await dialog.getByLabel("Confirm your account email").fill(email);
  await page.evaluate(() => localStorage.setItem("directory-access-method", "google"));
  await dialog.getByRole("button", { name: "Move to Trash" }).click();
  await expect(page).toHaveURL(/\/auth\/login$/);
  expect(requested).toBe(true);
  expect(await page.evaluate(() => localStorage.getItem("directory-access-method"))).toBeNull();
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

test("paid listing can be paused and resumed until its term ends", async ({ page }) => {
  const time = new Date("2026-12-03T12:00:00Z");
  const city = { id: randomUUID(), name: "Fixture town", country: "KE" };
  const draft = {
    id: randomUUID(), display_name: "Zoë & Co + #1", city: city.id, moderation_status: "approved",
    contact_phone: "+254700000000", share_contact: true,
    published: true, paused: false, active_membership: true, publication_ready: true,
    directory_tier: "vvip", membership_ends_at: new Date(time.getTime() + 120_000).toISOString(),
    paid_plan: { slug: "vvip", name: "VVIP", country: "KE", days: 7, amount: null, currency: "" },
  };
  await page.clock.install({ time });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({ json: {
    account: { email: "fixture@example.test", email_verified_at: "2026-12-01" }, csrf_token: "test",
  } }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({ json: { kind: "individual", country: "KE", step: 5 } }));
  await page.route("**/api/v1/location-catalog/", (route) => route.fulfill({ json: { countries: [], cities: [city], areas: [] } }));
  await page.route("**/api/v1/profile/me/", (route) => {
    if (route.request().method() === "PUT") {
      draft.paused = route.request().postDataJSON().paused;
      draft.published = !draft.paused;
    }
    return route.fulfill({ json: draft });
  });
  await page.goto("/dashboard");
  const listing = page.getByRole("region", { name: "Individual listing" });
  const timer = listing.getByRole("timer", { name: "Membership time remaining" });
  await expect(page.getByRole("timer")).toHaveCount(1);
  await expect(timer).toBeVisible();
  for (const label of ["Days", "Hours", "Minutes", "Seconds"]) {
    await expect(timer.getByText(label, { exact: true })).toBeVisible();
  }
  await expect(listing.locator(".listing-card-plan").getByText("VVIP", { exact: true })).toBeVisible();
  await expect(listing.locator(".listing-card-plan .lucide-award")).toBeVisible();
  await expect(listing.getByRole("link", { name: /^WhatsApp/ })).toHaveAttribute("href",
    "https://wa.me/254700000000?text=" + encodeURIComponent("Hi Zoë & Co + #1, I saw your profile on City Escort Finder - cityescortfinder.com"));
  await expect(listing.getByRole("link", { name: /^Call/ })).toHaveAttribute("href", "tel:+254700000000");
  await expect(listing.getByText("Time left live")).toBeVisible();
  await expect(listing.getByRole("link", { name: "Edit listing" })).toHaveAttribute("href", "/onboarding?edit=listing");
  await expect(listing.getByRole("link", { name: "Agency invitations" })).toHaveCount(0);
  await listing.getByRole("button", { name: "Pause listing" }).click();
  const pause = page.getByRole("dialog", { name: "Pause your listing?" });
  await expect(pause.getByText(/term keeps counting down/)).toBeVisible();
  for (const viewport of [{ width: 360, height: 800 }, { width: 1280, height: 900 }]) {
    await page.setViewportSize(viewport);
    const box = await pause.boundingBox();
    expect(box).not.toBeNull();
    expect(Math.abs(box!.x + box!.width / 2 - viewport.width / 2)).toBeLessThan(2);
    const alignment = viewport.width < 840
      ? box!.y + box!.height - viewport.height
      : box!.y + box!.height / 2 - viewport.height / 2;
    expect(Math.abs(alignment)).toBeLessThan(2);
  }
  await pause.getByRole("button", { name: "Cancel" }).click();
  await expect(listing.getByText("Live", { exact: true })).toBeVisible();
  await listing.getByRole("button", { name: "Pause listing" }).click();
  await pause.getByRole("button", { name: "Pause listing" }).click();
  await expect(listing.getByText("Paused", { exact: true })).toBeVisible();
  await expect(listing.getByText("Membership time left")).toBeVisible();
  await expect(listing.locator(".listing-card-countdown time")).toHaveAttribute("datetime", draft.membership_ends_at);
  await listing.getByRole("button", { name: "Resume listing" }).click();
  await page.getByRole("dialog", { name: "Resume your listing?" }).getByRole("button", { name: "Resume listing" }).click();
  await expect(listing.getByRole("link", { name: "View public listing" })).toBeVisible();
  await page.clock.fastForward(121_000);
  await expect(listing.getByText("Unpublished", { exact: true })).toBeVisible();
  await expect(listing.getByText(/Your membership expired/)).toBeVisible();
  await expect(timer).toHaveCount(0);
  await expect(listing.getByRole("link", { name: "View public listing" })).toHaveCount(0);
  await expect(listing.getByRole("button", { name: "Pause listing" })).toHaveCount(0);
  await listing.getByRole("link", { name: "Publish listing" }).click();
  await expect(page).toHaveURL(/\?view=membership$/);
  await expect(page.getByRole("heading", { name: "Your plan" })).toBeVisible();
});

test("legacy discovery URLs redirect to canonical escorts URLs", async ({ request }) => {
  for (const suffix of ["?tier=vip", "/sample-slug?from=bookmark"]) {
    const response = await request.get(`/discover${suffix}`, { maxRedirects: 0 });
    expect(response.status()).toBe(308);
    expect(response.headers().location).toBe(`/escorts${suffix}`);
  }
});

test("dashboard distinguishes a paid membership from photo review and a payment override", async ({ page }) => {
  const time = new Date("2026-12-07T12:00:00Z");
  const day = 24 * 60 * 60 * 1000;
  await page.clock.install({ time });
  const draft = {
    id: randomUUID(), display_name: "Review fixture", city: randomUUID(), moderation_status: "approved",
    published: false, paused: false, active_membership: false, publication_ready: false,
    main_photo_status: "pending", photos_pending_review: true, publication_payment_override: false,
    membership_ends_at: null as string | null,
    publication_override_ends_at: null as string | null,
    publication_blockers: ["market"],
  };
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({
    json: { account: { email: "fixture@example.test", email_verified_at: "2026-12-01" }, csrf_token: "test" },
  }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({ json: { kind: "individual", step: 5 } }));
  await page.route("**/api/v1/location-catalog/", (route) => route.fulfill({ json: { countries: [], cities: [], areas: [] } }));
  await page.route("**/api/v1/profile/me/", (route) => route.fulfill({ json: draft }));
  await page.goto("/dashboard");
  const listing = page.getByRole("region", { name: "Individual listing" });
  await expect(listing.getByText("Awaiting market opening", { exact: true })).toBeVisible();
  draft.publication_blockers = [];
  await page.clock.fastForward(15_000);
  await expect(listing.getByText("Awaiting payment", { exact: true })).toBeVisible();
  Object.assign(draft, {
    active_membership: true, membership_ends_at: new Date(time.getTime() + 60_000 * 60).toISOString(),
    paid_plan: { slug: "test-vvip", name: "VVIP", country: "KE", days: 7, amount: "1450.00", currency: "KES" },
  });
  await page.clock.fastForward(15_000);
  await expect(listing.getByText("Awaiting photo review", { exact: true })).toBeVisible();
  await expect(listing.getByText("Membership is active. Your main photo is awaiting review.")).toBeVisible();
  await expect(listing.getByText("VVIP", { exact: true })).toBeVisible();
  await expect(listing.getByText("KES 1,450", { exact: true })).toBeVisible();
  await expect(listing.getByRole("link", { name: "View public listing" })).toHaveCount(0);

  Object.assign(draft, {
    main_photo_status: "approved", photos_pending_review: false, published: true, publication_ready: true,
  });
  await page.clock.fastForward(15_000);
  await expect(listing.getByText("Live", { exact: true })).toBeVisible();
  await expect(listing.getByRole("link", { name: "View public listing" })).toBeVisible();

  Object.assign(draft, {
    active_membership: false, membership_ends_at: null, publication_payment_override: true,
    publication_override_ends_at: new Date(time.getTime() + 4 * day).toISOString(),
  });
  await page.clock.fastForward(15_000);
  await expect(page.getByRole("link", { name: "Membership Owner authorized" })).toBeVisible();
  await expect(page.getByRole("complementary").getByText("Owner authorized", { exact: true })).toBeVisible();
  await expect(listing.getByRole("link", { name: "View public listing" })).toBeVisible();
  await expect(listing.getByRole("timer")).toBeVisible();
  await expect(listing.getByRole("timer")).toHaveAttribute("data-tone", "amber");
  await expect(listing.getByRole("link", { name: /Pay now|Renew membership/ })).toHaveCount(0);
  await page.clock.fastForward(day);
  await expect(listing.getByRole("link", { name: "Renew membership" })).toBeVisible();
  await expect(listing.getByRole("timer")).toHaveAttribute("data-tone", "red");
  const renewalEnd = new Date(time.getTime() + 11 * day).toISOString();
  Object.assign(draft, {
    active_membership: true, membership_ends_at: renewalEnd,
    publication_payment_override: false, publication_override_ends_at: null,
  });
  await page.clock.fastForward(15_000);
  await expect(listing.locator("time")).toHaveAttribute("datetime", renewalEnd);
  await expect(listing.getByRole("timer")).toHaveAttribute("data-tone", "green");
  await expect(listing.getByRole("link", { name: "Renew membership" })).toHaveCount(0);
  await page.clock.fastForward(10 * day);
  await expect(listing.getByText("Unpublished", { exact: true })).toBeVisible();
  await expect(listing.getByRole("timer")).toHaveCount(0);
  await expect(listing.getByRole("link", { name: "Publish listing" })).toBeVisible();
});

test("dashboard billing shows receipts and saves checkout preferences", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  let preferences = { billing_name: "", receipt_email: "" };
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({ json: {
    account: { email: "fixture@example.test", email_verified_at: "2026-12-01" }, csrf_token: "test",
  } }));
  await page.route("**/api/v1/profile/me/", (route) => route.fulfill({ json: null }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({ json: null }));
  await page.route("**/api/v1/location-catalog/", (route) => route.fulfill({ json: { countries: [], cities: [], areas: [] } }));
  await page.route("**/api/v1/billing/me/preferences/", (route) => {
    if (route.request().method() === "PUT") preferences = route.request().postDataJSON();
    return route.fulfill({ json: preferences });
  });
  await page.route("**/api/v1/billing/me/receipts/17/png/", (route) => route.fulfill({
    contentType: "image/png", body: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=", "base64"),
  }));
  await page.route("**/api/v1/billing/me/receipts/?page=1", (route) => route.fulfill({ json: {
    next: null, previous: null, results: [{
      id: 17, payment_method: "M-Pesa Till", reference: "TEST-TILL-17", plan: "VIP", country: "Kenya", currency: "KES",
      amount: "1050.00", paid_at: "2026-12-07T09:00:00Z", term_days: 7, refunded_at: null,
    }],
  } }));
  await page.goto("/dashboard");
  await page.getByRole("link", { name: "Billing", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Billing", exact: true })).toBeVisible();
  const receipts = page.getByRole("region", { name: "Receipts" });
  await receipts.getByText("VIP", { exact: true }).click();
  await expect(receipts.getByText("TEST-TILL-17")).toBeVisible();
  await expect(receipts.getByRole("img", { name: /paid by M-Pesa Till/ })).toBeVisible();
  await expect(receipts.getByText(/not an eTIMS tax invoice.*only the receipt ID/)).toBeVisible();
  await expect(receipts.getByRole("link", { name: "Download PNG" })).toHaveAttribute("href", "/api/v1/billing/me/receipts/17/png/");
  await page.getByLabel("Billing name").fill("Receipt fixture");
  await page.getByLabel("Receipt email").fill("receipt@example.test");
  await page.getByRole("button", { name: "Save preferences" }).click();
  await expect(page.getByText("Checkout preferences saved.")).toBeVisible();
  await page.getByRole("link", { name: "Membership options" }).click();
  await expect(page.getByRole("heading", { name: "Your plan" })).toBeVisible();
  await page.getByRole("link", { name: "View billing and receipts" }).click();
  await expect(page.getByLabel("Receipt email")).toHaveValue("receipt@example.test");
  await page.goBack();
  await expect(page.getByRole("heading", { name: "Your plan" })).toBeVisible();
  await page.goForward();
  await expect(page.getByLabel("Receipt email")).toHaveValue("receipt@example.test");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
});

test("dashboard notifications can be marked as read and opened in the inbox", async ({ page, context, baseURL }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await context.addCookies([{ name: "sessionid", value: "fixture-session", url: baseURL! }]);
  let read = false;
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({ json: {
    account: { email: "fixture@example.test", email_verified_at: "2026-12-01" }, csrf_token: "test",
  } }));
  await page.route("**/api/v1/profile/me/", (route) => route.fulfill({ json: null }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({ json: null }));
  await page.route("**/api/v1/location-catalog/", (route) => route.fulfill({ json: { countries: [], cities: [], areas: [] } }));
  await page.route("**/api/v1/notifications/?*", (route) => route.fulfill({ json: {
    unread: read ? 0 : 1, has_more: false, results: [{
      id: 3, kind: "renewal", title: "Your listing term is ending soon",
      message: "You can renew from Your listing.", link: "/dashboard?view=listings",
      link_label: "View renewal options", created_at: "2026-12-07T09:00:00Z", read,
    }],
  } }));
  await page.route("**/api/v1/notifications/renewal/3/read/", (route) => {
    read = true;
    return route.fulfill({ status: 204 });
  });
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Notifications, 1 unread" }).click();
  const preview = page.getByRole("region", { name: "Latest notifications" });
  await expect(preview.getByText("Your listing term is ending soon")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await preview.getByRole("button", { name: "Mark as read" }).click();
  await expect(page.getByRole("button", { name: "Notifications", exact: true })).toBeVisible();
  await preview.getByRole("link", { name: "View all notifications" }).click();
  await expect(page.getByRole("heading", { name: "Notifications", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mark as read" })).toHaveCount(0);
  await page.getByRole("link", { name: "View renewal options" }).click();
  await expect(page.getByRole("heading", { name: "Your listing" })).toBeVisible();
});

test("console-only sign-in opens the owner console from the dashboard", async ({ page }) => {
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({ json: {
    account: null, csrf_token: "fixture",
  } }));
  await page.route("**/admin/session/", (route) => route.fulfill({ json: { signed_in: true } }));
  await page.route("**/admin/", (route) => route.fulfill({
    contentType: "text/html", body: "<h1>Owner console</h1>",
  }));
  await page.goto("/dashboard?view=settings");
  await expect(page).toHaveURL(/\/admin\/$/);
  await expect(page.getByRole("heading", { name: "Owner console" })).toBeVisible();
});

test("dashboard starts signed-in reads together and offers a retry", async ({ page, context, baseURL }) => {
  await context.addCookies([{ name: "sessionid", value: "fixture-session", url: baseURL! }]);
  let releaseSession: () => void = () => {};
  const sessionReady = new Promise<void>((resolve) => { releaseSession = resolve; });
  let draftRequests = 0;
  await page.route("**/api/v1/auth/session/", async (route) => {
    await sessionReady;
    await route.fulfill({ json: { account: { email: "fixture@example.test" }, csrf_token: "test" } });
  });
  await page.route("**/api/v1/profile/me/", (route) => {
    draftRequests += 1;
    return draftRequests === 1 ? route.abort() : route.fulfill({ json: null });
  });
  await page.route("**/api/v1/location-catalog/", (route) => route.fulfill({ json: { countries: [], cities: [], areas: [] } }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({ json: null }));
  await page.goto("/dashboard");
  try {
    await expect.poll(() => draftRequests).toBe(1);
  } finally {
    releaseSession();
  }
  await expect(page.getByRole("alert").filter({ hasText: "Your account couldn’t load" })).toBeVisible();
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("Create your first listing")).toBeVisible();
});

test("dashboard refreshes its private workspace when the signed-in account changes", async ({ page }) => {
  await page.clock.install();
  let email = "first@example.test";
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({
    json: { account: { email }, csrf_token: "test" },
  }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({ json: null }));
  await page.route("**/api/v1/location-catalog/", (route) => route.fulfill({ json: { countries: [], cities: [], areas: [] } }));
  await page.route("**/api/v1/profile/me/", (route) => route.fulfill({
    json: email.startsWith("first") ? { id: randomUUID(), display_name: "First account draft", moderation_status: "draft" } : null,
  }));
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "First account draft" })).toBeVisible();
  email = "second@example.test";
  await page.clock.fastForward(15_000);
  await expect(page.getByRole("heading", { name: "Create your first listing" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "First account draft" })).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Verification" }).getByText(email)).toBeVisible();
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await page.getByRole("tab", { name: "Manage account" }).click();
  await expect(page.getByRole("tabpanel", { name: "Manage account" }).getByText(email)).toBeVisible();
});

test("profile workspace submits the saved revision for review", async ({ page }) => {
  const city = { id: "00000000-0000-4000-8000-000000000102", name: "Fixture town", country: "KE" };
  const draft = {
    id: "00000000-0000-4000-8000-000000000101", display_name: "Review fixture", introduction: "Original text.",
    city: city.id, area: null, gender: "", show_age: false, publication_consent: false, paused: true,
    age_verified_at: null, identity_verified_at: null, moderation_status: "draft", published: false,
    active_membership: false, photo_uploads_enabled: false, video_uploads_enabled: false,
  };
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({
    json: { account: { email: "fixture@example.test", email_verified_at: "2026-11-29T09:00:00Z" }, csrf_token: "test" },
  }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({ json: { kind: "individual", step: 5 } }));
  await page.route("**/api/v1/location-catalog/", (route) => route.fulfill({ json: { countries: [], cities: [city], areas: [] } }));
  await page.route("**/api/v1/profile/me/", (route) => {
    if (route.request().method() === "PUT") draft.introduction = route.request().postDataJSON().introduction;
    return route.fulfill({ json: draft });
  });
  await page.route("**/api/v1/profile/me/submit/", (route) => {
    expect(route.request().method()).toBe("POST");
    expect(draft.introduction).toBe("Edited text.");
    return route.fulfill({ json: { ...draft, moderation_status: "pending" } });
  });
  await page.goto("/dashboard");
  const submit = page.getByRole("button", { name: "Submit for review" });
  await expect(submit).toBeEnabled();
  await page.getByRole("link", { name: "Profile settings", exact: true }).click();
  await page.getByLabel("Introduction").fill("Edited text.");
  await page.getByRole("tab", { name: "Profile", exact: true }).press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Manage account" })).toBeFocused();
  await page.getByRole("tab", { name: "Manage account" }).press("ArrowLeft");
  await expect(page.getByLabel("Introduction")).toHaveValue("Edited text.");
  await page.getByRole("button", { name: "Save profile" }).click();
  await page.getByRole("navigation", { name: "Dashboard" }).getByRole("link", { name: "Overview" }).click();
  await expect(submit).toBeEnabled();
  await submit.click();
  await expect(page.getByText("Profile submitted for review.")).toBeVisible();
  await expect(submit).toHaveCount(0);
});

test("production web serves an offline shell without caching profile or account responses", async ({ page, context }) => {
  test.skip(process.env.PLAYWRIGHT_VERIFY_OFFLINE !== "1", "Requires the production web image.");
  await page.goto("/");
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null);
  await page.goto("/escorts");
  await page.goto("/auth/register");
  await openEmail(page);
  await page.goto("/onboarding");
  await expect(page.getByRole("heading", { name: "Create your account" })).toBeVisible();
  await page.goto("/dashboard");
  // Let the guest redirect finish before changing the network state.
  await expect(page).toHaveURL("/auth/login");
  await openEmail(page);
  const cachedPaths = await page.evaluate(async () => {
    const cachesList = await Promise.all((await caches.keys()).map((key) => caches.open(key)));
    const requests = (await Promise.all(cachesList.map((cache) => cache.keys()))).flat();
    return requests.map((request) => new URL(request.url).pathname);
  });
  expect(cachedPaths).toEqual(["/offline.html"]);
  await context.setOffline(true);
  await page.waitForFunction(() => !navigator.onLine);
  for (const path of ["/auth/verify", "/auth/reset-password", "/onboarding"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: "You’re offline" })).toBeVisible();
    await expect(page.locator("form")).toHaveCount(0);
  }
  await page.goto("/locations");
  await expect(page.getByRole("heading", { name: "You’re offline" })).toBeVisible();
  await expect(page.getByText("Reconnect, then try again to return to your page.")).toBeVisible();
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "You’re offline" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Try again" })).toBeVisible();
  await context.setOffline(false);
  await page.getByRole("link", { name: "Try again" }).click();
  await expect(page).toHaveURL("/auth/login");
  await expect(page.getByRole("heading", { name: "Sign in", exact: true })).toBeVisible();
});


test("searchable location fields reveal progressively and reset dependent selections", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 820 });
  await page.goto("/");
  await page.getByRole("button", { name: "More filters" }).click();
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
  await filter.getByRole("spinbutton", { name: "Minimum age" }).fill("30");
  await filter.getByRole("spinbutton", { name: "Maximum age" }).fill("25");
  await filter.getByRole("button", { name: "Apply filters" }).click();
  await expect(filter.getByRole("alert")).toHaveText("Maximum age must be at least the minimum age.");
  await filter.getByRole("spinbutton", { name: "Maximum age" }).fill("40");
  await filter.getByRole("button", { name: "Apply filters" }).click();
  await expect(page).toHaveURL(/\/\?country=KE&city=[^&]+&area=/);
  await expect(page.getByRole("heading", { name: "Search results" })).toBeVisible();
  await page.getByRole("button", { name: "More filters" }).click();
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


test("mobile menu links to pricing and legal pages, desktop retains footer links", async ({ page }) => {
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
    await nav.getByRole("button", { name: "Menu", exact: true }).click();
    await nav.getByText("Safety & more", { exact: true }).click();
    await nav.getByRole("link", { name: label, exact: true }).click();
    await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
  }
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(legal.getByRole("link")).toHaveCount(4);
});

test("browse stays concise and the header links reach the renamed Agencies page and blog", async ({ page, request }) => {
  await page.goto("/escorts?tier=vvip");
  await expect(page.getByRole("heading", { name: "VVIP escorts" })).toBeVisible();
  await expect(page.getByText("Browse verified escorts by city, neighbourhood, or local area.")).toBeVisible();
  await expect(page.getByText("Escort directory", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Kiembeni", exact: true })).toHaveCount(0);

  const nav = page.getByRole("navigation", { name: "Main navigation" });
  await expect(nav.locator(".nav-links > a svg:visible")).toHaveCount(0);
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
  const durations = page.getByRole("group", { name: "Plan duration" });
  const individual = page.getByRole("region", { name: "Individual plans" });
  const agency = page.getByRole("region", { name: "Agency plans" });
  await expect(individual.getByRole("article")).toHaveCount(3);
  await expect(durations.getByRole("button", { name: "7 days" })).toHaveAttribute("aria-pressed", "true");
  await expect(individual.getByText("KES 500", { exact: true })).toBeVisible();
  await expect(individual.getByText(/standard directory profile/)).toBeVisible();
  await durations.getByRole("button", { name: "30 days" }).click();
  await expect(individual.getByText("KES 1,500", { exact: true })).toBeVisible();
  await expect(agency.getByText("KES 9,500", { exact: true })).toBeVisible();
  await expect(agency.getByText("One business listing in the Agencies directory")).toBeVisible();
  expect((await individual.boundingBox())!.y).toBeLessThan((await agency.boundingBox())!.y);
  const regular = individual.getByRole("article").filter({ has: page.getByRole("heading", { name: "Regular", exact: true }) });
  await expect(regular.getByText("Pause visibility at any time")).toBeVisible();
  await expect(regular.getByRole("link", { name: "Select Regular" })).toHaveAttribute("href", "/checkout?plan=regular&country=KE&days=30");
  await expect(regular).toHaveClass("onboarding-plan-card");
  await expect(agency.getByRole("article")).toHaveClass("pricing-agency");
  await expect(agency.getByRole("link", { name: "Select Agency Diamond" })).toHaveCSS("border-top-left-radius", "0px");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  const vip = individual.getByRole("article").filter({ has: page.getByRole("heading", { name: "VIP", exact: true }) });
  await expect(vip.getByText("Most popular", { exact: true })).toBeVisible();
  await vip.getByText("See more", { exact: true }).click();
  await expect(vip.getByText("3 free listing days per paid term.", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "UGX (Uganda)" }).click();
  await expect(individual.getByText("UGX 49,500", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "TSh (Tanzania)" }).click();
  await expect(individual.getByText("TZS 31,000", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Rand (South Africa)" }).click();
  await expect(individual.getByText("ZAR 170", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "KSh (Kenya)" }).click();
  await expect(individual.getByText("KES 1,500", { exact: true })).toBeVisible();
  await page.getByText("How do I pay for a plan?", { exact: true }).click();
  await expect(page.getByText(/If M-Pesa is offered, use the destination shown at checkout and submit your transaction code. Your receipt appears in Billing after verification/)).toBeVisible();
  await page.getByText("Can I edit or pause my ad?", { exact: true }).click();
  await expect(page.getByText(/Changes to reviewed profile details must be approved again/)).toBeVisible();
  const pricingSurface = page.locator(".advertising");
  const initialColor = await pricingSurface.evaluate((element) => getComputedStyle(element).backgroundColor);
  await page.getByRole("switch", { name: "Light theme" }).click();
  await expect(pricingSurface).not.toHaveCSS("background-color", initialColor);
  expect((await request.get("/internal/pricing-preview/")).status()).toBe(404);
  expect(await (await request.get("/api/v1/pricing/")).json()).toEqual([]);
});


test("desktop keeps sidebar while mobile starts with location search", async ({ page }) => {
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
    "Any gender", "Female", "Male", "Couple", "Gay", "Transsexual (Shemale)",
  ]);

  await page.setViewportSize({ width: 890, height: 850 });
  const narrowDesktopHero = await hero.boundingBox();
  const narrowDesktopSidebar = await sidebar.boundingBox();
  expect(narrowDesktopSidebar!.x + narrowDesktopSidebar!.width).toBeLessThan(narrowDesktopHero!.x);

  await page.setViewportSize({ width: 390, height: 850 });
  const mobileHeader = await page.getByRole("banner").boundingBox();
  const mobileSidebar = await sidebar.boundingBox();
  expect(mobileSidebar!.y).toBeLessThan(mobileHeader!.height + 24);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);

  await page.setViewportSize({ width: 320, height: 850 });
  await expect(page.getByRole("navigation", {name:"Listing tier"})).toHaveCount(0);
  await expect(page.locator(".city-photos img")).toHaveCount(3);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});


test("homepage desktop filters preserve the home route and support clearing", async ({page}) => {
  await page.goto("/");
  const form = page.locator(".home-filters .full-filter");
  await form.getByRole("button", {name: "More filters"}).click();
  await form.getByLabel("Profile name").fill("NoMatch39401");
  await form.getByRole("button", {name: "Search profiles"}).click();
  await expect(page).toHaveURL(/\/\?[^#]*q=NoMatch39401.*#featured-listings$/);
  expect(new URL(page.url()).pathname).toBe("/");
  await expect(page.getByRole("heading", {name: "No matching profiles"})).toBeVisible();
  await expect(page.getByRole("link", { name: "Shuffle" })).toHaveCount(0);
  await expect(form.getByLabel("Profile name")).toHaveValue("NoMatch39401");
  await page.getByRole("region", {name: "Escort listings"}).getByRole("link", {name: "Clear filters"}).click();
  await expect(form.getByLabel("Profile name")).toHaveValue("");
});

test("homepage country and city links select real directory filters", async ({ page, request }) => {
  await page.goto("/");
  const listings = page.getByRole("region", { name: "Escort listings" });
  await expect(listings.locator(".home-listing-count")).toHaveCount(0);
  await expect(listings.getByText("Individual listings", {exact:true})).toHaveCount(0);
  await expect(listings.getByRole("link", {name:"All agencies"})).toHaveCount(0);
  await expect(listings.getByRole("navigation", { name: "Listing tier" })).toHaveCount(0);
  const cards = listings.locator(".public-directory-card");
  const shuffle = listings.getByRole("link", { name: "Shuffle" });
  // CI seeds locations and plans only. A populated directory can also exercise reordering.
  await expect(listings.locator(".public-directory-card, .home-empty").first()).toBeVisible();
  if (await shuffle.count()) {
    await shuffle.click();
    await expect(page).toHaveURL(/\/\?[^#]*shuffle=\d+#featured-listings$/);
  } else {
    expect(await cards.evaluateAll(nodes => new Set(nodes.map(node => node.getAttribute("data-tier"))).size === nodes.length)).toBe(true);
    if (!await cards.count()) await expect(listings.getByRole("heading", { name: "No individual listings yet." })).toBeVisible();
  }
  await expect(page.locator(".home-destinations a")).toHaveCount(12);
  await expect(page.getByRole("navigation", { name: "Popular cities" })).toBeVisible();
  await expect(page).toHaveTitle(/^CityEscortFinder/);
  const response = await request.get("/api/v1/location-catalog/");
  expect(response.ok()).toBeTruthy();
  const { cities } = await response.json() as { cities: { name: string; country: string; id: string }[] };
  const destinations = [
    { name: "Kenya", code: "KE", towns: ["Nairobi", "Mombasa"] },
    { name: "Uganda", code: "UG", towns: ["Kampala", "Entebbe"] },
    { name: "Tanzania", code: "TZ", towns: ["Dar es Salaam", "Arusha"] },
    { name: "South Africa", code: "ZA", towns: ["Johannesburg", "Cape Town"] },
  ];
  for (const { name, code, towns } of destinations) {
    await expect(page.getByRole("link", { name, exact: true })).toHaveAttribute("href", `/?country=${code}#featured-listings`);
    for (const town of towns) {
      const city = cities.find((item) => item.country === code && item.name === town);
      expect(city).toBeDefined();
      await expect(page.getByRole("link", { name: town, exact: true })).toHaveAttribute("href", `/?country=${code}&city=${city!.id}#featured-listings`);
    }
  }
  await page.getByRole("link", { name: "Entebbe", exact: true }).click();
  await expect(page.getByRole("button", { name: "Country Uganda" })).toBeVisible();
  await expect(page.getByRole("button", { name: "City or town Entebbe" })).toBeVisible();
});

test("the homepage, search metadata and install manifest share the brand description", async ({ page, request }) => {
  await page.goto("/");
  const copy = await page.locator(".home-description").innerText();
  expect(copy).toContain("City Escort Finder helps you find escorts and agencies near you");
  expect(copy).toContain("WhatsApp");
  expect((await (await request.get("/manifest.webmanifest")).json()).description).toBe(copy);
  for (const path of ["/", "/contact", "/escorts"]) {
    if (path !== "/") await page.goto(path);
    await expect(page.locator('meta[name="description"]')).toHaveAttribute("content", copy);
    await expect(page.locator('meta[property="og:description"]')).toHaveAttribute("content", copy);
  }
});

test("selected published-catalog identifiers preserve the checkout total through account access", async ({ page }) => {
  test.setTimeout(60_000);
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
  const googleSubmissions: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/v1/auth/google/credential/") googleSubmissions.push(request.url());
  });
  await openEmail(page);
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await page.getByRole("checkbox", { name: /Terms of Use/ }).check();
  await page.getByLabel("Public username").fill("Sky Rose");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/onboarding\?plan=vip&country=KE&days=15$/, { timeout: 15_000 });
  expect(googleSubmissions).toHaveLength(0);
  await page.setViewportSize({ width: 360, height: 800 });
  const next = page.getByRole("button", { name: "Continue", exact: true });
  await next.click();
  const phone = page.getByRole("textbox", { name: "WhatsApp number" });
  await expect(phone).toBeVisible();
  await page.getByRole("button", { name: /^Country / }).click();
  await expect(page.getByRole("list", { name: "Country choices" }).getByRole("button", { name: "Kenya", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Kenya", exact: true }).click();
  await next.click();
  await expect(page.locator(".onboarding-phone-prefix")).toHaveText("+254");
  await expect(page.getByText(/Enter a complete WhatsApp number for this country/)).toBeVisible();
  await phone.fill("0700 000 000");
  await next.click();
  const displayName = page.getByRole("textbox", { name: "Display name" });
  await expect(displayName).toBeVisible();
  expect(await displayName.evaluate((input) => getComputedStyle(input, "::placeholder").color)).not.toBe(await displayName.evaluate((input) => getComputedStyle(input).color));
  await expect(phone).toHaveCount(0);
  await displayName.fill("Directory test draft");
  await page.getByRole("spinbutton", { name: "Age", exact: true }).fill("29");
  await page.locator("#listing-onboarding").getByRole("button", { name: /^Gender / }).click();
  await expect(page.getByRole("list", { name: "Gender choices" }).getByRole("button")).toHaveText(["Female", "Male", "Couple", "Gay", "Transsexual (Shemale)"]);
  await page.getByRole("button", { name: "Female", exact: true }).click();
  await page.getByRole("button", { name: /^Sexual orientation / }).click();
  await page.getByRole("button", { name: "Prefer not to say", exact: true }).click();
  await next.click();
  await expect(page.locator("#listing-onboarding").getByRole("button", { name: /^County|^Country / })).toHaveCount(0);
  await page.getByRole("button", { name: /^City or town / }).click();
  await page.getByRole("button", { name: "Nairobi", exact: true }).click();
  await next.click();
  await expect(page.getByLabel("Introduction (optional)")).toHaveAttribute("placeholder", /automatic introduction/);
  await expect(page.getByText(/Leave it blank and we’ll write a description/)).toBeVisible();
  await expect(page.locator("#listing-onboarding textarea")).toHaveCount(1);
  await expect(page.getByRole("heading", { name: /languages|interests|availability/i })).toHaveCount(0);
  await page.getByRole("searchbox", { name: "Find services" }).fill("Dinner");
  await page.getByRole("checkbox", { name: "Dinner date", exact: true }).check();
  await expect(page.getByRole("checkbox", { name: /^Incall/ })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: /^Outcall/ })).toBeChecked();
  await page.getByRole("checkbox", { name: /^Outcall/ }).uncheck();
  await expect(page.getByRole("checkbox", { name: /^Incall/ })).toBeChecked();
  await page.getByRole("checkbox", { name: /^Outcall/ }).check();
  await next.click();
  await expect(page.getByRole("heading", { name: "Main profile photo" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Portfolio photos" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Introduction videos" })).toBeVisible();
  const savedDetails = await (await page.request.get("/api/v1/profile/me/")).json();
  expect(savedDetails.services).toHaveLength(1);
  expect(savedDetails.meeting_preferences).toEqual(["incall", "outcall"]);
  expect(savedDetails).toMatchObject({ declared_age: 29, gender: "woman", orientation: "Prefer not to say", introduction: "" });
  expect(savedDetails.generated_introduction).toContain("Meet Directory test draft, a companion based in Nairobi");
  expect(savedDetails.generated_introduction).toContain("Dinner date");
  const publication = page.getByRole("checkbox", { name: /^I agree to publish/ });
  const contact = page.getByRole("checkbox", { name: /^Show my number/ });
  for (const checkbox of [publication, contact]) await expect(checkbox).not.toBeChecked();
  expect(savedDetails).toMatchObject({ publication_preferences_confirmed: false, publication_consent: false, share_contact: false });
  await publication.check();
  await page.getByRole("button", { name: "Confirm and continue" }).click();
  await expect(page.getByRole("radio", { name: /^VIP / })).toBeChecked();
  expect(await (await page.request.get("/api/v1/profile/me/")).json()).toMatchObject({
    publication_preferences_confirmed: true, publication_consent: true, paused: false, share_contact: false,
  });
  const vip = page.locator(".onboarding-plan-card").filter({ has: page.getByRole("heading", { name: "VIP", exact: true }) });
  const vvip = page.locator(".onboarding-plan-card").filter({ has: page.getByRole("heading", { name: "VVIP", exact: true }) });
  await expect(vip).toHaveAttribute("data-selected", "true");
  await expect(vip).toHaveCSS("background-color", "rgb(100, 32, 73)");
  await vvip.getByText("See more", { exact: true }).click();
  await expect(vvip.getByText("3 free listing days per paid term.", { exact: false })).toBeVisible();
  await vvip.getByRole("radio").check();
  await expect(vvip).toHaveCSS("background-color", "rgb(100, 32, 73)");
  await expect(vip).toHaveCSS("background-color", "rgb(53, 23, 64)");
  await vip.getByRole("radio").check();
  await expect(vip.getByText("KES 1,950", { exact: true })).toBeVisible();
  await expect(vip.getByText("VIP directory and homepage priority")).toBeVisible();
  expect(await page.locator("body").evaluate((body) => body.scrollWidth)).toBeLessThanOrEqual(360);
  for (const [currency, market, amount] of [["UGX", "Uganda", "UGX 64,000"], ["TSh", "Tanzania", "TZS 40,000"], ["Rand", "South Africa", "ZAR 210"]]) {
    await page.getByRole("button", { name: `${currency} (${market})` }).click();
    await expect(page.getByText(`You’re viewing ${market} pricing.`, { exact: false })).toBeVisible();
    await expect(vip.getByText(amount, { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Pay now" })).toBeDisabled();
  }
  await page.getByRole("button", { name: "KSh (Kenya)" }).click();
  await page.getByRole("button", { name: "7 days", exact: true }).click();
  await expect(vip.getByText("KES 1,050", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "15 days", exact: true }).click();
  await page.getByRole("button", { name: "Save as draft" }).click();
  const listing = page.getByRole("region", { name: "Individual listing" });
  await expect(listing.getByRole("heading", { name: "Directory test draft" })).toBeVisible();
  // Publication was accepted above, but sharing the contact number was left off.
  await expect(listing.locator('a[href^="https://wa.me/"], a[href^="tel:"]')).toHaveCount(0);
  await expect(listing).not.toContainText("254700000000");
  await expect(page.locator(".site-header")).toBeHidden();
  await expect(page.locator(".site-footer")).toBeHidden();
  await expect(listing.getByText("Draft", { exact: true })).toBeVisible();
  await expect(listing.getByText("KES 1,950", { exact: true })).toBeVisible();
  const dashboard = page.getByRole("navigation", { name: "Dashboard" });
  await dashboard.getByRole("link", { name: "Membership", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard\?view=membership$/);
  await expect(page.getByRole("heading", { name: "Your plan", exact: true })).toBeFocused();
  await expect(page.getByText("KES 1,950", { exact: true }).filter({ visible: true })).toBeVisible();
  await page.goBack();
  await expect(dashboard.getByRole("link", { name: "Overview", exact: true })).toHaveAttribute("aria-current", "page");
  expect(await page.locator("body").evaluate((body) => body.scrollWidth)).toBeLessThanOrEqual(360);
  await listing.getByRole("link", { name: "Edit listing" }).click();
  await expect(page.getByRole("heading", { name: "Basic information" })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Display name" })).toHaveValue("Directory test draft");
  await page.goBack();
  await listing.getByRole("link", { name: "Pay now" }).click();
  await expect(page.getByText("No payment method available for this selection")).toBeVisible();
  await expect(page.getByText(`Receipt email: ${email}`, { exact: true })).toBeVisible();
  await expect(quote.getByText("KES 1,950")).toBeVisible();
  await page.getByRole("link", { name: "Open profile workspace" }).click();
  await dashboard.getByRole("link", { name: "Settings", exact: true }).click();
  await page.getByRole("tab", { name: "Manage account" }).click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/auth\/login$/);
  await page.goto(checkout + "&amount=1");
  await page.getByRole("link", { name: "Sign in", exact: true }).click();
  await expect(quote.getByText("KES 1,950")).toBeVisible();
  await openEmail(page);
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText(`Receipt email: ${email}`, { exact: true })).toBeVisible();
  await expect(quote.getByText("KES 1,950")).toBeVisible();
  await page.goto("/checkout?plan=prime-vip&country=KE&days=7");
  await expect(page.getByRole("heading", { name: "Choose an available plan" })).toBeVisible();
});

test("onboarding saves optional languages and appearance choices", async ({ page }) => {
  let payload: Record<string, unknown> = {};
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({
    json: { account: { email: "details@example.test", email_verified_at: "2026-12-03" }, csrf_token: "test" },
  }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({
    json: { kind: "individual", step: 3, selected_plan: null },
  }));
  await page.route("**/api/v1/profile/me/", (route) => {
    if (route.request().method() === "GET") return route.fulfill({ json: null });
    payload = route.request().postDataJSON();
    return route.fulfill({ json: { ...payload, contact_phone: "", nearby_areas: [], additional_cities: [] } });
  });
  await page.goto("/onboarding");
  await page.getByText("Languages and profile details", { exact: false }).click();
  await page.getByRole("button", { name: "Add language" }).click();
  await page.getByRole("textbox", { name: "Language 1" }).fill("Swahili");
  await page.getByLabel("Proficiency").selectOption("fluent");
  await page.getByRole("textbox", { name: "Body type" }).fill("Athletic");
  await page.getByRole("textbox", { name: "Bust size" }).fill("Medium");
  const sharing = page.getByRole("checkbox", { name: "Show these details on my public profile" });
  await expect(sharing).not.toBeChecked();
  await sharing.check();
  await page.getByRole("button", { name: "Save and exit" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  expect(payload).toMatchObject({
    languages: [{ name: "Swahili", level: "fluent" }],
    body_type: "Athletic", bust_size: "Medium", share_appearance: true,
  });
});

test("onboarding selects shared additions and keeps the timeline usable on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  const city = { id: randomUUID(), name: "Sultan Hamud", region: "Unassigned", region_id: 1, country: "KE" };
  const location = { id: randomUUID(), name: "Railway Estate", city: city.id, parent: null, parent_name: null };
  const neighbourhood = { id: randomUUID(), name: "Market Quarter", city: city.id, parent: location.id, parent_name: location.name };
  const nearby = { id: randomUUID(), name: "Station Quarter", city: city.id, parent: location.id, parent_name: location.name };
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({
    json: { account: { email: "location@example.test", email_verified_at: "2026-12-03T00:00:00Z" }, csrf_token: "test" },
  }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({
    json: { kind: "individual", step: 2, country: "KE", selected_plan: null },
  }));
  await page.route("**/api/v1/profile/me/", (route) => route.fulfill({ json: null }));
  const additions: object[] = [];
  await page.route("**/api/v1/location-catalog/add/", (route) => {
    const values = route.request().postDataJSON();
    additions.push(values);
    return route.fulfill({ json: { city, area: [location, neighbourhood, nearby].find((area) => area.name === values.name) ?? null } });
  });
  await page.goto("/onboarding");
  const timeline = page.getByRole("navigation", { name: "Onboarding progress" });
  const heading = page.getByRole("heading", { name: "Location", exact: true });
  await expect(timeline.locator('[aria-current="step"]')).toHaveText(/Location/);
  await expect(timeline.getByRole("button", { name: "Listing type" })).toBeVisible();
  const citySelect = page.getByRole("button", { name: /^City or town / });
  await expect(citySelect).toContainText("Search for a city or town");
  await page.getByRole("button", { name: "Add a missing city or town" }).click();
  const cityName = page.getByRole("textbox", { name: "City or town name" });
  await expect(cityName).toBeFocused();
  await expect(cityName).toHaveAttribute("placeholder", "e.g. Mombasa");
  await cityName.fill(city.name);
  await cityName.press("Enter");
  await expect(citySelect).toContainText(city.name);
  await expect(page.getByRole("button", { name: /^Neighbourhood / })).toHaveCount(0);
  await page.getByRole("button", { name: "Add a missing location", exact: true }).click();
  await page.getByRole("textbox", { name: "Location name", exact: true }).fill(location.name);
  await page.getByRole("button", { name: "Add location", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Location within the city/ })).toContainText(location.name);
  await page.getByRole("button", { name: "Add a missing neighbourhood" }).click();
  await page.getByRole("textbox", { name: "Neighbourhood name" }).fill(neighbourhood.name);
  await page.getByRole("button", { name: "Add neighbourhood", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Neighbourhood / })).toContainText(neighbourhood.name);
  await page.locator("summary").filter({ hasText: "Nearby neighbourhoods (optional)" }).click();
  await page.getByRole("button", { name: "Add a missing nearby neighbourhood" }).click();
  await page.getByRole("textbox", { name: "Nearby neighbourhood name" }).fill(nearby.name);
  await page.getByRole("button", { name: "Add nearby neighbourhood", exact: true }).click();
  await expect(page.getByRole("checkbox", { name: nearby.name })).toBeChecked();
  expect(additions).toEqual([
    { country: "KE", name: city.name },
    { country: "KE", city: city.id, name: location.name },
    { country: "KE", city: city.id, parent: location.id, name: neighbourhood.name },
    { country: "KE", city: city.id, parent: location.id, name: nearby.name },
  ]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  await page.setViewportSize({ width: 1440, height: 900 });
  await expect(timeline.getByText("Your listing")).toBeVisible();
  await expect(heading).toHaveCSS("font-size", "32px");
  const bounds = await timeline.boundingBox();
  const form = await heading.boundingBox();
  expect(bounds!.x + bounds!.width).toBeLessThan(form!.x);
});

test("onboarding crops and automatically saves photos and videos", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  const sessionTime = "2026-12-01T00:00:00Z";
  let verified = false;
  let publicationPatch: Record<string, unknown> | undefined;
  const uploads: Buffer[] = [];
  const savedVideos: { id: string; title: string; status: string }[] = [];
  await page.route("**/api/v1/auth/session/", (route) => route.fulfill({
    json: { account: { email: "media@example.test", email_verified_at: verified ? sessionTime : null }, csrf_token: "media-test" },
  }));
  await page.route("**/api/v1/auth/onboarding/", (route) => route.fulfill({
    json: { kind: "individual", step: 4, selected_plan: null },
  }));
  await page.route("**/api/v1/profile/me/", (route) => {
    if (route.request().method() === "PUT") publicationPatch = route.request().postDataJSON();
    return route.fulfill({
      json: {
        photo_uploads_enabled: true, video_uploads_enabled: true, age_verified_at: verified ? sessionTime : null, identity_verified_at: verified ? sessionTime : null,
        meeting_preferences: [], services: [], publication_consent: true, paused: true, ...publicationPatch,
      },
    });
  });
  await page.route("**/api/v1/profile/me/photos/", (route) => {
    if (route.request().method() === "GET") return route.fulfill({ json: [] });
    const payload = route.request().postDataBuffer()!;
    uploads.push(payload);
    return route.fulfill({ status: 201, json: { id: randomUUID(), kind: payload.includes("main") ? "main" : "portfolio", status: "pending" } });
  });
  await page.route("**/api/v1/profile/me/videos/", (route) => {
    if (route.request().method() === "GET") return route.fulfill({ json: savedVideos });
    uploads.push(route.request().postDataBuffer()!);
    const video = { id: randomUUID(), title: "intro", status: "pending" };
    savedVideos.push(video);
    return route.fulfill({ status: 201, json: video });
  });
  await page.route("**/api/v1/profile/me/videos/*/", (route) => {
    expect(route.request().method()).toBe("DELETE");
    expect(route.request().url()).toContain(savedVideos[0].id);
    savedVideos.length = 0;
    return route.fulfill({ status: 204 });
  });
  await page.goto("/onboarding");
  await expect(page.getByRole("button", { name: "Choose videos" })).toBeDisabled();
  verified = true;
  await page.reload();
  await page.getByRole("checkbox", { name: /I appear alone/ }).check();
  const image = Buffer.from(await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 48;
    canvas.height = 32;
    const context = canvas.getContext("2d")!;
    context.fillStyle = "#e00000";
    context.fillRect(0, 0, 24, 32);
    context.fillStyle = "#0000e0";
    context.fillRect(24, 0, 24, 32);
    return canvas.toDataURL("image/png").split(",")[1];
  }), "base64");
  const photo = { name: "sample.png", mimeType: "image/png", buffer: image };
  const main = page.locator(".onboarding-media-field").filter({ has: page.getByRole("heading", { name: "Main profile photo" }) });
  const uploadIcon = main.locator(".onboarding-upload-action");
  await expect(uploadIcon).toBeVisible();
  await expect(main.getByRole("button", { name: "Choose main image" })).toBeEnabled();
  const [picker] = await Promise.all([
    page.waitForEvent("filechooser", { timeout: 10000 }),
    uploadIcon.click(),
  ]);
  await picker.setFiles(photo);
  await expect(page.getByRole("dialog", { name: "Crop main image" })).toBeVisible();
  const preview = page.locator("canvas[aria-label='Square crop preview']");
  await expect(preview).toBeVisible();
  const original = await preview.evaluate((canvas) => (canvas as HTMLCanvasElement).toDataURL());
  const square = (await preview.boundingBox())!;
  await page.mouse.move(square.x + square.width / 2, square.y + square.height / 2);
  await page.mouse.down();
  await page.mouse.move(square.x + square.width * .8, square.y + square.height / 2, { steps: 4 });
  await page.mouse.up();
  await expect.poll(() => preview.evaluate((canvas) => (canvas as HTMLCanvasElement).toDataURL())).not.toBe(original);
  await page.getByRole("slider", { name: "Zoom" }).press("ArrowRight");
  await page.getByRole("slider", { name: "Left to right" }).press("End");
  await expect.poll(() => preview.evaluate((canvas) => (canvas as HTMLCanvasElement).toDataURL())).not.toBe(original);
  await page.getByRole("button", { name: "Use this crop" }).click();
  await expect(page.getByRole("dialog", { name: "Crop main image" })).toHaveCount(0);
  await expect(main.getByText(/Pending review/)).toBeVisible();
  expect(uploads[0].includes(Buffer.from([0xff, 0xd8, 0xff]))).toBeTruthy();
  expect(uploads[0].toString("latin1")).toContain("sample-crop.jpg");
  const portfolio = page.locator(".onboarding-media-field").filter({ has: page.getByRole("heading", { name: "Portfolio photos" }) });
  await page.locator('input[type="file"][aria-label="Choose photos"]').setInputFiles([photo, { ...photo, name: "second.png" }]);
  for (const index of [1, 2]) {
    const crop = page.getByRole("dialog", { name: `Crop portfolio photo ${index} of 2` });
    await crop.getByRole("button", { name: "Use this crop" }).click();
  }
  await expect(portfolio.getByText(/Pending review/)).toHaveCount(2);
  const videos = page.locator(".onboarding-media-field").filter({ has: page.getByRole("heading", { name: "Introduction videos" }) });
  await page.locator('input[type="file"][aria-label="Choose videos"]').setInputFiles({ name: "intro.mp4", mimeType: "video/mp4", buffer: Buffer.from("test upload") });
  await expect(videos.getByText(/Pending review/)).toBeVisible();
  expect(uploads).toHaveLength(4);
  await page.reload();
  await expect(videos.getByText(/intro.*Pending review/)).toBeVisible();
  await videos.getByRole("button", { name: "Remove" }).click();
  await expect(videos.getByText(/Pending review/)).toHaveCount(0);
  await page.reload();
  await expect(videos.getByText(/Pending review/)).toHaveCount(0);
  expect(savedVideos).toHaveLength(0);
  await expect(page.getByRole("checkbox", { name: /agree to publish/ })).toBeChecked();
  await page.getByLabel("Public contact email (optional)").fill("public@example.test");
  await page.getByRole("button", { name: "Save and exit" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  expect(publicationPatch).toMatchObject({ publication_consent: true, contact_email: "public@example.test" });
  expect(publicationPatch).not.toHaveProperty("paused");
});

test("agency onboarding saves a private draft and requires verified email for review", async ({ page }) => {
  test.skip(process.env.PLAYWRIGHT_PRICING_PREVIEW !== "1", "Requires the seeded local pricing preview");
  test.setTimeout(45_000);
  await page.goto("/auth/register?plan=agency-diamond&country=KE&days=30");
  await openEmail(page);
  await page.getByLabel("Email address").fill(`test-${randomUUID()}@example.test`);
  await page.getByLabel("Password", { exact: true }).fill("morning-trail-amethyst-2321");
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await page.getByRole("checkbox", { name: /Terms of Use/ }).check();
  await page.getByLabel("Public username").fill("Sky Rose");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("radio", { name: "My agency or studio" })).toBeChecked({ timeout: 20_000 });
  const next = page.getByRole("button", { name: "Continue", exact: true });
  const formAlert = page.getByRole("main").getByRole("alert");
  await next.click();
  await page.getByRole("textbox", { name: "WhatsApp number" }).fill("+254 700 000 000");
  await next.click();
  await expect(page.getByLabel("Agency name")).toBeVisible();
  await next.click();
  await expect(formAlert).toHaveText("Enter your agency name.");
  await page.getByLabel("Agency name").fill("Private studio draft");
  await page.getByRole("button", { name: "Save and exit" }).click();
  await expect(page.getByRole("region", { name: "Agency listing", exact: true })).toContainText("Private studio draft");
  await page.getByRole("link", { name: "Edit listing" }).click();
  await expect(page.getByLabel("Agency name")).toHaveValue("Private studio draft");
  await next.click();
  await page.getByRole("button", { name: /^City or town / }).click();
  await page.getByRole("button", { name: "Mombasa", exact: true }).click();
  await next.click();
  await page.getByLabel("Agency website (optional)").fill("http://example.test");
  await next.click();
  await expect(formAlert).toContainText("https://");
  await page.getByLabel("Agency website (optional)").fill("https://example.test");
  await next.click();
  await expect(page.getByText("Step 6 of 7")).toBeVisible();
  await page.getByRole("radio", { name: /Agency Diamond/ }).check();
  await next.click();
  await expect(page.getByText("Step 7 of 7")).toBeVisible();
  await page.getByRole("checkbox", { name: /agree to publish/ }).check();
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expect(formAlert).toHaveText("Confirm your email before submitting the agency.");
  await page.getByRole("button", { name: "Save and exit" }).click();
  const savedAgency = page.getByRole("region", { name: "Agency listing", exact: true });
  await expect(savedAgency).toContainText("Private studio draft");
  await expect(savedAgency.getByRole("link", { name: "View public listing" })).toHaveCount(0);
});

test("agency removal help is available without a session", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  for (const path of ["/privacy", "/contact"]) {
    await page.goto(path);
    const link = page.locator("main").getByRole("link", { name: "Request help or removal" });
    await expect(link).toHaveAttribute("href", "/safety");
    await link.click();
    await expect(page.getByRole("button", { name: "Request help or removal" })).toBeVisible();
  }
  await page.goto("/terms");
  await expect(page.getByRole("heading", { name: "Agency listings" })).toBeVisible();
  await expect(page.locator("main")).toContainText("Payment does not guarantee publication");
});

test("route audit checks shared centered titles and responsive widths", async ({ page }) => {
  test.setTimeout(120_000);
  const routes = [
    "/pricing", "/escorts", "/escorts?tier=vip", "/escorts?tier=vvip",
    "/escorts/00000000-0000-4000-8000-000000000001", "/agencies", "/videos",
    "/blog", "/contact", "/locations", "/guides", "/install", "/safety", "/privacy",
    "/terms", "/disclaimer", "/checkout", "/auth/login",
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
      const access = width < 840 && ["/auth/login", "/auth/register"].includes(route);
      if (access) {
        await expect(page.getByRole("heading", { level: 1, name: /sign in|create your account/i }), route).toHaveCount(1);
        await expect(page.locator(".account-entry .page-heading"), route).toHaveCSS("clip-path", "inset(50%)");
        const tabs = page.getByRole("navigation", { name: "Account access" });
        await expect(tabs, route).toBeVisible();
        await expect(tabs.locator('[aria-current="page"]'), route).toHaveAttribute("href", route);
      } else if (route === "/auth/register") {
        const size = await title.evaluate((heading) => getComputedStyle(heading).fontSize);
        expect(parseFloat(size), route).toBeLessThan(parseFloat(expected.get(width)!.size));
      } else {
        await expect(title, route).toHaveCSS("font-size", expected.get(width)!.size);
      }
      await expect(title, route).toHaveCSS("font-family", expected.get(width)!.family);
      if (!access) {
        await expect(title, route).toHaveCSS("text-align", "center");
        if (route === "/auth/login" || route === "/auth/register") {
          await expect(page.locator(".account-entry .page-heading"), route).toHaveCSS("clip-path", "none");
        }
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth), route).toBeLessThanOrEqual(width);
    }
  }
});
