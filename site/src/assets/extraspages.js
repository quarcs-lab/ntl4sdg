/* NTL4SDG beyond the paper: Atlas indicators, light statistics and departments. The numbers come from
   indicators.json, lightstats.json and departments.json, which site/build/extras.py writes with the paper's own
   fitting code; this file only draws them. */
(function () {
  'use strict';
  const $ = s => document.querySelector(s), esc = N4S.esc;
  const lang = document.documentElement.lang === 'es' ? 'es' : 'en', L = (en, es) => lang === 'es' ? es : en;
  const F = (v, d = 2) => N4S.fmt(v, d), P = window.N4SPages, page = document.body.dataset.page;
  const PANEL = { initial: '2012', final: '2024', change: L('Change', 'Cambio') };
  const json = f => fetch(N4S.asset(f)).then(r => { if (!r.ok) throw new Error(f + ' ' + r.status); return r.json(); });
  const cache = {}, get = f => cache[f] || (cache[f] = json(f));
  const goalColor = g => (N4S.GOAL[String(g).padStart(2, '0')] || {}).color || '#888';
  const chip = (g, size) => N4S.goalTile(String(g).padStart(2, '0'), { size: size || 'sm', alt: false });
  const tip = (D, i, extra) => `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small>${extra ? '<br>' + extra : ''}`;
  const finite = a => a.filter(v => v != null && isFinite(v));
  const nOk = a => finite(a).length;
  const toNum = a => a.map(v => v == null ? NaN : v);

  // a sortable table: cols [{k, t, num, f}], rows of objects; onRow(row) on click
  function table(el, cols, rows, o) {
    o = o || {}; let sk = o.sort || cols[0].k, dir = o.dir || -1;
    function draw() {
      const rs = rows.slice().sort((a, b) => { const x = a[sk], y = b[sk]; if (x == null || !isFinite(x)) return 1; if (y == null || !isFinite(y)) return -1; return typeof x === 'string' ? dir * x.localeCompare(y) : dir * (x - y); });
      el.innerHTML = `<table class="t"><thead><tr>${cols.map(c => `<th class="${c.num ? 'num' : ''}"><button type="button" data-k="${c.k}" aria-sort="${c.k === sk ? (dir > 0 ? 'ascending' : 'descending') : 'none'}">${esc(c.t)}${c.k === sk ? (dir > 0 ? ' ▲' : ' ▼') : ''}</button></th>`).join('')}</tr></thead><tbody>${rs.map(r => `<tr data-id="${esc(r.id)}"${o.current && o.current() === r.id ? ' class="cur"' : ''}>${cols.map(c => `<td class="${c.num ? 'num' : ''}">${c.html ? c.html(r) : c.f ? c.f(r[c.k]) : esc(r[c.k])}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    }
    el.addEventListener('click', e => {
      const b = e.target.closest('th button'); if (b) { if (b.dataset.k === sk) dir = -dir; else { sk = b.dataset.k; dir = cols.find(c => c.k === sk).num ? -1 : 1; } draw(); return; }
      const tr = e.target.closest('tbody tr'); if (tr && o.onRow) o.onRow(tr.dataset.id);
    });
    draw(); return { draw };
  }
  function hist(el, vals, Lr, dec, log) {
    const v = finite(vals), w = el.clientWidth || 520, h = 120, m = { l: 8, r: 8, t: 8, b: 26 };
    if (!v.length) { el.innerHTML = ''; return; }
    const x = d3.scaleLinear(d3.extent(v), [m.l, w - m.r]).nice(), bins = d3.bin().domain(x.domain()).thresholds(40)(v), y = d3.scaleLinear([0, d3.max(bins, b => b.length)], [h - m.b, m.t]);
    el.innerHTML = ''; const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${w} ${h}`).attr('class', 'hist').attr('role', 'img').attr('aria-label', L('Distribution and class breaks', 'Distribución y cortes de clase'));
    svg.selectAll('rect').data(bins).join('rect').attr('x', b => x(b.x0) + 0.5).attr('width', b => Math.max(0, x(b.x1) - x(b.x0) - 1)).attr('y', b => y(b.length)).attr('height', b => y(0) - y(b.length)).style('fill', b => Lr.color((b.x0 + b.x1) / 2));
    svg.selectAll('line.brk').data(Lr.legend.edges.slice(1, -1)).join('line').attr('class', 'brk').attr('x1', e => x(e)).attr('x2', e => x(e)).attr('y1', m.t).attr('y2', h - m.b);
    // on a log scale, ticks sit at powers of ten of the original value
    const ax = d3.axisBottom(x).tickSizeOuter(0);
    if (log) { const [lo, hi] = x.domain(), pw = d3.range(Math.ceil(Math.log10(Math.exp(lo) + 1e-9)), Math.floor(Math.log10(Math.exp(hi))) + 1).filter((k, _, all) => all.length <= 5 || k % 2 === 0);
      ax.tickValues(pw.map(k => Math.log(10 ** k + 0.001))).tickFormat((z, i) => { const k = pw[i]; return k < 0 ? N4S.fmt(10 ** k, -k) : N4S.fmt(10 ** k, 0); }); }
    else ax.ticks(6).tickFormat(z => F(z, dec));
    svg.append('g').attr('class', 'ax').attr('transform', `translate(0,${h - m.b})`).call(ax);
  }
  // pooled Fisher-Jenks breaks for several arrays, applied to each (one colour, one level, in every year)
  function pooled(arrays, o) {
    const all = P.layer([].concat(...arrays.map(toNum)), o);
    return arrays.map(a => { const Lr = P.layer(toNum(a), o); Lr.classOf = all.classOf; Lr.color = all.color; Lr.legend = Object.assign({}, all.legend, { counts: all.legend.cols.map((_, c) => toNum(a).filter(v => isFinite(v) && all.classOf(v) === c).length) }); return Lr; });
  }
  const deptBounds = (D, name) => {
    const f = D.geo.dept.features.find(x => x.properties.name === name); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    const walk = c => { if (typeof c[0] === 'number') { x0 = Math.min(x0, c[0]); x1 = Math.max(x1, c[0]); y0 = Math.min(y0, c[1]); y1 = Math.max(y1, c[1]); } else c.forEach(walk); };
    walk(f.geometry.coordinates); const px = (x1 - x0) * 0.04, py = (y1 - y0) * 0.04; return [x0 - px, y0 - py, x1 + px, y1 + py];
  };

  const PAGES = {};

  // =====================================================================================================
  PAGES.indicators = async () => {
    const { D } = await P.data({ learn: false }), IX = (await get('indicators.json')).indicators, byName = new Map(IX.map(i => [i.name, i]));
    let cur = byName.get(location.hash.slice(1)) || byName.get('sdg7_1_cae') || IX[0], p = 'initial', V = null;
    const nm = i => i[lang];
    const sel = $('#indSel'), goals = [...new Set(IX.map(i => i.goal))];
    sel.innerHTML = goals.map(g => `<optgroup label="${esc(L('SDG ', 'ODS ') + g + ' · ' + N4S.GOAL[String(g).padStart(2, '0')][lang])}">${IX.filter(i => i.goal === g).map(i => `<option value="${i.name}">${esc(nm(i))}</option>`).join('')}</optgroup>`).join('');
    const mA = N4S.mapView($('#indA'), { labels: true, tipHtml: i => tip(D, i, V && isFinite(V.values.initial[i] ?? NaN) ? F(V.values.initial[i], 2) : L('no data', 'sin dato')) });
    const mB = N4S.mapView($('#indB'), { labels: true, tipHtml: i => tip(D, i, V && isFinite(V.values.final[i] ?? NaN) ? F(V.values.final[i], 2) : L('no data', 'sin dato')) });
    const mC = N4S.mapView($('#indC'), { labels: true, tipHtml: i => tip(D, i, V && isFinite(V.values.change[i] ?? NaN) ? F(V.values.change[i], 2) : L('no data', 'sin dato')) });
    const mS = N4S.mapView($('#indS'), { labels: true, tipHtml: i => tip(D, i, V && V.local[p].b[i] != null ? L('local slope ', 'pendiente local ') + F(V.local[p].b[i], 3) : L('no data', 'sin dato')) });
    const sc = N4S.scatterView($('#indSc'), { tipHtml: i => tip(D, i) });
    const rank = () => IX.map(i => { const f = i.fits[p]; return { id: i.name, goal: i.goal, name: nm(i), light: f.loo_r2_ols, place: f.loo_r2_place, mgwr: f.loo_r2_mgwr, std: f.b_ols_std }; });
    const COLS = [
      { k: 'goal', t: L('SDG', 'ODS'), num: true, html: r => chip(r.goal) },
      { k: 'name', t: L('Indicator', 'Indicador') },
      { k: 'std', t: L('Std. slope', 'Pend. est.'), num: true, f: v => F(v, 2) },
      { k: 'light', t: L('R² light, left out', 'R² luz, fuera'), num: true, f: v => F(v, 2) },
      { k: 'place', t: L('R² place', 'R² lugar'), num: true, f: v => F(v, 2) },
      { k: 'mgwr', t: 'R² MGWR', num: true, f: v => F(v, 2) }
    ];
    const mkRank = () => { const el = $('#indRank'), fresh = el.cloneNode(false); el.replaceWith(fresh); return table(fresh, COLS, rank(), { sort: 'light', current: () => cur.name, onRow: id => pick(id, true) }); };
    let T = mkRank();
    async function render() {
      V = await get(`ind_${cur.name}.json`); if (V.name !== cur.name) return;
      sel.value = cur.name;
      const unit = cur.unit ? ` · ${esc(cur.unit)}` : '', dir = cur.direction === 'higher' ? L('higher is better', 'más alto es mejor') : cur.direction === 'lower' ? L('lower is better', 'más bajo es mejor') : '';
      $('#indName').innerHTML = `${chip(cur.goal, 'md')} ${esc(nm(cur))}`;
      $('#indMeta').innerHTML = `${cur.kind === 'goal' ? L('Goal index of the Atlas', 'Índice del objetivo en el Atlas') : L('Indicator of the Atlas', 'Indicador del Atlas')}${unit}${dir ? ' · ' + dir : ''} · ${L('municipalities with data', 'municipios con dato')}: ${nOk(V.values.initial)} (2012), ${nOk(V.values.final)} (2024)`;
      const o = { unit: cur.unit || '', kind: 'x' }, [La, Lb] = pooled([V.values.initial, V.values.final], Object.assign({ note: `Fisher-Jenks, 5 ${L('classes', 'clases')}; ${L('breaks shared by 2012 and 2024', 'cortes comunes a 2012 y 2024')}` }, o));
      const Lc = P.layer(toNum(V.values.change), Object.assign({}, o, { zero: true }));
      mA.setLayer(La); mB.setLayer(Lb); mC.setLayer(Lc); N4S.legend($('#indLA'), La); N4S.legend($('#indLB'), Lb); N4S.legend($('#indLC'), Lc);
      const f = cur.fits[p], y = toNum(V.values[p]), x = D.muni.x[p];
      if (f.error) { $('#indFit').innerHTML = `<dt>${L('No fit', 'Sin ajuste')}</dt><dd>${esc(L('The models cannot be fitted to this indicator in this panel.', 'Los modelos no se pueden ajustar a este indicador en este panel.'))}</dd>`; mS.setFill(() => 'transparent'); $('#indLS').innerHTML = ''; }
      else {
        const ok = y.map((v, i) => isFinite(v) && isFinite(x[i])), mx = d3.mean(x.filter((_, i) => ok[i])), my = d3.mean(y.filter((_, i) => ok[i]));
        sc.set({ x, y, line: { a: my - f.b_ols * mx, b: f.b_ols }, xlabel: p === 'change' ? L('Change in log light', 'Cambio en log de luz') : L('Log light', 'Log de luz'), ylabel: nm(cur) });
        P.kv($('#indFit'), [
          [L('Municipalities', 'Municipios'), String(f.n)],
          [L('Slope of light (Conley 95% CI)', 'Pendiente de la luz (IC 95% Conley)'), `${F(f.b_ols, 3)} <span class="ref">[${F(f.ci_lo_ols, 3)}, ${F(f.ci_hi_ols, 3)}]</span>`],
          [L('Standardized slope', 'Pendiente estandarizada'), F(f.b_ols_std, 2)],
          [L('R², light alone', 'R², solo luz'), F(f.r2_ols, 2)],
          [L('R² left out: light / place / MGWR', 'R² dejado fuera: luz / lugar / MGWR'), `${F(f.loo_r2_ols, 2)} / ${F(f.loo_r2_place, 2)} / ${F(f.loo_r2_mgwr, 2)}`],
          [L('MGWR neighbours, intercept / slope', 'Vecinos MGWR, intercepto / pendiente'), `${f.bw_intercept_mgwr} / ${f.bw_slope_mgwr}`],
          [L('Local slopes, significant + / −', 'Pendientes locales, significativas + / −'), `${f.n_sig_pos} / ${f.n_sig_neg}`]
        ].map(([k, v]) => [k, v, '']));
        const b = toNum(V.local[p].b), Ls = P.layer(b, { zero: true, kind: 'slope', unit: L('local slope of light', 'pendiente local de la luz'), hatch: V.local[p].sig.map((s, i) => isFinite(b[i]) && !s) });
        mS.setLayer(Ls); N4S.legend($('#indLS'), Ls);
      }
      $('#indSel').setAttribute('aria-label', nm(cur)); T.draw();
    }
    function pick(name, scroll) { cur = byName.get(name) || cur; history.replaceState(null, '', '#' + cur.name); render(); if (scroll) $('#indTop').scrollIntoView({ behavior: N4S.motion.on ? 'smooth' : 'auto' }); }
    sel.addEventListener('change', () => pick(sel.value));
    P.seg($('#indP'), [['initial', '2012'], ['final', '2024'], ['change', PANEL.change]], p, k => { p = k; T = mkRank(); render(); });
    addEventListener('hashchange', () => { if (byName.has(location.hash.slice(1))) pick(location.hash.slice(1)); });
    render();
  };

  // =====================================================================================================
  PAGES.lightstats = async () => {
    const { D, start } = await P.data({ learn: false }), LS = await get('lightstats.json');
    let k = LS.stats.find(s => s.name === location.hash.slice(1)) ? location.hash.slice(1) : 'ntl_pw', yr = 2024, sel = start, S = null, layers = null;
    const st = () => LS.stats.find(s => s.name === k);
    $('#lsSel').innerHTML = LS.stats.map(s => `<option value="${s.name}">${esc(s[lang])}</option>`).join('');
    const map = N4S.mapView($('#lsMap'), { labels: true, furniture: true, onClick: i => { sel = i; series(); map.setSelected(i); },
      tipHtml: i => tip(D, i, S ? F(S.values[yr][i], dec()) : '') });
    const dec = () => { const v = finite(S.values[yr]), mx = d3.max(v, Math.abs) || 1; return mx >= 100 ? 0 : mx >= 10 ? 1 : mx >= 1 ? 2 : 3; };
    function series() {
      const s = st(), me = LS.years.map(y => [y, S.values[y][sel]]).filter(q => q[1] != null);
      const med = LS.years.map((y, j) => [y, s.median[j]]).filter(q => q[1] != null);
      const ser = [{ pts: med, cls: 'cur2', label: L('median municipality', 'municipio mediano') }];
      if (me.length) ser.push({ pts: me, cls: 'cur', label: D.muni.name[sel] });
      P.lineChart($('#lsSer'), { series: ser, vline: yr, xlabel: L('Year', 'Año'), ylabel: s.unit, yDec: dec(), xDomain: [LS.years[0], LS.years[LS.years.length - 1]], xFmt: String, label: L('Series, 2012 to 2024', 'Serie, 2012 a 2024') });
    }
    async function render() {
      S = await get(`ls_${k}.json`); const s = st(); $('#lsSel').value = k;
      // skewed statistics are classified on ln(value + 0.001); the legend then labels the breaks in the original units
      const tr = s.log ? a => a.map(v => v == null || v < 0 ? null : Math.log(v + 0.001)) : a => a;
      layers = pooled(LS.years.map(y => tr(S.values[y])), { unit: s.unit, kind: 'x', note: `Fisher-Jenks, 5 ${L('classes', 'clases')}${s.log ? L(', on a log scale', ', en escala logarítmica') : ''}; ${L('breaks shared by every year, 2012 to 2024', 'cortes comunes a todos los años, 2012 a 2024')}` });
      if (s.log) layers.forEach(Lr => { Lr.legend.log = true; });
      draw();
      $('#lsDef').textContent = s['def_' + lang];
      $('#lsUnit').textContent = s.unit;
    }
    function draw() {
      const Lr = layers[LS.years.indexOf(yr)]; map.setLayer(Lr); map.setSelected(sel); N4S.legend($('#lsLeg'), Lr);
      hist($('#lsHist'), Lr.values, Lr, dec(), st().log); series(); $('#lsYr').textContent = yr;
      const v = finite(S.values[yr]); $('#lsN').textContent = L(`${v.length} municipalities with a value in ${yr}.`, `${v.length} municipios con valor en ${yr}.`);
    }
    $('#lsSel').addEventListener('change', e => { k = e.target.value; history.replaceState(null, '', '#' + k); render(); });
    const r = $('#lsYear'); r.min = LS.years[0]; r.max = LS.years[LS.years.length - 1]; r.value = yr;
    r.addEventListener('input', () => { yr = +r.value; draw(); });
    render();
  };

  // =====================================================================================================
  PAGES.depts = async () => {
    const { D } = await P.data({ learn: false }), DP = (await get('departments.json')).departments;
    const map = N4S.mapView($('#dMap'), { labels: true, onClick: i => { location.href = slug(D.muni.dept[i]) + '/'; },
      tipHtml: i => `<b>${esc(D.muni.dept[i])}</b><br><small>${esc(D.muni.name[i])}</small>` });
    const Lr = N4S.layer('index', 'total', 'final'); map.setLayer(Lr); N4S.legend($('#dLeg'), Lr);
    table($('#dTab'), [
      { k: 'name', t: L('Department', 'Departamento'), html: r => `<a href="${slug(r.name)}/">${esc(r.name)}</a>` },
      { k: 'n', t: L('Municipalities', 'Municipios'), num: true, f: v => String(v) },
      { k: 'b12', t: L('Slope 2012', 'Pendiente 2012'), num: true, f: v => F(v, 2) },
      { k: 'r12', t: 'R² 2012', num: true, f: v => F(v, 2) },
      { k: 'b24', t: L('Slope 2024', 'Pendiente 2024'), num: true, f: v => F(v, 2) },
      { k: 'loc', t: L('Median local slope, 2012', 'Pendiente local mediana, 2012'), num: true, f: v => F(v, 2) }
    ], DP.map(d => ({ id: d.name, name: d.name, n: d.n, b12: d.fits.initial.b, r12: d.fits.initial.r2, b24: d.fits.final.b, loc: d.fits.initial.local_median })), { sort: 'name', dir: 1 });
  };
  const slug = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, '-');

  // the department banner: Bolivia's departments as faint outlines at night, this one lit by its 2024 night image
  async function deptBanner(D, name, d) {
    const host = $('#deShape'); if (!host) return;
    const meta = await get('raster_meta.json').catch(() => null);
    const w = 520, h = Math.round(w * N4S.aspect()), Pj = N4S.projector(w, h, 14, D.bounds), f = D.geo.dept.features.find(x => x.properties.name === name);
    const uid = 'db' + Math.random().toString(36).slice(2, 7), path = Pj.path;
    const img = meta ? `<image href="${N4S.asset('night_2024.webp')}" preserveAspectRatio="none" x="${Pj.fx(meta.bounds[0])}" y="${Pj.fy(meta.bounds[3])}" width="${Pj.fx(meta.bounds[2]) - Pj.fx(meta.bounds[0])}" height="${Pj.fy(meta.bounds[1]) - Pj.fy(meta.bounds[3])}"/>` : '';
    host.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(L(`${name} on the map of Bolivia, with its lights in 2024`, `${name} en el mapa de Bolivia, con sus luces en 2024`))}">
      <defs><clipPath id="${uid}c"><path d="${path(f)}"/></clipPath>
        <filter id="${uid}g" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="7"/></filter>
        <filter id="${uid}b" x="-5%" y="-5%" width="110%" height="110%" color-interpolation-filters="sRGB"><feGaussianBlur in="SourceGraphic" stdDeviation="1.6" result="b"/><feComposite in="SourceGraphic" in2="b" operator="arithmetic" k2="1" k3="0.9"/></filter></defs>
      ${D.geo.dept.features.map(g => `<path d="${path(g)}" class="db-o"/>`).join('')}
      <g opacity=".22" filter="url(#${uid}b)">${img}</g>
      <path d="${path(f)}" class="db-glow" filter="url(#${uid}g)"/>
      <path d="${path(f)}" class="db-fill"/>
      <g clip-path="url(#${uid}c)" filter="url(#${uid}b)">${img}</g>
      <path d="${path(f)}" class="db-edge"/>
    </svg>`;
    // a scatter of stars behind the banner, the same for a department on every visit
    const band = $('#deptData');
    if (band && !band.querySelector('.dbstars')) {
      let seed = [...name].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 2147483647, 7) || 7;
      const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
      const stars = Array.from({ length: 110 }, () => { const r = rnd() < 0.08 ? 1.3 : 0.4 + rnd() * 0.6; return `<circle cx="${(rnd() * 100).toFixed(2)}%" cy="${(rnd() * 100).toFixed(2)}%" r="${r.toFixed(2)}" opacity="${(0.25 + rnd() * 0.55).toFixed(2)}"/>`; }).join('');
      band.insertAdjacentHTML('afterbegin', `<svg class="dbstars" aria-hidden="true">${stars}</svg>`);
    }
    const st = $('#deStats'); if (!st || !d) return;
    const fi = d.fits.initial;
    st.innerHTML = [[String(d.n), L('municipalities', 'municipios')], [F(fi.b, 2), L('slope within the department, 2012', 'pendiente dentro del departamento, 2012')],
      [`${F(fi.local_min, 2)}–${F(fi.local_max, 2)}`, L('MGWR local slopes here, 2012', 'pendientes locales MGWR aquí, 2012')]]
      .map(([v, t]) => `<div><b>${esc(v)}</b><span>${esc(t)}</span></div>`).join('');
  }

  PAGES.dept = async () => {
    const { D } = await P.data({ learn: false }), name = $('#deptData').dataset.name, d = (await get('departments.json')).departments.find(x => x.name === name);
    deptBanner(D, name, d).catch(e => console.warn('banner', e));
    const b = deptBounds(D, name), idx = D.muni.dept.map((x, i) => x === name ? i : -1).filter(i => i >= 0);
    let p = 'initial', gp = 'final';
    const mk = (el, extra) => { const m = N4S.mapView($(el), { labels: true, furniture: true, tipHtml: i => tip(D, i, extra(i)) }); m.setFocus(b); m.setDept(name); return m; };
    const yv = (pp, i) => N4S.yOf('total', pp)[i];
    const mA = mk('#deA', i => F(yv('initial', i), 1)), mB = mk('#deB', i => F(yv('final', i), 1)), mS = mk('#deS', i => L('local slope ', 'pendiente local ') + F(N4S.localOf('total', 'initial').b[i], 2));
    [[mA, 'initial', '#deLA'], [mB, 'final', '#deLB']].forEach(([m, pp, lg]) => { const Lr = N4S.layer('index', 'total', pp); m.setLayer(Lr); N4S.legend($(lg), Lr); });
    const Ls = N4S.layer('slope', 'total', 'initial'); mS.setLayer(Ls); N4S.legend($('#deLS'), Ls);
    const sc = N4S.scatterView($('#deSc'), { tipHtml: i => tip(D, i) });
    function fitView() {
      const f = d.fits[p], nat = N4S.olsFit(p), x = D.muni.x[p], y = N4S.yOf('total', p);
      const mx = d3.mean(idx, i => x[i]), my = d3.mean(idx, i => y[i]);
      sc.set({ x, y, line: { a: my - f.b * mx, b: f.b }, line2: { a: nat.a, b: nat.b }, xlabel: p === 'change' ? L('Change in log light', 'Cambio en log de luz') : L('Log light', 'Log de luz'), ylabel: p === 'change' ? L('Change in index', 'Cambio en el índice') : L('Index', 'Índice') });
      sc.setDept(name);
      P.kv($('#deFit'), [
        [L('Slope within the department (HC1 s.e.)', 'Pendiente dentro del departamento (e.e. HC1)'), `${F(f.b, 2)} <span class="ref">(${F(f.se, 2)})</span>`, ''],
        [L('National slope', 'Pendiente nacional'), F(nat.b, 2), ''],
        ['R²', F(f.r2, 2), ''],
        [L('MGWR local slopes here: min / median / max', 'Pendientes locales MGWR aquí: mín / mediana / máx'), `${F(f.local_min, 2)} / ${F(f.local_median, 2)} / ${F(f.local_max, 2)}`, '']
      ]);
    }
    function goalsView() {
      const rows = Object.entries(d.goals).sort((a, b) => a[0].localeCompare(b[0])), mx = 100;
      $('#deGoals').innerHTML = rows.map(([g, v]) => { const [dm, nm] = v[gp]; const G = N4S.GOAL[g];
        return `<div class="grow2"><span>${chip(+g)} ${esc(G[lang])}</span><span class="tr"><i style="width:${dm / mx * 100}%;background:${G.color}"></i><b class="nat" style="left:${nm / mx * 100}%" title="${esc(L('national mean', 'media nacional'))}"></b></span><b>${F(dm, 1)}</b><span class="ref">${dm - nm > 0 ? '+' : ''}${F(dm - nm, 1)}</span></div>`; }).join('');
    }
    table($('#deTab'), [
      { k: 'name', t: L('Municipality', 'Municipio') },
      { k: 'y12', t: L('Index 2012', 'Índice 2012'), num: true, f: v => F(v, 1) },
      { k: 'y24', t: L('Index 2024', 'Índice 2024'), num: true, f: v => F(v, 1) },
      { k: 'dy', t: L('Change', 'Cambio'), num: true, f: v => F(v, 1) },
      { k: 'l12', t: L('Light 2012', 'Luz 2012'), num: true, f: v => F(v, 2) },
      { k: 'l24', t: L('Light 2024', 'Luz 2024'), num: true, f: v => F(v, 2) },
      { k: 'b', t: L('Local slope 2012', 'Pendiente local 2012'), num: true, f: v => F(v, 2) }
    ], idx.map(i => ({ id: D.muni.id[i], name: D.muni.name[i], y12: yv('initial', i), y24: yv('final', i), dy: yv('final', i) - yv('initial', i), l12: D.muni.ntl['2012'][i], l24: D.muni.ntl['2024'][i], b: N4S.localOf('total', 'initial').b[i] })), { sort: 'y24' });
    P.seg($('#deP'), [['initial', '2012'], ['final', '2024'], ['change', PANEL.change]], p, k => { p = k; fitView(); });
    P.seg($('#deGP'), [['initial', '2012'], ['final', '2024']], gp, k => { gp = k; goalsView(); });
    fitView(); goalsView();
  };

  if (PAGES[page]) PAGES[page]().catch(e => { console.error(e); const ld = $('#load'); ld.hidden = false; ld.textContent = L('The data could not be loaded.', 'No se pudieron cargar los datos.'); });
})();
