// See the site as a mid-range phone on a slow mobile network sees it, and compare two builds.
//
//   node site/build/tools/phone_check.mjs site/dist                       # one build
//   node site/build/tools/phone_check.mjs /path/to/before/dist site/dist  # before | after
//
// Options:
//   --runs N        first visits per page and build (default 3; the median is reported)
//   --pages a,b     any of en, es, indicators, light-stats, department, tutorial, sandbox (default: all)
//   --no-scroll     skip the scroll and the interactions
//   --profile       also list the functions that took the most main-thread time during the scroll
//   --shots DIR     instead of timing: screenshots down every page at 390 and 1440 px with reduced motion, and, with
//                   two builds, the pixels that differ (a check that a change left the design alone)
//   --json FILE     also write every measurement as JSON
//   --chrome PATH   the Chrome to drive (default: the macOS application)
//
// Each build is served over HTTP/2 with gzip, as GitHub Pages serves it, at https://localhost:<port>/ntl4sdg/.
// The phone: 412 x 915 CSS px at 2.625x, a mobile user agent, Chrome DevTools' "Slow 4G" network (562.5 ms per
// request, 1.44 Mbps down, 675 kbps up; the service worker's own requests too) and a CPU four times slower than this
// computer's. Files stay fresh for 20 s instead of GitHub's 600 s, so the return visit, made later, finds them expired,
// as most return visits do.
// Needs Node 22 or later (built-in WebSocket), a local Chrome and openssl; no packages.
import { spawn, execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http2 from 'node:http2';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';

// ---------- arguments
const argv = process.argv.slice(2), opt = { runs: 3, scroll: true, pages: null, shots: null, json: null, chrome: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' };
const dists = [];
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === '--runs') opt.runs = +argv[++i];
  else if (a === '--pages') opt.pages = argv[++i].split(',');
  else if (a === '--no-scroll') opt.scroll = false;
  else if (a === '--shots') opt.shots = path.resolve(argv[++i]);
  else if (a === '--json') opt.json = path.resolve(argv[++i]);
  else if (a === '--chrome') opt.chrome = argv[++i];
  else if (a === '--profile') opt.profile = true;
  else dists.push(path.resolve(a));
}
if (!dists.length || dists.length > 2 || dists.some(d => !fs.existsSync(path.join(d, 'en', 'index.html')))) {
  console.error('usage: node phone_check.mjs <dist> [<dist>] [--runs N] [--pages en,es,...] [--no-scroll] [--profile] [--shots DIR] [--json FILE]'); process.exit(2);
}
const NAMES = dists.length === 2 ? ['before', 'after'] : ['site'];
// each page, and the elements whose first appearance marks a moment worth timing
const HOME = { hero: '#heroPlate .n4s-map svg', ready: '.step.on' }, MAP = { ready: '.n4s-map path.n4s-muni' }, SANDBOX = { ready: '#sbEx option' };
const PAGES = {
  en: ['en/', HOME], es: ['es/', HOME], indicators: ['en/indicators/', MAP], 'light-stats': ['en/light-stats/', MAP],
  department: ['en/departments/la-paz/', MAP], tutorial: ['en/learn/gwr-mgwr/', MAP], sandbox: ['en/sandbox/', SANDBOX]
};
const pages = opt.pages || Object.keys(PAGES);
const BASE = '/ntl4sdg/', MAXAGE = 20, IDLE = 10000;
const NET = { offline: false, latency: 562.5, downloadThroughput: 180000, uploadThroughput: 84375, connectionType: 'cellular4g' };
const UA = 'Mozilla/5.0 (Linux; Android 11; moto g power (2022)) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'n4s-phone-'));

// ---------- the servers: HTTP/2 over TLS, gzip for text, and GitHub Pages' validators (a weak ETag, Last-Modified)
// The throwaway certificate is trusted by its key (--ignore-certificate-errors-spki-list): with a certificate error
// Chrome would keep nothing in its disk cache, and return visits would not be like the real ones.
const key = path.join(tmp, 'k.pem'), cert = path.join(tmp, 'c.pem');
execFileSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', key, '-out', cert, '-days', '2', '-subj', '/CN=localhost',
  '-addext', 'subjectAltName=DNS:localhost'], { stdio: 'ignore' });
