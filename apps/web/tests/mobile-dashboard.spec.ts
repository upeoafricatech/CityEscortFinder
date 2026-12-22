import { expect, test, type Page } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, serviceWorkers: "block" });
test.setTimeout(60_000);

async function workspace(page: Page) {
  const state = {
    email: "member@example.test", guest: false, agency: false, failure: "",
    profile: { id: "draft", display_name: "Alex", city: "n", area: null, gender: "woman", introduction: "Original",
      contact_phone: "+254700000000", share_contact: true, share_viber: true, show_age: false, age: 32,
      publication_consent: false, paused: true, moderation_status: "draft", photo_uploads_enabled: true, video_uploads_enabled: true },
    setup: { selected_plan: null as {country: string; plan: string; days: number} | null, step: 5, country: "KE", agency_name: "Studio", agency_website: "", agency_description: "",
      agency_contact_phone: "", agency_city: "n", agency_area: "west", agency_consent: false },
    requests: [] as { path: string; method: string; body: Record<string, unknown> }[],
  };
  await page.route("**/admin/session/", (route) => route.fulfill({ json: { signed_in: false } }));
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.slice("/api/v1/".length);
    const method = req.method();
    const body = method === "GET" ? {} : req.postDataJSON();
    if (method !== "GET") {
      expect(req.headers()["x-csrftoken"]).toBe("test");
      state.requests.push({ path, method, body });
    }
    if (state.failure === path) return route.fulfill({ status: 503, json: { detail: "Try again later." } });
    if (path === "auth/session/") return route.fulfill({ json: {
      account: state.guest ? null : { email: state.email, email_verified_at: null }, csrf_token: "test",
    } });
    if (path === "safety/withdraw/") {
      state.setup.agency_consent = false;
      state.profile.publication_consent = false;
      return route.fulfill({ status: 204 });
    }
    if (path === "auth/logout/") {
      state.guest = true;
      return route.fulfill({ status: 204 });
    }
    if (path === "notifications/") return route.fulfill({ json: { unread: 0, results: [] } });
    if (path === "auth/onboarding/") {
      Object.assign(state.setup, body);
      return route.fulfill({ json: { ...state.setup, kind: state.agency ? "organisation" : "individual" } });
    }
    if (path === "profile/me/") {
      Object.assign(state.profile, body);
      return route.fulfill({ json: state.agency ? null : state.profile });
    }
    if (path === "location-catalog/") return route.fulfill({ json: {
      countries: [{ code: "KE", name: "Kenya" }], cities: [{ id: "n", name: "Nairobi", country: "KE" }],
      areas: [{ id: "west", city: "n", name: "Westlands", parent: null }],
    } });
    if (path === "billing/me/receipts/") return route.fulfill({ json: { results: [] } });
    if (path === "billing/me/preferences/") return route.fulfill({ json: { billing_name: "", receipt_email: "", ...body } });
    if (path === "profile/me/videos/") return route.fulfill({ json: [] });
    if (path.endsWith("/report/") || path === "auth/verify/resend/") return route.fulfill({ status: 204 });
    return route.fulfill({ status: 404, json: {} });
  });
  return state;
}

const nav = (page: Page) => page.getByRole("navigation", { name: "Dashboard" });
const section = (page: Page, name: string) => nav(page).getByRole("link", { name, exact: true });
async function fits(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
}

test("signed-in navigation replaces public tabs and respects browser Back at phone widths", async ({ page }) => {
  await workspace(page);
  await page.goto("/dashboard");
  await expect(nav(page).getByRole("link")).toHaveCount(5);
  await expect(page.getByRole("navigation", { name: "Main tabs" })).toHaveCount(0);
  for (const width of [320, 390, 736]) {
    await page.setViewportSize({ width, height: 720 });
    const targets = await nav(page).getByRole("link").evaluateAll((nodes) =>
      nodes.map((node) => { const r = node.getBoundingClientRect(); return r.width >= 44 && r.height >= 44 && r.bottom <= innerHeight + 1; }));
    expect(targets.every(Boolean)).toBeTruthy();
    await fits(page);
  }
  await page.setViewportSize({ width: 320, height: 680 });
  for (const name of ["Listings", "Membership", "Billing", "Settings"]) {
    await section(page, name).tap();
    await expect(section(page, name)).toHaveAttribute("aria-current", "page");
    await fits(page);
  }
  await page.goBack();
  await expect(section(page, "Billing")).toHaveAttribute("aria-current", "page");
  await page.setViewportSize({ width: 1280, height: 820 });
  await expect(page.locator(".dashboard-rail")).toHaveCSS("position", "static");
  await fits(page);
});

