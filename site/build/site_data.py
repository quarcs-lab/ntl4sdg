"""Write the data files of the NTL4SDG site from this repository's data.

    python code/tools/fetch_gdo.py          # once: the raw inputs (boundaries, light, rasters)
    python site/build/site_data.py          # writes site/data/
    node site/build/topo.mjs                # site/data/geo.json -> site/data/geo.topo.json

Every number the site shows comes from here: data/clean (the replication package), tables/estimates.tex
(the paper's macros, parsed, never retyped) and data/raw (boundaries, light series, night rasters).
Nothing is typed by hand.
"""
from __future__ import annotations

import io
import json
import re
import shutil
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
import rasterio.mask  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from PIL import Image  # noqa: E402
from rasterio.features import geometry_mask  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "site" / "data"
CLEAN, RAW = ROOT / "data" / "clean", ROOT / "data" / "raw"

GOALS = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "13", "15", "16", "17"]
IND = ["total"] + GOALS
PANELS = ["initial", "final", "change"]
YEAR0, YEAR1 = 2012, 2024          # the site shows light for 2012-2024 only
# The nine department capitals, labelled on the night images at their light peak.
CAPITALS = [("Sucre", "Chuquisaca"), ("Nuestra Señora de La Paz", "La Paz"), ("Cochabamba", "Cochabamba"),
            ("Oruro", "Oruro"), ("Potosí", "Potosí"), ("Tarija", "Tarija"),
            ("Santa Cruz de la Sierra", "Santa Cruz"), ("Trinidad", "Beni"), ("Cobija", "Pando")]


def r(a, nd=4):
    """Round to nd significant digits; NaN -> None."""
    return [None if not np.isfinite(v) else float(f"{v:.{nd}g}") for v in np.asarray(a, dtype=float)]


