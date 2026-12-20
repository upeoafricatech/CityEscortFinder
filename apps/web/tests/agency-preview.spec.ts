import { expect, test } from "@playwright/test";

test.skip(process.env.PLAYWRIGHT_AGENCY_PREVIEW !== "1", "Requires the local Bang Spot illustration");
test.use({ viewport: {width:390,height:844}, hasTouch:true, serviceWorkers:"block" });

test("slides through individual profiles and links to matching portraits", async ({ page }) => {
  test.setTimeout(90000);
  await page.goto("/");
  const slider = page.getByRole("group", {name:"Bang Spot profiles"});
  await slider.scrollIntoViewIfNeeded();
  await expect(slider).toContainText("2 / 11", {timeout:12000});
  await slider.getByLabel("Pause slideshow").click();
  await slider.getByLabel("Previous profile").click();
  await expect(slider).toContainText("1 / 11");
  await page.waitForTimeout(500);
  const box = (await slider.boundingBox())!;
  const session = await page.context().newCDPSession(page);
  for (const x of [160, 130, 90, 60]) {
    await session.send("Input.dispatchTouchEvent", {
      type: x === 160 ? "touchStart" : "touchMove", touchPoints: [{x, y: box.y + box.height / 2}],
    });
  }
  await session.send("Input.dispatchTouchEvent", {type:"touchEnd", touchPoints:[]});
  await expect(slider).toContainText("2 / 11");
  await slider.getByRole("link", {name:"Maya"}).click();
  const viewer = page.getByRole("dialog", {name:"Maya"});
  await expect(viewer).toBeVisible();
  await expect(viewer).toContainText(/Female · 1 of [1-9]/);
  await viewer.getByRole("button", {name:"Next: Amani"}).click();
  await expect(page.getByRole("dialog",{name:"Amani"})).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/agencies\/1$/);
  await expect(page.getByRole("heading",{name:/Our escorts/})).toBeVisible();
  await expect(page.getByText("Meet the team")).toHaveCount(0);
  const tel = await page.locator(".diamond-hero a[href^='tel:']").getAttribute("href");
  expect(tel).toMatch(/^tel:\+254\d+$/);
  const whatsapp = "https://wa.me/" + tel!.slice(5);
  await expect(page.locator(".diamond-hero a[href^='https:']")).toHaveAttribute("href", whatsapp);
  await expect(page.locator(".agency-enquiry a")).toHaveCount(2);
  const tiles = page.locator(".choice-grid button");
  await expect(tiles).toHaveCount(11);
  const styles = new Set<string>();
  for (let i = 0; i < 11; i++) {
    const tile = tiles.nth(i);
    const name = (await tile.getAttribute("aria-label"))!.slice(5);
    await tile.click();
    const modal = page.getByRole("dialog",{name,exact:true});
    await expect(modal).toBeVisible();
    await expect(modal).toContainText(i === 10 ? "Male" : "Female");
    const style = await modal.locator(".viewer-canvas img").evaluate(img => (img as HTMLImageElement).style.cssText);
    styles.add(style);
    expect(await tile.locator("img").evaluate(img => (img as HTMLImageElement).style.cssText)).toBe(style);
    await expect(modal.locator("a[href^='tel:']")).toHaveAttribute("href", tel!);
    await expect(modal.locator("a[href^='https:']")).toHaveAttribute("href", whatsapp);
    await modal.getByLabel("Close viewer").click();
  }
  expect(styles.size).toBe(11);
  await page.locator(".diamond-strip button").first().click();
  await expect(page.getByRole("dialog",{name:"Zuri"})).toBeVisible();
  await page.keyboard.press("Escape");
  expect((await page.request.get("/agencies/1/preview/unknown")).status()).toBe(404);
  expect((await page.request.get("/agencies/2/preview/zuri")).status()).toBe(404);
});

test("reduced motion starts paused and wraps between first and last", async ({page}) => {
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.goto("/");
  const slider = page.getByRole("group", {name:"Bang Spot profiles"});
  await expect(slider.getByLabel("Play slideshow")).toBeVisible();
  await slider.getByLabel("Previous profile").click();
  await expect(page.locator(".diamond-current")).toHaveText("Kito");
  await slider.getByLabel("Next profile").click();
  await expect(page.locator(".diamond-current")).toHaveText("Zuri");
});

