"""Write the four AI notebooks of NTL4SDG, one per exhibit of the paper.

    python notebooks/build_notebooks.py                 # writes notebooks/*.ipynb (no outputs)
    NTL4SDG_BASE=$PWD/ jupyter nbconvert --to notebook --execute --inplace notebooks/fig*.ipynb

Each notebook reads the replication package from this repository on GitHub, so it runs in Google Colab with
nothing to upload. NTL4SDG_BASE points it at a local copy instead, which is how the saved outputs are produced
and tested before a push. Every notebook checks its own results against the package's tables and stops if they
disagree.
"""
from __future__ import annotations

from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent
REPO = "quarcs-lab/ntl4sdg"

INTRO = """**An AI notebook.** Each step below has a short *prompt* you can paste into an AI assistant (Gemini in Colab, or any
other) to explain the code, change it, or take it further. Run the cells in order; nothing needs installing in Colab.

Data: the replication package in [`data/clean`](https://github.com/{repo}/tree/main/data/clean) of this repository,
read straight from GitHub. Light is the VIIRS-like series of NTL4Bolivia v2.2; development is the Sustainable
Development Index of the SDG Atlas of Bolivia 2026 (SDSN Bolivia).""".format(repo=REPO)

SETUP = '''import os, re, io, urllib.request
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# The repository on GitHub; set NTL4SDG_BASE to a local clone to run offline.
BASE = os.environ.get("NTL4SDG_BASE", "https://raw.githubusercontent.com/quarcs-lab/ntl4sdg/main/")
CLEAN = BASE + "data/clean/"

def read_text(path):
    if path.startswith("http"):
        with urllib.request.urlopen(path) as r:
            return r.read().decode("utf-8")
    return open(path, encoding="utf-8").read()

# The paper's own numbers, as macros in tables/estimates.tex (written by code/03_analyze.py)
MACROS = dict(re.findall(r"\\\\newcommand\\{\\\\([A-Za-z]+)\\}\\{([^}]*)\\}", read_text(BASE + "tables/estimates.tex")))
m = pd.read_csv(CLEAN + "municipalities.csv", dtype={"geo_id": str})
PANELS = {"initial": "Panel A: 2012", "final": "Panel B: 2024", "change": "Panel C: change, 2012 to 2024"}
print(len(m), "municipalities;", len(MACROS), "macros from the paper")'''

BOUNDARY = '''import geopandas as gpd
# The 343 municipal boundaries, from the GeoDevelopment Observatory of Bolivia at the commit the paper pins
GDO = "https://raw.githubusercontent.com/quarcs-lab/gdo4bolivia/cafe64edd3c73fbe67f625cd71fc2cd316a7f5d7/geo/boundaries/"
muni = gpd.read_file(GDO + "map343.geojson")
dept = gpd.read_file(GDO + "department.geojson")
print(len(muni), "municipalities,", len(dept), "departments")'''


def md(s):
    return nbf.v4.new_markdown_cell(s)


def code(s):
    return nbf.v4.new_code_cell(s)


def prompt(s):
    return md(f"> **Prompt for your AI assistant:** *{s}*")


def notebook(title, lede, cells, name):
    nb = nbf.v4.new_notebook()
    badge = (f"[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)]"
             f"(https://colab.research.google.com/github/{REPO}/blob/main/notebooks/{name})")
    nb.cells = [md(f"# {title}\n\n{badge}\n\n{lede}\n\n{INTRO}"), code(SETUP)] + cells
    nb.metadata = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                   "language_info": {"name": "python"}}
    nbf.write(nb, HERE / name)


