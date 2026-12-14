/* NTL4SDG round 2: the Slope Story core shared by the four prototypes.
   A page provides the element ids used below and optional hooks:
   mapStage(step, k)  draws map steps itself (B's 3D map); otherwise an SVG map is used
   step(k, step)      runs after each step change (camera, sky, cells)
   stepExtra(k, step) returns extra HTML for a step box (A's method cells)
   mapExplorer(layer, ex) / pick(i)  replace the explorer's SVG map (B)
   ready(api), refresh(langChanged)  */
window.N4Story = (() => {
  const $ = s => document.querySelector(s);
  let T, F, esc, E;
  let D, meta, H = {}, sm, ss, em, es_, cur = -1, exL = null, shown = null, busy = null, target = null, targetUntil = 0, tick = 0;
  const ex = { ind: 'total', panel: 'initial', layer: 'index', sel: 161 };
  const dd = { ind: 'total', panel: 'initial' };
  const S = [
    { id: 'night12', show: 'map', night: '2012',
      en: ['Bolivia at night, 2012', 'Each orange dot is light seen from space: cities, towns, roads, mines, gas flares. Most of the country is dark.'],
      es: ['Bolivia de noche, 2012', 'Cada punto naranja es luz vista desde el espacio: ciudades, pueblos, caminos, minas, quemas de gas. Casi todo el país está oscuro.'] },
    { id: 'night24', show: 'map', night: '2024',
      en: ['Twelve years later', () => `The number of lit pixels rose from <strong>${N4S.estFmt('pxLitInitial', 0)}</strong> to <strong>${N4S.estFmt('pxLitFinal', 0)}</strong>, and total radiance grew by a factor of <strong>${E('radianceRatio')}</strong>.`],
      es: ['Doce años después', () => `Los píxeles iluminados pasaron de <strong>${N4S.estFmt('pxLitInitial', 0)}</strong> a <strong>${N4S.estFmt('pxLitFinal', 0)}</strong>, y la radiancia total creció <strong>${E('radianceRatio')}</strong> veces.`] },
    { id: 'index', show: 'map', layer: ['index', 'initial'],
      en: ['Development, measured on the ground', 'The SDG Atlas of Bolivia scores every municipality from 0 to 100 on the Sustainable Development Index, near the 2012 and 2024 censuses.'],
      es: ['El desarrollo, medido en el terreno', 'El Atlas de los ODS de Bolivia califica a cada municipio de 0 a 100 en el Índice de Desarrollo Sostenible, cerca de los censos de 2012 y 2024.'] },
    { id: 'sc12', show: 'sc', panel: 'initial',
      en: ['Brighter municipalities are more developed', () => `In 2012 each log unit of light goes with <strong>${E('betaOlsInitial')}</strong> more index points. Light alone explains <strong>${E('rsqOlsInitial')}</strong> of the variation.`],
      es: ['Los municipios más iluminados son más desarrollados', () => `En 2012 cada unidad log de luz va con <strong>${E('betaOlsInitial')}</strong> puntos más del índice. Solo la luz explica <strong>${E('rsqOlsInitial')}</strong> de la variación.`] },
    { id: 'sc24', show: 'sc', panel: 'final',
      en: ['And in 2024, again', () => `The slope is <strong>${E('betaOlsFinal')}</strong> and the fit <strong>${E('rsqOlsFinal')}</strong>. The same places stay brightest and most developed.`],
      es: ['Y en 2024, de nuevo', () => `La pendiente es <strong>${E('betaOlsFinal')}</strong> y el ajuste <strong>${E('rsqOlsFinal')}</strong>. Los mismos lugares siguen siendo los más iluminados y desarrollados.`] },
    { id: 'scchg', show: 'sc', panel: 'change',
      en: ['But growth in light says little about growth in development', () => `Set the change in light against the change in the index and the cloud goes flat: R² <strong>${E('rsqOlsChange')}</strong>, and <strong>${E('looOlsChange')}</strong> out of sample.`],
      es: ['Pero el crecimiento de la luz dice poco del crecimiento del desarrollo', () => `Compare el cambio en la luz con el cambio en el índice y la nube se aplana: R² <strong>${E('rsqOlsChange')}</strong>, y <strong>${E('looOlsChange')}</strong> fuera de muestra.`] },
    { id: 'models', show: 'bars',
      en: ['Neighbours predict as well as light', () => `The development of a municipality's neighbours, on its own, predicts <strong>${E('looPlaceInitial')}</strong> of its development in 2012 (out-of-sample R²). Adding light raises it to <strong>${E('looMixedInitial')}</strong>; for the change, only from <strong>${E('looPlaceChange')}</strong> to <strong>${E('looMixedChange')}</strong>.`],
      es: ['Los vecinos predicen tan bien como la luz', () => `El desarrollo de los vecinos de un municipio, por sí solo, predice <strong>${E('looPlaceInitial')}</strong> de su desarrollo en 2012 (R² fuera de muestra). Añadir la luz lo sube a <strong>${E('looMixedInitial')}</strong>; para el cambio, solo de <strong>${E('looPlaceChange')}</strong> a <strong>${E('looMixedChange')}</strong>.`] },
    { id: 'slope', show: 'map', layer: ['slope', 'initial'],
      en: ['The link varies by region, but stays positive', () => `Letting the slope vary over space, it is significantly positive in all <strong>${N4S.est('nPosMgwrInitial')}</strong> municipalities in 2012, steeper in some regions than others. For the change it is significant in only <strong>${N4S.est('nPosMgwrChange')}</strong>.`],
      es: ['El vínculo varía por región, pero sigue positivo', () => `Si la pendiente varía en el espacio, es significativamente positiva en los <strong>${N4S.est('nPosMgwrInitial')}</strong> municipios en 2012, más empinada en unas regiones que en otras. Para el cambio es significativa solo en <strong>${N4S.est('nPosMgwrChange')}</strong>.`] },
    { id: 'goals', show: 'goals',
      en: ['Goal by goal, a wide spread', () => `Light tracks <strong>${N4S.est('goalListAboveTotalInitial')}</strong> better than the total index. For <strong>${N4S.est('goalListSigNegInitial')}</strong>, brighter municipalities score lower.`],
      es: ['Objetivo por objetivo, mucha dispersión', () => `La luz sigue a <strong>${N4S.est('goalListAboveTotalInitial').replace(/SDG/g, 'ODS').replace(' and ', ' y ')}</strong> mejor que al índice total. En <strong>${N4S.est('goalListSigNegInitial').replace(/SDG/g, 'ODS').replace(' and ', ' y ')}</strong>, los municipios más iluminados puntúan más bajo.`] }
  ];

  function start(hooks) {
    H = hooks || {}; T = N4S.t; F = N4S.fmt; esc = N4S.esc; E = k => N4S.estFmt(k);
    N4S.initLang();
    // On the multi-page site each language has its own address (data-alt-<lang>); the view in the hash travels along.
    document.querySelectorAll('[data-lang]').forEach(b => b.addEventListener('click', () => { const alt = document.documentElement.dataset['alt' + b.dataset.lang[0].toUpperCase() + b.dataset.lang.slice(1)]; if (alt && b.dataset.lang !== N4S.lang) location.href = alt + location.hash; else N4S.setLang(b.dataset.lang); }));
    const press = l => document.querySelectorAll('[data-lang]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.lang === l)));
    press(N4S.lang);
    N4S.onLang(l => { press(l); if (D) refresh(true); });
    N4S.onTheme(() => { if (D) refresh(false); });
    const mb = $('#motion'); if (mb) N4S.motion.button(mb);
    // the rasters' placement (raster_meta.json) is fetched alongside the data, not after it
    const metaP = fetch(N4S.asset('raster_meta.json')).then(r => r.json());
    N4S.load(n => { const p = $('#prog'); if (p) p.textContent = (n / 1048576).toFixed(1) + ' MB'; }).then(async d => {
      D = d; meta = await metaP;
      const l = $('#load'); if (l) l.hidden = true; init();
    }).catch(e => { const p = $('#prog'); if (p) p.textContent = '— ' + e.message; });
  }
  function refresh(langChanged) {
    if (langChanged) { statics(); buildSteps(); }
    const c = cur; cur = -1; setStep(Math.max(0, c)); markRail(); explore(); depts();
    if (H.refresh) H.refresh(langChanged);
  }
  function seg(el, items, now, label, pick, dis) {
    if (!el) return;
    el.innerHTML = items.map(k => `<button type="button" data-k="${k}" aria-pressed="${k === now}" ${dis && dis(k) ? 'disabled' : ''}>${esc(label(k))}</button>`).join('');
    el.onclick = e => { const b = e.target.closest('button'); if (b && !b.disabled) pick(b.dataset.k); };
  }
  const txt = v => N4S.nb(typeof v === 'function' ? v() : esc(v));

  function buildSteps() {
    const box = $('#steps'); if (!box) return;
    const es = N4S.lang === 'es', of = k => (es ? 'Paso ' : 'Step ') + (k + 1) + (es ? ' de ' : ' of ') + S.length;
    box.innerHTML = S.map((s, k) => { const L = s[N4S.lang]; return `<div class="step" data-k="${k}" id="step-${s.id}"><div class="box"><span class="n4s-sr">${esc(of(k))}. </span><h3>${esc(L[0])}</h3><p>${txt(L[1])}</p>${H.stepExtra ? H.stepExtra(k, s) : ''}</div></div>`; }).join('');
    // the step rail: one dot per step; click (or keys) to go there
    const rail = S.map((s, k) => `<li><button type="button" data-k="${k}" aria-label="${esc(of(k) + ': ' + s[N4S.lang][0])}" title="${esc(s[N4S.lang][0])}"><i></i></button></li>`).join('');
    ['#rail', '#railh'].forEach(id => { const r = $(id); if (!r) return; r.innerHTML = rail; r.setAttribute('aria-label', es ? 'Pasos de la historia' : 'Story steps'); r.onclick = e => { const b = e.target.closest('button'); if (b) goStep(+b.dataset.k); }; });
    const sc = $('#scrolly'); if (sc) sc.setAttribute('aria-label', es ? 'Historia en 9 pasos. Las flechas y Av Pág / Re Pág mueven un paso; Inicio y Fin van al primero y al último.' : 'Story in 9 steps. Arrow keys and Page Up / Page Down move one step; Home and End go to the first and last.');
    markRail(); mids = null;
    if (H.stepsBuilt) H.stepsBuilt();
  }
  function markRail() {
    document.querySelectorAll('#rail button, #railh button').forEach(b => { const k = +b.dataset.k; b.classList.toggle('done', k < cur); if (k === cur) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current'); });
  }
  // the trigger line: mid-screen beside the stage; on phones, the middle of the reading area under the sticky stage
  const stacked = matchMedia('(max-width:900px) and (orientation:portrait),(max-width:600px)');
  function trigLine() {
    if (stacked.matches) { let b = stBottom;
      if (b == null) { const st = $('.stage'); if (!st) b = innerHeight / 2; else { const r = st.getBoundingClientRect(); b = Math.max(0, r.bottom); if (r.top <= (parseFloat(getComputedStyle(st).top) || 0) + 1) stBottom = b; } }
      return b + (innerHeight - b) / 2; }
    return innerHeight / 2;
  }
  // the active step is the last one whose text centre has passed the line
  // the centre of each step's text, in page coordinates: measured once and again only when the layout changes
  let mids = null, stBottom = null;  // the stacked stage is sticky: its bottom edge moves only when it changes size
  const measure = () => { mids = [...document.querySelectorAll('.step .box')].map(b => { const r = b.getBoundingClientRect(); return r.top + scrollY + r.height / 2; }); };
  function pickStep() {
    tick = 0; if (!D) return; if (!mids || !mids.length) measure(); if (!mids.length) return;
    const line = trigLine() + scrollY;
    let k = 0; mids.forEach((m, i) => { if (m <= line + 1) k = i; });  // 1 px: page coordinates carry sub-pixel scroll
    if (target != null) { if (k !== target && performance.now() < targetUntil) return; target = null; }
    setStep(k);
  }
  addEventListener('scroll', () => { if (!tick) tick = requestAnimationFrame(pickStep); }, { passive: true });
  new ResizeObserver(() => { mids = null; stBottom = null; }).observe(document.body);
  if ($('.stage')) new ResizeObserver(() => { stBottom = null; }).observe($('.stage'));
  addEventListener('resize', () => { if (!tick) tick = requestAnimationFrame(pickStep); });
  // go to a step: scroll its text to the line (smoothly only when motion is on); steps passed on the way are skipped
  function goStep(k, say) {
    k = Math.max(0, Math.min(S.length - 1, k));
    const b = document.querySelectorAll('.step .box')[k]; if (!b) return;
    const r = b.getBoundingClientRect(), y = scrollY + r.top + r.height / 2 - trigLine() + 2;
    const smooth = N4S.motion.on && Math.abs(y - scrollY) > 4;
    target = k; targetUntil = performance.now() + (smooth ? 1600 : 200);
    scrollTo({ top: y, behavior: smooth ? 'smooth' : 'auto' });
    if (!smooth) { target = null; setStep(k); }
    if (say !== false) { const l = $('#storylive'); if (l) { const es = N4S.lang === 'es'; l.textContent = (es ? 'Paso ' : 'Step ') + (k + 1) + (es ? ' de ' : ' of ') + S.length + ': ' + S[k][N4S.lang][0]; } }
  }
  function keys() {
    const sc = $('#scrolly'); if (!sc || sc._keys) return; sc._keys = 1;
    sc.addEventListener('keydown', e => {
      if (e.altKey || e.ctrlKey || e.metaKey || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
      if (e.target.closest && e.target.closest('.n4s-map svg, details')) return; // the maps and tables use the arrows themselves
      const d = { ArrowDown: 1, PageDown: 1, ArrowRight: 1, ArrowUp: -1, PageUp: -1, ArrowLeft: -1 }[e.key];
      const k = d ? Math.max(0, cur) + d : e.key === 'Home' ? 0 : e.key === 'End' ? S.length - 1 : null;
      if (k == null) return; e.preventDefault(); goStep(k);
    });
  }

  function setStep(k) {
    if (k === cur) return; cur = k; finish();
    document.querySelectorAll('.step').forEach(el => el.classList.toggle('on', +el.dataset.k === k));
    markRail();
    const s = S[k], es = N4S.lang === 'es';
    const plate = !!(s.night && H.nightStage && $('#Lplate')); // night steps can show the night image in the map circle
    const lay = plate ? 'plate' : s.show;
    const fig = $('#fig'); if (fig) fig.classList.toggle('night', !!s.night);
    let cap = '';
    if (s.show === 'map') {
      if (H.mapStage) H.mapStage(s, k);
      else if (plate) H.nightStage(s.night, meta);
      else if (s.night) { sm.setFill(() => 'transparent'); sm.setImage(N4S.asset('night_' + s.night + '.webp'), meta.bounds); $('#sleg').innerHTML = ''; }
      else { sm.setImage(null, null); const L = N4S.layer(s.layer[0], 'total', s.layer[1]); sm.setLayer(L); N4S.legend($('#sleg'), L); }
      cap = s.night ? (es ? `Radiancia anual tipo VIIRS, ${s.night}. Bordes: departamentos.` : `Annual VIIRS-like radiance, ${s.night}. Lines: departments.`)
        : s.layer[0] === 'slope' ? (es ? 'Pendiente local de la regresión geográficamente ponderada multiescala, 2012, en puntos del índice por unidad log de luz. Marca: la pendiente promedio.' : 'Local slope of the multiscale geographically weighted regression, 2012, in index points per log unit of light. Mark: the average slope.')
        : (es ? 'Índice de Desarrollo Sostenible, 2012, en cinco clases Fisher-Jenks (viridis): más claro, más desarrollado.' : 'Sustainable Development Index, 2012, in five Fisher-Jenks classes (viridis): lighter is more developed.');
    } else if (s.show === 'sc') {
      const p = s.panel, f = N4S.olsFit(p);
      ss.set({ x: N4S.xOf(p), y: N4S.yOf('total', p), line: { a: f.a, b: f.b }, xDomain: p === 'change' ? null : [-7, 3.5], yDomain: p === 'change' ? null : [35, 80], xlabel: p === 'change' ? T('lbl.dx') : T('lbl.x'), ylabel: p === 'change' ? T('lbl.dy') : T('lbl.y'), color: H.scColor ? H.scColor(p) : undefined }, { anim: shown === 'sc' });
      cap = (es ? 'Cada punto es un municipio, coloreado por su clase del índice, como en el mapa. Línea: mínimos cuadrados ordinarios, ' : 'Each dot is a municipality, coloured by its index class as on the map. Line: ordinary least squares, ') + T('panel.' + p) + '.';
    } else if (s.show === 'bars') {
      const col = { light: 'var(--c-light)', place: 'var(--c-place)', mixed: 'var(--c-mixed)', mgwr: 'var(--c-mgwr)' };
      $('#sbars').innerHTML = ['initial', 'change'].map(p => `<div><h4>${esc(T('panel.' + p + '.long'))}</h4>${N4S.models(p).map(m => `<div class="brow"><span>${esc(T('model.' + m.key))}</span><span class="tr"><i style="width:${Math.max(0, m.loo) * 100}%;background:${col[m.key]}"></i></span><span class="v">${F(m.loo, 2)}</span></div>`).join('')}</div>`).join('');
      cap = es ? 'R² fuera de muestra: cada municipio queda fuera de su propio ajuste.' : 'Out-of-sample R²: each municipality is left out of its own fit.';
    } else {
      const rows = N4S.IND.map(k => ({ k, g: N4S.goalFit(k, 'initial') }));
      const lo = Math.min(0, d3.min(rows, r => r.g.ci_lo_ols_std)), hi = d3.max(rows, r => r.g.ci_hi_ols_std), P = v => (v - lo) / (hi - lo) * 100;
      const hl = new Set(['01', '11', '07', '16', '10']);
      $('#sgoals').innerHTML = rows.sort((a, b) => b.g.b_ols_std - a.g.b_ols_std).map(({ k, g }) => { const c = N4S.GOAL[k].color; return `<div class="grow ${hl.has(k) ? 'hl' : ''}"><span class="lab" title="${esc(N4S.goalName(k))}">${N4S.goalTile(k, { size: 'sm', alt: false })} ${esc(k === 'total' ? N4S.goalName(k) : N4S.GOAL[k][N4S.lang])}</span><span class="tr"><span class="z" style="left:${P(0)}%"></span><span class="ci" style="left:${P(g.ci_lo_ols_std)}%;width:${P(g.ci_hi_ols_std) - P(g.ci_lo_ols_std)}%;background:${c}"></span><span class="pt" style="left:${P(g.b_ols_std)}%;background:${c}"></span></span><span class="v">${F(g.b_ols_std, 2)}</span></div>`; }).join('');
      cap = es ? 'Pendiente de solo luz en 2012, en desviaciones estándar, con intervalo de 95\u00a0% (Conley, 200\u00a0km).' : 'Slope of light alone in 2012, in standard deviations, with 95% interval (Conley, 200\u00a0km).';
    }
    const fc = $('#figcap'); if (fc) fc.textContent = cap;
    if (H.step) H.step(k, s);
    switchTo(lay, s);
  }

  // ---------- moving between pictures. Shapes become dots and back; the night circle lines up with the
  // choropleth and dissolves into it; any other switch fades out, then in. All instant when motion is off.
  const LAYERS = ['map', 'sc', 'bars', 'goals', 'plate'];
  function setLayers(name) { LAYERS.forEach(n => { const el = $('#L' + n); if (el) el.classList.toggle('on', n === name); }); shown = name; }
  function finish() { if (busy) { const b = busy; busy = null; b(); } }
  function figOnScreen(f) { const r = f.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; }
  function switchTo(lay, s) {
    const f = $('#fig'); if (!f) { setLayers(lay); return; }
    const anim = N4S.motion.on && figOnScreen(f) && shown != null;
    f.classList.toggle('instant', !anim);
    const from = shown;
    if (from === lay || !anim) { setLayers(lay); return; }
    if (from === 'map' && lay === 'sc' && sm && !sm.hasImage) return morph(true);
    if (from === 'sc' && lay === 'map' && sm && !s.night) return morph(false);
    if (from === 'plate' && lay === 'map' && H.plate) return flip(true);
    if (from === 'map' && lay === 'plate' && H.plate) return flip(false);
    setLayers(lay);
  }
  function overlay(f) {
    let ov = f.querySelector('svg.morph');
    if (!ov) { ov = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); ov.setAttribute('class', 'morph'); ov.setAttribute('aria-hidden', 'true'); f.appendChild(ov); }
    const w = f.clientWidth, h = f.clientHeight; ov.setAttribute('viewBox', `0 0 ${w} ${h}`); ov.setAttribute('width', w); ov.setAttribute('height', h);
    return ov;
  }
  function frame(el, f) { // an SVG's user units, mapped into the figure's own box
    const svg = el.querySelector('svg'), r = svg.getBoundingClientRect(), fr = f.getBoundingClientRect(), k = r.width / (+svg.getAttribute('width') || r.width);
    return { x: r.left - fr.left - f.clientLeft, y: r.top - fr.top - f.clientTop, k };
  }
  function morph(fwd) {
    const f = $('#fig'), ov = overlay(f), lm = $('#Lmap'), mf = frame(sm.el, f), sf = frame(ss.el, f), P = sm.proj, feats = D.geo.muni.features;
    const pts = [];
    for (let i = 0; i < feats.length; i++) {
      const q = ss.xy(i), c = P && P.path.centroid(feats[i]); if (!q || !c || !isFinite(c[0])) continue;
      pts.push({ i, m: [mf.x + c[0] * mf.k, mf.y + c[1] * mf.k], s: [sf.x + q[0] * sf.k, sf.y + q[1] * sf.k], cm: sm.colorOf(i), cs: ss.colorOf(i) || null });
    }
    pts.slice().sort((a, b) => a.s[0] - b.s[0]).forEach((p, k, all) => { p.d = k / Math.max(1, all.length - 1); });
    const R = ss.r, r0 = 2.2, timers = [], later = (fn, ms) => timers.push(setTimeout(fn, ms));
    const cs = d3.select(ov).style('display', 'block').selectAll('circle').data(pts, p => p.i).join('circle').attr('class', 'n4s-pt')
      .attr('cx', p => (fwd ? p.m : p.s)[0]).attr('cy', p => (fwd ? p.m : p.s)[1]).attr('r', fwd ? r0 : R)
      .style('fill', p => (fwd ? p.cm : p.cs) || null).attr('opacity', fwd ? 0 : 0.9);
    const fly = (to, rr, col, t0) => cs.transition('fly').delay(p => t0 + p.d * 140).duration(650).ease(d3.easeCubicInOut)
      .attr('cx', p => to(p)[0]).attr('cy', p => to(p)[1]).attr('r', rr).style('fill', p => col(p) || null);
    function end() {
      timers.forEach(clearTimeout); cs.interrupt('fly').interrupt('fade'); d3.select(ov).style('display', 'none').selectAll('circle').remove();
      f.classList.remove('hidept'); lm.classList.remove('ghost'); if (busy === end) busy = null; setLayers(fwd ? 'sc' : 'map');
    }
    busy = end;
    if (fwd) { // the map's shapes fade to a ghost while a dot appears on each; the dots fly to the scatter
      lm.classList.add('ghost');
      cs.transition('fade').duration(180).attr('opacity', 0.9);
      later(() => { f.classList.add('hidept'); setLayers('sc'); }, 170);
      fly(p => p.s, R, p => p.cs, 170);
      later(end, 170 + 140 + 650 + 30);
    } else { // the scatter's dots fly back onto their municipalities, which fill in again
      f.classList.add('hidept'); lm.classList.add('ghost', 'now'); void lm.offsetWidth; lm.classList.remove('now');
      setLayers('map');
      fly(p => p.m, r0, p => p.cm, 60);
      later(() => lm.classList.remove('ghost'), 60 + 140 + 560);
      later(() => cs.transition('fade').duration(220).attr('opacity', 0), 60 + 140 + 650);
      later(end, 60 + 140 + 650 + 240);
    }
  }
  function flip(fwd) {
    const pl = H.plate(), f = $('#fig');
    if (!pl || !pl.m.proj || !sm.proj) { setLayers(fwd ? 'map' : 'plate'); return; }
    const host = pl.host, pm = pl.pm, b = D.bounds;
    const geo = m => { const svg = m.el.querySelector('svg'), r = svg.getBoundingClientRect(), k = r.width / (+svg.getAttribute('width') || r.width), P = m.proj; return [r.left + P.fx(b[0]) * k, r.top + P.fy(b[3]) * k, r.left + P.fx(b[2]) * k, r.top + P.fy(b[1]) * k]; };
    pm.style.transition = 'none'; pm.style.transform = '';
    const a = geo(pl.m), c = geo(sm), pr = pm.getBoundingClientRect(), k = (c[2] - c[0]) / (a[2] - a[0]);
    const tx = c[0] - pr.left - (a[0] - pr.left) * k, ty = c[1] - pr.top - (a[1] - pr.top) * k, TR = `translate(${tx}px,${ty}px) scale(${k})`;
    const EASE = 'transform .62s cubic-bezier(.65,0,.35,1)', timers = [], later = (fn, ms) => timers.push(setTimeout(fn, ms));
    function end() {
      timers.forEach(clearTimeout); f.classList.remove('xfade'); host.classList.add('now'); host.classList.remove('flip');
      pm.style.transition = 'none'; pm.style.transform = ''; void host.offsetWidth; host.classList.remove('now'); pm.style.transition = '';
      if (busy === end) busy = null; setLayers(fwd ? 'map' : 'plate');
    }
    busy = end;
    if (fwd) { // the circle's map grows onto the choropleth's Bolivia, the dial fades, then the two dissolve in place
      host.classList.add('flip'); void pm.offsetWidth; pm.style.transition = EASE; pm.style.transform = TR;
      later(() => { f.classList.add('xfade'); setLayers('map'); }, 560);
      later(end, 560 + 440);
    } else { // the choropleth dissolves into the night image in place, which then shrinks back into the dial
      host.classList.add('flip', 'now'); pm.style.transform = TR; void host.offsetWidth; host.classList.remove('now');
      f.classList.add('xfade'); setLayers('plate');
      later(() => { pm.style.transition = EASE; pm.style.transform = ''; host.classList.remove('flip'); }, 440);
      later(end, 440 + 660);
    }
  }

  function statics() {
    document.querySelectorAll('[data-est]').forEach(el => { el.textContent = el.dataset.est === 'nMuni' ? N4S.est('nMuni') : E(el.dataset.est); });
    const opts = N4S.IND.map(k => `<option value="${k}">${esc(N4S.goalName(k))}</option>`).join('');
    if ($('#ind')) { $('#ind').innerHTML = opts; $('#ind').value = ex.ind; }
    if ($('#dind')) { $('#dind').innerHTML = opts; $('#dind').value = dd.ind; }
    if ($('#files')) $('#files').innerHTML = D.fits.files.map(f => `<tr><td><code>data/clean/${esc(f.name)}</code></td><td class="num">${F(f.bytes / 1024, 0)}</td></tr>`).join('');
    if ($('#nbs')) $('#nbs').innerHTML = N4S.NOTEBOOKS.map(nb => `<li><span>${esc(nb[N4S.lang])}<small><code>${esc(nb.file)}</code> · ${esc(T('lbl.ainb1'))}</small></span><span class="nbgo"><a class="colab" href="${esc(N4S.colabUrl(nb.file))}" target="_blank" rel="noopener">${esc(T('lbl.colab'))}</a> <a class="colab" href="https://github.com/${N4S.REPO}/blob/main/notebooks/${esc(nb.file)}" target="_blank" rel="noopener">GitHub</a></span></li>`).join('');
    if ($('#srcs')) $('#srcs').innerHTML = N4S.SOURCES.map(s => `<div><a href="${s.url}">${esc(s.name)}</a><p>${esc(s[N4S.lang])}</p></div>`).join('');
  }

  function init() {
    const phone = matchMedia('(max-width:640px),(orientation:landscape) and (max-height:500px)');
    // room for the picture: the figure's height less its legend (shorter on phones, whose legend drops its method note)
    const room = (less, f) => { const fig = $('#fig'); const h = fig && fig.clientHeight > 200 ? fig.clientHeight : innerHeight * f; return Math.round(h - less + (phone.matches ? 38 : 0)); };
    if (!H.mapStage && $('#smap')) sm = N4S.mapView($('#smap'), { tip: true, labels: true, height: w => Math.min(Math.round(w * N4S.aspect()), room(168, 0.62)) });
    if ($('#ssc')) ss = N4S.scatterView($('#ssc'), { height: w => Math.min(Math.round(w * 0.8), room(150, 0.62)) });
    const link = i => { if (em) em.setHover(i); if (es_) es_.setHover(i); };
    if (!H.mapExplorer && $('#emap')) em = N4S.mapView($('#emap'), { onClick: pickEx, onHover: link, labels: true, furniture: true });
    if ($('#esc')) es_ = N4S.scatterView($('#esc'), { onClick: pickEx, onHover: link, tipHtml: i => { const v = exL && exL.values[i]; return `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small>` + (exL && v != null && isFinite(v) ? `<span class="n4s-tipv"><i style="background:${exL.color(v)}"></i>${esc(N4S.fmtVal(exL, v))}</span>` : ''); } });
    if ($('#q')) N4S.search($('#q'), $('#ql'), i => { pickEx(i); if (H.onSearch) H.onSearch(i); else document.getElementById('explore').scrollIntoView(); });
    if ($('#ind')) $('#ind').onchange = e => { ex.ind = e.target.value; if (ex.layer === 'gain' && ex.ind !== 'total') ex.layer = 'slope'; explore(); };
    if ($('#dind')) $('#dind').onchange = e => { dd.ind = e.target.value; depts(); };
    ['data', 'ols', 'mgwr'].forEach(k => document.querySelectorAll('[data-code="' + k + '"]').forEach(el => N4S.codeTabs(el, k)));
    statics(); buildSteps(); setStep(0); N4S.wireCopy(); keys();
    // the explorer and the department section are far below the story: draw them when a reader nears them
    N4S.whenNear($('#explore') || $('#emap'), explore); N4S.whenNear($('#drows'), depts);
    requestAnimationFrame(pickStep);
    if (H.ready) H.ready(api);
  }

  function pickEx(i) {
    ex.sel = i; if (em) em.setSelected(i); if (es_) es_.setSelected(i); readout();
    if (H.pick) H.pick(i);
  }
  function exLine() {
    const x = N4S.xOf(ex.panel), y = N4S.yOf(ex.ind, ex.panel);
    if (ex.ind === 'total') { const f = N4S.olsFit(ex.panel); return { a: f.a, b: f.b }; }
    const b = N4S.goalFit(ex.ind, ex.panel).b_ols; return { a: d3.mean(y) - b * d3.mean(x), b };
  }
  function explore() {
    if (!$('#panel')) return;
    seg($('#panel'), N4S.PANELS, ex.panel, k => T('panel.' + k), k => { ex.panel = k; explore(); });
    seg($('#layer'), ['index', 'light', 'slope', 'gain'], ex.layer, k => T('layer.' + k), k => { ex.layer = k; explore(); }, k => k === 'gain' && ex.ind !== 'total');
    const L = N4S.layer(ex.layer, ex.ind, ex.panel); exL = L;
    if (H.mapExplorer) H.mapExplorer(L, ex); else { em.setLayer(L); em.setSelected(ex.sel); }
    N4S.legend($('#eleg'), L);
    const ln = exLine();
    es_.set({ x: N4S.xOf(ex.panel), y: N4S.yOf(ex.ind, ex.panel), line: ln, xlabel: ex.panel === 'change' ? T('lbl.dx') : T('lbl.x'), ylabel: N4S.goalName(ex.ind, true), color: i => L.values[i] == null ? null : L.color(L.values[i]) });
    es_.setSelected(ex.sel);
    const g = N4S.goalFit(ex.ind, ex.panel);
    $('#ecap').textContent = N4S.lang === 'es' ? `Pendiente promedio ${F(ln.b, 2)}, R² ${F(g.r2_ols, 2)}; fuera de muestra: solo luz ${F(g.loo_r2_ols, 2)}, solo lugar ${F(g.loo_r2_place, 2)}, pendiente variable ${F(g.loo_r2_mgwr, 2)}.` : `Average slope ${F(ln.b, 2)}, R² ${F(g.r2_ols, 2)}; out of sample: light alone ${F(g.loo_r2_ols, 2)}, place alone ${F(g.loo_r2_place, 2)}, varying slope ${F(g.loo_r2_mgwr, 2)}.`;
    readout();
    if (H.explored) H.explored(L, ex);
  }
  function readout() {
    const el = $('#rd'); if (!el) return;
    const i = ex.sel, L = N4S.localOf(ex.ind, ex.panel), y = D.muni.y[ex.ind];
    el.innerHTML = `<h4>${esc(D.muni.name[i])}</h4><span class="note">${esc(D.muni.dept[i])}</span><dl><dt>${esc(N4S.goalName(ex.ind, true))}</dt><dd>${F(y['2012'][i], 1)} → ${F(y['2024'][i], 1)}</dd><dt>${esc(T('lbl.light12'))} → 2024</dt><dd>${F(D.muni.ntl['2012'][i], 2)} → ${F(D.muni.ntl['2024'][i], 2)}&nbsp;${esc(T('lbl.radiance'))}</dd><dt>${esc(T('lbl.slope'))}</dt><dd>${F(L.b[i], 2)} · ${esc(L.sig[i] ? T('lbl.sig') : T('lbl.notsig'))}</dd><dt>${esc(T('lbl.rank'))}</dt><dd>${N4S.rankOf(N4S.yOf(ex.ind, ex.panel), i)} ${esc(T('lbl.of'))} 343</dd></dl>${H.readoutExtra ? H.readoutExtra(i) : ''}`;
    if (H.readoutDone) H.readoutDone(i, el);
  }
  function depts() {
    const box = $('#drows'); if (!box) return;
    seg($('#dpanel'), N4S.PANELS, dd.panel, k => T('panel.' + k), k => { dd.panel = k; depts(); });
    const x = N4S.xOf(dd.panel), y = N4S.yOf(dd.ind, dd.panel), nat = N4S.ols(x, y);
    const rows = D.depts.map(d => ({ d, r: N4S.ols(x, y, D.muni.dept.map((v, i) => v === d ? i : -1).filter(i => i >= 0)) })).sort((a, b) => b.r.b - a.r.b);
    const lo = Math.min(0, d3.min(rows, r => r.r.b - 1.96 * r.r.se)), hi = Math.max(nat.b, d3.max(rows, r => r.r.b)), P = v => (v - lo) / (hi - lo) * 100;
    const old = new Map([...box.querySelectorAll('.drow')].map(el => [el.dataset.d, el]));
    const live = N4S.motion.on && old.size === rows.length && rows.every(({ d }) => old.has(d));
    box.classList.toggle('still', !N4S.motion.on);
    if (!live) {
      box.innerHTML = rows.map(({ d }) => `<div class="drow" data-d="${esc(d)}"><span>${esc(d)}</span><span class="tr"><i></i><span class="nat"></span></span><span class="v"><b></b> <small></small></span></div>`).join('');
    }
    const first = new Map(); if (live) old.forEach((el, d) => first.set(d, el.getBoundingClientRect().top));
    rows.forEach(({ d, r }) => {
      const el = box.querySelector(`.drow[data-d="${CSS.escape(d)}"]`); box.appendChild(el); // into the new order
      const bar = el.querySelector('.tr i'), sig = Math.abs(r.b) > 1.96 * r.se;
      bar.style.left = Math.min(P(0), P(r.b)) + '%'; bar.style.width = Math.abs(P(r.b) - P(0)) + '%'; bar.style.opacity = sig ? 1 : 0.4;
      el.querySelector('.nat').style.left = P(nat.b) + '%';
      const v = el.querySelector('.v b'), was = el._b; el._b = r.b;
      if (live && was != null) N4S.tweenText(v, was, r.b, q => F(q, 2)); else v.textContent = F(r.b, 2);
      el.querySelector('.v small').textContent = `(${r.n})`;
    });
    if (live) { // slide each row from where it was to its new place
      box.querySelectorAll('.drow').forEach(el => { const dy = first.get(el.dataset.d) - el.getBoundingClientRect().top; if (!dy) return; el.style.transition = 'none'; el.style.transform = `translateY(${dy}px)`; });
      void box.offsetWidth;
      box.querySelectorAll('.drow').forEach(el => { if (!el.style.transform) return; el.style.transition = 'transform .56s cubic-bezier(.65,0,.35,1)'; el.style.transform = ''; });
    }
    $('#dcap').textContent = N4S.lang === 'es' ? `Línea vertical: la pendiente nacional, ${F(nat.b, 2)}. Barras claras: no significativas al 5 % (error HC1). Entre paréntesis: municipios.` : `Vertical line: the national slope, ${F(nat.b, 2)}. Pale bars: not significant at 5% (HC1 error). In brackets: municipalities.`;
    if (H.deptsDone) H.deptsDone(rows, nat);
  }

  const api = {
    S, ex, dd, seg, setStep, explore, pickEx, readout, redraw: () => { if (D) refresh(false); },
    get D() { return D; }, get meta() { return meta; }, get cur() { return cur; }, get stageMap() { return sm; }, get stageScatter() { return ss; }, get exLayer() { return exL; }, get shown() { return shown; }, goStep, trigLine
  };
  return Object.assign(api, { start });
})();
