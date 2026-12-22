// Only handle failed navigations. No staff data or offline writes are stored.
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || request.mode !== "navigate" ||
      url.origin !== self.location.origin || !url.pathname.startsWith("/admin/")) return;
  event.respondWith(fetch(request).catch(() => new Response(`<!doctype html>
    <html lang="en"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
    <title>Console offline</title>
    <style>body{display:grid;place-items:center;min-height:100dvh;margin:0;background:#1e0021;color:white;font:16px system-ui}
    main{padding:24px;text-align:center}a{display:inline-block;padding:14px 24px;background:#f5b82e;color:#1e0021;border-radius:10px;font-weight:600}
    a:active{opacity:.8}</style><main><h1>You’re offline</h1><p>Reconnect to open the console.</p>
    <a href="">Try again</a></main></html>`, {headers: {"Content-Type": "text/html; charset=utf-8", "Cache-Control":"no-store"}})));
});
self.addEventListener("push", event => {
  event.waitUntil(self.registration.showNotification("Directory Admin", {
    body: "The review queue needs your attention.",
    tag: "review-inbox",
    icon: "/icon-192.png",
  }));
});
self.addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow("/admin/"));
});
