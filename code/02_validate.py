"""Stage 02: hard gates between building the panel and believing it.

Reads   data/raw/*, data/derived/panel.parquet, municipalities.gpkg,
        build_stats.json
Writes  data/derived/validation_report.txt
Exits   non-zero if any gate FAILS, which stops `run_all.py` before a bad panel
        reaches the estimator and, through it, the paper.

A gate is not a unit test. A unit test asks whether a function does what it
says on data you chose; a gate asks whether the data you actually have is what
every downstream stage assumes. The two catch different things, and this
repository runs both.

Every gate is written so that its FAILURE MESSAGE NAMES THE FIX. A gate that
prints only "assertion failed" costs more to diagnose than it saved.

Gate A covers the raw files as loaded (these are the "expected data checks" of
PROPOSAL.md section 4), B the constructed panel, C the geometry the spatial
model reads, D the estimation frames, E the colour stretch of the light
rasters drawn in the Data section, and F the 15 goal indices of Section 4.5. Lines beginning INFO are diagnostics,
not gates: they report a fact, and they never fail the build.
"""
from __future__ import annotations

import json
import pathlib
import sys

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import config as C          # noqa: E402

REPORT: list[str] = []
FAILURES: list[str] = []

CHANGE_EXPECTED = ("update config.EXPECTED deliberately, with a DECISIONS.md entry, "
                   "never to silence this gate")


def check(ok: bool, msg: str) -> bool:
    REPORT.append(("PASS  " if ok else "FAIL  ") + msg)
    if not ok:
        FAILURES.append(msg)
    return bool(ok)


def info(msg: str) -> None:
    REPORT.append("INFO  " + msg)


def skip(msg: str) -> None:
    REPORT.append("SKIP  " + msg)


def expect(key: str, got, msg: str, close: float | None = None) -> None:
    want = C.EXPECTED.get(key)
    if want is None:
        skip(f"{msg}: no expected value configured (fixture mode)")
        return
    ok = abs(got - want) <= close if close is not None else got == want
    check(ok, f"{msg} is {got}, expected {want}"
          + ("" if ok else f" ({CHANGE_EXPECTED})"))


# --------------------------------------------------------------------------- #
def gate_a(sdg: pd.DataFrame, ntl: pd.DataFrame, muni: gpd.GeoDataFrame,
           dept: gpd.GeoDataFrame) -> None:
    unit, time, dev, light = C.unit_col(), C.time_col(), C.dev_col(), C.ntl_col()
    REPORT.append("--- Gate A: the raw files as loaded (PROPOSAL.md s4 data checks) ---")

    for label, df in (("sdg", sdg), ("ntl", ntl)):
        check(not df.duplicated([unit, time]).any(),
              f"A1 (municipality, year) is unique in {C.RAW_FILES[label]}")
    check(not muni[unit].duplicated().any(),
          f"A1 the municipality key is unique in {C.RAW_FILES['muni']}")

    need = {"sdg": [unit, time, dev], "ntl": [unit, time, light],
            "muni": [unit, C.name_col()], "dept": [unit, C.name_col()]}
    for label, df in (("sdg", sdg), ("ntl", ntl), ("muni", muni), ("dept", dept)):
        absent = sorted(set(need[label]) - set(df.columns))
        check(not absent, f"A2 every column config names is present in {C.RAW_FILES[label]}"
              + (f" (missing: {absent}; map the new names in config.RAW_COLS)"
                 if absent else ""))

    keys = {"sdg": set(sdg[unit]), "ntl": set(ntl[unit]), "muni": set(muni[unit])}
    same = keys["sdg"] == keys["ntl"] == keys["muni"]
    diff = (keys["sdg"] ^ keys["ntl"]) | (keys["sdg"] ^ keys["muni"])
    check(same, "A3 the same municipality keys appear in all three sources"
          + ("" if same else f" ({len(diff)} differ, e.g. {sorted(diff)[:5]})"))
    depts = {k[:C.DEPT_KEY_LEN] for k in keys["muni"]}
    orphan = sorted(depts - set(dept[unit]))
    check(not orphan, "A3 every municipality maps to a department in "
          f"{C.RAW_FILES['dept']}" + (f" (orphans: {orphan})" if orphan else ""))

    expect("n_muni", len(keys["muni"]), "A4 municipalities in the boundary file")
    expect("n_dept", int(dept[unit].nunique()), "A4 departments in the boundary file")
    for y in C.DEV_YEARS:
        n = int((sdg[time] == y).sum())
        expect("n_muni", n, f"A4 municipalities with an index value in {y}")
    for y in C.NTL_YEARS:
        n = int((ntl[time] == y).sum())
        expect("n_muni", n, f"A4 municipalities with a light value in {y}")

    d = sdg[sdg[time].isin(C.DEV_YEARS)][dev]
    l_ = ntl[ntl[time].isin(C.NTL_YEARS)][light]
    check(int(d.isna().sum()) == 0,
          f"A5 no missing index value in {C.DEV_YEARS} ({int(d.isna().sum())} missing)")
    check(int(l_.isna().sum()) == 0,
          f"A5 no missing mean radiance in {C.NTL_YEARS} ({int(l_.isna().sum())} missing)")
    check(bool((l_.dropna() >= 0).all()), "A5 mean radiance is non-negative")

    lo, hi = C.IDS_BOUNDS
    check(bool(d.between(lo, hi).all()), f"A6 the index lies inside [{lo:g}, {hi:g}]")
    expect("ids_min", round(float(d.min()), 2), "A6 the minimum index value",
           close=C.IDS_TOLERANCE)
    expect("ids_max", round(float(d.max()), 2), "A6 the maximum index value",
           close=C.IDS_TOLERANCE)

    for key, y in (("zeros_initial", C.INITIAL_YEAR), ("zeros_final", C.FINAL_YEAR)):
        z = int(((ntl[time] == y) & (ntl[light] == 0)).sum())
        expect(key, z, f"A7 municipalities with exactly zero mean radiance in {y}")
    z_alt = int(((ntl[time] == C.ALT_BASE_YEAR) & (ntl[light] == 0)).sum())
    info(f"A7 {z_alt} municipalities have zero mean radiance in {C.ALT_BASE_YEAR}, "
         "the light base year of the robustness arm")


