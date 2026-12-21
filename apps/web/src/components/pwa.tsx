"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

const listenNetwork = (callback: () => void) => {
  window.addEventListener("online", callback);
  window.addEventListener("offline", callback);
  return () => {
    window.removeEventListener("online", callback);
    window.removeEventListener("offline", callback);
  };
};

type InstallPrompt = Event & { prompt(): Promise<unknown> };
let installPrompt: InstallPrompt | null = null;
const promptChanged = "directory-install-ready";

function setPrompt(value: InstallPrompt | null) {
  installPrompt = value;
  window.dispatchEvent(new Event(promptChanged));
}

function listenPrompt(callback: () => void) {
  window.addEventListener(promptChanged, callback);
  return () => window.removeEventListener(promptChanged, callback);
}

export function InstallButton() {
  const available = useSyncExternalStore(listenPrompt, () => installPrompt, () => null);
  const [failed, setFailed] = useState(false);
  if (!available) return failed ? <p role="status">Use the browser menu to install the app.</p> : null;
  return <button type="button" className="button button-primary" onClick={async () => {
    setPrompt(null);
    try { await available.prompt(); }
    catch { setFailed(true); }
  }}>Install on this device</button>;
}

export function PwaStatus() {
  useEffect(() => {
    function ready(event: Event) {
      if (!("prompt" in event)) return;
      event.preventDefault();
      setPrompt(event as InstallPrompt);
    }
    const installed = () => setPrompt(null);
    window.addEventListener("beforeinstallprompt", ready);
    window.addEventListener("appinstalled", installed);
    return () => {
      window.removeEventListener("beforeinstallprompt", ready);
      window.removeEventListener("appinstalled", installed);
    };
  }, []);
  const online = useSyncExternalStore(listenNetwork, () => navigator.onLine, () => true);
  const [update, setUpdate] = useState<ServiceWorker | null>(null);

  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    let disposed = false;
    let removeListener: (() => void) | undefined;
    navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" }).then((registration) => {
      if (disposed) return;
      const check = () => {
        if (registration.waiting && navigator.serviceWorker.controller) setUpdate(registration.waiting);
      };
      const track = () => {
        const worker = registration.installing;
        worker?.addEventListener("statechange", () => {
          if (!disposed && worker.state === "installed" && navigator.serviceWorker.controller) setUpdate(worker);
        });
      };
      registration.addEventListener("updatefound", track);
      function resume() {
        if (document.hidden || !navigator.onLine) return;
        check();
        void registration.update().catch(() => {});
      }
      window.addEventListener("online", resume);
      document.addEventListener("visibilitychange", resume);
      removeListener = () => {
        registration.removeEventListener("updatefound", track);
        window.removeEventListener("online", resume);
        document.removeEventListener("visibilitychange", resume);
      };
      check();
      track();
    }).catch(() => {});
    return () => { disposed = true; removeListener?.(); };
  }, []);

  return (
    <>
      {!online && <p className="network-status" role="status">You’re offline. Reconnect to use the directory.</p>}
      {online && update && (
        <div className="network-status" role="status">
          An update is ready.{" "}
          <button type="button" onClick={() => {
            navigator.serviceWorker.addEventListener("controllerchange", () => location.reload(), { once: true });
            update.postMessage("activate-update");
          }}>Reload to update</button>
        </div>
      )}
    </>
  );
}
