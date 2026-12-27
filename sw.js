// Watchtower Conductor offline helper. Online: always gets the newest page and weeks.
// Offline (or very slow wifi): opens the copy saved on this iPad.
const CACHE = 'wtc-14a402a3a6';
const CORE = ['./', './index.html', './manifest.webmanifest', './icon-180.png', './icon-512.png', './weeks/index.json'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('wtc-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
function networkFirst(req, key) {
  return new Promise(resolve => {
    let done = false;
    const fallback = () => caches.match(key || req, {ignoreSearch: true}).then(r => r || caches.match('./index.html'));
    const timer = setTimeout(() => { fallback().then(r => { if (r && !done) { done = true; resolve(r); } }); }, 3500);
    fetch(req, {cache: 'no-store'}).then(res => {
      if (res && res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(key || req, copy)); }
      if (!done) { done = true; clearTimeout(timer); resolve(res); }
    }).catch(() => { clearTimeout(timer); fallback().then(r => { if (!done) { done = true; resolve(r || Response.error()); } }); });
  });
}
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (/(^|\.)jw-cdn\.org$/.test(url.hostname)) return; // Bible audio streams straight from jw.org (iPads need this)
  if (url.searchParams.has('upd')) return; // the page's newer-version check goes straight to the internet
  if (req.mode === 'navigate') { e.respondWith(networkFirst(req, './index.html')); return; }
  if (url.origin === location.origin && url.pathname.endsWith('.json')) { e.respondWith(networkFirst(req, url.pathname)); return; }
  // fonts, icons, pictures: use the saved copy, fetch and save it the first time
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {
    if (res && (res.ok || res.type === 'opaque')) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
    return res;
  }).catch(() => Response.error())));
});
