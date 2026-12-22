"use client";
/**
 * Access keys for live cases. A case id only names a case; the key opens it. Creating a case returns the owner key
 * once, and the owner can make a key for each reviewer. Keys stay in this browser (localStorage) and travel in the
 * X-Munshi-Key header, or as ?key= on a plain file link. A link with ?key= is how a key reaches another browser.
 */
const store = (id: string) => `munshi-key:${id}`;

export function getKey(id: string): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(store(id));
}

export function setKey(id: string, key: string) {
  window.localStorage.setItem(store(id), key);
}

export function forgetKey(id: string) {
  window.localStorage.removeItem(store(id));
}

/** Take a key from a shared link (?key=...) into this browser, then drop it from the address bar. */
export function captureKeyFromUrl(id: string) {
  if (typeof window === "undefined") return;
  const url = new URL(window.location.href);
  const key = url.searchParams.get("key");
  if (!key) return;
  setKey(id, key);
  url.searchParams.delete("key");
  window.history.replaceState(null, "", url.pathname + (url.search ? url.search : ""));
}

/** The link that opens a case with a key, for the owner to keep or to send to a reviewer. */
export function caseLink(id: string, key: string): string {
  return `${window.location.origin}/cases/${id}?key=${encodeURIComponent(key)}`;
}
