/* NTL4SDG: the home page's own script (hero, glance, bands, timelapse, departments, profile, build your index,
   shareable views, full-screen map, data tables). It runs after story.js, whose N4Story.init hands it the data
   through the hooks object at the end. Kept out of the page so that the English and Spanish pages share one copy
   that browsers and the service worker keep. */
{
const $ = s => document.querySelector(s), T = N4S.t, F = N4S.fmt, esc = N4S.esc;
window.__n4sFrames = window.__n4sFrames || 0;
const lum = h => { const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
const inkOn = h => (1.05 / (lum(h) + .05)) >= 4.5 ? '#ffffff' : '#111111';
const ART = ''; // the page's address when it runs inside a claude.ai viewer's frame, for links copied there; empty on the site
let api, D;

// ---------- reading progress and the section in view
const pgl = $('#pgl'); let pq = 0;
// the page's height, kept up to date by an observer, so scrolling never has to ask the browser for a fresh layout
let docH = document.documentElement.scrollHeight;
new ResizeObserver(() => { docH = document.documentElement.scrollHeight; }).observe(document.body);
const progress = () => { pq = 0; const f = scrollY / Math.max(1, docH - innerHeight); pgl.style.transform = `scaleX(${Math.max(0, Math.min(1, f))})`; };
addEventListener('scroll', () => { if (!pq) pq = requestAnimationFrame(progress); }, { passive: true });
const navLinks = [...document.querySelectorAll('header nav a[href^="#"]')];
const navIO = new IntersectionObserver(es => es.forEach(e => {
  if (!e.isIntersecting) return;
  navLinks.forEach(a => { if (a.getAttribute('href') === '#' + e.target.id) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
}), { rootMargin: '-35% 0px -60% 0px' });
navLinks.forEach(a => { const s = document.querySelector(a.getAttribute('href')); if (s) navIO.observe(s); });

// ---------- night bands: a midnight-blue starfield each (made as a reader nears it), numbers that rise and count up once
document.querySelectorAll('.band').forEach(b => N4S.lazy(b, () => N4Sky.create(b.querySelector('canvas'), { seed: +b.dataset.seed, tilt: +b.dataset.tilt || 1, density: 0.0006, constellations: 4 })));
function countUp(el) {
  const k = el.dataset.count; if (!k || !D) return;
  const target = N4S.estNum(k), txt = N4S.estFmt(k), dec = (txt.split(/[.,]/)[1] || '').length;
  if (!N4S.motion.on || !isFinite(target)) { el.textContent = txt; return; }
  const t0 = performance.now(), dur = 1400;
  const tick = now => { const u = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - u, 3); el.textContent = F(target * e, dec); if (u < 1) requestAnimationFrame(tick); else el.textContent = txt; };
  requestAnimationFrame(tick);
}
const bandIO = new IntersectionObserver(es => es.forEach(e => {
  if (!e.isIntersecting || e.target.classList.contains('in')) return;
  e.target.classList.add('in'); const big = e.target.querySelector('[data-count]'); if (big) countUp(big);
}), { threshold: 0.35 });
function bands() {
  document.querySelectorAll('[data-count]').forEach(el => { el.textContent = N4S.estFmt(el.dataset.count); });
  const n = N4S.IND.filter(k => k !== 'total').length, es = N4S.lang === 'es';
  $('#nGoals').firstChild.textContent = String(n);
  const best = N4S.est('goalBestOlsInitial'), loo = N4S.estFmt('looBestOlsInitial');
  $('#goalSay').innerHTML = es
    ? `La luz no sigue a todos los objetivos por igual. El mejor es <b>${N4S.nb(esc(best.replace('SDG', 'ODS')))}</b>, con un R² fuera de muestra de <b>${esc(loo)}</b>; en otros es casi cero o incluso negativo.`
    : `Light does not track every goal alike. The best is <b>${N4S.nb(esc(best))}</b>, with an out-of-sample R² of <b>${esc(loo)}</b>; for others it is near zero or even negative.`;
}

// ---------- story: source line under the figure, scatter in the map's classes
function srcFor(s) {
  const es = N4S.lang === 'es';
  if (s.night) return es ? 'Fuente: NTL4Bolivia v2.2, radiancia anual tipo VIIRS.' : 'Source: NTL4Bolivia v2.2, annual VIIRS-like radiance.';
  if (s.show === 'map' && s.layer[0] === 'index') return es ? 'Fuente: Atlas de los ODS en Bolivia 2026. Límites: GDO-Bolivia.' : 'Source: Atlas de los ODS en Bolivia 2026. Boundaries: GDO-Bolivia.';
  if (s.show === 'sc') return es ? 'Fuentes: Atlas de los ODS en Bolivia 2026; NTL4Bolivia v2.2. Ajuste: estimaciones del artículo.' : 'Sources: Atlas de los ODS en Bolivia 2026; NTL4Bolivia v2.2. Fit: the paper\'s estimates.';
  return es ? 'Fuente: estimaciones del artículo (paquete de replicación).' : 'Source: the paper\'s estimates (replication package).';
}
const indexLayer = p => N4S.layer('index', 'total', p);

// ---------- shareable views: a plain #name such as #explore-sdg16-2024-slope-bo-02-01-01
const PER = { initial: '2012', final: '2024', change: 'change' }, PER_R = { '2012': 'initial', '2024': 'final', change: 'change' };
let lastView = null, armed = false;
function viewName() { const ex = api.ex; return ['explore', ex.ind === 'total' ? 'total' : 'sdg' + ex.ind, PER[ex.panel], ex.layer, D.muni.id[ex.sel].toLowerCase()].join('-'); }
function parseView(h) {
  const m = /^#?explore-(total|sdg(\d{2}))-(2012|2024|change)-(index|light|slope|gain)-(bo-\d{2}-\d{2}-\d{2})$/.exec(h || '');
  if (!m) return null;
  const ind = m[1] === 'total' ? 'total' : m[2]; if (!N4S.IND.includes(ind)) return null;
  const sel = D.muni.id.findIndex(x => x.toLowerCase() === m[5]);
  return { ind, panel: PER_R[m[3]], layer: m[4] === 'gain' && ind !== 'total' ? 'slope' : m[4], sel: sel >= 0 ? sel : null };
}
function applyView(v, scroll) {
  const ex = api.ex; ex.ind = v.ind; ex.panel = v.panel; ex.layer = v.layer; if (v.sel != null) ex.sel = v.sel;
  $('#ind').value = ex.ind; api.explore(); api.pickEx(ex.sel); lastView = viewName();
  if (scroll) requestAnimationFrame(() => N4S.jump($('#explore')));
}
function writeView() {
  if (!armed) return;
  const n = viewName(); if (n === lastView) return; lastView = n;
  try { location.replace('#' + n); } catch (e) { /* the frame may refuse; the view still works */ }
}
addEventListener('hashchange', () => { if (!D) return; const v = parseView(location.hash); if (v && location.hash.slice(1) !== lastView) applyView(v, true); });
function flash(msg) { const m = $('#sharemsg'); m.textContent = msg; clearTimeout(flash.t); flash.t = setTimeout(() => { m.textContent = ''; }, 2600); }
$('#share').onclick = async () => {
  if (!D) return;
  armed = true; lastView = null; writeView();
  const base = window.top === window.self ? location.href.split('#')[0] : (ART || location.href.split('#')[0]), url = base + '#' + viewName(), es = N4S.lang === 'es';
  const box = $('#shareurl');
  try { await navigator.clipboard.writeText(url); box.hidden = true; flash(es ? 'Enlace copiado' : 'Link copied'); }
  catch (e) { box.hidden = false; box.value = url; box.focus(); box.select(); flash(es ? 'Copie el enlace de abajo' : 'Copy the link below'); }
};

// ---------- full-screen explorer map
let fsMap = null, fsOpener = null, fsFull = false;
function fsSync() {
  if (!fsMap || $('#fs').hidden) return;
  const L = api.exLayer, ex = api.ex;
  fsMap.setLayer(L); fsMap.setSelected(ex.sel); N4S.legend($('#fsleg'), L);
  $('#fsTitle').textContent = `${N4S.goalName(ex.ind)} · ${T('panel.' + ex.panel)} · ${T('layer.' + ex.layer)}`;
}
function fsOpen() {
  const ov = $('#fs'); fsOpener = document.activeElement; ov.hidden = false; document.documentElement.classList.add('fs-open');
  if (!fsMap) fsMap = N4S.mapView($('#fsmap'), { zoom: true, labels: true, furniture: true, onClick: i => api.pickEx(i),
    height: w => Math.max(240, Math.min(Math.round(w * N4S.aspect()), innerHeight - $('.fsbar').offsetHeight - 210)) });
  fsMap.redraw(); fsSync(); $('#fsclose').focus();
  try { const p = ov.requestFullscreen ? ov.requestFullscreen() : null; if (p && p.then) p.then(() => { fsFull = true; }, () => { }); } catch (e) { /* the overlay works without it */ }
}
function fsClose() {
  const ov = $('#fs'); if (ov.hidden) return;
  if (document.fullscreenElement) { try { document.exitFullscreen(); } catch (e) { } }
  fsFull = false; ov.hidden = true; document.documentElement.classList.remove('fs-open');
  if (fsOpener && fsOpener.focus) fsOpener.focus();
}
$('#fsopen').onclick = fsOpen; $('#fsclose').onclick = fsClose;
$('#zin').onclick = () => fsMap && fsMap.zoomBy(1.6); $('#zout').onclick = () => fsMap && fsMap.zoomBy(1 / 1.6); $('#zreset').onclick = () => fsMap && fsMap.zoomReset();
document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement && fsFull) { fsFull = false; fsClose(); } else if (fsMap && !$('#fs').hidden) fsMap.redraw(); });
addEventListener('resize', () => { if (fsMap && !$('#fs').hidden) fsMap.redraw(); });
$('#fs').addEventListener('keydown', e => {
  if (e.key === 'Escape') { e.preventDefault(); fsClose(); return; }
  if (e.key !== 'Tab') return;
  const f = [...$('#fs').querySelectorAll('button')].filter(b => !b.disabled), a = f[0], z = f[f.length - 1];
  if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
});

