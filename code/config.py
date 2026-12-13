"""Every path, raw column, year, assumption, estimator setting and gate.

Nothing else in `code/` names a raw column, a year, or an output path. A
methodological choice is made in exactly one place, so changing it changes
every exhibit at once and a reader can find it. Every choice encoded here is
documented, with its rejected alternatives, in DECISIONS.md, and the labels
A1 to A5 and M1 to M5 below are the ones PROPOSAL.md section 4 uses.

Two rules are enforced by tests rather than by good intentions:

  * `scripts/tests/test_config.py::test_no_literal_column_names` greps every
    module in `code/` for the raw column names below and fails if one appears
    as a string literal outside this file. A stage that writes a literal keeps
    reading the old thing after the config changes, and it does so silently.
  * `code/latexout.py::write_macros` raises on a macro name that is not
    letters only, so the `*_MACRO` maps below can never grow a digit. The
    `*_LABELS` maps are prose and may contain anything.

FIXTURE MODE. Setting `NTL_FIXTURES=1` in the environment before this module is
imported swaps BOTH the inputs and the outputs onto a synthetic tree, and sets
every expected-count gate to None. It is read once, at import, so it must be set
before the interpreter starts: `scripts/tests/conftest.py` sets it before any
test imports anything, and `code/run_all.py --fixtures` injects it into a fresh
subprocess. That interlock is what makes it impossible for a test run to
overwrite the committed `tables/` and `figures/`.
"""
from __future__ import annotations

import os
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Read once, at import. See the module docstring for why.
FIXTURE_MODE = os.environ.get("NTL_FIXTURES") == "1"


# --------------------------------------------------------------------------- #
# 1. Paths
# --------------------------------------------------------------------------- #
RAW_FILES = {
    "sdg": "sdg.csv",
    "ntl": "ntl_viirs.csv",
    "muni": "map343.geojson",
    "dept": "department.geojson",
    # The VIIRS-like annual rasters of NTL4Bolivia (Cheng et al. 2026), drawn in
    # the Data section only; no estimate reads them. Pinned with the rest by
    # code/tools/fetch_gdo.py. The years are INITIAL_YEAR and FINAL_YEAR below.
    "raster_initial": "ntl_viirslike_bolivia_2012.tif",
    "raster_final": "ntl_viirslike_bolivia_2024.tif",
}

if FIXTURE_MODE:
    RAW = ROOT / "scripts" / "tests" / "fixtures" / "generated"
    _OUT = ROOT / "data" / "derived" / "_fixture_run"
    DERIVED = _OUT / "derived"
    TABLES = _OUT / "tables"
    FIGURES = _OUT / "figures"
    CLEAN = _OUT / "clean"
else:
    RAW = ROOT / "data" / "raw"
    DERIVED = ROOT / "data" / "derived"
    TABLES = ROOT / "tables"
    FIGURES = ROOT / "figures"
    CLEAN = ROOT / "data" / "clean"


# The hand-written codebook of the replication package. It is read from the
# committed tree in BOTH modes: the fixture run exports the same schema, so the
# test suite asserts the codebook too, rather than skipping it.
CODEBOOK = ROOT / "data" / "clean" / "README.md"


def raw_path(key: str) -> pathlib.Path:
    return RAW / RAW_FILES[key]


PANEL = "panel.parquet"
MUNI_GEO = "municipalities.gpkg"
DEPT_GEO = "departments.gpkg"
MUNI_MAP = "municipalities_map.gpkg"   # simplified copies, for drawing only
DEPT_MAP = "departments_map.gpkg"
NATION_MAP = "nation_map.gpkg"         # the national outline, dissolved from the departments
NTL_RASTERS = "ntl_rasters.npz"        # the light rasters of the Data section, ready to draw
OLS_FITS = "ols_fits.parquet"
MGWR_FITS = "mgwr_fits.parquet"
MGWR_LOCAL = "mgwr_local.parquet"
PLACE_FITS = "place_fits.parquet"     # place alone, and place and light with one slope
GOAL_FITS = "goal_fits.parquet"       # Section 4.5: three models, every indicator and panel
GOAL_LOCAL = "goal_local.parquet"     # Section 4.5: local slopes, every indicator and panel
BUILD_STATS = "build_stats.json"
FIG_ANNOTATIONS = "fig_annotations.json"
VALIDATION_REPORT = "validation_report.txt"
SUMMARY = "summary.txt"
ESTIMATES_TEX = "estimates.tex"


