"""Stage 05: export the replication package that ships with the paper.

Reads   data/derived/panel.parquet, ols_fits.parquet, mgwr_fits.parquet,
        mgwr_local.parquet, place_fits.parquet, build_stats.json
Writes  data/clean/municipalities.parquet  the analysis frame, exactly as estimated
        data/clean/municipalities.csv      the same rows, for readers without parquet
        data/clean/mgwr_local.csv          local estimates, every municipality and panel
        data/clean/ols_fits.csv            light alone: every arm, HC1 and Conley errors
        data/clean/mgwr_fits.csv           the multiscale model, baseline and floor arm
        data/clean/place_fits.csv          place alone, and place and light with one slope
        data/clean/goal_fits.csv           Section 4.5: three models, every indicator and panel
        data/clean/goal_local.csv          Section 4.5: local slopes, every indicator and panel
        (data/clean/README.md is the hand-written codebook, not written here;
         it is asserted against the export in both real and fixture mode)

THREE ASSERTIONS, AND WHY EACH ONE EARNS ITS PLACE.

Counts are checked against `build_stats.json` rather than recomputed and
trusted, so an export that quietly loses rows fails here instead of shipping.

`municipalities.parquet` is written from the derived frame with no
transformation at all beyond column order, so a referee who runs the
replication package is running the analysis on the same values the paper used.

The codebook is parsed and compared against the actual columns. A codebook that
documents a column that no longer exists, or misses one that does, is worse
than no codebook, because a reader trusts it.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import config as C          # noqa: E402

CLEAN_MAX_MB = 10.0


def column_order() -> list[str]:
    """The exported column order, built from config so no name is typed twice."""
    cols = [C.unit_col(), C.name_col(), C.DEPT_ID, C.DEPT_NAME, *C.COORD_COLS]
    cols += [C.ids_col(y) for y in C.DEV_YEARS]
    cols += [C.ntl_year_col(y) for y in C.NTL_YEARS]
    cols += [C.y_col(p) for p in C.PANELS]
    cols += [C.x_col(p, a) for a in C.ARMS if a not in C.SAMPLE_ARMS for p in C.PANELS]
    # Section 4.5: each goal as its level in the two Atlas years, then its outcomes.
    for g in C.SDG_GOALS:
        cols += [C.goal_col(g, y) for y in C.DEV_YEARS]
        cols += [C.goal_y_col(g, p) for p in C.PANELS]
    return cols


def codebook_sections(readme: pathlib.Path) -> dict[str, set[str]]:
    """Map each documented file to the column names its codebook section lists.

    A section opens with `## Codebook: \\`file\\`` (optionally naming several
    files that share one table), and every row whose first cell is a backticked
    identifier documents a column. Parsing the prose rather than a separate
    machine-readable list means there is exactly one codebook, and it is the
    one a human reads.
    """
    sections: dict[str, set[str]] = {}
    current: list[str] = []
    for line in readme.read_text().splitlines():
        head = re.match(r"^##\s+Codebook:\s*(.+)$", line)
        if head:
            current = re.findall(r"`([^`]+)`", head.group(1))
            for f in current:
                sections.setdefault(f, set())
            continue
        if line.startswith("## "):
            current = []
            continue
        cell = re.match(r"^\|\s*`([A-Za-z0-9_]+)`\s*\|", line)
        if cell and current:
            for f in current:
                sections[f].add(cell.group(1))
    return sections


def main() -> None:
    C.ensure_dirs()
    stats = json.loads((C.DERIVED / C.BUILD_STATS).read_text())
    panel = pd.read_parquet(C.DERIVED / C.PANEL)
    ols = pd.read_parquet(C.DERIVED / C.OLS_FITS)
    mgwr = pd.read_parquet(C.DERIVED / C.MGWR_FITS)
    local = pd.read_parquet(C.DERIVED / C.MGWR_LOCAL)
    place = pd.read_parquet(C.DERIVED / C.PLACE_FITS)
    goal_fits = pd.read_parquet(C.DERIVED / C.GOAL_FITS)
    goal_local = pd.read_parquet(C.DERIVED / C.GOAL_LOCAL)

    assert len(panel) == stats["n_muni_panel"], (
        f"panel has {len(panel)} rows, build_stats records {stats['n_muni_panel']}; "
        "the export is not reading what 01_build wrote")
    for y in C.NTL_YEARS:
        got = int((panel[C.ntl_year_col(y)] == 0).sum())
        assert got == stats["zeros"][str(y)], f"zero-light count in {y} drifted"
    for g in C.SDG_GOALS:
        levels = panel[[C.goal_col(g, y) for y in C.DEV_YEARS]]
        want = stats["goals"][g]
        assert int(levels.notna().all(axis=1).sum()) == want["n_muni"], (
            f"SDG {int(g)}: municipalities with both years drifted from build_stats")
        assert (float(levels.min().min()), float(levels.max().max())) == (
            want["min"], want["max"]), f"SDG {int(g)}: the range drifted from build_stats"
    assert len(local) == len(panel) * len(C.PANELS), "local estimates lost rows"
    assert len(ols) == len(C.ARMS) * len(C.PANELS), "OLS fits lost cells"
    assert len(mgwr) == len(C.MGWR_ARMS) * len(C.PANELS), "MGWR fits lost cells"
    assert len(place) == len(C.PANELS), "place fits lost cells"
    assert len(goal_fits) == len(C.INDICATORS) * len(C.PANELS), "goal fits lost cells"
    assert len(goal_local) == len(panel) * len(C.INDICATORS) * len(C.PANELS), (
        "goal local slopes lost rows")

    order = column_order()
    extra = sorted(set(panel.columns) - set(order))
    assert not extra, (f"columns absent from column_order(): {extra}; add them there "
                       "and document them in data/clean/README.md")
    ordered = panel[order]

    exports = {
        "municipalities.parquet": ordered,
        "municipalities.csv": ordered,
        "mgwr_local.csv": local,
        "ols_fits.csv": ols,
        "mgwr_fits.csv": mgwr,
        "place_fits.csv": place,
        "goal_fits.csv": goal_fits,
        "goal_local.csv": goal_local,
    }
    ordered.to_parquet(C.CLEAN / "municipalities.parquet", index=False)
    for name, frame in exports.items():
        if name.endswith(".csv"):
            frame.to_csv(C.CLEAN / name, index=False, float_format="%.10g")

    readme = C.CODEBOOK
    if readme.exists():
        sections = codebook_sections(readme)
        for fname, frame in exports.items():
            documented = sections.get(fname)
            assert documented is not None, (
                f"data/clean/README.md has no '## Codebook: `{fname}`' section; "
                "every exported file is documented or it does not ship")
            actual = set(frame.columns)
            undocumented = sorted(actual - documented)
            stale = sorted(documented - actual)
            assert not undocumented and not stale, (
                f"the codebook for {fname} is out of step with the data. "
                f"Undocumented columns: {undocumented or 'none'}. "
                f"Documented but absent: {stale or 'none'}.")
    else:
        print("05_export_clean: WARNING no codebook at data/clean/README.md")

    size_mb = sum(p.stat().st_size for p in C.CLEAN.glob("*") if p.is_file()) / 1e6
    assert size_mb <= CLEAN_MAX_MB, (
        f"data/clean/ is {size_mb:.1f} MB, over the {CLEAN_MAX_MB:.0f} MB budget")

    print(f"05_export_clean: {len(ordered)} municipalities, {len(local)} local "
          f"estimates, {size_mb:.2f} MB -> {C.CLEAN}")


if __name__ == "__main__":
    main()
