import { expect, test, type Locator } from "@playwright/test";

test.skip(process.env.PLAYWRIGHT_AGENCY_PREVIEW !== "1", "Requires the local Bang Spot illustration");
test.use({ viewport: {width:390,height:844}, hasTouch:true, serviceWorkers:"block" });

test("slides through individual profiles and links to matching portraits", async ({ page }) => {
  test.setTimeout(90000);
  await page.goto("/");
  const slider = page.getByRole("group", {name:"Bang Spot profiles"});
  await slider.scrollIntoViewIfNeeded();
  await expect(slider).toContainText("2 / 11", {timeout:12000});
  await expect(slider.getByLabel("Pause slideshow")).toHaveCount(0);
  await expect(slider.getByLabel("Previous profile")).toHaveCount(0);
  await slider.press("ArrowLeft");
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
  const whatsapp = (name: string) => "https://wa.me/" + tel!.slice(5) + "?text=" +
    encodeURIComponent(`Hi ${name}, I saw your profile on City Escort Finder - cityescortfinder.com`);
  const agency = await page.locator(".diamond-hero h1").innerText();
  await expect(page.locator(".diamond-hero a[href^='https:']")).toHaveAttribute("href", whatsapp(agency));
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
    await expect(modal.locator("a[href^='https:']")).toHaveAttribute("href", whatsapp(name));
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
  await slider.scrollIntoViewIfNeeded();
  await expect(page.locator(".diamond-current")).toHaveText("Zuri");
  await page.waitForTimeout(4500);
  await expect(page.locator(".diamond-current")).toHaveText("Zuri");
  await expect(slider.getByLabel("Previous profile")).toHaveCount(0);
  await slider.press("ArrowLeft");
  await expect(page.locator(".diamond-current")).toHaveText("Kito");
  await slider.press("ArrowRight");
  await expect(page.locator(".diamond-current")).toHaveText("Zuri");
});

test("Diamond agency card stays split on home and directory and opens the agency", async ({page}) => {
  test.setTimeout(60000);
  await page.emulateMedia({ reducedMotion:"reduce" });
  for (const path of ["/", "/agencies?search=Bang"]) {
    await page.goto(path);
    const card = page.locator(".diamond-card").filter({hasText:"Bang Spot"});
    if (path === "/") await expect(page.locator(".featured-agencies-heading .home-shuffle")).toBeVisible();
    for (const width of [320,390,768,1366]) {
      await page.setViewportSize({width, height:850});
      await expect(card).toBeVisible();
      await expect(card).toHaveCSS("border-radius", "5px");
      await expect(card.locator(".reel-prev, .reel-next, .card-gender")).toHaveCount(0);
      if (path === "/" && process.env.PLAYWRIGHT_LOCAL_CARDS === "1") {
        await expect(page.locator(".public-directory-card").first()).toHaveCSS("border-radius", "5px");
        await expect(page.locator(".public-directory-card .card-gender").first()).toBeVisible();
      }
      await expect(card.locator(".diamond-call")).toHaveAttribute("href", /^tel:\+\d+$/);
      const photo = (await card.locator(".agency-slider").boundingBox())!;
      const info = (await card.locator(".diamond-info").boundingBox())!;
      expect(Math.abs(photo.x + photo.width - info.x)).toBeLessThan(1);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    }
    const pick = card.getByRole("button",{name:"Show Maya"});
    if (await pick.isVisible()) await pick.click();
    else await card.locator(".agency-slider").press("ArrowRight");
    await expect(card.locator(".diamond-current")).toHaveText("Maya");
    await card.getByRole("link",{name:"View agency"}).click();
    await expect(page.locator(".diamond-hero h1")).toHaveText("Bang Spot");
    await expect(page.locator(".diamond-strip button")).toHaveCount(11);
  }
});

