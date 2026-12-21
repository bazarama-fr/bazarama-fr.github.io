const CACHE_NAME = "bazarama-shell-v82";
const APP_SHELL = "/";
self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    try { await cache.add(APP_SHELL); } catch (error) { console.warn("Bazarama cache initiale indisponible", error); }
    await self.skipWaiting();
  })());
});
self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => key.startsWith("bazarama-shell-") && key !== CACHE_NAME).map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});
self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET" || request.mode !== "navigate") return;
  event.respondWith((async () => {
    try {
      const response = await fetch(request);
      if (response && response.ok) {
        const cache = await caches.open(CACHE_NAME);
        await cache.put(APP_SHELL, response.clone());
      }
      return response;
    } catch (error) {
      const cached = await caches.match(APP_SHELL);
      return cached || new Response("Bazarama est temporairement hors ligne. Réessaie dès que la connexion revient.", {
        status: 503,
        headers: { "Content-Type": "text/plain; charset=utf-8" }
      });
    }
  })());
});
self.addEventListener("push", event => {
  let payload = {};
  try { payload = event.data ? event.data.json() : {}; } catch (_) {
    payload = { title: "BAZARAMA", body: event.data ? event.data.text() : "Nouvelle notification" };
  }
  const title = payload.title || "BAZARAMA";
  const options = {
    body: payload.body || "Tu as une nouvelle notification.",
    icon: payload.icon || "/bazarama-app.svg",
    badge: "/bazarama-app.svg",
    tag: payload.tag || "bazarama-notification",
    renotify: Boolean(payload.renotify),
    requireInteraction: payload.kind === "call",
    data: { url: payload.url || payload.target_url || "/" },
    vibrate: payload.kind === "call" ? [250, 120, 250, 120, 400] : [120, 80, 120]
  };
  event.waitUntil(self.registration.showNotification(title, options));
});
self.addEventListener("notificationclick", event => {
  event.notification.close();
  const target = new URL(event.notification.data?.url || "/", self.location.origin).href;
  event.waitUntil((async () => {
    const clientsList = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const client of clientsList) {
      if (new URL(client.url).origin === self.location.origin) {
        await client.focus();
        if ("navigate" in client) await client.navigate(target);
        return;
      }
    }
    await self.clients.openWindow(target);
  })());
});
