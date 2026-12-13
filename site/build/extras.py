"""The site's pages beyond the paper: Atlas indicators, light statistics and departments.

    python site/build/extras.py            fit what changed, reuse the rest (a fit is keyed by its inputs)
    python site/build/extras.py --all      refit every indicator (about 10 minutes on 20 cores)

Reads data/clean/municipalities.csv (light, coordinates, the paper's sample), data/raw/sdg_goals/ (the 15 goal
indices of the Atlas and the indicators behind them, with their metadata) and data/raw/ntl_viirs.csv (NTL4Bolivia
v2.2). Writes into site/data/:

  indicators.json         every goal index and indicator: names in English and Spanish, unit, direction, and the
                          fits of 2012, 2024 and the change
  ind_<name>.json         one indicator: its values and its multiscale local slopes, for the maps
  lightstats.json         twelve light statistics of NTL4Bolivia: definitions, and national summaries 2012-2024
  ls_<name>.json          one statistic for every municipality and year, 2012 to 2024
  departments.json        the nine departments: least squares of the index on light, local slopes, goal means

Every fit is goals.fit_one, the function that fits Section 4.5 of the paper: light alone (least squares with
Conley errors at 200 km), place alone, and the multiscale model with the paper's settings. A municipality with a
missing value is left out of that fit only. The 15 goal indices are fitted the same way, and the run stops unless
they equal data/clean/goal_fits.csv, so the code that fits the 81 indicators is proven on the 15 the paper reports.
"""
from __future__ import annotations

import os

# one thread per worker: the fits run side by side on every core, and a threaded math library in each worker
# would multiply the threads and stall the machine
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
import estimators as E  # noqa: E402
import goals  # noqa: E402

CLEAN, RAW, OUT = ROOT / "data" / "clean", ROOT / "data" / "raw", ROOT / "site" / "data"
PANELS = ("initial", "final", "change")
YEARS = {"initial": 2012, "final": 2024}
LS_YEARS = range(2012, 2025)
TOL = 1e-6

# statistics so skewed that their maps are classified on ln(value + 0.001), as the site maps light
LOG_STATS = {"ntl_mean", "ntl_sum", "ntl_pc_census", "ntl_pw", "n_clusters_lit"}
# twelve statistics of NTL4Bolivia v2.2 (data/ntl_viirs in GDO-Bolivia), summarized in our own words; the
# producer's full definitions are in that data package
LIGHT_STATS = {
    "ntl_mean": ("Mean light", "Luz media", "nW/cm²/sr",
                 "Mean radiance over the municipality's land, each pixel once and a dark pixel as zero.",
                 "Radiancia media sobre el territorio del municipio, cada píxel una vez y un píxel oscuro como cero."),
    "ntl_sum": ("Total light", "Luz total", "nW/cm²/sr × pixel",
                "Radiance summed over the land pixels. It grows with the municipality's size.",
                "Radiancia sumada sobre los píxeles del territorio. Crece con el tamaño del municipio."),
    "ntl_pc_census": ("Light per person", "Luz por persona", "nW/cm²/sr × pixel per person",
                      "Total light divided by the census population, interpolated between the censuses.",
                      "Luz total dividida por la población censal, interpolada entre censos."),
    "share_lit": ("Share of land lit", "Proporción del territorio iluminado", "share (0–1)",
                  "Share of land pixels brighter than 0.4 nW.",
                  "Proporción de píxeles del territorio con más de 0,4 nW."),
    "ntl_pw": ("Brightness where people live", "Brillo donde vive la gente", "nW/cm²/sr",
               "Mean radiance weighted by population (WorldPop 2024, fixed for every year), so it moves only with light.",
               "Radiancia media ponderada por población (WorldPop 2024, fija en todos los años), de modo que solo cambia con la luz."),
    "ntl_gini": ("Concentration of light (Gini)", "Concentración de la luz (Gini)", "index (0–1)",
                 "Gini coefficient of radiance across land pixels: 0 if all are equally bright, near 1 if one holds nearly all.",
                 "Coeficiente de Gini de la radiancia entre píxeles: 0 si todos brillan igual, cerca de 1 si uno concentra casi toda."),
    "ntl_theil": ("Theil index of light", "Índice de Theil de la luz", "index",
                  "Theil T index of radiance across land pixels: 0 when equal, larger when light concentrates at the top.",
                  "Índice T de Theil de la radiancia entre píxeles: 0 si es igual, mayor cuando la luz se concentra arriba."),
    "ntl_top1": ("Light in the brightest 1%", "Luz en el 1 % más brillante", "share (0–1)",
                 "Share of the municipality's light held by its brightest hundredth of land pixels.",
                 "Proporción de la luz del municipio en su centésima parte más brillante de píxeles."),
    "primacy_light": ("Light in the brightest cluster", "Luz en el núcleo más brillante", "share (0–1)",
                      "Share of lit radiance in the brightest cluster of lit pixels: 1 when there is one lit place.",
                      "Proporción de la radiancia iluminada en el núcleo más brillante: 1 cuando hay un solo lugar iluminado."),
    "moran_i": ("Spatial clustering of light", "Agrupamiento espacial de la luz", "Moran's I",
                "Moran's I of radiance among neighbouring pixels: near 1 for one compact centre, near 0 when scattered.",
                "I de Moran de la radiancia entre píxeles vecinos: cerca de 1 con un centro compacto, cerca de 0 si está dispersa."),
    "n_clusters_lit": ("Lit clusters", "Núcleos iluminados", "clusters",
                       "Number of groups of touching lit pixels: the settlements as the sensor sees them.",
                       "Número de grupos de píxeles iluminados que se tocan: los asentamientos como los ve el sensor."),
    "ntl_nldi": ("Night Light Development Index", "Índice de Desarrollo de Luz Nocturna", "index (0–1)",
                 "Elvidge et al. (2012): 0 when light is spread like people, near 1 when most people live where little light is.",
                 "Elvidge et al. (2012): 0 cuando la luz se reparte como la gente, cerca de 1 cuando casi toda vive donde hay poca luz."),
}