const SPKI = crypto.createHash('sha256').update(new crypto.X509Certificate(fs.readFileSync(cert)).publicKey.export({ type: 'spki', format: 'der' })).digest('base64');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.mjs': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.csv': 'text/csv; charset=utf-8', '.txt': 'text/plain; charset=utf-8', '.svg': 'image/svg+xml', '.webp': 'image/webp',
  '.png': 'image/png', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.pdf': 'application/pdf' };
const TEXT = /^(text\/|application\/(javascript|json)|image\/svg)/;
function serve(dir) {
  const cache = new Map();
  const srv = http2.createSecureServer({ key: fs.readFileSync(key), cert: fs.readFileSync(cert), allowHTTP1: true }, (req, res) => {
    const u = decodeURIComponent(new URL(req.url, 'https://localhost').pathname);
    if (!u.startsWith(BASE)) { res.writeHead(404); res.end(); return; }
    let p = path.join(dir, u.slice(BASE.length));
    if (!p.startsWith(dir)) { res.writeHead(403); res.end(); return; }
    if (fs.existsSync(p) && fs.statSync(p).isDirectory()) {
      if (!u.endsWith('/')) { res.writeHead(301, { location: u + '/' }); res.end(); return; }
      p = path.join(p, 'index.html');
    }
    if (!fs.existsSync(p)) { res.writeHead(404, { 'content-type': 'text/plain' }); res.end('not found'); return; }
    let f = cache.get(p);
    if (!f) {
      const raw = fs.readFileSync(p), type = TYPES[path.extname(p)] || 'application/octet-stream';
      f = { raw, type, etag: 'W/"' + crypto.createHash('sha1').update(raw).digest('hex').slice(0, 16) + '"', mod: fs.statSync(p).mtime.toUTCString(), gz: TEXT.test(type) ? zlib.gzipSync(raw, { level: 6 }) : null };
      cache.set(p, f);
    }
    const h = { 'content-type': f.type, 'cache-control': `max-age=${MAXAGE}`, etag: f.etag, 'last-modified': f.mod, vary: 'Accept-Encoding', 'access-control-allow-origin': '*' };
    if (process.env.N4S_DEBUG) console.error(u, req.headers['if-none-match'] || '-');
    if (req.headers['if-none-match'] === f.etag) { res.writeHead(304, h); res.end(); return; }
    const gz = f.gz && /\bgzip\b/.test(req.headers['accept-encoding'] || '');
    if (gz) h['content-encoding'] = 'gzip';
    res.writeHead(200, h); res.end(gz ? f.gz : f.raw);
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r({ srv, origin: `https://localhost:${srv.address().port}` })));
}