// ---------- profile and build-your-own index
const st = { a: 161, b: 159, bp: 'initial', on: null };
const GOALS = N4S.IND.filter(k => k !== 'total');
const PT = k => T('panel.' + k);
let bs;
function card(el, i) {
  const es = N4S.lang === 'es';
  const rk = k => N4S.rankOf(D.muni.y[k]['2024'], i);
  el.innerHTML = `<h3>${esc(D.muni.name[i])}</h3><p class="sub">${esc(D.muni.dept[i])} · ${esc(T('lbl.light12'))} ${F(D.muni.ntl['2012'][i], 2)} → 2024 ${F(D.muni.ntl['2024'][i], 2)}&nbsp;${esc(T('lbl.radiance'))}</p>
    <div class="prow h"><span>${esc(T('lbl.indicator'))}</span><span class="n">2012 → 2024</span><span class="n">${esc(es ? 'Puesto' : 'Rank')}</span><span class="n">${esc(es ? 'Luz' : 'Light')}</span></div>
    ${N4S.IND.map(k => { const y = D.muni.y[k], d = y['2024'][i] - y['2012'][i], L = N4S.localOf(k, 'initial'), sig = L.sig[i], pos = L.b[i] > 0, col = pos ? '#21918c' : '#c4570d';
      return `<div class="prow"><span class="lab">${N4S.goalTile(k, { size: 'sm', alt: false })}<span class="nm">${esc(k === 'total' ? N4S.goalName('total') : N4S.GOAL[k][N4S.lang])}</span></span><span class="n">${F(y['2012'][i], 0)} → ${F(y['2024'][i], 0)} <span class="${d >= 0 ? 'up' : 'dn'}" aria-label="${d >= 0 ? (es ? 'sube' : 'up') : (es ? 'baja' : 'down')}">${d >= 0 ? '▲' : '▼'}</span></span><span class="n">${rk(k)}</span><span class="n" title="${esc(T('lbl.slope'))} ${F(L.b[i], 2)}"><span class="dot" style="background:${sig ? col : 'transparent'};border:2px solid ${col}"></span></span></div>`; }).join('')}
    <div class="spkbox"><p class="note" style="margin:0 0 4px">${esc(T('lbl.series'))}, ${esc(T('lbl.radiance'))}</p><div class="spk"></div></div>`;
  N4S.sparkline(el.querySelector('.spk'), i, { h: 70 });
}
// the goals and the light series arrive after the story has started (N4S.load, 'later'): these wait for them
let profWait = false, buildWait = false;
// the sections below the story, drawn as a reader nears them (N4S.lazy); a theme or language change redraws those near
let secProf = null, secBuild = null, secTL = null, secSP = null, secGal = null;
function profile() {
  if (!D.goalsLoaded || !D.series) { if (!profWait) { profWait = true; D.allReady.then(() => { profWait = false; profile(); }); } return; }
  if (secProf) secProf.mark();
  card($('#pca'), st.a); card($('#pcb'), st.b);
}
function build() {
  if (!D.goalsLoaded) { if (!buildWait) { buildWait = true; D.goalsReady.then(() => { buildWait = false; build(); }); } return; }
  if (secBuild) secBuild.mark();
  // each goal's UN icon stays whole and unaltered: the frame and the label under it say whether it is in the index
  const inL = N4S.lang === 'es' ? ['incluido', 'fuera'] : ['in', 'out'];
  $('#bchips').innerHTML = GOALS.map(k => `<button type="button" class="chip" data-k="${k}" aria-pressed="${st.on.has(k)}" title="${esc(N4S.goalName(k))}" aria-label="${esc(N4S.goalName(k))}">${N4S.goalTile(k, { alt: false })}<span class="st" aria-hidden="true">${st.on.has(k) ? '✓ ' + inL[0] : inL[1]}</span></button>`).join('');
  $('#bchips').onclick = e => { const b = e.target.closest('button'); if (!b) return; const k = b.dataset.k; if (st.on.has(k) && st.on.size > 1) st.on.delete(k); else st.on.add(k); build(); };
  api.seg($('#bpanel'), N4S.PANELS, st.bp, PT, p => { st.bp = p; build(); });
  const ks = [...st.on], p = st.bp, x = N4S.xOf(p);
  const y = x.map((_, i) => d3.mean(ks, k => N4S.yOf(k, p)[i]));
  buildData = { p, x, y, n: ks.length }; ntRefresh('build');
  const sd = a => d3.deviation(a), r = N4S.ols(x, y), tot = N4S.ols(x, N4S.yOf('total', p)), es = N4S.lang === 'es';
  bs.set({ x, y, line: { a: r.a, b: r.b }, xlabel: p === 'change' ? T('lbl.dx') : T('lbl.x'), ylabel: es ? `Su índice ODS (${ks.length} objetivos)` : `Your SDG index (${ks.length} goals)` });
  $('#bout').innerHTML = `<div><b>${F(r.r2, 2)}</b><span>${esc(es ? 'R² de su índice ODS sobre la luz' : 'R² of your SDG index on light')}</span></div><div><b>${F(tot.r2, 2)}</b><span>${esc(es ? 'R² del índice ODS total del Atlas' : 'R² of the Atlas total SDG index')}</span></div><div><b>${F(r.b * sd(x) / sd(y), 2)}</b><span>${esc(es ? 'Pendiente estandarizada' : 'Standardized slope')}</span></div><div><b>${ks.length}</b><span>${esc(es ? 'objetivos promediados' : 'goals averaged')}</span></div>`;
}