def r(a, nd=4):
    return [None if v is None or not np.isfinite(v) else round(float(v), nd) for v in np.asarray(a, float)]


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False))


def key(coords, y, x) -> str:
    h = hashlib.sha256()
    for a in (coords, y, x):
        h.update(np.ascontiguousarray(a, float).tobytes())
    return h.hexdigest()[:16]


def fit(coords, y, x):
    """goals.fit_one on the municipalities where y is observed; None where the fit cannot run."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            res = goals.fit_one(coords, y, x)
        except Exception as e:  # a constant or almost-constant indicator, which no regression can fit
            return {"error": f"{type(e).__name__}: {e}"[:200]}
    local = res.pop("_local")
    out = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in res.items()}
    out["_b1"], out["_sig"] = local["b1_original"], local["significant"]
    return out


def indicators(m: pd.DataFrame, refit_all: bool) -> list[dict]:
    old = {}
    if (OUT / "indicators.json").exists() and not refit_all:
        for it in json.loads((OUT / "indicators.json").read_text())["indicators"]:
            for p, f in it["fits"].items():
                old[f.get("key")] = (it["name"], p)
    meta, jobs = [], []
    for d in sorted((RAW / "sdg_goals").glob("sdg*")):
        dp = json.loads((d / "datapackage.json").read_text(encoding="utf-8"))
        df = pd.read_csv(d / f"{d.name}.csv", dtype={"geo_id": str})
        for f in dp["resources"][0]["schema"]["fields"]:
            if f["name"] in ("geo_id", "year", "mun_id"):
                continue
            desc = f["description"]
            es = re.findall(r"“([^”]+)”", desc)
            goal = int(f.get("geo:sdg") or re.search(r"\d+", d.name).group())
            is_goal = f["name"].startswith("index_")
            w = df.pivot(index="geo_id", columns="year", values=f["name"]).reindex(m.geo_id)
            vals = {"initial": w[2012].to_numpy(float), "final": w[2024].to_numpy(float)}
            vals["change"] = vals["final"] - vals["initial"]
            direction = "higher" if is_goal or "higher is better" in desc else "lower" if "lower is better" in desc else None
            meta.append(dict(name=f["name"], goal=goal, kind="goal" if is_goal else "indicator",
                             en=f["title"], es=es[-1] if es else f["title"], unit=f.get("geo:unit", ""),
                             direction=direction, values=vals))
            for p in PANELS:
                ok = np.isfinite(vals[p])
                jobs.append((f["name"], p, ok))
    coords = m[["u", "v"]].to_numpy(float)
    todo, keys = [], {}
    byname = {it["name"]: it for it in meta}
    for name, p, ok in jobs:
        y, x = byname[name]["values"][p][ok], m[f"x_{p}"].to_numpy(float)[ok]
        keys[(name, p)] = key(coords[ok], y, x)
        if keys[(name, p)] not in old or not (OUT / f"ind_{name}.json").exists():
            todo.append((name, p, ok))
    print(f"indicators: {len(meta)} series, {len(jobs)} fits, {len(todo)} to run")
    t0 = time.time()
    done = Parallel(n_jobs=-1, verbose=5)(delayed(fit)(coords[ok], byname[n]["values"][p][ok], m[f"x_{p}"].to_numpy(float)[ok])
                               for n, p, ok in todo)
    print(f"  fitted in {time.time() - t0:.0f} s")
    fresh = {(n, p): (res, ok) for (n, p, ok), res in zip(todo, done)}
    prior = {}
    for it in meta:
        if any((it["name"], p) not in fresh for p in PANELS):
            prior[it["name"]] = json.loads((OUT / f"ind_{it['name']}.json").read_text())
    out = []
    for it in meta:
        name, fits, local = it["name"], {}, {}
        for p in PANELS:
            if (name, p) in fresh:
                res, ok = fresh[(name, p)]
                b1, sig = np.full(len(m), np.nan), np.zeros(len(m), bool)
                if "error" not in res:
                    b1[ok], sig[ok] = res.pop("_b1"), res.pop("_sig")
                local[p] = {"b": r(b1, 4), "sig": [int(s) for s in sig]}
                fits[p] = dict(res, key=keys[(name, p)])
            else:
                prev = next(i for i in json.loads((OUT / "indicators.json").read_text())["indicators"] if i["name"] == name)
                fits[p], local[p] = prev["fits"][p], prior[name]["local"][p]
        vals = {k: r(v, 4) for k, v in it.pop("values").items()}
        dump(f"ind_{name}.json", {"name": name, "values": vals, "local": local})
        out.append(dict(it, fits=fits))
    return out


def check_goals(items: list[dict]) -> None:
    """The refits of the 15 goal indices must equal the paper's own (data/clean/goal_fits.csv)."""
    gf = pd.read_csv(CLEAN / "goal_fits.csv", dtype={"indicator": str})
    worst, n = 0.0, 0
    for it in items:
        if it["kind"] != "goal":
            continue
        code = f"{it['goal']:02d}"
        for p in PANELS:
            row = gf[(gf.indicator == code) & (gf.panel == p)].iloc[0]
            f = it["fits"][p]
            for k in ("b_ols", "se_ols_conley", "loo_r2_ols", "loo_r2_place", "loo_r2_mgwr", "b1_std_median"):
                worst = max(worst, abs(f[k] - row[k]) / max(1.0, abs(row[k])))
            for k in ("bw_place", "bw_intercept_mgwr", "bw_slope_mgwr", "n_sig_pos", "n_sig_neg"):
                if int(f[k]) != int(row[k]):
                    raise SystemExit(f"extras: SDG {code} {p} {k} = {f[k]}, the paper has {row[k]}")
            n += 1
    if n != 45 or worst > TOL:
        raise SystemExit(f"extras: the goal refits differ from goal_fits.csv (largest {worst:.2e}, {n} fits)")
    print(f"  the 15 goal indices equal goal_fits.csv: {n} fits, largest relative difference {worst:.1e}")