# --------------------------------------------------------------------------- #
# 2. The raw column contract, reached only through accessors
# --------------------------------------------------------------------------- #
# Keys are the roles the pipeline needs; values are what GDO-Bolivia calls
# them. A later commit that renames a column fails validation gate A2 rather
# than producing a quietly different number. `ln_ntl_mean` is deliberately
# absent: it is missing wherever the mean is zero (see A1 below).
RAW_COLS = {
    "unit": "geo_id",
    "time": "year",
    "dev": "index_sdg",
    "ntl": "ntl_mean",
    "name": "name",
    # The goal indices of Section 4.5 share one naming rule, index_sdg1 to
    # index_sdg17 with the number unpadded; goal_dev_col() fills it in.
    "goal_dev": "index_sdg{n}",
}


def unit_col() -> str:
    return RAW_COLS["unit"]


def time_col() -> str:
    return RAW_COLS["time"]


def dev_col() -> str:
    return RAW_COLS["dev"]


def ntl_col() -> str:
    return RAW_COLS["ntl"]


def name_col() -> str:
    return RAW_COLS["name"]


# The department of a municipality is the prefix of its key: "BO-01-01-01"
# belongs to department "BO-01", which is the key of department.geojson.
DEPT_KEY_LEN = 5
DEPT_ID = "dept_id"       # derived column: the department key
DEPT_NAME = "dept_name"   # derived column: the department name


# --------------------------------------------------------------------------- #
# 3. Years (A4)
# --------------------------------------------------------------------------- #
# The Atlas reports an initial value near the 2012 census and a final value
# near the 2024 census. Light is matched to the same calendar years. The 2012
# VIIRS composite covers April to December only, so the robustness arm "base"
# moves the light base year to 2013, the first complete year.
INITIAL_YEAR = 2012
FINAL_YEAR = 2024
ALT_BASE_YEAR = 2013
# The VIIRS-like series moves to a new processing phase in January 2017 (the
# viirs_phase column of the light file goes from 1 to 2), and the step is
# largest in dim municipalities (A4). The arm "step" chains the change in light
# across it: growth from 2012 to 2016 plus growth from 2017 to 2024, so the
# jump between the last year of one phase and the first of the next drops out
# (D-0040).
STEP_YEARS = (2016, 2017)
DEV_YEARS = [INITIAL_YEAR, FINAL_YEAR]
NTL_YEARS = [INITIAL_YEAR, ALT_BASE_YEAR, *STEP_YEARS, FINAL_YEAR]
# The two raster files must be the years of the two level panels.
if not (RAW_FILES["raster_initial"].endswith(f"_{INITIAL_YEAR}.tif")
        and RAW_FILES["raster_final"].endswith(f"_{FINAL_YEAR}.tif")):
    raise RuntimeError("the raster files in RAW_FILES do not match INITIAL_YEAR and FINAL_YEAR")


