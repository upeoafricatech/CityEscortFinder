import { useSyncExternalStore } from "react";

export type AccessMethod = "email" | "google";
const key = "directory-access-method";
const previousKey = "directory-google-last-used";

// Only the successful method is remembered. Google owns personalized button content.
export function rememberMethod(method: AccessMethod | null) {
  try {
    if (method) localStorage.setItem(key, method);
    else localStorage.removeItem(key);
    localStorage.removeItem(previousKey);
  } catch {
    // Access must still work when browser storage is blocked.
  }
}

function read(): AccessMethod | null {
  try {
    const method = localStorage.getItem(key);
    if (method === "google" || method === "email") return method;
    return localStorage.getItem(previousKey) === "1" ? "google" : null;
  } catch {
    return null;
  }
}

function subscribe(notify: () => void) {
  window.addEventListener("storage", notify);
  return () => window.removeEventListener("storage", notify);
}

export function useLastMethod() {
  return useSyncExternalStore(subscribe, read, () => null);
}
