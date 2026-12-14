/* NTL4SDG: the story's observing circle (design "Observatory", chosen 2026-12-14 from site/mockups).
   All nine figures of the story are drawn into one SVG (viewBox 1000 x 1000) inside a night disc framed by the slowly
   turning star-chart dial. The circle never moves or resizes; the disc is night in either page theme.
   Between figures the 343 municipalities travel as dots: from the map into the scatter and back, between the scatter's
   periods, and into the centre of the lens before a chart (and out of it after). With motion off, each step cuts.
     const c = N4Circle.create(hostElement);   // after N4S.load()
     c.show('night:2012' | 'night:2024' | 'map:index' | 'map:slope' | 'sc:initial' | 'sc:final' | 'sc:change' | 'bars' | 'goals')
     c.redraw()                                 // after a language change
   The host gets the class "plate" (the dial's styles live in story.html). */
window.N4Circle = (() => {
  const W = 1000, C = 500, R = 494, EASE = d3.easeCubicInOut;
  let PX0 = 205, PX1 = 815, PY0 = 185, PY1 = 775; // the scatter's plot box, inside the disc's inscribed square (fitPlot shrinks it on small discs)
  const MC = { light: '#fde725', place: '#9aa3b8', mixed: '#2bb3a6', mgwr: '#7b93e6' };
  const ML = { light: ['Light', 'Luz'], place: ['Place', 'Lugar'], mixed: ['Place + light', 'Lugar + luz'], mgwr: ['Varying slope', 'Pendiente variable'] };
  const TAG = {
    'night:2012': ['LIGHTS 2012', 'LUCES 2012'], 'night:2024': ['LIGHTS 2024', 'LUCES 2024'],
    'map:index': ['SDG INDEX 2012', 'ÍNDICE ODS 2012'], 'map:slope': ['LOCAL SLOPE 2012', 'PENDIENTE 2012'],
    'sc:initial': ['LIGHT × SDG INDEX 2012', 'LUZ × ÍNDICE ODS 2012'], 'sc:final': ['LIGHT × SDG INDEX 2024', 'LUZ × ÍNDICE ODS 2024'], 'sc:change': ['CHANGE 2012–24', 'CAMBIO 2012–24'],
    bars: ['OUT-OF-SAMPLE R²', 'R² FUERA DE MUESTRA'], goals: ['BY GOAL, 2012', 'POR OBJETIVO, 2012']
  };
  const es = () => N4S.lang === 'es', F = (v, d) => N4S.fmt(v, d), esc = s => N4S.esc(s);
  const kind = fm => fm.split(':')[0], isChart = fm => fm === 'bars' || fm === 'goals';
  const chord = (y, r) => Math.sqrt(Math.max(0, r * r - (y - C) * (y - C)));
  function gcol(k) { // goal colours, lifted where they would sink into the night
    if (k === 'total') return '#6cc6bb';
    const c = d3.hcl(N4S.GOAL[k].color); if (c.l < 52) c.l = 52; return c.formatHex();
  }
  function ringSVG() {
    const pt = (r, a) => [200 + r * Math.sin(a * Math.PI / 180), 200 - r * Math.cos(a * Math.PI / 180)].map(q => q.toFixed(2));
    const t = d3.range(0, 360, 5).map(a => { const [x1, y1] = pt(196, a), [x2, y2] = pt(a % 30 ? 189 : 181, a); return `<line${a % 30 ? '' : ' class="maj"'} x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`; }).join('');
    return `<svg class="ring" viewBox="0 0 400 400" aria-hidden="true"><defs><radialGradient id="bz-c" cx="50%" cy="50%" r="50%"><stop offset=".86" stop-color="#080d20"/><stop offset=".93" stop-color="#17224a"/><stop offset="1" stop-color="#0e1633"/></radialGradient></defs><circle cx="200" cy="200" r="199.5" fill="url(#bz-c)"/><circle class="edge" cx="200" cy="200" r="176"/><circle class="edge" cx="200" cy="200" r="199.5"/></svg><div class="spinbox"><svg class="ring spin" viewBox="0 0 400 400" aria-hidden="true">${t}</svg></div>`;
  }

  function create(host) {
    const D = N4S.D;
    let meta = null, svg, root, P, px = 2, discW = 0, tagY = 116, tagFs = 11.5, shown = null, timers = [], tipEl = null, ro = null;
    const G = {};
    let CEN = [], CLU = [], SC = {}, COL = {};
    let MP = [], DP = [], TW = new Map(); // outlines (municipalities, departments) and label widths: computed once per build, used by every form
    const f = n => n * px; // css pixels to view units
    const later = (fn, ms) => timers.push(setTimeout(fn, ms));
    host.classList.add('plate');
    host.innerHTML = ringSVG() + '<div class="disc cdisc"></div>';
    const disc = host.querySelector('.disc');
    tipEl = document.createElement('div'); tipEl.className = 'n4s-tip'; tipEl.hidden = true; host.appendChild(tipEl);

    // on a small disc the axis titles are long next to the circle: the plot box makes room so they stay inside the curve
    function textW(s, fs, cls) { // a label's width in view units, measured in the disc's own SVG
      const el = svg.append('text').attr('class', cls || null).attr('font-size', f(fs)).attr('opacity', 0).text(s), w = el.node().getComputedTextLength(); el.remove(); return w;
    }
    function fitPlot() {
      const Rr = 476, half = q => Math.sqrt(Math.max(0, Rr * Rr - q * q));
      const xl = Math.max(textW(N4S.t('lbl.x'), 11), textW(N4S.t('lbl.dx'), 11)) / 2, yl = Math.max(textW(N4S.t('lbl.y'), 11), textW(N4S.t('lbl.dy'), 11)) / 2;
      // the label at the top (LIGHTS 2012 …) sits where the circle is wide enough for it
      const tw = d3.max(Object.values(TAG), l => textW(l[es() ? 1 : 0], 11.5, 'ctag')) / 2;
      // it may come down at most to y 160; past that the label's font shrinks so it never sits on the map
      tagFs = 11.5; tagY = Math.max(116, C - half(tw) + f(11.5));
      if (tagY > 160) { tagY = 160; tagFs = 11.5 * Math.min(1, (half(160 - f(11.5) - C) - f(4)) / tw); }
      PY1 = Math.min(775, C + half(xl) - f(36)); PX0 = Math.max(205, C - half(yl) + f(44)); PX1 = 815; PY0 = Math.max(185, tagY + f(14));
    }
    function scatterOf(p) {
      const x = N4S.xOf(p), y = N4S.yOf('total', p), pad = (e, q) => [e[0] - (e[1] - e[0]) * q, e[1] + (e[1] - e[0]) * q];
      const X = d3.scaleLinear(p === 'change' ? pad(d3.extent(x), 0.04) : [-7, 3.5], [PX0, PX1]).nice();
      const Y = d3.scaleLinear(p === 'change' ? pad(d3.extent(y), 0.04) : [35, 80], [PY1, PY0]).nice();
      const L = N4S.layer('index', 'total', p);
      const pts = x.map((v, i) => [X(v), Y(y[i])]);
      return { X, Y, L, pts, col: L.values.map(v => v == null ? '#556' : L.color(v)), fit: N4S.olsFit(p), qt: d3.quadtree(pts.map((q, i) => [q[0], q[1], i])) };
    }
    function capitals() {
      const at = new Map(((D.cities && D.cities.cities) || []).map(c => [c.i, [c.lon, c.lat]]));
      return N4S.CAPITALS.map(([n, d, l]) => { const i = D.muni.name.findIndex((m, k) => m === n && D.muni.dept[k] === d); return { i, l, ll: at.get(i) }; }).filter(c => c.i >= 0);
    }

    function build() {
      if (!meta) return;
      disc.innerHTML = ''; discW = disc.clientWidth; if (!discW) return; px = W / discW;
      for (const k in G) delete G[k];
      svg = d3.select(disc).append('svg').attr('class', 'view').attr('viewBox', `0 0 ${W} ${W}`).attr('role', 'img');
      const defs = svg.append('defs');
      G.clip = defs.append('clipPath').attr('id', 'cclip').append('circle').attr('cx', C).attr('cy', C).attr('r', R);
      defs.append('clipPath').attr('id', 'cpclip').append('rect').attr('x', PX0).attr('y', PY0).attr('width', PX1 - PX0).attr('height', PY1 - PY0);
      const nf = defs.append('filter').attr('id', 'cnf').attr('x', '-5%').attr('y', '-5%').attr('width', '110%').attr('height', '110%').attr('color-interpolation-filters', 'sRGB');
      nf.append('feGaussianBlur').attr('in', 'SourceGraphic').attr('stdDeviation', 2.2).attr('result', 'bloom');
      nf.append('feComposite').attr('in', 'SourceGraphic').attr('in2', 'bloom').attr('operator', 'arithmetic').attr('k1', 0).attr('k2', 1).attr('k3', 0.8).attr('k4', 0);
      const bg = defs.append('radialGradient').attr('id', 'cbg').attr('cx', '50%').attr('cy', '44%').attr('r', '62%');
      bg.append('stop').attr('offset', 0).attr('stop-color', '#121d42'); bg.append('stop').attr('offset', 0.8).attr('stop-color', '#050813');
      const vg = defs.append('radialGradient').attr('id', 'cvig').attr('cx', '50%').attr('cy', '50%').attr('r', '50%');
      vg.append('stop').attr('offset', 0.8).attr('stop-color', '#02040c').attr('stop-opacity', 0); vg.append('stop').attr('offset', 1).attr('stop-color', '#02040c').attr('stop-opacity', 0.85);
      root = svg.append('g').attr('clip-path', 'url(#cclip)');
      root.append('circle').attr('cx', C).attr('cy', C).attr('r', R + 8).attr('fill', 'url(#cbg)');
      G.stage = root.append('g');
      // the maps and the night images share one projection: they line up exactly
      P = N4S.projector(W, 960, 122, D.bounds);
      const feats = D.geo.muni.features;
      MP = feats.map(ft => P.path(ft)); DP = D.geo.dept.features.map(ft => P.path(ft)); TW = new Map();
      CEN = feats.map(ft => { const c = P.path.centroid(ft); return isFinite(c[0]) ? c : [C, C]; });
      const s = 74 / Math.sqrt(feats.length);
      CLU = feats.map((_, i) => { const r = s * Math.sqrt(i + 0.5), a = i * 2.39996; return [C + r * Math.cos(a), C + r * Math.sin(a)]; });
      fitPlot(); svg.select('#cpclip rect').attr('x', PX0).attr('y', PY0).attr('width', PX1 - PX0).attr('height', PY1 - PY0);
      SC = { initial: scatterOf('initial'), final: scatterOf('final'), change: scatterOf('change') };
      const LI = N4S.layer('index', 'total', 'initial'), LS = N4S.layer('slope', 'total', 'initial');
      COL = { mapI: LI.values.map(v => v == null ? '#556' : LI.color(v)), mapS: LS.values.map(v => v == null ? '#556' : LS.color(v)), night: feats.map(() => '#f5b547') };
      const form = () => G.stage.append('g').attr('class', 'cform').attr('opacity', 0).style('pointer-events', 'none');
      G.n12 = form(); G.n24 = form(); G.mapI = form(); G.mapS = form();
      G.ax = { initial: form(), final: form(), change: form() };
      G.bars = form(); G.goals = form();
      G.dots = G.stage.append('g').attr('opacity', 1).style('pointer-events', 'none');
      G.hov = root.append('path').attr('fill', 'none').attr('stroke', '#fff').attr('stroke-width', 2).attr('vector-effect', 'non-scaling-stroke').style('pointer-events', 'none');
      root.append('circle').attr('cx', C).attr('cy', C).attr('r', R + 8).attr('fill', 'url(#cvig)').style('pointer-events', 'none');
      G.tag = root.append('text').attr('class', 'ctag').attr('x', C).attr('y', tagY).attr('text-anchor', 'middle').attr('font-size', f(tagFs));
      night(G.n12, '2012'); night(G.n24, '2024');
      map(G.mapI, LI, COL.mapI); map(G.mapS, LS, COL.mapS);
      ['initial', 'final', 'change'].forEach(p => axes(G.ax[p], p));
      bars(G.bars); goals(G.goals);
      Object.keys(TAG).forEach(fm => grp(fm).attr('data-form', fm));
      G.dsel = G.dots.selectAll('circle').data(feats.map((_, i) => i)).join('circle').attr('stroke', 'rgba(5,8,19,.55)').attr('stroke-width', 0.6).attr('vector-effect', 'non-scaling-stroke');
      wireTips();
    }
    function depts(g, col, op) {
      g.append('g').selectAll('path').data(D.geo.dept.features).join('path').attr('d', (_, i) => DP[i]).attr('fill', 'none')
        .attr('stroke', col).attr('stroke-opacity', op).attr('stroke-width', 0.9).attr('vector-effect', 'non-scaling-stroke').style('pointer-events', 'none');
    }
    function labels(g) { // the nine department capitals: at their light peak when known, else at the centroid
      const lg = g.append('g').attr('class', 'clabs').style('pointer-events', 'none'), boxes = [], fs = f(10.5);
      capitals().forEach(d => {
        const [x, y] = d.ll ? [P.fx(d.ll[0]), P.fy(d.ll[1])] : CEN[d.i];
        const c = lg.append('g').attr('transform', `translate(${x},${y})`);
        c.append('circle').attr('r', f(2.4));
        const t = c.append('text').attr('font-size', fs).text(d.l);
        boxes.push({ x: x - f(3.5), y: y - f(3.5), w: f(7), h: f(7) });
        const R_ = ['start', f(6), f(4)], L_ = ['end', -f(6), f(4)], ab = a => [a, a === 'end' ? -f(5) : f(5), -f(7)], be = a => [a, a === 'end' ? -f(5) : f(5), f(14)];
        const spots = x > 640 ? [L_, R_, ab('end'), be('end'), ab('start'), be('start')] : [R_, L_, ab('start'), be('start'), ab('end'), be('end')];
        if (!TW.has(d.l)) TW.set(d.l, textW(d.l, 10.5));
        const est = TW.get(d.l) + f(2), inDisc = b => [[b.x, b.y], [b.x + b.w, b.y], [b.x, b.y + b.h], [b.x + b.w, b.y + b.h]].every(([u, v]) => Math.hypot(u - C, v - C) < 480);
        const hit = b => !inDisc(b) || boxes.some(q => b.x < q.x + q.w && q.x < b.x + b.w && b.y < q.y + q.h && q.y < b.y + b.h);
        let pick = spots.find(sp => inDisc({ x: sp[0] === 'end' ? x + sp[1] - est : x + sp[1], y: y + sp[2] - fs, w: est, h: fs * 1.2 })) || spots[0];
        for (const sp of spots) { const bx = { x: sp[0] === 'end' ? x + sp[1] - est : x + sp[1], y: y + sp[2] - fs, w: est, h: fs * 1.2 }; if (!hit(bx)) { pick = sp; boxes.push(bx); break; } }
        t.attr('text-anchor', pick[0]).attr('x', pick[1]).attr('y', pick[2]);
      });
    }
    function hits(g, tip) { // invisible municipality shapes that answer the pointer
      g.append('g').selectAll('path').data(D.geo.muni.features).join('path').attr('d', (_, i) => MP[i]).attr('fill', 'transparent').attr('stroke', 'none')
        .each(function (_, i) { this.__tip = () => tip(i); this.__hov = i; });
    }
    function night(g, y) {
      const b = meta.bounds;
      g.append('image').attr('href', N4S.asset('night_' + y + '.webp')).attr('preserveAspectRatio', 'none').style('pointer-events', 'none')
        .attr('x', P.fx(b[0])).attr('y', P.fy(b[3])).attr('width', P.fx(b[2]) - P.fx(b[0])).attr('height', P.fy(b[1]) - P.fy(b[3])).attr('filter', 'url(#cnf)');
      depts(g, '#9aa6c8', 0.45);
      hits(g, i => `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small><span class="n4s-tipv">${F(D.muni.ntl[y][i], 3)}&nbsp;<small>${esc(N4S.t('lbl.radiance'))}</small></span>`);
      labels(g);
    }
    function map(g, L, col) {
      g.append('g').selectAll('path').data(D.geo.muni.features).join('path').attr('d', (_, i) => MP[i]).attr('fill', (_, i) => col[i])
        .attr('stroke', 'rgba(5,8,19,.5)').attr('stroke-width', 0.4).attr('vector-effect', 'non-scaling-stroke')
        .each(function (_, i) { this.__hov = i; this.__tip = () => { const v = L.values[i]; return `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small>` + (v == null || !isFinite(v) ? '' : `<span class="n4s-tipv"><i style="background:${L.color(v)}"></i>${esc(N4S.fmtVal(L, v))}</span>`); }; });
      depts(g, '#e3e8f3', 0.55);
      labels(g);
      // five swatches with the two ends of the scale, under Bolivia
      // the end values sit under the outer swatches, so the scale stays as narrow as the circle is at that height
      const k = L.legend.k, h = f(7), d = L.legend.dec, ty = 852 + h + f(13), half = Math.sqrt(476 * 476 - (ty - C) ** 2);
      const w = Math.min(64, f(26), (2 * half - 2 * f(4)) / k), x0 = C - k * w / 2, y0 = 852, lg = g.append('g').style('pointer-events', 'none');
      lg.selectAll('rect').data(L.legend.cols).join('rect').attr('x', (_, i) => x0 + i * w).attr('y', y0).attr('width', w - f(1)).attr('height', h).attr('fill', c => c);
      lg.append('text').attr('class', 'cdim').attr('x', x0 + w / 2).attr('y', y0 + h + f(13)).attr('text-anchor', 'middle').attr('font-size', f(10.5)).text(F(L.legend.edges[0], d));
      lg.append('text').attr('class', 'cdim').attr('x', x0 + (k - 0.5) * w).attr('y', y0 + h + f(13)).attr('text-anchor', 'middle').attr('font-size', f(10.5)).text(F(L.legend.edges[k], d));
    }
    function axes(g, p) {
      const { X, Y, fit } = SC[p], fs = f(10.5), nse = { 'vector-effect': 'non-scaling-stroke' };
      const gr = g.append('g').attr('stroke', 'rgba(223,230,255,.09)');
      X.ticks(5).forEach(t => gr.append('line').attr('x1', X(t)).attr('x2', X(t)).attr('y1', PY0).attr('y2', PY1).attr('vector-effect', nse['vector-effect']));
      Y.ticks(5).forEach(t => gr.append('line').attr('y1', Y(t)).attr('y2', Y(t)).attr('x1', PX0).attr('x2', PX1).attr('vector-effect', nse['vector-effect']));
      g.append('path').attr('d', `M${PX0} ${PY0}V${PY1}H${PX1}`).attr('fill', 'none').attr('stroke', 'rgba(223,230,255,.32)').attr('vector-effect', 'non-scaling-stroke');
      X.ticks(5).forEach(t => g.append('text').attr('class', 'cdim').attr('x', X(t)).attr('y', PY1 + f(14)).attr('text-anchor', 'middle').attr('font-size', fs).text(F(t, t % 1 ? 1 : 0)));
      Y.ticks(5).forEach(t => g.append('text').attr('class', 'cdim').attr('x', PX0 - f(6)).attr('y', Y(t)).attr('dy', '.32em').attr('text-anchor', 'end').attr('font-size', fs).text(F(t, 0)));
      g.append('text').attr('class', 'clab').attr('x', C).attr('y', PY1 + f(31)).attr('text-anchor', 'middle').attr('font-size', f(11)).text(N4S.t(p === 'change' ? 'lbl.dx' : 'lbl.x'));
      g.append('text').attr('class', 'clab').attr('transform', `translate(${PX0 - f(30)},${C}) rotate(-90)`).attr('text-anchor', 'middle').attr('font-size', f(11)).text(N4S.t(p === 'change' ? 'lbl.dy' : 'lbl.y'));
      const d0 = X.domain();
      g.append('line').attr('clip-path', 'url(#cpclip)').attr('x1', X(d0[0])).attr('x2', X(d0[1])).attr('y1', Y(fit.a + fit.b * d0[0])).attr('y2', Y(fit.a + fit.b * d0[1]))
        .attr('stroke', '#f5b547').attr('stroke-width', 2.2).attr('vector-effect', 'non-scaling-stroke');
      g.append('text').attr('class', 'cnum').attr('x', PX1 - f(4)).attr('y', PY0 + f(14)).attr('text-anchor', 'end').attr('font-size', f(12)).text('R² ' + N4S.estFmt(p === 'initial' ? 'rsqOlsInitial' : p === 'final' ? 'rsqOlsFinal' : 'rsqOlsChange'));
      // the pointer reads the nearest dot
      g.append('rect').attr('x', PX0).attr('y', PY0).attr('width', PX1 - PX0).attr('height', PY1 - PY0).attr('fill', 'transparent').node().__scatter = p;
    }
    function bars(g) {
      let fpx = discW < 380 ? 10.5 : 12, lmax = d3.max(Object.values(ML), l => textW(l[es() ? 1 : 0], fpx));
      if (lmax > 430) { fpx *= 430 / lmax; lmax = 430; } // very small discs: the labels shrink rather than leave the circle
      const fs = f(fpx);
      const top = Math.max(215, tagY + f(4)), u = (805 - top) / 10.6, lx = Math.max(405, Math.min(560, 125 + lmax)), tx0 = lx + f(8), tx1 = 790, items = [];
      let y = top;
      ['initial', 'change'].forEach(p => {
        g.append('text').attr('class', 'cttl').attr('x', C).attr('text-anchor', 'middle').attr('y', y + u * 0.75).attr('font-size', f(11)).text(N4S.t('panel.' + p + '.long').toUpperCase());
        y += u * 1.3;
        N4S.models(p).forEach(m => {
          const cy = y + u / 2, v = Math.max(0, m.loo), tip = () => `<b>${esc(N4S.t('model.' + m.key))}</b><br><small>${esc(N4S.t('panel.' + p + '.long'))}</small><span class="n4s-tipv">${esc(N4S.t('lbl.loo'))} ${F(m.loo, 2)}</span>`;
          g.append('text').attr('class', 'clab').attr('x', lx).attr('y', cy).attr('dy', '.32em').attr('text-anchor', 'end').attr('font-size', fs).text(ML[m.key][es() ? 1 : 0]);
          g.append('rect').attr('x', tx0).attr('y', cy - u / 2).attr('width', tx1 - tx0).attr('height', u).attr('fill', 'transparent').node().__tip = tip;
          g.append('rect').attr('x', tx0).attr('y', cy - f(4.5)).attr('width', tx1 - tx0).attr('height', f(9)).attr('rx', f(2)).attr('fill', 'rgba(223,230,255,.07)').style('pointer-events', 'none');
          const b = g.append('rect').attr('x', tx0).attr('y', cy - f(4.5)).attr('height', f(9)).attr('rx', f(2)).attr('fill', MC[m.key]).style('pointer-events', 'none');
          const t = g.append('text').attr('class', 'cnum').attr('y', cy).attr('dy', '.32em').attr('font-size', fs).text(F(m.loo, 2));
          items.push({ b, t, w: (tx1 - tx0) * v, x: tx0 });
          y += u;
        });
        y += u * 0.3;
      });
      g.node().__enter = (anim, delay) => items.forEach((it, j) => {
        (anim ? it.b.attr('width', 0).transition('go').delay(delay + j * 45).duration(600).ease(EASE) : it.b).attr('width', it.w);
        (anim ? it.t.attr('x', it.x + f(6)).attr('opacity', 0).transition('go').delay(delay + j * 45).duration(600).ease(EASE) : it.t).attr('x', it.x + it.w + f(6)).attr('opacity', 1);
      });
    }
    function badge(g, k, x, y, r) {
      const b = g.append('g').attr('transform', `translate(${x},${y})`).style('pointer-events', 'none');
      if (k === 'total') b.append('rect').attr('x', -r * 1.5).attr('y', -r).attr('width', r * 3).attr('height', r * 2).attr('rx', r * 0.5).attr('fill', gcol(k));
      else b.append('circle').attr('r', r).attr('fill', gcol(k));
      b.append('text').attr('text-anchor', 'middle').attr('dy', '.35em').attr('font-size', r * (k === 'total' ? 0.95 : 1.05)).attr('font-weight', 700).attr('fill', '#0a1029')
        .text(k === 'total' ? (es() ? 'IDS' : 'SDI') : String(N4S.GOAL[k].n));
    }
    function goals(g) {
      const rows = N4S.IND.map(k => ({ k, q: N4S.goalFit(k, 'initial') })).sort((a, b) => b.q.b_ols_std - a.q.b_ols_std);
      const n = rows.length, y0 = Math.max(170, tagY + f(14)), y1 = 830, rh = (y1 - y0) / n, items = [];
      const lo = Math.min(0, d3.min(rows, r => r.q.ci_lo_ols_std)), hi = d3.max(rows, r => r.q.ci_hi_ols_std);
      const X = d3.scaleLinear([lo, hi], [262, 730]), fs = f(discW < 380 ? 10 : 11);
      g.append('line').attr('x1', X(0)).attr('x2', X(0)).attr('y1', y0 - f(4)).attr('y2', y1).attr('stroke', 'rgba(223,230,255,.35)').attr('stroke-dasharray', '3 3').attr('vector-effect', 'non-scaling-stroke');
      g.append('text').attr('class', 'cdim').attr('x', X(0)).attr('y', y1 + f(13)).attr('text-anchor', 'middle').attr('font-size', fs).text('0');
      const hl = new Set(['01', '11', '07', '16', '10']);
      rows.forEach(({ k, q }, j) => {
        const cy = y0 + rh * (j + 0.5), c = gcol(k), r = Math.min(rh * 0.42, f(9));
        g.append('rect').attr('x', 200).attr('y', cy - rh / 2).attr('width', 620).attr('height', rh).attr('fill', 'transparent').node().__tip =
          () => `<b>${esc(N4S.goalName(k))}</b><span class="n4s-tipv">${esc(es() ? 'Pendiente (DE)' : 'Slope (SD)')} ${F(q.b_ols_std, 2)} <small>[${F(q.ci_lo_ols_std, 2)}, ${F(q.ci_hi_ols_std, 2)}]</small></span>`;
        badge(g, k, 218, cy, r);
        const ci = g.append('rect').attr('y', cy - f(2.5)).attr('height', f(5)).attr('rx', f(2.5)).attr('fill', c).attr('opacity', 0.55).style('pointer-events', 'none');
        const pt = g.append('circle').attr('cy', cy).attr('r', f(4.2)).attr('fill', c).attr('stroke', '#050813').attr('stroke-width', 1.2).attr('vector-effect', 'non-scaling-stroke').style('pointer-events', 'none');
        const t = g.append('text').attr('class', 'cnum').attr('x', 812).attr('y', cy).attr('dy', '.32em').attr('text-anchor', 'end').attr('font-size', fs).attr('font-weight', hl.has(k) ? 700 : 500).text(F(q.b_ols_std, 2));
        items.push({ ci, pt, t, x0: X(q.ci_lo_ols_std), x1: X(q.ci_hi_ols_std), xb: X(q.b_ols_std), z: X(0) });
      });
      g.node().__enter = (anim, delay) => items.forEach((it, j) => {
        const tr = s => anim ? s.transition('go').delay(delay + j * 28).duration(600).ease(EASE) : s;
        if (anim) { it.ci.attr('x', it.z).attr('width', 0); it.pt.attr('cx', it.z); it.t.attr('opacity', 0); }
        tr(it.ci).attr('x', it.x0).attr('width', it.x1 - it.x0); tr(it.pt).attr('cx', it.xb); tr(it.t).attr('opacity', 1);
      });
    }

    // ---------- the pointer: a tooltip for whatever is under it, an outline on a municipality
    function wireTips() {
      const node = svg.node(), toView = e => { const m = node.getScreenCTM().inverse(), q = new DOMPoint(e.clientX, e.clientY).matrixTransform(m); return [q.x, q.y]; };
      const hide = () => { tipEl.hidden = true; G.hov.attr('d', null); };
      svg.on('pointermove', e => {
        let html = null, hov = null; const t = e.target;
        if (t.__scatter) {
          const [x, y] = toView(e), S = SC[t.__scatter], hit = S.qt.find(x, y, f(14));
          if (hit) { const i = hit[2], v = S.L.values[i]; hov = null; html = `<b>${esc(D.muni.name[i])}</b><br><small>${esc(D.muni.dept[i])}</small><span class="n4s-tipv">${F(N4S.xOf(t.__scatter)[i], 2)} · ${F(N4S.yOf('total', t.__scatter)[i], 1)}${v == null ? '' : ` <i style="background:${S.L.color(v)}"></i>`}</span>`; }
        } else if (t.__tip) { html = t.__tip(); hov = t.__hov ?? null; }
        if (!html) { hide(); return; }
        G.hov.attr('d', hov == null ? null : P.path(D.geo.muni.features[hov]));
        tipEl.innerHTML = html; tipEl.hidden = false;
        const r = host.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
        tipEl.style.left = Math.max(4, Math.min(x + 14, r.width - tipEl.offsetWidth - 4)) + 'px'; tipEl.style.top = Math.min(y + 14, r.height - tipEl.offsetHeight - 4) + 'px';
      });
      svg.on('pointerleave', hide);
    }

    // ---------- states and moves
    function grp(fm) {
      const [k, a] = fm.split(':');
      if (k === 'night') return a === '2012' ? G.n12 : G.n24;
      if (k === 'map') return a === 'index' ? G.mapI : G.mapS;
      if (k === 'sc') return G.ax[a];
      return k === 'bars' ? G.bars : G.goals;
    }
    const forms = () => [G.n12, G.n24, G.mapI, G.mapS, G.ax.initial, G.ax.final, G.ax.change, G.bars, G.goals];
    function dstate(fm) {
      const [k, a] = fm.split(':'), r0 = f(2.2);
      if (k === 'sc') return { pos: SC[a].pts, col: SC[a].col, op: 0.92, r: f(3.4) };
      if (k === 'map') return { pos: CEN, col: a === 'index' ? COL.mapI : COL.mapS, op: 0, r: r0 };
      if (k === 'night') return { pos: CEN, col: COL.night, op: 0, r: r0 };
      return { pos: CLU, col: COL.mapI, op: 0, r: r0 };
    }
    const dots = st => G.dsel.attr('cx', i => st.pos[i][0]).attr('cy', i => st.pos[i][1]).attr('r', st.r).attr('fill', i => st.col[i]).attr('opacity', st.op);
    const order = st => { const o = st.pos.map((p, i) => [p[0], i]).sort((x, y) => x[0] - y[0]), d = []; o.forEach(([, i], k) => { d[i] = k / (o.length - 1); }); return d; };
    function stopAll() { timers.forEach(clearTimeout); timers = []; if (svg) svg.selectAll('*').interrupt('go'); }
    function enter(fm, anim, delay) { const n = isChart(fm) && grp(fm).node(); if (n && n.__enter) n.__enter(anim, delay || 0); }
    function setTag(fm, anim) {
      const txt = TAG[fm][es() ? 1 : 0];
      if (!anim) { G.tag.text(txt).attr('opacity', 1); return; }
      G.tag.transition('go').duration(200).attr('opacity', 0).on('end', () => G.tag.text(txt)).transition().duration(300).attr('opacity', 1);
    }
    function live(fm) { forms().forEach(g => g.style('pointer-events', 'none')); grp(fm).style('pointer-events', null); }
    function cut(fm) {
      stopAll(); tipEl.hidden = true; G.hov.attr('d', null);
      forms().forEach(g => g.attr('opacity', 0));
      grp(fm).attr('opacity', 1); dots(dstate(fm)); enter(fm, false); setTag(fm, false); live(fm);
    }
    function xfade(a, b, d) {
      grp(b).attr('opacity', 0).raise().transition('go').duration(d).ease(EASE).attr('opacity', 1);
      grp(a).transition('go').delay(d * 0.5).duration(d * 0.5).attr('opacity', 0);
      G.dots.raise();
    }
    function morphTo(a, b) { // map (or night) to scatter: a dot rises on each municipality and flies to its place in the cloud
      const st1 = dstate(b), dl = order(st1);
      dots({ ...dstate(a), op: 0 });
      G.dsel.transition('go').duration(180).attr('opacity', 0.92)
        .transition().delay(i => dl[i] * 140).duration(650).ease(EASE).attr('cx', i => st1.pos[i][0]).attr('cy', i => st1.pos[i][1]).attr('r', st1.r).attr('fill', i => st1.col[i]);
      grp(a).transition('go').duration(260).attr('opacity', 0.14).transition().delay(420).duration(300).attr('opacity', 0);
      grp(b).transition('go').delay(300).duration(520).attr('opacity', 1);
    }
    function morphBack(a, b) { // scatter to map: the dots fly home and the shapes fill in under them
      const st1 = dstate(b), dl = order(dstate(a));
      grp(a).transition('go').duration(260).attr('opacity', 0);
      G.dsel.transition('go').delay(i => 60 + dl[i] * 140).duration(650).ease(EASE).attr('cx', i => st1.pos[i][0]).attr('cy', i => st1.pos[i][1]).attr('r', st1.r).attr('fill', i => st1.col[i])
        .transition().duration(240).attr('opacity', 0);
      grp(b).transition('go').delay(520).duration(420).attr('opacity', 1);
    }
    function slide(a, b) { // scatter to scatter: the dots move to their new readings while the axes swap
      const st1 = dstate(b), dl = order(st1);
      grp(a).transition('go').duration(300).attr('opacity', 0);
      grp(b).transition('go').delay(260).duration(450).attr('opacity', 1);
      G.dsel.transition('go').delay(i => dl[i] * 120).duration(750).ease(EASE).attr('cx', i => st1.pos[i][0]).attr('cy', i => st1.pos[i][1]).attr('fill', i => st1.col[i]).attr('opacity', st1.op).attr('r', st1.r);
    }
    function gather(a, b) { // to or from a chart: the 343 dots gather at the centre of the lens and leave from it
      const ka = kind(a), kb = kind(b), st0 = dstate(a), r0 = f(2.2);
      let t;
      if (ka === 'map' || ka === 'night') {
        dots({ ...st0, op: 0 });
        grp(a).transition('go').duration(260).attr('opacity', 0.14).transition().delay(300).duration(300).attr('opacity', 0);
        const dl = order(st0);
        G.dsel.transition('go').duration(180).attr('opacity', 0.9).transition().delay(i => dl[i] * 140).duration(600).ease(EASE).attr('cx', i => CLU[i][0]).attr('cy', i => CLU[i][1]).attr('r', r0);
        t = 180 + 140 + 600;
      } else if (ka === 'sc') {
        grp(a).transition('go').duration(260).attr('opacity', 0);
        const dl = order(st0);
        G.dsel.transition('go').delay(i => dl[i] * 140).duration(600).ease(EASE).attr('cx', i => CLU[i][0]).attr('cy', i => CLU[i][1]).attr('r', r0);
        t = 140 + 600;
      } else {
        grp(a).transition('go').duration(320).attr('opacity', 0);
        dots({ pos: CLU, col: COL.mapI, op: 0, r: 0 });
        G.dsel.transition('go').delay(120).duration(300).attr('opacity', 0.9).attr('r', r0);
        t = 420;
      }
      later(() => {
        const st1 = dstate(b), dl = order(st1);
        if (isChart(b)) {
          G.dsel.transition('go').duration(320).attr('r', 0).attr('opacity', 0);
          grp(b).attr('opacity', 0).transition('go').duration(380).attr('opacity', 1); enter(b, true, 120);
        } else {
          G.dsel.transition('go').delay(i => dl[i] * 140).duration(650).ease(EASE).attr('cx', i => st1.pos[i][0]).attr('cy', i => st1.pos[i][1]).attr('r', kb === 'sc' ? st1.r : r0).attr('fill', i => st1.col[i])
            .transition().duration(kb === 'sc' ? 0 : 240).attr('opacity', st1.op);
          grp(b).transition('go').delay(kb === 'sc' ? 300 : 520).duration(420).attr('opacity', 1);
        }
      }, t);
    }
    function onScreen() { const r = host.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; }
    function show(fm) {
      if (!fm) return;
      const from = shown; if (fm === from) return; shown = fm;
      if (!svg) return;
      const anim = from != null && N4S.motion.on && onScreen();
      if (!anim) { cut(fm); return; }
      cut(from); setTag(fm, true); live(fm);
      const ka = kind(from), kb = kind(fm);
      if ((ka === 'night' || ka === 'map') && (kb === 'night' || kb === 'map')) return xfade(from, fm, ka === kb && ka === 'night' ? 600 : 800);
      if ((ka === 'map' || ka === 'night') && kb === 'sc') return morphTo(from, fm);
      if (ka === 'sc' && (kb === 'map' || kb === 'night')) return morphBack(from, fm);
      if (ka === 'sc' && kb === 'sc') return slide(from, fm);
      return gather(from, fm);
    }
    function redraw() { stopAll(); build(); if (svg && shown) cut(shown); }
    // every figure of every step must sit inside the disc (a check for development: N4Circle's check() in the console)
    function check() {
      const out = [], was = shown;
      Object.keys(TAG).forEach(fm => {
        cut(fm);
        const d = disc.getBoundingClientRect(), cx = d.left + d.width / 2, cy = d.top + d.height / 2, rr = d.width / 2 * (R / C) + 1;
        const els = [...grp(fm).node().querySelectorAll(kind(fm) === 'night' ? 'path' : 'text,rect,circle,line,path,image')].concat(kind(fm) === 'sc' ? [...G.dots.node().querySelectorAll('circle')] : []).concat([G.tag.node()]);
        let bad = 0, ex = '';
        els.forEach(el => {
          const b = el.getBoundingClientRect(); if (!b.width && !b.height) return;
          let pts;
          if (el.tagName === 'path') { const m = el.getScreenCTM(), n = el.getTotalLength(); pts = d3.range(41).map(j => { const q = el.getPointAtLength(n * j / 40); return [m.a * q.x + m.c * q.y + m.e, m.b * q.x + m.d * q.y + m.f]; }); }
          else if (el.tagName === 'circle') { const ox = (b.left + b.right) / 2, oy = (b.top + b.bottom) / 2, rad = b.width / 2; pts = d3.range(24).map(j => [ox + rad * Math.cos(j * Math.PI / 12), oy + rad * Math.sin(j * Math.PI / 12)]); }
          else pts = [[b.left, b.top], [b.right, b.top], [b.left, b.bottom], [b.right, b.bottom]];
          if (pts.some(([x, y]) => Math.hypot(x - cx, y - cy) > rr)) { bad++; if (!ex) ex = el.tagName + ' ' + (el.textContent || '').slice(0, 30); }
        });
        out.push({ form: fm, elements: els.length, outside: bad, first: ex, disc: [Math.round(d.left), Math.round(d.top), Math.round(d.width)].join(',') });
      });
      if (was) cut(was);
      return out;
    }

    const metaP = fetch(N4S.asset('raster_meta.json')).then(r => r.json());
    metaP.then(m => { meta = m; build(); if (shown) cut(shown); }).catch(e => console.warn('circle: raster placement', e));
    let rt = 0;
    ro = new ResizeObserver(() => { clearTimeout(rt); rt = setTimeout(() => { if (Math.abs(disc.clientWidth - discW) > 2) redraw(); }, 120); });
    ro.observe(disc);
    return { show, redraw, check, get shown() { return shown; } };
  }
  return { create };
})();
