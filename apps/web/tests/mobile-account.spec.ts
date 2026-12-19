import { expect, test, type Page } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, serviceWorkers: "block" });
test.setTimeout(90_000);

async function accountApi(page: Page) {
  const state = {
    email: "member@example.test", confirmed: false, age: false, identity: false,
    guest: false, google: false, failed: "", agency: false, step: 4, consent: false, sharing: false,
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
    if (path === "auth/onboarding/") return route.fulfill({ json: {
      country: "KE", step: state.step, kind: state.agency ? "organisation" : "individual", agency_name: "Studio",
      agency_website: "", agency_description: "", agency_consent: state.consent,
      ...(request.method() === "PUT" ? request.postDataJSON() : {}),
    } });
    if (path === "profile/me/") return route.fulfill({ json: state.agency ? null : {
      id: "draft", display_name: "Private draft", services: [], meeting_preferences: [], nearby_areas: [],
      age_verified_at: state.age ? date : null, identity_verified_at: state.identity ? date : null,
      video_uploads_enabled: true, moderation_status: "draft", publication_consent: state.consent,
      contact_phone: "+254700000000", share_contact: state.sharing && request.method() === "GET", paused: true,
      gender: "woman", declared_age: 30, orientation: "Prefer not to say",
      ...(request.method() === "PUT" ? request.postDataJSON() : {}),
    } });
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
  await expect(consent).toBeChecked();
  await expect(field).toHaveValue("public@example.test");
  await page.setViewportSize({ width: 320, height: 650 });
  await fits(page);
  state.email = "different@example.test";
  await page.getByRole("button", { name: "Save and exit" }).tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("session changed");
  expect(state.requests.map(({ path }) => path)).toEqual(["auth/verify/resend/"]);
});

test("agency email and consent are independent and a failed save can be retried", async ({ page }) => {
  const state = await accountApi(page);
  state.agency = true;
  await page.goto("/onboarding");
  const submit = page.getByRole("button", { name: "Submit for review" });
  await submit.tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("Confirm your email");
  state.confirmed = true;
  await page.getByRole("button", { name: "Check again" }).tap();
  await expect(page.getByText("Confirmed", { exact: true })).toBeVisible();
  await submit.tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("Give publication consent");
  expect(state.requests).toHaveLength(0);
  await page.getByRole("checkbox", { name: /agree to publish/ }).check();
  state.failed = "auth/onboarding/";
  await submit.tap();
  await expect(page.locator("#listing-onboarding").getByRole("alert")).toContainText("Try again later");
  state.failed = "";
  await submit.tap();
  await expect(page.getByText("Previous step saved")).toBeVisible();
  expect(state.requests.at(-1)?.body).toMatchObject({ step: 5, submit_agency: true, agency_consent: true });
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
  await create.tap();
  await expect(page).toHaveURL("/onboarding");
  expect(state.requests[2]).toMatchObject({ path: "auth/register/", body: {
    adult_policy: true, terms_accepted: true, email: state.email,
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
