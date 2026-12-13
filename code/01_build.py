"""Stage 01: from the raw files to one row per municipality.

Reads   data/raw/{sdg.csv, ntl_viirs.csv, map343.geojson, department.geojson,
                  ntl_viirslike_bolivia_{2012,2024}.tif,
                  sdg_goals/sdgNN/sdgNN.csv for the 15 goals of Section 4.5}
Writes  data/derived/panel.parquet          one row per municipality, every
                                            variable every exhibit needs
        data/derived/municipalities.gpkg    polygons, projected (M1)
        data/derived/departments.gpkg       department outlines, projected
        data/derived/*_map.gpkg             simplified copies, used only to draw,
                                            and the national outline
        data/derived/ntl_rasters.npz        the light rasters of the Data section
                                            (code/rasters.py), used only to draw
        data/derived/build_stats.json       counts the later stages assert

The panel is WIDE: the unit of observation of every model is a municipality,
and a change is a difference between two columns of the same row, so it is
impossible for the change in light and the change in the index to come from
different sets of municipalities (A3).

No sample is dropped here. A municipality that is missing a value would make
every panel smaller by a different amount, so 02_validate.py fails instead,
and the decision about what to do becomes a human one.
"""
from __future__ import annotations

import json
import sys
import pathlib

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import config as C          # noqa: E402
import rasters as R         # noqa: E402


def read_dev() -> pd.DataFrame:
    unit, time, dev = C.unit_col(), C.time_col(), C.dev_col()
    df = pd.read_csv(C.raw_path("sdg"), usecols=[unit, time, dev], dtype={unit: str})
    df = df[df[time].isin(C.DEV_YEARS)]
    wide = df.pivot(index=unit, columns=time, values=dev)
    wide.columns = [C.ids_col(int(y)) for y in wide.columns]
    return wide


def read_goals() -> pd.DataFrame:
    """The 15 goal indices of Section 4.5, one column per goal and Atlas year."""
    unit, time = C.unit_col(), C.time_col()
    parts = []
    for g in C.SDG_GOALS:
        col = C.goal_dev_col(g)
        df = pd.read_csv(C.goal_raw_path(g), usecols=[unit, time, col], dtype={unit: str})
        df = df[df[time].isin(C.DEV_YEARS)]
        wide = df.pivot(index=unit, columns=time, values=col)
        wide.columns = [C.goal_col(g, int(y)) for y in wide.columns]
        parts.append(wide)
    return pd.concat(parts, axis=1, join="outer")


def read_ntl() -> pd.DataFrame:
    unit, time, ntl = C.unit_col(), C.time_col(), C.ntl_col()
    df = pd.read_csv(C.raw_path("ntl"), usecols=[unit, time, ntl], dtype={unit: str})
    df = df[df[time].isin(C.NTL_YEARS)]
    wide = df.pivot(index=unit, columns=time, values=ntl)
    wide.columns = [C.ntl_year_col(int(y)) for y in wide.columns]
    return wide


def add_variables(panel: pd.DataFrame) -> pd.DataFrame:
    """y and x for every panel and every arm, built from the year columns."""
    out = panel.copy()
    out[C.y_col("initial")] = out[C.ids_col(C.INITIAL_YEAR)]
    out[C.y_col("final")] = out[C.ids_col(C.FINAL_YEAR)]
    out[C.y_col("change")] = (out[C.ids_col(C.FINAL_YEAR)]
                              - out[C.ids_col(C.INITIAL_YEAR)])
    for g in C.SDG_GOALS:
        first, last = out[C.goal_col(g, C.INITIAL_YEAR)], out[C.goal_col(g, C.FINAL_YEAR)]
        out[C.goal_y_col(g, "initial")] = first
        out[C.goal_y_col(g, "final")] = last
        out[C.goal_y_col(g, "change")] = last - first
    for arm in C.ARMS:
        if arm in C.SAMPLE_ARMS:
            continue        # a sample arm reads the baseline columns
        for p in C.PANELS:
            years = C.light_years(p, arm)
            level = [C.light_transform(out[C.ntl_year_col(y)], arm) for y in years]
            out[C.x_col(p, arm)] = level[0] if len(level) == 1 else C.light_change(level)
    return out


