/* NTL4SDG service worker. site/build/make_pages.py writes it to the site's root (dist/sw.js) with BUILD and FILES
   filled in; common.js registers it once a page has loaded.

   Pages always come from the network when there is one, so a reader who is online always gets the latest version;
   the copy kept here serves only when the network fails (offline, a visited page still opens).
   The site's files (assets/, each address carrying ?v=<a hash of its content>) come from the device once a visit has
   used them. A new build changes the address of every file it changes, so a kept copy is never out of date; copies
   no longer named in FILES are deleted when the new worker starts.
   Left to the browser: the PDFs (paper/), anything without its current ?v=, and other servers' files (Pyodide).

   To retire it: drop the registration (worker() in common.js) and publish a sw.js that, when it activates, deletes
   its caches and runs self.registration.unregister(). BUILD, a hash of FILES, marks the build. */
const BUILD = '{{BUILD}}', FILES = {{FILES}};
const ROOT = new URL('./', self.location).pathname, A = ROOT + 'assets/', PAPER = ROOT + 'paper/';
const PAGES = 'n4s-pages', ASSETS = 'n4s-assets';

// is this the current address of one of the site's files?
function current(url) {
  const u = new URL(url, self.location);
  if (u.origin !== self.location.origin || !u.pathname.startsWith(A)) return false;
  const name = decodeURIComponent(u.pathname.slice(A.length));
  return !!FILES[name] && u.searchParams.get('v') === FILES[name];
}

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k !== PAGES && k !== ASSETS) await caches.delete(k);
  const c = await caches.open(ASSETS);
  await Promise.all((await c.keys()).filter(r => !current(r.url)).map(r => c.delete(r)));
  await self.clients.claim();
})()));

async function fromDevice(req) {
  const c = await caches.open(ASSETS), hit = await c.match(req, { ignoreVary: true });
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok && res.type === 'basic') c.put(req, res.clone()).catch(() => { });
  return res;
}
async function fromNetwork(req) {
  try {
    const res = await fetch(req);
    if (res.ok && res.type === 'basic' && /text\/html/.test(res.headers.get('content-type') || '')) {
      const copy = res.clone(); caches.open(PAGES).then(c => c.put(req, copy)).catch(() => { });
    }
    return res;
  } catch (err) {
    const hit = await caches.match(req, { cacheName: PAGES, ignoreVary: true });
    if (hit) return hit;
    throw err;
  }
}
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  if (r.mode === 'navigate') { if (!new URL(r.url).pathname.startsWith(PAPER)) e.respondWith(fromNetwork(r)); return; }
  if (current(r.url)) e.respondWith(fromDevice(r));
});

// the files a page loaded before this worker took it over: kept now (mostly from the browser's own cache, so
// without a new download), so that the next visit finds them on the device
self.addEventListener('message', e => {
  const urls = ((e.data && e.data.keep) || []).filter(current);
  e.waitUntil((async () => {
    const c = await caches.open(ASSETS);
    for (const u of urls) {
      if (await c.match(u, { ignoreVary: true })) continue;
      try { const res = await fetch(u); if (res.ok) await c.put(u, res); } catch (err) { /* the next visit fetches it */ }
    }
  })());
});
