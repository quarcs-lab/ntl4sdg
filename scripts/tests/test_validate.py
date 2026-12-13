"""Each validation gate must FAIL on the defect it exists to catch.

A gate that has never been seen failing is a gate nobody knows works. These
tests read the synthetic raw files, plant one defect at a time, and call the
gate functions of `code/02_validate.py` directly, asserting that the expected
gate, and only a gate with that label, reports a failure.
"""
from __future__ import annotations

import importlib.util
import pathlib

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

import config as C

STAGE = pathlib.Path(C.__file__).resolve().parent / "02_validate.py"


def fresh_validate():
    """A fresh copy of the stage, so REPORT and FAILURES start empty."""
    spec = importlib.util.spec_from_file_location("validate_under_test", STAGE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def raw(planted_truth):
    unit = C.unit_col()
    return dict(
        sdg=pd.read_csv(C.raw_path("sdg"), dtype={unit: str}),
        ntl=pd.read_csv(C.raw_path("ntl"), usecols=[unit, C.time_col(), C.ntl_col()],
                        dtype={unit: str}),
        muni=gpd.read_file(C.raw_path("muni")),
        dept=gpd.read_file(C.raw_path("dept")),
    )


def run_gate_a(raw, **override):
    v = fresh_validate()
    frames = {**raw, **override}
    v.gate_a(frames["sdg"], frames["ntl"], frames["muni"], frames["dept"])
    return v


def failed_labels(v) -> set[str]:
    return {f.split()[0] for f in v.FAILURES}


def test_clean_fixture_passes_gate_a(raw):
    v = run_gate_a(raw)
    assert not v.FAILURES, v.FAILURES


def test_a1_catches_a_duplicated_municipality_year(raw):
    sdg = pd.concat([raw["sdg"], raw["sdg"].iloc[[0]]])
    assert "A1" in failed_labels(run_gate_a(raw, sdg=sdg))


def test_a2_catches_a_renamed_column(raw):
    """A2 names the missing column before a later gate trips over it.

    The later gates then raise a KeyError, which is the loud failure wanted:
    the report already says which name to map in config.RAW_COLS.
    """
    sdg = raw["sdg"].rename(columns={C.dev_col(): C.dev_col() + "_renamed"})
    v = fresh_validate()
    with pytest.raises(KeyError):
        v.gate_a(sdg, raw["ntl"], raw["muni"], raw["dept"])
    assert "A2" in failed_labels(v)
    assert any(C.dev_col() in f for f in v.FAILURES)


def test_a3_catches_a_municipality_missing_from_one_source(raw):
    unit = C.unit_col()
    drop = raw["ntl"][unit].iloc[0]
    ntl = raw["ntl"][raw["ntl"][unit] != drop]
    assert "A3" in failed_labels(run_gate_a(raw, ntl=ntl))


def test_a5_catches_a_missing_index_value(raw):
    sdg = raw["sdg"].copy()
    sdg.loc[sdg[C.time_col()] == C.INITIAL_YEAR, C.dev_col()] = \
        sdg.loc[sdg[C.time_col()] == C.INITIAL_YEAR, C.dev_col()].mask(
            np.arange((sdg[C.time_col()] == C.INITIAL_YEAR).sum()) == 0)
    assert "A5" in failed_labels(run_gate_a(raw, sdg=sdg))


def test_a6_catches_an_index_outside_its_scale(raw):
    sdg = raw["sdg"].copy()
    sdg.loc[sdg.index[0], C.dev_col()] = 140.0
    assert "A6" in failed_labels(run_gate_a(raw, sdg=sdg))


def test_a7_catches_a_changed_zero_count(raw, planted_truth, monkeypatch):
    """With the expected counts configured, one more dark municipality fails A7."""
    monkeypatch.setitem(C.EXPECTED, "zeros_initial", planted_truth["zeros"]["2012"])
    monkeypatch.setitem(C.EXPECTED, "zeros_final", planted_truth["zeros"]["2024"])
    assert not run_gate_a(raw).FAILURES
    ntl = raw["ntl"].copy()
    lit = (ntl[C.time_col()] == C.INITIAL_YEAR) & (ntl[C.ntl_col()] > 0)
    ntl.loc[ntl.index[lit][0], C.ntl_col()] = 0.0
    assert "A7" in failed_labels(run_gate_a(raw, ntl=ntl))


def test_expected_counts_match_the_planted_world(raw, planted_truth, monkeypatch):
    """Configure every expected value from the planted truth: all of gate A passes."""
    for key, val in (("n_muni", planted_truth["n_muni"]), ("n_dept", planted_truth["n_dept"]),
                     ("zeros_initial", planted_truth["zeros"]["2012"]),
                     ("zeros_final", planted_truth["zeros"]["2024"]),
                     ("ids_min", planted_truth["ids_min"]),
                     ("ids_max", planted_truth["ids_max"])):
        monkeypatch.setitem(C.EXPECTED, key, val)
    v = run_gate_a(raw)
    assert not v.FAILURES, v.FAILURES
    assert not any(line.startswith("SKIP") for line in v.REPORT)


# --------------------------------------------------------------------------- #
# Gate F: the goal indices of Section 4.5 (issue #16)
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def goals(planted_truth):
    unit = C.unit_col()
    return {g: pd.read_csv(C.goal_raw_path(g), dtype={unit: str}) for g in C.SDG_GOALS}


def goal_panel(goals) -> pd.DataFrame:
    """The goal outcomes as 01_build stores them, rebuilt here by a pivot."""
    unit, time = C.unit_col(), C.time_col()
    out = None
    for g, df in goals.items():
        wide = df.pivot(index=unit, columns=time, values=C.goal_dev_col(g))
        part = pd.DataFrame({
            C.goal_y_col(g, "initial"): wide[C.INITIAL_YEAR],
            C.goal_y_col(g, "final"): wide[C.FINAL_YEAR],
            C.goal_y_col(g, "change"): wide[C.FINAL_YEAR] - wide[C.INITIAL_YEAR]})
        out = part if out is None else out.join(part)
    return out.reset_index().rename(columns={"index": unit})


def run_gate_f(raw, goals, panel=None, **override):
    v = fresh_validate()
    frames = {**goals, **override}
    v.gate_f(frames, raw["muni"], goal_panel(goals) if panel is None else panel)
    return v


def test_clean_fixture_passes_gate_f(raw, goals):
    v = run_gate_f(raw, goals)
    assert not v.FAILURES, v.FAILURES
    assert sum(line.startswith("PASS") for line in v.REPORT) >= 8


def test_f2_catches_a_renamed_goal_column_and_names_the_goal(raw, goals):
    g = C.SDG_GOALS[3]
    df = goals[g].rename(columns={C.goal_dev_col(g): "renamed"})
    v = run_gate_f(raw, goals, **{g: df})
    assert failed_labels(v) == {"F2"}
    assert f"SDG {int(g)}" in v.FAILURES[0]


def test_f3_catches_a_municipality_missing_from_one_goal(raw, goals):
    unit, g = C.unit_col(), C.SDG_GOALS[-1]
    df = goals[g][goals[g][unit] != goals[g][unit].iloc[0]]
    assert {"F3", "F4"} <= failed_labels(run_gate_f(raw, goals, **{g: df}))


def test_f4_catches_a_missing_goal_value(raw, goals):
    g = C.SDG_GOALS[0]
    df = goals[g].copy()
    df.loc[df.index[0], C.goal_dev_col(g)] = np.nan
    assert "F4" in failed_labels(run_gate_f(raw, goals, **{g: df}))


def test_f5_catches_a_goal_outside_its_scale(raw, goals):
    g = C.SDG_GOALS[7]
    df = goals[g].copy()
    df.loc[df.index[0], C.goal_dev_col(g)] = -3.0
    assert "F5" in failed_labels(run_gate_f(raw, goals, **{g: df}))


def test_f6_catches_a_change_the_build_got_wrong(raw, goals):
    panel = goal_panel(goals)
    col = C.goal_y_col(C.SDG_GOALS[5], "change")
    panel.loc[0, col] += 0.1
    assert failed_labels(run_gate_f(raw, goals, panel=panel)) == {"F6"}