OLS_FUNCS = '''from scipy import stats

def ols(y, x, coords=None, cutoff_km=None):
    """y on a constant and x. HC1 errors, or Conley (1999) errors with Bartlett weights when coords are given."""
    y, x = np.asarray(y, float), np.asarray(x, float)
    n = y.size
    X = np.column_stack([np.ones(n), x])
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    e = y - X @ b
    s = X * e[:, None]                       # the scores x_i e_i
    if coords is None:
        meat = s.T @ s                       # HC1
    else:                                    # Conley: weight every pair by 1 - d/cutoff within the cutoff
        c = np.asarray(coords, float)
        d = np.sqrt(((c[:, None, :] - c[None, :, :]) ** 2).sum(-1)) / 1000.0
        meat = s.T @ np.clip(1 - d / cutoff_km, 0, None) @ s
    cov = XtX_inv @ meat @ XtX_inv * n / (n - 2)
    r2 = 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))
    return dict(a=b[0], b=b[1], se_b=np.sqrt(cov[1, 1]), cov=cov, r2=r2, df=n - 2)'''


def fig3():
    cells = [
        md("## 1. The estimator\n\nOrdinary least squares of the index on log light, with two kinds of standard error: "
           "HC1 (robust to unequal variance) and Conley (also robust to correlation between municipalities closer "
           "than a cutoff, 200 km in the paper)."),
        prompt("Explain, line by line, how the Conley covariance differs from the HC1 covariance in this function."),
        code(OLS_FUNCS),
        md("## 2. Fit the three panels\n\nThe outcome `y_<panel>` is the index (points, 0 to 100) or its change; the "
           "regressor `x_<panel>` is ln(light + 0.001) or its change. Coordinates `u`, `v` are metres in UTM zone 20S."),
        prompt("Add a column with the 95 percent confidence interval of each slope, using the Conley error."),
        code('''coords = m[["u", "v"]].to_numpy()
rows = []
for p in PANELS:
    hc1 = ols(m[f"y_{p}"], m[f"x_{p}"])
    con = ols(m[f"y_{p}"], m[f"x_{p}"], coords, 200)
    rows.append(dict(panel=p, slope=con["b"], se_hc1=hc1["se_b"], se_conley200=con["se_b"], r2=con["r2"]))
res = pd.DataFrame(rows).set_index("panel")
res.round(3)'''),
        md("## 3. Check against the paper\n\nThe same numbers are in the replication package (`ols_fits.csv`) and in "
           "the paper's macros. The cell stops with an error if any of them disagree."),
        code('''pkg = pd.read_csv(CLEAN + "ols_fits.csv").query("arm == 'baseline'").set_index("panel")
for p in PANELS:
    assert np.isclose(res.loc[p, "slope"], pkg.loc[p, "b"], rtol=1e-9)
    assert np.isclose(res.loc[p, "se_hc1"], pkg.loc[p, "se_b"], rtol=1e-9)
    assert np.isclose(res.loc[p, "se_conley200"], pkg.loc[p, "se_b_conley200"], rtol=1e-9)
for p, k in [("initial", "betaOlsInitial"), ("final", "betaOlsFinal"), ("change", "betaOlsChange")]:
    assert f"{res.loc[p, 'slope']:.2f}" == MACROS[k], (p, MACROS[k])
    print(f"{PANELS[p]:32s} slope {res.loc[p, 'slope']:.3f}   paper: {MACROS[k]}")
print("All slopes and standard errors match the replication package.")'''),
        md("## 4. Draw Figure 3\n\nPoints, the fitted line and its 95 percent band from the Conley covariance, as in "
           "the paper."),
        prompt("Colour the points by department and add a legend outside the plot."),
        code('''fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))
for ax, p in zip(axes, PANELS):
    x, y = m[f"x_{p}"].to_numpy(), m[f"y_{p}"].to_numpy()
    f = ols(y, x, coords, 200)
    g = np.linspace(x.min(), x.max(), 100)
    G = np.column_stack([np.ones_like(g), g])
    yhat = G @ np.array([f["a"], f["b"]])
    se = np.sqrt(np.einsum("ij,jk,ik->i", G, f["cov"], G))
    t = stats.t.ppf(0.975, f["df"])
    ax.fill_between(g, yhat - t * se, yhat + t * se, color="#c4570d", alpha=0.18, lw=0)
    ax.scatter(x, y, s=8, color="#3b528b", alpha=0.55, lw=0)
    ax.plot(g, yhat, color="#c4570d", lw=1.6)
    ax.set_title(PANELS[p], loc="left", fontsize=10)
    ax.text(0.03, 0.96, f"slope = {f['b']:.2f},  R² = {f['r2']:.2f}", transform=ax.transAxes, va="top", fontsize=9)
axes[0].set_ylabel("Sustainable Development Index (points)")
for ax in axes[:2]:
    ax.set_xlabel("ln(light + 0.001)")
axes[2].set_xlabel("change in ln(light + 0.001)")
axes[2].axhline(0, color="0.7", lw=0.6); axes[2].axvline(0, color="0.7", lw=0.6)
plt.tight_layout()
plt.show()'''),
        md("**Reading it.** Brighter municipalities are more developed in 2012 and in 2024, but the change in light "
           "says much less about the change in development: the slope and R² of Panel C are far smaller."),
        prompt("Re-run the fit with the cutoff at 100 km and at 300 km. How much do the Conley errors move?"),
    ]
    notebook("Figure 3: light alone (ordinary least squares)",
             "Re-estimates the average relationship between nighttime light and the Sustainable Development Index "
             "in the 343 municipalities of Bolivia, and redraws Figure 3 of the paper.", cells, "fig3_ols.ipynb")


