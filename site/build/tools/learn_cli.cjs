// Runs the browser estimators of site/src/assets/learn.js on site/data/learn.json and prints the results as
// JSON, for check_learn.py to compare with the replication code. Usage: node learn_cli.cjs
const path = require('path'), fs = require('fs');
const L = require(path.join(__dirname, '../../src/assets/learn.js'));
const d = JSON.parse(fs.readFileSync(path.join(__dirname, '../../data/learn.json'), 'utf8'));
const G = L.geometry(d.u, d.v), out = {};
for (const p of ['initial', 'final', 'change']) {
  const x = d.x[p], y = d.y[p], o = L.ols(x, y, G, [100, 200, 300]);
  const xs = L.standardize(x), ys = L.standardize(y), sc = L.sd(y) / L.sd(x);
  const pl = L.search(bw => L.place(ys, G, bw), 10, G.n).best;
  const mx = L.search(bw => L.mixed(xs, ys, G, bw), 10, G.n).best;
  const g50 = L.gwr(xs, ys, G, 50);
  out[p] = { b: o.b, se_b: o.seB, se_a: o.seA, conley: o.conley, r2: o.r2, loo: o.loo,
    place: { bw: pl.bw, r2: pl.r2, loo: pl.loo, enp: pl.enp, aicc: pl.aicc, self: pl.selfWeight },
    mixed: { bw: mx.bw, b: mx.b * sc, r2: mx.r2, loo: mx.loo, enp: mx.enp, aicc: mx.aicc },
    gwr50: { b1: Array.from(g50.b1), enp: g50.enp, aicc: g50.aicc, r2: g50.r2 } };
}
process.stdout.write(JSON.stringify(out));