# --------------------------------------------------------------------------- #
# 4. Panels: the three models of Figures 1 and 2
# --------------------------------------------------------------------------- #
PANELS = ["initial", "final", "change"]
PANEL_LABELS = {
    "initial": f"A. {INITIAL_YEAR}",
    "final": f"B. {FINAL_YEAR}",
    "change": f"C. Change {INITIAL_YEAR}–{FINAL_YEAR}",
}
PANEL_MACRO = {"initial": "Initial", "final": "Final", "change": "Change"}
# Row labels of Figure 4, where the panel letter would only repeat the order.
PANEL_SHORT = {"initial": f"{INITIAL_YEAR}", "final": f"{FINAL_YEAR}", "change": "Change"}
LEVEL_PANELS = ["initial", "final"]   # share axes (Fig. 1) and map classes (Figs. 2, 3)

XLABELS = {
    "initial": f"Log of Nighttime lights, {INITIAL_YEAR}",
    "final": f"Log of Nighttime lights, {FINAL_YEAR}",
    "change": f"Change in the log of Nighttime lights,\n{INITIAL_YEAR}–{FINAL_YEAR} (log points)",
}
YLABELS = {
    "initial": f"Sustainable development\nindex, {INITIAL_YEAR} (0–100)",
    "final": f"Sustainable development\nindex, {FINAL_YEAR} (0–100)",
    "change": "Change in the Sustainable\ndevelopment index (points)",
}


def ids_col(year: int) -> str:
    """The Sustainable Development Index in one Atlas year (A2: levels, not logged)."""
    return f"ids_{year}"


def ntl_year_col(year: int) -> str:
    """Mean radiance in one calendar year, untransformed."""
    return f"ntl_{year}"


def y_col(panel: str) -> str:
    """Dependent variable: IDS in levels, or its change in points (A2, A3)."""
    return f"y_{panel}"


# --------------------------------------------------------------------------- #
# 4b. The goal indices of Section 4.5 (issue #16)
# --------------------------------------------------------------------------- #
# The 15 goal indices behind the Sustainable Development Index, as the Atlas
# publishes them: SDG 1 to 11, 13, 15, 16 and 17. There is no index for SDG 12
# or SDG 14. code/tools/fetch_gdo.py pins each one, with the Observatory's own
# metadata, in data/raw/sdg_goals/sdgNN/. A goal is named by its two-digit code
# everywhere in the pipeline, so the goals sort in their natural order.
SDG_GOALS = ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10",
             "11", "13", "15", "16", "17")
GOAL_DIR = "sdg_goals"


def goal_raw_path(goal: str) -> pathlib.Path:
    """The panel file of one goal, one row per municipality and year."""
    return RAW / GOAL_DIR / f"sdg{goal}" / f"sdg{goal}.csv"


def goal_dev_col(goal: str) -> str:
    """The raw column of one goal index, on the 0-100 scale of the Atlas."""
    return RAW_COLS["goal_dev"].format(n=int(goal))


def goal_col(goal: str, year: int) -> str:
    """One goal index in one Atlas year, in levels, as the panel stores it."""
    return f"sdg{goal}_{year}"


def goal_y_col(goal: str, panel: str) -> str:
    """Dependent variable of a goal: its level in a year, or its change in points."""
    return f"y_sdg{goal}_{panel}"


# The indicators of Section 4.5: the total index first, then the goals. The
# total is refitted with the goals, by the same code, and 03_analyze.py fails
# unless that refit equals the fits of Figure 4 exactly; so the goal code is
# proven on the one indicator whose answer is already known.
TOTAL = "total"
INDICATORS = (TOTAL, *SDG_GOALS)


def indicator_y_col(indicator: str, panel: str) -> str:
    """Dependent variable of an indicator of Section 4.5 in one panel."""
    return y_col(panel) if indicator == TOTAL else goal_y_col(indicator, panel)


# Printed names. The goal names are the titles the Observatory gives each goal
# in data/raw/sdg_goals/sdgNN/datapackage.json; they are typed here because
# the analysis reads only the panel, and a test holds the two in step.
INDICATOR_NAMES = {
    TOTAL: "Sustainable Development Index",
    "01": "No poverty", "02": "Zero hunger", "03": "Good health and well-being",
    "04": "Quality education", "05": "Gender equality",
    "06": "Clean water and sanitation", "07": "Affordable and clean energy",
    "08": "Decent work and economic growth",
    "09": "Industry, innovation and infrastructure", "10": "Reduced inequalities",
    "11": "Sustainable cities and communities", "13": "Climate action",
    "15": "Life on land", "16": "Peace, justice and strong institutions",
    "17": "Partnerships for the goals",
}


