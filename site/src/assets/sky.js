/* NTL4SDG v3: a 2D night sky for a <canvas> in midnight blue. A Milky Way haze is rendered once per
   layout into an offscreen canvas; stars have crisp cores, soft halos and, for the brightest few, small
   diffraction spikes; constellations draw in once. Everything stops when N4S.motion is off (reduced
   motion, the pause button, hidden tab) or the canvas is off screen, leaving a still frame.
   window.__n4sFrames counts drawn frames (for testing). */
window.N4Sky = (() => {
  window.__n4sFrames = window.__n4sFrames || 0;
  // a sky twinkles while the visitor is around: 15 seconds with no scroll, pointer or key leaves a still frame
  // (a tab left open costs nothing), and the next movement starts it again
  const QUIET = 15000, wakers = new Set(); let lastAct = performance.now();
  const act = () => { const was = performance.now() - lastAct > QUIET; lastAct = performance.now(); if (was) wakers.forEach(f => f()); };
  ['scroll', 'pointermove', 'pointerdown', 'keydown', 'wheel', 'touchstart'].forEach(t => addEventListener(t, act, { passive: true, capture: true }));
  const awake = () => performance.now() - lastAct < QUIET;
  const rng = seed => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  function mst(p) {
    const inT = [0], rest = new Set(p.map((_, i) => i).slice(1)), e = [];
    while (rest.size) {
      let best = null;
      for (const i of inT) for (const j of rest) { const d = Math.hypot(p[i].x - p[j].x, p[i].y - p[j].y); if (!best || d < best[2]) best = [i, j, d]; }
      e.push([p[best[0]], p[best[1]]]); inT.push(best[1]); rest.delete(best[1]);
    }
    return e;
  }
  // a soft round halo, drawn once and stamped under bright stars
  const halo = (() => {
    const c = document.createElement('canvas'), n = 64; c.width = c.height = n;
    const g = c.getContext('2d'), gr = g.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
    gr.addColorStop(0, 'rgba(225,232,255,0.9)'); gr.addColorStop(0.18, 'rgba(200,214,255,0.35)'); gr.addColorStop(0.5, 'rgba(170,190,255,0.08)'); gr.addColorStop(1, 'rgba(170,190,255,0)');
    g.fillStyle = gr; g.fillRect(0, 0, n, n); return c;
  })();
  // the Milky Way: overlapping soft clouds along a diagonal, a darker dust lane, a dusting of faint stars
  function haze(W, H, seed, tilt) {
    const cw = Math.max(1, Math.round(W)), ch = Math.max(1, Math.round(H));
    const c = document.createElement('canvas'); c.width = cw; c.height = ch;
    const g = c.getContext('2d'), R = rng(seed * 7 + 101);
    const y0 = tilt > 0 ? 0.92 : 0.08, y1 = tilt > 0 ? 0.08 : 0.92;
    const at = u => [(-0.1 + 1.2 * u) * cw, (y0 + (y1 - y0) * u) * ch];
    const gauss = () => (R() + R() + R() - 1.5) / 1.5;
    const cols = [[150, 170, 255], [185, 165, 255], [255, 236, 214], [140, 200, 255]];
    for (let n = 0; n < 220; n++) {
      const u = R(), [x0, yy] = at(u), y = yy + gauss() * ch * 0.16, r = (0.05 + R() * 0.16) * Math.max(cw, ch) * 0.35;
      const [cr, cg, cb] = cols[Math.floor(R() * cols.length)], a = 0.025 + R() * 0.045;
      const gr = g.createRadialGradient(x0, y, 0, x0, y, r);
      gr.addColorStop(0, `rgba(${cr},${cg},${cb},${a})`); gr.addColorStop(1, `rgba(${cr},${cg},${cb},0)`);
      g.fillStyle = gr; g.fillRect(x0 - r, y - r, 2 * r, 2 * r);
    }
    g.globalCompositeOperation = 'destination-out';
    const ang = Math.atan2((y1 - y0) * ch, 1.2 * cw);
    for (let n = 0; n < 160; n++) {
      const u = R(), [x0, yy] = at(u), y = yy + gauss() * ch * 0.035, r = (0.01 + R() * 0.03) * Math.max(cw, ch) * 0.3;
      g.save(); g.translate(x0, y); g.rotate(ang); g.scale(3.2, 1);
      const gr = g.createRadialGradient(0, 0, 0, 0, 0, r);
      gr.addColorStop(0, 'rgba(0,0,0,0.16)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(-r, -r, 2 * r, 2 * r); g.restore();
    }
    g.globalCompositeOperation = 'source-over';
    for (let n = 0; n < cw * ch * 0.0012; n++) {
      const u = R(), [x0, yy] = at(u), y = yy + gauss() * ch * 0.13;
      g.fillStyle = `rgba(235,240,255,${0.12 + R() * 0.3})`; g.beginPath(); g.arc(x0 + (R() - 0.5) * 16, y, 0.35 + R() * 0.35, 0, 6.283); g.fill();
    }
    // dither: a little noise on the alpha channel hides 8-bit banding in the faint gradients
    try {
      const im = g.getImageData(0, 0, cw, ch), d = im.data;
      for (let i = 3; i < d.length; i += 4) if (d[i]) d[i] = Math.max(0, Math.min(255, d[i] + (R() - 0.5) * 3));
      g.putImageData(im, 0, 0);
    } catch (e) { /* the haze still draws without dither */ }
    return c;
  }
  function create(canvas, opt) {
    opt = Object.assign({ seed: 7, density: 0.00042, constellations: 5, lineAlpha: 0.42, glow: true, milky: true, tilt: 1 }, opt);
    const ctx = canvas.getContext('2d');
    let W = 0, Hh = 0, dpr = 1, stars = [], cons = [], alpha = 1, visible = true, raf = 0, drawIn = 0, seen = false, mw = null, bg = null;
    const t0 = performance.now();
    function layout() {
      const r = canvas.getBoundingClientRect(); if (!r.width || !r.height) return;
      // a phone's toolbar showing or hiding changes the height a little: keep the sky, only stretch it
      if (W && Math.abs(r.width - W) < 1 && Math.abs(r.height - Hh) < Hh * 0.2) { const k = r.height / Hh; for (const st of stars) st.y *= k; Hh = r.height; canvas.height = Math.round(Hh * dpr); draw(performance.now()); return; }
      dpr = Math.min(2, devicePixelRatio || 1); W = r.width; Hh = r.height;
      canvas.width = Math.round(W * dpr); canvas.height = Math.round(Hh * dpr);
      const R = rng(opt.seed), n = Math.min(2600, Math.round(W * Hh * opt.density));
      stars = Array.from({ length: n }, () => ({ x: R() * W, y: R() * Hh, r: Math.pow(R(), 3.4) * 1.9 + 0.35, a: 0.4 + R() * 0.6, ph: R() * 6.283, sp: 0.5 + R() * 1.5, hue: R() }));
      const order = stars.slice().sort((a, b) => b.r - a.r);
      order.slice(0, Math.max(3, Math.round(n / 110))).forEach(s => { s.spike = true; s.r = Math.max(s.r, 1.7); s.a = 1; });
      cons = [];
      const bright = stars.filter(s => s.r > 1.05), reach = Math.min(W, Hh) * 0.2;
      // opt.avoid: elements (text) a constellation's lines must stay clear of, in the canvas's coordinates
      const cr = canvas.getBoundingClientRect(), keep = opt.avoid ? [...opt.avoid()].map(e => e.getBoundingClientRect())
        .filter(b => b.width && b.height).map(b => [b.left - cr.left - 16, b.top - cr.top - 16, b.right - cr.left + 16, b.bottom - cr.top + 16]) : [];
      const clear = pts => { const x0 = Math.min(...pts.map(p => p.x)), x1 = Math.max(...pts.map(p => p.x)), y0 = Math.min(...pts.map(p => p.y)), y1 = Math.max(...pts.map(p => p.y));
        return !keep.some(k => x0 < k[2] && x1 > k[0] && y0 < k[3] && y1 > k[1]); };
      for (let c = 0; c < opt.constellations * (keep.length ? 12 : 3) && cons.length < opt.constellations && bright.length; c++) {
        const s0 = bright[Math.floor(R() * bright.length)];
        if (cons.some(k => Math.hypot(k.pts[0].x - s0.x, k.pts[0].y - s0.y) < reach * 1.6)) continue;
        const near = stars.filter(s => s.r > 0.75 && Math.hypot(s.x - s0.x, s.y - s0.y) < reach).sort((a, b) => b.r - a.r).slice(0, 7);
        if (near.length >= 4 && clear(near)) cons.push({ pts: near, edges: mst(near) });
      }
      mw = opt.milky ? haze(W, Hh, opt.seed, opt.tilt) : null;
      // the haze never changes between frames: it sits in its own canvas just behind the stars, drawn once per
      // layout, so each frame redraws only the stars (where the canvas is not absolutely placed, frames draw it)
      if (bg && bg.parentNode) bg.remove(); bg = null;
      if (mw && canvas.parentNode && getComputedStyle(canvas).position === 'absolute') {
        mw.setAttribute('aria-hidden', 'true');
        mw.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;pointer-events:none;opacity:' + 0.95 * alpha;
        canvas.parentNode.insertBefore(mw, canvas); bg = mw;
      }
      draw(performance.now());
    }
    function draw(now) {
      const t = (now - t0) / 1000, mo = N4S.motion.on;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, Hh);
      if (alpha <= 0.002) return;
      if (mw && bg !== mw) { ctx.globalAlpha = alpha * 0.95; ctx.drawImage(mw, 0, 0, W, Hh); }
      for (const s of stars) {
        const tw = mo ? 0.7 + 0.3 * Math.sin(t * s.sp + s.ph) : 0.88, a = alpha * s.a * tw;
        if (opt.glow && s.r > 1.15) { const d = s.r * (s.spike ? 9 : 6); ctx.globalAlpha = a * (s.spike ? 0.75 : 0.5); ctx.drawImage(halo, s.x - d / 2, s.y - d / 2, d, d); }
        ctx.globalAlpha = a;
        ctx.fillStyle = s.hue > 0.84 ? '#ffe9c9' : s.hue < 0.2 ? '#d4e0ff' : '#f7f9ff';
        ctx.beginPath(); ctx.arc(s.x, s.y, s.r * 0.8, 0, 6.283); ctx.fill();
        if (s.spike) {
          const L = s.r * 7; ctx.globalAlpha = a * 0.45; ctx.strokeStyle = '#e8eeff'; ctx.lineWidth = 0.7;
          ctx.beginPath(); ctx.moveTo(s.x - L, s.y); ctx.lineTo(s.x + L, s.y); ctx.moveTo(s.x, s.y - L); ctx.lineTo(s.x, s.y + L); ctx.stroke();
        }
      }
      ctx.lineWidth = 1; ctx.strokeStyle = '#cfdcff'; ctx.lineCap = 'round';
      const k = mo ? drawIn : 1;
      for (const c of cons) c.edges.forEach(([a, b], i) => {
        const u = Math.max(0, Math.min(1, k * c.edges.length - i)); if (u <= 0) return;
        ctx.globalAlpha = alpha * opt.lineAlpha; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(a.x + (b.x - a.x) * u, a.y + (b.y - a.y) * u); ctx.stroke();
      });
      ctx.globalAlpha = 1; window.__n4sFrames++;
    }
    // stars twinkle slowly, so 30 frames a second (fewer on touch screens or when asked) look the same as 60:
    // the eye cannot tell, the battery can
    const every = 1000 / Math.min(opt.fps || 30, matchMedia('(pointer:coarse)').matches ? 24 : 30); let last = 0;
    function loop(now) {
      raf = 0;
      if (every && now - last < every - 4) { if (N4S.motion.on && visible && alpha > 0.002 && awake()) raf = requestAnimationFrame(loop); return; }
      // the constellations draw in over about three seconds, whatever the frame rate
      if (seen && drawIn < 1) drawIn = Math.min(1, drawIn + Math.min(100, last ? now - last : 16) / 2800);
      last = now;
      draw(now);
      if (N4S.motion.on && visible && alpha > 0.002 && (awake() || drawIn < 1)) raf = requestAnimationFrame(loop);
    }
    function kick() { if (!raf && N4S.motion.on && visible && alpha > 0.002) raf = requestAnimationFrame(loop); else if (!N4S.motion.on) { drawIn = 1; draw(performance.now()); } }
    const ro = new ResizeObserver(() => layout()); ro.observe(canvas);
    const vis = new IntersectionObserver(es => { visible = es[0].isIntersecting; if (visible) { seen = true; kick(); } }, { threshold: 0 });
    vis.observe(canvas);
    N4S.motion.onChange(() => kick()); wakers.add(kick);
    layout();
    return {
      setAlpha(a) { const was = alpha; alpha = Math.max(0, Math.min(1, a)); if (bg) bg.style.opacity = 0.95 * alpha; if (!N4S.motion.on || (was <= 0.002 && alpha > 0.002)) { draw(performance.now()); kick(); } },
      redraw() { draw(performance.now()); }, el: canvas
    };
  }
  return { create, rng };
})();
