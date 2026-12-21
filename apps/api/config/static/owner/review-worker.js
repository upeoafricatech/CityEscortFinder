// Dedicated /admin/ scope. Never intercept or store staff requests.
self.addEventListener("push", event => {
  event.waitUntil(self.registration.showNotification("Directory Admin", {
    body: "Listing updates need your attention.",
    tag: "review-inbox",
    icon: "/icon-192.png",
  }));
});
self.addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow("/admin/"));
});