# The five Ps that the preamble of the 2030 Agenda names (United Nations,
# A/RES/70/1, 2015) colour the goal names in the figures of Section 4.5. The
# preamble does not assign the goals to them; the assignment below is a common
# one (People SDG 1 to 5, Planet SDG 6 and 12 to 15, Prosperity SDG 7 to 11,
# Peace SDG 16, Partnership SDG 17), chosen for this paper and recorded in
# DECISIONS.md. It only colours labels; no estimate depends on it.
PILLARS = ("People", "Prosperity", "Planet", "Peace", "Partnership")
INDICATOR_PILLAR = {
    TOTAL: None,
    "01": "People", "02": "People", "03": "People", "04": "People", "05": "People",
    "06": "Planet", "07": "Prosperity", "08": "Prosperity", "09": "Prosperity",
    "10": "Prosperity", "11": "Prosperity", "13": "Planet", "15": "Planet",
    "16": "Peace", "17": "Partnership",
}
# The row order of every exhibit of Section 4.5: the total index first, then
# the goals from the highest left-out R2 of light alone in this panel down.
GOAL_ORDER_PANEL = "initial"


def indicator_label(indicator: str) -> str:
    """"SDG 7: Affordable and clean energy", or the name of the total index."""
    name = INDICATOR_NAMES[indicator]
    return name if indicator == TOTAL else f"SDG {int(indicator)}: {name}"


# --------------------------------------------------------------------------- #
# 5. Light measure (A1) and the robustness arms
# --------------------------------------------------------------------------- #
# A1. x = ln(ntl_mean + c) with c = 0.001, which keeps the zero-light
# municipalities. Validation gate B5 asserts that c sits below the 25th
# percentile of ntl_mean in the initial year, which is the stated reason c is
# small enough not to dominate dim places.
LOG_OFFSET_C = 0.001

# Each arm changes exactly one thing relative to the baseline. The appendix
# reports the ordinary least squares slope for every arm and panel; the maps
# use the baseline only.
ARMS = {
    "baseline": dict(transform="log", c=LOG_OFFSET_C, base_year=INITIAL_YEAR),
    "offset": dict(transform="log", c=0.01, base_year=INITIAL_YEAR),
    "asinh": dict(transform="asinh", c=None, base_year=INITIAL_YEAR),
    "base": dict(transform="log", c=LOG_OFFSET_C, base_year=ALT_BASE_YEAR),
    # The change in light chained across the 2017 step (STEP_YEARS). The
    # levels are those of the baseline, so the arm reports the change only.
    "step": dict(transform="log", c=LOG_OFFSET_C, base_year=INITIAL_YEAR, chain=STEP_YEARS),
    # A sample, not a measure: only the municipalities whose initial light is
    # at least DIM_FLOOR, where light is measured well above the floor of the
    # composites and the 2017 step is small (D-0040).
    "lit": dict(transform="log", c=LOG_OFFSET_C, base_year=INITIAL_YEAR),
}
BASELINE_ARM = "baseline"
ROBUSTNESS_ARMS = ["offset", "asinh", "base", "step", "lit"]
# Arms that change the change alone; Table A.1 prints a dash for their levels.
CHANGE_ONLY_ARMS = ("step",)
# Arms that change the sample and not the measure: they read the baseline columns.
SAMPLE_ARMS = ("lit",)
DIM_FLOOR = 0.01            # nW/cm2/sr, initial year, the sample of the arm "lit"
ARM_LABELS = {
    "baseline": r"Baseline: $\ln(\mathrm{NTL} + 0.001)$, light base year 2012",
    "offset": r"Offset $c = 0.01$",
    "asinh": r"Inverse hyperbolic sine, $\operatorname{asinh}(\mathrm{NTL})$",
    "base": r"Light base year 2013",
    "step": r"Change chained across the 2017 step",
    "lit": r"Only municipalities with initial light of at least 0.01",
}
ARM_MACRO = {"baseline": "", "offset": "Offset", "asinh": "Asinh", "base": "Base",
             "step": "Step", "lit": "Lit"}


