"""Build a synthetic world in the exact shape of the four raw files.

    .venv/bin/python scripts/tests/fixtures/make_fixtures.py

Writes  scripts/tests/fixtures/generated/{sdg.csv, ntl_viirs.csv,
        map343.geojson, department.geojson,
        ntl_viirslike_bolivia_{2012,2024}.tif, planted_truth.json}

THE POINT OF A SYNTHETIC WORLD IS A KNOWN ANSWER. A test run on the real data
can only check that the pipeline ran; a test run here can check that it found
what was planted. Three things are planted, and `planted_truth.json` records
each one so the tests read the answer instead of restating it:

1. A slope that varies in space and CHANGES SIGN: positive in the west,
   negative in the east, zero down the middle. That is exactly the pattern
   Figure 2 exists to detect, so the multiscale model must recover it.
2. Municipalities with exactly zero light, in the initial and final years, so
   the log offset (A1) and gate A7 are exercised on the case they exist for.
3. A department layout read from the key, as in the real map.

The generator is seeded and writes only under `generated/`, so running it
twice produces identical files and never touches `data/raw/`.
"""
from __future__ import annotations

import json
import pathlib

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

OUT = pathlib.Path(__file__).resolve().parent / "generated"
SEED = 20261211

NX, NY = 12, 10                 # 120 municipalities on a regular grid
LON0, LAT0, STEP = -66.0, -21.0, 0.35   # degrees; inside Bolivia, UTM zone 20S
SLOPE_AMPLITUDE = 3.0           # local slope runs from +3 (west) to -3 (east)
ZEROS = {2012: 6, 2024: 2}      # planted exactly-zero light, per year
C_OFFSET = 0.001                # must equal config.LOG_OFFSET_C (asserted in tests)
YEARS_NTL = [2011, 2012, 2013, 2016, 2017, 2024]
YEARS_DEV = [2012, 2024]
RASTER_RES = 1 / 240            # 15 arc-seconds, the grid of the real rasters
RASTER_PAD = 0.05               # degrees of margin around the grid world
LIT_SHARE = 0.02                # share of pixels lit in the initial year
# The 15 goal indices of Section 4.5 (issue #16). Each goal follows the planted
# local slope times its own scale, so the goals differ in strength and two of
# them in sign. They draw from their own stream, SEED + 16, so adding them left
# every value of the synthetic world above unchanged.
GOALS = ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10",
         "11", "13", "15", "16", "17")
GOAL_SCALE = (1.2, 0.4, 0.8, 1.0, 0.2, 0.9, 1.4, 0.7, 1.3, 0.1,
              1.1, -0.5, -0.8, 0.3, 0.5)


