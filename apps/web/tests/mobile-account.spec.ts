import { expect, test, type Page } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, serviceWorkers: "block" });
test.setTimeout(90_000);

async function accountApi(page: Page) {
  const state = {
    email: "member@example.test", confirmed: false, age: false, identity: false,
    photos: true, videos: true,
    guest: false, google: false, failed: "", agency: false, step: 4, consent: false, sharing: false,
    agencyCity: "", submitted: false,
    capacity: null as null | { id: number; requested_limit: number; status: string; quoted_amount: string | null; currency: string },
    selectedPlan: null as null | { plan: string; country: string; days: number },
    requests: [] as { path: string; body: Record<string, unknown> }[],
  };
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.slice("/api/v1/".length);
    const date = "2026-12-01T00:00:00Z";
    if (request.method() !== "GET") {
      expect(request.headers()["x-csrftoken"]).toBe("test");
      state.requests.push({ path, body: request.postDataJSON() });
    }
    if (state.failed === path) return route.fulfill({ status: 503, json: { detail: "Try again later." } });
    if (path === "auth/session/") return route.fulfill({ json: {
      account: state.guest ? null : { email: state.email, email_verified_at: state.confirmed ? date : null },
      google_available: state.google, csrf_token: "test",
    } });
    if (path === "auth/google/prepare/") return route.fulfill({ json: { client_id: "test", nonce: "test" } });
    if (path === "auth/onboarding/" && state.agency && request.method() === "PUT") {
      const data = request.postDataJSON();
      state.step = data.capacity_action ? 5 : data.step;
      if (data.capacity_action?.action === "request") state.capacity = {
        id: 7, requested_limit: data.capacity_action.requested_limit, status: "requested", quoted_amount: null, currency: "",
      };
      if (data.capacity_action?.action === "close") state.capacity = null;
      state.selectedPlan = data.selection ?? state.selectedPlan;
      state.submitted ||= data.submit_agency === true;
    }
    if (path === "auth/onboarding/") return route.fulfill({ json: {
      preferred_name: "Sky Rose", agency_city: state.agencyCity, selected_plan: state.selectedPlan, capacity: state.capacity,
      agency_listing: state.submitted ? { id: 1, status: "pending" } : null,
      country: "KE", step: state.step, kind: state.agency ? "organisation" : "individual", agency_name: "Studio",
      agency_website: "", agency_description: "", agency_consent: state.consent,
      ...(request.method() === "PUT" ? request.postDataJSON() : {}),
    } });
    if (path === "agency-workspace/") return route.fulfill({ json: {
      invitations: [], agency: state.submitted ? {
        id: 1, name: "Studio", country: "KE", entries: [], limit: 10, consent: true, default_contact: "agency",
        contact_phone: "+254712345678", capacity: state.capacity,
      } : null,
    } });
    if (path === "profile/me/") return route.fulfill({ json: state.agency ? null : {
      id: "draft", display_name: "Private draft", services: [], meeting_preferences: [], nearby_areas: [],
      age_verified_at: state.age ? date : null, identity_verified_at: state.identity ? date : null,
      photo_uploads_enabled: state.photos, video_uploads_enabled: state.videos, moderation_status: "draft", publication_consent: state.consent,
      contact_phone: "+254700000000", share_contact: state.sharing && request.method() === "GET", paused: true,
      gender: "woman", declared_age: 30, orientation: "Prefer not to say",
      ...(request.method() === "PUT" ? request.postDataJSON() : {}),
    } });
    // Agency fixtures use a real catalog city. Keep it available when the client refreshes.
    if (path === "location-catalog/" && state.agencyCity) return route.continue();
    if (path === "location-catalog/") return route.fulfill({ json: { countries: [{ code: "KE", name: "Kenya", calling_code: "+254" }], cities: [], areas: [] } });
    if (path === "auth/verify/resend/" || path === "auth/password/forgot/") return route.fulfill({ status: 204 });
    return route.fulfill({ json: [] });
  });
  return state;
}

async function fits(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
}

test("email access is direct and validates independent signup choices", async ({ page }) => {
  const state = await accountApi(page);
  state.guest = true;
  const catalogRequests: string[] = [];
  page.on("request", (request) => {
    if (request.url().endsWith("/api/v1/location-catalog/")) catalogRequests.push(request.url());
  });
  await page.goto("/auth/register");
  await expect(page.getByLabel("Email address")).toBeVisible();
  await expect(page.locator(".account-map, .mobile-tabs, .auth-google")).toHaveCount(0);
  await page.getByRole("button", { name: "Show password" }).tap();
  await expect(page.locator("#auth-password")).toHaveAttribute("type", "text");
  await page.getByRole("button", { name: "Create account" }).tap();
  await expect(page.locator("#name-error")).toBeVisible();
  await expect(page.locator("#email-error")).toBeVisible();
  await expect(page.locator("#adult-error")).toBeVisible();
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await expect(page.locator("#adult-error")).toHaveCount(0);
  await expect(page.locator("#terms-error")).toBeVisible();
  await page.setViewportSize({ width: 320, height: 600 });
  await fits(page);
  expect(catalogRequests).toEqual([]);
  expect(state.requests).toEqual([]);
});

