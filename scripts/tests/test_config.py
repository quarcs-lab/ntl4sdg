"""Hold `code/config.py` to the promise it makes in its own docstring.

The promise is that a methodological choice is made in exactly one place. The
expensive half of that promise is negative: no OTHER module may name a raw
column, because a stage that hard-codes one keeps reading the old column after
the config changes, and it does so without any error. The first test below is
the only thing that enforces it.

The remaining tests guard the shapes the rest of the pipeline assumes: macro
maps that are letters only, robustness arms that each change exactly one thing,
a log offset that matches what the fixture world planted, and journal limits
that ship unset.
"""
from __future__ import annotations

import ast
import json
import pathlib

import numpy as np
import pytest

import config as C

CODE_DIR = pathlib.Path(C.__file__).resolve().parent

# Dictionaries whose STRING SUBSCRIPTS are role names rather than column names.
ROLE_MAPS = ("RAW_COLS", "RAW_FILES")

# Literals that are deliberate, itemised with the reason each one is safe.
# Anything not on this list fails the test.
ALLOWED_LITERALS: dict[str, dict[str, str]] = {}


# --------------------------------------------------------------------------- #
# the literal-column detector
# --------------------------------------------------------------------------- #
def _role_subscripts(tree: ast.AST) -> set[int]:
    """Ids of string constants used to index a role map, such as RAW_COLS["dev"]."""
    keep: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Subscript):
            continue
        target = node.value
        name = (target.attr if isinstance(target, ast.Attribute)
                else target.id if isinstance(target, ast.Name) else "")
        if name in ROLE_MAPS and isinstance(node.slice, ast.Constant):
            keep.add(id(node.slice))
    return keep


def _docstring_ids(tree: ast.AST) -> set[int]:
    """Ids of docstring nodes, which are prose and may name a column."""
    out: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            if (node.body and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)):
                out.add(id(node.body[0].value))
    return out


def literal_column_hits(path: pathlib.Path, raw_names: set[str]) -> list[tuple[int, str]]:
    """Every raw column name written as an executable string literal."""
    tree = ast.parse(path.read_text(), filename=str(path))
    skip = _docstring_ids(tree) | _role_subscripts(tree)
    hits = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and id(node) not in skip and node.value in raw_names):
            hits.append((node.lineno, node.value))
    return sorted(hits)


def raw_names() -> set[str]:
    return set(C.RAW_COLS.values())


def scanned_modules() -> list[pathlib.Path]:
    """Every module in code/ (and code/tools/) except config.py, which owns the names."""
    mods = list(CODE_DIR.glob("*.py")) + list((CODE_DIR / "tools").glob("*.py"))
    return sorted(p for p in mods if p.name != "config.py")


# --------------------------------------------------------------------------- #
# the tests
# --------------------------------------------------------------------------- #
def test_no_literal_column_names():
    """No module outside config.py writes a raw column name as a literal."""
    names = raw_names()
    assert names, "config names no raw columns, so this test proves nothing"
    offences: list[str] = []
    for path in scanned_modules():
        allowed = ALLOWED_LITERALS.get(path.name, {})
        for line, name in literal_column_hits(path, names):
            if name not in allowed:
                offences.append(f"{path.name}:{line} writes the raw column name {name!r}. "
                                "Reach it through config instead.")
    assert not offences, "\n".join(offences)


def test_the_literal_detector_actually_bites(tmp_path):
    """A counter-test: the scan must flag a literal that is really there."""
    offender = tmp_path / "offender.py"
    offender.write_text(
        '"""A docstring naming index_sdg, which must NOT be flagged."""\n'
        "def go(df):\n"
        f"    return df[{C.dev_col()!r}].mean()\n")
    hits = literal_column_hits(offender, raw_names())
    assert [name for _, name in hits] == [C.dev_col()]


@pytest.mark.parametrize("mapping", ["PANEL_MACRO", "ARM_MACRO", "MGWR_ARM_MACRO"])
def test_macro_maps_are_letters_only(mapping):
    """A macro token with a digit compiles in LaTeX and prints the wrong thing."""
    for key, value in getattr(C, mapping).items():
        assert value == "" or value.isalpha(), f"{mapping}[{key!r}] is {value!r}"


def test_every_panel_and_arm_is_labelled():
    for p in C.PANELS:
        assert p in C.PANEL_LABELS and p in C.PANEL_MACRO
        assert p in C.XLABELS and p in C.YLABELS
    for arm in C.ARMS:
        assert arm in C.ARM_LABELS and arm in C.ARM_MACRO
    for arm in C.MGWR_ARMS:
        assert arm in C.MGWR_ARM_LABELS and arm in C.MGWR_ARM_MACRO
    assert set(C.LEVEL_PANELS) <= set(C.PANELS)


