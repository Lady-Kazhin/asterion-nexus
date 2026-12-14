// نسخه‌ی کش؛ با عوض شدنش کش قدیمی پاک می‌شه
const CACHE = "nexus-v1";

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;

  // فقط فایل‌های خود اپ؛ درخواست‌های API (سرور) دست نمی‌خورن
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // اول شبکه؛ اگه نبود، از کش
  event.respondWith(
    fetch(request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(request, copy));
        return response;
      })
      .catch(() =>
        caches.match(request).then((cached) => cached || caches.match("/index.html"))
      )
  );
});