test("login retry and recovery handle service errors and incomplete links", async ({ page }) => {
  const state = await accountApi(page);
  state.guest = true;
  state.failed = "auth/session/";
  await page.goto("/auth/login");
  const retry = page.locator(".auth-retry button");
  await expect(retry).toBeVisible();
  state.failed = "";
  await retry.tap();
  await expect(page.locator(".auth-retry")).toHaveCount(0);
  await page.getByRole("link", { name: "Forgot password?" }).tap();
  await page.waitForURL("**/auth/forgot-password");
  await expect(page.getByRole("heading", { name: "Forgot your password?" })).toBeVisible();
  await page.getByLabel("Email address").fill(state.email);
  await page.getByRole("button", { name: "Send reset link" }).tap();
  await expect(page.getByText(/If an eligible account exists/)).toBeVisible();
  await page.goto("/auth/reset-password");
  await expect(page.getByRole("link", { name: "Request a new link" })).toHaveAttribute("href", "/auth/forgot-password");
  await expect(page.locator("#auth-password")).toHaveCount(0);
  await page.goto("/auth/verify");
  await expect(page.getByRole("link", { name: "Check email status in account" })).toHaveAttribute("href", "/dashboard");
  expect(state.requests).toEqual([{ path: "auth/password/forgot/", body: { email: state.email } }]);
});

test("checking verification keeps edits and respects each video gate", async ({ page }) => {
  const state = await accountApi(page);
  state.failed = "auth/onboarding/";
  await page.goto("/onboarding");
  const retry = page.getByRole("button", { name: "Retry", exact: true });
  await expect(retry).toBeVisible();
  state.failed = "";
  await retry.tap();
  const checks = page.getByRole("region", { name: "Verification" });
  const refresh = checks.getByRole("button", { name: "Check again" });
  await checks.getByRole("button", { name: "Resend confirmation email" }).tap();
  await expect(checks.getByRole("status")).toContainText("requested");
  const consent = page.getByRole("checkbox", { name: /agree to publish/ });
  await expect(consent).not.toBeChecked();
  await expect(page.getByRole("checkbox", { name: /Show my number/ })).not.toBeChecked();
  await consent.check();
  const field = page.getByLabel("Public contact email (optional)");
  await field.fill("public@example.test");
  state.failed = "profile/me/";
  await refresh.tap();
  await expect(checks.getByRole("alert")).toContainText("Try again later");
  state.failed = "";
  state.confirmed = true;
  state.age = true;
  await refresh.tap();
  await expect(checks.getByText("Confirmed")).toBeVisible();
  await expect(checks.getByText("Pending verification")).toHaveCount(1);
  const video = page.getByRole("button", { name: "Choose videos" });
  await page.getByRole("checkbox", { name: /I appear alone/ }).check();
  await expect(video).toBeDisabled();
  state.identity = true;
  await refresh.tap();
  await expect(video).toBeEnabled();
  const main = page.getByRole("button", { name: "Choose main image" });
  state.photos = false;
  await refresh.tap();
  await expect(page.getByText("Photo uploads are paused.")).toBeVisible();
  await expect(main).toHaveCount(0);
  await expect(video).toBeEnabled();
  state.photos = true;
  state.videos = false;
  await refresh.tap();
  await expect(page.getByText("Video uploads are paused.")).toBeVisible();
  await expect(main).toBeEnabled();
  await expect(video).toHaveCount(0);
  await expect(consent).toBeChecked();
  await expect(field).toHaveValue("public@example.test");
  await page.setViewportSize({ width: 320, height: 650 });
  await fits(page);
  state.email = "different@example.test";
  await page.getByRole("button", { name: "Save and exit" }).tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("session changed");
  expect(state.requests.map(({ path }) => path)).toEqual(["auth/verify/resend/"]);
});

test("agency pricing stays monthly when individual durations change", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/pricing");
  const agency = page.getByRole("region", { name: "Agency plans" });
  for (const duration of ["7 days", "15 days", "30 days"]) {
    await page.getByRole("button", { name: duration, exact: true }).tap();
    await expect(agency.getByRole("article")).toHaveCount(1);
    await expect(agency).toContainText("KES 9,500");
    await expect(agency).toContainText("30 days");
    await expect(agency).toContainText("More than 10 escorts?");
    await expect(agency.getByRole("link", { name: "Select Agency Diamond" })).toHaveAttribute("href", "/checkout?plan=agency-diamond&country=KE&days=30");
  }
  await fits(page);
});

