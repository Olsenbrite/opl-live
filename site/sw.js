// Network first, cache as the offline fallback: phones always get the latest standings when online, the last seen ones when not.
const CACHE = 'opl-live-1';
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(['./', 'data.json', 'trophy.svg', 'manifest.json', 'icon-192.png']))) });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin || e.request.headers.has('range') || e.request.url.endsWith('.mp4')) return;   // the film streams straight from the network (range requests can't be cached)
  e.respondWith(
    fetch(e.request).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)) }
      return r;
    }).catch(() => caches.match(e.request, {ignoreSearch: true}))
  );
});

// Push (from push/worker.js, empty): write the alert from the latest standings and the operators this phone stars (saved by the app in the opl-meta cache).
self.addEventListener('push', e => e.waitUntil((async () => {
  let body = 'The standings have been updated.';
  try {
    const d = await (await fetch('data.json', {cache: 'no-store'})).json();
    const names = await (await (await caches.open('opl-meta')).match('stars'))?.json() || [];
    const L = names.map(n => [n, d.ops.find(o => o.n === n), d.prevRanks?.[n]]).filter(([, o, p]) => o && p != null && p !== o.rank)
      .map(([n, o, p]) => `${n} ${p > o.rank ? '▲' : '▼'}${Math.abs(p - o.rank)} to #${o.rank}`);
    if (L.length) body = L.slice(0, 4).join('\n') + (L.length > 4 ? `\n+${L.length - 4} more` : '');
  } catch {}
  await self.registration.showNotification('OPL Live · starred operators', {body, icon: 'icon-192.png', badge: 'icon-192.png', tag: 'opl-stars', renotify: true, data: {url: './#starred'}});
})()));
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil((async () => {
    const url = new URL(e.notification.data?.url || './', self.registration.scope).href, [c] = await clients.matchAll({type: 'window'});
    if (c) { await c.focus(); return c.navigate(url).catch(() => clients.openWindow(url)) }
    return clients.openWindow(url);
  })());
});