def fig4():
    cells = [
        md("## 1. Why out of sample?\n\nA model that smooths the index over neighbours can fit each municipality with "
           "its own value. The paper therefore judges every model by its **leave-one-out R²**: each municipality is "
           "predicted by a fit that did not see it. For a linear smoother ŷ = Hy this needs no refit: the left-out "
           "residual is eᵢ / (1 − hᵢᵢ)."),
        prompt("Show with a small simulated example that e_i / (1 - h_ii) equals the residual of a refit without i."),
        code('''def loo_r2(y, yhat, h):
    e = (y - yhat) / (1 - h)
    return 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))

def standardize(v):
    v = np.asarray(v, float)
    return (v - v.mean()) / v.std()

coords = m[["u", "v"]].to_numpy()
D = np.sqrt(((coords[:, None, :] - coords[None, :, :]) ** 2).sum(-1))
Dsort = np.sort(D, axis=1)'''),
        md("## 2. Light alone and place alone\n\n*Light alone* is the regression of Figure 3. *Place alone* predicts each "
           "municipality by the kernel-weighted mean of the index around it (an adaptive bisquare kernel over its k "
           "nearest neighbours), with k chosen by AICc, searched over every k from 10 to 343."),
        prompt("Plot the AICc of place alone against the number of neighbours k, and mark the minimum."),
        code('''def light_alone(y, x):
    y = standardize(y); X = np.column_stack([np.ones(y.size), standardize(x)])
    H = X @ np.linalg.inv(X.T @ X) @ X.T
    yhat = H @ y
    return 1 - ((y - yhat) @ (y - yhat)) / (y @ y), loo_r2(y, yhat, np.diag(H))

def place_alone(y, bw_min=10):
    y = standardize(y); n = y.size; best = None
    for bw in range(bw_min, n + 1):
        band = Dsort[:, bw - 1] * 1.0000001
        W = (1 - (D / band[:, None]) ** 2) ** 2
        W[D >= band[:, None]] = 0
        S = W / W.sum(1, keepdims=True)
        yhat = S @ y; k = np.trace(S); rss = (y - yhat) @ (y - yhat)
        aicc = n * np.log(rss / n) + n * np.log(2 * np.pi) + n * (n + k) / (n - k - 2)
        if best is None or aicc < best[0]:
            best = (aicc, bw, 1 - rss / (y @ y), loo_r2(y, yhat, np.diag(S)))
    return best[1:]

rows = []
for p in PANELS:
    r2, loo = light_alone(m[f"y_{p}"], m[f"x_{p}"])
    bw, r2p, loop = place_alone(m[f"y_{p}"])
    rows.append(dict(panel=p, light_r2=r2, light_loo=loo, place_bw=bw, place_r2=r2p, place_loo=loop))
mine = pd.DataFrame(rows).set_index("panel")
mine.round(3)'''),
        md("## 3. Check, and add the two models that combine place and light\n\n*Place and light, one slope* adds "
           "light to the local mean with a single national slope; *place and light, varying slope* is the "
           "multiscale GWR of Figures 5 and 6. Their fits take longer, so this notebook reads them from the package."),
        code('''ols_f = pd.read_csv(CLEAN + "ols_fits.csv").query("arm == 'baseline'").set_index("panel")
place = pd.read_csv(CLEAN + "place_fits.csv").set_index("panel")
mgwr = pd.read_csv(CLEAN + "mgwr_fits.csv").query("arm == 'baseline'").set_index("panel")
for p in PANELS:
    assert np.isclose(mine.loc[p, "light_r2"], ols_f.loc[p, "r2"], rtol=1e-8)
    assert np.isclose(mine.loc[p, "light_loo"], mgwr.loc[p, "loo_r2_ols"], rtol=1e-8)
    assert mine.loc[p, "place_bw"] == place.loc[p, "bw_place"]
    assert np.isclose(mine.loc[p, "place_loo"], place.loc[p, "loo_r2_place"], rtol=1e-8)
print("Light alone and place alone match the replication package.")
models = {"Light alone": mgwr["loo_r2_ols"], "Place alone": place["loo_r2_place"],
          "Place and light, one slope": place["loo_r2_mixed"], "Place and light, varying slope": mgwr["loo_r2_mgwr"]}
table = pd.DataFrame(models).loc[list(PANELS)]
table.round(3)'''),
        md("## 4. Draw Panel B of Figure 4\n\nThe out-of-sample fit of the four models in each panel. (Panel A of the "
           "paper's figure shows the slopes of light in the models that have one.)"),
        prompt("Turn this into a grouped bar chart with one group per model and one bar per panel."),
        code('''fig, ax = plt.subplots(figsize=(8, 4))
colors = ["#e8a400", "#8c94a6", "#21918c", "#3b528b"]
yy = np.arange(len(PANELS))
for j, (name, col) in enumerate(zip(table.columns, colors)):
    ax.scatter(table[name], yy + (j - 1.5) * 0.14, s=40, color=col, label=name, zorder=3)
ax.set_yticks(yy, [PANELS[p] for p in PANELS]); ax.invert_yaxis()
ax.set_xlabel("Leave-one-out R²"); ax.axvline(0, color="0.7", lw=0.6)
ax.grid(axis="x", color="0.92"); ax.legend(frameon=False, loc="lower right", fontsize=8)
plt.tight_layout(); plt.show()'''),
        md("**Reading it.** Place predicts the index at least as well as light. Light adds to place in levels, but "
           "in change no model predicts much."),
        prompt("Which municipalities does place alone predict worst in 2024? List the ten largest left-out errors."),
    ]
    notebook("Figure 4: four models, judged out of sample",
             "Compares light alone, place alone, and place and light together by how well each predicts "
             "municipalities it has not seen, and redraws Figure 4 of the paper.", cells, "fig4_compare.ipynb")