def light_stats(m: pd.DataFrame) -> dict:
    ntl = pd.read_csv(RAW / "ntl_viirs.csv", dtype={"geo_id": str})
    ntl = ntl[ntl.year.isin(LS_YEARS)]
    out = []
    for k, (en, es, unit, den, des) in LIGHT_STATS.items():
        w = ntl.pivot(index="geo_id", columns="year", values=k).reindex(m.geo_id)
        series = {str(y): r(w[y].to_numpy(float), 5) for y in LS_YEARS}
        dump(f"ls_{k}.json", {"name": k, "years": list(LS_YEARS), "values": series})
        med = [None if not np.isfinite(v) else round(float(v), 5) for v in w.median().to_numpy()]
        out.append(dict(name=k, en=en, es=es, unit=unit, def_en=den, def_es=des, median=med, log=k in LOG_STATS,
                        missing=int(w.isna().sum().max())))
    return {"source": "NTL4Bolivia v2.2 (VIIRS-like), through GDO-Bolivia data/ntl_viirs",
            "years": list(LS_YEARS), "stats": out}


def departments(m: pd.DataFrame) -> dict:
    ml = pd.read_csv(CLEAN / "mgwr_local.csv", dtype={"geo_id": str})
    goal_cols = sorted({c[2:-8] for c in m.columns if re.fullmatch(r"y_sdg\d\d_initial", c)})
    out = []
    for dept, g in m.groupby("dept_name", sort=True):
        d = dict(name=dept, n=len(g), fits={}, goals={})
        for p in PANELS:
            o = E.ols_hc1(g[f"y_{p}"], g[f"x_{p}"])
            loc = ml[(ml.panel == p) & ml.geo_id.isin(g.geo_id)].b1_original
            d["fits"][p] = dict(b=round(float(o.params.iloc[1]), 6), se=round(float(o.bse.iloc[1]), 6),
                                r2=round(float(o.r2), 6), local_min=round(float(loc.min()), 6),
                                local_median=round(float(loc.median()), 6), local_max=round(float(loc.max()), 6))
        for gc in goal_cols:
            d["goals"][gc[3:]] = {p: [round(float(g[f"y_{gc}_{p}"].mean()), 4), round(float(m[f"y_{gc}_{p}"].mean()), 4)]
                                  for p in ("initial", "final")}
        out.append(d)
    return {"note": "Least squares with HC1 errors within each department; local slopes from data/clean/mgwr_local.csv; "
                    "goal means are unweighted means over municipalities, beside the national mean.",
            "departments": out}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true", help="refit every indicator")
    a = ap.parse_args()
    m = pd.read_csv(CLEAN / "municipalities.csv", dtype={"geo_id": str}).sort_values("geo_id").reset_index(drop=True)
    items = indicators(m, a.all)
    check_goals(items)
    dump("indicators.json", {"note": "Fits by goals.fit_one (Section 4.5 of the paper), on the municipalities with "
                                     "data; the order of every array is that of muni.json.", "indicators": items})
    dump("lightstats.json", light_stats(m))
    dump("departments.json", departments(m))
    errs = [(i["name"], p) for i in items for p, f in i["fits"].items() if "error" in f]
    print(f"indicators.json: {len(items)} series; fits that could not run: {errs or 'none'}")


if __name__ == "__main__":
    main()
