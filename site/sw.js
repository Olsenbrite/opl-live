// Network first, cache as the offline fallback: phones always get the latest standings when online, the last seen ones when not.
const CACHE = 'opl-live-1';
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(['./', 'data.json', 'trophy.svg', 'manifest.json', 'icon-192.png']))) });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(
    fetch(e.request).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)) }
      return r;
    }).catch(() => caches.match(e.request, {ignoreSearch: true}))
  );
});