test("unsaved profile fields survive dashboard navigation, errors and a successful privacy update", async ({ page }) => {
  const state = await workspace(page);
  await page.goto("/dashboard?view=settings");
  const name = page.getByLabel("Display name");
  const save = page.getByRole("button", { name: "Save profile" });
  await name.fill("Updated");
  await page.getByLabel("Show calls and WhatsApp").uncheck();
  await page.getByLabel("Show my age on the listing").check();
  await section(page, "Overview").tap();
  await page.getByRole("link", { name: /Unsaved profile changes/ }).tap();
  await expect(name).toHaveValue("Updated");
  await expect(page.getByLabel("Show calls and WhatsApp")).not.toBeChecked();
  state.failure = "profile/me/";
  await save.tap();
  await expect(page.getByText("Try again later.")).toBeVisible();
  await expect(name).toHaveValue("Updated");
  state.failure = "";
  await save.tap();
  await expect(page.getByText("Profile saved.")).toBeVisible();
  expect(state.requests.at(-1)).toMatchObject({ path: "profile/me/", method: "PUT",
    body: { display_name: "Updated", show_age: true, share_contact: false, share_viber: false } });
  expect(state.requests.at(-1)?.body).not.toHaveProperty("publication_consent");
  await section(page, "Overview").tap();
  await expect(page.getByRole("heading", { name: "Updated · 32" })).toBeVisible();
  await expect(page.locator(".listing-preview-contact")).toHaveCount(0);
});

test("discarding edits restores privacy controls and a changed account cannot write", async ({ page }) => {
  const state = await workspace(page);
  await page.goto("/dashboard?view=settings");
  await page.getByLabel("WhatsApp", { exact: true }).fill("+254700000001");
  await expect(page.getByLabel("Show calls and WhatsApp")).toBeDisabled();
  await page.getByRole("button", { name: "Discard edits" }).tap();
  await expect(page.getByLabel("Show calls and WhatsApp")).toBeChecked();
  await expect(page.getByLabel("WhatsApp", { exact: true })).toHaveValue(state.profile.contact_phone);
  await page.getByLabel("Introduction").fill("Updated");
  state.email = "different@example.test";
  await page.getByRole("button", { name: "Save profile" }).tap();
  await expect(page.getByText(/Your session changed/)).toBeVisible();
  expect(state.requests).toHaveLength(0);
});

test("agency settings retry the correct endpoint and keep the saved location", async ({ page }) => {
  const state = await workspace(page);
  state.agency = true;
  state.failure = "auth/onboarding/";
  await page.goto("/dashboard?view=settings");
  const retry = page.getByRole("button", { name: "Try again" });
  await expect(retry).toBeVisible();
  state.failure = "";
  await retry.tap();
  await page.getByLabel("Agency name").fill("Updated studio");
  await page.getByRole("button", { name: "Save profile" }).tap();
  await expect(page.getByText("Agency profile saved.")).toBeVisible();
  expect(state.requests).toHaveLength(1);
  expect(state.requests[0]).toMatchObject({ method: "PUT", path: "auth/onboarding/",
    body: { agency_name: "Updated studio", agency_area: "west", agency_consent: false } });
  await section(page, "Overview").tap();
  await expect(page.getByRole("link", { name: "Agency workspace" })).toHaveAttribute("href", "/dashboard/agency");
  await expect(page.getByRole("heading", { name: "Updated studio", exact: true })).toBeVisible();
});