def grid() -> gpd.GeoDataFrame:
    rows = []
    for j in range(NY):
        for i in range(NX):
            dept = 1 + (i >= NX // 2) + 2 * (j >= NY // 2)   # four quadrants
            idx = j * NX + i + 1
            rows.append(dict(
                geo_id=f"BO-0{dept}-01-{idx:03d}", name=f"Municipality {idx:03d}",
                col=i, row=j, dept=dept,
                geometry=box(LON0 + i * STEP, LAT0 + j * STEP,
                             LON0 + (i + 1) * STEP, LAT0 + (j + 1) * STEP)))
    return gpd.GeoDataFrame(rows, crs="EPSG:4326")


def true_slope(col: np.ndarray) -> np.ndarray:
    """+AMPLITUDE at the western edge, -AMPLITUDE at the eastern edge, linear."""
    centre = (NX - 1) / 2.0
    return SLOPE_AMPLITUDE * (centre - col) / centre


def write_rasters(rng: np.random.Generator) -> None:
    """Two float32 GeoTIFFs in the shape of the NTL4Bolivia crops: mostly dark,
    a few lit pixels no fainter than 0.05, brighter and more numerous in the
    final year, and a few that dim, so both sides of the change are drawn."""
    west, north = LON0 - RASTER_PAD, LAT0 + NY * STEP + RASTER_PAD
    w = int(round((NX * STEP + 2 * RASTER_PAD) / RASTER_RES))
    h = int(round((NY * STEP + 2 * RASTER_PAD) / RASTER_RES))
    lit = rng.random((h, w)) < LIT_SHARE
    # Lit pixels start at 0.2 and change by at least 30 percent, so every
    # change clears the 0.05 floor and gates E1 and E3 test the real rule.
    v0 = np.where(lit, np.exp(rng.normal(0.0, 1.5, (h, w))) + 0.2, 0.0)
    grow = 1.3 + rng.random((h, w))
    dim = rng.random((h, w)) < 0.05
    v1 = np.where(dim, v0 * 0.5, v0 * grow)
    new = (~lit) & (rng.random((h, w)) < LIT_SHARE)
    v1 = np.where(new, np.exp(rng.normal(-0.5, 1.0, (h, w))) + 0.05, v1)
    profile = dict(driver="GTiff", width=w, height=h, count=1, dtype="float32",
                   crs="EPSG:4326", transform=from_origin(west, north, RASTER_RES, RASTER_RES))
    for year, v in ((2012, v0), (2024, v1)):
        with rasterio.open(OUT / f"ntl_viirslike_bolivia_{year}.tif", "w", **profile) as dst:
            dst.write(v.astype("float32"), 1)


def write_goals(g: gpd.GeoDataFrame, b: np.ndarray, x0: np.ndarray,
                x1: np.ndarray) -> None:
    """One file per goal, laid out as GDO-Bolivia lays them out, under sdg_goals/."""
    rng = np.random.default_rng(SEED + 16)
    n = len(g)
    for goal, scale in zip(GOALS, GOAL_SCALE):
        level0 = 45.0 + scale * b * (x0 - x0.mean()) + rng.normal(0, 2.0, n)
        level1 = level0 + 8.0 + scale * b * ((x1 - x0) - (x1 - x0).mean()) + rng.normal(0, 2.0, n)
        col = f"index_sdg{int(goal)}"
        df = pd.DataFrame([{"geo_id": k, "year": y, "mun_id": 1000 + i, col: v}
                           for y, vals in ((2012, level0), (2024, level1))
                           for i, (k, v) in enumerate(zip(g["geo_id"],
                                                          np.round(np.clip(vals, 0, 100), 1)))])
        folder = OUT / "sdg_goals" / f"sdg{goal}"
        folder.mkdir(parents=True, exist_ok=True)
        df.sort_values(["geo_id", "year"]).to_csv(folder / f"sdg{goal}.csv", index=False)


def main() -> None:
    rng = np.random.default_rng(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    g = grid()
    n = len(g)
    b = true_slope(g["col"].to_numpy(float))

    ntl = {2012: np.exp(rng.normal(-3.0, 1.5, n))}
    ntl[2011] = ntl[2012] * np.exp(rng.normal(-0.05, 0.1, n))
    ntl[2013] = ntl[2012] * np.exp(rng.normal(0.05, 0.1, n))
    ntl[2024] = ntl[2012] * np.exp(rng.normal(1.0, 0.5, n))
    # The two years either side of the 2017 step of the real series, which the
    # arm "step" chains across: four tenths and six tenths of the way, in logs.
    ntl[2016] = ntl[2012] ** 0.6 * ntl[2024] ** 0.4
    ntl[2017] = ntl[2012] ** 0.4 * ntl[2024] ** 0.6
    zero0 = rng.choice(n, ZEROS[2012], replace=False)
    zero1 = rng.choice(zero0, ZEROS[2024], replace=False)   # dark then, still dark
    ntl[2012][zero0] = 0.0
    ntl[2011][zero0] = 0.0
    ntl[2024][zero1] = 0.0
    ntl[2016][zero1] = 0.0
    ntl[2017][zero1] = 0.0

    x0 = np.log(ntl[2012] + C_OFFSET)
    x1 = np.log(ntl[2024] + C_OFFSET)
    ids0 = 50.0 + b * (x0 - x0.mean()) + rng.normal(0, 1.0, n)
    ids1 = ids0 + 10.0 + b * ((x1 - x0) - (x1 - x0).mean()) + rng.normal(0, 1.0, n)
    ids0, ids1 = np.round(ids0, 1), np.round(ids1, 1)

    sdg = pd.DataFrame([dict(geo_id=k, year=y, mun_id=1000 + i, index_sdg=v)
                        for y, vals in ((2012, ids0), (2024, ids1))
                        for i, (k, v) in enumerate(zip(g["geo_id"], vals))])
    sdg.sort_values(["geo_id", "year"]).to_csv(OUT / "sdg.csv", index=False)

    rows = []
    for y in YEARS_NTL:
        for k, v in zip(g["geo_id"], ntl[y]):
            rows.append(dict(geo_id=k, year=y, era=2, ntl_mean=v,
                             ln_ntl_mean=np.log(v) if v > 0 else np.nan))
    pd.DataFrame(rows).sort_values(["geo_id", "year"]).to_csv(
        OUT / "ntl_viirs.csv", index=False, float_format="%.10g")

    muni = g[["geo_id", "name", "geometry"]]
    muni.to_file(OUT / "map343.geojson", driver="GeoJSON")
    dept = g.dissolve(by="dept").reset_index()
    dept["geo_id"] = dept["dept"].map(lambda d: f"BO-0{d}")
    dept["name"] = dept["dept"].map(lambda d: f"Department {d}")
    dept[["geo_id", "name", "geometry"]].to_file(OUT / "department.geojson", driver="GeoJSON")

    write_rasters(rng)
    write_goals(g, b, x0, x1)

    truth = {
        "seed": SEED,
        "n_muni": n,
        "n_dept": 4,
        "zeros": {str(k): v for k, v in ZEROS.items()},
        "log_offset": C_OFFSET,
        "slope_amplitude": SLOPE_AMPLITUDE,
        "slope_rule": "b = A * (centre - col) / centre: positive west, negative east",
        "true_slope": dict(zip(g["geo_id"], np.round(b, 10).tolist())),
        "west_ids": g.loc[g["col"] < NX // 3, "geo_id"].tolist(),
        "east_ids": g.loc[g["col"] >= NX - NX // 3, "geo_id"].tolist(),
        "ids_min": float(min(ids0.min(), ids1.min())),
        "ids_max": float(max(ids0.max(), ids1.max())),
        "goal_scale": dict(zip(GOALS, GOAL_SCALE)),
    }
    (OUT / "planted_truth.json").write_text(json.dumps(truth, indent=1, sort_keys=True) + "\n")
    print(f"make_fixtures: {n} synthetic municipalities -> {OUT}")


if __name__ == "__main__":
    main()