test("Diamond agency card stays split on home and directory and opens the agency", async ({page}) => {
  test.setTimeout(60000);
  await page.emulateMedia({ reducedMotion:"reduce" });
  for (const path of ["/", "/agencies?search=Bang"]) {
    await page.goto(path);
    const card = page.locator(".diamond-card").filter({hasText:"Bang Spot"});
    for (const width of [320,390,768,1366]) {
      await page.setViewportSize({width, height:850});
      await expect(card).toBeVisible();
      const photo = (await card.locator(".agency-slider").boundingBox())!;
      const info = (await card.locator(".diamond-info").boundingBox())!;
      expect(Math.abs(photo.x + photo.width - info.x)).toBeLessThan(1);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    }
    await card.getByRole("button",{name:"Show Maya"}).click();
    await expect(card.locator(".diamond-current")).toHaveText("Maya");
    await card.getByRole("link",{name:"View agency"}).click();
    await expect(page.locator(".diamond-hero h1")).toHaveText("Bang Spot");
    await expect(page.locator(".diamond-strip button")).toHaveCount(11);
  }
});

test("seeded galleries decode two distinct additional photos and play each local video", async ({page}) => {
  test.skip(process.env.PLAYWRIGHT_AGENCY_MEDIA !== "1", "Requires the complete 11-person sample galleries");
  test.setTimeout(150000);
  await page.goto("/agencies/1");
  const tiles = page.locator(".choice-grid button");
  await expect(tiles).toHaveCount(11);
  for (const width of [390,1366]) {
    await page.setViewportSize({width,height:844});
    const urls = new Set<string>();
    for (const tile of await tiles.all()) {
      const name = (await tile.getAttribute("aria-label"))!.slice(5);
      await tile.click();
      const modal = page.getByRole("dialog",{name,exact:true});
      await expect(tile.locator(".choice-count span")).toHaveText(["3","1"]);
      await expect(tile).toHaveAccessibleDescription("3 photos, 1 video");
      await expect(modal).toContainText("1 of 4");
      await expect(modal.locator(".viewer-strip button")).toHaveCount(4);
      await expect(modal.getByLabel("Photo 1",{exact:true})).toHaveAttribute("aria-pressed","true");
      const next = modal.getByLabel("Next media");
      for (const position of [2,3]) {
        await next.click();
        await expect(modal).toContainText(position+" of 4");
        const img = modal.locator(".viewer-canvas img");
        await expect(img).toHaveAttribute("src",/^\/api\/v1\/local-agency-media\//);
        urls.add(await img.evaluate(async node => {
          const image = node as HTMLImageElement;
          await image.decode();
          return image.currentSrc;
        }));
      }
      await next.click();
      await expect(modal).toContainText("4 of 4");
      const video = modal.locator(".viewer-canvas video");
      urls.add(await video.evaluate(async (clip: HTMLVideoElement) => {
        clip.muted = true;
        await clip.play();
        return clip.currentSrc;
      }));
      await expect.poll(() => video.evaluate((clip: HTMLVideoElement) => clip.currentTime)).toBeGreaterThan(0);
      await modal.getByLabel("Previous media").click();
      await expect(modal).toContainText("3 of 4");
      await modal.getByLabel("Close viewer").click();
    }
    expect(urls.size).toBe(33);
  }
});

test("thumbnail taps, swipes and keyboard navigation share the active slide", async ({page}) => {
  test.skip(process.env.PLAYWRIGHT_AGENCY_MEDIA !== "1", "Requires sample videos");
  await page.goto("/agencies/1#preview-maya");
  const modal = page.getByRole("dialog", {name:"Maya"});
  const selected = modal.locator(".viewer-strip [aria-pressed=true]");
  const video = modal.locator(".viewer-canvas video");
  await modal.getByLabel("Video 1",{exact:true}).tap();
  await expect(video).toBeVisible();
  await expect(selected).toHaveAccessibleName("Video 1");
  await video.evaluate((v:HTMLVideoElement) => v.play());
  const box = (await video.boundingBox())!;
  const session = await page.context().newCDPSession(page);
  for (const x of [100,125,155,200]) {
    await session.send("Input.dispatchTouchEvent", {
      type:x===100 ? "touchStart" : "touchMove",touchPoints:[{x,y:box.y + box.height * .36}],
    });
  }
  await session.send("Input.dispatchTouchEvent", {type:"touchEnd",touchPoints:[]});
  await expect(selected).toHaveAccessibleName("Photo 3");
  await expect(video).toHaveCount(0);
  await page.keyboard.press("ArrowRight");
  await expect(video).toBeVisible();
  await modal.getByLabel("Photo 2",{exact:true}).tap();
  await expect(modal).toContainText("2 of 4");
  for (const [width,height] of [[320,568],[740,360],[1366,768]]) {
    await page.setViewportSize({width,height});
    expect(await modal.evaluate(el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight)).toBe(true);
    expect((await selected.boundingBox())!.width).toBeGreaterThanOrEqual(44);
  }
  await modal.getByRole("button",{name:"Next: Amani"}).click();
  await expect(page.locator(".viewer-strip [aria-pressed=true]")).toHaveAccessibleName("Photo 1");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});
