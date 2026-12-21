const SHELL = "directory-static-v5";
const OFFLINE = "/offline.html";

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const response = await fetch(OFFLINE, { cache: "no-store", credentials: "omit", redirect: "error" });
    if (!response.ok || !response.headers.get("content-type")?.startsWith("text/html")) throw new Error();
    await (await caches.open(SHELL)).put(OFFLINE, response);
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((key) => key.startsWith("directory-static-") && key !== SHELL).map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener("message", (event) => {
  if (event.data === "activate-update") event.waitUntil(self.skipWaiting());
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || request.mode !== "navigate" || url.origin !== self.location.origin ||
      /^\/(api|admin|health)(\/|$)/.test(url.pathname)) return;

  event.respondWith(fetch(request).then(response => {
    if ([502, 503, 504].includes(response.status)) throw new Error();
    return response;
  }).catch(async () => {
    const cache = await caches.open(SHELL);
    return (await cache.match(OFFLINE)) || Response.error();
  }));
});

self.addEventListener("push", (event) => {
  event.waitUntil(self.registration.showNotification("Account update", {
    body: "Open your inbox to view a new message.", tag: "account-inbox", icon: "/icon-192.png",
  }));
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow("/dashboard?view=notifications"));
});