test("agency checkout uses agency contact and adds people without invitations", async ({ page }) => {
  const state = await accountApi(page);
  state.agency = true;
  state.submitted = true;
  const agency = {
    name: "Studio", country: "KE", entries: [] as Record<string, unknown>[], limit: 10, consent: true,
    default_contact: "agency", contact_phone: "+254712345678", instructions_requested: false,
  };
  await page.route("**/api/v1/agency-workspace/", async (route) => {
    if (route.request().method() === "POST") {
      expect(route.request().headers()["x-csrftoken"]).toBe("test");
      const body = route.request().postDataJSON();
      if (body.action === "default_contact") agency.default_contact = body.contact_source;
      else if (body.action === "instructions") agency.instructions_requested = true;
      else if (body.action === "add") agency.entries.push({
        ...body, id: agency.entries.length + 1, status: "review", revision: 1,
        contact_phone: body.contact_source === "agency" ? agency.contact_phone : body.contact_phone,
      });
      else if (body.action === "edit") Object.assign(agency.entries[0], body);
      else if (body.action === "remove") agency.entries = agency.entries.filter((row) => row.id !== body.entry_id);
      else throw Error("Unexpected workspace action");
    }
    return route.fulfill({ json: { agency, invitations: [] } });
  });
  await page.setViewportSize({ width: 320, height: 720 });
  await page.goto("/checkout?plan=agency-diamond&country=KE&days=30");
  await expect(page.getByRole("heading", { name: "Agency checkout" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Request payment instructions" })).toHaveCount(0);
  await page.getByRole("button", { name: "Pay now" }).tap();
  await expect(page).not.toHaveURL(/step=payment/);
  await expect(page.getByText("PayPal")).toHaveCount(0);
  for (const name of ["M-Pesa STK Push", "M-Pesa Till", "Bank PayBill", "Offline payment"]) {
    await expect(page.getByRole("button", { name })).toBeDisabled();
  }
  await fits(page);
  await page.getByRole("link", { name: "Go to workspace" }).tap();
  await expect(page.getByText("Invite escort")).toHaveCount(0);
  await page.getByRole("button", { name: "Add person" }).tap();
  await page.getByLabel("Display name").fill("Member A");
  await page.getByText("Profile details", { exact: true }).tap();
  await page.getByLabel("Age", { exact: true }).fill("28");
  await page.getByLabel("Languages").fill("English, Swahili");
  await page.getByText("Services & availability").tap();
  await page.getByLabel("Incall").check();
  await page.getByLabel("Evenings").check();
  await page.getByRole("checkbox", { name: /permission to publish/ }).check();
  await fits(page);
  await page.getByRole("button", { name: "Save for review" }).tap();
  await expect(page.getByText("Agency · +254712345678")).toBeVisible();
  expect(agency.entries[0]).toMatchObject({contact_source:"agency",contact_phone:agency.contact_phone});
  expect(agency.entries[0].details).toMatchObject({ declared_age: 28, show_age: false, languages: ["English", "Swahili"],
    meeting_preferences: ["incall"], availability: ["evenings"] });
  await page.getByRole("button", { name: "Add person" }).tap();
  await page.getByLabel("Display name").fill("Member B");
  await expect(page.getByLabel("Individual phone number")).toHaveCount(0);
  await page.getByRole("checkbox", { name: /permission to publish/ }).check();
  await page.getByRole("button", { name: "Save for review" }).tap();
  await expect(page.getByText("Agency · +254712345678")).toHaveCount(2);
  const search = page.getByRole("searchbox", { name: "Search roster" });
  await search.fill("member b");
  await expect(page.getByText("Member A", { exact: true })).toHaveCount(0);
  await expect(page.getByText("Member B", { exact: true })).toBeVisible();
  await page.getByLabel("Filter by status").selectOption("active");
  await page.getByRole("button", { name: "Clear filters" }).tap();
  await expect(page.getByText("Member A", { exact: true })).toBeVisible();
  await fits(page);
  await page.getByRole("button", { name: "Edit", exact: true }).first().tap();
  await page.getByLabel("Display name").fill("Member C");
  await page.getByRole("checkbox", { name: /permission to publish/ }).check();
  await page.getByRole("button", { name: "Save for review" }).tap();
  await expect(page.getByText("Member C")).toBeVisible();
  await page.getByRole("button", { name: "Remove", exact: true }).first().tap();
  await page.getByRole("button", { name: "Confirm removal" }).tap();
  await expect(page.getByText("Member C")).toHaveCount(0);
  await fits(page);
});

test("agency checkout supports enabled payment methods and pending verification", async ({ page }) => {
  const state = await accountApi(page);
  state.agency = true;
  state.submitted = true;
  let tillEnabled = false;
  let pending = false;
  await page.route("**/api/v1/billing/me/mpesa-till/**", (route) => {
    if (route.request().method() === "POST") {
      expect(route.request().postDataJSON()).toMatchObject({ plan: "agency-diamond", amount: "9500.00", till: "123456" });
      pending = true;
      return route.fulfill({ json: { reference: "TESTPAYMENT" } });
    }
    return route.fulfill({ json: {
      pending_reference: pending ? "TESTPAYMENT" : undefined,
      method: tillEnabled ? { amount: "9500.00", currency: "KES", till: "123456" } : null,
      absa: { amount: "9500.00", currency: "KES", absa_account: "00123456789", absa_beneficiary: "Test Only Ltd" },
      paybill: { amount: "9500.00", currency: "KES", paybill: "303030", account: "CXMN#" },
    } });
  });
  await page.goto("/checkout?plan=agency-diamond&country=KE&days=30");
  await page.getByRole("button", { name: "Pay now" }).tap();
  await page.getByRole("button", { name: "Absa transfer" }).tap();
  await expect(page.getByText("00123456789", { exact: true })).toBeVisible();
  await expect(page.getByText("Test Only Ltd", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Payment reference")).toBeVisible();
  await fits(page);
  await page.getByRole("button", { name: "Change", exact: true }).tap();
  await page.getByRole("button", { name: "Bank PayBill" }).tap();
  await expect(page.getByText("PayBill business number")).toBeVisible();
  await expect(page.getByText("Account shortcode", { exact: true })).toBeVisible();
  await expect(page.getByText("CXMN#", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Copy Account shortcode" })).toBeVisible();
  await page.getByRole("button", { name: "Change", exact: true }).tap();
  await expect(page.getByRole("button", { name: "M-Pesa Till" })).toBeDisabled();
  tillEnabled = true;
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await page.getByRole("button", { name: "M-Pesa Till" }).tap();
  await page.getByLabel("M-Pesa transaction code").fill("TESTPAYMENT");
  await page.getByRole("button", { name: "Send transaction code" }).tap();
  await expect(page.getByText("Payment awaiting verification")).toBeVisible();
  await page.goto("/checkout?plan=agency-diamond&country=KE&days=30");
  await expect(page.getByText("Payment awaiting verification")).toBeVisible();
  await expect(page.getByRole("button", { name: "Pay now" })).toHaveCount(0);
  await fits(page);
});

test("agency workspace requests a custom quote for a larger total", async ({ page }) => {
  await accountApi(page);
  let requestBody;
  await page.route("**/api/v1/agency-workspace/", async (route) => {
    const action = route.request().method() === "POST";
    if (action) requestBody = route.request().postDataJSON();
    await route.fulfill({ json: {
      invitations: [], agency: {
        name: "Studio", entries: [], limit: 10, consent: true,
        capacity: action ? { id: 5, requested_limit: 14, status: "requested" } : null,
      },
    } });
  });
  await page.goto("/dashboard/agency");
  await page.getByText("Extra places", { exact: true }).tap();
  const total = page.getByLabel("Requested total places");
  await expect(total).toHaveAttribute("min", "11");
  await total.fill("14");
  await page.getByRole("button", { name: "Request more places" }).tap();
  await expect(page.getByText("Waiting for a quote", { exact: false })).toBeVisible();
  expect(requestBody).toEqual({ action: "request", requested_limit: 14 });
  await fits(page);
});

test("agency pricing requests, restores and refreshes a private quote before publication", async ({ page, request }) => {
  const state = await accountApi(page);
  state.agency = true;
  state.step = 5;
  const catalog = await (await request.get("/api/v1/location-catalog/")).json();
  state.agencyCity = catalog.cities.find((city: { country: string }) => city.country === "KE").id;
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/onboarding");
  const size = page.getByLabel("Total escorts");
  const send = page.getByRole("button", { name: "Request quote" });
  const next = page.getByRole("button", { name: "Continue", exact: true });
  for (const value of ["10", "12.5", "32768"]) {
    await size.fill(value);
    await expect(send).toBeDisabled();
    await expect(next).toBeDisabled();
  }
  await size.fill("16");
  await expect(next).toBeDisabled();
  await fits(page);
  state.failed = "auth/onboarding/";
  await send.tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("Try again later");
  await expect(size).toHaveValue("16");
  state.failed = "";
  await send.tap();
  await expect(page.getByText(/Quote requested/)).toBeVisible();
  await expect(page.getByText("Step 6 of 7")).toBeVisible();
  expect(state.requests.at(-1)?.body).toEqual({
    selection: { plan: "agency-diamond", country: "KE", days: 30 },
    capacity_action: { action: "request", requested_limit: 16 },
  });
  await page.reload();
  await expect(page.getByText("16 escorts")).toBeVisible();
  await page.getByRole("button", { name: "Cancel request" }).tap();
  await expect(size).toBeVisible();
  await size.fill("18");
  await send.tap();
  await expect(page.getByText("18 escorts")).toBeVisible();
  state.capacity = { id: 7, requested_limit: 18, status: "quoted", currency: "KES", quoted_amount: "1200.00" };
  await page.getByRole("button", { name: "Check status" }).tap();
  await expect(page.getByText(/KES 1,200 extra/)).toBeVisible();
  await fits(page);
  await next.tap();
  await expect(page.getByText("Step 7 of 7")).toBeVisible();
  await expect(page.getByText(/KES 1,200 extra/)).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /agree to publish/ })).not.toBeChecked();
  expect(state.submitted).toBe(false);
});

test("agency pricing precedes publication on resume and keeps email and consent independent", async ({ page, request }) => {
  const state = await accountApi(page);
  state.agency = true;
  const catalog = await (await request.get("/api/v1/location-catalog/")).json();
  state.agencyCity = catalog.cities.find((city: { country: string }) => city.country === "KE").id;
  const selection = { plan: "agency-diamond", country: "KE", days: 30 };
  await page.goto("/onboarding");
  await expect(page.getByText("Step 6 of 7")).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /agree to publish/ })).toHaveCount(0);
  await expect(page.getByText("More than 10 escorts?")).toBeVisible();
  const next = page.getByRole("button", { name: "Continue", exact: true });
  await expect(next).toBeDisabled();
  await page.getByRole("radio", { name: "Agency Diamond KES 9,500" }).check();
  await fits(page);
  await next.tap();
  await expect(page.getByText("Step 7 of 7")).toBeVisible();
  expect(state.requests[0].body).toMatchObject({ step: 4, selection });
  expect(state.requests[0].body).not.toHaveProperty("submit_agency");
  await page.reload();
  await expect(page.getByText("Step 7 of 7")).toBeVisible();
  await expect(page.getByRole("region", { name: "Agency listing preview" })).toContainText("KES 9,500 for 30 days");
  const submit = page.getByRole("button", { name: "Submit for review" });
  await submit.tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("Confirm your email");
  state.confirmed = true;
  await page.getByRole("button", { name: "Check again" }).tap();
  await expect(page.getByText("Confirmed", { exact: true })).toBeVisible();
  await submit.tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("Give publication consent");
  expect(state.requests).toHaveLength(1);
  await page.getByRole("checkbox", { name: /agree to publish/ }).check();
  state.failed = "auth/onboarding/";
  await submit.tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("Try again later");
  state.failed = "";
  await submit.tap();
  await expect(page).toHaveURL(/checkout.*agency-diamond.*days=30/);
  await expect(page.getByRole("link", { name: "Go to workspace" })).toBeVisible();
  expect(state.requests.at(-1)?.body).toMatchObject({ step: 4, submit_agency: true, agency_consent: true, selection });
  await fits(page);
});

test("dashboard links directly to checks and preserves saved consent", async ({ page }) => {
  const state = await accountApi(page);
  state.consent = true;
  await page.goto("/dashboard");
  await page.getByRole("link", { name: /Account checks/ }).tap();
  await expect(page).toHaveURL(/#verification$/);
  const panel = page.locator("#verification");
  await expect(panel.getByText("Publication consent")).toBeVisible();
  await expect(panel.getByText("Listing review")).toBeVisible();
  state.confirmed = true;
  await panel.getByRole("button", { name: "Check again" }).tap();
  await expect(panel.getByText("Confirmed", { exact: true })).toHaveCount(2);
  await fits(page);
  await page.goto("/onboarding");
  await expect(page.getByRole("checkbox", { name: /agree to publish/ })).toBeChecked();
});


test("Google sign-in is direct and signup requires both declarations", async ({ page }) => {
  const state = await accountApi(page);
  state.guest = state.google = true;
  await page.route("https://accounts.google.com/gsi/client", (route) => route.fulfill({
    contentType: "application/javascript",
    body: `window.google = {accounts:{id:{initialize() {}, renderButton(element, options) {
      const button = document.createElement("button");
      button.textContent = options.text === "signup_with" ? "Sign up with Google" : "Sign in with Google";
      element.append(button);
    }}}};`,
  }));
  await page.goto("/auth/login");
  await expect(page.getByRole("button", { name: "Sign in with Google" })).toBeEnabled();
  await expect(page.locator(".auth-last-used")).toHaveCount(0);
  await expect(page.getByLabel("Email address")).toHaveCount(0);
  await page.getByRole("button", { name: "Use email instead" }).tap();
  await expect(page.locator(".auth-google")).toHaveCount(0);
  await expect(page.getByLabel("Email address")).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toHaveCSS("background-color", "rgb(255, 255, 255)");
  expect(state.requests).toEqual([{ path: "auth/google/prepare/", body: {
    register: false, adult_policy: false, terms_accepted: false,
  } }]);
  await page.getByRole("link", { name: "Create an account" }).tap();
  const provider = page.getByRole("button", { name: "Sign up with Google" });
  await expect(provider).toBeDisabled();
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await expect(provider).toBeDisabled();
  expect(state.requests).toHaveLength(1);
  await page.getByRole("button", { name: "Use email instead" }).tap();
  await expect(provider).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: /at least 18/ })).toBeChecked();
  await page.getByLabel("Email address").fill(state.email);
  await page.getByLabel("Password", { exact: true }).fill("test-input");
  const create = page.getByRole("button", { name: "Create account", exact: true });
  await expect(create).toHaveCSS("background-color", "rgb(255, 255, 255)");
  await create.tap();
  await expect(page.locator("#terms-error")).toBeVisible();
  expect(state.requests).toHaveLength(1);
  await page.getByRole("button", { name: "Use Google instead" }).tap();
  await expect(provider).toBeDisabled();
  await page.getByRole("checkbox", { name: /Terms of Use/ }).check();
  await expect(provider).toBeEnabled();
  await expect(page.getByLabel("Email address")).toHaveCount(0);
  expect(state.requests[1]).toEqual({ path: "auth/google/prepare/", body: {
    register: true, adult_policy: true, terms_accepted: true,
  } });
  await page.getByRole("checkbox", { name: /at least 18/ }).uncheck();
  await expect(provider).toBeDisabled();
  expect(state.requests).toHaveLength(2);
  await page.getByRole("button", { name: "Use email instead" }).tap();
  await expect(page.getByLabel("Email address")).toHaveValue(state.email);
  await expect(page.getByLabel("Password", { exact: true })).toHaveValue("");
  await expect(page.getByRole("checkbox", { name: /Terms of Use/ })).toBeChecked();
  await page.getByLabel("Password", { exact: true }).fill("test-input");
  await create.tap();
  await expect(page.locator("#adult-error")).toBeVisible();
  expect(state.requests).toHaveLength(2);
  await page.getByRole("checkbox", { name: /at least 18/ }).check();
  await page.getByLabel("Public username").fill("Sky Rose");
  await create.tap();
  await expect(page).toHaveURL("/onboarding");
  expect(state.requests[2]).toMatchObject({ path: "auth/register/", body: {
    adult_policy: true, terms_accepted: true, email: state.email, display_name: "Sky Rose",
  } });
});