def arm_sample(panel, arm: str = BASELINE_ARM):
    """The rows an arm estimates on: every municipality, except under "lit"."""
    if arm == "lit":
        return (panel[ntl_year_col(INITIAL_YEAR)] >= DIM_FLOOR).to_numpy()
    return np.ones(len(panel), dtype=bool)


def light_transform(values, arm: str = BASELINE_ARM):
    """Apply the light measure of one arm to raw mean radiance."""
    spec = ARMS[arm]
    v = np.asarray(values, dtype=float)
    if spec["transform"] == "log":
        return np.log(v + spec["c"])
    if spec["transform"] == "asinh":
        return np.arcsinh(v)
    raise ValueError(f"unknown light transform: {spec['transform']!r}")


def light_years(panel: str, arm: str = BASELINE_ARM) -> tuple[int, ...]:
    """The light years a panel reads under an arm: one for a level, two for a
    change, and four for a change chained across the 2017 step, read in pairs
    (base to the last year before the step, first year after it to the end)."""
    base = ARMS[arm]["base_year"]
    if panel == "initial":
        return (base,)
    if panel == "final":
        return (FINAL_YEAR,)
    chain = ARMS[arm].get("chain")
    return (base, *chain, FINAL_YEAR) if chain else (base, FINAL_YEAR)


def light_change(levels: list) -> object:
    """The change in light from the transformed levels `light_years` lists."""
    if len(levels) == 2:
        return levels[1] - levels[0]
    if len(levels) == 4:
        return (levels[1] - levels[0]) + (levels[3] - levels[2])
    raise ValueError(f"a change needs two or four light years, got {len(levels)}")


def x_col(panel: str, arm: str = BASELINE_ARM) -> str:
    """Regressor: transformed light in a level panel, its change in Panel C (A3)."""
    if arm == BASELINE_ARM or arm in SAMPLE_ARMS:
        return f"x_{panel}"
    return f"x_{panel}_{arm}"


# A5. Unweighted: every municipality counts once.
WEIGHTS = None


# --------------------------------------------------------------------------- #
# 6. The spatial model (M1 to M5)
# --------------------------------------------------------------------------- #
# M1. Coordinates: a point guaranteed to lie inside each polygon, after
# projecting to a metric CRS. A centroid can fall outside a concave or
# multipart municipality; the robustness tier uses centroids as a stress arm.
CRS_PROJECTED = "EPSG:32720"   # WGS 84 / UTM zone 20S
COORD_COLS = ("u", "v")        # metres, in CRS_PROJECTED
COORD_METHOD = "representative_point"

# Drawing only: boundaries are simplified to this tolerance (metres) before a
# map is drawn. A printed map of Bolivia puts about 1.3 km in one pixel at 300
# dpi, so the simplification is invisible, while full-detail polygons make a
# 5 MB PDF. The estimation never reads the simplified layers.
MAP_SIMPLIFY_M = 300

