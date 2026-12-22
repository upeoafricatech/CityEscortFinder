import { expect, test } from "@playwright/test";

test.use({ trace: "off", viewport: { width: 390, height: 820 }, isMobile: true, hasTouch: true });

test("feed switches players, supports muted autoplay and opens the correct profile", async ({ page }) => {
  test.setTimeout(90000);
  await page.goto("/videos");
  const rail = page.getByRole("region", { name: "Video feed" });
  if (process.env.PLAYWRIGHT_LOCAL_CARDS === "1") await expect(rail.locator("article").nth(2)).toBeAttached();
  test.skip(await rail.locator("article").count() < 3, "Requires at least three eligible videos");
  await expect(page.getByRole("navigation", { name: "Video pages" })).toHaveCount(0);
  const current = rail.locator("article:not([inert])");
  const videos = rail.locator("video");
  const playing = () => videos.evaluateAll(nodes => nodes.filter(n => !(n as HTMLVideoElement).paused).length);
  await expect.poll(playing).toBe(1);
  await expect(current.locator("video")).toHaveJSProperty("muted", true);
  const original = await current.getAttribute("aria-label");
  await current.getByRole("button", { name: "Unmute" }).click();
  await rail.evaluate(node => node.scrollTop = node.clientHeight);
  await expect(current).not.toHaveAttribute("aria-label", original!);
  await expect.poll(playing).toBe(1);
  await expect(current.locator("video")).toHaveJSProperty("paused", false);
  await expect(current.locator("video")).toHaveJSProperty("muted", false);
  expect(await videos.count()).toBeLessThanOrEqual(3);
  const profile = current.getByRole("link", { name: "View profile" });
  const href = await profile.getAttribute("href");
  expect(href).toMatch(/^\/(escorts|preview\/individuals)\//);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await profile.click();
  await expect(page).toHaveURL(href!);
});

test("feed exposes retry during a stalled connection and respects reduced motion", async ({page}) => {
  test.setTimeout(90000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  let release!: () => void;
  const waiting = new Promise<void>(resolve => { release = resolve; });
  await page.route(/(\.mp4|videos\/[^/]+\/file\/)$/, async route => {
    await waiting;
    await route.continue().catch(() => {});
  });
  try {
    await page.goto("/videos", { waitUntil: "domcontentloaded" });
    const first = page.locator(".reel").first();
    await page.locator(".reel, .empty-state, .directory-page").first().waitFor({state:"attached"});
    if (process.env.PLAYWRIGHT_LOCAL_CARDS === "1") await expect(first).toBeAttached();
    test.skip(!await first.count(), "Requires a public clip");
    await expect(first.locator("video")).toHaveJSProperty("paused", true);
    await first.getByRole("button", {name: /^Play /}).click();
    await expect(first.getByText(/connection may be unstable/)).toBeVisible({timeout: 15000});
    release();
    await expect(first.locator("video")).toHaveJSProperty("paused", false);
    await expect(first.getByText(/connection may be unstable/)).toHaveCount(0);
  } finally { release(); }
});

test("fixture feed appends more clips automatically and keeps WhatsApp opt-in private", async ({page}) => {
  test.skip(process.env.FEED_FIXTURE !== "1", "Requires isolated fixture server");
  await page.route("**/api/v1/videos/?*", async route => {
    const params = new URL(route.request().url()).searchParams;
    expect(params.get("page")).toBe("2");
    expect(params.get("search")).toBe("coast");
    await route.fulfill({ json: { next: null, results: [{id:"5", profile_id:"5", title:"Beach",
      display_name:"Fifth", city:"Coast", poster_id:null, whatsapp:null}] } });
  });
  await page.goto("/videos?search=coast");
  const rail = page.locator(".reels");
  await expect(rail.locator("article")).toHaveCount(4);
  const link = rail.getByRole("link", {name:"WhatsApp"});
  await expect(link).toHaveAttribute("href", "https://wa.me/254700000000?text=" +
    encodeURIComponent("Hi Person 1, I saw your profile on City Escort Finder - cityescortfinder.com"));
  await expect(link.locator("svg")).toHaveCount(1);
  await rail.evaluate(node => node.scrollTop = node.clientHeight);
  await expect(rail.locator("article")).toHaveCount(5);
  await expect(link).toHaveCount(0);
  await expect(rail.getByRole("link", {name:"View profile"})).toHaveAttribute("href", "/escorts/person-2");
});