def main() -> None:
    C.ensure_dirs()
    unit, name = C.unit_col(), C.name_col()

    dev = read_dev()
    ntl = read_ntl()
    goals = read_goals()
    muni = gpd.read_file(C.raw_path("muni"))[[unit, name, "geometry"]]
    dept = gpd.read_file(C.raw_path("dept"))[[unit, name, "geometry"]]

    # Inner joins would hide a mismatch, so join outer and let gate A3 count it.
    panel = (muni[[unit, name]].set_index(unit)
             .join(dev, how="outer").join(ntl, how="outer").join(goals, how="outer")
             .reset_index().rename(columns={"index": unit}))
    panel = panel.sort_values(unit, kind="mergesort").reset_index(drop=True)

    panel[C.DEPT_ID] = panel[unit].str[:C.DEPT_KEY_LEN]
    dept_names = dept.set_index(unit)[name]
    panel[C.DEPT_NAME] = panel[C.DEPT_ID].map(dept_names)

    # M1: project, then take a point guaranteed to lie inside each polygon.
    muni_p = muni.to_crs(C.CRS_PROJECTED).sort_values(unit, kind="mergesort")
    pts = muni_p.set_index(unit).geometry.representative_point()
    u, v = C.COORD_COLS
    panel[u] = panel[unit].map(pts.x)
    panel[v] = panel[unit].map(pts.y)

    panel = add_variables(panel)
    panel.to_parquet(C.DERIVED / C.PANEL, index=False)

    dept_p = dept.to_crs(C.CRS_PROJECTED).sort_values(unit, kind="mergesort")
    for gdf, full, drawn in ((muni_p, C.MUNI_GEO, C.MUNI_MAP), (dept_p, C.DEPT_GEO, C.DEPT_MAP)):
        gdf = gdf.reset_index(drop=True)
        gdf.to_file(C.DERIVED / full, driver="GPKG")
        light = gdf.copy()
        light["geometry"] = light.geometry.simplify(C.MAP_SIMPLIFY_M, preserve_topology=True)
        light.to_file(C.DERIVED / drawn, driver="GPKG")

    # The national outline, for the maps, and the light rasters inside it.
    R.build(dept)

    stats = {
        "n_muni_panel": int(len(panel)),
        "n_muni_dev": int(dev.shape[0]),
        "n_muni_ntl": int(ntl.shape[0]),
        "n_muni_geo": int(muni[unit].nunique()),
        "n_dept": int(dept[unit].nunique()),
        "zeros": {str(y): int((panel[C.ntl_year_col(y)] == 0).sum()) for y in C.NTL_YEARS},
        "ids_min": float(np.nanmin(panel[[C.ids_col(y) for y in C.DEV_YEARS]].to_numpy())),
        "ids_max": float(np.nanmax(panel[[C.ids_col(y) for y in C.DEV_YEARS]].to_numpy())),
        "ntl_p25_initial": float(panel[C.ntl_year_col(C.INITIAL_YEAR)].quantile(0.25)),
        "multipart": int((muni.geom_type == "MultiPolygon").sum()),
        # Section 4.5: per goal, the municipalities with a value in both years
        # and the range of the index, which 05_export_clean.py asserts against.
        "goals": {g: {"n_muni": int(goals[[C.goal_col(g, y) for y in C.DEV_YEARS]]
                                    .notna().all(axis=1).sum()),
                      "min": float(np.nanmin(goals[[C.goal_col(g, y) for y in C.DEV_YEARS]])),
                      "max": float(np.nanmax(goals[[C.goal_col(g, y) for y in C.DEV_YEARS]]))}
                  for g in C.SDG_GOALS},
    }
    (C.DERIVED / C.BUILD_STATS).write_text(json.dumps(stats, indent=2, sort_keys=True) + "\n")
    print(f"01_build: {len(panel)} municipalities, {stats['n_dept']} departments, "
          f"{len(C.SDG_GOALS)} goal indices -> {C.DERIVED / C.PANEL}")


if __name__ == "__main__":
    main()
