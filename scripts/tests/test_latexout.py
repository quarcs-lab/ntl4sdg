"""Check the two contracts `code/latexout.py` states in its docstring.

The first contract is that emitters produce BARE tabulars. The manuscript owns
the float, the caption and the notes, so a generated file must never contain a
`table` environment. If one did, fixing a caption typo would mean editing a
generated file, which is the one thing the repository forbids.

The second contract is that a macro name is letters only. LaTeX has no control
word containing a digit, so a name such as `betaEarly1` is read as `\\betaEarly`
followed by the character 1. That compiles, prints the wrong thing, and gives
no warning, which is why `write_macros` raises instead of trusting the caller.

The formatting helpers are checked here too. They decide what a reader sees, so
a dash that became a blank or a p-value that rounded to zero would misreport a
result while every count in the pipeline stayed correct.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import latexout as L


# --------------------------------------------------------------------------- #
# formatting
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("value,decimals,expected", [
    (1.23456, 3, "1.235"),
    (-0.0125, 4, "-0.0125"),
    (0.0, 2, "0.00"),
    (2.0, 0, "2"),
])
def test_num_formats_to_the_requested_precision(value, decimals, expected):
    assert L.num(value, decimals) == expected


def test_num_defaults_to_two_decimals():
    """Two decimals is the house rule for every printed decimal (D-0032)."""
    assert L.num(1.23456) == "1.23"
    assert L.cell(0.3333) == "0.33"


@pytest.mark.parametrize("value,expected", [(-0.135, "$-$0.14"), (0.5, "0.50")])
def test_cell_prints_a_true_minus_sign(value, expected):
    """A table cell gets a typeset minus; a hyphen prints short and misaligns."""
    assert L.cell(value) == expected


@pytest.mark.parametrize("missing", [None, float("nan"), np.nan])
def test_num_prints_a_dash_for_a_missing_value(missing):
    """A dash reads as not applicable; a blank reads as an omission.

    An unidentified cell is not applicable, so it must not look like something
    the author forgot to fill in.
    """
    assert L.num(missing) == "--"


@pytest.mark.parametrize("value,expected", [
    (1234, "1,234"), (7, "7"), (1234567, "1,234,567"), (12.0, "12"),
])
def test_num_int_groups_thousands(value, expected):
    assert L.num_int(value) == expected


@pytest.mark.parametrize("missing", [None, float("nan")])
def test_num_int_prints_a_blank_for_a_missing_count(missing):
    """A count row is blank rather than dashed, because a missing count is
    structural: that column simply has no such row. The two conventions differ
    on purpose, and this test records which is which."""
    assert L.num_int(missing) == ""


@pytest.mark.parametrize("p,expected", [
    (0.0001, "***"), (0.009, "***"), (0.01, "**"), (0.049, "**"),
    (0.05, "*"), (0.099, "*"), (0.10, ""), (0.5, ""),
])
def test_stars_use_the_conventional_thresholds(p, expected):
    """The boundaries are strict, so p exactly 0.01 earns two stars not three."""
    assert L.stars(p) == expected


@pytest.mark.parametrize("missing", [None, float("nan")])
def test_stars_are_blank_for_a_missing_p_value(missing):
    assert L.stars(missing) == ""


def test_pfmt_never_claims_a_p_value_of_zero():
    """A rounded p-value of 0.000 asserts something that is never true.

    The macro therefore carries the relation as well as the number, so a very
    small p-value prints as a strict inequality and the prose stays honest.
    """
    assert L.pfmt(1e-9) == "< 0.01"
    assert L.pfmt(0.0004) == "< 0.01"
    assert L.pfmt(0.0321) == "= 0.03"
    assert L.pfmt(float("nan")) == "= --"


@pytest.mark.parametrize("raw,expected", [
    ("R&D", r"R\&D"),
    ("50%", r"50\%"),
    ("own_early", r"own\_early"),
    ("#1", r"\#1"),
    ("$5", r"\$5"),
    ("a<b>c", r"a\textless{}b\textgreater{}c"),
    ("Côte d'Ivoire", "Côte d'Ivoire"),
])
def test_esc_escapes_every_character_latex_would_misread(raw, expected):
    """An unescaped ampersand in a country name silently adds a column.

    The row then has more cells than the tabular has columns, and LaTeX fails
    with an error pointing at the generated file rather than at the data.
    """
    assert L.esc(raw) == expected


def test_esc_turns_a_missing_value_into_an_empty_cell():
    assert L.esc(None) == ""
    assert L.esc(float("nan")) == ""


# --------------------------------------------------------------------------- #
# macros
# --------------------------------------------------------------------------- #
def test_write_macros_emits_one_newcommand_per_entry(tmp_path):
    path = tmp_path / "estimates.tex"
    L.write_macros(path, {"betaOne": "1.234", "seOne": "0.567"})
    text = path.read_text()
    assert r"\newcommand{\betaOne}{1.234}" in text
    assert r"\newcommand{\seOne}{0.567}" in text


# KNOWN GAP, recorded rather than asserted. The guard is `str.isalpha()`, and
# Python counts a letter such as "é" as alphabetic, so `\béta` passes it and
# then misbehaves under a LaTeX engine that expects an ASCII control word. No
# macro the pipeline assembles is non-ASCII, so nothing in the paper is at
# risk today. The narrow fix belongs in `latexout.write_macros`, which is why
# this note is a comment and not a test that would cement the behaviour.
@pytest.mark.parametrize("bad", ["beta1", "beta_one", "beta one", "betaOne!",
                                 "", "beta-two", "3beta"])
def test_write_macros_raises_on_a_name_that_is_not_letters_only(tmp_path, bad):
    """A digit in a macro name compiles and prints the wrong thing.

    Raising here means the bad name can never reach the manuscript, which is
    the only place where the mistake would be expensive to find.
    """
    with pytest.raises(ValueError, match="letters only"):
        L.write_macros(tmp_path / "bad.tex", {bad: "1.0"})


def test_write_macros_refuses_before_writing_anything(tmp_path):
    """A rejected batch must not leave a half-written file behind.

    A file holding the macros defined before the bad one would compile, so the
    build would carry on with a silently truncated set of numbers.
    """
    path = tmp_path / "partial.tex"
    with pytest.raises(ValueError):
        L.write_macros(path, {"good": "1", "bad9": "2"})
    assert not path.exists()


# --------------------------------------------------------------------------- #
# the banner and the bare-tabular contract
# --------------------------------------------------------------------------- #
class FakeFit:
    """The minimal interface every emitter consumes.

    `latexout` reads only params, bse, pvalues and nobs, so a `statsmodels`
    result and an `estimators.Fit` are interchangeable. Building the smallest object
    that satisfies the contract is what proves the contract is really that
    small.
    """

    def __init__(self, coef=1.5, se=0.25, p=0.004, nobs=744):
        self.params = pd.Series({"const": 0.1, "k": coef})
        self.bse = pd.Series({"const": 0.05, "k": se})
        self.pvalues = pd.Series({"const": 0.6, "k": p})
        self.nobs = nobs


def emitted_files(tmp_path) -> dict[str, str]:
    """Write one file with every emitter and return the text of each."""
    fit = FakeFit()
    frame = pd.DataFrame({"Stage": ["Raw", "Clean"], "Countries": ["185", "144"]})

    L.regression_table(
        tmp_path / "reg.tex", [fit, fit], ["(1)", "(2)"], ["k"],
        {"k": "Capital term"},
        [("Countries", ["62", "62"]), ("Observations", ["744", "744"])],
        dep_var="log income", size="footnotesize")
    L.grid_table(
        tmp_path / "grid.tex", ["Within"], ["Early"], {("Within", "Early"): fit},
        coef_key="k")
    L.raw_tabular(tmp_path / "raw.tex", "lc", [r"A & B \\"])
    L.dataframe_table(tmp_path / "df.tex", frame)
    L.dataframe_longtable(tmp_path / "long.tex", frame)
    L.write_macros(tmp_path / "macros.tex", {"betaOne": "1.2"})

    return {p.name: p.read_text() for p in sorted(tmp_path.glob("*.tex"))}


def test_every_emitted_file_opens_with_the_do_not_edit_banner(tmp_path):
    """The banner is how a reader knows not to fix a number in place.

    Without it the fastest way to correct a table is to edit the table, and the
    edit survives until the next regeneration silently reverts it.
    """
    for name, text in emitted_files(tmp_path).items():
        assert text.startswith(L.HEADER), name
        assert "DO NOT EDIT" in text.splitlines()[0], name


def test_no_emitter_writes_a_float_or_a_caption(tmp_path):
    """Emitters produce BARE tabulars, so the manuscript owns every caption.

    A caption inside a generated file cannot be fixed without editing a
    generated file, and the rule that every exhibit is introduced before it
    appears could not be satisfied from here.
    """
    for name, text in emitted_files(tmp_path).items():
        for forbidden in (r"\begin{table}", r"\end{table}", r"\caption{",
                          r"\label{", r"\begin{figure}"):
            assert forbidden not in text, f"{name} contains {forbidden}"


def test_regression_table_is_a_tabular_with_stars_and_standard_errors(tmp_path):
    fit = FakeFit(coef=1.5, se=0.25, p=0.004)
    path = tmp_path / "reg.tex"
    L.regression_table(path, [fit], ["(1)"], ["k"], {"k": "Capital term"},
                       [("Countries", ["62"])], dep_var="log income")
    text = path.read_text()
    assert r"\begin{tabular}{lc}" in text
    assert r"\begin{table}" not in text
    assert "Capital term & 1.50*** \\\\" in text
    assert " & (0.25) \\\\" in text
    assert r"\toprule" in text and r"\bottomrule" in text


def test_grid_table_leaves_an_unidentified_cell_blank(tmp_path):
    """A missing model must print nothing, never the value beside it."""
    path = tmp_path / "grid.tex"
    L.grid_table(path, ["Within"], ["Early", "Late"],
                 {("Within", "Early"): FakeFit()}, coef_key="k")
    text = path.read_text()
    assert "Within & 1.50*** &  \\\\" in text


def test_dataframe_table_escapes_the_cells_it_is_given(tmp_path):
    path = tmp_path / "df.tex"
    L.dataframe_table(path, pd.DataFrame({"Stage": ["R&D share"],
                                          "Note": ["50% of rows"]}))
    text = path.read_text()
    assert r"R\&D share" in text
    assert r"50\% of rows" in text


def test_dataframe_longtable_repeats_its_header_across_pages(tmp_path):
    """A tabular inside a float cannot break, and a tall one is CLIPPED silently.

    Any table that can outgrow a page must be a longtable, and a longtable is
    only readable if the header repeats. Both halves are checked here because
    the failure they prevent produces no LaTeX warning at all.
    """
    path = tmp_path / "long.tex"
    L.dataframe_longtable(path, pd.DataFrame({"Code": ["ARG"], "N": ["12"]}))
    text = path.read_text()
    assert r"\begin{longtable}" in text
    assert r"\endfirsthead" in text and r"\endhead" in text
    assert "continued on the next page" in text
    assert r"\caption" not in text