# Drawing only: the municipalities named on the maps of Figures 2 and 3. They
# are the nine department capitals, which a reader can place without a key and
# which spread across every region, so the maps gain orientation without
# crowding. Each entry gives the printed name and the offset of the label from
# a dot at the representative point, in typographic points; the offsets keep
# the five highland capitals (La Paz, Oruro, Cochabamba, Sucre, Potosi) apart.
MAP_LABELS = {
    "BO-04-17-04": ("La Paz", (-4, 3), "right"),
    "BO-05-03-03": ("Oruro", (-4, -2), "right"),
    "BO-02-08-01": ("Cochabamba", (-4, 3), "right"),
    "BO-01-06-02": ("Sucre", (4, 2), "left"),
    "BO-07-16-01": ("Potos\u00ed", (-4, -3), "right"),
    "BO-09-03-01": ("Tarija", (4, -2), "left"),
    "BO-08-01-05": ("Santa Cruz", (4, 2), "left"),
    "BO-03-01-02": ("Trinidad", (4, 2), "left"),
    "BO-06-05-03": ("Cobija", (4, 2), "left"),
}
# The synthetic fixture world has no real municipalities, so it draws no labels;
# on the real data a capital missing from the map is an error, not a skip.
if FIXTURE_MODE:
    MAP_LABELS = {}

# Drawing only: the rasters of nighttime lights in the Data section (D-0038).
# 01_build.py reprojects both years to CRS_PROJECTED on one grid of
# RASTER_RES_M metres, nearest neighbour, which is the native 15 arc-second
# pixel at the latitude of Bolivia, so no value is averaged; masks everything
# outside Bolivia; and takes the difference, 2024 minus 2012, pixel by pixel.
# For print each RASTER_BLOCK x RASTER_BLOCK block keeps its brightest pixel
# (for the change, the pixel that moved most), so a lone lit village survives
# the reduction, as in the web frames of NTL4Bolivia.
RASTER_RES_M = 464
RASTER_BLOCK = 3
# The colour stretch of the levels is the one NTL4Bolivia uses for its VIIRS
# era, 2012 to 2024 (ntl4bolivia site/DESIGN.md, section 9): a log scale from
# the faintest light recorded to about the 95th percentile of lit pixels, so
# the brightest 5 percent are white. 02_validate.py (gate E) fails if the floor
# hides a lit pixel or the top drifts more than RASTER_TOP_TOLERANCE from its
# percentile. Panels A and B draw the stretch in discrete classes, as every
# other map of the paper does: the breaks run from the floor to the top in
# round steps, and the last class holds everything at the top or above.
NTL_STRETCH = dict(floor=0.05, top=16.0, breaks=(0.05, 0.2, 0.5, 1.0, 2.0, 5.0, 16.0))
RASTER_TOP_PERCENTILE = 95
RASTER_TOP_TOLERANCE = 0.25
# Panel C of the light figure maps the log change of each pixel lit in either
# year, ln((x1 + eps) / (x0 + eps)), in the classes and colours of the change
# maps of NTL4Bolivia (site/src/lib/scales.ts, CHANGE_BREAKS; D-0038). eps is
# a tenth of the median positive pixel of the two years, the rule of the atlas
# (its glossary, "epsilon and log scales"). The legend prints each break as a
# percent change, exp(b) - 1, as the atlas does.
NTL_EPS_SHARE = 0.1
NTL_CHANGE_BREAKS = (-1.0, -0.4, -0.1, 0.1, 0.4, 1.0)


def change_class_labels() -> list[str]:
    """The legend of the log change: each class as a range of percent change."""
    pct = [f"{100 * np.expm1(b):+.0f}%".replace("-", "\u2212") for b in NTL_CHANGE_BREAKS]
    return ([f"below {pct[0]}"] + [f"{lo} to {hi}" for lo, hi in zip(pct, pct[1:])]
            + [f"above {pct[-1]}"])

# M2 to M4. Separate bandwidths for the intercept and the slope, on
# standardized variables, adaptive bisquare kernel, golden-section search on
# AICc. The selected bandwidth is a count of nearest neighbours.
MGWR = dict(
    multi=True,
    kernel="bisquare",
    fixed=False,
    criterion="AICc",
    search_method="golden_section",
)
STANDARDIZE = True   # M3; slopes are converted back by sd(y) / sd(x)

