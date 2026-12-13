"""Run the whole pipeline on the synthetic world and check it found the answers.

Every other suite in this directory tests a part. This one tests the joins
between the parts, which is where a pipeline actually breaks: a stage reads a
column the previous stage renamed, a gate is written but never called, a
figure draws from a stale annotation file.

The run is a SUBPROCESS, not an import. `code/config.py` reads the fixture
switch from the environment once, at import, so fixture mode has to reach a
fresh interpreter. Marked slow: six multiscale fits and two figure renders.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

import config as C

pytestmark = pytest.mark.slow

REPO = pathlib.Path(C.__file__).resolve().parents[1]
RUN_ALL = REPO / "code" / "run_all.py"
FIXTURE_OUT = REPO / "data" / "derived" / "_fixture_run"
COMMITTED = [REPO / "tables", REPO / "figures", REPO / "data" / "clean"]
TIMEOUT_SECONDS = 900


def tree_hash(dirs) -> dict[str, str]:
    out = {}
    for d in dirs:
        for p in sorted(d.rglob("*")):
            if p.is_file():
                out[str(p.relative_to(REPO))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


@pytest.fixture(scope="module")
def pipeline_run() -> dict:
    """Rebuild the fixture world from nothing, and return where it landed.

    THE RMTREE IS THE POINT. Leaving the previous run in place would let every
    assertion below pass against stale files written by a stage that has since
    stopped running.
    """
    if FIXTURE_OUT.exists():
        shutil.rmtree(FIXTURE_OUT)
    before = tree_hash(COMMITTED)
    result = subprocess.run([sys.executable, str(RUN_ALL), "--fixtures"], cwd=str(REPO),
                            capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    assert result.returncode == 0, (
        f"run_all.py --fixtures exited {result.returncode}\n"
        f"--- stdout ---\n{result.stdout[-4000:]}\n--- stderr ---\n{result.stderr[-4000:]}")
    derived = FIXTURE_OUT / "derived"
    return {
        "before": before,
        "after": tree_hash(COMMITTED),
        "derived": derived,
        "tables": FIXTURE_OUT / "tables",
        "figures": FIXTURE_OUT / "figures",
        "clean": FIXTURE_OUT / "clean",
        "panel": pd.read_parquet(derived / C.PANEL),
        "local": pd.read_parquet(derived / C.MGWR_LOCAL),
        "mgwr": pd.read_parquet(derived / C.MGWR_FITS),
        "place": pd.read_parquet(derived / C.PLACE_FITS),
        "report": (derived / C.VALIDATION_REPORT).read_text(),
    }


def test_committed_outputs_are_untouched(pipeline_run):
    """The interlock, proven: a fixture run changes no committed byte."""
    assert pipeline_run["before"] == pipeline_run["after"]


def test_every_stage_wrote_its_outputs(pipeline_run):
    for name in (C.PANEL, C.MUNI_GEO, C.MUNI_MAP, C.NATION_MAP, C.NTL_RASTERS, C.OLS_FITS,
                 C.MGWR_FITS, C.MGWR_LOCAL, C.PLACE_FITS, C.GOAL_FITS, C.GOAL_LOCAL,
                 C.BUILD_STATS, C.FIG_ANNOTATIONS, C.VALIDATION_REPORT, C.SUMMARY):
        assert (pipeline_run["derived"] / name).exists(), f"{name} was not written"
    for name in ("taba1_robustness.tex", "tabb1_estimates.tex", "tabb2_models.tex",
                 "tabb3_local.tex", C.ESTIMATES_TEX,
                 "table1_ols.csv", "table2_mgwr.csv", "mgwr_local_estimates.csv",
                 "tabc1_goals.tex", "tabc2_goals_change.tex", "tabc1_goals.csv"):
        assert (pipeline_run["tables"] / name).exists(), f"{name} was not written"
    for stem in ("figd1_ntl_raster", "figd2_sdg_map", "fig1_ols", "fig2_mgwr_slope",
                 "fig3_mgwr_fit", "fig4_compare", "fig5_goals_fit", "fig6_goals_slope",
                 "figc1_goals_scorecard", "figc2_goals_map_initial", "figc3_goals_map_final",
                 "figc4_goals_map_change"):
        for ext in ("pdf", "png"):
            assert (pipeline_run["figures"] / f"{stem}.{ext}").stat().st_size > 0
    for name in ("municipalities.parquet", "municipalities.csv", "mgwr_local.csv",
                 "ols_fits.csv", "mgwr_fits.csv", "place_fits.csv",
                 "goal_fits.csv", "goal_local.csv"):
        assert (pipeline_run["clean"] / name).exists(), f"clean/{name} was not written"


def test_validation_passed_and_skipped_only_expected_counts(pipeline_run):
    report = pipeline_run["report"]
    assert "FAIL" not in report
    for line in report.splitlines():
        if line.startswith("SKIP"):
            assert "fixture mode" in line, line


def test_panel_keeps_every_planted_municipality(pipeline_run, planted_truth):
    panel = pipeline_run["panel"]
    assert len(panel) == planted_truth["n_muni"]
    for year, n in planted_truth["zeros"].items():
        assert int((panel[C.ntl_year_col(int(year))] == 0).sum()) == n


def test_mgwr_recovers_the_planted_sign_change(pipeline_run, planted_truth):
    """Figure 2 exists to find where a slope reverses; here we know where it does."""
    local = pipeline_run["local"]
    for p in C.LEVEL_PANELS:
        sub = local[local["panel"] == p].set_index(C.unit_col())
        west = sub.loc[planted_truth["west_ids"], "b1_original"]
        east = sub.loc[planted_truth["east_ids"], "b1_original"]
        assert west.median() > 0 > east.median(), p
        assert (west > 0).mean() > 0.8 and (east < 0).mean() > 0.8, p


def test_mgwr_finds_significant_slopes_of_both_signs(pipeline_run):
    local = pipeline_run["local"]
    sub = local[local["panel"] == "initial"]
    assert ((sub["b1_original"] > 0) & sub["significant"]).any()
    assert ((sub["b1_original"] < 0) & sub["significant"]).any()


def test_no_baseline_bandwidth_sits_on_the_floor(pipeline_run):
    base = pipeline_run["mgwr"].query("arm == 'baseline'")
    assert (base["bw_intercept"] > base["bw_min"]).all()
    assert (base["bw_slope"] > base["bw_min"]).all()


def test_macros_are_letters_only_and_finite(pipeline_run):
    text = (pipeline_run["tables"] / C.ESTIMATES_TEX).read_text()
    defs = re.findall(r"\\newcommand\{\\([^}]*)\}\{(.*)\}", text)
    assert len(defs) > 50
    for name, value in defs:
        assert name.isalpha(), name
        assert "nan" not in value.lower(), f"{name} = {value}"


def test_tables_are_bare_tabulars_with_three_panel_columns(pipeline_run):
    for name in ("taba1_robustness.tex", "tabb1_estimates.tex", "tabb2_models.tex",
                 "tabb3_local.tex"):
        text = (pipeline_run["tables"] / name).read_text()
        assert "\\begin{table" not in text and "\\caption" not in text, name
        assert "\\begin{tabular}{lccc}" in text, name


def test_annotations_and_tables_agree(pipeline_run):
    """A figure can never disagree with the data files beside it."""
    ann = json.loads((pipeline_run["derived"] / C.FIG_ANNOTATIONS).read_text())
    t1 = pd.read_csv(pipeline_run["tables"] / "table1_ols.csv")
    np.testing.assert_allclose([ann["ols"][p]["b"] for p in C.PANELS], t1["b"], atol=1e-6)
    # Figure 1 prints the slope and the R-squared, at two decimals.
    assert [ann["ols"][p]["b_txt"] for p in C.PANELS] == [f"{v:.2f}" for v in t1["b"]]
    assert [ann["ols"][p]["r2_txt"] for p in C.PANELS] == [f"{v:.2f}" for v in t1["r2"]]
    # Figure 4 prints the R-squared of each of the four models.
    t2 = pd.read_csv(pipeline_run["tables"] / "table2_mgwr.csv")
    place = pipeline_run["place"].set_index("panel")
    for i, (p, r) in enumerate(zip(C.PANELS, ann["compare"]["fit"])):
        assert r["label"] == C.PANEL_SHORT[p]
        assert r["ols_txt"] == f"{t1['r2'].iloc[i]:.2f}"
        assert r["mgwr_txt"] == f"{t2['r2_mgwr'].iloc[i]:.2f}"
        assert r["place_txt"] == f"{place.loc[p, 'r2_place']:.2f}"
        assert r["mixed_txt"] == f"{place.loc[p, 'r2_mixed']:.2f}"
    for p, r in zip(C.PANELS, ann["compare"]["slope"]):
        assert r["mixed"] == pytest.approx(place.loc[p, "b_mixed"])


LEVELS = list(C.LEVEL_PANELS)
CHANGE = [p for p in C.PANELS if p not in C.LEVEL_PANELS]


def label_decimals(labels: list[str]) -> int:
    """The number of decimals a legend prints; one number for the whole legend."""
    ds = {len(num.split(".")[1]) for lab in labels for num in re.findall(r"\d+\.\d+", lab)}
    assert len(ds) == 1, labels
    return ds.pop()


@pytest.mark.parametrize("figure", ["sdg", "mgwr", "fit"])
def test_map_classes_cover_every_value_and_the_levels_share_them(pipeline_run, figure):
    """The Fisher-Jenks classes of Figures 2 and 3 (D-0034): k classes, one set
    pooled over the two levels and one of its own for the change, edges that
    hold each value, labels from the smallest and largest value held."""
    ann = json.loads((pipeline_run["derived"] / C.FIG_ANNOTATIONS).read_text())[figure]
    for p in LEVELS:
        assert ann[p]["breaks"] == ann[LEVELS[0]]["breaks"]
        assert ann[p]["labels"] == ann[LEVELS[0]]["labels"]
    for p in C.PANELS:
        a = ann[p]
        edges, cls, v = np.asarray(a["breaks"]), np.asarray(a["cls"]), np.asarray(a["value"])
        assert len(edges) == C.MAP_CLASSES + 1 and len(a["labels"]) == C.MAP_CLASSES, p
        # The first class runs from the minimum itself, so it alone may have
        # zero width: Fisher-Jenks can give a lone outlier a class of its own.
        assert np.diff(edges)[0] >= 0 and np.all(np.diff(edges)[1:] > 0), p
        assert cls.min() >= 0 and cls.max() < C.MAP_CLASSES, p
        lo, hi = edges[cls], edges[cls + 1]
        assert np.all((v <= hi + 1e-12) & ((v > lo) | (cls == 0) & (v >= lo - 1e-12))), p
    for group in (LEVELS, CHANGE):
        pooled = np.concatenate([ann[p]["value"] for p in group])
        allcls = np.concatenate([ann[p]["cls"] for p in group])
        labels = ann[group[0]]["labels"]
        assert ann[group[0]]["breaks"][0] == pooled.min()
        assert ann[group[0]]["breaks"][-1] == pytest.approx(pooled.max())
        d = label_decimals(labels)
        for c, label in enumerate(labels):
            held = pooled[allcls == c]
            if held.size:
                assert label == f"{held.min():.{d}f} to {held.max():.{d}f}", label


def test_a_legend_prints_three_decimals_only_where_two_cannot_tell_its_classes_apart(pipeline_run):
    """Two decimals is the house rule (D-0032); a map legend prints three only
    when two would print two labels alike, or one class as a single number
    (D-0034)."""
    ann = json.loads((pipeline_run["derived"] / C.FIG_ANNOTATIONS).read_text())
    for figure in ("mgwr", "fit"):
        for group in (LEVELS, CHANGE):
            a = [ann[figure][p] for p in group]
            labels = a[0]["labels"]
            d = label_decimals(labels)
            assert d in (2, 3), (figure, group, labels)
            if d == 2:
                continue
            values = np.concatenate([x["value"] for x in a])
            cls = np.concatenate([x["cls"] for x in a])
            ranges = [(values[cls == c].min(), values[cls == c].max())
                      for c in range(C.MAP_CLASSES) if (cls == c).any()]
            two = [f"{lo:.2f} to {hi:.2f}" for lo, hi in ranges]
            assert (len(set(two)) < len(two)
                    or any(lo < hi and f"{lo:.2f}" == f"{hi:.2f}" for lo, hi in ranges)), labels


def test_figures_2_and_3_white_out_the_same_insignificant_slopes(pipeline_run):
    """Both maps leave white exactly the municipalities whose local slope is
    not significant at the corrected level (D-0035)."""
    ann = json.loads((pipeline_run["derived"] / C.FIG_ANNOTATIONS).read_text())
    local = pipeline_run["local"]
    for p in C.PANELS:
        sub = local[local["panel"] == p]
        flags = sub["significant"].astype(bool).tolist()
        assert ann["mgwr"][p]["sig"] == flags, p
        assert ann["fit"][p]["sig"] == flags, p


def test_figure_4_carries_each_model_and_its_interval(pipeline_run):
    """Each slope sits inside its 95 percent interval and the local range
    holds its median; every R2 is a share, and the ceiling flag is recorded."""
    ann = json.loads((pipeline_run["derived"] / C.FIG_ANNOTATIONS).read_text())["compare"]
    assert ann["labels"] == C.MODEL_LABELS
    for r in ann["slope"]:
        assert r["ols_lo"] < r["ols"] < r["ols_hi"]
        assert r["mixed_lo"] < r["mixed"] < r["mixed_hi"]
        assert r["min"] <= r["med"] <= r["max"]
    for r in ann["fit"]:
        for k in ("ols", "place", "mixed", "mgwr"):
            assert 0.0 <= r[k] <= 1.0, (r["label"], k)
    t2 = pd.read_csv(pipeline_run["tables"] / "table2_mgwr.csv")
    assert t2["slope_at_ceiling"].dtype == bool
    assert (t2["slope_at_ceiling"] == (t2["bw_slope"] >= t2["n"] - 1)).all()


def test_local_r2_and_what_light_adds(pipeline_run):
    local = pipeline_run["local"]
    for col in ("local_r2", "local_r2_place"):
        assert np.isfinite(local[col]).all(), col
        assert (local[col] <= 1.0).all(), col
    np.testing.assert_allclose(local["local_r2_gain"],
                               local["local_r2"] - local["local_r2_place"], rtol=0, atol=1e-12)


def test_every_printed_decimal_has_two_places(pipeline_run):
    """The house rule (style guide, rule 9; D-0032): every decimal the paper
    prints has two places. The log offset keeps the three it was chosen with,
    which is why it is exempt here by name; a map legend that two decimals
    cannot tell apart has its own test (D-0034)."""
    tables = pipeline_run["tables"]
    pattern = re.compile(r"(?<![\d.])\d+\.\d+(?![\d.])")
    defs = re.findall(r"\\newcommand\{\\([^}]*)\}\{(.*)\}",
                      (tables / C.ESTIMATES_TEX).read_text())
    offset = dict(defs)["logOffset"]     # also printed in a Table A.1 row label
    for name in ("taba1_robustness.tex", "tabb1_estimates.tex", "tabb2_models.tex",
                 "tabb3_local.tex"):
        for num in pattern.findall((tables / name).read_text()):
            assert num == offset or len(num.split(".")[1]) == 2, f"{name}: {num}"
    for macro, value in defs:
        if macro == "logOffset":
            continue
        for num in pattern.findall(value):
            assert len(num.split(".")[1]) == 2, f"{macro} = {value}"
    ann = json.loads((pipeline_run["derived"] / C.FIG_ANNOTATIONS).read_text())
    texts = [ann["ols"][p][k] for p in C.PANELS for k in ("b_txt", "r2_txt")]
    # Map legends are checked by the test above: two decimals, or three where
    # two cannot tell their classes apart (D-0034).
    texts += [r[k] for r in ann["compare"]["slope"]
              for k in ("min_txt", "med_txt", "max_txt", "ols_txt", "mixed_txt")]
    texts += [r[k] for r in ann["compare"]["fit"]
              for k in ("ols_txt", "place_txt", "mixed_txt", "mgwr_txt")]
    for t in texts:
        for num in pattern.findall(t):
            assert len(num.split(".")[1]) == 2, t


def test_the_index_maps_colour_every_municipality_with_its_own_value(pipeline_run):
    """The maps of the Data section show the index itself, with no white."""
    ann = json.loads((pipeline_run["derived"] / C.FIG_ANNOTATIONS).read_text())["sdg"]
    panel = pd.read_parquet(pipeline_run["derived"] / C.PANEL)
    for p in C.PANELS:
        assert all(ann[p]["sig"]), p
        np.testing.assert_allclose(ann[p]["value"], panel[C.y_col(p)].to_numpy(float))


def test_the_light_rasters_are_the_two_years_and_their_difference(pipeline_run):
    """Inside Bolivia the change is exactly final minus initial, pixel by pixel,
    and the drawing copies keep the brightest light of every block (D-0038)."""
    r = np.load(pipeline_run["derived"] / C.NTL_RASTERS)
    np.testing.assert_allclose(r["inside_change"], r["inside_final"] - r["inside_initial"],
                               atol=1e-5)
    assert np.nanmax(r["initial"]) == pytest.approx(float(r["inside_initial"].max()))
    assert np.nanmax(r["final"]) == pytest.approx(float(r["inside_final"].max()))
    assert np.nanmin(r["change"]) == pytest.approx(float(r["inside_change"].min()))
    assert np.nanmax(r["change"]) == pytest.approx(float(r["inside_change"].max()))
    assert r["initial"].shape == r["final"].shape == r["change"].shape == r["log_change"].shape
    floor = C.NTL_STRETCH["floor"]
    either = (r["inside_initial"] >= floor) | (r["inside_final"] >= floor)
    eps = float(r["eps"])
    np.testing.assert_allclose(
        r["inside_log_change"][either],
        np.log((r["inside_final"][either] + eps) / (r["inside_initial"][either] + eps)),
        rtol=1e-5)
    assert np.isnan(r["inside_log_change"][~either]).all()

# --------------------------------------------------------------------------- #
# Section 4.5: the goal indices (issue #16)
# --------------------------------------------------------------------------- #
def test_goal_fits_cover_every_indicator_and_panel(pipeline_run):
    fits = pd.read_parquet(pipeline_run["derived"] / C.GOAL_FITS)
    local = pd.read_parquet(pipeline_run["derived"] / C.GOAL_LOCAL)
    assert len(fits) == len(C.INDICATORS) * len(C.PANELS)
    assert set(fits["indicator"]) == set(C.INDICATORS)
    assert len(local) == len(pipeline_run["panel"]) * len(C.INDICATORS) * len(C.PANELS)
    assert np.allclose(fits["gain_loo"], fits["loo_r2_mgwr"] - fits["loo_r2_place"])
    # The standardized interval is the original one, rescaled: same sign, same order.
    assert (fits["ci_lo_ols_std"] <= fits["b_ols_std"]).all()
    assert (fits["b_ols_std"] <= fits["ci_hi_ols_std"]).all()
    assert (np.sign(fits["b_ols"]) == np.sign(fits["b_ols_std"])).all()


def test_the_total_row_is_the_fit_of_figure_4(pipeline_run):
    """03_analyze.py fails if the refit of the total differs; this reads the files."""
    fits = pd.read_parquet(pipeline_run["derived"] / C.GOAL_FITS)
    total = fits[fits["indicator"] == C.TOTAL].set_index("panel")
    mgwr = pipeline_run["mgwr"].query("arm == 'baseline'").set_index("panel")
    place = pipeline_run["place"].set_index("panel")
    for p in C.PANELS:
        assert total.loc[p, "loo_r2_mgwr"] == pytest.approx(mgwr.loc[p, "loo_r2_mgwr"], abs=1e-10)
        assert total.loc[p, "loo_r2_ols"] == pytest.approx(mgwr.loc[p, "loo_r2_ols"], abs=1e-10)
        assert total.loc[p, "loo_r2_place"] == pytest.approx(place.loc[p, "loo_r2_place"], abs=1e-10)


def test_goal_local_slopes_follow_the_planted_sign_of_each_goal(pipeline_run, planted_truth):
    """Each goal was planted as the local slope times its own scale.

    Where the scale is large enough to be found, the local slopes of the goal
    must rise with the planted slope when the scale is positive, and fall when
    it is negative.
    """
    local = pipeline_run["local"]
    goal_local = pd.read_parquet(pipeline_run["derived"] / C.GOAL_LOCAL)
    truth = pd.Series(planted_truth["true_slope"])
    checked = 0
    for g, scale in planted_truth["goal_scale"].items():
        if abs(scale) < 0.5:
            continue
        sub = goal_local.query("indicator == @g and panel == 'initial'").set_index(C.unit_col())
        r = np.corrcoef(sub["b1_std"], truth.loc[sub.index])[0, 1]
        assert np.sign(r) == np.sign(scale) and abs(r) > 0.5, (g, scale, r)
        checked += 1
    assert checked >= 8
    assert len(local)   # the total's own local slopes were written as well


def test_goal_table_has_a_block_per_panel_and_a_row_per_indicator(pipeline_run):
    tex = "".join((pipeline_run["tables"] / f).read_text()
                  for f in ("tabc1_goals.tex", "tabc2_goals_change.tex"))
    assert tex.count("\\begin{tabular}") == 2 and "\\caption" not in tex
    for p in C.PANELS:
        assert C.PANEL_LABELS[p] in tex
    for ind in C.INDICATORS:
        assert tex.count(C.indicator_label(ind).split(":")[0] + (":" if ind != C.TOTAL else "")) \
            >= len(C.PANELS)


def test_goal_annotations_list_every_indicator_in_one_order(pipeline_run):
    """Figures 7 and 8, the scorecard and the maps share one row order: the
    total first, then the goals by the left-out R2 of light alone in 2012."""
    ann = json.loads((pipeline_run["derived"] / C.FIG_ANNOTATIONS).read_text())
    rows, maps = ann["goals"], ann["goal_maps"]
    assert rows["order"][0] == C.TOTAL and sorted(rows["order"]) == sorted(C.INDICATORS)
    assert maps["order"] == rows["order"]
    first = [r["ols_loo"] for r in rows["rows"][C.GOAL_ORDER_PANEL][1:]]
    assert first == sorted(first, reverse=True)
    for p in C.PANELS:
        assert [r["indicator"] for r in rows["rows"][p]] == rows["order"]
        m = maps["panels"][p]
        assert set(m["maps"]) == set(C.INDICATORS)
        assert all(len(v["cls"]) == len(pipeline_run["panel"]) for v in m["maps"].values())
        assert all(0 <= c < len(m["labels"]) for v in m["maps"].values() for c in v["cls"])
    # The two levels share one set of classes, as in Figure 5.
    assert maps["panels"]["initial"]["labels"] == maps["panels"]["final"]["labels"]
