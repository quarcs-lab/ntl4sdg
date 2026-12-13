// node site/build/topo.cjs : site/data/geo.json -> site/data/geo.topo.json
// Municipalities and departments as one topology quantized at 1e5; the nation outline is not shipped,
// only its bounds (nationBounds), which the maps use to frame Bolivia. Checks that every feature's
// bounding box survives within 0.001 degrees and that names and indices keep their order.
const path = require('path');
const fs = require('fs');
const { topology } = require('topojson-server');
const client = require('topojson-client');
const DATA = path.resolve(__dirname, '..', 'data');
const g = JSON.parse(fs.readFileSync(path.join(DATA, 'geo.json'), 'utf8'));
const Q = 1e5;
const bb = gj => { let a = [1e9, 1e9, -1e9, -1e9]; const w = c => { if (typeof c[0] === 'number') a = [Math.min(a[0], c[0]), Math.min(a[1], c[1]), Math.max(a[2], c[0]), Math.max(a[3], c[1])]; else c.forEach(w); }; gj.features.forEach(f => w(f.geometry.coordinates)); return a; };
const topo = topology({ muni: g.muni, dept: g.dept }, Q);
topo.objects.muni.geometries.forEach(o => { o.properties = { i: o.properties.i }; });
topo.nationBounds = bb(g.nation);
const out = path.join(DATA, 'geo.topo.json');
fs.writeFileSync(out, JSON.stringify(topo));
let worst = 0;
for (const k of ['muni', 'dept']) {
  const B = client.feature(topo, topo.objects[k]);
  g[k].features.forEach((f, j) => {
    const a = bb({ features: [f] }), b = bb({ features: [B.features[j]] });
    a.forEach((v, n) => { worst = Math.max(worst, Math.abs(v - b[n])); });
    if (k === 'dept' && f.properties.name !== B.features[j].properties.name) throw new Error('department order');
    if (k === 'muni' && f.properties.i !== B.features[j].properties.i) throw new Error('municipality order');
  });
}
if (worst > 1e-3) throw new Error('bounding boxes moved by ' + worst);
console.log(JSON.stringify({ quant: Q, bytes: fs.statSync(out).size, worst_bbox_deg: +worst.toFixed(6) }));