test("small screens keep the seven steps accessible and save the selected listing type", async ({ page }) => {
  const state = await accountApi(page);
  state.step = 0;
  await page.setViewportSize({ width: 320, height: 630 });
  await page.goto("/onboarding");
  await expect(page.getByRole("navigation", { name: "Onboarding progress" }).getByRole("listitem")).toHaveCount(7);
  await fits(page);
  await page.getByText("Confirm your email before review").tap();
  await expect(page.getByRole("button", { name: "Resend confirmation email" })).toBeVisible();
  await fits(page);
  await page.getByRole("radio", { name: "My agency or studio" }).check();
  await page.getByRole("button", { name: "Continue", exact: true }).tap();
  await expect(page.getByText("Previous step saved")).toBeVisible();
  expect(state.requests[0]).toMatchObject({ path: "auth/onboarding/", body: { kind: "organisation", step: 6 } });
  await fits(page);
  await page.getByRole("button", { name: "Back", exact: true }).tap();
  await expect(page.getByRole("radio", { name: "My agency or studio" })).toBeChecked();
});

test("a replacement number does not inherit the previous sharing permission", async ({ page }) => {
  const state = await accountApi(page);
  state.confirmed = state.sharing = true;
  await page.goto("/onboarding");
  const share = page.getByRole("checkbox", { name: /Show my number/ });
  await expect(share).toBeChecked();
  const progress = page.getByRole("navigation", { name: "Onboarding progress" });
  await progress.getByRole("button", { name: "Country & WhatsApp" }).tap();
  await page.getByRole("textbox", { name: /WhatsApp number/ }).fill("711111111");
  await page.getByRole("button", { name: "Continue", exact: true }).tap();
  await expect(page.getByRole("heading", { name: "Basic information" })).toBeVisible();
  await progress.getByRole("button", { name: "Publication" }).tap();
  await expect(share).not.toBeChecked();
  expect(state.requests[0].body).toMatchObject({ contact_phone: "711111111" });
});