def gate_b(panel: pd.DataFrame, ntl: pd.DataFrame, sdg: pd.DataFrame,
           stats: dict) -> None:
    unit, time = C.unit_col(), C.time_col()
    REPORT.append("\n--- Gate B: the constructed panel ---")

    check(not panel[unit].duplicated().any(), "B1 one row per municipality in the panel")
    expect("n_muni", len(panel), "B1 rows in the panel")
    check(stats["n_muni_panel"] == len(panel),
          "B1 build_stats.json agrees with the panel on disk")

    cols = [C.y_col(p) for p in C.PANELS] + [C.x_col(p, a) for a in C.ARMS for p in C.PANELS]
    bad = [c for c in cols if not np.isfinite(panel[c].to_numpy(float)).all()]
    check(not bad, "B2 every y and every x is finite for every arm"
          + (f" (offenders: {bad}; a log guard or a join is wrong)" if bad else ""))

    # B3 and B4 recompute from the raw files by a different route than
    # 01_build took (a merge on keys instead of a pivot), so an arithmetic or
    # alignment slip in the build shows up here.
    def raw_series(df, col, year):
        s = df[df[time] == year].set_index(unit)[col]
        return panel[unit].map(s).to_numpy(float)

    ntl0 = raw_series(ntl, C.ntl_col(), C.INITIAL_YEAR)
    ntl1 = raw_series(ntl, C.ntl_col(), C.FINAL_YEAR)
    x_ref = np.log(ntl1 + C.LOG_OFFSET_C) - np.log(ntl0 + C.LOG_OFFSET_C)
    gap = float(np.nanmax(np.abs(x_ref - panel[C.x_col("change")].to_numpy(float))))
    check(gap < 1e-12, f"B3 the change in log light re-derives from the raw file "
          f"(max gap {gap:.1e})")
    ids0 = raw_series(sdg, C.dev_col(), C.INITIAL_YEAR)
    ids1 = raw_series(sdg, C.dev_col(), C.FINAL_YEAR)
    gap = float(np.nanmax(np.abs((ids1 - ids0) - panel[C.y_col("change")].to_numpy(float))))
    check(gap < 1e-12, f"B4 the change in the index re-derives from the raw file "
          f"(max gap {gap:.1e})")

    # B5 is the stated justification of A1: the offset must be smaller than a
    # quarter of the municipalities, or it would dominate the dim ones.
    p25 = float(np.quantile(ntl0, 0.25))
    check(C.LOG_OFFSET_C < p25,
          f"B5 the log offset c = {C.LOG_OFFSET_C} is below the 25th percentile of "
          f"mean radiance in {C.INITIAL_YEAR} ({p25:.5f})")

    missing_dept = int(panel[C.DEPT_NAME].isna().sum())
    check(missing_dept == 0, f"B6 every municipality carries a department name "
          f"({missing_dept} without)")


