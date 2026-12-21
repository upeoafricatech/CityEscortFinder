import { expect, test } from "@playwright/test";

test.use({ viewport: {width: 360, height: 740}, hasTouch: true });
test.skip(process.env.PLAYWRIGHT_VERIFY_OFFLINE !== "1", "Requires production images");
test.setTimeout(80000);

test("member and console installations use separate scopes and private deep links", async ({page, context, request}) => {
  await page.goto("/sw.js");
  await page.evaluate(async () => { await caches.open("directory-static-obsolete"); });
  await page.goto("/");
  await page.waitForFunction(() => navigator.serviceWorker.controller?.scriptURL.endsWith("/sw.js"));
  expect(await page.evaluate(() => caches.keys())).not.toContain("directory-static-obsolete");
  await page.goto("/admin/login/");
  await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "/admin/manifest.webmanifest");
  await page.waitForFunction(() => navigator.serviceWorker.controller?.scriptURL.endsWith("/admin/sw.js"));
  for (const prefix of ["/", "/admin/"]) {
    const manifest = await (await request.get(prefix+"manifest.webmanifest")).json();
    expect(manifest.scope).toBe(prefix);
    expect(manifest.start_url).toBe(prefix);
    expect((await request.get(prefix+"sw.js")).headers()["cache-control"]).toContain("no-store");
    const worker = context.serviceWorkers().find(w => new URL(w.url()).pathname === prefix+"sw.js")!;
    const result = await worker.evaluate(async () => {
      const state = { url: "", title: "", body: "" };
      const scope = globalThis as unknown as { registration: ServiceWorkerRegistration; clients: object };
      Object.defineProperty(scope.registration, "showNotification", {value: async (title: string, opts: NotificationOptions) => {
        state.title = title;
        state.body = opts.body ?? "";
      }});
      Object.defineProperty(scope.clients, "openWindow", {value: async (url: string) => { state.url = url; }});
      for (const type of ["push", "notificationclick"]) {
        const waits: Promise<unknown>[] = [];
        dispatchEvent(Object.assign(new Event(type), {
          waitUntil: (p: Promise<unknown>) => waits.push(p), notification: { close() {} },
          data: { text: () => "private detail", url: "https://example.test/" },
        }));
        await Promise.all(waits);
      }
      return state;
    });
    expect(result.url).toBe(prefix === "/" ? "/dashboard?view=notifications" : "/admin/");
    expect(result.title + result.body).not.toContain("private detail");
    expect(result.body).toBeTruthy();
  }
  await context.setOffline(true);
  await page.goto("/admin/finance/");
  await expect(page.getByText("Reconnect to open the console.")).toBeVisible();
  expect(await page.evaluate(async () => {
    const urls = await Promise.all((await caches.keys()).map(async key => (await (await caches.open(key)).keys()).map(r => new URL(r.url).pathname)));
    return urls.flat();
  })).toEqual(["/offline.html"]);
  await context.setOffline(false);
  await page.getByText("Try again").tap();
  await expect(page).toHaveURL(/admin\/login/);
});

test("member app upgrade waits for explicit reload", async ({page}) => {
  await page.goto("/");
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await page.evaluate(async () => { await navigator.serviceWorker.register("/sw.js?upgrade-test", {scope: "/"}); });
  await page.getByRole("button", {name: "Reload to update"}).tap();
  await page.waitForFunction(() => navigator.serviceWorker.controller?.scriptURL.endsWith("upgrade-test"));
});

test("installation is offered only after a browser prompt and used once", async ({page}) => {
  await page.goto("/install");
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await page.evaluate(() => {
    dispatchEvent(Object.assign(new Event("beforeinstallprompt", { cancelable: true }), {
      prompt: async () => { document.body.dataset.prompted = "yes"; },
    }));
  });
  const button = page.getByRole("button", {name: "Install on this device"});
  await button.tap();
  await expect(page.locator("body")).toHaveAttribute("data-prompted", "yes");
  await expect(button).toHaveCount(0);
});

test("console device opt-in, unsubscribe, inbox fallback and session expiry", async ({page}) => {
  let active = true;
  const changes: boolean[] = [];
  await page.addInitScript(() => {
    const subscription = {endpoint: "https://web.push.apple.com/console001", unsubscribe: async () => true};
    Object.defineProperty(navigator.serviceWorker, "register", {value: async () => ({
      active: {}, scope: location.origin + "/admin/",
      pushManager: {getSubscription: async () => null, subscribe: async () => subscription},
    })});
    Notification.requestPermission = async () => "granted";
  });
  await page.route("**/admin/session/", route => {
    expect(route.request().headers()["x-console-account"]).toBe("fixture");
    return route.fulfill({ json: { signed_in: active } });
  });
  await page.route("**/admin/alerts/", route => route.fulfill({json: {
    count: 1, items: [{name:"Test listing", label:"Edits awaiting review", url:"/admin/"}],
  }}));
  await page.route("**/admin/alerts/device/", route => {
    expect(route.request().headers()["x-csrftoken"]).toBe("test");
    changes.push(route.request().postDataJSON().enabled);
    return route.fulfill({status:204});
  });
  await page.route("**/admin/fixture/", route => route.fulfill({contentType:"text/html", body:
    '<script src="/static/owner/review-alerts.js" data-staff="fixture" defer></script>' +
    '<div class="owner-notices" data-announcements="0"><input name="csrfmiddlewaretoken" value="test">' +
    '<button data-review-push="test" hidden></button><span data-review-error></span>' +
    '<span data-push-note></span><div data-review-items></div></div>'}));
  await page.goto("/admin/fixture/");
  await page.getByRole("button", {name: "Enable device alerts"}).click();
  await page.getByRole("button", {name: "Disable device alerts"}).click();
  await expect(page.getByText("Device alerts off.")).toBeVisible();
  expect(changes).toEqual([true, false]);
  await expect(page.getByText(/Edits awaiting review/)).toBeVisible();
  active = false;
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  await expect(page).toHaveURL(/admin\/login/);
});