test("account actions handle long addresses, cancellation, email resend and sign out", async ({ page }) => {
  const state = await workspace(page);
  state.email = "a-long-account-address-for-testing-the-mobile-layout@example.test";
  await page.setViewportSize({ width: 320, height: 620 });
  await page.goto("/dashboard?view=settings");
  await page.getByRole("tab", { name: "Manage account" }).tap();
  await fits(page);
  await expect(page.getByRole("button", { name: "Delete account" })).toBeHidden();
  await page.getByText("Deletion and recovery", { exact: true }).tap();
  await page.getByRole("button", { name: "Delete account" }).tap();
  const sheet = page.getByRole("dialog", { name: "Delete your account?" });
  await expect(sheet).toBeVisible();
  expect(await sheet.evaluate((node) => Math.abs(node.getBoundingClientRect().bottom - innerHeight))).toBeLessThan(2);
  await expect(sheet.getByRole("button", { name: "Move to Trash" })).toBeDisabled();
  await sheet.getByRole("button", { name: "Cancel" }).tap();
  await page.getByRole("button", { name: "Resend confirmation" }).tap();
  await expect(page.getByText(/Verification link requested/)).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).tap();
  await expect(page).toHaveURL("/auth/login");
  expect(state.requests.map(({ path }) => path)).toEqual(["auth/verify/resend/", "auth/logout/"]);
});

