/* NTL4SDG tutorials: the interactive parts of /learn/. Every number is computed here by learn.js from
   learn.json (the replication file at full precision) or read from fits.json and estimates.json (the
   replication package). Nothing is typed into a page. */
(function () {
  'use strict';
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const lang = document.documentElement.lang === 'es' ? 'es' : 'en', L = (en, es) => lang === 'es' ? es : en;
  const F = (v, d = 3) => N4S.fmt(v, d), esc = N4S.esc;
  const PANEL = { initial: '2012', final: '2024', change: L('Change', 'Cambio') };
  N4S.initLang();

  // ---------- chrome: current page, language pill, formulas
  const page = document.body.dataset.page;
  $$('nav a[data-nav]').forEach(a => { if (a.dataset.nav === document.body.dataset.nav) a.setAttribute('aria-current', 'page'); });
  $$('.pill button[data-lang]').forEach(b => b.addEventListener('click', () => {
    const l = b.dataset.lang; if (l === lang) return;
    const alt = document.documentElement.dataset['alt' + l[0].toUpperCase() + l.slice(1)]; if (alt) location.href = alt + location.hash;
  }));
  if (window.renderMathInElement) renderMathInElement(document.body, { delimiters: [{ left: '\\[', right: '\\]', display: true }, { left: '\\(', right: '\\)', display: false }], throwOnError: false });

  // ---------- data
  async function data(o) {
    const ld = $('#load'); ld.hidden = false;
    // learn.json travels alongside the site's data, not after it
    const Jp = o && o.learn === false ? null : fetch(N4S.asset('learn.json')).then(r => r.json());
    if (Jp) Jp.catch(() => { }); // a failure is reported where it is awaited, below
    const D = await N4S.load(b => { $('#prog').textContent = Math.round(b / 1024) + ' KB'; }, { series: false });
    const J = Jp ? await Jp : null;
    ld.hidden = true;
    const G = J ? N4SLearn.geometry(J.u, J.v) : null;
    // the capital of La Paz is the default selection on every map
    const lp = D.muni.name.findIndex((m, i) => m === 'Nuestra Señora de La Paz' && D.muni.dept[i] === 'La Paz');
    return { D, J, G, start: lp >= 0 ? lp : 0 };
  }

  // a map layer in five Fisher-Jenks classes in viridis, in the form the site's maps and legends read
  function layer(values, o) {
    o = o || {}; const v = Array.from(values), C = N4SClass.classify(v, o.k || 5, { zero: !!o.zero });
    const cols = d3.range(C.k).map(c => d3.interpolateViridis(C.k > 1 ? c / (C.k - 1) : 0.5));
    const counts = new Array(C.k).fill(0); v.forEach(a => { if (isFinite(a)) counts[C.classOf(a)]++; });
    const span = C.edges[C.k] - C.edges[0], dec = o.dec ?? (span < 0.1 ? 3 : span < 5 ? 2 : span < 200 ? 1 : 0);
    return { kind: o.kind || 'x', values: v, classOf: a => C.classOf(a), color: a => cols[C.classOf(a)], hatch: o.hatch || null, mark: o.mark || null,
      legend: { note: o.note || `Fisher-Jenks, ${C.k} ${L('classes', 'clases')}` + (C.zeroAt != null ? L('; 0 is a break', '; 0 es un corte') : ''), kind: o.kind || 'x', unit: o.unit || '', log: false, dec, k: C.k, edges: C.edges, zeroAt: C.zeroAt, grp: o.zero ? 'change' : 'levels', counts, cols, side: null } };
  }
  function seg(el, opts, cur, on) { // a segmented control
    el.innerHTML = opts.map(([k, t]) => `<button type="button" data-k="${k}" aria-pressed="${k === cur}">${esc(t)}</button>`).join('');
    el.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; el.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b))); on(b.dataset.k); });
  }
  const kv = (el, rows) => { el.innerHTML = rows.map(([k, v, r]) => `<dt>${k}</dt><dd>${v}${r ? ` <span class="ref">${r}</span>` : ''}</dd>`).join(''); };
  const ref = v => L('package: ', 'paquete: ') + v;

  // ---------- a small line chart: curves, a vertical line, marked points
  function lineChart(el, o) {
    const w = el.clientWidth || 560, h = o.h || 240, m = { l: 52, r: 14, t: 12, b: 38 };
    const xs = o.series.flatMap(s => s.pts.map(p => p[0])), ys = o.series.flatMap(s => s.pts.map(p => p[1])).concat((o.marks || []).map(p => p.y));
    const x = (o.xlog ? d3.scaleLog() : d3.scaleLinear()).domain(o.xDomain || d3.extent(xs)).range([m.l, w - m.r]), ye = o.yDomain || d3.extent(ys), py = (ye[1] - ye[0]) * 0.08 || 0.1;
    const y = d3.scaleLinear([ye[0] - py, ye[1] + py], [h - m.b, m.t]).nice();
    const line = d3.line().x(p => x(p[0])).y(p => y(p[1]));
    el.innerHTML = '';
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${w} ${h}`).attr('role', 'img').attr('aria-label', o.label || '');
    svg.append('g').attr('class', 'ax grid').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(w - m.l - m.r)).tickFormat(v => F(v, o.yDec ?? 2))).call(g => g.select('.domain').remove());
    svg.append('g').attr('class', 'ax').attr('transform', `translate(0,${h - m.b})`).call((o.xlog ? d3.axisBottom(x).tickValues(o.xticks || [3, 10, 30, 100, 300]) : d3.axisBottom(x).ticks(Math.max(3, Math.floor(w / 90)))).tickSizeOuter(0).tickFormat(o.xFmt || (v => F(v, 0))));
    svg.append('text').attr('class', 'lab m').attr('x', w - m.r).attr('y', h - 4).attr('text-anchor', 'end').text(o.xlabel || '');
    svg.append('text').attr('class', 'lab m').attr('x', m.l).attr('y', m.t - 2).text(o.ylabel || '');
    if (o.vline != null) svg.append('line').attr('class', 'vline').attr('x1', x(o.vline)).attr('x2', x(o.vline)).attr('y1', m.t).attr('y2', h - m.b);
    o.series.forEach(s => {
      svg.append('path').attr('class', s.cls || 'cur').attr('d', line(s.pts));
      if (s.label) { const p = s.pts[s.labelAt ?? s.pts.length - 1]; svg.append('text').attr('class', 'lab').attr('x', x(p[0]) - 4).attr('y', y(p[1]) - 7).attr('text-anchor', 'end').text(s.label); }
    });
    (o.marks || []).forEach(p => { svg.append('circle').attr('class', p.cls || 'mk').attr('r', p.r || 5).attr('cx', x(p.x)).attr('cy', y(p.y)); if (p.label) svg.append('text').attr('class', 'lab').attr('x', x(p.x) + 8).attr('y', y(p.y) + (p.dy || 4)).text(p.label); });
  }
  const redrawOnResize = (el, f) => { let w = el.clientWidth; new ResizeObserver(() => { if (el.clientWidth !== w) { w = el.clientWidth; f(); } }).observe(el); };

  const PAGES = {};

  // =====================================================================================================
  // Least squares with robust errors (Figure 3)
  PAGES.ols = async () => {
    const { D, J, G, start } = await data();
    const fit = p => D.fits.ols.find(r => r.panel === p && r.arm === 'baseline');
    const KM = +N4S.est('conleyKm') || 200, GRID = d3.range(25, 601, 25);
    let p = 'initial', km = KM, sel = start, cur = null, curve = {};
    const sc = N4S.scatterView($('#olsSc'), { onClick: i => { sel = i; drawMap(); sc.setSelected(i); }, tipHtml: i => `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small>` });
    const map = N4S.mapView($('#olsMap'), { labels: true, furniture: true, onClick: i => { sel = i; sc.setSelected(i); drawMap(); },
      tipHtml: i => `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small><br>${L('weight', 'peso')} ${F(weight(i), 2)} · ${F(G.D[sel * G.n + i], 0)} km` });
    const weight = j => Math.max(0, 1 - G.D[sel * G.n + j] / km);
    function drawMap() {
      const base = N4S.cssVar ? N4S.cssVar('--bg2') : '#eee';
      map.setFill(j => { const w = weight(j); return w > 0 ? d3.interpolateViridis(0.15 + 0.85 * w) : base; });
      map.setSelected(sel);
      let nb = 0; for (let j = 0; j < G.n; j++) if (j !== sel && weight(j) > 0) nb++;
      $('#olsNb').innerHTML = L(`<b>${esc(D.muni.name[sel])}</b> shares its errors with <b>${nb}</b> municipalities within ${F(km, 0)} km.`, `<b>${esc(D.muni.name[sel])}</b> comparte sus errores con <b>${nb}</b> municipios a menos de ${F(km, 0)} km.`);
    }
    function compute() {
      cur = N4SLearn.ols(J.x[p], J.y[p], G, [km]);
      if (!curve[p]) curve[p] = N4SLearn.conleyCurve(J.x[p], J.y[p], G, GRID);
      const f = fit(p), unit = p === 'change' ? L('change in SDG index points', 'cambio en puntos del índice ODS') : L('SDG index points', 'puntos del índice ODS');
      sc.set({ x: J.x[p], y: J.y[p], line: { a: cur.a, b: cur.b }, xlabel: p === 'change' ? L('Change in log light', 'Cambio en log de luz') : L('Log light', 'Log de luz'), ylabel: p === 'change' ? L('Change in SDG index', 'Cambio en el índice ODS') : L('SDG index', 'Índice ODS') });
      sc.setSelected(sel);
      const t = cur.b / cur.conley[km], tH = cur.b / cur.seB;
      kv($('#olsRes'), [
        [L('Slope', 'Pendiente'), F(cur.b, 3), ref(F(f.b, 3))],
        [L('HC1 error', 'Error HC1'), F(cur.seB, 3), ref(F(f.se_b, 3))],
        [L(`Conley error, ${F(km, 0)} km`, `Error de Conley, ${F(km, 0)} km`), F(cur.conley[km], 3), [100, 200, 300].includes(km) ? ref(F(f['se_b_conley' + km], 3)) : ''],
        [L('t, HC1 / Conley', 't, HC1 / Conley'), `${F(tH, 1)} / ${F(t, 1)}`, ''],
        ['R²', F(cur.r2, 3), ref(F(f.r2, 3))]
      ]);
      $('#olsUnit').textContent = L(`Slope in ${unit} per log point of light, ${PANEL[p]}.`, `Pendiente en ${unit} por punto logarítmico de luz, ${PANEL[p]}.`);
      lineChart($('#olsCurve'), {
        series: [{ pts: [[0, cur.seB]].concat(GRID.map(k => [k, curve[p][k]])) }],
        marks: [100, 200, 300].map(k => ({ x: k, y: fit(p)['se_b_conley' + k], cls: 'ref', r: 6 })).concat([{ x: km, y: cur.conley[km], label: F(cur.conley[km], 3) }]),
        vline: km, xlabel: L('Cutoff distance, km', 'Distancia de corte, km'), ylabel: L('Standard error of the slope', 'Error estándar de la pendiente'), yDec: 2, xDomain: [0, 600],
        label: L('Conley standard error against the cutoff distance', 'Error de Conley según la distancia de corte')
      });
      drawMap();
    }
    seg($('#olsP'), [['initial', '2012'], ['final', '2024'], ['change', PANEL.change]], p, k => { p = k; compute(); });
    const r = $('#olsKm'); r.value = km; $('#olsKmV').textContent = km + ' km';
    r.addEventListener('input', () => { km = +r.value; $('#olsKmV').textContent = km + ' km'; compute(); });
    compute(); redrawOnResize($('#olsCurve'), compute);
  };

  // =====================================================================================================
  // Out of sample: four models compared on the leave-one-out R2 (Figure 4)
  PAGES.oos = async () => {
    const { D, J, G, start } = await data();
    let p = 'initial', bw = null, sel = start, stat = 'loo', res = {};
    const placeRow = q => D.fits.place.find(r => r.panel === q), mgwrRow = q => D.fits.mgwr.find(r => r.panel === q && r.arm === 'baseline');
    // the curve over every bandwidth is the slow part: it runs in slices before the first draw
    const curves = {}, pending = {};
    function prepare(q) { return pending[q] || (pending[q] = (async () => { const ys = N4SLearn.standardize(J.y[q]); curves[q] = await N4SLearn.searchAsync(b => N4SLearn.place(ys, G, b), 3, G.n); })()); }
    function fits(q) {
      if (res[q]) return res[q];
      const xs = N4SLearn.standardize(J.x[q]), ys = N4SLearn.standardize(J.y[q]);
      const s = curves[q] || N4SLearn.search(b => N4SLearn.place(ys, G, b), 3, G.n), floor = +N4S.est('bwMin') || 10;
      const best = N4SLearn.place(ys, G, s.curve.filter(c => c.bw >= floor).reduce((a, c) => c.aicc < a.aicc ? c : a).bw);
      const pr = placeRow(q), mx = N4SLearn.mixed(xs, ys, G, pr.bw_mixed);
      return (res[q] = { xs, ys, curve: s.curve, best, light: N4SLearn.ols(J.x[q], J.y[q], G, []), mixed: mx });
    }
    const map = N4S.mapView($('#oosMap'), { labels: true, onClick: i => { sel = i; draw(); },
      tipHtml: i => `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small>` });
    // until a period's curve is ready, draw nothing: the period switch draws when it lands
    function bars() {
      if (!curves[p]) return;
      const r = fits(p), pr = placeRow(p), mg = mgwrRow(p), loo = stat === 'loo';
      const rows = [
        [L('Light alone', 'Solo luz'), loo ? r.light.loo : r.light.r2, 'var(--c-light)'],
        [L('Place alone', 'Solo lugar'), loo ? r.best.loo : r.best.r2, 'var(--c-place)'],
        [L('Place and light', 'Lugar y luz'), loo ? r.mixed.loo : r.mixed.r2, 'var(--c-mixed)'],
        [L('MGWR', 'MGWR'), loo ? mg.loo_r2_mgwr : mg.r2_mgwr, 'var(--c-mgwr)']
      ];
      $('#oosBars').innerHTML = rows.map(([n, v, c], k) => `<div class="bar4"><span>${n}${k === 3 ? ` <small class="ref">${L('package', 'paquete')}</small>` : ''}</span><span class="tr"><i style="width:${Math.max(0, v) * 100}%;background:${c}"></i></span><b>${F(v, 3)}</b></div>`).join('');
      $('#oosChk').innerHTML = L(
        `Place alone picks <b>${r.best.bw}</b> neighbours by AICc (package: ${pr.bw_place}); out of sample it reaches ${F(r.best.loo, 3)} (package: ${F(pr.loo_r2_place, 3)}). Place and light uses the package's ${pr.bw_mixed} neighbours: ${F(r.mixed.loo, 3)} (package: ${F(pr.loo_r2_mixed, 3)}).`,
        `Solo lugar elige <b>${r.best.bw}</b> vecinos por AICc (paquete: ${pr.bw_place}); fuera de muestra alcanza ${F(r.best.loo, 3)} (paquete: ${F(pr.loo_r2_place, 3)}). Lugar y luz usa los ${pr.bw_mixed} vecinos del paquete: ${F(r.mixed.loo, 3)} (paquete: ${F(pr.loo_r2_mixed, 3)}).`);
    }
    function draw() {
      if (!curves[p]) return;
      const r = fits(p); if (bw == null) bw = r.best.bw;
      const f = N4SLearn.place(r.ys, G, bw), w = N4SLearn.kernelRow(G, sel, bw);
      lineChart($('#oosCurve'), {
        series: [{ pts: r.curve.map(c => [c.bw, c.r2]), cls: 'cur2', label: L('in sample', 'en muestra'), labelAt: 60 }, { pts: r.curve.map(c => [c.bw, c.loo]), cls: 'cur', label: L('left out', 'dejado fuera'), labelAt: 4 }],
        marks: [{ x: r.best.bw, y: r.best.loo, label: L(`AICc: ${r.best.bw}`, `AICc: ${r.best.bw}`) }],
        vline: bw, xlabel: L('Neighbours in the local mean (log scale)', 'Vecinos en la media local (escala log)'), ylabel: 'R²', xDomain: [3, G.n], xlog: true, yDomain: [Math.max(-0.5, d3.min(r.curve, c => c.loo)), 1],
        label: L('In-sample and left-out R² of place alone against the bandwidth', 'R² en muestra y dejado fuera de solo lugar según el ancho de banda')
      });
      const base = N4S.cssVar ? N4S.cssVar('--bg2') : '#eee';
      map.setFill(j => w[j] > 0 ? d3.interpolateViridis(0.15 + 0.85 * w[j]) : base); map.setSelected(sel);
      const e = r.ys[sel] - f.yhat[sel], eo = e / (1 - f.lev[sel]);
      kv($('#oosOne'), [
        [L('Neighbours with weight', 'Vecinos con peso'), String(w.filter(v => v > 0).length - 1), ''],
        [L('Its own weight in its fit', 'Su propio peso en su ajuste'), F(f.lev[sel] * 100, 1) + ' %', ''],
        [L('Residual, in sample', 'Residuo, en muestra'), F(e, 3), ''],
        [L('Residual, left out', 'Residuo, dejado fuera'), F(eo, 3), ''],
        [L('Mean own weight, all 343', 'Peso propio medio, los 343'), F(f.selfWeight * 100, 1) + ' %', '']
      ]);
      $('#oosWho').innerHTML = `<b>${esc(D.muni.name[sel])}</b>, ${esc(D.muni.dept[sel])} · ${L('standardized SDG index', 'índice ODS estandarizado')}, ${bw} ${L('neighbours', 'vecinos')}`;
    }
    seg($('#oosP'), [['initial', '2012'], ['final', '2024'], ['change', PANEL.change]], p, async k => { p = k; bw = null; await prepare(k); if (p !== k) return; $('#oosBw').value = fits(p).best.bw; $('#oosBwV').textContent = fits(p).best.bw; bars(); draw(); });
    seg($('#oosS'), [['loo', L('Left out (LOO)', 'Dejado fuera (LOO)')], ['r2', L('In sample', 'En muestra')]], stat, async k => { stat = k; const q = p; await prepare(q); if (p === q && stat === k) bars(); });
    const r = $('#oosBw'); r.max = G.n;
    await prepare(p); bars(); draw(); r.value = bw; $('#oosBwV').textContent = bw;
    r.addEventListener('input', () => { bw = +r.value; $('#oosBwV').textContent = bw; draw(); });
    redrawOnResize($('#oosCurve'), draw);
  };

  // =====================================================================================================
  // GWR and MGWR: one bandwidth or one per term (Figures 5 and 6)
  PAGES.gwr = async () => {
    const { D, J, G } = await data();
    let p = 'initial', bw = null, cache = {};
    const mg = q => D.fits.mgwr.find(r => r.panel === q && r.arm === 'baseline');
    const curves = {}, pending = {};
    function prepare(q) { return pending[q] || (pending[q] = (async () => { const xs = N4SLearn.standardize(J.x[q]), ys = N4SLearn.standardize(J.y[q]); curves[q] = await N4SLearn.searchAsync(b => N4SLearn.gwr(xs, ys, G, b), 10, G.n); })()); }
    function base(q) {
      if (cache[q]) return cache[q];
      const xs = N4SLearn.standardize(J.x[q]), ys = N4SLearn.standardize(J.y[q]), sc = N4SLearn.sd(J.y[q]) / N4SLearn.sd(J.x[q]);
      const s = curves[q] || N4SLearn.search(b => N4SLearn.gwr(xs, ys, G, b), 10, G.n);
      return (cache[q] = { xs, ys, sc, curve: s.curve, best: s.best });
    }
    const tip = i => `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small>`;
    const mG = N4S.mapView($('#gwrMap'), { labels: true, tipHtml: i => tip(i) + (gl ? `<br>${L('slope', 'pendiente')} ${F(gl.values[i], 2)}` : '') });
    const mM = N4S.mapView($('#mgwrMap'), { labels: true, tipHtml: i => tip(i) + `<br>${L('slope', 'pendiente')} ${F(N4S.localOf('total', p).b[i], 2)}` });
    let gl = null;
    function draw() {
      if (!curves[p]) return;  // the period switch draws when the curve lands
      const b = base(p); if (bw == null) bw = b.best.bw;
      const g = N4SLearn.gwr(b.xs, b.ys, G, bw), slope = Array.from(g.b1, v => v * b.sc), m = mg(p);
      gl = layer(slope, { zero: true, kind: 'slope', unit: L('local slope', 'pendiente local') });
      mG.setLayer(gl); N4S.legend($('#gwrLeg'), gl);
      const ml = N4S.layer('slope', 'total', p); mM.setLayer(ml); N4S.legend($('#mgwrLeg'), ml);
      lineChart($('#gwrCurve'), {
        series: [{ pts: b.curve.map(c => [c.bw, c.aicc]) }], marks: [{ x: b.best.bw, y: b.best.aicc, label: L(`minimum: ${b.best.bw}`, `mínimo: ${b.best.bw}`) }],
        vline: bw, xlabel: L('Neighbours, one bandwidth for both terms (log scale)', 'Vecinos, un ancho para ambos términos (escala log)'), ylabel: 'AICc', xDomain: [10, G.n], xlog: true, xticks: [10, 30, 100, 300], yDec: 0,
        label: L('AICc of GWR against the bandwidth', 'AICc de GWR según el ancho de banda')
      });
      kv($('#gwrRes'), [
        [L('Bandwidth', 'Ancho de banda'), `${bw}`, ''],
        [L('Local slopes, range', 'Pendientes locales, rango'), `${F(d3.min(slope), 2)} – ${F(d3.max(slope), 2)}`, ''],
        [L('Effective parameters', 'Parámetros efectivos'), F(g.enp, 1), ''],
        ['AICc', F(g.aicc, 1), ''], ['R²', F(g.r2, 3), ''], [L('R², left out', 'R², dejado fuera'), F(g.loo, 3), '']
      ]);
      kv($('#mgwrRes'), [
        [L('Bandwidths, intercept / slope', 'Anchos, intercepto / pendiente'), `${m.bw_intercept} / ${m.bw_slope}`, ''],
        [L('Local slopes, range', 'Pendientes locales, rango'), `${F(m.b1_min, 2)} – ${F(m.b1_max, 2)}`, ''],
        [L('Effective parameters', 'Parámetros efectivos'), F(m.enp_intercept + m.enp_slope, 1), ''],
        ['AICc', F(m.aicc_mgwr, 1), ''], ['R²', F(m.r2_mgwr, 3), ''], [L('R², left out', 'R², dejado fuera'), F(m.loo_r2_mgwr, 3), '']
      ]);
    }
    seg($('#gwrP'), [['initial', '2012'], ['final', '2024'], ['change', PANEL.change]], p, async k => { p = k; bw = null; await prepare(k); if (p !== k) return; draw(); $('#gwrBw').value = bw; $('#gwrBwV').textContent = bw; });
    const r = $('#gwrBw'); r.max = G.n;
    await prepare(p); draw(); r.value = bw; $('#gwrBwV').textContent = bw;
    r.addEventListener('input', () => { bw = +r.value; $('#gwrBwV').textContent = bw; draw(); });
    redrawOnResize($('#gwrCurve'), draw);
  };

  // =====================================================================================================
  // Map classes: Fisher-Jenks breaks, pooled across years (every map of the site)
  PAGES.classes = async () => {
    const { D } = await data();
    let v = 'index', k = 5, pooled = true;
    const VARS = {
      index: { a: D.muni.y.total['2012'], b: D.muni.y.total['2024'], unit: L('SDG index, 0 to 100', 'Índice ODS, 0 a 100'), dec: 1 },
      light: { a: D.muni.x.initial, b: D.muni.x.final, unit: L('Log light', 'Log de luz'), dec: 2 }
    };
    const tip = (i, Lr) => `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small><br>${F(Lr.values[i], VARS[v].dec)} · ${L('class', 'clase')} ${Lr.classOf(Lr.values[i]) + 1}`;
    let La, Lb;
    const mA = N4S.mapView($('#clsA'), { labels: true, tipHtml: i => tip(i, La) }), mB = N4S.mapView($('#clsB'), { labels: true, tipHtml: i => tip(i, Lb) });
    function gvf(vals, Lr) { // goodness of variance fit: 1 - within-class / total sum of squares
      const m = d3.mean(vals), tot = d3.sum(vals, a => (a - m) ** 2), g = d3.group(vals, a => Lr.classOf(a));
      let within = 0; for (const [, a] of g) { const mm = d3.mean(a); within += d3.sum(a, z => (z - mm) ** 2); } return 1 - within / tot;
    }
    function hist(el, vals, Lr) {
      const w = el.clientWidth || 520, h = 120, m = { l: 8, r: 8, t: 8, b: 26 }, x = d3.scaleLinear(d3.extent(vals), [m.l, w - m.r]).nice();
      const bins = d3.bin().domain(x.domain()).thresholds(40)(vals), y = d3.scaleLinear([0, d3.max(bins, b => b.length)], [h - m.b, m.t]);
      el.innerHTML = ''; const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${w} ${h}`).attr('class', 'hist').attr('role', 'img').attr('aria-label', L('Distribution and class breaks', 'Distribución y cortes de clase'));
      svg.selectAll('rect').data(bins).join('rect').attr('class', 'bin').attr('x', b => x(b.x0) + 0.5).attr('width', b => Math.max(0, x(b.x1) - x(b.x0) - 1)).attr('y', b => y(b.length)).attr('height', b => y(0) - y(b.length))
        .style('fill', b => Lr.color((b.x0 + b.x1) / 2));
      svg.selectAll('line.brk').data(Lr.legend.edges.slice(1, -1)).join('line').attr('class', 'brk').attr('x1', e => x(e)).attr('x2', e => x(e)).attr('y1', m.t).attr('y2', h - m.b);
      svg.append('g').attr('class', 'ax').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(6).tickSizeOuter(0).tickFormat(z => F(z, VARS[v].dec > 1 ? 0 : VARS[v].dec)));
    }
    function draw() {
      const V = VARS[v], o = { k, unit: V.unit, dec: V.dec, kind: v === 'index' ? 'index' : 'x', note: `Fisher-Jenks, ${k} ${L('classes', 'clases')}; ` + (pooled ? L('breaks shared by 2012 and 2024', 'cortes comunes a 2012 y 2024') : L('breaks for this year alone', 'cortes de este año solo')) };
      if (pooled) { const both = layer(V.a.concat(V.b), o); La = layer(V.a, o); Lb = layer(V.b, o); for (const Lr of [La, Lb]) { Lr.classOf = both.classOf; Lr.color = both.color; Lr.legend = Object.assign({}, both.legend, { counts: both.legend.cols.map((_, c) => Lr.values.filter(a => both.classOf(a) === c).length) }); } }
      else { La = layer(V.a, o); Lb = layer(V.b, o); }
      mA.setLayer(La); mB.setLayer(Lb); N4S.legend($('#clsLA'), La); N4S.legend($('#clsLB'), Lb);
      hist($('#clsH'), V.a.concat(V.b), pooled ? La : layer(V.a.concat(V.b), o));
      // municipalities that rose and yet fall into a lower class, which only separate breaks can produce
      let down = 0; for (let i = 0; i < V.a.length; i++) if (V.b[i] > V.a[i] && Lb.classOf(V.b[i]) < La.classOf(V.a[i])) down++;
      kv($('#clsRes'), [
        [L('Classes', 'Clases'), String(La.legend.k), ''],
        [L('Fit to the data (GVF), 2012', 'Ajuste a los datos (GVF), 2012'), F(gvf(V.a, La), 3), ''],
        [L('Fit to the data (GVF), 2024', 'Ajuste a los datos (GVF), 2024'), F(gvf(V.b, Lb), 3), ''],
        [L('Rose, yet fell a class', 'Subieron, pero bajaron de clase'), String(down), '']
      ]);
    }
    seg($('#clsV'), [['index', L('SDG index', 'Índice ODS')], ['light', L('Light', 'Luz')]], v, z => { v = z; draw(); });
    seg($('#clsP'), [['pooled', L('Breaks shared by both years', 'Cortes comunes a ambos años')], ['own', L('Breaks for each year', 'Cortes por año')]], 'pooled', z => { pooled = z === 'pooled'; draw(); });
    const r = $('#clsK'); r.addEventListener('input', () => { k = +r.value; $('#clsKV').textContent = k; draw(); });
    draw(); redrawOnResize($('#clsH'), draw);
  };

  window.N4SPages = { data, layer, seg, kv, lineChart };
  if (PAGES[page]) PAGES[page]().catch(e => { console.error(e); const ld = $('#load'); ld.hidden = false; ld.textContent = L('The data could not be loaded.', 'No se pudieron cargar los datos.'); });
})();
