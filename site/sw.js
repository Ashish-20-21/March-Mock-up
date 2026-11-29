// Service worker: keeps the site shell available offline.
// The study data itself lives in IndexedDB (imported bundle), so it needs no caching here.
// When you change any file below, bump VERSION so phones pick up the new code.

const VERSION = 'v3';
const CACHE = `upsc-shell-${VERSION}`;
const SHELL = [
  './', 'index.html', 'manifest.webmanifest', 'css/app.css',
  'js/app.js', 'js/config.js', 'js/data.js', 'js/db.js', 'js/mains.js', 'js/progress.js', 'js/question.js',
  'js/quiz.js', 'js/render.js', 'js/ui.js', 'js/zip.js',
  'icons/icon.svg', 'icons/icon-192.png', 'icons/icon-512.png',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k.startsWith('upsc-') && k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  const isLocalData = url.pathname.includes('/data/');
  if (isLocalData) {
    // Developer mode (site/data/ on disk): network first, keep a copy of what was visited for offline use.
    e.respondWith(fetch(e.request).then((r) => {
      if (r.ok) { const copy = r.clone(); caches.open('upsc-data').then((c) => c.put(e.request, copy)); }
      return r;
    }).catch(() => caches.match(e.request).then((r) => r || Response.error())));
    return;
  }
  // Shell: answer from the cache at once, refresh the cache in the background.
  e.respondWith(caches.open(CACHE).then(async (c) => {
    const hit = await c.match(e.request, { ignoreSearch: true });
    const net = fetch(e.request).then((r) => { if (r.ok) c.put(e.request, r.clone()); return r; }).catch(() => null);
    return hit || (await net) || (url.pathname.endsWith('/') ? c.match('index.html') : Response.error());
  }));
});
