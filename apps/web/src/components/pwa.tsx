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

export function PwaStatus() {
  const online = useSyncExternalStore(listenNetwork, () => navigator.onLine, () => true);
  const [update, setUpdate] = useState<ServiceWorker | null>(null);

  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    let disposed = false;
    let removeListener: (() => void) | undefined;
    navigator.serviceWorker.register("/sw.js").then((registration) => {
      if (disposed) return;
      const check = () => {
        if (registration.waiting && navigator.serviceWorker.controller) setUpdate(registration.waiting);
      };
      const track = () => {
        const worker = registration.installing;
        worker?.addEventListener("statechange", check);
      };
      registration.addEventListener("updatefound", track);
      removeListener = () => registration.removeEventListener("updatefound", track);
      check();
      track();
    }).catch(() => {});
    return () => { disposed = true; removeListener?.(); };
  }, []);

  return (
    <>
      {!online && <p className="network-status" role="status">You’re offline. Reconnect to use the directory.</p>}
      {update && (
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