// ---------- "View the numbers": the data behind each chart, as a sortable table
const still = on => document.documentElement.classList.toggle('n4s-still', !on); still(N4S.motion.on); N4S.motion.onChange(still);
const MU = () => T('lbl.muni'), DE = () => T('lbl.dept');
const sw = (L, v) => v == null || !isFinite(v) ? '' : `<i class="sw" style="background:${L.color(v)}"></i>`;
const clsCol = L => ({ label: T('lbl.class'), num: true, html: (c, r) => c == null ? '–' : `${c}${sw(L, r.v)}` });
function storyNums() {
  const s = api && api.S[api.cur]; if (!s) return null;
  const es = N4S.lang === 'es', names = D.muni.name, dep = D.muni.dept;
  if (s.night) return { caption: T('lbl.radiance'), cols: [{ label: MU() }, { label: DE() }, { label: `${es ? 'Luz' : 'Light'} ${s.night}, ${T('lbl.radiance')}`, num: true, fmt: v => F(v, 3) }], rows: names.map((n, i) => [n, dep[i], D.muni.ntl[s.night][i]]) };
  if (s.show === 'map') {
    const L = N4S.layer(s.layer[0], 'total', s.layer[1]), sig = L.hatch;
    const cols = [{ label: MU() }, { label: DE() }, { label: L.legend.unit, num: true, fmt: v => N4S.fmtVal(L, v) }, clsCol(L)];
    if (sig) cols.push({ label: T('lbl.sig'), html: v => v ? (es ? 'sí' : 'yes') : 'no' });
    return { caption: L.legend.unit, cols, rows: names.map((n, i) => { const v = L.values[i], r = [n, dep[i], v, v == null || !isFinite(v) ? null : L.classOf(v) + 1]; if (sig) r.push(!sig[i]); r.v = v; return r; }) };
  }
  if (s.show === 'sc') {
    const p = s.panel, x = N4S.xOf(p), y = N4S.yOf('total', p), L = indexLayer(p);
    return { caption: T('panel.' + p), cols: [{ label: MU() }, { label: DE() }, { label: p === 'change' ? T('lbl.dx') : T('lbl.x'), num: true, fmt: v => F(v, 2) }, { label: p === 'change' ? T('lbl.dy') : T('lbl.y'), num: true, fmt: v => F(v, 1) }, clsCol(L)],
      rows: names.map((n, i) => { const v = L.values[i], r = [n, dep[i], x[i], y[i], v == null ? null : L.classOf(v) + 1]; r.v = v; return r; }) };
  }
  if (s.show === 'bars') return { caption: T('lbl.loo'), cols: [{ label: T('lbl.panel') }, { label: es ? 'Modelo' : 'Model' }, { label: T('lbl.loo'), num: true, fmt: v => F(v, 2) }],
    rows: ['initial', 'change'].flatMap(p => N4S.models(p).map(m => [T('panel.' + p + '.long'), T('model.' + m.key), m.loo])) };
  return { caption: es ? 'Pendiente de solo luz, 2012' : 'Slope of light alone, 2012', cols: [{ label: T('lbl.indicator') }, { label: es ? 'Pendiente (DE)' : 'Slope (SD)', num: true, fmt: v => F(v, 2) }, { label: es ? 'IC 95 %, bajo' : '95% CI, low', num: true, fmt: v => F(v, 2) }, { label: es ? 'IC 95 %, alto' : '95% CI, high', num: true, fmt: v => F(v, 2) }],
    rows: N4S.IND.map(k => { const g = N4S.goalFit(k, 'initial'); return [N4S.goalName(k), g.b_ols_std, g.ci_lo_ols_std, g.ci_hi_ols_std]; }), note: es ? 'Intervalos con errores de Conley, 200 km.' : 'Intervals with Conley errors, 200 km.' };
}
function exNums() {
  const L = api && api.exLayer, ex = api && api.ex; if (!L) return null;
  const x = N4S.xOf(ex.panel), y = N4S.yOf(ex.ind, ex.panel), dy = ex.layer !== 'index';
  const cols = [{ label: MU() }, { label: DE() }, { label: ex.panel === 'change' ? T('lbl.dx') : T('lbl.x'), num: true, fmt: v => F(v, 2) }, { label: N4S.goalName(ex.ind, true) + (ex.panel === 'change' ? ' Δ' : ''), num: true, fmt: v => F(v, 1) }];
  if (dy) cols.push({ label: T('layer.' + ex.layer), num: true, fmt: v => N4S.fmtVal(L, v) });
  cols.push(clsCol(L));
  return { caption: `${N4S.goalName(ex.ind)} · ${T('panel.' + ex.panel)} · ${T('layer.' + ex.layer)}`, cols,
    rows: D.muni.name.map((n, i) => { const v = L.values[i], r = [n, D.muni.dept[i], x[i], y[i]]; if (dy) r.push(v); r.push(v == null || !isFinite(v) ? null : L.classOf(v) + 1); r.v = v; return r; }) };
}
let deptRows = null, deptNat = null, buildData = null;
function deptNums() {
  if (!deptRows) return null; const es = N4S.lang === 'es';
  return { caption: es ? 'Pendiente por departamento' : 'Slope by department', cols: [{ label: DE() }, { label: es ? 'Pendiente' : 'Slope', num: true, fmt: v => F(v, 2) }, { label: es ? 'Error HC1' : 'HC1 error', num: true, fmt: v => F(v, 2) }, { label: es ? 'Municipios' : 'Municipalities', num: true, fmt: v => String(v) }, { label: T('lbl.sig'), html: v => v ? (es ? 'sí' : 'yes') : 'no' }],
    rows: deptRows.map(({ d, r }) => [d, r.b, r.se, r.n, Math.abs(r.b) > 1.96 * r.se]), note: (es ? 'Pendiente nacional: ' : 'National slope: ') + F(deptNat.b, 2) + '. ' + T('lbl.notpaper') };
}
function buildNums() {
  if (!buildData) return null; const es = N4S.lang === 'es', p = buildData.p;
  return { caption: es ? 'Su índice ODS' : 'Your SDG index', cols: [{ label: MU() }, { label: DE() }, { label: p === 'change' ? T('lbl.dx') : T('lbl.x'), num: true, fmt: v => F(v, 2) }, { label: es ? `Su índice ODS (${buildData.n} objetivos)` : `Your SDG index (${buildData.n} goals)`, num: true, fmt: v => F(v, 1) }],
    rows: D.muni.name.map((n, i) => [n, D.muni.dept[i], buildData.x[i], buildData.y[i]]), note: T('lbl.notpaper') };
}
const NT = {};
function wireNums() { NT.story = N4S.numbers($('#nstory'), storyNums); NT.ex = N4S.numbers($('#nex'), exNums); NT.dept = N4S.numbers($('#ndept'), deptNums); NT.build = N4S.numbers($('#nbuild'), buildNums); }
const ntRefresh = k => { if (NT[k]) NT[k].refresh(); };


// ---------- how to cite (anonymized while the paper is under review)
let CITES = null;
function cites() {
  const box = $('#cites'); if (!box || !CITES) return; const es = N4S.lang === 'es';
  box.innerHTML = CITES.map((c, j) => `<div class="card cite"><p class="citek sc">${esc(c[N4S.lang])}</p><p class="citet">${esc(c.who)} (${esc(c.year)}). <i>${esc(c.title)}</i>. ${esc(c['rest_' + N4S.lang])}</p><div class="citeact"><button type="button" class="n4s-copy txt" data-j="${j}" aria-label="${esc((es ? 'Copiar la cita: ' : 'Copy the citation: ') + c[N4S.lang])}"></button></div><div class="citebib" data-j="${j}"></div></div>`).join('');
  box.querySelectorAll('.n4s-copy.txt').forEach(b => { const c = CITES[+b.dataset.j]; N4S.copyButton(b, `${c.who} (${c.year}). ${c.title}. ${c['rest_' + N4S.lang]}`); });
  box.querySelectorAll('.citebib').forEach(el => N4S.codeBlock(el, CITES[+el.dataset.j].bib, 'bib', 'BibTeX'));
}
fetch(N4S.asset('cite.json')).then(r => r.json()).then(c => { CITES = c; cites(); }).catch(() => { });
N4S.onLang(cites);