# M4, the search interval. mgwr starts an adaptive golden-section search at
# 40 + 2 * (number of variables) = 44 neighbours by default. On these data that
# floor BINDS for the intercept in every panel, so the "selected" bandwidth is
# the bound rather than the AICc optimum, and the slope surface absorbs local
# variation that belongs to the intercept. The baseline therefore searches from
# MGWR_BW_MIN, low enough not to bind and still enough neighbours to identify
# two local parameters; 03_analyze.py fails if a selected baseline bandwidth
# lands on it. The package default is kept as a robustness arm (DECISIONS.md).
MGWR_BW_MIN = 10
MGWR_ARMS = {
    "baseline": dict(bw_min=MGWR_BW_MIN),
    "pkgfloor": dict(bw_min=None),     # the mgwr default floor
}
MGWR_ARM_LABELS = {
    "baseline": f"Baseline: search from {MGWR_BW_MIN} neighbours",
    "pkgfloor": "Package default search floor (44 neighbours)",
}
MGWR_ARM_MACRO = {"baseline": "", "pkgfloor": "Floor"}

# M5. Local inference. Significance uses the multiple-testing correction of
# da Silva and Fotheringham (2016) that the mgwr package applies per surface:
# alpha divided by the effective number of parameters of that surface. In
# mgwr 2.2.1 that is `filter_tvals()` called WITHOUT an alpha; passing
# alpha=0.05 would apply no correction at all (DECISIONS.md records this).
# The uncorrected share is still computed and reported in the appendix.
SIG_ALPHA = 0.05

PARAM_NAMES = ["b0", "b1"]   # intercept surface, slope surface

# Map classes of Figures 2 (local slope) and 3 (what light adds to the local
# R2). Each map is a classed choropleth with Fisher-Jenks natural breaks, the
# classification of the mgwr tutorial (Oshan et al. 2019). The two levels share
# one set of breaks computed on their pooled values, so a colour means the same
# value in 2012 and 2024; the change, on a far smaller scale, has breaks and a
# legend of its own, so its variation is visible (D-0034, superseding the
# breaks pooled over all three panels in D-0033). Each scale has six classes.
MAP_SCHEME = "FisherJenks"
MAP_CLASSES = 6

# The four models of Figure 4 and Table B.1, named by what each lets explain
# the index, in the order each adds to the one before.
MODEL_LABELS = {
    "ols": "Light alone",
    "place": "Place alone",
    "mixed": "Place and light, one slope",
    "mgwr": "Place and light, varying slope",
}

# --------------------------------------------------------------------------- #
# Place, and place and light with one slope (D-0033)
# --------------------------------------------------------------------------- #
# Two models separate what place explains from what light adds. "Place alone"
# lets only the intercept vary over space: a kernel-weighted local mean of the
# standardized index, with no light. "Place and light, one slope" adds light
# with a single slope (a mixed geographically weighted regression, estimated
# as in Speckman 1988). Both use the adaptive bisquare kernel of the multiscale
# model, and each bandwidth is the AICc minimum over every whole number of
# neighbours from MGWR_BW_MIN to n: an exhaustive search, so no local minimum
# can trap it.

# Spatially robust standard errors (D-0033). The residuals of the ordinary
# least squares fit are spatially correlated, so the robust errors of Conley
# (1999) replace HC1 for every band and star: the scores of two municipalities
# closer than the cutoff covary, with a Bartlett weight that falls linearly
# from one at zero distance to zero at the cutoff. CONLEY_KM is the headline
# cutoff; Table B.1 also reports the others.
CONLEY_KM = 200
CONLEY_CUTOFFS_KM = (100, 200, 300)

# Moran's I of the residuals of each model: each municipality's 8 nearest
# neighbours, row-standardized, with a permutation p-value whose seed is fixed
# so the table is byte-stable.
MORAN_K = 8
MORAN_PERMUTATIONS = 999
MORAN_SEED = 20261211