def dump(name, obj, compact=True):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":") if compact else None))


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    # estimates.tex -> estimates.json (parsed, never retyped)
    tex = (ROOT / "tables" / "estimates.tex").read_text(encoding="utf-8")
    est = dict(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{([^}]*)\}", tex))
    (OUT / "estimates.json").write_text(json.dumps(est, ensure_ascii=False))

    m = pd.read_csv(CLEAN / "municipalities.csv", dtype={"geo_id": str})
    assert len(m) == 343 == int(est["nMuni"]), len(m)
    m = m.sort_values("geo_id").reset_index(drop=True)
    order = {g: i for i, g in enumerate(m.geo_id)}

    geo = gpd.read_file(RAW / "map343.geojson")
    dep = gpd.read_file(RAW / "department.geojson")
    assert len(geo) == 343 and set(geo.geo_id) == set(m.geo_id)
    geo["i"] = geo.geo_id.map(order)
    geo = geo.sort_values("i")
    pts = geo.to_crs(32720).representative_point().to_crs(4326)

    # the light series, 2012-2024, plain mean radiance
    ntl = pd.read_csv(RAW / "ntl_viirs.csv", dtype={"geo_id": str}, usecols=["geo_id", "year", "ntl_mean"])
    ntl = ntl[ntl.geo_id.isin(order) & ntl.year.between(YEAR0, YEAR1)]
    for y in (YEAR0, YEAR1):        # the paper's own light equals the raw plain mean
        s = ntl[ntl.year == y].set_index("geo_id").ntl_mean.reindex(m.geo_id)
        assert np.allclose(s.values, m[f"ntl_{y}"].values, rtol=1e-3, atol=1e-6)
    wide = ntl.pivot(index="geo_id", columns="year", values="ntl_mean").reindex(m.geo_id)
    dump("series.json", {"years": [int(y) for y in wide.columns], "v": [r(row, 4) for row in wide.values]})

    muni = {
        "n": 343,
        "id": m.geo_id.tolist(), "name": m.name.tolist(), "dept": m.dept_name.tolist(),
        "lon": r(pts.x.values, 7), "lat": r(pts.y.values, 7),
        "ntl": {"2012": r(m.ntl_2012.values, 5), "2024": r(m.ntl_2024.values, 5)},
        "x": {p: r(m[f"x_{p}"].values, 6) for p in PANELS},
        "y": {}, "local": {},
    }
    for ind in IND:
        a, b = ("ids_2012", "ids_2024") if ind == "total" else (f"sdg{ind}_2012", f"sdg{ind}_2024")
        muni["y"][ind] = {"2012": r(m[a].values, 4), "2024": r(m[b].values, 4)}
    ml = pd.read_csv(CLEAN / "mgwr_local.csv", dtype={"geo_id": str})
    gl = pd.read_csv(CLEAN / "goal_local.csv", dtype={"geo_id": str, "indicator": str})
    assert len(ml) == 3 * 343 and len(gl) == 16 * 3 * 343
    for ind in IND:
        muni["local"][ind] = {}
        for p in PANELS:
            g = gl[(gl.indicator == ind) & (gl.panel == p)].set_index("geo_id").reindex(m.geo_id)
            d = {"b": r(g.b1_original.values, 4), "sig": [int(bool(v)) for v in g.significant.values]}
            if ind == "total":
                t = ml[ml.panel == p].set_index("geo_id").reindex(m.geo_id)
                assert np.allclose(t.b1_original.values, g.b1_original.values)
                d["gain"] = r(t.local_r2_gain.values, 3)
            muni["local"][ind][p] = d
    dump("muni.json", muni)

    def recs(df):
        return json.loads(df.to_json(orient="records", double_precision=6))
    fits = {
        "ols": recs(pd.read_csv(CLEAN / "ols_fits.csv")),
        "mgwr": recs(pd.read_csv(CLEAN / "mgwr_fits.csv")),
        "place": recs(pd.read_csv(CLEAN / "place_fits.csv")),
        "goals": recs(pd.read_csv(CLEAN / "goal_fits.csv", dtype={"indicator": str})),
        "files": [{"name": p.name, "bytes": p.stat().st_size} for p in sorted(CLEAN.iterdir())
                  if p.suffix in (".csv", ".parquet")],
    }
    dump("fits.json", fits)

    # the tutorials' inputs at full precision: UTM 20S points in kilometres and the variables the paper fits,
    # in the order of muni.json, so the browser estimators in learn.js reproduce the package exactly
    learn = {"note": "UTM 20S coordinates in km and the paper's variables, from data/clean/municipalities.csv.",
             "u": [round(v / 1000, 6) for v in m.u], "v": [round(v / 1000, 6) for v in m.v],
             "x": {p: [float(v) for v in m[f"x_{p}"]] for p in ("initial", "final", "change")},
             "y": {p: [float(v) for v in m[f"y_{p}"]] for p in ("initial", "final", "change")}}
    dump("learn.json", learn)
    # the sandbox reads the replication file itself, served beside the page
    shutil.copy2(CLEAN / "municipalities.csv", OUT / "municipalities.csv")
    ols = {f["panel"]: f["b"] for f in fits["ols"] if f["arm"] == "baseline"}
    for p, k in [("initial", "betaOlsInitial"), ("final", "betaOlsFinal"), ("change", "betaOlsChange")]:
        assert f"{ols[p]:.2f}" == est[k], (p, ols[p], est[k])

    # boundaries, simplified for the web (700 m municipalities, 900 m departments, in UTM 20S)
    def simple(gdf, tol, keep):
        s = gdf.to_crs(32720)
        s["geometry"] = s.geometry.simplify(tol, preserve_topology=True)
        fc = json.loads(s.to_crs(4326)[keep + ["geometry"]].to_json(drop_id=True))

        def rnd(c):
            return [round(c[0], 3), round(c[1], 3)] if isinstance(c[0], (int, float)) else [rnd(x) for x in c]
        for f in fc["features"]:
            f["geometry"]["coordinates"] = rnd(f["geometry"]["coordinates"])
        return fc
    nation = dep.to_crs(32720).union_all().buffer(0)
    gn = json.loads(gpd.GeoSeries([nation], crs=32720).simplify(900).to_crs(4326).to_json(drop_id=True))
    dump("geo.json", {"muni": simple(geo, 700, ["i", "geo_id"]), "dept": simple(dep, 900, ["name"]), "nation": gn})

    # night rasters: 3 x 3 blocks keep their brightest pixel; log stretch between the paper's floor and top
    floor, top = float(est["ntlFloor"]), float(est["ntlTop"])
    ramp = LinearSegmentedColormap.from_list("ntl", [(0, "#b24210"), (0.25, "#e47018"), (0.5, "#faa82c"),
                                                     (0.75, "#ffde8a"), (1, "#fffff5")])
    nat4326 = gpd.GeoSeries([nation], crs=32720).to_crs(4326)
    meta = {}
    for y in (YEAR0, YEAR1):
        with rasterio.open(RAW / f"ntl_viirslike_bolivia_{y}.tif") as src:
            k = 3
            full = src.read(1).astype("float32")
            h, w = full.shape[0] // k, full.shape[1] // k
            arr = full[:h * k, :w * k].reshape(h, k, w, k).max(axis=(1, 3))
            tr = src.transform * src.transform.scale(k, k)
            mask = geometry_mask(nat4326.geometry, out_shape=(h, w), transform=tr, invert=True)
            b = rasterio.transform.array_bounds(h, w, tr)
            a = np.where(mask, arr, np.nan).astype("float32")
        v = np.clip((np.log(np.maximum(a, floor)) - np.log(floor)) / (np.log(top) - np.log(floor)), 0, 1)
        rgba = ramp(v)
        lit = np.isfinite(a) & (a >= floor)
        rgba[..., 3] = np.where(lit, 0.35 + 0.65 * np.sqrt(v), 0)
        # the image matplotlib draws, stored as lossless WebP: the same pixels at about a third of the PNG's bytes
        buf = io.BytesIO(); plt.imsave(buf, rgba, format="png"); buf.seek(0)
        Image.open(buf).save(OUT / f"night_{y}.webp", "WEBP", lossless=True, quality=100, method=6)
        meta[str(y)] = {"lit_px": int(lit.sum())}
    meta["bounds"] = list(b)
    meta["floor"], meta["top"] = floor, top
    (OUT / "raster_meta.json").write_text(json.dumps(meta))

    # capital labels at each capital's light peak: radiance-weighted mean of the 25 brightest 2024 pixels
    cities = []
    with rasterio.open(RAW / f"ntl_viirslike_bolivia_{YEAR1}.tif") as src:
        g = geo.to_crs(src.crs).set_index("geo_id")
        for name, dept in CAPITALS:
            i = next(k for k, (a_, b_) in enumerate(zip(muni["name"], muni["dept"])) if a_ == name and b_ == dept)
            geom = g.loc[muni["id"][i]].geometry
            arr, tr = rasterio.mask.mask(src, [geom], crop=True, filled=True, nodata=np.nan)
            a = arr[0].astype(float)
            a[~np.isfinite(a)] = -1
            idx = np.argsort(a, axis=None)[-25:]
            rr, cc = np.unravel_index(idx, a.shape)
            xs, ys = rasterio.transform.xy(tr, rr, cc)
            wts = a[rr, cc]
            cities.append({"i": i, "name": name, "lon": round(float(np.average(xs, weights=wts)), 4),
                           "lat": round(float(np.average(ys, weights=wts)), 4)})
    dump("cities.json", {"source": "Light peak of each department capital: radiance-weighted mean position of "
                         "the 25 brightest pixels of the 2024 VIIRS-like image (NTL4Bolivia v2.2) inside its "
                         "municipality.", "cities": cities})

    for p in sorted(OUT.iterdir()):
        print(f"{p.name:22s} {p.stat().st_size / 1024:8.1f} KB")


if __name__ == "__main__":
    main()