test("guests can recover access and signed-in members can report a listing", async ({ page }) => {
  const state = await workspace(page);
  state.guest = true;
  await page.goto("/dashboard");
  await expect(page).toHaveURL("/auth/login");
  await expect(page.getByLabel("Email address")).toBeVisible();
  await expect(page.getByRole("link", { name: "Forgot password?" })).toHaveAttribute("href", "/auth/forgot-password");
  await expect(page.getByRole("navigation", { name: "Main tabs" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Back to directory" })).toHaveAttribute("href", "/");
  state.guest = false;
  await page.goto("/dashboard?view=settings");
  await page.getByRole("tab", { name: "Report abuse" }).tap();
  const id = "00000000-0000-4000-8000-000000000001";
  await page.getByLabel("Public listing link").fill("/escorts/" + id);
  await page.getByLabel("Reason").selectOption("impersonation");
  await page.getByRole("button", { name: "Send report" }).tap();
  await expect(page.getByText("Your report was received.")).toBeVisible();
  expect(state.requests[0]).toMatchObject({ path: "profiles/" + id + "/report/", method: "POST", body: { reason: "impersonation" } });
});

test("VIP overview uses the selected plan icon and links to the matching quote", async ({ page, request }) => {
  const plans = await (await request.get("/api/v1/pricing/")).json();
  const vip = plans.find((plan: { slug: string }) => plan.slug === "vip");
  const rate = vip?.rates.find((item: { country: string }) => item.country === "KE");
  test.skip(!rate, "Requires a published Kenya VIP offer.");
  const state = await workspace(page);
  state.setup.selected_plan = { country: "KE", plan: "vip", days: rate.duration_days };
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto("/dashboard");
  await expect(page.locator(".summary-membership .lucide-crown")).toBeVisible();
  const verification = page.locator("#verification");
  const brand = await page.locator(".listing-card-actions .button-primary").evaluate(el => getComputedStyle(el).backgroundColor);
  await expect(verification).toHaveCSS("background-color", brand);
  await expect(verification).toHaveCSS("color", "rgb(255, 255, 255)");
  expect(await verification.locator("dl").first().locator("div").first().evaluate(el => el.clientHeight)).toBeGreaterThanOrEqual(44);
  await expect(page.locator(".listing-action-edit")).toHaveCSS("background-color", "rgb(64, 81, 137)");
  await expect(page.getByRole("link", { name: "Pay now" }).locator("svg")).toBeVisible();
  await expect(page.locator(".listing-card-plan .lucide-crown")).toBeVisible();
  await expect(page.getByRole("link", { name: "Pay now" })).toHaveAttribute("href",
    `/checkout?plan=vip&country=KE&days=${rate.duration_days}`);
  await expect(page.getByRole("link", { name: "Profile settings" })).toBeVisible();
  await fits(page);
});

test("paid countdown fits four units at 320px and follows the server deadline when paused", async ({ page }) => {
  const state = await workspace(page);
  const start = new Date("2026-12-09T12:00:00Z");
  const day = 86_400_000;
  const end = new Date(start.getTime() + 18 * day + 5 * 3_600_000 + 22 * 60_000 + 45_000).toISOString();
  Object.assign(state.profile, {
    paused: false, published: true, moderation_status: "approved", publication_ready: true, publication_consent: true,
    active_membership: true, membership_ends_at: end, directory_tier: "vip",
    paid_plan: { slug: "vip", country: "KE", name: "VIP", currency: "KES", days: 30, amount: "3050.00" },
  });
  await page.clock.install({ time: start });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto("/dashboard");
  const timer = page.getByRole("timer");
  await expect(page.locator(".dashboard-brand .brand-emblem")).toBeVisible();
  await expect.poll(() => page.locator(".dashboard-brand .brand-emblem").evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  await expect(timer.locator("dt")).toHaveText(["Days", "Hours", "Minutes", "Seconds"]);
  await expect(timer.locator(".countdown-current").first()).toHaveText("18");
  await expect(page.getByText("Time left live")).toBeVisible();
  await expect(page.getByRole("link", { name: "View public listing" })).toHaveCount(1);
  expect(await timer.locator("dt").evaluateAll(labels =>
    new Set(labels.map(label => label.getBoundingClientRect().top)).size === 1 &&
    labels.every(label => label.scrollWidth <= label.parentElement!.clientWidth)
  )).toBeTruthy();
  await fits(page);
  Object.assign(state.profile, { published: false, paused: true });
  await page.clock.fastForward(16 * day);
  await expect(page.getByText("Membership time left")).toBeVisible();
  await expect(timer.locator(".countdown-current").first()).toHaveText("02");
  await expect(timer).toHaveAttribute("data-tone", "red");
  await expect(page.locator(".listing-card-countdown time")).toHaveAttribute("datetime", end);
  await expect(page.getByRole("link", { name: "Renew membership" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Resume listing" })).toBeVisible();
  await fits(page);
  await page.clock.fastForward(3 * day);
  await expect(timer).toHaveCount(0);
  await expect(page.getByText(/Your membership expired/)).toBeVisible();
});

test("paid agency sees membership before publication and can reach roster and receipts", async ({ page }) => {
  const state = await workspace(page);
  state.agency = true;
  const listing = { id: 4, status: "pending", limit: 10, used: 0, membership_end: null as string | null };
  Object.assign(state.setup, { agency_listing: listing });
  await page.goto("/dashboard");
  await expect(page.getByRole("link", { name: "Agency workspace" })).toBeVisible();
  await expect(page.getByRole("timer")).toHaveCount(0);
  listing.membership_end = new Date(Date.now() + 28 * 86400000).toISOString();
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(page.getByRole("timer")).toBeVisible();
  await expect(page.getByRole("link", { name: /Add members · 0 of 10/ })).toHaveAttribute("href", "/dashboard/agency");
  await page.getByRole("link", { name: /View receipts/ }).click();
  await expect(page.getByRole("heading", { name: "Receipts" })).toBeVisible();
});

test("agency workspace refreshes the timer after confirmation and opens member entry", async ({ page }) => {
  const state = await workspace(page);
  let membershipEnd: string | null = null;
  await page.route("**/api/v1/agency-workspace/", (route) => route.fulfill({ json: {
    agency: { name: "Studio", account_email: state.email, limit: 10, entries: [], membership_end: membershipEnd },
    invitations: [],
  } }));
  await page.goto("/dashboard/agency");
  await expect(page.getByRole("heading", { name: "Studio" })).toBeVisible();
  await expect(page.locator(".dashboard-brand .brand-emblem")).toBeVisible();
  await expect.poll(() => page.locator(".dashboard-brand .brand-emblem").evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  await expect(page.getByRole("timer")).toHaveCount(0);
  membershipEnd = new Date(Date.now() + 29 * 86400000).toISOString();
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(page.getByRole("timer")).toBeVisible();
  await expect(page.getByRole("link", { name: "View receipts" })).toHaveAttribute("href", "/dashboard?view=billing");
  for (const width of [320, 390, 768, 1366]) {
    await page.setViewportSize({ width, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  await page.getByRole("button", { name: "Add person" }).click();
  await expect(page.getByText("Add a roster listing")).toBeVisible();
});

test("agency page settings share only selected channels and send uploads for review", async ({ page }) => {
  const state = await workspace(page);
  const agency = { id: 2, name: "Studio", account_email: state.email, limit: 10, entries: [],
    confirmed: true, photo_uploads_enabled: true, amenities: [], amenity_options: ["Wi-Fi", "Parking"],
    contact_phone: "+254712345678", opening_hours: "", gallery: [] };
  await page.route("**/api/v1/agency-workspace/", (route) => {
    if (route.request().method() === "POST") {
      expect(route.request().postDataJSON()).toMatchObject({ action: "presentation", opening_hours: "Weekdays",
        amenities: ["Wi-Fi"], show_calls: false, show_whatsapp: true });
    }
    return route.fulfill({ json: { agency, invitations: [] } });
  });
  await page.route("**/api/v1/agency-workspace/gallery/", (route) => {
    expect(route.request().headers()["x-csrftoken"]).toBe("test");
    expect(route.request().postDataBuffer()?.toString()).toContain('name="permission"');
    return route.fulfill({ status: 201, body: "" });
  });
  await page.goto("/dashboard/agency");
  await page.getByRole("button", { name: /Agency page/ }).click();
  for (const width of [320, 390, 768, 1366]) {
    await page.setViewportSize({ width, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  await page.getByLabel(/Opening hours/).fill("Weekdays");
  await page.getByLabel("Wi-Fi").check();
  await page.getByLabel("WhatsApp", { exact: true }).check();
  await page.getByRole("button", { name: "Save details" }).click();
  await expect(page.getByText(/Agency details saved/)).toBeVisible();
  await page.getByLabel("Agency photo").setInputFiles({ name: "sample.png", mimeType: "image/png", buffer: Buffer.from("test") });
  await page.getByLabel(/I have permission/).check();
  await page.getByRole("button", { name: "Upload for review" }).click();
  await expect(page.getByText(/Photo uploaded/)).toBeVisible();
});

test("agency workspace separates local preview people from paid capacity", async ({page}) => {
  const state = await workspace(page);
  const entries = Array.from({length:11}, (_, i) => ({
    id:i+1, display_name:"Preview " + (i+1), status:"review", preview_position:i, revision:1,
    details:{declared_age:30, languages:["English"]}, introduction:"Local illustration", services:[],
  }));
  await page.route("**/api/v1/agency-workspace/", route => route.fulfill({json:{
    agency:{id:1,name:"Example",live:true,account_email:state.email,entries,limit:10,opening_hours:"Weekdays",
      gallery:[{id:"ea38e27a-26ca-4621-9c47-bc3472ac543b",illustrated:true,cover:true,status:"approved"}],
      membership_end:new Date(Date.now()+28*86400000).toISOString()},
    invitations:[],
  }}));
  await page.goto("/dashboard/agency");
  await expect(page.getByRole("timer")).toBeVisible();
  await expect(page.locator(".agency-samples button")).toHaveCount(11);
  await expect(page.getByText("0 of 10 · 11 local previews")).toBeVisible();
  for (const width of [320,390,768,1366]) {
    await page.setViewportSize({width,height:850});
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
  await page.getByLabel("Edit preview Preview 11",{exact:true}).click();
  await expect(page.getByLabel("Display name")).toHaveValue("Preview 11");
  await expect(page.getByText("Save preview")).toBeVisible();
});

test("billing tracks an unresolved debit until activation", async ({page}) => {
  await workspace(page);
  let pending = true;
  await page.route("**/api/v1/billing/me/receipts/**", route => route.fulfill({ json: {
    results: [], prompts: pending ? [{plan:"VIP", amount:"1950.00", currency:"KES",
      submitted_at:"2026-12-01T10:00:00Z", stage:"activation", sandbox:false}] : [],
  }}));
  await page.setViewportSize({width:320, height:720});
  await page.goto("/dashboard?view=billing");
  await expect(page.getByText(/Membership activation is pending/)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  pending = false;
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await expect(page.getByText(/Membership activation is pending/)).toHaveCount(0);
});

test("payment alerts require consent and a saved session, including on a shared phone", async ({ page }) => {
  await workspace(page);
  await page.addInitScript(() => {
    let sub: { endpoint: string; unsubscribe: () => Promise<boolean> } | null = null;
    const pushManager = {
      getSubscription: async () => sub,
      subscribe: async () => {
        sub = { endpoint: "https://web.push.apple.com/testonly-12345", unsubscribe: async () => {
          sub = null;
          document.body.dataset.unsubscribed = "true";
          return true;
        } };
        return sub;
      },
    };
    Object.defineProperty(navigator.serviceWorker, "ready", {
      value: Promise.resolve({ scope: location.origin + "/", pushManager }),
    });
    Notification.requestPermission = async () => document.body.dataset.consent === "yes" ? "granted" : "denied";
  });
  let fail = true;
  const writes: boolean[] = [];
  await page.route("**/api/v1/notifications/device/", route => {
    if (route.request().method() === "GET") return route.fulfill({ json: { key: "test" } });
    writes.push(route.request().postDataJSON().enabled);
    return route.fulfill({ status: fail ? 503 : 204 });
  });
  await page.goto("/dashboard?view=notifications");
  const allow = page.getByRole("button", { name: /Allow payment alerts/ });
  await allow.tap();
  await expect(page.getByText(/Messages are still available/)).toBeVisible();
  expect(writes).toEqual([]);
  await page.evaluate(() => { document.body.dataset.consent = "yes"; });
  await allow.tap();
  await expect(page.locator("body")).toHaveAttribute("data-unsubscribed", "true");
  await expect(page.getByText(/Alerts couldn’t be updated/)).toBeVisible();
  fail = false;
  await allow.tap();
  await page.getByRole("button", { name: /Turn off payment alerts/ }).tap();
  await expect(allow).toBeVisible();
  expect(writes).toEqual([true, true, false]);
  await fits(page);
});

test("reconnection clears a signed-out dashboard", async ({page}) => {
  const state = await workspace(page);
  await page.goto("/dashboard?view=notifications");
  await expect(page.getByText(/don’t have any notifications/)).toBeVisible();
  state.guest = true;
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  await expect(page).toHaveURL(/auth\/login/);
});

test("agency workspace leaves the old account when a shared phone reconnects", async ({ page }) => {
  const state = await workspace(page);
  await page.route("**/api/v1/agency-workspace/", route => route.fulfill({ json: {
    agency: { name: "Original Studio", account_email: state.email, limit: 10, entries: [] }, invitations: [],
  } }));
  await page.goto("/dashboard/agency");
  await expect(page.getByRole("heading", { name: "Original Studio" })).toBeVisible();
  state.email = "second@example.test";
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByText("Original Studio")).toHaveCount(0);
});


for (const scope of ["agency", "profile"]) {
  test("withdraw publication consent for " + scope, async ({ page }) => {
    const state = await workspace(page);
    state.agency = scope === "agency";
    state.profile.publication_consent = !state.agency;
    state.setup.agency_consent = state.agency;
    await page.goto("/dashboard?view=settings");
    await page.getByRole("tab", { name: /account/i }).tap();
    await page.getByText("Withdraw publication consent", { exact: true }).tap();
    expect(state.requests).toHaveLength(0);
    await page.getByRole("button", { name: "Withdraw consent and hide listing" }).tap();
    await expect.poll(() => state.requests.at(-1)).toMatchObject({ path: "safety/withdraw/", body: { scope } });
    await expect(page.getByText("Withdraw publication consent", { exact: true })).toHaveCount(0);
  });
}

test("guest can request removal without disclosing account information", async ({ page }) => {
  const state = await workspace(page);
  state.guest = true;
  await page.goto("/safety");
  await page.getByRole("button", { name: "Request help or removal" }).tap();
  const dialog = page.getByRole("dialog", { name: "Request help or removal" });
  await dialog.getByLabel("Reason").selectOption("withdraw");
  await dialog.getByLabel(/Listing name/).fill("Example listing");
  await dialog.getByRole("button", { name: "Send report" }).tap();
  await expect(dialog.getByRole("status")).toBeVisible();
  expect(state.requests.at(-1)).toMatchObject({ path: "safety/report/", body: { reason: "withdraw", details: "Example listing" } });
  expect(await dialog.evaluate(node => node.scrollWidth <= node.clientWidth)).toBeTruthy();
});
