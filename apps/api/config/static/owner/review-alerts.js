(() => {
  const workerReady = "serviceWorker" in navigator
    ? navigator.serviceWorker.register("/admin/sw.js", {scope: "/admin/", updateViaCache: "none"}).catch(() => null)
    : Promise.resolve(null);
  const staff = document.currentScript.dataset.staff;
  if (staff) {
    let checking = false;
    async function validate() {
      if (document.hidden || checking) return;
      checking = true;
      try {
        const response = await fetch("/admin/session/", {cache: "no-store", redirect: "error", headers: {"X-Console-Account": staff}});
        if (response.ok && !(await response.json()).signed_in) location.replace("/admin/");
      } catch { /* Recheck when the network returns. */ }
      finally { checking = false; }
    }
    window.addEventListener("online", validate);
    window.addEventListener("pageshow", validate);
    document.addEventListener("visibilitychange", validate);
    setInterval(validate, 30000);
  }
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
        overview.querySelector("[data-review-title]").textContent = "Reviews and safety (" + count + ")";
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
  window.addEventListener("online", refresh);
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
    button.hidden = !subscription && !button.dataset.reviewPush;
    button.textContent = subscription ? "Disable device alerts" : "Enable device alerts";
    button.disabled = false;
  }
  async function save(sub, enabled, check = false) {
    const result = await fetch("/admin/alerts/device/", {
      method: "POST", redirect: "error", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-CSRFToken": panel.querySelector("[name=csrfmiddlewaretoken]").value },
      body: JSON.stringify({ endpoint: sub.endpoint, enabled, check }),
    });
    if (check && result.ok) return (await result.json()).enabled;
    if (result.status !== 204) throw new Error();
  }
  workerReady
    .then(async reg => {
      if (!reg) throw new Error();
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
      const current = await reg.pushManager.getSubscription();
      subscription = current && await save(current, false, true) ? current : null;
      if (subscription) note.textContent = "Device alerts enabled.";
      label();
    }).catch(() => { note.textContent = "Refresh to retry device setup."; });
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      if (subscription) {
        await save(subscription, false);
        const old = subscription;
        subscription = null;
        await old.unsubscribe();
      } else {
        if (await Notification.requestPermission() !== "granted") throw new Error();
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
