/* VaaniKavach service worker: installability, an offline shell, and "share a voice note to the app".
   API responses (/v1/...) are never cached. */
const SHELL = 'vk-shell-v1';
const SHARED = 'vk-shared';

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(['/', '/icon.svg'])).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith('vk-shell-') && k !== SHELL).map((k) => caches.delete(k)))).then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  // A recording shared from another app: keep it for the page, then open the Check screen.
  if (req.method === 'POST' && url.pathname === '/share-target') {
    event.respondWith((async () => {
      const form = await req.formData();
      const file = form.get('audio');
      if (file && typeof file !== 'string') {
        const cache = await caches.open(SHARED);
        await cache.put('/shared-audio', new Response(file, { headers: { 'Content-Type': file.type || 'application/octet-stream' } }));
      }
      return Response.redirect('/#/?shared=1', 303);
    })());
    return;
  }
  if (req.method !== 'GET') return;
  if (url.pathname.startsWith('/v1/') || url.pathname.startsWith('/samples/') || url.pathname === '/metrics') return;   // always the network

  if (url.pathname.startsWith('/assets/')) {                    // hashed build files never change
    event.respondWith(caches.open(SHELL).then(async (c) => (await c.match(req)) || fetch(req).then((res) => {
      if (res.ok) c.put(req, res.clone());
      return res;
    })));
    return;
  }
  if (req.mode === 'navigate') {                                // newest page when online, cached shell when offline
    event.respondWith(fetch(req).then((res) => {
      if (res.ok) caches.open(SHELL).then((c) => c.put('/', res.clone()));
      return res;
    }).catch(() => caches.match('/')));
  }
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => (list[0] ? list[0].focus() : self.clients.openWindow('/'))));
});
