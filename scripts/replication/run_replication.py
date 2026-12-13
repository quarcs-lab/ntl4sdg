"""Re-estimate the paper from the shipped clean data, and compare the output.

    .venv/bin/python scripts/replication/run_replication.py
    .venv/bin/python scripts/replication/run_replication.py --keep

This is the check a referee runs. It takes `data/clean/`, which is what the
replication package ships, re-runs the analysis on it in a sandbox, and
compares every regenerated exhibit against the committed one.

NO ADAPTER FOR THE ESTIMATES. `data/clean/municipalities.parquet` is the
analysis frame with only its columns reordered, and `03_analyze.py` reads that
frame and nothing else, so staging the clean copy where `config.DERIVED`
points IS the whole adapter for every table and macro.

ONE STAGING STEP FOR THE MAPS. The maps draw polygons and the light rasters,
which the clean package does not repeat because they are committed raw files.
The sandbox projects and simplifies the two boundary files with the constants
in `config.py`, exactly as `01_build.py` does, and prepares the two rasters
with the same `code/rasters.py`, and the figure comparison is reported in its
own tier for that reason.

COPIES, NEVER SYMLINKS. `config.ROOT` is derived from the location of
`config.py` with `.resolve()`, so a symlinked `code/` would resolve back to the
repository and write over the committed exhibits.

    TIER A  must be byte-identical: every table, CSV and the macro file.
    TIER C  compared but not required to match: a figure depends on the
            matplotlib build as well as on the data.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SANDBOX = pathlib.Path(__file__).resolve().parent / "_run"
GUARDED = [ROOT / "tables", ROOT / "figures", ROOT / "data" / "clean"]

CODE_FILES = ["config.py", "estimators.py", "spatial.py", "latexout.py", "figstyle.py",
              "rasters.py", "goals.py", "03_analyze.py", "04_figures.py"]
BOUNDARIES = ["map343.geojson", "department.geojson",
              "ntl_viirslike_bolivia_2012.tif", "ntl_viirslike_bolivia_2024.tif"]

STAGE_MAPS = r"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path.cwd() / "code"))
import geopandas as gpd
import config as C
for key, name in (("muni", C.MUNI_MAP), ("dept", C.DEPT_MAP)):
    g = gpd.read_file(C.raw_path(key))[[C.unit_col(), C.name_col(), "geometry"]]
    g = g.to_crs(C.CRS_PROJECTED).sort_values(C.unit_col(), kind="mergesort").reset_index(drop=True)
    g["geometry"] = g.geometry.simplify(C.MAP_SIMPLIFY_M, preserve_topology=True)
    g.to_file(C.DERIVED / name, driver="GPKG")
import rasters as R
R.build(gpd.read_file(C.raw_path("dept"))[[C.unit_col(), C.name_col(), "geometry"]])
"""


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tree_hash() -> dict[str, str]:
    return {str(p.relative_to(ROOT)): sha(p)
            for d in GUARDED for p in sorted(d.rglob("*")) if p.is_file()}


def stage() -> None:
    if SANDBOX.exists():
        shutil.rmtree(SANDBOX)
    for d in ("code", "data/derived", "data/raw", "data/clean", "tables", "figures"):
        (SANDBOX / d).mkdir(parents=True)
    for f in CODE_FILES:
        shutil.copy2(ROOT / "code" / f, SANDBOX / "code" / f)
    shutil.copy2(ROOT / "data" / "clean" / "municipalities.parquet",
                 SANDBOX / "data" / "derived" / "panel.parquet")
    for f in BOUNDARIES:
        shutil.copy2(ROOT / "data" / "raw" / f, SANDBOX / "data" / "raw" / f)


def run(args: list[str]) -> None:
    env = {k: v for k, v in os.environ.items() if k != "NTL_FIXTURES"}
    result = subprocess.run([sys.executable, *args], cwd=str(SANDBOX), env=env,
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"{' '.join(args)} failed in the sandbox:\n{result.stderr[-3000:]}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keep", action="store_true", help="keep the sandbox for inspection")
    args = ap.parse_args()

    before = tree_hash()
    stage()
    run(["-c", STAGE_MAPS])
    print("  sandbox: running 03_analyze.py on data/clean/ (about two minutes)", flush=True)
    run(["code/03_analyze.py"])
    run(["code/04_figures.py"])

    failures = 0
    print("TIER A  (must be byte-identical)")
    for p in sorted((ROOT / "tables").glob("*")):
        if p.name == "README.md":
            continue
        q = SANDBOX / "tables" / p.name
        ok = q.exists() and sha(p) == sha(q)
        failures += not ok
        print(f"  {'OK  ' if ok else 'DIFF'}  tables/{p.name}")
    extra = sorted({q.name for q in (SANDBOX / "tables").glob("*")}
                   - {p.name for p in (ROOT / "tables").glob("*")})
    for name in extra:
        failures += 1
        print(f"  NEW   tables/{name} is regenerated but not committed")
    print("TIER C  (compared, not required)")
    for p in sorted((ROOT / "figures").glob("*.p*")):
        q = SANDBOX / "figures" / p.name
        print(f"  {'same' if q.exists() and sha(p) == sha(q) else 'differs'}  figures/{p.name}")

    assert tree_hash() == before, "the replication run changed a committed output"
    if not args.keep:
        shutil.rmtree(SANDBOX)
    if failures:
        print(f"FAIL  {failures} Tier A file(s) do not reproduce from data/clean/")
        return 1
    print("OK    every table and macro reproduces byte for byte from data/clean/; "
          "committed outputs unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
