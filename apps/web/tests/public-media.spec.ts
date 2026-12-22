import { expect, test } from "@playwright/test";

test.use({ trace: "off", viewport: { width: 360, height: 780 }, isMobile: true, hasTouch: true });

for (const [path, endpoint, label, empty] of [
  ["/videos", "videos", "Video, profile or city", "No matching videos"],
  ["/agencies", "massage-agencies", "Agency or city", "No matching agencies"],
]) {
  test(`${path} search is shareable, paginated and clearable on mobile`, async ({ page, request }) => {
    const search = "unmatched-47af3f53";
    const response = await request.get(`/api/v1/${endpoint}/`, { params: { search } });
    expect(response.status()).toBe(200);
    expect((await response.json()).count).toBe(0);
    await page.goto(path + "?page=2");
    const field = page.getByRole("searchbox", { name: label });
    await field.fill(search);
    await page.getByRole("button", { name: "Search", exact: true }).tap();
    await expect(page).toHaveURL(path + "?search=" + search);
    await expect(page.getByRole("heading", { name: empty })).toBeVisible();
    await page.reload();
    await expect(field).toHaveValue(search);
    await page.getByRole("link", { name: "Clear search" }).tap();
    await expect(page).toHaveURL(path);
    await expect(field).toHaveValue("");
    await expect(page.getByRole("navigation", { name: "Main tabs" }).locator("[aria-current]")).toHaveAttribute("href", path);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  });
}


test("approved photos support swipe, zoom, keyboard and Back without leaving the listing", async ({ page, request }) => {
  test.setTimeout(60_000);
  const list = await (await request.get("/api/v1/profiles/")).json();
  const first = list.results.find((item: { card_photo_id?: string }) => item.card_photo_id);
  test.skip(!first, "Requires a public listing with an approved photo");
  const detail = await (await request.get(`/api/v1/profiles/${first.id}/`)).json();
  const photos = detail.photos;
  await page.goto(`/escorts/${first.slug || first.id}`);
  const stage = page.getByRole("region", { name: "Profile photos" });
  const image = stage.locator(".photo-open img");
  await expect(image).toHaveJSProperty("src", new URL(`/api/v1/photos/${photos[0].id}/file/`, page.url()).href);
  await expect.poll(() => image.evaluate((node: HTMLImageElement) => node.naturalWidth)).toBeGreaterThan(0);
  await stage.getByRole("button", { name: /Open photo/ }).tap();
  const viewer = page.getByRole("dialog");
  await expect(viewer).toBeVisible();
  await viewer.getByLabel("Zoom in").tap();
  await viewer.getByLabel("Zoom out").tap();
  if (photos.length > 1) {
    await page.keyboard.press("ArrowRight");
    await expect(viewer.getByText(`2 / ${photos.length}`)).toBeVisible();
    const touch = await page.context().newCDPSession(page);
    await touch.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: 90, y: 240 }] });
    await touch.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: 220, y: 240 }] });
    await touch.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    await expect(viewer.getByText(`1 / ${photos.length}`)).toBeVisible();
  }
  await page.goBack();
  await expect(viewer).toBeHidden();
  await expect(stage).toBeVisible();
  await page.getByRole("button", { name: "Report Profile" }).click();
  await expect(page.getByRole("dialog", { name: "Report this profile" })).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  for (const width of [320, 390, 736, 1280]) {
    await page.setViewportSize({ width, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
});


test("the entire listing card including the displayed number opens contact details", async ({page}) => {
  await page.goto("/");
  const card = page.locator('a.public-directory-card[href^="/escorts/"]').filter({has:page.locator(".public-directory-card-call")}).first();
  test.skip(!await card.count(), "Requires a published profile sharing a phone number");
  const phone = card.locator(".public-directory-card-call");
  const href = await card.getAttribute("href");
  const publicName = (await card.locator("h3 > span").first().innerText()).trim();
  const number = (await phone.innerText()).replace(/\D/g, "");
  await expect(card).toHaveCSS("cursor","pointer");
  await expect(card.locator("a")).toHaveCount(0);
  await expect(phone).toBeVisible();
  await phone.tap();
  await expect(page).toHaveURL(href!);
  await expect(page.locator(".public-profile-phone-group a").first()).toHaveAttribute("href",/^tel:/);
  const whatsapp = page.locator('a[href^="https://wa.me/"]');
  await expect(whatsapp).toHaveCount(3);
  for (const button of await whatsapp.all()) {
    await expect(button).toHaveAttribute("href", "https://wa.me/" + number + "?text=" +
      encodeURIComponent(`Hi ${publicName}, I saw your profile on City Escort Finder - cityescortfinder.com`));
  }
  await expect(page.getByRole("button",{name:"Copy phone number"}).first()).toBeAttached();
});


test("a guest can flag a specific public photo for removal", async ({ page, request }) => {
  const list = await (await request.get("/api/v1/profiles/")).json();
  const first = list.results.find((item: { card_photo_id?: string }) => item.card_photo_id);
  test.skip(!first, "Requires a published photo");
  const detail = await (await request.get("/api/v1/profiles/" + first.id + "/")).json();
  await page.route("**/api/v1/profiles/*/report/", async route => {
    expect(route.request().postDataJSON()).toMatchObject({ media_id: detail.photos[0].id, reason: "removal" });
    await route.fulfill({ status: 201, body: "" });
  });
  await page.goto("/escorts/" + (first.slug || first.id));
  await page.getByRole("button", { name: "Report Profile" }).tap();
  const dialog = page.getByRole("dialog", { name: "Report this profile" });
  await dialog.getByLabel("Report about").selectOption(detail.photos[0].id);
  await dialog.getByLabel("Reason").selectOption("removal");
  await dialog.getByRole("button", { name: "Send report" }).tap();
  await expect(dialog.getByRole("status")).toBeVisible();
});

test("agency reports are accessible at phone and desktop widths", async ({ page, request }) => {
  const [agency] = (await (await request.get("/api/v1/massage-agencies/")).json()).results;
  test.skip(!agency, "Requires a public agency");
  await page.route("**/api/v1/massage-agencies/*/report/", async route => {
    expect(route.request().postDataJSON()).toEqual({ reason: "withdraw", details: "" });
    await route.fulfill({ status: 201, body: "" });
  });
  await page.goto("/agencies/" + agency.id);
  for (const width of [320, 1280]) {
    await page.setViewportSize({ width, height: 720 });
    await page.getByRole("button", { name: "Report agency or request removal" }).click();
    const dialog = page.getByRole("dialog", { name: "Report " + agency.name });
    await dialog.getByLabel("Reason").selectOption("withdraw");
    expect(await dialog.evaluate(node => node.scrollWidth <= node.clientWidth)).toBeTruthy();
    await dialog.getByRole("button", { name: "Send report" }).click();
    await expect(dialog.getByRole("status")).toBeVisible();
    await dialog.getByRole("button", { name: "Done" }).click();
  }
});