test("signed-in access retains the account screen on failed sign out", async ({ page }) => {
  const state = await accountApi(page);
  state.failed = "auth/logout/";
  await page.goto("/auth/login");
  await page.getByRole("button", { name: "Sign out" }).tap();
  await expect(page.getByText("Try again later.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Open account" })).toHaveAttribute("href", "/dashboard");
  await expect(page.getByLabel("Email address")).toHaveCount(0);
});

test("default to the last successful method and keep failed attempts out of the hint", async ({ page }) => {
  const state = await accountApi(page);
  state.guest = state.google = true;
  await page.route("https://accounts.google.com/gsi/client", (route) => route.fulfill({
    contentType: "application/javascript",
    body: `let config;
      window.google = {accounts:{id:{initialize(options) { config = options; }, renderButton(el, options) {
        if (options.size !== "large" || options.type !== "standard" || options.logo_alignment !== "center" || options.width < 200 ||
            !config.use_fedcm_for_button || config.auto_select) throw Error("Personalized sign-in unavailable");
        const button = document.createElement("button");
        button.textContent = "Sign in with Google";
        button.onclick = () => config.callback({ credential: "fixture" });
        el.append(button);
      }}}};`,
  }));
  let allow = false;
  await page.route("**/api/v1/auth/google/credential/", (route) => allow
    ? route.fulfill({ json: { next: "/onboarding" } })
    : route.fulfill({ status: 400, json: { reason: "failed" } }));
  await page.goto("/auth/login");
  const google = page.getByRole("button", { name: "Sign in with Google" });
  await google.tap();
  await expect(page.getByText("Try Google again")).toBeVisible();
  await page.reload();
  await expect(google).toBeEnabled();
  await expect(page.locator(".auth-last-used")).toHaveCount(0);
  allow = true;
  await google.tap();
  await expect(page).toHaveURL("/onboarding");
  await page.goto("/auth/login");
  await expect(page.getByText("Last used on this browser")).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem("directory-access-method"))).toBe("google");
  await page.getByRole("button", { name: "Use email instead" }).tap();
  await expect(google).toHaveCount(0);
  await expect(page.locator(".auth-last-used")).toHaveCount(0);
  await page.getByLabel("Email address").fill(state.email);
  state.guest = false;
  await page.getByLabel("Password", { exact: true }).fill("test-input");
  await page.getByRole("button", { name: "Sign in", exact: true }).tap();
  await expect.poll(() => state.requests.some(({ path }) => path === "auth/login/")).toBeTruthy();
  await expect(page).toHaveURL("/dashboard");
  state.guest = true;
  await page.goto("/auth/login");
  await expect(page.getByLabel("Email address")).toBeVisible();
  await expect(google).toHaveCount(0);
  await expect(page.locator(".auth-last-used")).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem("directory-access-method"))).toBe("email");
  await page.getByRole("button", { name: "Use Google instead" }).tap();
  await expect(google).toBeEnabled();
  await expect(page.getByLabel("Email address")).toHaveCount(0);
  await expect(page.locator(".auth-last-used")).toHaveCount(0);
});

