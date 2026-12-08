/* Prisma PWA Service Worker (v1.0.0-alpha) — Network-first with static shell fallback + Notification/Badge Hygiene */
const CACHE_NAME = 'prisma-shell-v1.0.0-alpha';
const SHELL_ASSETS = [
  '/manifest.json',
  '/favicon.svg',
  '/icon-192.png',
  '/static/css/prisma-base.css',
  '/static/css/prisma-theme.css',
];

async function _clearSwBadgesAndNotifications() {
  try {
    if (self.navigator && typeof self.navigator.clearAppBadge === 'function') {
      await self.navigator.clearAppBadge().catch(() => {});
    }
  } catch (_) {}
  try {
    if (self.registration && typeof self.registration.getNotifications === 'function') {
      const list = await self.registration.getNotifications();
      list.forEach((n) => { try { n.close(); } catch (_) {} });
    }
  } catch (_) {}
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    Promise.all([
      caches.keys().then((keys) =>
        Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
      ),
      _clearSwBadgesAndNotifications(),
    ])
  );
  self.clients.claim();
});

self.addEventListener('message', (event) => {
  const data = event && event.data;
  if (data && data.type === 'PRISMA_CLEAR_BADGE') {
    event.waitUntil(_clearSwBadgesAndNotifications());
  }
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const sid = (event.notification.data && event.notification.data.session_id) || '';
  const targetUrl = sid ? ('/#session=' + encodeURIComponent(sid)) : '/';
  event.waitUntil(
    Promise.all([
      _clearSwBadgesAndNotifications(),
      self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => {
        for (const c of list) {
          if (c && 'focus' in c) {
            try { c.postMessage({ type: 'PRISMA_JUMP_SESSION', session_id: sid }); } catch (_) {}
            return c.focus();
          }
        }
        if (self.clients.openWindow) return self.clients.openWindow(targetUrl);
      }),
    ])
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/ws')) return;

  // Network-first so updates always load immediately, fallback to cache if offline
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.status === 200 && (url.pathname.startsWith('/static/') || SHELL_ASSETS.includes(url.pathname))) {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req))
  );
});