def test_each_robustness_arm_changes_exactly_one_thing():
    """An arm that changed two things at once could not be read as a test of either."""
    base = C.ARMS[C.BASELINE_ARM]
    for arm in C.ROBUSTNESS_ARMS:
        spec = C.ARMS[arm]
        if spec["transform"] != base["transform"]:
            assert spec["base_year"] == base["base_year"], arm
        else:
            # The chain across the 2017 step and the sample of lit
            # municipalities are the two other single changes (D-0040).
            changed = [k for k in ("c", "base_year", "chain") if spec.get(k) != base.get(k)]
            changed += ["sample"] if arm in C.SAMPLE_ARMS else []
            assert len(changed) == 1, f"arm {arm} changes {changed}"


def test_light_transform_keeps_zero_light_municipalities():
    """A1: the whole point of the offset is that a zero stays finite."""
    zeros = np.zeros(3)
    for arm in C.ARMS:
        assert np.isfinite(C.light_transform(zeros, arm)).all(), arm
    assert C.light_transform([0.0])[0] == pytest.approx(np.log(C.LOG_OFFSET_C))
    assert C.light_transform([0.0], "asinh")[0] == 0.0


def test_light_years_of_each_panel():
    assert C.light_years("initial") == (C.INITIAL_YEAR,)
    assert C.light_years("final") == (C.FINAL_YEAR,)
    assert C.light_years("change") == (C.INITIAL_YEAR, C.FINAL_YEAR)
    assert C.light_years("change", "base") == (C.ALT_BASE_YEAR, C.FINAL_YEAR)


def test_fixture_world_plants_the_configured_offset(planted_truth):
    """The generator builds y from ln(ntl + c); its c must be the pipeline c."""
    assert planted_truth["log_offset"] == C.LOG_OFFSET_C


def test_fixture_mode_redirects_every_output(repo_root):
    """The interlock: in fixture mode no output path is a committed directory."""
    assert C.FIXTURE_MODE
    for d in (C.DERIVED, C.TABLES, C.FIGURES, C.CLEAN):
        assert "_fixture_run" in d.parts, d
    assert "generated" in C.RAW.parts


def test_bandwidth_floor_is_below_the_package_default():
    """The baseline exists to let the search go below mgwr's floor of 44."""
    assert 2 < C.MGWR_BW_MIN < 44
    assert C.MGWR_ARMS["baseline"]["bw_min"] == C.MGWR_BW_MIN
    assert C.MGWR_ARMS["pkgfloor"]["bw_min"] is None


def test_journal_limits_name_their_journal():
    """A ceiling is armed only for a named journal, and only as a positive count.

    The template ships every value as None, so each gate reports SKIP. Once a
    journal is chosen (D-0048: LAJED), its name must be set with its ceilings,
    so a reader of the --submission report knows whose limits were checked.
    """
    set_values = {k: v for k, v in C.JOURNAL.items()
                  if v is not None and k != "name"}
    if C.JOURNAL.get("name") is None:
        assert not set_values, f"ceilings set with no journal named: {set_values}"
    for key, value in set_values.items():
        assert isinstance(value, int) and value > 0, (key, value)


def test_planted_truth_is_well_formed(planted_truth):
    assert planted_truth["n_muni"] == len(planted_truth["true_slope"])
    assert planted_truth["west_ids"] and planted_truth["east_ids"]
    json.dumps(planted_truth)


def test_goal_names_are_the_titles_the_observatory_gives_them():
    """config.INDICATOR_NAMES types each goal title; the pinned metadata is the truth."""
    raw = pathlib.Path(C.__file__).resolve().parents[1] / "data" / "raw" / C.GOAL_DIR
    for g in C.SDG_GOALS:
        meta = json.loads((raw / f"sdg{g}" / "datapackage.json").read_text())
        field = next(f for f in meta["resources"][0]["schema"]["fields"]
                     if f["name"] == f"index_sdg{int(g)}")
        assert field["title"] == f"{C.INDICATOR_NAMES[g]} index (0-100)", g


def test_indicators_are_the_total_then_the_goals_in_order():
    assert C.INDICATORS[0] == C.TOTAL
    assert list(C.INDICATORS[1:]) == sorted(C.SDG_GOALS)
    assert len(C.SDG_GOALS) == 15 and "12" not in C.SDG_GOALS and "14" not in C.SDG_GOALS