test("agency media keeps uploads per person, gates video and sends consent for review", async ({ page }) => {
  const state = await accountApi(page);
  let verified = false;
  await page.route("**/api/v1/agency-workspace/", (route) => route.fulfill({ json: {
    agency: { name: "Studio", account_email: state.email, photo_uploads_enabled: state.photos, video_uploads_enabled: state.videos, confirmed: true, limit: 10,
      entries: [{ id: 5, display_name: "Member", status: "review", age_verified: verified, identity_verified: verified },
        { id: 6, profile__display_name: "Linked", status: "active" }] }, invitations: [],
  } }));
  const image = Buffer.from(await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 96;
    return canvas.toDataURL().split(",")[1];
  }), "base64");
  const uploads: string[] = [];
  await page.route("**/api/v1/agency-workspace/5/**", (route) => {
    const req = route.request();
    if (req.url().endsWith("/photos/p1/")) {
      if (req.method() === "DELETE") return route.fulfill({ status: 204 });
      return route.fulfill({ body: image, contentType: "image/png" });
    }
    if (req.method() === "GET") return route.fulfill({ json: [] });
    expect(req.headers()["x-csrftoken"]).toBe("test");
    expect(req.postDataBuffer()!.toString("latin1")).toContain('name="consent"');
    uploads.push(new URL(req.url()).pathname);
    return route.fulfill({ status: 201, json: req.url().endsWith("/photos/") ?
      { id: "p1", kind: "main", status: "pending" } : { id: "v1", title: "Clip", status: "pending" } });
  });
  await page.setViewportSize({ width: 320, height: 720 });
  await page.goto("/dashboard/agency");
  await expect(page.getByRole("link", { name: "Roster", exact: true })).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("link", { name: "Edit agency" })).toHaveAttribute("href", "/dashboard?view=settings");
  await page.getByRole("button", { name: "Photos & videos" }).tap();
  await expect(page.getByRole("button", { name: "Choose videos" })).toBeDisabled();
  await page.getByRole("button", { name: "Choose main image" }).tap();
  await expect(page.getByText(/Check the media consent/)).toBeVisible();
  await page.getByRole("checkbox", { name: /Only this adult/ }).check();
  await page.locator('input[aria-label="Choose main image"]').setInputFiles({ name: "test.png", mimeType: "image/png", buffer: image });
  await page.getByRole("button", { name: "Use this crop" }).tap();
  await expect(page.getByText(/Photo 1 · Pending review/)).toBeVisible();
  await fits(page);
  await page.getByRole("button", { name: "Remove" }).tap();
  await expect(page.getByText("Media removed.")).toBeVisible();
  verified = true;
  state.photos = false;
  state.videos = false;
  await page.getByRole("button", { name: "Refresh status" }).tap();
  await expect(page.getByText("New media uploads are paused.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Choose photos" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Choose videos" })).toHaveCount(0);
  state.videos = true;
  await page.getByRole("button", { name: "Refresh status" }).tap();
  await expect(page.getByText("Photo uploads are paused.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Choose videos" })).toBeEnabled();
  await page.getByRole("checkbox", { name: /Only this adult/ }).check();
  await page.locator('input[aria-label="Choose videos"]').setInputFiles({ name: "clip.mp4", mimeType: "video/mp4", buffer: Buffer.from("clip") });
  await expect(page.getByText(/Clip · Pending review/)).toBeVisible();
  expect(uploads).toEqual(["/api/v1/agency-workspace/5/photos/", "/api/v1/agency-workspace/5/videos/"]);
  await fits(page);
});