def fig56():
    cells = [
        md("## 1. The local slopes\n\nThe multiscale geographically weighted regression (MGWR) lets the slope of "
           "light vary from place to place, each coefficient with its own bandwidth. The package holds its local "
           "estimates, one row per municipality and panel."),
        code('''loc = pd.read_csv(CLEAN + "mgwr_local.csv", dtype={"geo_id": str})
fits = pd.read_csv(CLEAN + "mgwr_fits.csv").query("arm == 'baseline'").set_index("panel")
fits[["bw_intercept", "bw_slope", "b1_min", "b1_median", "b1_max", "n_sig_pos", "n_sig_neg", "loo_r2_mgwr"]].round(3)'''),
        md("## 2. Maps\n\nThe boundaries come from the GeoDevelopment Observatory of Bolivia, at the commit the paper "
           "pins."),
        code(BOUNDARY),
        md("### Figure 5: the slope of light, in index points per log point of light\n\nMunicipalities where the "
           "slope is not significant (at the corrected level of the paper) are grey."),
        prompt("Classify the slopes into five Fisher-Jenks classes with mapclassify and redraw the maps."),
        code('''def map_panels(col, title, cmap="viridis", sig_col=None):
    fig, axes = plt.subplots(1, 3, figsize=(14, 5.2))
    vals = loc[col]
    vmin, vmax = vals.quantile(0.02), vals.quantile(0.98)
    for ax, p in zip(axes, PANELS):
        g = muni.merge(loc[loc.panel == p], on="geo_id")
        if sig_col is not None:
            ns = g[~g[sig_col]]
            if len(ns):
                ns.plot(ax=ax, color="#d9d9d9", edgecolor="white", lw=0.1)
            g = g[g[sig_col]]
        if len(g):
            g.plot(column=col, ax=ax, cmap=cmap, vmin=vmin, vmax=vmax, edgecolor="white", lw=0.1)
        dept.boundary.plot(ax=ax, color="0.25", lw=0.4)
        ax.set_axis_off(); ax.set_title(PANELS[p], loc="left", fontsize=10)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin, vmax))
    fig.colorbar(sm, ax=axes, shrink=0.6, label=title)
    plt.show()

map_panels("b1_original", "local slope of light", sig_col="significant")'''),
        md("### Figure 6: what light adds to place, municipality by municipality\n\nThe local R² of the model with "
           "light minus the local R² of place alone."),
        code('''map_panels("local_r2_gain", "gain in local R² from light", cmap="magma")'''),
        md("## 3. Optional: refit the model yourself\n\nThis re-estimates Panel A with the `mgwr` package. It takes a "
           "few minutes in Colab. The bandwidths should match the table above."),
        prompt("Explain what the two bandwidths mean, and why the slope's bandwidth is much wider than the intercept's."),
        code('''RUN_MGWR = False   # set to True to refit (a few minutes)
if RUN_MGWR:
    import subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "mgwr==2.2.1"], check=True)
    from mgwr.sel_bw import Sel_BW
    from mgwr.gwr import MGWR
    z = lambda v: ((v - v.mean()) / v.std()).to_numpy().reshape(-1, 1)
    coords = m[["u", "v"]].to_numpy()
    y, X = z(m["y_initial"]), z(m["x_initial"])
    sel = Sel_BW(coords, y, X, multi=True, kernel="bisquare", fixed=False)
    bw = sel.search(criterion="AICc", search_method="golden_section", multi_bw_min=[10])
    print("bandwidths:", bw, "  paper:", fits.loc["initial", ["bw_intercept", "bw_slope"]].tolist())'''),
    ]
    notebook("Figures 5 and 6: the varying slope (MGWR)",
             "Maps where the relationship between light and development is stronger or weaker, from the multiscale "
             "geographically weighted regression of the paper, and redraws Figures 5 and 6.", cells,
             "fig5_6_mgwr_slope.ipynb")


