// Render the site's icons and its social-sharing cards with headless Chrome, into site/src/assets/.
//
//   node site/build/make_cards.mjs [path-to-chrome]
//
// Writes icon-32.png and icon-180.png (from favicon.svg), and og_en.png and og_es.png (1200 x 630, the picture a
// link shows when it is pasted into email, chat or social media). The cards read the number of municipalities
// from site/data/estimates.json and the 2024 night image from site/data/, so nothing on them is typed by hand.
// The outputs are committed; the Pages build only copies them. Run this again after changing favicon.svg,
// the night image or the wording below. Needs Node 22 or later (built-in WebSocket) and a local Chrome.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ASSETS = path.join(SITE, 'src', 'assets'), DATA = path.join(SITE, 'data');
const CHROME = process.argv[2] || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const est = JSON.parse(fs.readFileSync(path.join(DATA, 'estimates.json'), 'utf8'));
const nMuni = est.nMuni;

const TEXT = {
  en: { kick: 'Interactive web supplement', title: 'Nighttime lights and sustainable development in Bolivia',
        sub: `${nMuni} municipalities · 2012–2024 · maps, code and AI notebooks` },
  es: { kick: 'Suplemento web interactivo', title: 'Luces nocturnas y desarrollo sostenible en Bolivia',
        sub: `${nMuni} municipios · 2012–2024 · mapas, código y cuadernos de IA` },
};
const FONTS = 'https://fonts.googleapis.com/css2?family=Libre+Caslon+Text:wght@400;700&family=Inter:wght@500;600&display=block';
const night = pathToFileURL(path.join(DATA, 'night_2024.webp')).href;
const icon = pathToFileURL(path.join(ASSETS, 'favicon.svg')).href;

const card = t => `<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="${FONTS}"><style>
html,body{margin:0;width:1200px;height:630px;overflow:hidden}
body{position:relative;color:#eef2ff;font-family:Inter,sans-serif;
  background:radial-gradient(70% 80% at 12% 0%,rgba(78,108,214,.38),transparent 62%),radial-gradient(60% 70% at 95% 100%,rgba(74,52,160,.34),transparent 66%),linear-gradient(180deg,#1b2a5c 0%,#111b3d 55%,#0b1230 100%)}
.stars{position:absolute;inset:0}
.txt{position:absolute;left:68px;top:0;bottom:0;width:560px;display:flex;flex-direction:column;justify-content:center}
.brand{font:700 40px "Libre Caslon Text",serif;letter-spacing:-.01em}.brand i{font-style:normal;color:#f08a4b}
.kick{margin:34px 0 0;font:600 19px Inter,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#8fdbe6}
h1{margin:14px 0 0;font:400 52px/1.1 "Libre Caslon Text",serif;letter-spacing:-.012em}
.sub{margin:26px 0 0;font:500 21px/1.45 Inter,sans-serif;color:#c9d2ee}
.rule{width:84px;height:3px;background:#fde725;border-radius:2px;margin-top:30px;box-shadow:0 0 18px rgba(253,231,37,.6)}
.plate{position:absolute;right:46px;top:55px;width:520px;height:520px;border-radius:50%;
  background:radial-gradient(circle at 50% 44%,#101a3c,#050813 70%);box-shadow:inset 0 0 60px rgba(0,0,0,.8),0 0 0 1px rgba(223,230,255,.16),0 0 90px -10px rgba(127,214,228,.22);
  display:flex;align-items:center;justify-content:center;overflow:hidden}
.plate img{height:440px;filter:drop-shadow(0 0 6px rgba(253,200,80,.55)) brightness(1.15)}
</style></head><body><canvas class="stars" width="1200" height="630"></canvas>
<div class="txt"><div class="brand">NTL<i>4</i>SDG</div><p class="kick">${t.kick}</p><h1>${t.title}</h1><div class="rule"></div><p class="sub">${t.sub}</p></div>
<div class="plate"><img src="${night}" alt=""></div>
<script>
const c=document.querySelector('canvas').getContext('2d');let s=7;const r=()=>(s=(s*16807)%2147483647)/2147483647;
for(let i=0;i<260;i++){const x=r()*1200,y=r()*630,a=.15+r()*.6,z=r()<.08?1.6:.8;c.fillStyle='rgba(230,236,255,'+a+')';c.beginPath();c.arc(x,y,z,0,7);c.fill();}
</script></body></html>`;
const iconPage = (size, bg) => `<!DOCTYPE html><html><head><style>html,body{margin:0;background:${bg}}img{display:block;width:${size}px;height:${size}px}</style></head><body><img src="${icon}"></body></html>`;

const PORT = 9400 + Math.floor(Math.random() * 400);
const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'n4s-cards-'));
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${prof}`, '--no-first-run',
  '--hide-scrollbars', '--allow-file-access-from-files', 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let v; for (let i = 0; i < 60 && !v; i++) { try { v = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json(); } catch { await sleep(200); } }
if (!v) { console.error('Chrome did not start: pass its path as the first argument'); process.exit(1); }
const ws = new WebSocket(v.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const wait = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } };
const raw = (method, params = {}, sessionId) => new Promise(r => { const i = ++id; wait.set(i, r); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
const { result: { targetId } } = await raw('Target.createTarget', { url: 'about:blank' });
const { result: { sessionId } } = await raw('Target.attachToTarget', { targetId, flatten: true });
const send = (m, p) => raw(m, p, sessionId).then(r => r.result);
await send('Page.enable'); await send('Runtime.enable');

async function shoot(html, w, h, out, transparent) {
  const f = path.join(prof, 'page.html'); fs.writeFileSync(f, html);
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setDefaultBackgroundColorOverride', transparent ? { color: { r: 0, g: 0, b: 0, a: 0 } } : {});
  await send('Page.navigate', { url: pathToFileURL(f).href });
  // wait for the fonts and the images, then one more frame
  await send('Runtime.evaluate', { expression: `(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode().catch(()=>0)));await new Promise(r=>setTimeout(r,300));return 1})()`, awaitPromise: true });
  const shot = await send('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 0, width: w, height: h, scale: 1 } });
  fs.writeFileSync(path.join(ASSETS, out), Buffer.from(shot.data, 'base64'));
  console.log('wrote', path.relative(SITE, path.join(ASSETS, out)));
}
await shoot(iconPage(32, 'transparent'), 32, 32, 'icon-32.png', true);
await shoot(iconPage(180, '#0b1230'), 180, 180, 'icon-180.png', false);
for (const l of ['en', 'es']) await shoot(card(TEXT[l]), 1200, 630, `og_${l}.png`, false);
chrome.kill(); await new Promise(r => { chrome.once('exit', r); setTimeout(r, 3000); });
try { fs.rmSync(prof, { recursive: true, force: true }); } catch { /* Chrome may still hold its profile; the OS cleans its temp folder */ }
process.exit(0);
