// Network-first with cache fallback for same-origin GET requests.
// All paths are relative: the app lives under a sub-path (/lt-endings/).
const CACHE = "lt-endings-v2"; // bump on data or code changes; activate deletes every other cache

// Keep in sync with the files in public/ (tests/sw.test.js checks it). Strict JSON array.
const PRECACHE = [
  "./",
  "index.html",
  "style.css",
  "manifest.json",
  "icons/icon-192.png",
  "icons/icon-512.png",
  "js/answer.js",
  "js/app.js",
  "js/fill.js",
  "js/numerals.js",
  "js/paradigm.js",
  "js/picker.js",
  "js/rng.js",
  "js/session.js",
  "js/storage.js",
  "js/tasks.js",
  "data/adjectives.json",
  "data/demonstratives.json",
  "data/nouns.json",
  "data/numerals.json",
  "data/pronouns.json",
  "data/templates.json"
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE.map((u) => new Request(u, { cache: "reload" })))).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  e.respondWith(
    fetch(req, { cache: "no-cache" }) // bypass the HTTP cache (GitHub Pages max-age=600)
      .then((res) => {
        if (res.status === 200) {
          const copy = res.clone();
          e.waitUntil(caches.open(CACHE).then((c) => c.put(req, copy)));
        }
        return res;
      })
      .catch(async () => {
        const cached = await caches.match(req);
        if (cached) return cached;
        if (req.mode === "navigate") return caches.match("index.html");
        return Response.error();
      })
  );
});
