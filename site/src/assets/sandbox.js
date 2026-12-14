/* NTL4SDG sandbox: Python (Pyodide) in the browser on data/clean/municipalities.csv.
   Pyodide loads only on the first Run. The examples print the numbers they reproduce, so a reader can
   compare them with the paper; site/build/tools/check_sandbox.py runs every example with CPython. */
(function () {
  'use strict';
  const $ = s => document.querySelector(s), esc = N4S.esc;
  const lang = document.documentElement.lang === 'es' ? 'es' : 'en', L = (en, es) => lang === 'es' ? es : en;
  const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
  const PYODIDE_SRI = 'sha384-0Tw0jFeRF+UzB1HbzjzDi5ZNMyMclQPHmYkEquv9V+lAj/rZBHxu1c35Uq28kDPo';
  const HEAD = '# The replication file is beside this page. On your own computer, read it from GitHub instead:\n'
    + '# m = pd.read_csv("https://raw.githubusercontent.com/quarcs-lab/ntl4sdg/main/data/clean/municipalities.csv")\n';
  const EX = {
    data: [L('A first look at the data', 'Un primer vistazo a los datos'), HEAD + `import pandas as pd
import matplotlib.pyplot as plt

m = pd.read_csv("municipalities.csv")
print(m.shape)                                   # 343 municipalities
print(m[["name", "dept_name", "ids_2012", "ids_2024"]].head())
print(m[["ids_2012", "ids_2024"]].describe().round(1))

# the SDG index against log light in 2012, as in Figure 3
plt.scatter(m.x_initial, m.y_initial, s=12, alpha=.7)
plt.xlabel("log light, 2012"); plt.ylabel("SDG index, 2012")

# any 343 values go to the map beside the output
show_map(m.ids_2024 - m.ids_2012, "Change in the SDG index, 2012 to 2024")
`],
    ols: [L('Least squares with HC1 and Conley errors (Figure 3)', 'Mínimos cuadrados con errores HC1 y de Conley (Figura 3)'), HEAD + `import numpy as np, pandas as pd, statsmodels.api as sm

m = pd.read_csv("municipalities.csv")
uv = m[["u", "v"]].to_numpy() / 1000             # UTM 20S, in km
d = np.linalg.norm(uv[:, None] - uv[None], axis=2)
for km in (100, 200, 300):
    W = np.clip(1 - d / km, 0, None)             # Bartlett weights
    for p in ["initial", "final", "change"]:
        X, y = sm.add_constant(m[f"x_{p}"]).to_numpy(), m[f"y_{p}"].to_numpy()
        fit = sm.OLS(y, X).fit(cov_type="HC1")   # robust (HC1) errors
        s, B, n = X * fit.resid[:, None], np.linalg.inv(X.T @ X), len(y)
        V = B @ s.T @ W @ s @ B * n / (n - 2)    # Conley (1999) errors
        if km == 200 or p == "initial":
            print(f"{p:8s} {km} km  slope {fit.params[1]:.3f}  HC1 {fit.bse[1]:.3f}  Conley {np.sqrt(V[1, 1]):.3f}")

# the residuals of 2012 on the map: where the line misses, and by how much
fit = sm.OLS(m.y_initial, sm.add_constant(m.x_initial)).fit()
show_map(fit.resid, "Residuals of the 2012 line")
`],
    loo: [L('Light alone and place alone, left out (Figure 4)', 'Solo luz y solo lugar, dejado fuera (Figura 4)'), HEAD + `import numpy as np, pandas as pd

m = pd.read_csv("municipalities.csv")
z = lambda s: ((s - s.mean()) / s.std(ddof=0)).to_numpy()
uv = m[["u", "v"]].to_numpy()
d = np.linalg.norm(uv[:, None] - uv[None], axis=2)
srt = np.sort(d, axis=1)

def loo_r2(y, yhat, h):                          # 1 - PRESS / TSS, no refitting
    e = (y - yhat) / (1 - h)
    return 1 - e @ e / ((y - y.mean()) ** 2).sum()

def aicc(rss, n, k):
    return n * np.log(rss / n) + n * np.log(2 * np.pi) + n * (n + k) / (n - k - 2)

for p in ["initial", "final", "change"]:
    y, x = z(m[f"y_{p}"]), z(m[f"x_{p}"])
    n = len(y); X = np.column_stack([np.ones(n), x])
    H = X @ np.linalg.inv(X.T @ X) @ X.T         # light alone: least squares
    best = None
    for bw in range(10, n + 1):                  # place alone: AICc over every bandwidth
        band = srt[:, bw - 1] * 1.0000001
        w = np.where(d < band[:, None], (1 - (d / band[:, None]) ** 2) ** 2, 0)
        S = w / w.sum(axis=1, keepdims=True)
        yhat = S @ y; a = aicc(((y - yhat) ** 2).sum(), n, np.trace(S))
        if best is None or a < best[0]:
            best = (a, bw, loo_r2(y, yhat, np.diag(S)))
    print(f"{p:8s} light alone {loo_r2(y, H @ y, np.diag(H)):.3f}   "
          f"place alone {best[2]:.3f} ({best[1]} neighbours)")
`],
    map: [L('Your own map', 'Su propio mapa'), HEAD + `import numpy as np, pandas as pd

m = pd.read_csv("municipalities.csv")

# a pandas Series indexed by geo_id also works, in any order
s = m.set_index("geo_id").x_change
show_map(s.sort_values(), "Change in log light, 2012 to 2024")
print(s.describe().round(2))
`]
  };
  const PRELUDE = `
import io, base64, json, js
import warnings
import matplotlib
matplotlib.use("Agg")
warnings.filterwarnings("ignore", category=matplotlib.MatplotlibDeprecationWarning)
import matplotlib.pyplot as plt
import pandas as pd

def _n4s_figures():
    out = []
    for n in plt.get_fignums():
        b = io.BytesIO(); plt.figure(n).savefig(b, format="png", dpi=110, bbox_inches="tight")
        out.append(base64.b64encode(b.getvalue()).decode())
    plt.close("all")
    return json.dumps(out)

def show_map(values, title=""):
    """Draw 343 values (in the order of municipalities.csv), or a Series indexed by geo_id, on the map."""
    s = values if isinstance(values, pd.Series) else pd.Series(list(values))
    if not s.index.astype(str).str.startswith("BO-").all():
        ids = pd.read_csv("municipalities.csv", usecols=["geo_id"]).geo_id
        if len(s) != len(ids):
            raise ValueError("show_map needs 343 values, or a pandas Series indexed by geo_id")
        s = pd.Series(s.to_numpy(), index=ids)
    js.n4sShowMap(json.dumps({"title": str(title), "ids": [str(i) for i in s.index],
                              "values": [None if pd.isna(v) else float(v) for v in s]}))
`;

  // ---------- editor: a textarea over highlighted code
  const ta = $('#sbCode'), hl = $('#sbHl'), out = $('#sbOut'), st = $('#sbStatus');
  const paint = () => {
    const ls = N4SCode.lines(ta.value, 'py'); hl.innerHTML = ls.map((l, i) => `<span class="l" data-n="${i + 1}">${l || ' '}\n</span>`).join('');
    // the textarea covers exactly the highlighted text, so both scroll together inside the frame
    ta.style.width = hl.scrollWidth + 'px'; ta.style.height = hl.scrollHeight + 'px';
  };
  ta.addEventListener('input', paint);
  ta.addEventListener('keydown', e => {
    if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); const s = ta.selectionStart; ta.setRangeText('    ', s, ta.selectionEnd, 'end'); paint(); }
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); run(); }
  });
  const sel = $('#sbEx');
  sel.innerHTML = Object.entries(EX).map(([k, [t]]) => `<option value="${k}">${esc(t)}</option>`).join('');
  const pick = k => { if (!EX[k]) k = 'data'; sel.value = k; ta.value = EX[k][1]; paint(); };
  sel.addEventListener('change', () => { pick(sel.value); history.replaceState(null, '', '#' + sel.value); });
  $('#sbReset').addEventListener('click', () => pick(sel.value));
  pick(location.hash.slice(1));

  // ---------- the map that show_map() draws on
  // its data is fetched when the map nears the screen, or on the first show_map(), not with the page
  let D = null, map = null, mapReady = null;
  const needMap = () => mapReady || (mapReady = N4S.load(() => { }, { series: false }).then(d => { D = d; map = N4S.mapView($('#sbMap'), { labels: true }); }));
  N4S.whenNear($('#sbMap'), needMap);
  window.n4sShowMap = async json => {
    await needMap();
    const o = JSON.parse(json), at = new Map(o.ids.map((id, k) => [id, o.values[k]]));
    const v = D.muni.id.map(id => { const a = at.get(id); return a == null ? NaN : a; });
    const ok = v.filter(isFinite), zero = ok.some(a => a < 0) && ok.some(a => a > 0);
    const Lr = N4SPages.layer(v, { zero, unit: o.title });
    map.setLayer(Lr); N4S.legend($('#sbLeg'), Lr); $('#sbMapT').textContent = o.title || 'show_map()';
  };

  // ---------- Pyodide, loaded on the first run
  let py = null;
  function script(src, sri) {
    return new Promise((res, rej) => { const s = document.createElement('script'); s.src = src; s.integrity = sri; s.crossOrigin = 'anonymous'; s.onload = res; s.onerror = () => rej(new Error('Pyodide could not be loaded')); document.head.appendChild(s); });
  }
  async function boot() {
    if (py) return py;
    st.textContent = L('Loading Python…', 'Cargando Python…');
    await script(PYODIDE + 'pyodide.js', PYODIDE_SRI);
    const p = await loadPyodide({ indexURL: PYODIDE });
    st.textContent = L('Loading pandas, numpy, statsmodels and matplotlib…', 'Cargando pandas, numpy, statsmodels y matplotlib…');
    await p.loadPackage(['numpy', 'pandas', 'statsmodels', 'matplotlib'], { messageCallback: () => { } });
    const csv = await fetch(N4S.asset('municipalities.csv')).then(r => r.text());
    p.FS.writeFile('municipalities.csv', csv);
    await p.runPythonAsync(PRELUDE);
    return (py = p);
  }
  let busy = false;
  async function run() {
    if (busy) return; busy = true; $('#sbRun').disabled = true;
    out.innerHTML = ''; const pre = document.createElement('pre'); out.appendChild(pre);
    const write = (s, cls) => { const sp = document.createElement('span'); if (cls) sp.className = cls; sp.textContent = s + '\n'; pre.appendChild(sp); };
    const t0 = performance.now();
    try {
      const p = await boot();
      st.textContent = L('Running…', 'Ejecutando…');
      await p.loadPackagesFromImports(ta.value, { messageCallback: () => { } });
      p.setStdout({ batched: s => write(s) }); p.setStderr({ batched: s => write(s, 'note') });
      await p.runPythonAsync(ta.value);
      JSON.parse(p.runPython('_n4s_figures()')).forEach(b64 => { const im = new Image(); im.alt = L('Figure', 'Figura'); im.src = 'data:image/png;base64,' + b64; out.appendChild(im); });
      st.textContent = L(`Done in ${N4S.fmt((performance.now() - t0) / 1000, 1)} s.`, `Listo en ${N4S.fmt((performance.now() - t0) / 1000, 1)} s.`);
    } catch (e) {
      write(String(e.message || e), 'err'); st.textContent = L('The code stopped with an error.', 'El código se detuvo con un error.');
      try { py && py.runPython('import matplotlib.pyplot as plt; plt.close("all")'); } catch (_) { }
    } finally { busy = false; $('#sbRun').disabled = false; }
  }
  $('#sbRun').addEventListener('click', run);
  window.N4SSandbox = { run, examples: EX };
})();
