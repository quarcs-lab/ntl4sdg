/* NTL4SDG v3: Fisher-Jenks natural breaks, exact (Fisher's 1958 dynamic programme on sorted values,
   minimising the total within-class sum of squared deviations). Same optimum as
   mapclassify.FisherJenks. classify() adds the rule used on slope and change maps: when the values
   lie on both sides of 0, 0 is a class break and the classes are fitted on each side, choosing the
   split of k classes with the lowest total within-class sum of squares. */
(function (root) {
  'use strict';
  function jenks(values, k) {
    const x = values.filter(v => v != null && isFinite(v)).sort((a, b) => a - b), n = x.length;
    if (!n) return null;
    let u = 1; for (let i = 1; i < n; i++) if (x[i] !== x[i - 1]) u++;
    k = Math.max(1, Math.min(k, u));
    const s1 = new Float64Array(n + 1), s2 = new Float64Array(n + 1);
    for (let i = 0; i < n; i++) { s1[i + 1] = s1[i] + x[i]; s2[i + 1] = s2[i] + x[i] * x[i]; }
    const ssd = (i, j) => { const m = j - i + 1, s = s1[j + 1] - s1[i], d = s2[j + 1] - s2[i] - s * s / m; return d > 0 ? d : 0; };
    let prev = new Float64Array(n); for (let j = 0; j < n; j++) prev[j] = ssd(0, j);
    const back = [];
    // The best start of the last class never moves left as j grows (the sum of squares on sorted values is a Monge
    // cost), so each row is solved by divide and conquer: O(k n log n) instead of O(k n^2), the same leftmost optimum.
    for (let c = 1; c < k; c++) {
      const cur = new Float64Array(n).fill(Infinity), b = new Int32Array(n), p0 = prev;
      const solve = (jl, jr, il, ir) => {
        if (jl > jr) return;
        const jm = (jl + jr) >> 1, hi = Math.min(ir, jm); let bv = Infinity, bi = Math.max(il, c);
        for (let i = Math.max(il, c); i <= hi; i++) { const v = p0[i - 1] + ssd(i, jm); if (v < bv) { bv = v; bi = i; } }
        cur[jm] = bv; b[jm] = bi; solve(jl, jm - 1, il, bi); solve(jm + 1, jr, bi, ir);
      };
      solve(c, n - 1, c, n - 1);
      back.push(b); prev = cur;
    }
    const ub = []; let j = n - 1;
    for (let c = k - 1; c >= 1; c--) { const i = back[c - 1][j]; ub.unshift(x[i - 1]); j = i - 1; }
    return { k, ub, min: x[0], max: x[n - 1], sse: prev[n - 1], n };
  }
  const place = (ub, v) => { let c = 0; while (c < ub.length && v > ub[c]) c++; return c; };
  // returns { k, edges[k+1] for display, classOf(v), zeroAt (edge index of the 0 break, or null), sse }
  function classify(values, k, opt) {
    opt = opt || {};
    const x = values.filter(v => v != null && isFinite(v));
    if (!x.length) return null;
    let lo = Infinity, hi = -Infinity; for (const v of x) { if (v < lo) lo = v; if (v > hi) hi = v; }
    if (opt.zero && lo < 0 && hi > 0) {
      const neg = x.filter(v => v < 0), pos = x.filter(v => v >= 0);
      let best = null;
      for (let kn = 1; kn < k; kn++) {
        const a = jenks(neg, kn), b = jenks(pos, k - kn);
        if (a.k !== kn || b.k !== k - kn) continue;
        if (!best || a.sse + b.sse < best.sse) best = { a, b, sse: a.sse + b.sse };
      }
      if (!best) { const a = jenks(neg, 1), b = jenks(pos, Math.max(1, k - 1)); best = { a, b, sse: a.sse + b.sse }; }
      const { a, b } = best, kn = a.k;
      return { k: a.k + b.k, edges: [lo, ...a.ub, 0, ...b.ub, hi], zeroAt: kn, sse: best.sse, neg: a, pos: b,
        classOf: v => (v < 0 ? place(a.ub, v) : kn + place(b.ub, v)) };
    }
    const r = jenks(x, k);
    return { k: r.k, edges: [lo, ...r.ub, hi], zeroAt: null, sse: r.sse, all: r, classOf: v => place(r.ub, v) };
  }
  root.N4SClass = { jenks, classify };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.N4SClass;
})(typeof window !== 'undefined' ? window : globalThis);
