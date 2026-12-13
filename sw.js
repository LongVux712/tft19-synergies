/* TFT Mùa 19 • Perfect Synergies — Service Worker (Network-First Shell + Offline Cache) */
const CACHE_NAME = 'tft19-shell-v1';
const ASSET_CACHE = 'tft19-assets-v1';

const APP_SHELL_FILES = [
  './',
  './index.html',
  './meta.json',
  './meta-data.js',
  './manifest.webmanifest',
  './icons/icon-192.png',
  './icons/icon-512.png',
];

const SHELL_PATHS = new Set([
  '',
  'index.html',
  'meta.json',
  'meta-data.js',
  'manifest.webmanifest',
]);

const STATIC_CDN_HOSTS = new Set([
  'cdn.tailwindcss.com',
  'fonts.googleapis.com',
  'fonts.gstatic.com',
  'ddragon.leagueoflegends.com',
  'raw.communitydragon.org',
]);

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.allSettled(
        APP_SHELL_FILES.map((path) =>
          fetch(new Request(path, { cache: 'reload' }))
            .then((res) => {
              if (res && res.ok) return cache.put(path, res);
            })
            .catch(() => {})
        )
      )
    ).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k !== CACHE_NAME && k !== ASSET_CACHE)
            .map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

function getScopeRelativePath(urlObj) {
  const scopePath = new URL(self.registration.scope).pathname;
  if (!urlObj.pathname.startsWith(scopePath)) return null;
  return urlObj.pathname.slice(scopePath.length);
}

async function networkFirst(request, cacheName, fallbackKey) {
  const cache = await caches.open(cacheName);
  try {
    const fresh = await fetch(request);
    if (fresh && fresh.ok) {
      cache.put(fallbackKey || request, fresh.clone()).catch(() => {});
    }
    return fresh;
  } catch (err) {
    const cached =
      (await cache.match(request)) ||
      (fallbackKey ? await cache.match(fallbackKey) : null) ||
      (await caches.match('./index.html'));
    if (cached) return cached;
    throw err;
  }
}

async function staleWhileRevalidate(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);
  const fetchPromise = fetch(request)
    .then((res) => {
      if (res && (res.ok || res.type === 'opaque')) {
        cache.put(request, res.clone()).catch(() => {});
      }
      return res;
    })
    .catch(() => null);

  if (cached) return cached;
  const fresh = await fetchPromise;
  if (fresh) return fresh;
  return new Response('', { status: 504, statusText: 'Offline' });
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  let url;
  try {
    url = new URL(req.url);
  } catch {
    return;
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return;

  // 1. Same-origin requests inside PWA scope
  if (url.origin === self.location.origin) {
    const rel = getScopeRelativePath(url);
    if (rel === null) return;

    if (req.mode === 'navigate') {
      event.respondWith(networkFirst(req, CACHE_NAME, './index.html'));
      return;
    }

    if (SHELL_PATHS.has(rel)) {
      const canonicalKey = rel === '' ? './index.html' : `./${rel}`;
      event.respondWith(networkFirst(req, CACHE_NAME, canonicalKey));
      return;
    }

    if (rel.startsWith('icons/')) {
      event.respondWith(staleWhileRevalidate(req, CACHE_NAME));
      return;
    }

    // Các endpoint khác (vd test harness /report, /meta-older.json): đi thẳng ra mạng
    return;
  }

  // 2. External static assets (Tailwind CDN, Inter font, Riot Data Dragon, CommunityDragon)
  if (STATIC_CDN_HOSTS.has(url.hostname)) {
    event.respondWith(staleWhileRevalidate(req, ASSET_CACHE));
    return;
  }

  // 3. Remote meta.json trên GitHub: luôn ưu tiên mạng mới nhất, mất mạng mới dùng cache
  if (url.hostname === 'raw.githubusercontent.com' && url.pathname.endsWith('/meta.json')) {
    event.respondWith(networkFirst(req, CACHE_NAME, null));
  }
});
