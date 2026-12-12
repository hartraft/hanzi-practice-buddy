const CACHE_NAME = 'hanzi-quiz-v5';

// Core assets precached so the app (including the bundled AnimCJK ZhHant
// stroke data) works offline after the first load.
const PRECACHE_URLS = [
  './',
  'index.html',
  'manifest.json',
  'js/stroke-source.js',
  'data/vocabulary_novice.json',
  'data/animcjk_zhhant.json',
  'icon-192.png',
  'icon-512.png'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(PRECACHE_URLS)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', event => {
  event.respondWith(
    caches.open(CACHE_NAME).then(cache =>
      cache.match(event.request).then(response => {
        if (response) return response;

        return fetch(event.request).then(networkResponse => {
          // Cache Hanzi Writer fallback stroke JSON files, data files, and CDN assets
          if (event.request.url.includes('/data/') || event.request.url.includes('jsdelivr.net')) {
            cache.put(event.request, networkResponse.clone());
          }
          return networkResponse;
        });
      })
    )
  );
});