def gate_c(panel: pd.DataFrame, geo: gpd.GeoDataFrame, stats: dict) -> None:
    unit = C.unit_col()
    u, v = C.COORD_COLS
    REPORT.append("\n--- Gate C: the geometry the spatial model reads ---")

    check(geo.crs is not None and geo.crs.to_string() == C.CRS_PROJECTED,
          f"C1 the projected boundaries are in {C.CRS_PROJECTED} (got {geo.crs})")
    check(bool(geo.is_valid.all()), f"C2 every polygon is valid "
          f"({int((~geo.is_valid).sum())} invalid)")
    check(not bool(geo.is_empty.any()), "C2 no polygon is empty")

    pts = gpd.GeoSeries(gpd.points_from_xy(panel[u], panel[v]), crs=C.CRS_PROJECTED)
    polys = gpd.GeoSeries(geo.set_index(unit).geometry.reindex(panel[unit]).values,
                          crs=geo.crs)
    inside = pts.within(polys, align=False)
    check(bool(inside.all()), f"C3 every coordinate (M1) lies inside its own polygon "
          f"({int((~inside).sum())} outside)")

    dup = int(panel.duplicated([u, v]).sum())
    check(dup == 0, f"C4 no two municipalities share a coordinate ({dup} duplicates), "
          "which would make a local kernel ill-defined")
    # Counted on the raw file by 01_build: the GeoPackage writer promotes every
    # polygon to a MultiPolygon, so counting here would report all of them.
    info(f"C5 {stats['multipart']} municipalities are multipart in the raw boundary "
         "file, which is why M1 uses a representative point and not a centroid")


def gate_d(panel: pd.DataFrame) -> None:
    REPORT.append("\n--- Gate D: the estimation frames ---")
    for p in C.PANELS:
        y = panel[C.y_col(p)].to_numpy(float)
        check(float(np.std(y)) > 0, f"D1 the outcome varies in panel {p}")
        for arm in C.ARMS:
            x = panel[C.x_col(p, arm)].to_numpy(float)
            X = np.c_[np.ones_like(x), x]
            check(np.linalg.matrix_rank(X) == 2,
                  f"D2 the design matrix has full rank in panel {p}, arm {arm}")


def gate_f(goals: dict[str, pd.DataFrame], muni: gpd.GeoDataFrame,
           panel: pd.DataFrame) -> None:
    """The 15 goal indices of Section 4.5, as loaded and as built into the panel.

    Each check runs over every goal and names the goals that fail it, so one
    line covers the 15 files and a failure still says which file to open.
    """
    unit, time = C.unit_col(), C.time_col()
    REPORT.append("\n--- Gate F: the goal indices of Section 4.5 ---")
    keys = set(muni[unit])
    failed_before = len(FAILURES)

    def offenders(test) -> list[str]:
        return [f"SDG {int(g)}" for g, df in goals.items() if not test(g, df)]

    def report(label: str, bad: list[str], fix: str) -> None:
        check(not bad, label + (f" (fails for {', '.join(bad)}; {fix})" if bad else ""))

    check(len(goals) == len(C.SDG_GOALS),
          f"F1 a file is read for each of the {len(C.SDG_GOALS)} goals in config.SDG_GOALS")
    report("F1 (municipality, year) is unique in every goal file",
           offenders(lambda g, df: not df.duplicated([unit, time]).any()),
           "the file was not downloaded whole")
    report("F2 every goal file has its index column",
           offenders(lambda g, df: C.goal_dev_col(g) in df.columns),
           "map the new name in config.RAW_COLS['goal_dev']")
    if len(FAILURES) > failed_before:
        return      # the checks below read the column F2 just found missing

    def rows(df):
        return df[df[time].isin(C.DEV_YEARS)]

    report("F3 every goal file has the municipality keys of the boundary file",
           offenders(lambda g, df: set(df[unit]) == keys),
           "re-pin the goal files to the commit of the boundaries")
    report(f"F4 every goal has a value for each municipality in {C.DEV_YEARS}",
           offenders(lambda g, df: all(int((df[time] == y).sum()) == len(keys)
                                       for y in C.DEV_YEARS)
                     and not rows(df)[C.goal_dev_col(g)].isna().any()),
           "a missing goal value is a sample decision for DECISIONS.md, never an imputation")
    lo, hi = C.IDS_BOUNDS
    report(f"F5 every goal index lies inside [{lo:g}, {hi:g}]",
           offenders(lambda g, df: rows(df)[C.goal_dev_col(g)].dropna().between(lo, hi).all()),
           "the scale of the Atlas changed")

    # F6 re-derives the change of every goal from the raw file by a merge on
    # keys, a different route from the pivot of 01_build, as B4 does for the
    # total index.
    def rebuilt(g, df) -> bool:
        s = {y: df[df[time] == y].set_index(unit)[C.goal_dev_col(g)] for y in C.DEV_YEARS}
        ref = (panel[unit].map(s[C.FINAL_YEAR]).to_numpy(float)
               - panel[unit].map(s[C.INITIAL_YEAR]).to_numpy(float))
        got = panel[C.goal_y_col(g, "change")].to_numpy(float)
        cols = [C.goal_y_col(g, p) for p in C.PANELS]
        return (np.isfinite(panel[cols].to_numpy(float)).all()
                and float(np.max(np.abs(ref - got))) < 1e-12)

    report("F6 every goal outcome is finite and its change re-derives from the raw file",
           offenders(rebuilt), "a join in 01_build is wrong")
    flat = [f"SDG {int(g)} {p}" for g in C.SDG_GOALS for p in C.PANELS
            if float(np.std(panel[C.goal_y_col(g, p)].to_numpy(float))) == 0]
    check(not flat, "F7 every goal outcome varies across municipalities"
          + (f" (constant: {flat})" if flat else ""))


