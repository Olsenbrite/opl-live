// Network first, cache as the offline fallback: phones always get the latest standings when online, the last seen ones when not.
const CACHE = 'opl-live-2', SHELL = ['./', 'data.json', 'trophy.webp', 'trophy.svg', 'trophy3d.js', 'manifest.json', 'icon-192.png', 'badge-96.png'];   // days.json is cached when first used: it is large
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => Promise.allSettled(SHELL.map(u => c.add(u))))) });   // one missing picture must not stop the update
self.addEventListener('activate', e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k.startsWith('opl-live-') && k !== CACHE) await caches.delete(k);   // opl-meta (the stars) stays
  await self.clients.claim();
})()));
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
  let body = 'The standings have been updated.', moved = 1;
  try {
    const d = await (await fetch('data.json', {cache: 'no-store'})).json();
    const names = await (await (await caches.open('opl-meta')).match('stars'))?.json() || [];
    const L = names.map(n => [n, d.ops.find(o => o.n === n), d.prevRanks?.[n]]).filter(([, o, p]) => o && p != null && p !== o.rank)
      .map(([n, o, p]) => `${n} ${p > o.rank ? '▲' : '▼'}${Math.abs(p - o.rank)} to #${o.rank}`);
    if (L.length) moved = L.length, body = L.slice(0, 4).join('\n') + (L.length > 4 ? `\n+${L.length - 4} more` : '');
  } catch {}
  await self.navigator.setAppBadge?.(moved).catch(() => {});   // the number on the home-screen icon (iPhone, desktop); Android shows its own dot. Cleared when Starred is opened
  await self.registration.showNotification('Operator Premier League', {body, icon: 'icon-192.png', badge: 'badge-96.png', tag: 'opl-stars', renotify: true, data: {url: './#starred'}});
})()));
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil((async () => {
    const url = new URL(e.notification.data?.url || './', self.registration.scope).href, [c] = await clients.matchAll({type: 'window'});
    if (c) { await c.focus(); return c.navigate(url).catch(() => clients.openWindow(url)) }
    return clients.openWindow(url);
  })());
});