// the sticky story stage sits just below the header, whose height changes when the menu wraps on phones
new ResizeObserver(() => document.documentElement.style.setProperty('--hh', $('header').offsetHeight + 'px')).observe($('header'));

// ---------- the map circle: the night image inside a slowly turning star-chart dial
function ringSVG(id) {
  const t = d3.range(0, 360, 5).map(a => { const r1 = 196, r2 = a % 30 ? 189 : 181, q = (a - 90) * Math.PI / 180, f = v => v.toFixed(2); return `<line${a % 30 ? '' : ' class="maj"'} x1="${f(200 + r1 * Math.cos(q))}" y1="${f(200 + r1 * Math.sin(q))}" x2="${f(200 + r2 * Math.cos(q))}" y2="${f(200 + r2 * Math.sin(q))}"/>`; }).join('');
  return `<svg class="ring" viewBox="0 0 400 400" aria-hidden="true"><defs><radialGradient id="bz-${id}" cx="50%" cy="50%" r="50%"><stop offset=".86" stop-color="#080d20"/><stop offset=".93" stop-color="#17224a"/><stop offset="1" stop-color="#0e1633"/></radialGradient></defs><circle cx="200" cy="200" r="199.5" fill="url(#bz-${id})"/><circle class="edge" cx="200" cy="200" r="176"/><circle class="edge" cx="200" cy="200" r="199.5"/></svg><div class="spinbox"><svg class="ring spin" viewBox="0 0 400 400" aria-hidden="true">${t}</svg></div>`;
}
function makePlate(host, id) {
  host.classList.add('plate');
  host.innerHTML = ringSVG(id) + '<div class="disc"><div class="pm"></div></div>';
  const pm = host.querySelector('.pm'), m = N4S.mapView(pm, { tip: false, labels: 'always', night: true, height: w => Math.round(w * N4S.aspect()) });
  m.setFill(() => 'transparent');
  let year = null, timer = 0, cmp = null;
  // the 2012 | 2024 split: the 2024 image over the 2012 one, cut at a line the reader drags (or moves with the arrow keys)
  function buildCompare() {
    const disc = host.querySelector('.disc'), pm2 = document.createElement('div');
    pm2.className = 'pm pm2'; pm2.setAttribute('aria-hidden', 'true'); disc.appendChild(pm2);
    const m2 = N4S.mapView(pm2, { tip: false, labels: false, night: true, shapes: false, height: w => Math.round(w * N4S.aspect()) });
    m2.setFill(() => 'transparent');
    disc.insertAdjacentHTML('beforeend', '<input class="cmprng" type="range" min="0" max="100" step="1" value="50"><div class="cmpline"><i><svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="M7 5l-4 5 4 5M13 5l4 5-4 5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></i></div><span class="cmptag a">2012</span><span class="cmptag b">2024</span>');
    const rng = disc.querySelector('.cmprng'), line = disc.querySelector('.cmpline');
    const set = v => { pm2.style.clipPath = `inset(0 0 0 ${v}%)`; line.style.left = `calc(10% + ${0.8 * v}%)`; };
    rng.addEventListener('input', () => set(+rng.value)); set(50);
    cmp = { m2, rng, label() { rng.setAttribute('aria-label', N4S.lang === 'es' ? 'Deslice entre 2012 (izquierda) y 2024 (derecha)' : 'Slide between 2012 (left) and 2024 (right)'); } };
  }
  return {
    m, host, pm, get year() { return year; },
    lights(e) { m.lights(e); if (cmp) cmp.m2.lights(e); },
    compare(on, meta) {
      if (on && !cmp) buildCompare();
      host.classList.toggle('cmp', !!on);
      if (!on) return;
      cmp.label(); year = null; m.lights(1); this.show('2012', meta);
      cmp.m2.setImage(N4S.asset('night_2024.webp'), meta.bounds); cmp.m2.lights(1);
    },
    show(y, meta) { // swap the year's image, with a short fade unless motion is off
      if (y === year) return; const first = year == null; year = y; clearTimeout(timer);
      const go = () => { m.setImage(N4S.asset('night_' + y + '.webp'), meta.bounds); pm.style.opacity = ''; };
      if (first || !N4S.motion.on) { go(); return; }
      pm.style.opacity = 0; timer = setTimeout(go, 220);
    }
  };
}
const stillPlates = on => document.querySelectorAll('.plate').forEach(p => p.classList.toggle('still', !on));
let heroP, heroYear = 'cmp', introOn = false; // the hero opens on the 2012 | 2024 split
function heroYears() {
  $('#heroYear').setAttribute('aria-label', N4S.lang === 'es' ? 'Año' : 'Year');
  api.seg($('#heroYear'), ['2012', '2024', 'cmp'], heroYear, y => y === 'cmp' ? (N4S.lang === 'es' ? 'Comparar' : 'Compare') : y, y => {
    introOn = false; heroP.lights(1); heroYear = y; heroYears();
    if (y === 'cmp') heroP.compare(true, api.meta); else { heroP.compare(false); heroP.show(y, api.meta); }
  });
}
// the lights come on: both halves of the split appear brightest places first (once, with motion on)
async function heroIntro(meta) {
  heroP.compare(true, meta);
  if (!N4S.motion.on || location.hash) return;
  const load = y => { const im = new Image(); im.src = N4S.asset('night_' + y + '.webp'); return im.decode().catch(() => { }); };
  introOn = true; heroP.lights(12);
  await Promise.all([load('2012'), load('2024')]); await new Promise(r => setTimeout(r, 250));
  const t0 = performance.now(), dur = 2400;
  await new Promise(done => {
    const tick = now => {
      if (!introOn) { heroP.lights(1); done(); return; }
      const u = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - u, 3); heroP.lights(12 - 11 * e);
      if (u < 1) requestAnimationFrame(tick); else done();
    };
    requestAnimationFrame(tick);
  });
  introOn = false;
}

// ---------- at a glance: four numbers of the paper, each read from its estimates, and the 15 goals as a strip
const GLANCE = [
  { k: 'betaOlsInitial', c: 'var(--accent)', en: ['Slope in 2012', 'Points of the SDG index for each unit of log light: one national line (OLS).'], es: ['Pendiente en 2012', 'Puntos del índice ODS por cada unidad de log de luz: una sola recta nacional (MCO).'] },
  { k: 'looMgwrInitial', c: 'var(--accent2)', en: ['Out-of-sample R² when the slope varies by place', () => `MGWR, 2012, against ${N4S.estFmt('looOlsInitial')} for the national line.`], es: ['R² fuera de muestra con pendientes locales', () => `MGWR, 2012, frente a ${N4S.estFmt('looOlsInitial')} con la recta nacional.`] },
  { range: ['slopeMinMgwrInitial', 'slopeMaxMgwrInitial'], c: 'var(--gc3)', en: ['Range of local slopes, 2012', () => `Positive in ${N4S.estFmt('nPosMgwrInitial', 0)} of ${N4S.estFmt('nMuni', 0)} municipalities.`], es: ['Rango de pendientes locales, 2012', () => `Positivas en ${N4S.estFmt('nPosMgwrInitial', 0)} de ${N4S.estFmt('nMuni', 0)} municipios.`] },
  { k: 'rsqOlsChange', c: 'var(--gc4)', en: ['R² in change, 2012 to 2024', 'Brightening explains little of the change in the SDG index.'], es: ['R² en el cambio, 2012 a 2024', 'Iluminarse más explica poco del cambio en el índice ODS.'] }
];
function glance() {
  const box = $('#gcards'); if (!box) return;
  const L = N4S.lang, val = g => g.range ? `${N4S.estFmt(g.range[0])}–${N4S.estFmt(g.range[1])}` : N4S.estFmt(g.k);
  box.innerHTML = GLANCE.map(g => { const [t, d] = g[L];
    return `<a class="card gc" href="#story" style="--gcc:${g.c}"><b${g.k ? ` data-count="${g.k}"` : ''}>${esc(val(g))}</b><span class="gt">${esc(t)}</span><span class="gd">${esc(typeof d === 'function' ? d() : d)}</span></a>`; }).join('');
  const strip = $('#gstrip');
  strip.innerHTML = GOALS.map(k => `<a href="#explore" data-k="${k}" aria-label="${esc((L === 'es' ? 'Ver en el mapa: ' : 'Map it: ') + N4S.goalName(k))}">${N4S.goalTile(k, { alt: false })}</a>`).join('');
  strip.onclick = e => { const a = e.target.closest('a[data-k]'); if (!a || !D) return; e.preventDefault();
    applyView({ ind: a.dataset.k, panel: api.ex.panel || 'initial', layer: 'index', sel: null }, true); };
}
const glanceIO = new IntersectionObserver(es => es.forEach(e => {
  if (!e.isIntersecting) return; glanceIO.unobserve(e.target); e.target.querySelectorAll('[data-count]').forEach(countUp);
}), { threshold: 0.4 });

