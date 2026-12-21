(() => {
  const panel = document.querySelector(".owner-notices");
  if (!panel) return;
  const overview = document.querySelector(".review-overview");
  const error = panel.querySelector("[data-review-error]");
  let busy = false;
  async function refresh() {
    if (busy || document.hidden) return;
    busy = true;
    try {
      const result = await fetch("/admin/alerts/", { cache: "no-store", redirect: "error" });
      if (!result.ok) throw new Error();
      const { count, items } = await result.json();
      const total = Number(panel.dataset.announcements) + count;
      for (const badge of panel.querySelectorAll("[data-alert-total]")) {
        badge.textContent = total;
        badge.hidden = !total;
      }
      if (overview) {
        overview.hidden = !count;
        overview.querySelector("[data-review-title]").textContent = "Listing updates (" + count + ")";
      }
      for (const list of document.querySelectorAll("[data-review-items]")) {
        const signature = JSON.stringify(items);
        if (list.dataset.signature === signature) continue;
        list.dataset.signature = signature;
        list.replaceChildren(...items.map(item => {
          const link = document.createElement("a");
          link.href = item.url;
          link.textContent = item.name + " · " + item.label;
          return link;
        }));
      }
      error.textContent = "";
    } catch {
      error.textContent = "Unable to refresh. Reopen notifications to retry.";
    } finally { busy = false; }
  }
  refresh();
  setInterval(refresh, 10000);
  document.addEventListener("visibilitychange", refresh);
  panel.addEventListener("toggle", () => { if (panel.open) refresh(); });

  const button = panel.querySelector("[data-review-push]");
  if (!button) return;
  const note = panel.querySelector("[data-push-note]");
  if (!("serviceWorker" in navigator && "PushManager" in window && "Notification" in window)) {
    button.hidden = true;
    note.textContent = "Open the installed console on a device with Web Push support.";
    return;
  }
  button.disabled = true;
  let registration, subscription;
  function label() {
    button.textContent = subscription ? "Disable device alerts" : "Enable device alerts";
    button.disabled = false;
  }
  async function save(sub, enabled) {
    const result = await fetch("/admin/alerts/device/", {
      method: "POST", redirect: "error", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-CSRFToken": panel.querySelector("[name=csrfmiddlewaretoken]").value },
      body: JSON.stringify({ endpoint: sub.endpoint, enabled }),
    });
    if (result.status !== 204) throw new Error();
  }
  navigator.serviceWorker.register("/admin/sw.js", {scope: "/admin/"})
    .then(async reg => {
      const worker = reg.installing || reg.waiting;
      if (!reg.active && worker) {
        await new Promise((resolve, reject) => {
          worker.addEventListener("statechange", () => {
            if (worker.state === "activated") resolve();
            if (worker.state === "redundant") reject(new Error());
          });
        });
      }
      return reg;
    })
    .then(async reg => {
      if (new URL(reg.scope).pathname !== "/admin/") throw new Error();
      registration = reg;
      subscription = await reg.pushManager.getSubscription();
      label();
    }).catch(() => { note.textContent = "Refresh to retry device setup."; });
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      if (subscription) {
        await save(subscription, false);
        await subscription.unsubscribe();
        subscription = null;
      } else {
        const sub = await registration.pushManager.subscribe({
          userVisibleOnly: true, applicationServerKey: button.dataset.reviewPush,
        });
        try { await save(sub, true); } catch (e) { await sub.unsubscribe(); throw e; }
        subscription = sub;
      }
      note.textContent = subscription ? "Device alerts enabled." : "Device alerts off.";
    } catch { note.textContent = "Check your notification permissions and try again."; }
    finally { label(); }
  });
})();