def gate_e(rasters) -> None:
    """The stretch and the classes of change of the light rasters (D-0038)."""
    REPORT.append("\n--- Gate E: the stretch of the light rasters ---")
    lvl = C.NTL_STRETCH
    lit = []
    for y in ("initial", "final"):
        v = rasters[f"inside_{y}"]
        v = v[v > 0]
        lit.append(v)
        check(lvl["floor"] <= float(v.min()),
              f"E1 the floor {lvl['floor']:g} hides no lit pixel of the {y} raster "
              f"(faintest {float(v.min()):.4g}); lower NTL_STRETCH['floor']")
    p_lvl = float(np.percentile(np.concatenate(lit), C.RASTER_TOP_PERCENTILE))
    if C.FIXTURE_MODE:
        # The top is set for Bolivia; the synthetic world need not match it.
        skip("E2 the top of the stretch (fixture mode)")
    else:
        check(abs(lvl["top"] / p_lvl - 1) <= C.RASTER_TOP_TOLERANCE,
              f"E2 the top {lvl['top']:g} of the levels is within "
              f"{C.RASTER_TOP_TOLERANCE:.0%} of the {C.RASTER_TOP_PERCENTILE}th percentile "
              f"of lit pixels ({p_lvl:.3g}); reset NTL_STRETCH['top']")
    either = (rasters["inside_initial"] >= lvl["floor"]) | (rasters["inside_final"] >= lvl["floor"])
    lp = rasters["inside_log_change"]
    check(bool(np.isfinite(lp[either]).all()) and bool(np.isnan(lp[~either]).all()),
          "E3 every pixel lit in either year has a finite log change, and no other pixel has one")


def main() -> None:
    C.ensure_dirs()
    unit = C.unit_col()
    stats = json.loads((C.DERIVED / C.BUILD_STATS).read_text())
    panel = pd.read_parquet(C.DERIVED / C.PANEL)
    geo = gpd.read_file(C.DERIVED / C.MUNI_GEO)
    sdg = pd.read_csv(C.raw_path("sdg"), dtype={unit: str})
    ntl = pd.read_csv(C.raw_path("ntl"), usecols=[unit, C.time_col(), C.ntl_col()],
                      dtype={unit: str})
    muni = gpd.read_file(C.raw_path("muni"))
    dept = gpd.read_file(C.raw_path("dept"))
    goals = {g: pd.read_csv(C.goal_raw_path(g), dtype={unit: str}) for g in C.SDG_GOALS}

    gate_a(sdg, ntl, muni, dept)
    gate_b(panel, ntl, sdg, stats)
    gate_c(panel, geo, stats)
    gate_d(panel)
    gate_e(np.load(C.DERIVED / C.NTL_RASTERS))
    gate_f(goals, muni, panel)

    n_pass = sum(line.startswith("PASS") for line in REPORT)
    n_skip = sum(line.startswith("SKIP") for line in REPORT)
    REPORT.append(f"\n{n_pass} gates passed, {len(FAILURES)} failed ({n_skip} skipped).")
    (C.DERIVED / C.VALIDATION_REPORT).write_text("\n".join(REPORT) + "\n")

    print(f"02_validate: {n_pass} passed, {len(FAILURES)} failed, {n_skip} skipped "
          f"-> {C.DERIVED / C.VALIDATION_REPORT}")
    if FAILURES:
        print("\nFAILED GATES:", file=sys.stderr)
        for f in FAILURES:
            print("  " + f, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