test("agency portraits share the directory play overlay, gender and corners", async ({page}) => {
  test.skip(process.env.PLAYWRIGHT_AGENCY_MEDIA !== "1", "Requires the complete 11-person sample galleries");
  await page.goto("/agencies/1");
  for (const width of [320,390,1366]) {
    await page.setViewportSize({width,height:844});
    for (const parent of [".diamond-strip", ".choice-grid"]) {
      const tiles = page.locator(parent + " .agency-choice");
      await expect(tiles).toHaveCount(11);
      await expect(tiles.locator(".public-directory-card-play")).toHaveCount(11);
      await expect(tiles.locator('.choice-name .card-gender[title="Female"]')).toHaveCount(10);
      await expect(tiles.locator('.choice-name .card-gender[title="Male"]')).toHaveCount(1);
      await expect(tiles.first()).toHaveCSS("border-radius", "5px");
      const tile = (await tiles.first().boundingBox())!;
      const icon = (await tiles.first().locator(".public-directory-card-play").boundingBox())!;
      expect(icon.width / tile.width).toBeCloseTo(.48, 1);
      expect(Math.abs(icon.x + icon.width/2 - tile.x - tile.width/2)).toBeLessThan(1);
      expect(Math.abs(icon.y + icon.height/2 - tile.y - tile.height/2)).toBeLessThan(1);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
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
      await expect(tile.locator(".choice-count")).toHaveCount(0);
      await expect(tile).toHaveAccessibleDescription(/^(Female|Male) · 3 photos, 1 video$/);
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
      await expectPortraitPlayer(video);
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

test("agency directory and homepage use two desktop columns and preserve breadcrumbs", async ({page}) => {
  await page.setViewportSize({width:1280,height:800});
  for (const path of ["/?tier=vip", "/agencies"]) {
    await page.goto(path);
    const grid = page.locator(".diamond-grid");
    await expect(grid).toBeVisible();
    expect(await grid.evaluate(el => getComputedStyle(el).gridTemplateColumns.split(" ").length)).toBe(2);
    await expect(page.getByRole("navigation",{name:"Listing tier"})).toHaveCount(0);
  }
  const crumbs = page.getByRole("navigation",{name:"Breadcrumb"});
  await expect(crumbs.getByRole("link",{name:"Home"})).toHaveAttribute("href","/");
  await page.setViewportSize({width:360,height:740});
  expect(await page.locator(".diamond-grid").evaluate(el => getComputedStyle(el).gridTemplateColumns.split(" ").length)).toBe(1);
  await page.getByRole("link",{name:"View agency"}).first().click();
  await expect(crumbs.locator("[aria-current]")).toHaveText("Bang Spot");
  await crumbs.getByRole("link",{name:"Agencies"}).click();
  await expect(page).toHaveURL(/\/agencies$/);
});


test("shuffle includes the local previews and preserves tiers, filters and reload order", async ({ page }) => {
  test.skip(process.env.PLAYWRIGHT_LOCAL_CARDS !== "1", "Requires local QA memberships");
  test.setTimeout(120000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  const cards = page.locator(".public-directory-card");
  const slides = page.locator(".agency-reel a");
  const snapshot = async () => {
    await expect(page.locator(".featured-agency")).toBeVisible();
    await expect(page.locator('a.public-directory-card[href^="/preview/individuals/"]')).toHaveCount(6);
    const tiers = await cards.evaluateAll(nodes => nodes.map(node => node.getAttribute("data-tier")));
    expect(tiers).toEqual(["vvip", "vip", "regular"].flatMap(tier => tiers.filter(value => value === tier)));
    expect(await page.locator(".featured-agency, .public-directory-card").first().getAttribute("class")).toContain("featured-agency");
    return {
      tiers,
      profiles: await cards.evaluateAll(nodes => nodes.map(node => node.getAttribute("href"))),
      roster: await slides.evaluateAll(nodes => nodes.map(node => node.getAttribute("href"))),
    };
  };
  await page.goto("/?country=KE");
  let before = await snapshot();
  for (const width of [390, 1366]) {
    await page.setViewportSize({width, height: 844});
    const shuffle = page.getByRole("link", { name: "Shuffle" });
    const href = await shuffle.getAttribute("href");
    await shuffle.click();
    await expect(page).toHaveURL(href!);
    expect(new URL(page.url()).searchParams.get("country")).toBe("KE");
    const after = await snapshot();
    expect(after.tiers).toEqual(before.tiers);
    expect([...after.roster].sort()).toEqual([...before.roster].sort());
    expect(after.roster).not.toEqual(before.roster);
    for (const tier of ["vvip", "vip", "regular"]) {
      const previous = before.profiles.filter((_, i) => before.tiers[i] === tier);
      const next = after.profiles.filter((_, i) => after.tiers[i] === tier);
      expect([...next].sort()).toEqual([...previous].sort());
      if (previous.length > 1) expect(next).not.toEqual(previous);
    }
    await page.reload();
    expect(await snapshot()).toEqual(after);
    before = after;
  }
});

test("local individual previews show all tiers with playable media and stay out of public data", async ({page}) => {
  test.skip(process.env.PLAYWRIGHT_LOCAL_CARDS !== "1", "Requires the six local QA memberships");
  test.setTimeout(150000);
  const links = 'a.public-directory-card[href^="/preview/individuals/"]';
  for (const width of [320,390,1366]) {
    await page.setViewportSize({width,height:844});
    await page.goto("/");
    const cards = page.locator(links);
    await expect(cards).toHaveCount(6);
    if (width < 840) {
      await expect(page.getByRole("heading", {name:"Browse Escorts & Call Girls"})).toBeVisible();
      await expect(page.getByText("Filter by town or search for a name.", {exact:true})).toBeVisible();
      const covers = page.locator(".city-shortcuts img");
      for (const [index, town] of ["Nairobi", "Mombasa", "Kisumu"].entries()) {
        const portraits = await page.locator("a.public-directory-card").filter({hasText:town})
          .locator("img").evaluateAll(images => images.map(img => img.getAttribute("src")));
        expect(portraits).toContain(await covers.nth(index).getAttribute("src"));
      }
    }
    await expect(cards.locator(".card-new")).toHaveCount(3);
    await expect(cards.locator(".public-directory-card-play")).toHaveCount(6);
    await expect(cards.locator('[data-tier-icon="vvip"].lucide-award')).toHaveCount(2);
    const poster = cards.first().locator(".public-directory-card-media");
    const play = poster.locator(".public-directory-card-play");
    const frame = (await poster.boundingBox())!;
    const icon = (await play.boundingBox())!;
    expect(icon.width).toBeGreaterThan(frame.width * .38);
    expect(Math.abs(icon.x + icon.width / 2 - frame.x - frame.width / 2)).toBeLessThan(1);
    expect(Math.abs(icon.y + icon.height / 2 - frame.y - frame.height / 2)).toBeLessThan(1);
    expect(await cards.evaluateAll(rows => rows.map(row=>row.getAttribute("data-tier"))))
      .toEqual(["vvip","vvip","vip","vip","regular","regular"]);
    expect(await cards.evaluateAll(rows => rows.every(el => el.scrollWidth <= el.clientWidth))).toBe(true);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(width);
    for (const image of await cards.locator("img").all()) {
      await image.scrollIntoViewIfNeeded();
      await image.evaluate((img:HTMLImageElement)=>img.decode());
    }
  }
  const searchName = await page.locator(links).first().locator("h3 span").first().innerText();
  const paths = await page.locator(links).evaluateAll(rows => rows.map(row => row.getAttribute("href")!));
  const live = await (await page.request.get("/api/v1/profiles/featured/?tier=all")).json();
  expect(live.results.some((row:{id:string}) => row.id.startsWith("sample-"))).toBe(false);
  for (const width of [390,1366]) {
    await page.setViewportSize({width,height:844});
    for (const href of paths) {
      await page.goto(href);
      const id = href.split("/").pop();
      await expect(page.locator("a[href^='tel:'],a[href*='wa.me']")).toHaveCount(0);
      expect(await page.locator(".photo-open img").evaluate((img:HTMLImageElement)=>img.src)).toBe(new URL("/preview-media/"+id+".webp", page.url()).href);
      await page.locator(".photo-open").click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await page.keyboard.press("Escape");
      const video = page.locator(".public-clip video");
      expect(await video.evaluate((v:HTMLVideoElement)=>v.src)).toBe(new URL("/preview-media/"+id+".mp4",page.url()).href);
      await page.locator(".public-clip button").click();
      await expect.poll(()=>video.evaluate((v:HTMLVideoElement)=>v.currentTime)).toBeGreaterThan(0);
    }
  }
  for (const tier of ["vvip","vip"]) {
    await page.goto("/escorts?tier="+tier);
    await expect(page.locator(links)).toHaveCount(2);
  }
  await page.goto("/escorts?q=" + encodeURIComponent(searchName));
  await expect(page.locator(links)).toHaveCount(1);
});


test.describe("desktop video indicator", () => {
  test.use({ hasTouch: false, viewport: {width: 1366, height: 900} });
  test("video indicator gives way to View on hover", async ({page}) => {
    test.skip(process.env.PLAYWRIGHT_LOCAL_CARDS !== "1", "Requires local QA memberships");
    await page.goto("/");
    const play = page.locator(".public-directory-card-play").first();
    await expect(play).toHaveCSS("opacity", "1");
    await play.locator("..").hover();
    await expect(play).toHaveCSS("opacity", "0");
    await expect(play.locator("..").locator(".card-view")).toHaveCSS("opacity", "1");
  });
});


async function expectPortraitPlayer(video: Locator) {
  await expect(video).toHaveCSS("object-fit", "contain");
  await expect.poll(() => video.evaluate(el => {
    const { width, height } = el.getBoundingClientRect();
    return width / height;
  })).toBeCloseTo(2 / 3, 2);
}

test("landscape footage stays contained in portrait profile and agency players", async ({page}) => {
  test.skip(process.env.PLAYWRIGHT_LOCAL_CARDS !== "1" || process.env.PLAYWRIGHT_AGENCY_MEDIA !== "1",
    "Requires local QA media");
  for (const agency of [false, true]) {
    await page.goto(agency ? "/agencies/1#preview-maya" : "/");
    if (!agency) await page.locator('a[href^="/preview/individuals/"]').first().click();
    if (agency) await page.getByRole("dialog").getByLabel("Video 1", {exact:true}).tap();
    const video = page.locator(agency ? ".viewer-canvas video" : ".public-clip video");
    await video.scrollIntoViewIfNeeded();
    await video.evaluate(async (player: HTMLVideoElement) => {
      const canvas = document.createElement("canvas");
      canvas.width = 640;
      canvas.height = 360;
      const ctx = canvas.getContext("2d")!;
      player.muted = true;
      player.srcObject = canvas.captureStream(10);
      ctx.fillStyle = "#74328b";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      await player.play();
    });
    await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.videoWidth / v.videoHeight)).toBeCloseTo(16/9);
    for (const [width, height] of [[390,844],[844,390],[1366,768]]) {
      await page.setViewportSize({width,height});
      await expectPortraitPlayer(video);
      const box = (await video.boundingBox())!;
      expect(box.height).toBeLessThanOrEqual(height);
      expect(box.width).toBeLessThanOrEqual(width);
    }
    const stage = page.locator(".player-stage");
    await stage.getByLabel("Enter fullscreen").click();
    await expect.poll(() => page.evaluate(() => document.fullscreenElement?.className)).toBe("player-stage");
    await expectPortraitPlayer(video);
    await stage.getByLabel("Exit fullscreen").click();
    await expect(stage).toHaveAttribute("data-expanded", "false");
    await video.evaluate((player: HTMLVideoElement) => {
      (player.srcObject as MediaStream).getTracks().forEach(track => track.stop());
    });
  }
});


test("viewport fullscreen preserves timing, controls and gallery on rotation", async ({page}) => {
  test.skip(process.env.PLAYWRIGHT_LOCAL_CARDS !== "1" || process.env.PLAYWRIGHT_AGENCY_MEDIA !== "1");
  test.setTimeout(60000);
  await page.addInitScript(() => Object.defineProperty(document, "fullscreenEnabled", {value:false}));
  for (const agency of [false,true]) {
    await page.setViewportSize({width:390,height:844});
    await page.goto(agency ? "/agencies/1#preview-maya" : "/");
    if (!agency) await page.locator('a[href^="/preview/individuals/"]').first().click();
    if (agency) await page.getByRole("dialog").getByLabel("Video 1", {exact:true}).tap();
    const stage = page.locator(".player-stage");
    const video = stage.locator("video");
    await stage.locator(".clip-start").click();
    await stage.getByLabel("Pause video").click();
    await video.evaluate((v: HTMLVideoElement) => { v.currentTime = 2; });
    await stage.getByLabel("Enter fullscreen").click();
    for (const [width,height] of [[390,844],[844,390],[1366,768]]) {
      await page.setViewportSize({width,height});
      await expectPortraitPlayer(video);
      await expect.poll(() => stage.boundingBox()).toEqual({x:0,y:0,width,height});
      await expect(stage.getByLabel("Exit fullscreen")).toBeInViewport();
    }
    await stage.getByRole("button", {name:"Mute",exact:true}).click();
    await expect(stage.getByLabel("Unmute")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(stage).toHaveAttribute("data-expanded","false");
    await expect(video).toBeVisible();
    expect(await video.evaluate((v: HTMLVideoElement) => v.currentTime)).toBeCloseTo(2);
    await stage.getByLabel("Play video").click();
    await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.currentTime)).toBeGreaterThan(2);
  }
});