// ---------- round 6: the hero's night sky
{ const c = document.querySelector('.herosky > canvas'); if (c && window.N4Sky) N4Sky.create(c, { seed: 3, tilt: 1, density: 0.0005, constellations: 3, fps: 15, avoid: () => document.querySelectorAll('.hero .kicker, .hero h1, .hero .stand, .hero .byline, .hero .platewrap') }); }

// ---------- goal cards over the strip: the goal's and light's averages, and how much light explains without and with space (R²)
let gpTouch = false, gpOn = null;
function goalPop() {
  const strip = $('#gstrip'), pop = $('#gpop'), box = strip && strip.parentElement; if (!strip || !pop || strip._pop) return; strip._pop = 1;
  const show = a => {
    if (!D) return; const k = a.dataset.k, es = N4S.lang === 'es';
    if (!D.goalsLoaded) { gpOn = k; D.goalsReady.then(() => { if (gpOn === k) show(a); }); return; }
    const y = D.muni.y[k];
    const m12 = d3.mean(y['2012']), m24 = d3.mean(y['2024']);
    pop.style.setProperty('--gpc', N4S.GOAL[k].color);
    const r2 = p => { const g = N4S.goalFit(k, p); return g ? [g.loo_r2_ols, g.loo_r2_mgwr] : [NaN, NaN]; };
    const l12 = d3.mean(D.muni.ntl['2012']), l24 = d3.mean(D.muni.ntl['2024']), dl = l24 / l12 - 1, dm = m24 - m12;
    const sg = (v, d) => (v > 0 ? '+' : '') + F(v, d), rows = [['initial', '2012'], ['final', '2024'], ['change', es ? 'Cambio' : 'Change']];
    pop.innerHTML = `<p class="gpn">${esc(N4S.goalName(k))}</p><dl><dt>${esc(es ? 'Índice ODS, 2012 → 2024' : 'SDG index, 2012 → 2024')}</dt><dd>${F(m12, 1)} → ${F(m24, 1)} <small>(${sg(dm, 1)})</small></dd>
      <dt>${esc(es ? 'Luz, 2012 → 2024' : 'Light, 2012 → 2024')}</dt><dd>${F(l12, 2)} → ${F(l24, 2)} <small>(${sg(dl * 100, 0)}%)</small></dd></dl>
      <table class="gpt"><caption>${esc(es ? 'Cuánto explica la luz (R²)' : 'How much light explains (R²)')}</caption>
      <thead><tr><th scope="col"></th><th scope="col">${esc(es ? 'No espacial (MCO)' : 'Non-spatial (OLS)')}</th><th scope="col">${esc(es ? 'Espacial (MGWR)' : 'Spatial (MGWR)')}</th></tr></thead>
      <tbody>${rows.map(([p, l]) => { const [o, m] = r2(p); return `<tr><th scope="row">${esc(l)}</th><td>${F(o, 2)}</td><td class="sp">${F(m, 2)}</td></tr>`; }).join('')}</tbody></table>
      <p class="gph">${esc(es ? 'R² fuera de muestra. Luz: radiancia media de los 343 municipios, nW/cm²/sr. Clic: verlo en el mapa.' : 'R² out of sample. Light: mean radiance of the 343 municipalities, nW/cm²/sr. Click: see it on the map.')}</p>`;
    pop.hidden = false; gpOn = k;
    const bw = box.clientWidth, cx = a.offsetLeft + a.offsetWidth / 2, half = Math.min(180, bw / 2);
    pop.style.left = Math.max(half, Math.min(bw - half, cx)) + 'px';
    pop.style.top = 'auto'; pop.style.bottom = (box.clientHeight - strip.offsetTop + 10) + 'px';
    // not enough room above the strip (under the sticky header on a phone): open below the tapped tile if there is more room there
    const hd = document.querySelector('header'), top = hd ? hd.getBoundingClientRect().bottom : 0;
    const above = strip.getBoundingClientRect().top - 10 - top, below = innerHeight - a.getBoundingClientRect().bottom - 10;
    if (above < pop.offsetHeight && below > above) { pop.style.bottom = 'auto'; const bt = box.getBoundingClientRect().top, want = a.getBoundingClientRect().bottom + 10;
      pop.style.top = (Math.max(top + 6, Math.min(innerHeight - pop.offsetHeight - 6, want)) - bt) + 'px'; } // kept on screen even if it then covers the tile's row
  };
  const hide = () => { pop.hidden = true; gpOn = null; };
  strip.addEventListener('pointerdown', e => { gpTouch = e.pointerType !== 'mouse'; });
  strip.addEventListener('pointerover', e => { const a = e.target.closest('a[data-k]'); if (a && e.pointerType === 'mouse') show(a); });
  strip.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') hide(); });
  strip.addEventListener('focusin', e => { const a = e.target.closest('a[data-k]'); if (a) show(a); });
  strip.addEventListener('focusout', hide);
  // on a touch screen the first tap shows the card, the second opens the map
  strip.addEventListener('click', e => { const a = e.target.closest('a[data-k]'); if (a && gpTouch && gpOn !== a.dataset.k) { e.preventDefault(); e.stopImmediatePropagation(); show(a); } }, true);
  document.addEventListener('pointerdown', e => { if (!strip.contains(e.target)) hide(); });
}