def fig78():
    cells = [
        md("## 1. Light and each goal\n\nThe Sustainable Development Index averages 15 goal indices (the Atlas reports "
           "no municipal index for SDG 12 or SDG 14). The paper repeats light alone, place alone and the varying "
           "slope for each one. Slopes are standardized, so goals measured on different scales compare."),
        code('''gf = pd.read_csv(CLEAN + "goal_fits.csv", dtype={"indicator": str})
gl = pd.read_csv(CLEAN + "goal_local.csv", dtype={"indicator": str, "geo_id": str})
gf.query("panel == 'initial'")[["indicator", "label", "b_ols_std", "ci_lo_ols_std", "ci_hi_ols_std", "r2_ols", "loo_r2_place", "loo_r2_mgwr"]].round(3)'''),
        md("## 2. Check one goal by hand\n\nRe-estimate the standardized OLS slope of SDG 7 (energy) in 2012 and "
           "compare it with the package."),
        prompt("Repeat the check for every goal and panel in a loop, and report the largest difference."),
        code('''z = lambda v: (v - v.mean()) / v.std()
y, x = z(m["y_sdg07_initial"]), z(m["x_initial"])
b = np.cov(x, y, bias=True)[0, 1] / x.var(ddof=0)
pkg = gf.query("indicator == '07' and panel == 'initial'")["b_ols_std"].item()
assert np.isclose(b, pkg, rtol=1e-8), (b, pkg)
print(f"SDG 7, 2012: standardized slope {b:.3f} (package {pkg:.3f})")'''),
        md("## 3. Figure 7: how well each model predicts each goal\n\nThe leave-one-out R² of light alone, place "
           "alone, and place and light with a varying slope, for the total index and each goal, in every panel. The "
           "bar from place alone to the varying-slope model is what light adds beyond place."),
        prompt("Sort the goals by what light adds beyond place in 2012, instead of by the paper's order."),
        code('''order = gf.query("panel == 'initial'")["indicator"].tolist()          # the paper's order: total, then goals
labels = gf.query("panel == 'initial'").set_index("indicator").loc[order, "label"]
ys = -np.array([0] + [i + 0.6 for i in range(1, len(order))])
fig, axes = plt.subplots(1, 3, figsize=(13, 6.5), sharey=True)
for ax, p in zip(axes, PANELS):
    d = gf[gf.panel == p].set_index("indicator").loc[order]
    ax.hlines(ys, d["loo_r2_place"], d["loo_r2_mgwr"], color="#3b528b", alpha=0.35, lw=5)
    ax.scatter(d["loo_r2_place"], ys, color="#8c94a6", s=22, label="place alone", zorder=3)
    ax.scatter(d["loo_r2_mgwr"], ys, color="#3b528b", s=26, label="place and light, varying slope", zorder=4)
    ax.scatter(d["loo_r2_ols"], ys, color="#e8a400", marker="D", s=20, label="light alone", zorder=5)
    ax.axvline(0, color="0.7", lw=0.6); ax.set_xlim(-0.05, 1)
    ax.set_title(PANELS[p], loc="left", fontsize=10)
axes[0].set_yticks(ys, labels, fontsize=8)
axes[1].set_xlabel("R² with each municipality left out of its own fit")
axes[0].legend(frameon=False, fontsize=8, loc="lower right")
plt.tight_layout(); plt.show()'''),
        md("## 4. Figure 8: the slope of light, goal by goal\n\nFor each indicator, the standardized slope of light "
           "alone with its 95 percent interval (filled when significant at 5 percent, open when not), and above it "
           "the range of the local standardized slopes of the varying-slope model, with a dot at their median."),
        prompt("Which goals have local slopes of both signs? List them for each panel."),
        code('''fig, axes = plt.subplots(1, 3, figsize=(13, 6.5), sharey=True, sharex=True)
for ax, p in zip(axes, PANELS):
    d = gf[gf.panel == p].set_index("indicator").loc[order]
    ax.hlines(ys + 0.18, d["b1_std_min"], d["b1_std_max"], color="#b9c3dd", lw=3)
    ax.scatter(d["b1_std_median"], ys + 0.18, color="#3b528b", s=14, zorder=3)
    ax.hlines(ys - 0.18, d["ci_lo_ols_std"], d["ci_hi_ols_std"], color="#c4570d", lw=1)
    sig = d["p_ols_conley"] < 0.05
    ax.scatter(d["b_ols_std"], ys - 0.18, s=18, zorder=4, edgecolor="#c4570d",
               facecolor=np.where(sig, "#c4570d", "white"))
    ax.axvline(0, color="0.4", lw=0.6); ax.set_title(PANELS[p], loc="left", fontsize=10)
axes[0].set_yticks(ys, labels, fontsize=8)
axes[1].set_xlabel("standardized slope on light (SD of the index per SD of light)")
plt.tight_layout(); plt.show()'''),
        md("**Reading it.** Light tracks some goals (poverty, cities, energy) far better than the total index, and "
           "for a few goals brighter municipalities score lower."),
        prompt("Map the local slope of the goal with the most negative standardized slope."),
    ]
    notebook("Figures 7 and 8: the 15 goal indices",
             "Repeats the analysis goal by goal: how well light tracks each of the 15 goal indices behind the "
             "Sustainable Development Index, and where its slope is significant.", cells, "fig7_8_goals.ipynb")


if __name__ == "__main__":
    fig3(); fig4(); fig56(); fig78()
    print("wrote", ", ".join(sorted(p.name for p in HERE.glob("*.ipynb"))))