test("individual checkout refreshes offline methods and confirms in place", async ({ page }) => {
  await accountApi(page);
  let enabled = false;
  let pending = false;
  let confirmed = false;
  const offline = { amount: "1950.00", currency: "KES", offline: "Use the local test desk" };
  await page.route("**/api/v1/billing/me/mpesa-till/**", (route) => {
    if (route.request().method() === "POST") {
      expect(route.request().postDataJSON()).toMatchObject({ ...offline, reference: "OFFTEST123" });
      pending = true;
      return route.fulfill({ json: { reference: "OFFTEST123" } });
    }
    return route.fulfill({ json: { method: null, offline: enabled ? offline : undefined,
      pending_reference: pending && !confirmed ? "OFFTEST123" : undefined,
      confirmed_reference: confirmed ? "OFFTEST123" : undefined } });
  });
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/checkout?plan=vip&country=KE&days=15");
  const option = page.getByRole("button", { name: "Offline payment" });
  await expect(option).toBeDisabled();
  enabled = true;
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await option.tap();
  await expect(page.getByText(offline.offline)).toBeVisible();
  await page.getByLabel("Payment reference").fill("OFFTEST123");
  await page.getByRole("button", { name: "Submit reference" }).tap();
  await expect(page.getByText("Payment awaiting verification")).toBeVisible();
  confirmed = true;
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(page.getByText(/Payment confirmed/)).toBeVisible();
  await fits(page);
});

for (const agency of [true, false]) {
  test(`mobile STK confirmation for ${agency ? "agency" : "individual"}`, async ({ page }) => {
    const state = await accountApi(page);
    state.agency = agency;
    state.submitted = true;
    const amount = agency ? "9500.00" : "1950.00";
    let stage = "";
    await page.route("**/api/v1/billing/me/mpesa-till/**", (route) => route.fulfill({
      json: { method: null, stk: { currency: "KES", amount }, sandbox: true, stk_status: stage },
    }));
    await page.route("**/api/v1/billing/me/stk/", (route) => {
      expect(route.request().postDataJSON()).toMatchObject({ amount, phone: "254712000000" });
      stage = "pending";
      return route.fulfill({ json: { status: stage } });
    });
    await page.setViewportSize({ width: 320, height: 720 });
    await page.goto(agency ? "/checkout?plan=agency-diamond&country=KE&days=30" : "/checkout?plan=vip&country=KE&days=15");
    if (agency) await page.getByRole("button", { name: "Pay now" }).tap();
    await page.getByRole("button", { name: /M-Pesa STK Push/ }).tap();
    await page.getByLabel("Sandbox phone number").fill(agency ? "+254712000000" : "0712000000");
    await page.getByRole("button", { name: "Send test prompt" }).tap();
    await expect(page.getByText(/Check your phone/)).toBeVisible();
    stage = "confirmed";
    await page.evaluate(() => window.dispatchEvent(new Event("focus")));
    await expect(page.getByText(/Sandbox payment confirmed/)).toBeVisible();
    await fits(page);
  });
}

test("local preview media replaces an approved photo and video through review", async ({page}) => {
  const state = await accountApi(page);
  const entries = Array.from({length:11}, (_, i) => ({
    id:i+1, display_name:"Preview " + (i+1), status:"review", preview_position:i, revision:1,
  }));
  await page.route("**/api/v1/agency-workspace/", route => route.fulfill({json:{
    agency:{name:"Example",account_email:state.email,entries,limit:10,local_media:true,
      confirmed:true, photo_uploads_enabled:true, video_uploads_enabled:true}, invitations:[],
  }}));
  const image = Buffer.from(await page.evaluate(() => document.createElement("canvas").toDataURL().split(",")[1]),"base64");
  const submitted:string[] = [];
  await page.route("**/api/v1/agency-workspace/11/**", async route => {
    const req = route.request();
    if (req.url().endsWith("/original/")) return route.fulfill({body:image,contentType:"image/png"});
    const data = req.url().endsWith("/photos/") ? {kind:"main"} : {title:"Test video"};
    if (req.method()==="GET") return route.fulfill({json:[{...data,id:"original",status:"approved"}]});
    expect(req.postDataBuffer()!.toString("latin1")).toContain('name="replaces"\r\n\r\noriginal');
    submitted.push(new URL(req.url()).pathname);
    return route.fulfill({status:201,json:{...data,id:"new",status:"pending",replaces:"original"}});
  });
  await page.setViewportSize({width:390,height:844});
  await page.goto("/dashboard/agency");
  const actions=page.getByRole("button",{name:"Photos & videos"});
  await expect(actions).toHaveCount(11);
  await actions.last().click();
  await page.getByRole("checkbox",{name:/permission to use these test files/}).check();
  await page.getByLabel("Replace Main profile photo 1").setInputFiles({name:"sample.png",mimeType:"image/png",buffer:image});
  await page.getByRole("button",{name:"Use this crop"}).click();
  await expect(page.getByText("Replacement",{exact:true})).toHaveCount(1);
  await page.getByLabel("Replace Introduction videos 1").setInputFiles({name:"sample.mp4",mimeType:"video/mp4",buffer:Buffer.from("test")});
  await expect(page.getByText("Replacement",{exact:true})).toHaveCount(2);
  expect(submitted).toEqual(["/api/v1/agency-workspace/11/photos/","/api/v1/agency-workspace/11/videos/"]);
  await fits(page);
});