// ---------- Chrome over the DevTools protocol (as in make_cards.mjs)
const PORT = 9400 + Math.floor(Math.random() * 400), prof = path.join(tmp, 'chrome');
const chrome = spawn(opt.chrome, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${prof}`, '--no-first-run', '--no-default-browser-check',
  `--ignore-certificate-errors-spki-list=${SPKI}`, '--hide-scrollbars', '--disable-extensions', '--disable-background-networking', '--disable-renderer-backgrounding',
  '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', 'about:blank'], { stdio: 'ignore' });
let v; for (let i = 0; i < 60 && !v; i++) { try { v = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json(); } catch { await sleep(200); } }
if (!v) { console.error('Chrome did not start: pass its path with --chrome'); process.exit(1); }
const ws = new WebSocket(v.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const wait = new Map(), listeners = new Set();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else listeners.forEach(f => f(m)); };
const raw = (method, params = {}, sessionId) => new Promise(r => { const i = ++id; wait.set(i, r); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
const call = async (method, params, sessionId) => { const r = await raw(method, params, sessionId); if (r.error) throw new Error(`${method}: ${r.error.message}`); return r.result; };
// service workers start in their own targets: throttle their network as well, then let them run
let throttle = true;
listeners.add(m => {
  if (m.method !== 'Target.attachedToTarget' || m.sessionId) return;
  const s = m.params.sessionId;
  (async () => { if (throttle) { await raw('Network.enable', {}, s); await raw('Network.emulateNetworkConditions', NET, s); } await raw('Runtime.runIfWaitingForDebugger', {}, s); })();
});
await call('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true, filter: [{ type: 'service_worker', exclude: false }, { exclude: true }] });

async function tab(ctx, phone) {
  const { targetId } = await call('Target.createTarget', { url: 'about:blank', browserContextId: ctx });
  const { sessionId } = await call('Target.attachToTarget', { targetId, flatten: true });
  const send = (m, p) => call(m, p, sessionId);
  const evalJs = async (expression) => { const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  if (phone) {
    await send('Emulation.setDeviceMetricsOverride', { width: 412, height: 915, deviceScaleFactor: 2.625, mobile: true });
    await send('Emulation.setUserAgentOverride', { userAgent: UA, platform: 'Android' });
    await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
    await send('Emulation.setCPUThrottlingRate', { rate: 4 });
    await send('Network.emulateNetworkConditions', NET);
  }
  return { targetId, sessionId, send, evalJs, close: () => call('Target.closeTarget', { targetId }) };
}

// what the page records about itself, from its first line on
const INIT = marks => `(() => {
  const M = window.__pc = { lcp: 0, lt: [], loaf: [], marks: {} };
  const po = (type, f) => { try { new PerformanceObserver(l => l.getEntries().forEach(f)).observe({ type, buffered: true }); } catch (e) { } };
  po('largest-contentful-paint', e => { M.lcp = e.startTime; });
  po('longtask', e => M.lt.push([e.startTime, e.duration]));
  // each long frame: start, length, blocking, its three longest scripts, and its style-and-layout time
  po('long-animation-frame', e => M.loaf.push([e.startTime, e.duration, e.blockingDuration,
    (e.scripts || []).slice().sort((a, b) => b.duration - a.duration).slice(0, 3).map(s => (s.sourceURL || '').split('/').pop().split('?')[0] + ':' + (s.sourceFunctionName || s.invoker || '').slice(0, 40) + ' ' + Math.round(s.duration)).join(' | '),
    e.styleAndLayoutStart ? e.startTime + e.duration - e.styleAndLayoutStart : 0]));
  const want = ${JSON.stringify(marks)};
  const check = () => { let left = 0; for (const k in want) { if (M.marks[k] == null) { if (document.querySelector(want[k])) M.marks[k] = performance.now(); else left++; } } if (!left) mo.disconnect(); };
  const mo = new MutationObserver(check);
  mo.observe(document, { subtree: true, childList: true, attributes: true, attributeFilter: ['class'] });
})()`;

// network bytes by origin for one tab (and the service workers it starts); bytes the service worker serves from
// its cache are counted apart
function netlog(t) {
  const urls = new Map(), sw = new Set(), status = new Map(), log = { byOrigin: {}, swBytes: 0, requests: 0, list: [] };
  const f = m => {
    const p = m.params; if (!p) return;
    if (m.method === 'Network.requestWillBeSent') urls.set(p.requestId, p.request.url);
    else if (m.method === 'Network.responseReceived') { status.set(p.requestId, p.response.status); if (p.response.fromServiceWorker && m.sessionId === t.sessionId) sw.add(p.requestId); }
    else if (m.method === 'Network.loadingFinished') {
      const u = urls.get(p.requestId); if (!u || u.startsWith('data:')) return;
      if (m.sessionId === t.sessionId && sw.has(p.requestId)) { log.swBytes += p.encodedDataLength; return; }
      const o = new URL(u).host.replace(/^localhost:\d+$/, 'site'); log.byOrigin[o] = (log.byOrigin[o] || 0) + p.encodedDataLength; log.requests++;
      log.list.push([u.replace(/^https:\/\/localhost:\d+/, ''), status.get(p.requestId), p.encodedDataLength]);
    }
  };
  listeners.add(f); return { log, stop: () => listeners.delete(f) };
}

async function until(t, test, ms) { const end = Date.now() + ms; while (Date.now() < end) { if (await t.evalJs(test)) return true; await sleep(250); } return false; }

const COLLECT = `(() => {
  const M = window.__pc, fcp = (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime || 0, end = performance.now();
  const tbt = M.lt.filter(([s]) => s >= fcp).reduce((a, [, d]) => a + Math.max(0, d - 50), 0);
  const top = M.loaf.slice().sort((a, b) => b[2] - a[2]).slice(0, 4).map(([s, d, b, w, l]) => Math.round(s) + 'ms +' + Math.round(d) + ' (layout ' + Math.round(l) + '; ' + w + ')');
  return { fcp, lcp: M.lcp, marks: M.marks, tbt, longTasks: M.lt.filter(([s]) => s >= fcp).length, worstTask: Math.max(0, ...M.lt.map(([, d]) => d)), topFrames: top,
    elements: document.getElementsByTagName('*').length, paths: document.querySelectorAll('path').length, height: document.documentElement.scrollHeight, at: end };
})()`;

// one visit to a page: first (cold) or return (warm); the measurements after IDLE ms of reading the first screen
async function visit(t, url, marks) {
  const net = netlog(t);
  await t.send('Page.navigate', { url });
  const ok = await until(t, `!!(window.__pc && Object.keys(${JSON.stringify(marks)}).every(k => __pc.marks[k] != null) && document.readyState === 'complete')`, 120000);
  const r0 = await t.evalJs('Math.max(0, ...Object.values(__pc.marks))');
  await sleep(Math.max(0, IDLE - 0)); // let the page settle as a reader looks at the first screen
  const m = await t.evalJs(COLLECT); net.stop();
  m.ok = ok; m.readyAt = r0; m.bytes = net.log.byOrigin; m.swBytes = net.log.swBytes; m.requests = net.log.requests; m.list = net.log.list;
  return m;
}

// scroll to the bottom with touch gestures, counting main-thread frames and the long ones
async function scroll(t) {
  if (opt.profile) { await t.send('Profiler.enable'); await t.send('Profiler.setSamplingInterval', { interval: 200 }); await t.send('Profiler.start'); }
  await t.evalJs(`(() => { window.__sc = { t0: performance.now(), n: 0, on: true }; const f = () => { if (!__sc.on) return; __sc.n++; requestAnimationFrame(f); }; requestAnimationFrame(f); })()`);
  const t0 = Date.now();
  while (Date.now() - t0 < 90000) {
    const left = await t.evalJs('document.documentElement.scrollHeight - scrollY - innerHeight');
    if (left < 8) break;
    await t.send('Input.synthesizeScrollGesture', { x: 206, y: 600, yDistance: -Math.min(1600, left + 40), speed: 1600, gestureSourceType: 'touch', repeatCount: 1 });
  }
  if (opt.profile) topFunctions((await t.send('Profiler.stop')).profile);
  return t.evalJs(`(() => { __sc.on = false; const t0 = __sc.t0, s = (performance.now() - t0) / 1000, L = __pc.loaf.filter(f => f[0] >= t0);
    return { seconds: s, fps: __sc.n / s, longFrames: L.filter(f => f[1] > 50).length, worstFrame: Math.max(0, ...L.map(f => f[1])), blocking: L.reduce((a, f) => a + f[2], 0),
      top: L.slice().sort((a, b) => b[1] - a[1]).slice(0, 3).map(([s, d, b, w, l]) => Math.round(d) + 'ms (layout ' + Math.round(l) + '; ' + w + ')') }; })()`);
}

// --profile: the functions that took the most main-thread time during the scroll, by their own time
function topFunctions(p) {
  const self = new Map(), dt = new Map(), byId = new Map(p.nodes.map(n => [n.id, n]));
  p.samples.forEach((id, i) => dt.set(id, (dt.get(id) || 0) + (p.timeDeltas[i + 1] || 0)));
  for (const [id, us] of dt) {
    const f = byId.get(id).callFrame, k = f.url ? `${f.functionName || '(anonymous)'} ${f.url.split('/').pop().split('?')[0]}:${f.lineNumber + 1}` : f.functionName;
    if (k !== '(idle)' && k !== '(program)') self.set(k, (self.get(k) || 0) + us);
  }
  const top = [...self].sort((a, b) => b[1] - a[1]).slice(0, 15);
  process.stderr.write('  most main-thread time while scrolling (own time):\n' + top.map(([k, us]) => `    ${(us / 1000).toFixed(0).padStart(6)} ms  ${k}`).join('\n') + '\n');
}

// time from a change to the frame that shows it
const LAT = fn => `(async () => { const t0 = performance.now(); (${fn})(); await new Promise(r => requestAnimationFrame(() => setTimeout(r, 0))); return performance.now() - t0; })()`;
async function interact(t, home) {
  const out = {};
  if (await t.evalJs(`!!document.querySelector('[data-theme-btn]')`)) {
    const a = await t.evalJs(LAT(`() => document.querySelector('[data-theme-btn]').click()`)); await sleep(800);
    const b = await t.evalJs(LAT(`() => document.querySelector('[data-theme-btn]').click()`)); await sleep(800);
    out.theme = (a + b) / 2;
  }
  if (home) {
    await t.evalJs(`document.querySelector('#explore').scrollIntoView()`); await sleep(2500);
    out.goal = await t.evalJs(LAT(`() => { const s = document.querySelector('#ind'); s.value = '06'; s.dispatchEvent(new Event('change')); }`)); await sleep(1200);
    out.search = await t.evalJs(LAT(`() => { const q = document.querySelector('#q'); q.value = 'Sucre'; q.dispatchEvent(new Event('input')); }`));
  }
  return out;
}

// ---------- timing
async function timing(origins) {
  const res = {};
  for (const pg of pages) {
    const [rel, marks] = PAGES[pg]; res[pg] = NAMES.map(() => ({ cold: [], warm: [], scroll: null, act: null }));
    for (let run = 0; run < opt.runs; run++) {
      for (let b = 0; b < origins.length; b++) {
        const { browserContextId: ctx } = await call('Target.createBrowserContext', { disposeOnDetach: true });
        const t = await tab(ctx, true);
        await t.send('Page.addScriptToEvaluateOnNewDocument', { source: INIT(marks) });
        const url = origins[b] + BASE + rel, t0 = Date.now();
        const cold = await visit(t, url, marks); res[pg][b].cold.push(cold);
        if (run === 0 && opt.scroll) { res[pg][b].scroll = await scroll(t); res[pg][b].act = await interact(t, marks === HOME); }
        await sleep(Math.max(0, (MAXAGE + 2) * 1000 - (Date.now() - t0))); // the return visit comes after the files expired
        res[pg][b].warm.push(await visit(t, url, marks));
        await t.close(); await call('Target.disposeBrowserContext', { browserContextId: ctx });
        process.stderr.write(`  ${pg} ${NAMES[b]} run ${run + 1}: ready ${(cold.readyAt / 1000).toFixed(1)} s${cold.ok ? '' : ' (timed out)'}\n`);
      }
    }
  }
  return res;
}
const med = a => { const s = a.filter(x => x != null && isFinite(x)).sort((x, y) => x - y); return s.length ? s[(s.length - 1) >> 1] : NaN; };
const sec = v => isFinite(v) ? (v / 1000).toFixed(2) + ' s' : '–', ms = v => isFinite(v) ? Math.round(v) + ' ms' : '–', kb = v => isFinite(v) ? Math.round(v / 1024) + ' KB' : '–', n = v => isFinite(v) ? String(Math.round(v)) : '–';
function report(res) {
  const lines = [];
  for (const pg of pages) {
    const R = res[pg], rows = [];
    const row = (label, f, fmt, lower = true) => {
      const vals = R.map(f), cells = vals.map(fmt);
      let ch = '';
      if (vals.length === 2 && isFinite(vals[0]) && isFinite(vals[1]) && vals[0]) { const d = (vals[1] - vals[0]) / Math.abs(vals[0]) * 100; ch = (d > 0 ? '+' : '') + d.toFixed(0) + '%'; }
      rows.push([label, ...cells, ch]);
    };
    const C = (b, k) => med(b.cold.map(k)), W = (b, k) => med(b.warm.map(k));
    const other = m => Object.entries(m.bytes).filter(([o]) => o !== 'site').reduce((a, [, v]) => a + v, 0), all = m => Object.values(m.bytes).reduce((a, v) => a + v, 0);
    row('First text (FCP)', b => C(b, m => m.fcp), sec);
    row('Largest paint (LCP)', b => C(b, m => m.lcp), sec);
    if (PAGES[pg][1] === HOME) row('Hero map drawn', b => C(b, m => m.marks.hero), sec);
    const what = { [pg]: 'first map drawn', en: 'story ready', es: 'story ready', sandbox: 'editor ready' }[pg];
    row(what[0].toUpperCase() + what.slice(1), b => C(b, m => m.marks.ready), sec);
    row('Main thread blocked (TBT, 10 s)', b => C(b, m => m.tbt), ms);
    row('Longest task', b => C(b, m => m.worstTask), ms);
    row('Elements after 10 s', b => C(b, m => m.elements), n);
    row('SVG paths after 10 s', b => C(b, m => m.paths), n);
    row('Downloaded, first visit', b => C(b, all), kb);
    row('  of it from other servers', b => C(b, other), kb);
    row('Return visit: ' + what, b => W(b, m => m.marks.ready), sec);
    row('Return visit: FCP', b => W(b, m => m.fcp), sec);
    row('Return visit: downloaded', b => W(b, all), kb);
    if (R[0].scroll) {
      row('Scroll: main-thread frames/s', b => b.scroll && b.scroll.fps, v => isFinite(v) ? v.toFixed(1) : '–', false);
      row('Scroll: frames > 50 ms', b => b.scroll && b.scroll.longFrames, n);
      row('Scroll: worst frame', b => b.scroll && b.scroll.worstFrame, ms);
      row('Scroll: blocked time', b => b.scroll && b.scroll.blocking, ms);
    }
    if (R[0].act) {
      if (R[0].act.theme != null) row('Theme switch', b => b.act && b.act.theme, ms);
      if (R[0].act.goal != null) row('Explorer: change goal', b => b.act && b.act.goal, ms);
      if (R[0].act.search != null) row('Search a name', b => b.act && b.act.search, ms);
    }
    const head = ['/' + PAGES[pg][0], ...NAMES, NAMES.length === 2 ? 'change' : ''];
    const wd = head.map((h, j) => Math.max(h.length, ...rows.map(r => String(r[j]).length)));
    const fmtRow = r => r.map((c, j) => j === 0 ? String(c).padEnd(wd[j]) : String(c).padStart(wd[j])).join('   ');
    lines.push('', fmtRow(head), ...rows.map(fmtRow));
    R.forEach((b, j) => { const f = b.cold[0]; if (f && f.topFrames.length) lines.push(`  ${NAMES[j]}, longest frames of the first visit: ${f.topFrames.join(' · ')}`); });
    R.forEach((b, j) => { if (b.scroll && b.scroll.top.length) lines.push(`  ${NAMES[j]}, longest frames while scrolling: ${b.scroll.top.join(' · ')}`); });
  }
  return lines.join('\n');
}

// ---------- screenshots: the page at each screen height, reduced motion, no throttling
function png(buf) {
  let o = 8, w, h, ct, bd; const idat = [];
  while (o < buf.length) {
    const len = buf.readUInt32BE(o), type = buf.toString('ascii', o + 4, o + 8), d = buf.subarray(o + 8, o + 8 + len);
    if (type === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); bd = d[8]; ct = d[9]; }
    else if (type === 'IDAT') idat.push(d); else if (type === 'IEND') break;
    o += 12 + len;
  }
  if (bd !== 8 || (ct !== 2 && ct !== 6)) throw new Error('unsupported PNG');
  const bpp = ct === 6 ? 4 : 3, stride = w * bpp, src = zlib.inflateSync(Buffer.concat(idat)), out = Buffer.alloc(w * h * 4);
  let prev = Buffer.alloc(stride), cur;
  for (let y = 0; y < h; y++) {
    const f = src[y * (stride + 1)]; cur = Buffer.from(src.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1)));
    for (let x = 0; x < stride; x++) {
      const a = x >= bpp ? cur[x - bpp] : 0, b = prev[x], c = x >= bpp ? prev[x - bpp] : 0;
      const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
      cur[x] = (cur[x] + (f === 1 ? a : f === 2 ? b : f === 3 ? (a + b) >> 1 : f === 4 ? (pa <= pb && pa <= pc ? a : pb <= pc ? b : c) : 0)) & 255;
    }
    for (let x = 0; x < w; x++) { out[(y * w + x) * 4] = cur[x * bpp]; out[(y * w + x) * 4 + 1] = cur[x * bpp + 1]; out[(y * w + x) * 4 + 2] = cur[x * bpp + 2]; out[(y * w + x) * 4 + 3] = bpp === 4 ? cur[x * bpp + 3] : 255; }
    prev = cur;
  }
  return { w, h, data: out };
}
function writePng(file, w, h, rgba) {
  const rows = Buffer.alloc(h * (w * 4 + 1)); for (let y = 0; y < h; y++) rgba.copy(rows, y * (w * 4 + 1) + 1, y * w * 4, (y + 1) * w * 4);
  const chunk = (t, d) => { const b = Buffer.alloc(12 + d.length); b.writeUInt32BE(d.length, 0); b.write(t, 4, 'ascii'); d.copy(b, 8); b.writeUInt32BE(zlib.crc32(Buffer.concat([Buffer.from(t), d])), 8 + d.length); return b; };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 6;
  fs.writeFileSync(file, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]));
}
async function shots(origins) {
  throttle = false;
  const VIEWS = [['phone', 390, 844, 2, true], ['desktop', 1440, 900, 1, false]], summary = [];
  for (const pg of pages) for (const [vn, w, h, dpr, mobile] of VIEWS) {
    const per = [];
    for (let b = 0; b < origins.length; b++) {
      const { browserContextId: ctx } = await call('Target.createBrowserContext', { disposeOnDetach: true });
      const t = await tab(ctx, false), [rel, marks] = PAGES[pg];
      await t.send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile });
      if (mobile) await t.send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
      await t.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }, { name: 'prefers-color-scheme', value: 'light' }] });
      await t.send('Page.addScriptToEvaluateOnNewDocument', { source: INIT(marks) });
      await t.send('Page.navigate', { url: origins[b] + BASE + PAGES[pg][0] });
      await until(t, `!!(window.__pc && Object.keys(${JSON.stringify(marks)}).every(k => __pc.marks[k] != null) && document.readyState === 'complete')`, 60000);
      await t.evalJs('document.fonts.ready.then(() => 1)');
      // walk down once so that every section draws, then back to the top
      const H = await t.evalJs('document.documentElement.scrollHeight');
      for (let y = 0; y < H; y += h) { await t.evalJs(`scrollTo(0, ${y})`); await sleep(500); }
      await t.evalJs('scrollTo(0, 0)'); await sleep(1500);
      const imgs = [], H2 = await t.evalJs('document.documentElement.scrollHeight');
      for (let y = 0, k = 0; y < H2; y += h, k++) {
        await t.evalJs(`scrollTo(0, ${y})`); await sleep(900);
        // the images on screen decoded (one that never comes into view, loading="lazy" in a closed panel, never loads:
        // its decode() would wait for ever), then two frames more: the screen as painted after that
        await t.evalJs(`Promise.race([new Promise(r => setTimeout(r, 5000)), Promise.all([...document.images].filter(i => {
          const b = i.getBoundingClientRect(); return b.bottom > 0 && b.top < innerHeight && b.width > 0; }).map(i => i.decode().catch(() => 0)))]).then(() => 1)`);
        await t.evalJs('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))');
        const s = await t.send('Page.captureScreenshot', { format: 'png' });
        const buf = Buffer.from(s.data, 'base64'), dir = path.join(opt.shots, NAMES[b], pg, vn); fs.mkdirSync(dir, { recursive: true });
        const f = path.join(dir, String(k).padStart(3, '0') + '.png'); fs.writeFileSync(f, buf); imgs.push(f);
      }
      per.push({ imgs, height: H2 }); await t.close(); await call('Target.disposeBrowserContext', { browserContextId: ctx });
    }
    if (per.length === 2) {
      // two loads of the same build already differ by a level or two on the night gradients (dithering) and on a few
      // anti-aliased edges: a pixel counts when a channel moves by more than 2 levels
      let bad = 0, noise = 0, total = 0; const diffs = [];
      if (per[0].height !== per[1].height) summary.push(`${pg} ${vn}: page height ${per[0].height} → ${per[1].height} px`);
      for (let k = 0; k < Math.min(per[0].imgs.length, per[1].imgs.length); k++) {
        const A = png(fs.readFileSync(per[0].imgs[k])), B = png(fs.readFileSync(per[1].imgs[k]));
        if (A.w !== B.w || A.h !== B.h) { diffs.push(`${k}: size differs`); continue; }
        let d = 0; const vis = Buffer.from(A.data);
        for (let i = 0; i < A.data.length; i += 4) {
          const m = Math.max(Math.abs(A.data[i] - B.data[i]), Math.abs(A.data[i + 1] - B.data[i + 1]), Math.abs(A.data[i + 2] - B.data[i + 2]));
          if (m > 2) { d++; vis[i] = 255; vis[i + 1] = 0; vis[i + 2] = 0; } else { if (m) noise++; vis[i] = vis[i] * .3; vis[i + 1] = vis[i + 1] * .3; vis[i + 2] = vis[i + 2] * .3; }
        }
        total += A.w * A.h; bad += d;
        if (d) { const f = path.join(opt.shots, 'diff', pg, vn); fs.mkdirSync(f, { recursive: true }); writePng(path.join(f, String(k).padStart(3, '0') + '.png'), A.w, A.h, vis); diffs.push(`${k}: ${d} px`); }
      }
      summary.push(`${pg} ${vn}: ${bad} of ${total} pixels differ by more than 2 levels (${noise} by 1 or 2)` + (diffs.length ? ` (screens ${diffs.join(', ')}; red in ${path.join(opt.shots, 'diff', pg, vn)})` : ''));
    } else summary.push(`${pg} ${vn}: ${per[0].imgs.length} screens in ${path.join(opt.shots, NAMES[0], pg, vn)}`);
  }
  return summary.join('\n');
}

// ---------- run
const servers = await Promise.all(dists.map(serve));
const origins = servers.map(s => s.origin);
try {
  if (opt.shots) console.log(await shots(origins));
  else {
    const res = await timing(origins);
    console.log(`Phone: 412 x 915 at 2.625x, Slow 4G, CPU 4x slower; median of ${opt.runs} first visit(s); one scroll and the interactions per page.` +
      (NAMES.length === 2 ? `\nbefore: ${dists[0]}\nafter:  ${dists[1]}` : ''));
    console.log(report(res));
    if (opt.json) fs.writeFileSync(opt.json, JSON.stringify({ dists, opt, res }, null, 1));
  }
} finally {
  chrome.kill(); servers.forEach(s => s.srv.close());
  await new Promise(r => { chrome.once('exit', r); setTimeout(r, 3000); });
  try { fs.rmSync(tmp, { recursive: true, force: true }); } catch { /* Chrome may still hold its profile */ }
}
process.exit(0);
