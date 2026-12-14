/* NTL4SDG prototypes: shared data, i18n, statistics, map and scatter views. Needs d3 v7. */
var N4S = (function () {
  'use strict';

  // ---------- indicators, panels, models
  const IND = ['total', '01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '13', '15', '16', '17'];
  const GOAL = {
    total: { n: 0, color: '#1f6f78', en: 'Sustainable Development Index', es: 'Índice de Desarrollo Sostenible', sen: 'SDI', ses: 'IDS' },
    '01': { n: 1, color: '#E5243B', en: 'No poverty', es: 'Fin de la pobreza' },
    '02': { n: 2, color: '#DDA63A', en: 'Zero hunger', es: 'Hambre cero' },
    '03': { n: 3, color: '#4C9F38', en: 'Good health and well-being', es: 'Salud y bienestar' },
    '04': { n: 4, color: '#C5192D', en: 'Quality education', es: 'Educación de calidad' },
    '05': { n: 5, color: '#FF3A21', en: 'Gender equality', es: 'Igualdad de género' },
    '06': { n: 6, color: '#26BDE2', en: 'Clean water and sanitation', es: 'Agua limpia y saneamiento' },
    '07': { n: 7, color: '#FCC30B', en: 'Affordable and clean energy', es: 'Energía asequible y no contaminante' },
    '08': { n: 8, color: '#A21942', en: 'Decent work and economic growth', es: 'Trabajo decente y crecimiento económico' },
    '09': { n: 9, color: '#FD6925', en: 'Industry, innovation and infrastructure', es: 'Industria, innovación e infraestructura' },
    '10': { n: 10, color: '#DD1367', en: 'Reduced inequalities', es: 'Reducción de las desigualdades' },
    '11': { n: 11, color: '#FD9D24', en: 'Sustainable cities and communities', es: 'Ciudades y comunidades sostenibles' },
    '13': { n: 13, color: '#3F7E44', en: 'Climate action', es: 'Acción por el clima' },
    '15': { n: 15, color: '#56C02B', en: 'Life on land', es: 'Vida de ecosistemas terrestres' },
    '16': { n: 16, color: '#00689D', en: 'Peace, justice and strong institutions', es: 'Paz, justicia e instituciones sólidas' },
    '17': { n: 17, color: '#19486A', en: 'Partnerships for the goals', es: 'Alianzas para lograr los objetivos' }
  };
  const PANELS = ['initial', 'final', 'change'];
  const MODELS = ['light', 'place', 'mixed', 'mgwr'];

  // ---------- i18n
  const DICT = {
    en: {
      'nav.findings': 'Findings', 'nav.explore': 'Explore', 'nav.goals': 'Goals', 'nav.learn': 'Learn', 'nav.data': 'Data',
      'nav.replicate': 'Replicate', 'nav.sources': 'Sources', 'search.ph': 'Find a municipality',
      'site.sub': 'Nighttime lights and sustainable development in Bolivia',
      'panel.initial': '2012', 'panel.final': '2024', 'panel.change': 'Change 2012–2024',
      'panel.initial.long': 'Levels in 2012', 'panel.final.long': 'Levels in 2024', 'panel.change.long': 'Change, 2012 to 2024',
      'layer.index': 'Development', 'layer.light': 'Light', 'layer.slope': 'Local slope', 'layer.gain': 'What light adds',
      'model.light': 'Light alone', 'model.place': 'Place alone', 'model.mixed': 'Place + light, one slope', 'model.mgwr': 'Place + light, varying slope',
      'lbl.indicator': 'Indicator', 'lbl.panel': 'Period', 'lbl.layer': 'Map shows', 'lbl.dept': 'Department', 'lbl.all': 'All of Bolivia',
      'lbl.loo': 'Out-of-sample R²', 'lbl.x': 'Light, log of mean radiance', 'lbl.dx': 'Change in light, log points',
      'lbl.y': 'SDG index, points (0–100)', 'lbl.dy': 'Change in SDG index, points', 'lbl.ols': 'Average slope (OLS)',
      'lbl.notsig': 'Not significant', 'lbl.allpos': 'every local slope is above 0', 'lbl.allneg': 'every local slope is below 0', 'lbl.sig': 'Significant', 'lbl.rank': 'Rank', 'lbl.of': 'of',
      'lbl.light12': 'Light 2012', 'lbl.light24': 'Light 2024', 'lbl.slope': 'Local slope', 'lbl.radiance': 'nW/cm²/sr',
      'lbl.pick': 'Click a municipality on the map or in the scatter.', 'lbl.mapof': 'Map of Bolivia\'s 343 municipalities',
      'lbl.series': 'Light, 2012–2024', 'lbl.jenks': 'Fisher-Jenks, 5 classes', 'lbl.shared': 'breaks shared by 2012 and 2024', 'lbl.own': 'breaks for the change, with 0 as a break', 'lbl.class': 'Class', 'lbl.munis': 'municipalities', 'lbl.km': 'km', 'lbl.inset': 'Bolivia in South America', 'lbl.bars': 'Bars: municipalities per class.',
      'lbl.copy': 'Copy', 'lbl.copied': 'Copied', 'lbl.colab': 'Open in Colab', 'lbl.github': 'View on GitHub', 'lbl.output': 'Output', 'lbl.nums': 'View the numbers', 'lbl.rows': 'rows', 'lbl.sortby': 'Sort by', 'lbl.mapkeys': 'Arrow keys move between municipalities, Enter selects, Escape clears.', 'lbl.muni': 'Municipality', 'lbl.value': 'Value', 'lbl.lang': 'Language', 'lbl.plotcap': 'The plot this code draws, from the same run.',
      'lbl.soon': 'Links go live when the public repository opens.', 'lbl.pdf': 'Preprint (anonymized PDF)',
      'lbl.notpaper': 'Computed live in your browser: not an estimate of the paper.',
      'lbl.loading': 'Loading data', 'lbl.underreview': 'Paper under review. Authors are withheld until publication.',
      'lbl.beyond': 'Beyond the paper',
      'code.ok': '✓ Tested: reproduces the paper\'s estimates exactly.', 'code.ran': '✓ Tested: runs on the replication package.',
      'code.notrun': 'Not run on our test machine (needs the GWmodel package). The Python version is the reference.',
      'code.nostata': 'Stata has no standard MGWR command. Use the Python or R version.',
      'motion.pause': 'Pause motion', 'motion.play': 'Play motion',
      'lbl.ainb': 'AI notebooks', 'lbl.ainb1': 'AI notebook',
      'lbl.ainb.what': 'AI notebooks are Python notebooks written to be read and extended with an AI assistant: each step comes with a plain-language prompt you can give it. Every one runs in Google Colab, with nothing to install.'
    },
    es: {
      'nav.findings': 'Hallazgos', 'nav.explore': 'Explorar', 'nav.goals': 'Objetivos', 'nav.learn': 'Aprender', 'nav.data': 'Datos',
      'nav.replicate': 'Replicar', 'nav.sources': 'Fuentes', 'search.ph': 'Buscar un municipio',
      'site.sub': 'Luces nocturnas y desarrollo sostenible en Bolivia',
      'panel.initial': '2012', 'panel.final': '2024', 'panel.change': 'Cambio 2012–2024',
      'panel.initial.long': 'Niveles en 2012', 'panel.final.long': 'Niveles en 2024', 'panel.change.long': 'Cambio, de 2012 a 2024',
      'layer.index': 'Desarrollo', 'layer.light': 'Luz', 'layer.slope': 'Pendiente local', 'layer.gain': 'Lo que aporta la luz',
      'model.light': 'Solo luz', 'model.place': 'Solo lugar', 'model.mixed': 'Lugar + luz, una pendiente', 'model.mgwr': 'Lugar + luz, pendiente variable',
      'lbl.indicator': 'Indicador', 'lbl.panel': 'Periodo', 'lbl.layer': 'El mapa muestra', 'lbl.dept': 'Departamento', 'lbl.all': 'Toda Bolivia',
      'lbl.loo': 'R² fuera de muestra', 'lbl.x': 'Luz, log de la radiancia media', 'lbl.dx': 'Cambio en la luz, puntos log',
      'lbl.y': 'Índice ODS, puntos (0–100)', 'lbl.dy': 'Cambio en el índice ODS, puntos', 'lbl.ols': 'Pendiente promedio (MCO)',
      'lbl.notsig': 'No significativa', 'lbl.allpos': 'toda pendiente local es mayor que 0', 'lbl.allneg': 'toda pendiente local es menor que 0', 'lbl.sig': 'Significativa', 'lbl.rank': 'Puesto', 'lbl.of': 'de',
      'lbl.light12': 'Luz 2012', 'lbl.light24': 'Luz 2024', 'lbl.slope': 'Pendiente local', 'lbl.radiance': 'nW/cm²/sr',
      'lbl.pick': 'Haga clic en un municipio del mapa o del diagrama.', 'lbl.mapof': 'Mapa de los 343 municipios de Bolivia',
      'lbl.series': 'Luz, 2012–2024', 'lbl.jenks': 'Fisher-Jenks, 5 clases', 'lbl.shared': 'cortes comunes a 2012 y 2024', 'lbl.own': 'cortes propios del cambio, con 0 como corte', 'lbl.class': 'Clase', 'lbl.munis': 'municipios', 'lbl.km': 'km', 'lbl.inset': 'Bolivia en Sudamérica', 'lbl.bars': 'Barras: municipios por clase.',
      'lbl.copy': 'Copiar', 'lbl.copied': 'Copiado', 'lbl.colab': 'Abrir en Colab', 'lbl.github': 'Ver en GitHub', 'lbl.output': 'Resultado', 'lbl.nums': 'Ver los números', 'lbl.rows': 'filas', 'lbl.sortby': 'Ordenar por', 'lbl.mapkeys': 'Las flechas mueven entre municipios, Intro selecciona, Escape borra.', 'lbl.muni': 'Municipio', 'lbl.value': 'Valor', 'lbl.lang': 'Lenguaje', 'lbl.plotcap': 'El gráfico que dibuja este código, de la misma ejecución.',
      'lbl.soon': 'Los enlaces se activan cuando abra el repositorio público.', 'lbl.pdf': 'Preprint (PDF anonimizado)',
      'lbl.notpaper': 'Calculado en su navegador: no es una estimación del artículo.',
      'lbl.loading': 'Cargando datos', 'lbl.underreview': 'Artículo en revisión. Los autores se omiten hasta su publicación.',
      'lbl.beyond': 'Más allá del artículo',
      'code.ok': '✓ Probado: reproduce exactamente las estimaciones del artículo.', 'code.ran': '✓ Probado: corre sobre el paquete de replicación.',
      'code.notrun': 'No ejecutado en nuestra máquina de prueba (requiere el paquete GWmodel). La versión de Python es la referencia.',
      'code.nostata': 'Stata no tiene un comando estándar de MGWR. Use la versión de Python o R.',
      'motion.pause': 'Pausar movimiento', 'motion.play': 'Reanudar movimiento',
      'lbl.ainb': 'Cuadernos de IA', 'lbl.ainb1': 'Cuaderno de IA',
      'lbl.ainb.what': 'Los cuadernos de IA son cuadernos de Python escritos para leerlos y ampliarlos con un asistente de IA: cada paso trae una instrucción en lenguaje sencillo para darle. Todos corren en Google Colab, sin instalar nada.'
    }
  };
  let lang = 'en';
  const langFns = [];
  function addDict(d) { for (const l of ['en', 'es']) Object.assign(DICT[l], d[l] || {}); }
  function t(k) { return (DICT[lang] && DICT[lang][k]) ?? DICT.en[k] ?? k; }
  function goalName(ind, short) {
    const g = GOAL[ind];
    if (ind === 'total') return short ? g['s' + lang] : g[lang];
    return (short ? (lang === 'es' ? 'ODS\u00a0' : 'SDG\u00a0') + g.n : (lang === 'es' ? 'ODS\u00a0' : 'SDG\u00a0') + g.n + ': ' + g[lang]);
  }
  function applyI18n(root) {
    (root || document).querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
    (root || document).querySelectorAll('[data-i18n-ph]').forEach(el => { el.placeholder = t(el.dataset.i18nPh); });
    (root || document).querySelectorAll('[data-en]').forEach(el => { el.innerHTML = el.dataset[lang] || el.dataset.en; });
  }
  function setLang(l) {
    lang = l; document.documentElement.lang = l;
    try { localStorage.setItem('n4s-lang', l); } catch (e) { /* storage may be off */ }
    applyI18n(); langFns.forEach(f => f(l));
  }
  function onLang(f) { langFns.push(f); }
  // A page served at /en/ or /es/ fixes its language (data-lang-fixed); the single-page copy remembers the choice.
  function initLang() { const f = document.documentElement.dataset.langFixed; let l = f || 'en'; if (!f) { try { l = localStorage.getItem('n4s-lang') || 'en'; } catch (e) { } } setLang(l); }
  // Where the page's own files live ('../assets/' and so on), with the version of each file that the build lists on
  // <html data-v> (a hash of its content): the browser and the service worker keep a copy until the file changes.
  let VER = null;
  function asset(f) {
    const h = document.documentElement;
    if (!VER) { try { VER = JSON.parse(h.dataset.v || '{}'); } catch (e) { VER = {}; } }
    return (h.dataset.assets || '') + f + (VER[f] ? '?v=' + VER[f] : '');
  }

  // ---------- numbers
  // numbers: the locale's decimal mark, a true minus sign (U+2212), and no "−0.00"
  const NF = {};
  function fmt(v, d = 2) {
    if (v == null || !isFinite(v)) return '–';
    if (+v.toFixed(d) === 0) v = 0;
    const k = lang + d, f = NF[k] || (NF[k] = new Intl.NumberFormat(lang === 'es' ? 'es-BO' : 'en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));
    return f.format(v).replace(/^-/, '\u2212');
  }
  // keep a goal's label with its number, and a number with its unit, on one line
  function nb(s) { return String(s).replace(/\b(SDG|ODS) (\d)/g, '$1\u00a0$2').replace(/(\d) (%|km|nW\/cm²\/sr)/g, '$1\u00a0$2'); }
  function est(k) { return D && D.est[k]; }
  function estNum(k) { const s = est(k); return s == null ? NaN : +String(s).replace(/[,<=\s]/g, ''); }
  function estFmt(k, d = 2) { const v = estNum(k); return isFinite(v) ? fmt(v, d) : (est(k) ?? '–'); }

  // ---------- data loading with real progress (bytes received)
  let D = null;
  async function fetchJSON(url, onBytes) {
    const res = await fetch(asset(url));
    if (!res.ok) throw new Error(url + ' ' + res.status);
    if (!res.body || !res.body.getReader) { const j = await res.json(); return j; }
    const reader = res.body.getReader(); const chunks = []; let n = 0;
    for (; ;) { const { done, value } = await reader.read(); if (done) break; chunks.push(value); n += value.length; onBytes(value.length); }
    const all = new Uint8Array(n); let o = 0; for (const c of chunks) { all.set(c, o); o += c.length; }
    return JSON.parse(new TextDecoder().decode(all));
  }
  // The municipalities come in two files (make_pages.py splits muni.json): muni_core.json, with the total index, and
  // muni_goals.json, with the 15 goals. opts.goals: 'later' fetches the goals only once the rest has arrived;
  // opts.series: 'later' does the same with the light series, and false skips it. D.goalsReady, D.seriesReady and
  // D.allReady are promises of D with those parts in it. The story page asks for both later, so that its first
  // figures wait only for what they show; every other page gets the whole of D at once, as before.
  async function load(onProgress, opts) {
    opts = opts || {};
    let got = 0; const tick = b => { got += b; onProgress && onProgress(got); };
    // the capitals' light peaks (cities.json) travel alongside, not after; without them, labels fall back to
    // municipality centroids
    const citiesP = fetch(asset('cities.json')).then(r => r.ok ? r.json() : null).catch(() => null);
    const goalsP = opts.goals === 'later' ? null : fetchJSON('muni_goals.json', tick);
    const seriesP = opts.series === 'later' || opts.series === false ? null : fetchJSON('series.json', tick);
    const [muni, fits, topo, estj] = await Promise.all(['muni_core.json', 'fits.json', 'geo.topo.json', 'estimates.json'].map(f => fetchJSON(f, tick)));
    // the outlines travel as one quantized topology (round 4); back to the FeatureCollections the maps draw
    const geo = { muni: topojson.feature(topo, topo.objects.muni), dept: topojson.feature(topo, topo.objects.dept) };
    const cities = await citiesP;
    D = { muni, fits, geo, est: estj, series: null, cities, goalsLoaded: false };
    D.depts = Array.from(new Set(muni.dept)).sort();
    D.bounds = topo.nationBounds || boundsOf(geo.muni);
    const addGoals = g => { Object.assign(muni.y, g.y); Object.assign(muni.local, g.local); D.goalsLoaded = true; return D; };
    if (goalsP) addGoals(await goalsP);
    if (seriesP) D.series = await seriesP;
    D.goalsReady = goalsP ? Promise.resolve(D) : fetchJSON('muni_goals.json', () => { }).then(addGoals);
    D.seriesReady = opts.series === 'later' ? fetchJSON('series.json', () => { }).then(s => { D.series = s; return D; }) : Promise.resolve(D);
    D.allReady = Promise.all([D.goalsReady, D.seriesReady]).then(() => D);
    return D;
  }
  function boundsOf(fc) {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    const walk = c => { if (typeof c[0] === 'number') { if (c[0] < x0) x0 = c[0]; if (c[0] > x1) x1 = c[0]; if (c[1] < y0) y0 = c[1]; if (c[1] > y1) y1 = c[1]; } else c.forEach(walk); };
    fc.features.forEach(f => walk(f.geometry.coordinates));
    return [x0, y0, x1, y1];
  }

  // ---------- values
  function yOf(ind, panel) {
    const y = D.muni.y[ind];
    if (panel === 'initial') return y['2012'];
    if (panel === 'final') return y['2024'];
    return y['2024'].map((v, i) => v - y['2012'][i]);
  }
  function xOf(panel) { return D.muni.x[panel]; }
  function localOf(ind, panel) { return D.muni.local[ind][panel]; }
  function goalFit(ind, panel) { return D.fits.goals.find(r => r.indicator === ind && r.panel === panel); }
  function olsFit(panel, arm) { return D.fits.ols.find(r => r.panel === panel && r.arm === (arm || 'baseline')); }
  function mgwrFit(panel) { return D.fits.mgwr.find(r => r.panel === panel && r.arm === 'baseline'); }
  function placeFit(panel) { return D.fits.place.find(r => r.panel === panel); }
  function models(panel) {
    const m = mgwrFit(panel), p = placeFit(panel);
    return [{ key: 'light', loo: m.loo_r2_ols }, { key: 'place', loo: p.loo_r2_place }, { key: 'mixed', loo: p.loo_r2_mixed }, { key: 'mgwr', loo: m.loo_r2_mgwr }];
  }
  function rankOf(values, i, desc = true) {
    const v = values[i]; let r = 1; for (const w of values) if (desc ? w > v : w < v) r++; return r;
  }

  // ---------- statistics in the browser (sandbox only)
  function ols(x, y, idx) {
    idx = idx || x.map((_, i) => i);
    const pts = idx.filter(i => isFinite(x[i]) && isFinite(y[i]));
    const n = pts.length; if (n < 3) return null;
    let sx = 0, sy = 0; for (const i of pts) { sx += x[i]; sy += y[i]; }
    const mx = sx / n, my = sy / n; let sxx = 0, sxy = 0, syy = 0;
    for (const i of pts) { const dx = x[i] - mx, dy = y[i] - my; sxx += dx * dx; sxy += dx * dy; syy += dy * dy; }
    const b = sxy / sxx, a = my - b * mx;
    let rss = 0, hc = 0;
    for (const i of pts) { const e = y[i] - a - b * x[i]; rss += e * e; const dx = x[i] - mx; hc += dx * dx * e * e; }
    const se = Math.sqrt(hc / (sxx * sxx) * n / (n - 2)); // HC1
    return { a, b, se, r2: 1 - rss / syy, n };
  }
  function planar() { // km on an equirectangular plane (sandbox only; the paper uses UTM 20S points)
    const c = Math.cos(-16.3 * Math.PI / 180);
    return D.muni.lon.map((lon, i) => [lon * 111.32 * c, D.muni.lat[i] * 110.57]);
  }
  let _dist = null;
  function gwr(x, y, k) { // one regressor, adaptive bisquare kernel with k nearest neighbours
    const P = planar(), n = P.length;
    if (!_dist) { _dist = []; for (let i = 0; i < n; i++) { const r = new Float64Array(n); for (let j = 0; j < n; j++) r[j] = Math.hypot(P[i][0] - P[j][0], P[i][1] - P[j][1]); _dist.push(r); } }
    const out = new Array(n);
    for (let i = 0; i < n; i++) {
      const d = _dist[i], s = Array.from(d).sort((a, b) => a - b), dk = s[Math.min(k, n - 1)] || 1;
      let sw = 0, sx = 0, sy = 0;
      const w = new Float64Array(n);
      for (let j = 0; j < n; j++) { if (d[j] < dk) { const u = d[j] / dk; w[j] = (1 - u * u) ** 2; sw += w[j]; sx += w[j] * x[j]; sy += w[j] * y[j]; } }
      const mx = sx / sw, my = sy / sw; let sxx = 0, sxy = 0;
      for (let j = 0; j < n; j++) if (w[j] > 0) { sxx += w[j] * (x[j] - mx) ** 2; sxy += w[j] * (x[j] - mx) * (y[j] - my); }
      out[i] = sxx > 0 ? sxy / sxx : NaN;
    }
    return out;
  }

  // ---------- theme
  const themeFns = [];
  function cssVar(name, el) { return getComputedStyle(el || document.documentElement).getPropertyValue(name).trim(); }
  function onTheme(f) { themeFns.push(f); }
  const mo = new MutationObserver(() => themeFns.forEach(f => f()));
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  try { matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => themeFns.forEach(f => f())); } catch (e) { }

  // ---------- colour scales
  const NTL_RAMP = d3.interpolateRgbBasis(['#3b1a0c', '#b24210', '#e47018', '#faa82c', '#ffde8a', '#fffff5']);
  const DIV = d3.interpolateRgbBasis(['#b8501f', '#eb6834', '#f6b89c', '#f2f2ee', '#9ec5f4', '#2a78d6', '#1b4f91']);
  const DIV_DARK = d3.interpolateRgbBasis(['#ff9a5c', '#d0662f', '#7a4128', '#2a2f33', '#2f5d8f', '#4f94e6', '#a9cdfa']);
  const SEQ = d3.interpolateRgbBasis(['#f3efe2', '#bfe0d6', '#6fb7b0', '#2a8a8f', '#145e6e', '#0b3446']);
  const SEQ_DARK = d3.interpolateRgbBasis(['#10232a', '#16444c', '#1f6f74', '#3ea39a', '#8fd6c2', '#e4fbef']);
  function isDark() {
    const a = document.documentElement.dataset.theme;
    if (a === 'dark') return true; if (a === 'light') return false;
    return matchMedia('(prefers-color-scheme: dark)').matches;
  }
  // a layer: values, colour function, legend description
  // v3: every data map in 5 Fisher-Jenks classes, coloured with viridis. Breaks are fitted to 2012 and
  // 2024 pooled (one colour, one level, in both years); change maps get their own breaks. On slope and
  // change maps 0 is a class break whenever values lie on both sides of it (classify.js).
  const VIR = d3.interpolateViridis, K = 5, CLS = {};
  function rawOf(kind, ind, panel) {
    if (kind === 'index') return yOf(ind, panel);
    if (kind === 'light') return xOf(panel);
    if (kind === 'slope') return localOf(ind, panel).b;
    return localOf('total', panel).gain;
  }
  function classesOf(kind, ind, panel) {
    const grp = panel === 'change' ? 'change' : 'levels', key = kind + '|' + (kind === 'gain' ? 'total' : ind) + '|' + grp;
    if (!CLS[key]) {
      const vals = grp === 'change' ? rawOf(kind, ind, 'change') : rawOf(kind, ind, 'initial').concat(rawOf(kind, ind, 'final'));
      CLS[key] = N4SClass.classify(vals, K, { zero: kind === 'slope' || grp === 'change' });
      CLS[key].grp = grp;
    }
    return CLS[key];
  }
  function layer(kind, ind, panel) {
    const v = rawOf(kind, ind, panel), C = classesOf(kind, ind, panel);
    const cols = d3.range(C.k).map(c => VIR(C.k > 1 ? c / (C.k - 1) : 0.5));
    let unit, hatch = null, mark = null;
    const log = kind === 'light' && panel !== 'change';
    if (kind === 'index') unit = panel === 'change' ? t('lbl.dy') : t('lbl.y');
    else if (kind === 'light') unit = panel === 'change' ? t('lbl.dx') : t('lbl.light12').replace(/ 2012/, '') + ', ' + t('lbl.radiance');
    else if (kind === 'slope') {
      const L = localOf(ind, panel); hatch = L.sig.map(s => !s);
      const ref = ind === 'total' ? olsFit(panel).b : goalFit(ind, panel).b_ols;
      unit = t('lbl.slope'); mark = { value: ref, label: t('lbl.ols') };
    } else unit = t('layer.gain') + ' (R²)';
    const counts = new Array(C.k).fill(0); let lo = Infinity, hi = -Infinity;
    v.forEach(a => { if (a == null || !isFinite(a)) return; counts[C.classOf(a)]++; if (a < lo) lo = a; if (a > hi) hi = a; });
    const span = C.edges[C.k] - C.edges[0], dec = span < 0.1 ? 3 : span < 5 ? 2 : span < 200 ? 1 : 0;
    const legend = { kind, unit, log, dec, k: C.k, edges: C.edges, zeroAt: C.zeroAt, grp: C.grp, counts, cols,
      side: kind === 'slope' ? (lo >= 0 ? 'pos' : hi <= 0 ? 'neg' : null) : null };
    return { kind, values: v, classOf: a => C.classOf(a), color: a => cols[C.classOf(a)], legend, hatch, mark };
  }
  function fmtVal(L, v) {
    if (v == null || !isFinite(v)) return '–';
    if (L.legend.log) { const r = Math.exp(v) - 0.001; return fmt(Math.max(0, r), r < 0.1 ? 3 : r < 10 ? 2 : 1) + '\u00a0' + t('lbl.radiance'); }
    const d = L.kind === 'index' ? 1 : L.kind === 'gain' ? (L.legend.dec > 2 ? 3 : 2) : 2;
    return (L.legend.grp === 'change' && v > 0 ? '+' : '') + fmt(v, d);
  }

  // ---------- projection: lon/lat to a plane scaled by cos(latitude), so a lon/lat raster aligns exactly
  function projector(w, h, pad, b) {
    b = b || D.bounds; pad = pad ?? 8;
    const c = Math.cos(-16.3 * Math.PI / 180), bw = (b[2] - b[0]) * c, bh = b[3] - b[1];
    const k = Math.min((w - 2 * pad) / bw, (h - 2 * pad) / bh), ox = (w - bw * k) / 2, oy = (h - bh * k) / 2;
    const fx = lon => ox + (lon - b[0]) * c * k, fy = lat => oy + (b[3] - lat) * k;
    const path = d3.geoPath(d3.geoTransform({ point(x, y) { this.stream.point(fx(x), fy(y)); } }));
    return { fx, fy, path, k };
  }
  // Sections below the first screen are drawn as a reader nears them, not all at load: a phone then lays out and
  // paints only what is being read. lazy(el, fn) draws with fn when el comes within 1.5 screens (or margin px) of
  // view, and also in quiet moments (no scrolling for 200 ms), one at a time, when it is the next undrawn section
  // below the reader and within four screens, so a section is usually ready before it is reached. refresh() redraws
  // a drawn section now if it is near, or marks it to redraw when it next comes near (a change of theme or language
  // need not redraw the whole page); mark() says fn has just run by another way. whenNear(el, fn) is lazy without
  // the handle.
  const pend = new Set(), ric = window.requestIdleCallback || (cb => setTimeout(cb, 50));
  let lastScroll = 0, quietT = 0, ahead = null;
  function preDraw() {
    // the first waiting section, in page order, between the top of the screen and four screens below it (an observer
    // keeps that list: no layout is read here)
    let best = null;
    for (const s of pend) if (s.ahead && (!best || (best.el.compareDocumentPosition(s.el) & Node.DOCUMENT_POSITION_PRECEDING))) best = s;
    if (best) ric(() => { if (performance.now() - lastScroll > 180) best.draw(); quiet(); }, { timeout: 2000 });
  }
  function quiet() { clearTimeout(quietT); quietT = setTimeout(preDraw, 200); }
  addEventListener('scroll', () => { lastScroll = performance.now(); if (pend.size) quiet(); }, { passive: true });
  const loaded = new Promise(r => { if (document.readyState === 'complete') r(); else addEventListener('load', r, { once: true }); });
  function observer(cb, margin) {
    try { return new IntersectionObserver(cb, { root: document, rootMargin: margin }); } catch (e) { return new IntersectionObserver(cb, { rootMargin: margin }); }
  }
  function lazy(el, fn, margin) {
    const s = { el, drawn: false, stale: false, near: false, ahead: false };
    const done = () => { s.drawn = true; s.stale = false; if (pend.delete(s) && ahead) ahead.unobserve(el); };
    const draw = () => { done(); fn(); };
    s.draw = () => { if (!s.drawn || s.stale) draw(); };
    s.refresh = () => { if (!s.drawn) return; if (s.near) draw(); else s.stale = true; };
    s.mark = done;   // fn ran by another way (a click, a link)
    if (!el || !('IntersectionObserver' in window)) { s.near = true; draw(); return s; }
    observer(es => { s.near = es[es.length - 1].isIntersecting; if (s.near) s.draw(); }, margin != null ? margin + 'px 0px' : '150% 0px').observe(el);
    if (!ahead) ahead = observer(es => es.forEach(e => { e.target.__lazy.ahead = e.isIntersecting; }), '0px 0px 400% 0px');
    el.__lazy = s; ahead.observe(el); pend.add(s);
    loaded.then(() => setTimeout(quiet, 1000));
    return s;
  }
  function whenNear(el, fn, margin) { lazy(el, fn, margin); }
  // A jump to a place on the page (a link to #id, a step back to one, the search, a shared view) lands while sections
  // above it may still wait to be drawn, or for data, and they grow when they are. Until the reader next scrolls,
  // touches, clicks or types, the place is held where the jump put it: each change of the page's height is offset in
  // the frame it happens, before it is painted. Where the browser keeps the place by itself (scroll anchoring), the
  // place has not moved and nothing is done. jump(el, smooth) scrolls to el (to its top less scroll-padding-top) and
  // holds it.
  let pin = null, pinT = 0, pinRO = null;
  function keep() {
    if (!pin || pin.top == null || pin.smooth) return;
    if (performance.now() - pin.t > 30000) { pin = null; return; }
    const d = pin.el.getBoundingClientRect().top - pin.top;
    if (Math.abs(d) > 0.5) scrollBy(0, d);
  }
  function hold(el, smooth) {
    if (!el || !('ResizeObserver' in window)) return;
    if (!pinRO) {
      pinRO = new ResizeObserver(keep); pinRO.observe(document.body);
      const off = () => { pin = null; };
      ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach(t => addEventListener(t, off, { capture: true, passive: true }));
      // a smooth jump is held once it ends (no scrolling for 150 ms), first set right if the page grew on the way
      addEventListener('scroll', () => {
        if (!pin || !pin.smooth) return;
        clearTimeout(pinT);
        pinT = setTimeout(() => { if (!pin || !pin.smooth) return; pin.smooth = false; pin.el.scrollIntoView({ block: 'start' }); pin.top = pin.el.getBoundingClientRect().top; }, 150);
      }, { passive: true });
    }
    const p = pin = { el, top: null, t: performance.now(), smooth: !!smooth };
    // where the jump put it: measured in the next frame, before the sections it brought near have drawn
    if (!smooth) requestAnimationFrame(() => { if (pin === p) p.top = el.getBoundingClientRect().top; });
  }
  function jump(el, smooth) {
    if (!el) return;
    el.scrollIntoView({ block: 'start', behavior: smooth ? 'smooth' : 'auto' });
    hold(el, smooth);
  }
  const target = h => { try { return h && h.length > 1 ? document.getElementById(decodeURIComponent(h.slice(1))) : null; } catch (e) { return null; } };
  document.addEventListener('click', e => {
    const a = e.target.closest && e.target.closest('a[href^="#"]');
    if (a && !e.defaultPrevented) hold(target(a.getAttribute('href')));
  });
  addEventListener('hashchange', () => { const el = target(location.hash); if (el && !(pin && pin.el === el)) hold(el); });   // after a link: held already
  loaded.then(() => { if (scrollY > 0) hold(target(location.hash)); });   // a page opened at #id
  // a feature's box in lon/lat, from its rings (computed once, kept on the feature)
  function bboxOf(f) {
    if (f.__bb) return f.__bb;
    const q = [Infinity, Infinity, -Infinity, -Infinity], g = f.geometry, polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
    for (const poly of polys) for (const ring of poly) for (const [x, y] of ring) { if (x < q[0]) q[0] = x; if (y < q[1]) q[1] = y; if (x > q[2]) q[2] = x; if (y > q[3]) q[3] = y; }
    return (f.__bb = q);
  }
  function aspect() { const b = D.bounds, c = Math.cos(-16.3 * Math.PI / 180); return (b[3] - b[1]) / ((b[2] - b[0]) * c); }

  // ---------- tooltip
  function tip(container) {
    const el = document.createElement('div'); el.className = 'n4s-tip'; el.hidden = true; container.appendChild(el);
    return {
      show(html, x, y) { el.innerHTML = html; el.hidden = false; const cw = container.clientWidth; el.style.left = Math.min(x + 12, cw - el.offsetWidth - 4) + 'px'; el.style.top = (y + 12) + 'px'; },
      hide() { el.hidden = true; }
    };
  }
  function esc(s) { return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

  // ---------- map view
  // v3: capital labels, a linked hover outline, colours that glide when the layer changes, and, on
  // request, map furniture (km scale bar, South America locator) and pan/zoom.
  let uid = 0;
  const CAPITALS = [['Sucre', 'Chuquisaca', 'Sucre'], ['Nuestra Señora de La Paz', 'La Paz', 'La Paz'], ['Cochabamba', 'Cochabamba', 'Cochabamba'], ['Oruro', 'Oruro', 'Oruro'], ['Potosí', 'Potosí', 'Potosí'], ['Tarija', 'Tarija', 'Tarija'], ['Santa Cruz de la Sierra', 'Santa Cruz', 'Santa Cruz'], ['Trinidad', 'Beni', 'Trinidad'], ['Cobija', 'Pando', 'Cobija']];
  let capIdx = null;
  function capitals() {
    if (!capIdx) {
      const at = new Map(((D.cities && D.cities.cities) || []).map(c => [c.i, [c.lon, c.lat]]));
      capIdx = CAPITALS.map(([n, d, l]) => { const i = D.muni.name.findIndex((m, k) => m === n && D.muni.dept[k] === d); return { i, l, ll: at.get(i) }; }).filter(c => c.i >= 0);
    }
    return capIdx;
  }
  let SA = null;
  function loadSA() { if (!SA) SA = fetch(asset('sa.json')).then(r => r.json()).catch(() => null); return SA; }
  function mapView(container, o) {
    o = o || {};
    const id = 'm' + (++uid);
    container.classList.add('n4s-map'); if (o.zoom) container.classList.add('n4s-zoom');
    const svg = d3.select(container).append('svg').attr('role', 'img').attr('aria-label', o.label || 'Map of Bolivia\'s 343 municipalities');
    const defs = svg.append('defs');
    defs.append('pattern').attr('id', id + 'h').attr('patternUnits', 'userSpaceOnUse').attr('width', 5).attr('height', 5).attr('patternTransform', 'rotate(45)')
      .append('line').attr('x1', 0).attr('y1', 0).attr('x2', 0).attr('y2', 5).attr('class', 'n4s-hatch');
    // the brightest classes of a light map shine a little on dark backgrounds (shown in dark theme only, by CSS)
    const glowBlur = defs.append('filter').attr('id', id + 'g').attr('x', '-30%').attr('y', '-30%').attr('width', '160%').attr('height', '160%')
      .append('feGaussianBlur').attr('stdDeviation', 3);
    // night images: an alpha curve that lets only the brightest pixels through (the lights coming on) and a soft bloom
    let nightA = null, nightBlur = null;
    if (o.night) {
      const nf = defs.append('filter').attr('id', id + 'n').attr('x', '-5%').attr('y', '-5%').attr('width', '110%').attr('height', '110%').attr('color-interpolation-filters', 'sRGB');
      nightA = nf.append('feComponentTransfer').attr('in', 'SourceGraphic').attr('result', 'lit').append('feFuncA').attr('type', 'gamma').attr('amplitude', 1).attr('exponent', 1).attr('offset', 0);
      nightBlur = nf.append('feGaussianBlur').attr('in', 'lit').attr('stdDeviation', 2).attr('result', 'bloom');
      nf.append('feComposite').attr('in', 'lit').attr('in2', 'bloom').attr('operator', 'arithmetic').attr('k1', 0).attr('k2', 1).attr('k3', 0.8).attr('k4', 0);
    }
    const root = svg.append('g');
    const gImg = root.append('g'), gM = root.append('g'), gG = root.append('g').attr('class', 'n4s-glow').attr('filter', `url(#${id}g)`).style('pointer-events', 'none'), gH = root.append('g').style('pointer-events', 'none'), gD = root.append('g').style('pointer-events', 'none'), gS = root.append('g').style('pointer-events', 'none'), gV = root.append('g').style('pointer-events', 'none');
    if (o.night) gImg.attr('filter', `url(#${id}n)`);
    const gL = svg.append('g').attr('class', 'n4s-labs').style('pointer-events', 'none'), gF = svg.append('g').attr('class', 'n4s-fur').style('pointer-events', 'none');
    const tt = tip(container);
    // keyboard reading: maps with tooltips take focus; arrows move between municipalities
    const kbd = o.tip !== false;
    let kf = null, cent = [];
    const live = kbd ? document.createElement('div') : null;
    if (live) { live.className = 'n4s-sr'; live.setAttribute('aria-live', 'polite'); container.appendChild(live); svg.attr('tabindex', 0).attr('role', 'application'); }
    let seen = null; // with a focus: does a shape reach the frame?
    let P = null, fill = () => 'none', hatch = null, sel = null, hov = null, dept = null, img = null, imgB = null, w = 0, h = 0, focus = null, L = null, zt = d3.zoomIdentity, painted = false, zoomB = null;
    const feats = D.geo.muni.features;
    let inset = null;
    if (o.furniture) {
      inset = document.createElement('div'); inset.className = 'n4s-inset'; inset.setAttribute('role', 'img'); container.appendChild(inset);
      loadSA().then(fc => { if (fc) { inset.dataset.ok = '1'; drawInset(fc); } });
    }
    function drawInset(fc) {
      if (!inset || !fc) return;
      const iw = Math.round(Math.max(64, Math.min(124, w * 0.2))), b = [-82, -56, -34, 13], c = Math.cos(-20 * Math.PI / 180);
      const k = iw / ((b[2] - b[0]) * c), ih = Math.round((b[3] - b[1]) * k);
      const path = d3.geoPath(d3.geoTransform({ point(x, y) { this.stream.point((x - b[0]) * c * k, (b[3] - y) * k); } }));
      inset.setAttribute('aria-label', t('lbl.inset'));
      inset.innerHTML = `<svg viewBox="0 0 ${iw} ${ih}" width="${iw}" height="${ih}">${fc.features.map(f => `<path d="${path(f)}" class="${f.properties.a3 === 'BOL' ? 'bo' : ''}"></path>`).join('')}</svg>`;
    }
    function tipFor(i) {
      if (o.tipHtml) return o.tipHtml(i);
      let s = `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small>`;
      if (L && !img) {
        const v = L.values[i];
        if (v != null && isFinite(v)) s += `<span class="n4s-tipv"><i style="background:${L.color(v)}"></i>${esc(fmtVal(L, v))}<small> · ${esc(t('lbl.class'))} ${L.classOf(v) + 1}/${L.legend.k}</small></span>`;
      }
      return s;
    }
    function draw() {
      w = container.clientWidth; if (!w) return;
      h = o.height ? o.height(w) : Math.round(w * aspect());
      svg.attr('viewBox', `0 0 ${w} ${h}`).attr('width', w).attr('height', h);
      const b = focus || D.bounds; P = projector(w, h, o.pad ?? 6, b);
      // a map zoomed on a place (focus, no free zoom) draws only the shapes that reach its frame, with a margin for
      // strokes and the glow's blur: the others would only be clipped
      seen = null;
      if (focus && !o.zoom) {
        const c = Math.cos(-16.3 * Math.PI / 180), m = 24, x0 = P.fx(b[0]), y0 = P.fy(b[3]);
        const lo0 = b[0] + (-m - x0) / (c * P.k), lo1 = b[0] + (w + m - x0) / (c * P.k), la1 = b[3] + (y0 + m) / P.k, la0 = b[3] - (h + m - y0) / P.k;
        seen = f => { const q = bboxOf(f); return q[0] <= lo1 && q[2] >= lo0 && q[1] <= la1 && q[3] >= la0; };
      }
      if (nightBlur) nightBlur.attr('stdDeviation', Math.max(1, w / 240).toFixed(2));
      glowBlur.attr('stdDeviation', Math.max(2, Math.min(5, w / 160)).toFixed(2));
      placeImage();
      // o.shapes false: a map under another that takes every pointer (the hero's 2012 | 2024 split) needs no shapes
      gM.selectAll('path').data(o.shapes === false ? [] : seen ? feats.filter(seen) : feats, f => f.properties.i).join('path').attr('d', P.path).attr('class', 'n4s-muni')
        .on('pointermove', (ev, f) => { const i = f.properties.i; const [x, y] = d3.pointer(ev, container); hover(i); o.onHover && o.onHover(i); if (o.tip !== false) tt.show(tipFor(i), x, y); })
        .on('pointerleave', () => { tt.hide(); hover(null); o.onHover && o.onHover(null); })
        .on('click', (ev, f) => { o.onClick && o.onClick(f.properties.i); });
      gD.selectAll('path').data(D.geo.dept.features).join('path').attr('d', P.path).attr('class', 'n4s-dept');
      if (zoomB) { zoomB.extent([[0, 0], [w, h]]).translateExtent([[0, 0], [w, h]]); }
      cent = feats.map(f => P.path.centroid(f));
      if (kbd) svg.attr('aria-label', (o.label || t('lbl.mapof')) + '. ' + t('lbl.mapkeys'));
      paint(false); paintSel(); hover(hov); labels(); scaleBar(); if (SA && inset && inset.dataset.ok) SA.then(drawInset);
    }
    function placeImage() {
      gImg.selectAll('image').data(img ? [img] : []).join('image').attr('href', d => d).attr('preserveAspectRatio', 'none')
        .attr('x', P.fx(imgB ? imgB[0] : 0)).attr('y', P.fy(imgB ? imgB[3] : 0))
        .attr('width', imgB ? P.fx(imgB[2]) - P.fx(imgB[0]) : 0).attr('height', imgB ? P.fy(imgB[1]) - P.fy(imgB[3]) : 0);
    }
    function tipText(i) {
      let s = D.muni.name[i] + ', ' + D.muni.dept[i];
      if (L && !img) { const v = L.values[i]; if (v != null && isFinite(v)) s += ': ' + fmtVal(L, v) + ', ' + t('lbl.class').toLowerCase() + ' ' + (L.classOf(v) + 1) + ' ' + t('lbl.of') + ' ' + L.legend.k; }
      return s;
    }
    function kset(i) {
      kf = i; hover(i); o.onHover && o.onHover(i);
      const c = zt.apply(cent[i] || [w / 2, h / 2]); tt.show(tipFor(i), c[0], c[1]); live.textContent = tipText(i);
    }
    function kclear() { if (kf == null) return; kf = null; tt.hide(); hover(null); o.onHover && o.onHover(null); }
    function kstart() {
      if (sel != null) return sel;
      let best = 0, bd = Infinity; cent.forEach((c, i) => { const d = (c[0] - w / 2) ** 2 + (c[1] - h / 2) ** 2; if (d < bd) { bd = d; best = i; } }); return best;
    }
    function kmove(dx, dy) {
      if (kf == null) { kset(kstart()); return; }
      const a = cent[kf]; let best = null, bs = Infinity;
      cent.forEach((c, j) => {
        if (j === kf || !isFinite(c[0])) return;
        const ex = c[0] - a[0], ey = c[1] - a[1], along = ex * dx + ey * dy; if (along <= 0.5) return;
        const score = along + 2.4 * Math.abs(ex * dy - ey * dx); if (score < bs) { bs = score; best = j; }
      });
      if (best != null) kset(best);
    }
    if (kbd) {
      const K = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
      svg.on('keydown', ev => {
        if (K[ev.key]) { ev.preventDefault(); kmove(...K[ev.key]); }
        else if ((ev.key === 'Enter' || ev.key === ' ') && kf != null) { ev.preventDefault(); o.onClick && o.onClick(kf); }
        else if (ev.key === 'Escape' && kf != null) { ev.preventDefault(); ev.stopPropagation(); kclear(); }
      }).on('focus', () => { if (kf == null && svg.node().matches(':focus-visible')) kset(kstart()); }).on('blur', kclear);
    }
    function paint(anim) {
      const ps = gM.selectAll('path');
      if (anim && painted && motion.on) ps.transition('fill').duration(450).ease(d3.easeCubicOut).attr('fill', f => fill(f.properties.i));
      else ps.interrupt('fill').attr('fill', f => fill(f.properties.i));
      ps.attr('opacity', f => dept && D.muni.dept[f.properties.i] !== dept ? 0.18 : 1);
      painted = true;
      gH.selectAll('path').data(hatch ? feats.filter(f => hatch[f.properties.i] && (!seen || seen(f))) : []).join('path').attr('d', P ? P.path : null).attr('fill', `url(#${id}h)`)
        .attr('opacity', f => dept && D.muni.dept[f.properties.i] !== dept ? 0.18 : 1);
      // the glow repeats the two brightest classes of a light map, blurred: the colours of the classes do not change
      const top = L && L.kind === 'light' && !img ? L.legend.k - 2 : Infinity, cls = f => { const v = L.values[f.properties.i]; return v == null || !isFinite(v) ? -1 : L.classOf(v); };
      gG.selectAll('path').data(top < Infinity ? feats.filter(f => cls(f) >= top && (!seen || seen(f))) : []).join('path').attr('d', P ? P.path : null)
        .attr('fill', f => fill(f.properties.i)).attr('fill-opacity', f => cls(f) > top ? 0.85 : 0.4)
        .attr('opacity', f => dept && D.muni.dept[f.properties.i] !== dept ? 0.18 : 1);
    }
    function paintSel() { gS.selectAll('path').data(sel == null ? [] : [feats[sel]]).join('path').attr('d', P ? P.path : null).attr('class', 'n4s-sel'); }
    function hover(i) { hov = i; gV.selectAll('path').data(i == null || !P ? [] : [feats[i]]).join('path').attr('d', P ? P.path : null).attr('class', 'n4s-hov'); }
    function labels() {
      // labels: true hides them under a night image; labels: 'always' keeps them there too
      const data = o.labels && (!img || o.labels === 'always') && P ? capitals() : [];
      const g = gL.selectAll('g.cap').data(data, d => d.i).join(en => { const e = en.append('g').attr('class', 'cap'); e.append('circle').attr('r', 2.6); e.append('text'); return e; });
      // where each city sits: at its light peak when known, else at its municipality's centroid
      const at = d => zt.apply(d.ll ? [P.fx(d.ll[0]), P.fy(d.ll[1])] : P.path.centroid(feats[d.i]));
      const boxes = data.map(d => { const [x, y] = at(d); return { x: x - 3.5, y: y - 3.5, width: 7, height: 7 }; });
      const hit = b => boxes.some(q => b.x < q.x + q.width && q.x < b.x + b.width && b.y < q.y + q.height && q.y < b.y + b.height);
      g.each(function (d) {
        const [x, y] = at(d), t = d3.select(this).attr('transform', `translate(${x},${y})`).select('text').text(d.l);
        // try right, left, above and below the dot; keep the first spot that covers no other label or dot
        const R = ['start', 6, 4], L = ['end', -6, 4], spots = x > w * 0.78 ? [L, R, ['end', -5, -6], ['end', -5, 13]] : [R, L, ['start', 5, -6], ['start', 5, 13]];
        const put = ([a, dx, dy]) => t.attr('text-anchor', a).attr('x', dx).attr('y', dy);
        try {
          let best = null;
          for (const sp of spots) { put(sp); const b = t.node().getBBox(), bb = { x: b.x + x - 1, y: b.y + y - 1, width: b.width + 2, height: b.height + 2 }; if (!hit(bb)) { best = bb; break; } }
          if (best) boxes.push(best); else { put(spots[0]); const b = t.node().getBBox(); boxes.push({ x: b.x + x, y: b.y + y, width: b.width, height: b.height }); }
        } catch (e) { put(spots[0]); /* not rendered yet: keep the default spot */ }
      });
    }
    function scaleBar() {
      gF.selectAll('*').remove();
      if (!o.furniture || !P) return;
      const kmpp = 110.57 / (P.k * zt.k), target = w * 0.2 * kmpp;
      const nice = [5, 10, 20, 25, 50, 100, 200, 250, 500, 1000].reduce((a, b) => b <= target ? b : a, 5), len = nice / kmpp;
      const x0 = w - 12 - len, y0 = h - 16, g = gF.append('g').attr('transform', `translate(${x0},${y0})`).attr('class', 'n4s-sbar');
      g.append('rect').attr('class', 'bg').attr('x', -6).attr('y', -18).attr('width', len + 12).attr('height', 26).attr('rx', 6);
      g.append('rect').attr('class', 'k').attr('width', len / 2).attr('height', 5);
      g.append('rect').attr('class', 'w').attr('x', len / 2).attr('width', len / 2).attr('height', 5);
      g.append('text').attr('x', 0).attr('y', -5).text('0');
      g.append('text').attr('x', len).attr('y', -5).attr('text-anchor', 'end').text(fmt(nice, 0) + '\u00a0' + t('lbl.km'));
      container.dataset.kmpp = kmpp; container.dataset.bar = nice;
    }
    if (o.zoom) {
      zoomB = d3.zoom().scaleExtent([1, 16]).on('zoom', e => { zt = e.transform; root.attr('transform', zt); labels(); scaleBar(); });
      svg.call(zoomB);
    }
    const ro = new ResizeObserver(() => { if (container.clientWidth !== w) draw(); }); ro.observe(container);
    return {
      setFill(f, hb) { fill = f; hatch = hb || null; L = null; paint(false); },
      colorOf(i) { return fill(i); }, get hasImage() { return !!img; }, get focusIndex() { return kf; },
      setLayer(l) { L = l; fill = i => { const v = l.values[i]; return v == null || !isFinite(v) ? 'transparent' : l.color(v); }; hatch = l.hatch; paint(true); },
      setSelected(i) { sel = i; paintSel(); },
      setHover(i) { hover(i); },
      setDept(d) { dept = d; paint(false); },
      setImage(href, bounds) { img = href; imgB = bounds; if (P) { placeImage(); paint(false); labels(); } else draw(); }, // the shapes stay
      lights(e) { if (nightA) nightA.attr('exponent', e); },
      setFocus(b) { focus = b; draw(); },
      zoomBy(f) { if (zoomB) svg.transition().duration(motion.on ? 300 : 0).call(zoomB.scaleBy, f); },
      zoomReset() { if (zoomB) svg.transition().duration(motion.on ? 300 : 0).call(zoomB.transform, d3.zoomIdentity); },
      redraw: draw, get proj() { return P; }, get zoom() { return zt; }, el: container
    };
  }

  // ---------- scatter view (v3: linked hover ring; round 4: dots glide, axes rescale, the fit line swings)
  function scatterView(container, o) {
    o = o || {};
    container.classList.add('n4s-scatter');
    const svg = d3.select(container).append('svg').attr('role', 'img').attr('aria-label', o.label || 'Scatter of development against light');
    const gx = svg.append('g').attr('class', 'n4s-ax'), gy = svg.append('g').attr('class', 'n4s-ax'), gl = svg.append('g'), gp = svg.append('g'), gs = svg.append('g').style('pointer-events', 'none'), gv = svg.append('g').style('pointer-events', 'none');
    const xl = svg.append('text').attr('class', 'n4s-axl'), yl = svg.append('text').attr('class', 'n4s-axl');
    const tt = tip(container), R = o.r || 3.6, DUR = 560;
    let S = { x: [], y: [] }, sel = null, hov = null, dept = null, w = 0, h = 0, sx, sy, drawn = false;
    const stop = g => g.selectAll('*').interrupt('sc');
    function draw(anim) {
      w = container.clientWidth; if (!w) return; h = o.height ? o.height(w) : Math.max(240, Math.min(420, Math.round(w * 0.72)));
      const m = { l: 46, r: 12, t: 10, b: 40 };
      svg.attr('viewBox', `0 0 ${w} ${h}`).attr('width', w).attr('height', h);
      const idx = S.x.map((_, i) => i).filter(i => isFinite(S.x[i]) && isFinite(S.y[i]));
      const xe = S.xDomain || d3.extent(idx, i => S.x[i]), ye = S.yDomain || d3.extent(idx, i => S.y[i]);
      const px = (xe[1] - xe[0]) * 0.04 || 1, py = (ye[1] - ye[0]) * 0.06 || 1;
      sx = d3.scaleLinear([xe[0] - px, xe[1] + px], [m.l, w - m.r]); sy = d3.scaleLinear([ye[0] - py, ye[1] + py], [h - m.b, m.t]);
      const T = anim && drawn && motion.on ? svg.transition('sc').duration(DUR).ease(d3.easeCubicInOut) : null;
      const ax = d3.axisBottom(sx).ticks(Math.max(3, Math.floor(w / 80))).tickSizeOuter(0), ay = d3.axisLeft(sy).ticks(5).tickSizeOuter(0).tickSize(-(w - m.l - m.r));
      gx.attr('transform', `translate(0,${h - m.b})`); gy.attr('transform', `translate(${m.l},0)`);
      if (T) { gx.transition(T).call(ax); gy.transition(T).call(ay); } else { stop(gx); stop(gy); gx.call(ax); gy.call(ay); }
      gy.selectAll('.tick line').attr('class', 'grid');
      xl.attr('x', w - m.r).attr('y', h - 6).attr('text-anchor', 'end').text(S.xlabel || '');
      yl.attr('x', m.l + 4).attr('y', m.t + 10).text(S.ylabel || '');
      const lines = [];
      if (S.line) lines.push(Object.assign({ cls: 'n4s-ols' }, S.line));
      if (S.line2) lines.push(Object.assign({ cls: 'n4s-ols2' }, S.line2));
      const ls = gl.selectAll('line').data(lines, d => d.cls).join('line').attr('class', d => d.cls);
      const d0 = sx.domain();
      (T ? ls.transition(T) : ls.interrupt('sc')).attr('x1', sx(d0[0])).attr('x2', sx(d0[1])).attr('y1', d => sy(d.a + d.b * d0[0])).attr('y2', d => sy(d.a + d.b * d0[1]));
      const cs = gp.selectAll('circle').data(idx, i => i).join(
        en => en.append('circle').attr('class', 'n4s-pt').attr('r', R).attr('cx', i => sx(S.x[i])).attr('cy', i => sy(S.y[i])).attr('opacity', T ? 0 : null),
        up => up,
        ex => { if (T) ex.transition(T).attr('opacity', 0).remove(); else ex.remove(); });
      cs.on('pointermove', (ev, i) => { const [x, y] = d3.pointer(ev, container); hover(i); o.onHover && o.onHover(i); tt.show(o.tipHtml ? o.tipHtml(i) : esc(D.muni.name[i]), x, y); })
        .on('pointerleave', () => { tt.hide(); hover(null); o.onHover && o.onHover(null); })
        .on('click', (ev, i) => o.onClick && o.onClick(i));
      (T ? cs.transition(T) : cs.interrupt('sc')).attr('cx', i => sx(S.x[i])).attr('cy', i => sy(S.y[i]));
      paintDots(!!T); paintSel(T); hover(hov);
      drawn = true;
    }
    function paintDots(anim) {
      const ps = gp.selectAll('circle'), f = i => S.color ? S.color(i) : null, op = i => dept && D.muni.dept[i] !== dept ? 0.12 : 0.9;
      if (anim) ps.transition('pf').duration(DUR).ease(d3.easeCubicInOut).style('fill', f).attr('opacity', op);
      else ps.interrupt('pf').style('fill', f).attr('opacity', op);
    }
    function paintSel(T) {
      const c = gs.selectAll('circle').data(sel == null || !isFinite(S.x[sel]) || !isFinite(S.y[sel]) ? [] : [sel]).join('circle').attr('class', 'n4s-ptsel').attr('r', 7);
      (T ? c.transition(T) : c).attr('cx', i => sx(S.x[i])).attr('cy', i => sy(S.y[i]));
    }
    function hover(i) {
      hov = i; if (!sx) return;
      gv.selectAll('circle').data(i == null || !isFinite(S.x[i]) || !isFinite(S.y[i]) ? [] : [i]).join('circle').attr('class', 'n4s-pthov')
        .attr('cx', i => sx(S.x[i])).attr('cy', i => sy(S.y[i])).attr('r', 6.5);
    }
    const ro = new ResizeObserver(() => { if (container.clientWidth !== w) draw(false); }); ro.observe(container);
    return {
      set(s, opt) { S = s; draw(!(opt && opt.anim === false)); }, setSelected(i) { sel = i; if (sx) paintSel(null); }, setHover(i) { hover(i); }, setDept(d) { dept = d; paintDots(false); },
      redraw: () => draw(false), el: container, r: R, get data() { return S; },
      xy(i) { return sx && isFinite(S.x[i]) && isFinite(S.y[i]) ? [sx(S.x[i]), sy(S.y[i])] : null; },
      colorOf(i) { return S.color ? S.color(i) : null; }
    };
  }

  // ---------- numbers that count to their new value (off when motion is off)
  function tweenText(node, a, b, f, dur) {
    if (node._tw) cancelAnimationFrame(node._tw); node._tw = 0;
    if (!motion.on || !isFinite(a) || !isFinite(b) || a === b) { node.textContent = f(b); return; }
    const t0 = performance.now(); dur = dur || 560;
    const step = now => { const u = Math.min(1, (now - t0) / dur); node.textContent = f(a + (b - a) * d3.easeCubicInOut(u)); node._tw = u < 1 ? requestAnimationFrame(step) : 0; };
    node._tw = requestAnimationFrame(step);
  }

  // ---------- legend (HTML): five colour steps, the break values between them, and a count bar per class.
  // When only the values change (same kind of map), the bars grow, the numbers count and the marks slide.
  function legend(el, L) {
    if (!L || !L.legend) { el.innerHTML = ''; el._lg = null; return; }
    const g = L.legend, k = g.k, mx = Math.max(1, ...g.counts);
    const lab = (v, at) => {
      if (at === g.zeroAt) return '0';
      if (g.log) { const r = Math.max(0, Math.exp(v) - 0.001); return r < 0.0005 ? '0' : fmt(r, r < 0.1 ? 3 : r < 1 ? 2 : r < 10 ? 1 : 0); }
      return fmt(v, g.dec);
    };
    const pos = v => { const c = Math.min(k - 1, Math.max(0, L.classOf(v))), a = g.edges[c], b = g.edges[c + 1]; const f = b > a ? Math.max(0, Math.min(1, (v - a) / (b - a))) : 0.5; return (c + f) / k * 100; };
    const barH = n => Math.max(2, n / mx * 100) + '%';
    const sr = `<ul class="n4s-sr">${g.counts.map((n, c) => `<li>${esc(t('lbl.class'))} ${c + 1}: ${lab(g.edges[c], c)} – ${lab(g.edges[c + 1], c + 1)}, ${n} ${esc(t('lbl.munis'))}</li>`).join('')}</ul>`;
    const foot = `<div class="n4s-legu"><span class="u">${esc(g.unit)}</span>${L.mark ? ` · <span class="n4s-legkey"></span> ${esc(L.mark.label)} ${fmt(L.mark.value)}` : ''}${L.hatch ? ` · <span class="n4s-hkey"></span> ${esc(t('lbl.notsig'))}` : ''}${g.side ? ` · <b class="n4s-legside">${esc(t(g.side === 'pos' ? 'lbl.allpos' : 'lbl.allneg'))}</b>` : ''}</div>`
      + `<div class="n4s-legm">${g.note ? esc(g.note) : `${esc(t('lbl.jenks'))}; ${esc(t(g.grp === 'change' ? 'lbl.own' : 'lbl.shared'))}`}. ${esc(t('lbl.bars'))}</div>`;
    const prev = el._lg, box = el.querySelector('.n4s-legc');
    if (prev && box && prev.k === k && prev.kind === g.kind && prev.log === g.log && motion.on) {
      box.querySelectorAll('.n4s-lcounts span').forEach((s, c) => { s.querySelector('b').style.height = barH(g.counts[c]); tweenText(s.querySelector('em'), prev.counts[c], g.counts[c], v => String(Math.round(v))); });
      const steps = box.querySelector('.n4s-lsteps');
      steps.querySelectorAll(':scope > span:not(.n4s-legmark):not(.n4s-legzero)').forEach((s, c) => { s.style.background = g.cols[c]; });
      let mk = steps.querySelector('.n4s-legmark');
      if (L.mark && isFinite(L.mark.value)) { if (!mk) { mk = document.createElement('span'); mk.className = 'n4s-legmark'; steps.appendChild(mk); } mk.style.left = pos(L.mark.value) + '%'; mk.title = L.mark.label; } else if (mk) mk.remove();
      let z = steps.querySelector('.n4s-legzero');
      if (g.zeroAt != null) { if (!z) { z = document.createElement('span'); z.className = 'n4s-legzero'; steps.appendChild(z); } z.style.left = g.zeroAt / k * 100 + '%'; } else if (z) z.remove();
      box.querySelectorAll('.n4s-ledges span').forEach((s, i) => {
        s.className = (i === 0 ? 'a' : i === k ? 'z' : '') + (i === g.zeroAt ? ' zero' : '');
        if (i === g.zeroAt || i === prev.zeroAt) s.textContent = lab(g.edges[i], i); else tweenText(s, prev.edges[i], g.edges[i], v => lab(v, i));
      });
      box.querySelector('.n4s-sr').outerHTML = sr;
      box.querySelector('.n4s-legu').remove(); box.querySelector('.n4s-legm').outerHTML = foot;
    } else {
      let h = `<div class="n4s-leg n4s-legc" role="group" aria-label="${esc(t('lbl.jenks'))}">`;
      h += `<div class="n4s-lcounts" aria-hidden="true">${g.counts.map(n => `<span><em>${n}</em><b style="height:${barH(n)}"></b></span>`).join('')}</div>`;
      h += `<div class="n4s-lsteps" aria-hidden="true">${g.cols.map(c => `<span style="background:${c}"></span>`).join('')}`;
      if (L.mark && isFinite(L.mark.value)) h += `<span class="n4s-legmark" style="left:${pos(L.mark.value)}%" title="${esc(L.mark.label)}"></span>`;
      if (g.zeroAt != null) h += `<span class="n4s-legzero" style="left:${g.zeroAt / k * 100}%"></span>`;
      h += `</div><div class="n4s-ledges" aria-hidden="true">${g.edges.map((v, i) => `<span class="${i === 0 ? 'a' : i === k ? 'z' : ''}${i === g.zeroAt ? ' zero' : ''}" style="left:${i / k * 100}%">${lab(v, i)}</span>`).join('')}</div>`;
      h += sr + foot + '</div>';
      el.innerHTML = h;
    }
    el._lg = { k, kind: g.kind, log: g.log, counts: g.counts.slice(), edges: g.edges.slice(), zeroAt: g.zeroAt };
  }

  // ---------- sparkline of light, 2012-2024 (the years before 2012 are not used: their harmonization is unreliable)
  function sparkline(el, i, o) {
    o = o || {};
    const S = D.series, v = S.v[i], ys = S.years;
    const w = el.clientWidth || 280, h = o.h || 90, m = { l: 4, r: 4, t: 8, b: 16 };
    const sx = d3.scaleLinear([ys[0], ys[ys.length - 1]], [m.l + 3, w - m.r - 3]);
    const sy = d3.scaleLinear([0, d3.max(v) || 1], [h - m.b, m.t]);
    const pts = ys.map((y, k) => [y, v[k]]).filter(d => d[1] != null);
    const line = d3.line().x(d => sx(d[0])).y(d => sy(d[1])), area = d3.area().x(d => sx(d[0])).y0(h - m.b).y1(d => sy(d[1]));
    const last = pts[pts.length - 1], first = pts[0];
    el.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="${esc(t('lbl.series'))}">
      <path d="${area(pts)}" class="n4s-spka"></path><path d="${line(pts)}" class="n4s-spk"></path>
      <circle cx="${sx(first[0])}" cy="${sy(first[1])}" r="3" class="n4s-spkpt"></circle><circle cx="${sx(last[0])}" cy="${sy(last[1])}" r="3" class="n4s-spkpt"></circle>
      ${[2012, 2018, 2024].map((y, k) => `<text x="${sx(y)}" y="${h - 3}" class="n4s-spkt" text-anchor="${k === 0 ? 'start' : k === 2 ? 'end' : 'middle'}">${y}</text>`).join('')}</svg>`;
  }

  // ---------- "View the numbers": a sortable table, built only while it is open
  function numbers(details, get) {
    const wrap = details.querySelector('.numswrap'), sum = details.querySelector('summary .cnt');
    let sortK = null, dir = 1, last = null;
    function render() {
      const d = get(); last = d;
      if (sum) sum.textContent = d ? `${d.rows.length} ${t('lbl.rows')}` : '';
      if (!details.open || !d) { if (!details.open) wrap.innerHTML = ''; return; }
      const rows = d.rows.slice();
      if (sortK != null) {
        const c = d.cols[sortK];
        rows.sort((a, b) => { const x = a[sortK], y = b[sortK]; if (c.num) { const u = x == null || !isFinite(x), v = y == null || !isFinite(y); if (u || v) return u - v; return (x - y) * dir; } return String(x).localeCompare(String(y), lang) * dir; });
      }
      const cell = (c, v, r) => c.html ? c.html(v, r) : esc(nb(String(c.fmt ? c.fmt(v, r) : v == null ? '–' : v)));
      wrap.innerHTML = `<table class="t nt"><caption class="n4s-sr">${esc(d.caption || '')}</caption><thead><tr>${d.cols.map((c, j) => `<th scope="col" class="${c.num ? 'num' : ''}" aria-sort="${sortK === j ? (dir > 0 ? 'ascending' : 'descending') : 'none'}"><button type="button" data-j="${j}" title="${esc(t('lbl.sortby'))} ${esc(c.label)}">${esc(nb(c.label))}<i aria-hidden="true"></i></button></th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${d.cols.map((c, j) => `<td class="${c.num ? 'num' : ''}">${cell(c, r[j], r)}</td>`).join('')}</tr>`).join('')}</tbody></table>${d.note ? `<p class="nt-note">${esc(d.note)}</p>` : ''}`;
    }
    wrap.addEventListener('click', e => {
      const b = e.target.closest('th button'); if (!b || !last) return;
      const j = +b.dataset.j; if (sortK === j) dir = -dir; else { sortK = j; dir = last.cols[j].num ? -1 : 1; }
      render(); const nb2 = wrap.querySelector(`th button[data-j="${j}"]`); if (nb2) nb2.focus();
    });
    const fit = () => { const st = details.closest('.stage'), f = st && st.querySelector('.fig'); if (f && details.open) { Object.assign(wrap.style, { top: f.offsetTop + 'px', left: f.offsetLeft + 'px', width: f.offsetWidth + 'px', right: 'auto', maxHeight: f.offsetHeight + 'px' }); } };
    details.addEventListener('toggle', () => { render(); fit(); });
    addEventListener('resize', fit);
    onLang(render); render();
    return { refresh: render };
  }

  // ---------- search: an input + a list of matches
  function search(input, list, onPick) {
    const norm = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    const names = D.muni.name.map((n, i) => ({ i, k: norm(n + ' ' + D.muni.dept[i]) }));
    function render() {
      const q = norm(input.value.trim());
      if (!q) { list.hidden = true; list.innerHTML = ''; return; }
      const hits = names.filter(o => o.k.includes(q)).slice(0, 8);
      list.innerHTML = hits.map(o => `<li><button type="button" data-i="${o.i}">${esc(D.muni.name[o.i])} <small>${esc(D.muni.dept[o.i])}</small></button></li>`).join('');
      list.hidden = !hits.length;
    }
    input.addEventListener('input', render);
    input.addEventListener('keydown', e => { if (e.key === 'Enter') { const b = list.querySelector('button'); if (b) b.click(); } if (e.key === 'Escape') { input.value = ''; render(); } });
    list.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; onPick(+b.dataset.i); input.value = ''; render(); });
  }

  // ---------- copy buttons
  // ---------- round 2: code tabs (Python | R | Stata), goal tiles, motion control
  let SN = null;
  function loadSnippets() { if (!SN) SN = fetch(asset('snippets.json')).then(r => r.json()); return SN; }
  const CODE_KEY = 'n4s-code';
  const ICON_COPY = '<svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true"><rect x="7" y="7" width="10" height="10" rx="2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M13 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>';
  const ICON_OK = '<svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true"><path d="M4 10.5l4 4 8-9" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  // a copy button: copies the raw text (never the line numbers); if the clipboard is refused, selects the code
  function copyButton(btn, text) {
    const show = ok => { btn.innerHTML = (ok ? ICON_OK : ICON_COPY) + `<span>${esc(t(ok ? 'lbl.copied' : 'lbl.copy'))}</span>`; btn.classList.toggle('ok', ok); };
    show(false);
    btn.onclick = async () => {
      try { await navigator.clipboard.writeText(text); show(true); clearTimeout(btn._t); btn._t = setTimeout(() => show(false), 1600); }
      catch (e) { const c = btn.closest('.n4s-code'), ct = btn.closest('.cite'), code = c ? c.querySelector('.n4s-pre code') : ct && ct.querySelector('.citet'); if (!code) return; const r = document.createRange(); r.selectNodeContents(code); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }
    };
  }
  const PLOT_ALT = {
    'data/py': ['Map of the 2024 Sustainable Development Index in viridis, drawn by this code', 'Mapa del Índice de Desarrollo Sostenible 2024 en viridis, dibujado por este código'],
    'data/r': ['Map of the 2024 Sustainable Development Index in viridis, drawn by this code', 'Mapa del Índice de Desarrollo Sostenible 2024 en viridis, dibujado por este código'],
    'data/stata': ['Scatter of the 2012 SDG index against light, with a fitted line, drawn by this code', 'Diagrama del índice ODS 2012 contra la luz, con una recta ajustada, dibujado por este código']
  };
  function outHtml(c, key, l) {
    if (!c.out && !c.img) return '';
    const alt = (PLOT_ALT[key + '/' + l] || ['Plot drawn by this code', 'Gráfico dibujado por este código'])[lang === 'es' ? 1 : 0];
    return `<div class="n4s-out"><p class="n4s-outh">${esc(t('lbl.output'))}</p>${c.out ? `<pre tabindex="0" aria-label="${esc(t('lbl.output'))}">${esc(c.out)}</pre>` : ''}${c.img ? `<figure><img src="${esc(asset(c.img))}" alt="${esc(alt)}" loading="lazy" decoding="async" width="${c.imgw || ''}" height="${c.imgh || ''}"><figcaption>${esc(t('lbl.plotcap'))}</figcaption></figure>` : ''}</div>`;
  }
  function codeTabs(el, key) {
    const langs = [['py', 'Python'], ['r', 'R'], ['stata', 'Stata']];
    let cur = 'py'; try { cur = localStorage.getItem(CODE_KEY) || 'py'; } catch (e) { }
    let data = null;
    const draw = () => {
      if (!data || !data[key]) { el.textContent = ''; return; }
      const c = data[key][cur];
      el.innerHTML = `<div class="n4s-code"><div class="n4s-codebar"><div class="n4s-codetabs" role="group" aria-label="${esc(t('lbl.lang'))}">${langs.map(([k, l]) => `<button type="button" data-l="${k}" aria-pressed="${k === cur}">${l}</button>`).join('')}</div><span class="n4s-codefile">${esc(c.file)}</span><button type="button" class="n4s-copy"></button></div>${N4SCode.html(c.code, cur)}${outHtml(c, key, cur)}<p class="n4s-codenote n4s-st-${c.status}">${esc(t('code.' + c.status))}</p></div>`;
      el.querySelectorAll('[data-l]').forEach(b => b.onclick = () => { try { localStorage.setItem(CODE_KEY, b.dataset.l); } catch (e) { } document.dispatchEvent(new CustomEvent('n4s-code', { detail: b.dataset.l })); });
      copyButton(el.querySelector('.n4s-copy'), c.code);
    };
    document.addEventListener('n4s-code', e => { cur = e.detail; draw(); });
    onLang(draw); loadSnippets().then(d => { data = d; draw(); });
  }
  // a single block without tabs (the citations' BibTeX)
  function codeBlock(el, code, lng, label) {
    el.innerHTML = `<div class="n4s-code"><div class="n4s-codebar"><span class="n4s-codefile" style="margin-left:0">${esc(label || lng)}</span><button type="button" class="n4s-copy" style="margin-left:auto"></button></div>${N4SCode.html(code, lng)}</div>`;
    copyButton(el.querySelector('.n4s-copy'), code);
  }
  // Goals are drawn with the official UN SDG icons (site/build/sdg_icons.py), whole, square and unaltered, as the UN
  // guidelines require; the overall index has no UN icon and keeps its own tile.
  function inkOn(h) {
    const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    return 1.05 / (.2126 * c[0] + .7152 * c[1] + .0722 * c[2] + .05) >= 4.5 ? '#ffffff' : '#111111';
  }
  // opt.size: 'sm' in a row of text, 'md' beside a heading; the default suits a button
  function goalTile(k, opt) {
    opt = opt || {}; const g = GOAL[k], name = k === 'total' ? goalName('total') : g[lang], sz = opt.size ? ' ' + opt.size : '';
    if (k !== 'total') return `<img class="n4s-goalicon${sz}" src="${asset(`sdg_${lang}_${k}.webp`)}" width="160" height="160" loading="lazy" decoding="async" alt="${esc((lang === 'es' ? 'ODS ' : 'SDG ') + g.n + (opt.alt === false ? '' : ': ' + name))}" title="${esc(name)}">`;
    return `<span class="n4s-goal${sz}${opt.name ? ' wide' : ''}" style="--gc:${g.color};--gi:${inkOn(g.color)}" title="${esc(name)}"><b>${esc(goalName('total', true))}</b>${opt.name ? `<small>${esc(name)}</small>` : ''}</span>`;
  }
  // One motion switch per page: off under prefers-reduced-motion, when paused, or when <html data-motion="off">
  const motion = (() => {
    const rm = matchMedia('(prefers-reduced-motion: reduce)'); let paused = false; const fns = [];
    try { paused = localStorage.getItem('n4s-motion') === 'off'; } catch (e) { }
    const on = () => !rm.matches && !paused && document.documentElement.dataset.motion !== 'off' && !document.hidden;
    const fire = () => fns.forEach(f => f(on()));
    try { rm.addEventListener('change', fire); } catch (e) { }
    document.addEventListener('visibilitychange', fire);
    new MutationObserver(fire).observe(document.documentElement, { attributes: true, attributeFilter: ['data-motion'] });
    return {
      get on() { return on(); }, get reduced() { return rm.matches; }, onChange(f) { fns.push(f); },
      button(btn) {
        const show = () => { btn.setAttribute('aria-pressed', String(paused)); const l = t(paused ? 'motion.play' : 'motion.pause'); if (btn.hasAttribute('data-icon')) { btn.setAttribute('aria-label', l); btn.title = l; btn.innerHTML = paused ? '<svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M6 4l10 6-10 6z" fill="currentColor"/></svg>' : '<svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M6 4h3v12H6zM11 4h3v12h-3z" fill="currentColor"/></svg>'; } else btn.textContent = l; btn.hidden = rm.matches; };
        btn.onclick = () => { paused = !paused; try { localStorage.setItem('n4s-motion', paused ? 'off' : 'on'); } catch (e) { } show(); fire(); };
        onLang(show); show();
      }
    };
  })();

  function wireCopy(root) {
    (root || document).querySelectorAll('[data-copy]').forEach(btn => {
      btn.addEventListener('click', async () => {
        const src = document.getElementById(btn.dataset.copy); if (!src) return;
        try { await navigator.clipboard.writeText(src.textContent); btn.textContent = t('lbl.copied'); setTimeout(() => btn.textContent = t('lbl.copy'), 1500); }
        catch (e) { const r = document.createRange(); r.selectNodeContents(src); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }
      });
    });
  }

  // ---------- planned notebooks (paths are the plan for the public repository; named after the paper's figure numbers)
  const REPO = 'quarcs-lab/ntl4sdg';
  const NOTEBOOKS = [
    { file: 'fig3_ols.ipynb', en: 'Figure 3: light alone (OLS)', es: 'Figura 3: solo luz (MCO)', kind: 'exhibit' },
    { file: 'fig4_compare.ipynb', en: 'Figure 4: four models out of sample', es: 'Figura 4: cuatro modelos fuera de muestra', kind: 'exhibit' },
    { file: 'fig5_6_mgwr_slope.ipynb', en: 'Figures 5–6: the varying slope (MGWR)', es: 'Figuras 5–6: la pendiente variable (MGWR)', kind: 'exhibit' },
    { file: 'fig7_8_goals.ipynb', en: 'Figures 7–8: the 15 SDG goal indices', es: 'Figuras 7–8: los 15 índices ODS de los objetivos', kind: 'exhibit' }
  ];
  function colabUrl(f) { return `https://colab.research.google.com/github/${REPO}/blob/main/notebooks/${f}`; }

  const SOURCES = [
    { name: 'GDO-Bolivia', url: 'https://quarcs-lab.github.io/gdo4bolivia/', en: 'GeoDevelopment Observatory of Bolivia: the indicators, boundaries and notebooks this project reads.', es: 'Observatorio de Geodesarrollo de Bolivia: los indicadores, límites y cuadernos que usa este proyecto.' },
    { name: 'NTL4Bolivia v2.2', url: 'https://quarcs-lab.github.io/ntl4bolivia/', en: 'The subnational nighttime lights atlas of Bolivia (2026), Zenodo DOI 10.5281/zenodo.24919719. Annual VIIRS-like series; this site uses 2012 to 2024.', es: 'El atlas subnacional de luces nocturnas de Bolivia (2026), DOI de Zenodo 10.5281/zenodo.24919719. Serie anual tipo VIIRS; este sitio usa de 2012 a 2024.' },
    { name: 'Atlas de los ODS en Bolivia 2026', url: 'https://atlasods.sdsnbolivia.org/', en: 'SDSN Bolivia: the Sustainable Development Index and its SDG goal indices for 343 municipalities.', es: 'SDSN Bolivia: el Índice de Desarrollo Sostenible y sus índices ODS por objetivo para 343 municipios.' },
    { name: 'Natural Earth', url: 'https://www.naturalearthdata.com/', en: 'Country outlines of the locator map (1:110m, public domain).', es: 'Contornos de países del mapa de ubicación (1:110m, dominio público).' }
  ];

  const SNIPPET = `import pandas as pd

BASE = "https://raw.githubusercontent.com/${REPO}/main/data/clean/"
m = pd.read_parquet(BASE + "municipalities.parquet")   # 343 rows, every variable of every model
local = pd.read_csv(BASE + "mgwr_local.csv")             # local slopes, one row per municipality and panel

# Light alone, levels in 2012: SDG index points per log unit of light
import statsmodels.formula.api as smf
fit = smf.ols("y_initial ~ x_initial", data=m).fit(cov_type="HC1")
print(fit.params["x_initial"])`;

  // ---------- sections ease into view as they first scroll in (not with motion off, and never what is already on screen)
  function reveal(root) {
    if (!('IntersectionObserver' in window) || !motion.on) return;
    const sel = 'section.sec h2, section.sec .chap, section.sec .sub, section.sec .card, section.sec .nbl > li, section.sec .srcl > div, .glance .gc, .goalstrip';
    const els = [...(root || document).querySelectorAll(sel)].filter(el => !el.closest('.n4s-rv') && el.getBoundingClientRect().top > innerHeight);
    if (!els.length) return;
    document.documentElement.classList.add('n4s-rvok');
    const done = el => { el.classList.remove('n4s-rv', 'in'); el.style.transitionDelay = ''; };
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (!e.isIntersecting) return; io.unobserve(e.target);
      const el = e.target; el.classList.add('in');
      el.addEventListener('transitionend', () => done(el), { once: true }); setTimeout(() => done(el), 1600);
    }), { rootMargin: '0px 0px -8% 0px' });
    els.forEach(el => {
      const sib = [...el.parentElement.children].filter(c => c.matches(sel)), k = Math.min(3, Math.max(0, sib.indexOf(el)));
      el.classList.add('n4s-rv'); if (k) el.style.transitionDelay = (k * 90) + 'ms'; io.observe(el);
    });
    motion.onChange(on => { if (!on) els.forEach(el => { el.classList.add('in'); done(el); }); });
  }
  // ---------- day and night: a button that fixes the theme (remembered); without it the device setting decides
  const SUN = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="12" cy="12" r="4.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';
  const MOON = '<svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true"><path d="M20 14.6A8.2 8.2 0 0 1 9.4 4a8.2 8.2 0 1 0 10.6 10.6z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="17.2" cy="5.6" r=".9" fill="currentColor"/><circle cx="20.2" cy="9" r=".6" fill="currentColor"/></svg>';
  function themeButton(btn) {
    const show = () => {
      const d = isDark(), es = lang === 'es';
      const l = d ? (es ? 'Cambiar al modo día' : 'Switch to day mode') : (es ? 'Cambiar al modo noche' : 'Switch to night mode');
      btn.setAttribute('aria-label', l); btn.title = l; btn.innerHTML = d ? SUN : MOON;
    };
    btn.onclick = () => { const next = isDark() ? 'light' : 'dark'; document.documentElement.dataset.theme = next; try { localStorage.setItem('n4s-theme', next); } catch (e) { } show(); };
    onTheme(show); onLang(show); show();
  }
  // ---------- the night footer: a ridge of the Andes with a few town lights along its foot
  function footerRidge(f) {
    if (f.querySelector('.ridge')) return;
    let seed = 11; const R = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const W = 1440, H = 96, pts = [];
    for (let x = 0; x <= W; x += 12) {
      const peaks = 0.55 * Math.sin(x / 97) + 0.3 * Math.sin(x / 41 + 1.3) + 0.15 * Math.sin(x / 17 + 0.4) + (R() - 0.5) * 0.18;
      const env = 0.35 + 0.65 * Math.exp(-(((x - 330) / 300) ** 2)) + 0.4 * Math.exp(-(((x - 1050) / 260) ** 2));
      pts.push([x, H - 18 - Math.max(0, (peaks + 0.9) * 26 * env)]);
    }
    const ridge = `M0 ${H} ` + pts.map(([x, y]) => `L${x} ${y.toFixed(1)}`).join(' ') + ` L${W} ${H} Z`;
    const back = `M0 ${H} ` + pts.map(([x, y]) => `L${x} ${(y + 14 + 10 * Math.sin(x / 63)).toFixed(1)}`).join(' ') + ` L${W} ${H} Z`;
    const lights = Array.from({ length: 46 }, () => { const x = R() * W, big = R() < 0.18; return `<circle cx="${x.toFixed(0)}" cy="${(H - 4 - R() * 9).toFixed(1)}" r="${big ? 1.9 : 1}" fill="${R() < 0.6 ? '#fde725' : '#f5a26c'}" opacity="${(0.55 + R() * 0.45).toFixed(2)}"/>`; }).join('');
    f.insertAdjacentHTML('afterbegin', `<svg class="ridge" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true"><defs><filter id="fglow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs><path d="${back}" fill="#16224a"/><path d="${ridge}" fill="#0c1430"/><g filter="url(#fglow)">${lights}</g></svg>`);
  }
  // ---------- a department at night: every department as a faint outline, this one lit by its own 2024 lights
  function deptShape(name, meta, o) {
    o = o || {}; const w = o.w || 520, h = Math.round(w * aspect()), Pj = projector(w, h, o.pad ?? 14, D.bounds);
    const f = D.geo.dept.features.find(x => x.properties.name === name); if (!f) return '';
    const u = 'ds' + (++uid), path = Pj.path, b = meta && meta.bounds;
    const img = b ? `<image href="${asset('night_2024.webp')}" preserveAspectRatio="none" x="${Pj.fx(b[0])}" y="${Pj.fy(b[3])}" width="${Pj.fx(b[2]) - Pj.fx(b[0])}" height="${Pj.fy(b[1]) - Pj.fy(b[3])}"/>` : '';
    const sw = (w / 520).toFixed(2);
    return `<svg class="n4s-dshape" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(o.label || name)}">
      <defs><clipPath id="${u}c"><path d="${path(f)}"/></clipPath>
        <filter id="${u}g" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="${(7 * sw).toFixed(1)}"/></filter>
        <filter id="${u}b" x="-5%" y="-5%" width="110%" height="110%" color-interpolation-filters="sRGB"><feGaussianBlur in="SourceGraphic" stdDeviation="${(1.6 * sw).toFixed(2)}" result="b"/><feComposite in="SourceGraphic" in2="b" operator="arithmetic" k2="1" k3="0.9"/></filter></defs>
      ${D.geo.dept.features.map(g => `<path d="${path(g)}" class="db-o" style="stroke-width:${sw}"/>`).join('')}
      ${o.dimImage === false ? '' : `<g opacity=".22" filter="url(#${u}b)">${img}</g>`}
      <path d="${path(f)}" class="db-glow" filter="url(#${u}g)"/>
      <path d="${path(f)}" class="db-fill"/>
      <g clip-path="url(#${u}c)" filter="url(#${u}b)">${img}</g>
      <path d="${path(f)}" class="db-edge" style="stroke-width:${(1.6 * Math.max(0.8, +sw)).toFixed(2)}"/>
    </svg>`;
  }
  function chrome() {
    document.querySelectorAll('[data-theme-btn]').forEach(themeButton);
    document.querySelectorAll('footer.nightfoot').forEach(footerRidge);
    reveal();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', chrome); else setTimeout(chrome, 0);

  // The service worker (site/src/sw.js, at the site's root; <html data-sw> is its address from this page): pages
  // still come from the network, the site's files from the device once a visit has used them. It starts a few
  // seconds after the page has loaded, never competing with it, and is handed the files this visit already loaded.
  function worker() {
    const sw = document.documentElement.dataset.sw;
    if (!sw || !('serviceWorker' in navigator) || !window.isSecureContext) return;
    navigator.serviceWorker.register(sw).then(() => navigator.serviceWorker.ready).then(reg => {
      const keep = performance.getEntriesByType('resource').map(e => e.name).filter(u => u.indexOf(location.origin) === 0 && u.indexOf('?v=') > 0);
      if (reg.active) reg.active.postMessage({ keep });
    }).catch(() => { /* the site works without it */ });
  }
  const later = () => setTimeout(worker, 3000);
  if (document.readyState === 'complete') later(); else addEventListener('load', later, { once: true });

  return {
    IND, GOAL, PANELS, MODELS, addDict, t, goalName, applyI18n, setLang, onLang, initLang, asset, get lang() { return lang; },
    fmt, nb, est, estNum, estFmt, load, get D() { return D; }, yOf, xOf, localOf, goalFit, olsFit, mgwrFit, placeFit, models, rankOf,
    ols, gwr, cssVar, onTheme, isDark, layer, fmtVal, VIR, loadSA, CAPITALS, codeTabs, loadSnippets, goalTile, motion, NTL_RAMP, DIV, DIV_DARK, SEQ, SEQ_DARK, projector, aspect, whenNear, lazy, jump, mapView, scatterView, legend, sparkline,
    search, wireCopy, copyButton, codeBlock, numbers, tweenText, NOTEBOOKS, colabUrl, REPO, SOURCES, SNIPPET, esc, reveal, deptShape, themeButton
  };
})();