test("mobile listing tabs keep their position and respect reduced motion", async ({ page }) => {
  const state = await accountApi(page);
  state.guest = true;
  await page.setViewportSize({ width: 320, height: 740 });
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/onboarding");
  const tabs = page.getByRole("navigation", { name: "Account access" });
  const heading = page.getByRole("heading", { name: "Create your account" });
  await expect(page.locator(".page-heading").filter({ has: heading })).toHaveCSS("clip-path", "inset(50%)");
  const top = await tabs.evaluate(el => el.getBoundingClientRect().top);
  const highlight = () => tabs.evaluate(el => getComputedStyle(el, "::before").backgroundColor);
  const initial = await highlight();
  await tabs.getByRole("button", { name: "Sign in" }).click();
  await expect.poll(highlight).toBe("rgb(255, 225, 239)");
  expect(await tabs.evaluate(el => el.getBoundingClientRect().top)).toBeCloseTo(top);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await tabs.getByRole("button", { name: "Create account" }).click();
  expect(await highlight()).toBe(initial);
  expect(await tabs.evaluate(el => el.getAnimations({ subtree: true }).length)).toBe(0);
  await fits(page);
});

for (const mode of ["register", "login", "google"] as const) {
  test(`listing entry opens registration and resumes setup via ${mode}`, async ({page}) => {
    const state = await accountApi(page);
    state.step = 0;
    state.guest = true;
    state.google = mode === "google";
    const endpoint = mode === "google" ? "google/credential" : mode;
    await page.route(`**/api/v1/auth/${endpoint}/`, route => {
      expect(route.request().headers()["x-csrftoken"]).toBe("test");
      state.guest = false;
      return route.fulfill({ json: { next: "/dashboard" } });
    });
    if (state.google) await page.route("https://accounts.google.com/gsi/client", route => route.fulfill({
      contentType: "application/javascript",
      body: `let config; window.google = { accounts: { id: {
        initialize(options) { config = options; },
        renderButton(el) {
          const button = document.createElement("button");
          button.textContent = "Sign in with Google";
          button.onclick = () => config.callback({credential:"fixture"});
          el.append(button);
        }
      }}};`,
    }));
    await page.setViewportSize({width:mode === "login" ? 1280 : 320, height:800});
    await page.goto("/onboarding");
    const tabs = page.getByRole("navigation", {name:"Account access"});
    await expect(tabs.getByRole("button")).toHaveText(["Create account","Sign in"]);
    await expect(tabs.getByRole("button").first()).toHaveAttribute("aria-pressed","true");
    await expect(page.getByRole("heading", {name:"Create your account"})).toBeVisible();
    await fits(page);
    if (mode === "register") {
      await page.getByRole("checkbox", { name: /at least 18/ }).check();
      await page.getByRole("checkbox", { name: /Terms of Use/ }).check();
    } else {
      await tabs.getByText("Sign in").click();
      await expect(page.getByRole("heading", {name:"Sign in",exact:true})).toBeVisible();
    }
    if (state.google) await page.getByRole("button", {name:"Sign in with Google"}).click();
    else {
      await page.getByLabel("Email address").fill(state.email);
      await page.getByLabel("Password", {exact:true}).fill("test-input");
      if (mode === "register") await page.getByLabel("Public username").fill("Sky Rose");
      await page.locator("#account-email-form").getByRole("button", {name:mode === "login" ? "Sign in" : "Create account",exact:true}).click();
    }
    await expect(page.getByRole("navigation", {name:"Onboarding progress"})).toBeVisible();
    await expect(page).toHaveURL("/onboarding");
  });
}

test("signup nickname prefills an empty listing and preserves later edits", async ({ page }) => {
  const state = await accountApi(page);
  state.step = 1;
  await page.setViewportSize({width: 360, height: 740});
  await page.goto("/onboarding");
  await expect(page.getByLabel("Display name")).toHaveValue("Private draft");
  await page.route("**/api/v1/profile/me/", route => route.fulfill({ json: {
    display_name: "", services: [], meeting_preferences: [], nearby_areas: [],
    contact_phone: "+254700000000", moderation_status: "draft",
  } }));
  await page.reload();
  await expect(page.getByLabel("Display name")).toHaveValue("Sky Rose");
  await page.getByLabel("Display name").fill("Nova");
  await expect(page.getByLabel("Display name")).toHaveValue("Nova");
  await fits(page);
});

for (const agency of [true, false]) {
  test(`unresolved payment blocks repeat checkout for ${agency ? "agency" : "individual"}`, async ({ page }) => {
    const state = await accountApi(page);
    state.agency = agency;
    state.submitted = true;
    await page.route("**/api/v1/billing/me/mpesa-till/**", route => route.fulfill({
      json: { method: null, payment_hold: agency ? "activation" : "pending" },
    }));
    await page.setViewportSize({ width: 320, height: 720 });
    await page.goto(agency ? "/checkout?plan=agency-diamond&country=KE&days=30" : "/checkout?plan=vip&country=KE&days=15");
    await expect(page.getByText(agency ? /awaiting activation/ : /still being checked/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Pay now" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "View billing" }).first()).toHaveAttribute("href", "/dashboard?view=billing");
    await fits(page);
  });
}

test("interrupted STK submission rechecks without replay on reconnect", async ({page}) => {
  await accountApi(page);
  let prompts = 0;
  await page.route("**/api/v1/billing/me/mpesa-till/**", route => route.fulfill({
    json: { method: null, stk: { currency: "KES", amount: "1950.00" }, sandbox: true, stk_status: prompts ? "pending" : "" },
  }));
  await page.route("**/api/v1/billing/me/stk/", route => {
    prompts++;
    return route.abort("connectionreset");
  });
  await page.goto("/checkout?plan=vip&country=KE&days=15");
  await page.getByRole("button", { name: /M-Pesa STK Push/ }).tap();
  await page.getByLabel("Sandbox phone number").fill("0712000000");
  await page.getByRole("button", { name: "Send test prompt" }).tap();
  await expect(page.getByText(/Check payment status before/)).toBeVisible();
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  await expect(page.getByText(/Check your phone/)).toBeVisible();
  expect(prompts).toBe(1);
});