# The Monte Carlo test of spatial variability of each surface of the
# multiscale model (spatial.spatial_variability, D-0040): this many shuffles of
# the locations, each re-running the bandwidth search, with a fixed seed so the
# p-value is byte-stable. Ninety-nine shuffles resolve a p-value of 0.01 and
# take about half a minute per panel in parallel; the fixture world runs nine.
VARIABILITY_PERMUTATIONS = 9 if FIXTURE_MODE else 99
VARIABILITY_SEED = 20261212


# --------------------------------------------------------------------------- #
# 7. Expected values (the gates that catch a changed input)
# --------------------------------------------------------------------------- #
# Measured on the pinned GDO-Bolivia commit on 2026-12-11. The index range and
# the zero counts are the ones PROPOSAL.md section 4 states, now exact. In
# fixture mode every gate is None, so the synthetic world need not imitate
# Bolivia.
if FIXTURE_MODE:
    EXPECTED: dict[str, float | int | None] = {
        "n_muni": None, "n_dept": None,
        "zeros_initial": None, "zeros_final": None,
        "ids_min": None, "ids_max": None,
    }
else:
    EXPECTED = {
        "n_muni": 343,
        "n_dept": 9,
        "zeros_initial": 16,
        "zeros_final": 4,
        "ids_min": 37.2,
        "ids_max": 77.3,
    }
IDS_TOLERANCE = 0.05   # the index is published to one decimal
IDS_BOUNDS = (0.0, 100.0)


# --------------------------------------------------------------------------- #
# 8. Journal limits: the machinery ships, the ceilings do not
# --------------------------------------------------------------------------- #
# Every ceiling is None, so `scripts/checks/run_all.py --submission` reports
# each gate as SKIPPED rather than passed. An unconfigured gate must never look
# like a satisfied one. Fill these in when you choose a target journal.
# The ceilings of the Revista Latinoamericana de Desarrollo Economico (LAJED),
# Politica Editorial section 3.3, read on 2026-12-12 (docs/lajed_submission.md).
# LAJED caps length at 35 pages rather than in words, so body_words stays None.
JOURNAL: dict[str, object] = {
    "name": "Revista Latinoamericana de Desarrollo Economico (LAJED)",
    "body_words": None,
    "abstract_words": 300,    # per language
    "keywords_max": 8,        # per language, at least 4
    "jel_max": 5,
    "exhibits_max": None,
    "highlight_chars": None,
}

# Sections excluded from a body word count, because a journal counts the
# argument and not the declarations appended after it.
DECLARATION_PREFIXES = ("Funding", "Declaration", "Data availability",
                        "Acknowledgements", "Appendix")


# --------------------------------------------------------------------------- #
# 9. Helpers
# --------------------------------------------------------------------------- #
def ensure_dirs() -> None:
    for d in (DERIVED, TABLES, FIGURES, CLEAN):
        d.mkdir(parents=True, exist_ok=True)


def raw_inputs() -> dict[str, pathlib.Path]:
    """Every raw file a stage reads, keyed by its path inside data/raw/."""
    paths = [raw_path(k) for k in RAW_FILES] + [goal_raw_path(g) for g in SDG_GOALS]
    return {str(p.relative_to(RAW)): p for p in paths}


def data_status() -> dict:
    """What is actually on disk, so run_all.py can skip rather than crash."""
    paths = raw_inputs()
    present = {name: path.exists() for name, path in paths.items()}
    return {
        "raw_present": present,
        "raw_all": all(present.values()),
        "raw_mb": round(sum(paths[k].stat().st_size for k, ok in present.items() if ok)
                        / 1e6, 1),
        "panel_built": (DERIVED / PANEL).exists(),
        "validated": (DERIVED / VALIDATION_REPORT).exists(),
    }
