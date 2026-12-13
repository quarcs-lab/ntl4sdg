/* NTL4SDG tutorials: the paper's estimators in the browser.
   Each function follows one function of the replication code, which site/build/tools/check_learn.py
   compares against to 1e-6:
     ols        code/estimators.py  ols_hc1, ols_conley (Bartlett weights), ols_loo_r2
     place      code/spatial.py     fit_place at one bandwidth (a local mean on an adaptive bisquare kernel)
     mixed      code/spatial.py     mixed_at (Speckman 1988: place and light with one slope)
     gwr        mgwr.gwr.GWR        one bandwidth for the intercept and the slope, on standardized variables
   Distances are Euclidean on the UTM 20S points of data/clean/municipalities.csv, in kilometres. */
(function (root) {
  'use strict';
  const EPS = 1.0000001; // mgwr widens an adaptive bandwidth by this factor (code/spatial.py KERNEL_EPS)

  function standardize(a) {
    const n = a.length; let m = 0; for (const v of a) m += v; m /= n;
    let s = 0; for (const v of a) s += (v - m) * (v - m); s = Math.sqrt(s / n);
    return Float64Array.from(a, v => (v - m) / s);
  }
  function sd(a) { const n = a.length; let m = 0; for (const v of a) m += v; m /= n; let s = 0; for (const v of a) s += (v - m) ** 2; return Math.sqrt(s / n); }
  function aicc(rss, n, k) { return n * Math.log(rss / n) + n * Math.log(2 * Math.PI) + n * (n + k) / (n - k - 2); }
  function tss(y) { let m = 0; for (const v of y) m += v; m /= y.length; let s = 0; for (const v of y) s += (v - m) ** 2; return s; }

  // ---------- geometry: all pairwise distances, and each row sorted once
  function geometry(u, v) {
    const n = u.length, D = new Float64Array(n * n), S = new Float64Array(n * n);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) D[i * n + j] = Math.hypot(u[i] - u[j], v[i] - v[j]);
    for (let i = 0; i < n; i++) { const r = D.slice(i * n, i * n + n).sort(); S.set(r, i * n); }
    return { n, D, S, u, v };
  }
  // the adaptive bisquare weights of row i for `bw` neighbours (itself included), as mgwr computes them
  function kernelRow(G, i, bw, out) {
    const n = G.n, band = G.S[i * n + bw - 1] * EPS; out = out || new Float64Array(n);
    for (let j = 0; j < n; j++) { const d = G.D[i * n + j]; out[j] = d < band ? (1 - (d / band) ** 2) ** 2 : 0; }
    return out;
  }

  // ---------- ordinary least squares with HC1 and Conley (1999) errors
  function ols(x, y, G, cutoffs) {
    const n = y.length; let mx = 0, my = 0; for (let i = 0; i < n; i++) { mx += x[i]; my += y[i]; } mx /= n; my /= n;
    let sxx = 0, sxy = 0; for (let i = 0; i < n; i++) { sxx += (x[i] - mx) ** 2; sxy += (x[i] - mx) * (y[i] - my); }
    const b = sxy / sxx, a = my - b * mx, e = new Float64Array(n);
    let rss = 0, press = 0; for (let i = 0; i < n; i++) { e[i] = y[i] - a - b * x[i]; rss += e[i] ** 2; const h = 1 / n + (x[i] - mx) ** 2 / sxx; press += (e[i] / (1 - h)) ** 2; }
    // (X'X)^-1 for X = [1, x]
    let s1 = 0, s2 = 0; for (let i = 0; i < n; i++) { s1 += x[i]; s2 += x[i] * x[i]; }
    const det = n * s2 - s1 * s1, B = [[s2 / det, -s1 / det], [-s1 / det, n / det]];
    const sandwich = M => { // B M B * n / (n - 2), returns the variance of the intercept and of the slope
      const BM = [[B[0][0] * M[0][0] + B[0][1] * M[1][0], B[0][0] * M[0][1] + B[0][1] * M[1][1]], [B[1][0] * M[0][0] + B[1][1] * M[1][0], B[1][0] * M[0][1] + B[1][1] * M[1][1]]];
      const V00 = BM[0][0] * B[0][0] + BM[0][1] * B[1][0], V11 = BM[1][0] * B[0][1] + BM[1][1] * B[1][1];
      return [V00 * n / (n - 2), V11 * n / (n - 2)];
    };
    const meat = w => { // sum_ij w_ij s_i s_j' with s_i = X_i e_i; w null is the identity (HC1)
      let m00 = 0, m01 = 0, m11 = 0;
      if (!w) { for (let i = 0; i < n; i++) { const e2 = e[i] * e[i]; m00 += e2; m01 += x[i] * e2; m11 += x[i] * x[i] * e2; } }
      else for (let i = 0; i < n; i++) {
        let c0 = 0, c1 = 0; // sum_j w_ij s_j
        for (let j = 0; j < n; j++) { const wij = w(i, j); if (wij) { c0 += wij * e[j]; c1 += wij * x[j] * e[j]; } }
        m00 += e[i] * c0; m01 += e[i] * c1; m11 += x[i] * e[i] * c1;
      }
      return [[m00, m01], [m01, m11]];
    };
    const hc = sandwich(meat(null));
    const conley = {};
    for (const km of cutoffs || []) { const V = sandwich(meat((i, j) => Math.max(0, 1 - G.D[i * n + j] / km))); conley[km] = Math.sqrt(V[1]); }
    const T = tss(y);
    return { a, b, seA: Math.sqrt(hc[0]), seB: Math.sqrt(hc[1]), conley, r2: 1 - rss / T, loo: 1 - press / T, resid: e, n };
  }
  // Conley standard error of the slope on a grid of cutoffs, reusing one pass over the pairs per cutoff
  function conleyCurve(x, y, G, kms) { return ols(x, y, G, kms).conley; }

  // ---------- place alone: the kernel-weighted mean of the standardized index at one bandwidth
  function place(ys, G, bw) {
    const n = G.n, yhat = new Float64Array(n), lev = new Float64Array(n), w = new Float64Array(n);
    let rss = 0, press = 0, k = 0;
    for (let i = 0; i < n; i++) {
      kernelRow(G, i, bw, w); let sw = 0, s = 0; for (let j = 0; j < n; j++) { sw += w[j]; s += w[j] * ys[j]; }
      yhat[i] = s / sw; lev[i] = w[i] / sw; k += lev[i];
      const e = ys[i] - yhat[i]; rss += e * e; press += (e / (1 - lev[i])) ** 2;
    }
    const T = tss(ys);
    return { bw, yhat, lev, enp: k, aicc: aicc(rss, n, k), r2: 1 - rss / T, loo: 1 - press / T, selfWeight: k / n };
  }
  function search(fit, from, to) { // exhaustive search over bandwidths, the curve and the AICc minimum
    const curve = []; let best = null;
    for (let bw = from; bw <= to; bw++) { const f = fit(bw); curve.push({ bw, aicc: f.aicc, r2: f.r2, loo: f.loo }); if (!best || f.aicc < best.aicc) best = f; }
    return { best, curve };
  }
  // the same search, handing the browser back control every few milliseconds so a phone stays responsive
  async function searchAsync(fit, from, to, budget) {
    const curve = []; let best = null, t = Date.now();
    for (let bw = from; bw <= to; bw++) {
      const f = fit(bw); curve.push({ bw, aicc: f.aicc, r2: f.r2, loo: f.loo }); if (!best || f.aicc < best.aicc) best = f;
      if (Date.now() - t > (budget || 12)) { await new Promise(r => setTimeout(r, 0)); t = Date.now(); }
    }
    return { best, curve };
  }

  // ---------- place and light with one slope (Speckman 1988), standardized variables
  function smootherMatrix(G, bw) {
    const n = G.n, S = new Float64Array(n * n), w = new Float64Array(n);
    for (let i = 0; i < n; i++) { kernelRow(G, i, bw, w); let sw = 0; for (let j = 0; j < n; j++) sw += w[j]; for (let j = 0; j < n; j++) S[i * n + j] = w[j] / sw; }
    return S;
  }
  function mixed(xs, ys, G, bw) {
    const n = G.n, S = smootherMatrix(G, bw);
    const mul = (M, v, tr) => { const o = new Float64Array(n); for (let i = 0; i < n; i++) { let s = 0; for (let j = 0; j < n; j++) s += (tr ? M[j * n + i] : M[i * n + j]) * v[j]; o[i] = s; } return o; };
    const Sx = mul(S, xs), xt = Float64Array.from(xs, (v, i) => v - Sx[i]);
    const Stxt = mul(S, xt, true); let xx = 0; for (const v of xt) xx += v * v;
    const c = Float64Array.from(xt, (v, i) => (v - Stxt[i]) / xx);
    let b = 0; for (let i = 0; i < n; i++) b += c[i] * ys[i];
    const Sy = mul(S, ys), yhat = Float64Array.from(Sy, (v, i) => v + b * xt[i]);
    let trS = 0, xc = 0, rss = 0, press = 0; for (let i = 0; i < n; i++) { trS += S[i * n + i]; xc += xt[i] * c[i]; }
    for (let i = 0; i < n; i++) { const e = ys[i] - yhat[i], h = S[i * n + i] + xt[i] * c[i]; rss += e * e; press += (e / (1 - h)) ** 2; }
    const k = trS + xc, T = tss(ys);
    return { bw, b, yhat, enp: k, aicc: aicc(rss, n, k), r2: 1 - rss / T, loo: 1 - press / T };
  }

  // ---------- geographically weighted regression: one bandwidth for both terms, standardized variables
  function gwr(xs, ys, G, bw) {
    const n = G.n, b0 = new Float64Array(n), b1 = new Float64Array(n), yhat = new Float64Array(n), lev = new Float64Array(n), w = new Float64Array(n);
    let rss = 0, press = 0, k = 0;
    for (let i = 0; i < n; i++) {
      kernelRow(G, i, bw, w);
      let a00 = 0, a01 = 0, a11 = 0, c0 = 0, c1 = 0;
      for (let j = 0; j < n; j++) { const wj = w[j]; if (!wj) continue; a00 += wj; a01 += wj * xs[j]; a11 += wj * xs[j] * xs[j]; c0 += wj * ys[j]; c1 += wj * xs[j] * ys[j]; }
      const det = a00 * a11 - a01 * a01, i00 = a11 / det, i01 = -a01 / det, i11 = a00 / det;
      b0[i] = i00 * c0 + i01 * c1; b1[i] = i01 * c0 + i11 * c1;
      yhat[i] = b0[i] + b1[i] * xs[i];
      lev[i] = (i00 + 2 * i01 * xs[i] + i11 * xs[i] * xs[i]) * w[i]; k += lev[i];
      const e = ys[i] - yhat[i]; rss += e * e; press += (e / (1 - lev[i])) ** 2;
    }
    const T = tss(ys);
    return { bw, b0, b1, yhat, lev, enp: k, aicc: aicc(rss, n, k), r2: 1 - rss / T, loo: 1 - press / T };
  }

  const api = { EPS, standardize, sd, aicc, geometry, kernelRow, ols, conleyCurve, place, search, searchAsync, smootherMatrix, mixed, gwr };
  root.N4SLearn = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