// ---------- timelapse: each municipality coloured by its light in each year, 2012 to 2024
const TL = { y: 0, timer: 0, map: null, played: false };
function tlLayer(j) {
  const base = N4S.layer('light', 'total', 'initial'), off = N4S.estNum('logOffset');
  const vals = D.series.v.map(r => r[j] == null ? null : Math.log(r[j] + off));
  const counts = base.legend.cols.map((_, c) => vals.filter(v => v != null && isFinite(v) && base.classOf(v) === c).length);
  return Object.assign({}, base, { values: vals, legend: Object.assign({}, base.legend, { counts }) });
}
function tlShow(j, anim) {
  const S = D.series, es = N4S.lang === 'es'; TL.y = j;
  const L = tlLayer(j); TL.map.setLayer(L); N4S.legend($('#tlleg'), L);
  $('#tlyear').textContent = S.years[j]; $('#tlr').value = S.years[j];
  $('#tlr').setAttribute('aria-valuetext', String(S.years[j]));
  const host = $('#tlline'), w = host.clientWidth || 360, h = 110, m = { l: 34, r: 10, t: 10, b: 22 };
  const mean = S.years.map((_, k) => d3.mean(S.v, r => r[k]));
  const x = d3.scaleLinear([S.years[0], S.years[S.years.length - 1]], [m.l, w - m.r]), y = d3.scaleLinear([0, d3.max(mean) * 1.1], [h - m.b, m.t]);
  const line = d3.line().x((_, k) => x(S.years[k])).y(v => y(v));
  host.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(es ? 'Luz media de los municipios por año' : 'Average light of the municipalities by year')}">
    <path class="tlbase" d="${line(mean)}"/><path class="tlnow" d="${line(mean.slice(0, j + 1))}"/>
    <circle class="tldot" cx="${x(S.years[j])}" cy="${y(mean[j])}" r="5"/>
    <text x="${m.l}" y="${h - 5}">${S.years[0]}</text><text x="${w - m.r}" y="${h - 5}" text-anchor="end">${S.years[S.years.length - 1]}</text>
    <text x="${m.l - 6}" y="${y(mean[j]) + 4}" text-anchor="end">${F(mean[j], 2)}</text></svg>`;
}
function tlButton() {
  const b = $('#tlplay'), es = N4S.lang === 'es', on = !!TL.timer;
  b.innerHTML = on ? `<svg viewBox="0 0 20 20" width="14" height="14" aria-hidden="true"><path d="M6 4h3v12H6zM11 4h3v12h-3z" fill="currentColor"/></svg>${es ? 'Pausa' : 'Pause'}`
    : `<svg viewBox="0 0 20 20" width="14" height="14" aria-hidden="true"><path d="M6 4l10 6-10 6z" fill="currentColor"/></svg>${es ? 'Reproducir' : 'Play'}`;
  $('#tlr').setAttribute('aria-label', es ? 'Año' : 'Year');
}
function tlStop() { clearInterval(TL.timer); TL.timer = 0; tlButton(); }
function tlPlay() {
  const n = D.series.years.length; if (TL.y >= n - 1) tlShow(0);
  clearInterval(TL.timer);
  TL.timer = setInterval(() => { if (TL.y >= n - 1) { tlStop(); return; } tlShow(TL.y + 1, true); }, N4S.motion.on ? 900 : 1400);
  tlButton();
}
function tlInit() {
  if (TL.map || !D) return;
  TL.map = N4S.mapView($('#tlmap'), { labels: true, tip: true });
  $('#tlmap').classList.remove('skel', 'geo');
  tlShow(0); tlButton();
  $('#tlplay').onclick = () => TL.timer ? tlStop() : tlPlay();
  $('#tlr').addEventListener('input', () => { tlStop(); tlShow(D.series.years.indexOf(+$('#tlr').value)); });
  // plays once by itself when it comes into view, with motion on
  new IntersectionObserver(es => es.forEach(e => {
    TL.inView = e.isIntersecting;
    if (e.intersectionRatio >= 0.5 && !TL.played && N4S.motion.on) { TL.played = true; setTimeout(() => { if (TL.inView) tlPlay(); }, 500); }
    else if (!e.isIntersecting && TL.timer) tlStop();
  }), { threshold: [0, 0.55] }).observe($('.tl'));
  N4S.motion.onChange(() => { if (!N4S.motion.on && TL.timer) tlStop(); });
}

// ---------- spotlight: three municipalities the data picks out
const SP = { done: false, picks: null };
function spotPicks() {
  const n = D.muni.id.length, xc = D.muni.x.change, y0 = N4S.yOf('total', 'initial'), y1 = N4S.yOf('total', 'final');
  const yc = y1.map((v, i) => v - y0[i]), ok = d3.range(n).filter(i => isFinite(xc[i]) && isFinite(yc[i]));
  const sx = ok.map(i => xc[i]).sort(d3.ascending), med = d3.quantile(sx, 0.5), q75 = d3.quantile(sx, 0.75);
  const a = d3.greatest(ok, i => xc[i]);
  const b = d3.greatest(ok.filter(i => xc[i] <= med && i !== a), i => yc[i]);
  const c = d3.least(ok.filter(i => xc[i] >= q75 && i !== a && i !== b), i => yc[i]);
  return [{ i: a, k: 'a', c: 'var(--accent)' }, { i: b, k: 'b', c: 'var(--accent2)' }, { i: c, k: 'c', c: 'var(--gc4)' }].map(p => Object.assign(p, { yc: yc[p.i] }));
}
function spotText(p) {
  const es = N4S.lang === 'es', d = F(Math.abs(p.yc), 1), up = p.yc >= 0;
  const T3 = {
    a: es ? ['Se iluminó más', `Su luz nocturna creció más que en cualquier otro municipio de Bolivia.`] : ['Brightened most', 'Its night light grew more than in any other municipality of Bolivia.'],
    b: es ? ['Se desarrolló con poca luz nueva', `Entre la mitad de municipios cuya luz menos creció, su índice ODS fue el que más subió: ${d} puntos.`] : ['Developed with little new light', `Among the half of municipalities whose light grew least, its SDG index rose most: ${d} points.`],
    c: es ? ['Se iluminó, apenas se desarrolló', `Entre la cuarta parte cuya luz más creció, su índice ODS fue el que menos cambió: ${up ? '+' : '−'}${d} puntos.`] : ['Brightened, barely developed', `Among the quarter whose light grew most, its SDG index changed least: ${up ? '+' : '−'}${d} points.`]
  };
  return T3[p.k];
}
function muniFocus(i) {
  const f = D.geo.muni.features.find(q => q.properties.i === i); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  const walk = c => { if (typeof c[0] === 'number') { x0 = Math.min(x0, c[0]); x1 = Math.max(x1, c[0]); y0 = Math.min(y0, c[1]); y1 = Math.max(y1, c[1]); } else c.forEach(walk); };
  walk(f.geometry.coordinates);
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, r = Math.max(x1 - x0, y1 - y0) * 1.7 + 0.3;
  return [cx - r, cy - r * 0.75, cx + r, cy + r * 0.75];
}
// light values: small ones keep enough decimals to differ from zero
const FL = v => F(v, v < 0.01 ? 4 : v < 0.1 ? 3 : 2);
function spots() {
  const box = $('#spots'); if (!box || !D) return;
  if (!SP.picks) SP.picks = spotPicks();
  const es = N4S.lang === 'es';
  if (!SP.done) {
    SP.done = true;
    box.innerHTML = SP.picks.map((p, j) => `<article class="card spot" style="--spc:${p.c}" data-j="${j}"><p class="sk"></p><h3>${esc(D.muni.name[p.i])}</h3><p class="sd">${esc(D.muni.dept[p.i])}</p><div class="smap"></div><p class="stx"></p><dl></dl><div class="spk"></div><button type="button" class="ibtn"></button></article>`).join('');
    const slice = window.requestIdleCallback ? f => requestIdleCallback(f, { timeout: 600 }) : f => setTimeout(f, 30);
    SP.picks.forEach((p, j) => slice(() => {
      const el = box.querySelector(`[data-j="${j}"]`), m = N4S.mapView(el.querySelector('.smap'), { labels: false, height: w => Math.round(w * 0.62), tipHtml: i => `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small>` });
      m.setFocus(muniFocus(p.i)); m.setLayer(N4S.layer('light', 'total', 'change')); m.setSelected(p.i);
      N4S.sparkline(el.querySelector('.spk'), p.i, { h: 64 });
      el.querySelector('.ibtn').onclick = () => { st.a = p.i; profile(); N4S.jump($('#pca'), N4S.motion.on); };
    }));
  }
  SP.picks.forEach((p, j) => {
    const el = box.querySelector(`[data-j="${j}"]`), [k, tx] = spotText(p), i = p.i, y = N4S.yOf('total', 'initial')[i], y2 = N4S.yOf('total', 'final')[i];
    el.querySelector('.sk').textContent = k; el.querySelector('.stx').textContent = tx;
    el.querySelector('dl').innerHTML = `<dt>${esc(es ? 'Luz, 2012 → 2024' : 'Light, 2012 → 2024')}</dt><dd>${FL(D.muni.ntl['2012'][i])} → ${FL(D.muni.ntl['2024'][i])}</dd><dt>${esc(es ? 'Índice ODS, 2012 → 2024' : 'SDG index, 2012 → 2024')}</dt><dd>${F(y, 1)} → ${F(y2, 1)}</dd>`;
    el.querySelector('.ibtn').textContent = es ? 'Compárelo abajo' : 'Compare it below';
  });
}

// ---------- chapter 3: the nine departments at night, and 343 dots
function gallery() {
  const g = $('#sgal'); if (!g || !D) return; const base = g.dataset.base || 'departments/', es = N4S.lang === 'es';
  const slugOf = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, '-');
  const names = [...new Set(D.muni.dept)].sort((a, b) => a.localeCompare(b));
  g.innerHTML = names.map(nm => `<a class="dcard" href="${base}${slugOf(nm)}/">${N4S.deptShape(nm, api.meta, { w: 300, pad: 10, label: nm })}<span class="dn">${esc(nm)}</span><span class="dm">${D.muni.dept.filter(x => x === nm).length} ${esc(es ? 'municipios' : 'municipalities')}</span></a>`).join('');
}
const SW = { p: 'final', svg: null };
function swarm() {
  const host = $('#swarm'); if (!host || !D) return; host.classList.remove('skel', 'rows');
  const es = N4S.lang === 'es', p = SW.p, y = N4S.yOf('total', p), L = N4S.layer('light', 'total', p), n = y.length;
  api.seg($('#swp'), ['initial', 'final'], p, k => k === 'initial' ? '2012' : '2024', k => { SW.p = k; swarm(); });
  $('#swp').setAttribute('aria-label', es ? 'Año' : 'Year');
  const W = host.clientWidth || 900, narrow = W < 640, r = narrow ? 3.1 : 4.3, lab = narrow ? 0 : 128, gap = 2 * r + 0.8;
  const both = N4S.yOf('total', 'initial').concat(N4S.yOf('total', 'final')).filter(isFinite);
  const x = d3.scaleLinear(d3.extent(both), [lab + 12, W - 14]).nice();
  const depts = [...new Set(D.muni.dept)].sort((a, b) => d3.median(D.muni.dept.map((d, i) => d === b ? y[i] : NaN).filter(isFinite)) - d3.median(D.muni.dept.map((d, i) => d === a ? y[i] : NaN).filter(isFinite)));
  // a simple beeswarm: each dot takes the nearest free offset above or below its row's line
  const off = new Array(n).fill(0); const rows = [];
  depts.forEach(dn => {
    const ids = d3.range(n).filter(i => D.muni.dept[i] === dn && isFinite(y[i])).sort((a, b) => y[a] - y[b]), placed = [];
    let mx = 0;
    ids.forEach(i => {
      const xi = x(y[i]); let k = 0, o = 0;
      for (; k < 60; k++) { o = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * gap * 0.92; if (!placed.some(q => Math.abs(q.x - xi) < gap && Math.abs(q.o - o) < gap)) break; }
      placed.push({ x: xi, o }); off[i] = o; mx = Math.max(mx, Math.abs(o));
    });
    rows.push({ dn, ids, h: Math.max(30, 2 * mx + 2 * r + 12) + (narrow ? 18 : 0) });
  });
  let top = 6; rows.forEach(rw => { rw.top = top; rw.mid = top + (narrow ? 18 : 0) + (rw.h - (narrow ? 18 : 0)) / 2; top += rw.h; });
  const H = top + 34;
  if (!SW.svg || SW.svg.node().parentNode !== host || SW.w !== W) {
    host.innerHTML = ''; SW.w = W;
    SW.svg = d3.select(host).append('svg').attr('role', 'img');
    SW.svg.append('defs').append('filter').attr('id', 'swg').attr('x', '-200%').attr('y', '-200%').attr('width', '500%').attr('height', '500%').append('feGaussianBlur').attr('stdDeviation', r * 0.9);
    SW.svg.append('g').attr('class', 'rows'); SW.svg.append('g').attr('class', 'ax'); SW.svg.append('g').attr('class', 'glow').attr('filter', 'url(#swg)').style('pointer-events', 'none'); SW.svg.append('g').attr('class', 'dots');
    SW.tip = document.createElement('div'); SW.tip.className = 'n4s-tip'; SW.tip.hidden = true; host.appendChild(SW.tip);
  }
  const svg = SW.svg.attr('viewBox', `0 0 ${W} ${H}`).attr('aria-label', es ? 'Los 343 municipios como puntos, por departamento, según su índice ODS y su luz' : 'The 343 municipalities as dots, by department, by their SDG index and their light');
  const midOf = {}; rows.forEach(rw => rw.ids.forEach(i => { midOf[i] = rw.mid + off[i]; }));
  svg.select('g.rows').selectAll('g.row').data(rows, d => d.dn).join(en => { const g = en.append('g').attr('class', 'row'); g.append('line'); g.append('text'); return g; })
    .each(function (rw) { const g = d3.select(this); g.select('line').attr('x1', lab + 12).attr('x2', W - 14).attr('y1', rw.mid).attr('y2', rw.mid);
      g.select('text').attr('x', narrow ? 0 : lab).attr('y', narrow ? rw.top + 12 : rw.mid + 4).attr('text-anchor', narrow ? 'start' : 'end').text(rw.dn); });
  svg.select('g.ax').attr('transform', `translate(0,${H - 26})`).call(d3.axisBottom(x).ticks(narrow ? 5 : 8).tickSizeOuter(0))
    .call(g => g.selectAll('.lab').data([0]).join('text').attr('class', 'lab').attr('x', W - 14).attr('y', 26).attr('text-anchor', 'end').text(es ? 'Índice de Desarrollo Sostenible' : 'Sustainable Development Index'));
  const ids = d3.range(n).filter(i => isFinite(y[i])), col = i => { const v = L.values[i]; return v == null || !isFinite(v) ? '#555' : L.color(v); };
  const dur = N4S.motion.on && SW.drawn ? 750 : 0; SW.drawn = true;
  const put = sel => (dur ? sel.transition().duration(dur).ease(d3.easeCubicInOut) : sel).attr('cx', i => x(y[i])).attr('cy', i => midOf[i]).attr('fill', col);
  const topCls = L.legend.k - 2;
  put(svg.select('g.glow').selectAll('circle').data(ids.filter(i => L.classOf(L.values[i]) >= topCls), i => i).join('circle').attr('r', r * 1.25).attr('opacity', .8));
  put(svg.select('g.dots').selectAll('circle').data(ids, i => i).join('circle').attr('class', 'd').attr('r', r))
  svg.select('g.dots').selectAll('circle')
    .on('pointermove', (ev, i) => { const [px, py] = d3.pointer(ev, host); SW.tip.hidden = false; SW.tip.innerHTML = `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small><span class="n4s-tipv"><i style="background:${col(i)}"></i>${esc(es ? 'Índice ODS' : 'SDG index')} ${F(y[i], 1)} · ${esc(es ? 'luz' : 'light')} ${F(D.muni.ntl[p === 'initial' ? '2012' : '2024'][i], 2)}</span>`; SW.tip.style.left = Math.min(px + 14, W - 230) + 'px'; SW.tip.style.top = (py + 14) + 'px'; })
    .on('pointerleave', () => { SW.tip.hidden = true; })
    .on('click', (ev, i) => { SW.tip.hidden = true; applyView({ ind: 'total', panel: p, layer: 'index', sel: i }, true); });
  N4S.legend($('#swleg'), L);
}
addEventListener('resize', () => { if (SW.svg && Math.abs(($('#swarm').clientWidth || 0) - SW.w) > 30) swarm(); });

// ---------- save the explorer map as a picture: title, map, legend and source, for slides and posts
async function saveMap() {
  const svg = $('#emap svg'); if (!svg || !D) return;
  const es = N4S.lang === 'es', L = api.exLayer, ex = api.ex, cs0 = getComputedStyle(document.body);
  const clone = svg.cloneNode(true), a = svg.querySelectorAll('*'), b = clone.querySelectorAll('*');
  const PROPS = ['fill', 'fill-opacity', 'stroke', 'stroke-width', 'stroke-opacity', 'stroke-linejoin', 'opacity', 'display', 'visibility', 'mix-blend-mode', 'paint-order', 'font-family', 'font-size', 'font-weight'];
  a.forEach((el, j) => { const c = getComputedStyle(el); PROPS.forEach(pr => b[j].style.setProperty(pr, c.getPropertyValue(pr))); });
  const vb = svg.viewBox.baseVal, mw = vb.width, mh = vb.height;
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg'); clone.setAttribute('width', mw); clone.setAttribute('height', mh); clone.removeAttribute('style');
  const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], { type: 'image/svg+xml' }));
  const img = new Image(); img.src = url; await img.decode();
  const k = 2, pad = 36, W = Math.max(900, mw + 2 * pad), head = 96, legH = 86, foot = 46, H = head + mh + legH + foot;
  const cv = document.createElement('canvas'); cv.width = W * k; cv.height = H * k; const g = cv.getContext('2d'); g.scale(k, k);
  const bg = N4S.cssVar('--card') || '#fff', ink = N4S.cssVar('--ink') || '#111', mut = N4S.cssVar('--muted') || '#555';
  g.fillStyle = bg; g.fillRect(0, 0, W, H);
  g.fillStyle = ink; g.font = '400 30px "Libre Caslon Text", Georgia, serif'; g.fillText(`${N4S.goalName(ex.ind)} · ${T('panel.' + ex.panel)}`, pad, 50);
  g.fillStyle = mut; g.font = '500 16px Inter, system-ui, sans-serif'; g.fillText(`${T('layer.' + ex.layer)} · ${es ? '343 municipios de Bolivia' : '343 municipalities of Bolivia'}`, pad, 78);
  g.drawImage(img, (W - mw) / 2, head, mw, mh); URL.revokeObjectURL(url);
  // the legend: the five classes and their edges, as the page shows them
  const lg = L.legend, sw = Math.min(110, (W - 2 * pad) / lg.k), y0 = head + mh + 26, edges = [...document.querySelectorAll('#eleg .n4s-ledges span')].map(s => s.textContent);
  lg.cols.forEach((c, j) => { g.fillStyle = c; g.fillRect(pad + j * sw, y0, sw - 3, 14); });
  g.fillStyle = mut; g.font = '500 12.5px Inter, system-ui, sans-serif';
  edges.forEach((t, j) => { const xx = pad + (edges.length > 1 ? j * (lg.k * sw - 3) / (edges.length - 1) : 0); g.textAlign = j === 0 ? 'left' : j === edges.length - 1 ? 'right' : 'center'; g.fillText(t, xx, y0 + 32); });
  g.textAlign = 'left'; g.fillText(lg.unit + (es ? ' · cinco clases de Fisher-Jenks' : ' · five Fisher-Jenks classes'), pad, y0 + 54);
  g.fillStyle = mut; g.font = '400 12.5px Inter, system-ui, sans-serif';
  g.fillText(es ? 'Fuentes: Atlas de los ODS en Bolivia 2026; NTL4Bolivia v2.2; límites GDO-Bolivia.' : 'Sources: Atlas de los ODS en Bolivia 2026; NTL4Bolivia v2.2; boundaries GDO-Bolivia.', pad, H - 22);
  g.textAlign = 'right'; g.fillStyle = ink; g.font = '700 14px "Libre Caslon Text", Georgia, serif'; g.fillText('NTL4SDG · quarcs-lab.github.io/ntl4sdg', W - pad, H - 22);
  cv.toBlob(bl => { const u = URL.createObjectURL(bl), l = document.createElement('a'); l.href = u; l.download = `ntl4sdg-${viewName()}.png`; document.body.appendChild(l); l.click(); l.remove(); setTimeout(() => URL.revokeObjectURL(u), 4000); flash(es ? 'Imagen guardada' : 'Image saved'); }, 'image/png');
}
$('#savepng').onclick = () => saveMap().catch(e => { console.warn('save image', e); flash(N4S.lang === 'es' ? 'No se pudo guardar la imagen' : 'The image could not be saved'); });

N4Story.start({
  deptsDone(rows, nat) { deptRows = rows; deptNat = nat; ntRefresh('dept'); },
  step(k, s) {
    $('#figsrc').textContent = srcFor(s); ntRefresh('story');
  },
  readoutExtra(i) {
    const L = api && api.exLayer; if (!L) return '';
    const v = L.values[i]; if (v == null || !isFinite(v)) return '';
    const es = N4S.lang === 'es';
    return `<p class="rdcls"><i style="background:${L.color(v)}"></i><span>${esc(es ? 'En este mapa' : 'On this map')}: <b>${esc(N4S.fmtVal(L, v))}</b>, ${esc(T('lbl.class').toLowerCase())} ${L.classOf(v) + 1} ${esc(T('lbl.of'))} ${L.legend.k}</span></p>`;
  },
  explored() { writeView(); fsSync(); ntRefresh('ex'); },
  pick() { writeView(); if (fsMap && !$('#fs').hidden) fsMap.setSelected(api.ex.sel); },
  ready(a) {
    api = a; D = a.D; st.on = new Set(GOALS); wireNums();
    const lp = D.muni.name.findIndex(n => /^Nuestra Se.ora de La Paz/.test(n)), ea = D.muni.name.findIndex(n => /^El Alto/.test(n));
    if (lp >= 0) st.a = lp; if (ea >= 0) st.b = ea;
    heroP = makePlate($('#heroPlate'), 'h'); heroYears(); heroIntro(a.meta);
    glance(); glanceIO.observe($('#gcards')); goalPop();
    secTL = N4S.lazy($('#timelapse'), () => D.seriesReady.then(() => { if (TL.map) { tlShow(TL.y); tlButton(); } else tlInit(); }));
    secSP = N4S.lazy($('#spots'), () => D.seriesReady.then(spots));
    secGal = N4S.lazy($('#sgal'), () => { gallery(); setTimeout(swarm, 0); }); // two tasks: the gallery shows first
    ['2012', '2024'].forEach(y => { const im = new Image(); im.src = N4S.asset('night_' + y + '.webp'); });
    stillPlates(N4S.motion.on); N4S.motion.onChange(stillPlates);
    bs = N4S.scatterView($('#bsc'), { tipHtml: i => esc(D.muni.name[i]) });
    N4S.search($('#pa'), $('#pal'), i => { st.a = i; profile(); });
    N4S.search($('#pb'), $('#pbl'), i => { st.b = i; profile(); });
    $('#ball').onclick = () => { st.on = new Set(GOALS); build(); };
    bands(); secProf = N4S.lazy($('#profile'), profile); secBuild = N4S.lazy($('#build'), build); a.readout();
    document.querySelectorAll('.band').forEach(b => bandIO.observe(b));
    const v = parseView(location.hash);
    if (v) applyView(v, true); else lastView = viewName();
    armed = true;
  },
  // a theme change redraws the sections near the screen (the others when they next come near); the texts of the
  // glance, the bands and the hero's buttons change only with the language
  refresh(langChanged) { if (!D) return; if (langChanged) { bands(); glance(); } secProf.refresh(); secBuild.refresh(); fsSync(); secTL.refresh(); secSP.refresh(); secGal.refresh(); if (heroP && langChanged) { heroYears(); if (heroYear === 'cmp') heroP.compare(true, api.meta); } }
});
}
