# `code/`: the pipeline

Every table, figure and in-text number in the paper is written by a script in this folder.
The numbered stages run in order, and `run_all.py` runs all five of them from `data/raw/`.
Nothing in this folder is meant to be run by hand except `run_all.py` and `tools/inline_estimates.py`.

## Script, reads, writes

The five unnumbered modules are imported by the stages rather than executed.
They come first in the table because they are imported before any stage does work.
The numbered stages then appear in the order `run_all.py` runs them.

| Script | Reads | Writes |
|---|---|---|
| `config.py` | the environment variable `NTL_FIXTURES`, once, at import | nothing on disk; it holds every path, raw column name, year, light-measure arm, spatial setting and expected count |
| `estimators.py` | nothing on disk | nothing on disk; ordinary least squares with HC1 and Conley errors, the confidence band, the Gaussian AICc and standardization, written out in numpy |
| `spatial.py` | nothing on disk | nothing on disk; the multiscale fit through mgwr, the back-transform of the local slope, the corrected significance flags, the bandwidth floor and ceiling, the place and one-slope models, the local R² and Moran's I |
| `goals.py` | nothing on disk | nothing on disk; the fits of Section 4.5 for the total index and the 15 goal indices, the check that the total reproduces Figure 4, Tables C.1 and C.2, the goal macros and the goal annotations of the figures |
| `latexout.py` | nothing on disk | nothing on disk; it turns fits and frames into booktabs tabulars and `\newcommand` macros |
| `figstyle.py` | nothing on disk | nothing on disk; it holds the palette, the rcParams, the 430 pt canvas width and the byte-stable PDF and PNG writers |
| `01_build.py` | the four files in `data/raw/` | `data/derived/panel.parquet`, `municipalities.gpkg`, `departments.gpkg`, `municipalities_map.gpkg`, `departments_map.gpkg`, `build_stats.json` |
| `02_validate.py` | the four raw files, `panel.parquet`, `municipalities.gpkg`, `build_stats.json` | `data/derived/validation_report.txt`; exits non-zero if any gate fails |
| `03_analyze.py` | `data/derived/panel.parquet`, and nothing else | `tables/taba1_robustness.tex`, `tabb1_estimates.tex`, `tabb2_models.tex`, `tabb3_local.tex`, `tabc1_goals.tex`, `tabc2_goals_change.tex`, `tabc1_goals.csv`, `estimates.tex`, `table1_ols.csv`, `table2_mgwr.csv`, `mgwr_local_estimates.csv`; `data/derived/ols_fits.parquet`, `mgwr_fits.parquet`, `mgwr_local.parquet`, `place_fits.parquet`, `goal_fits.parquet`, `goal_local.parquet`, `fig_annotations.json`, `summary.txt` |
| `04_figures.py` | `data/derived/fig_annotations.json`, `municipalities_map.gpkg`, `departments_map.gpkg` | `figures/figd1_ntl_raster`, `figd2_sdg_map`, `fig1_ols`, `fig2_mgwr_slope`, `fig3_mgwr_fit`, `fig4_compare`, `fig5_goals_fit`, `fig6_goals_slope`, `figc1_goals_scorecard` and `figc2` to `figc4_goals_map_*`, each as `.pdf` and `.png` |
| `05_export_clean.py` | `panel.parquet`, the six fit files, `build_stats.json`, `data/clean/README.md` | `data/clean/municipalities.parquet`, `municipalities.csv`, `ols_fits.csv`, `mgwr_fits.csv`, `mgwr_local.csv`, `place_fits.csv`, `goal_fits.csv`, `goal_local.csv` |
| `run_all.py` | the four raw files, to decide whether it can run at all | nothing of its own; it runs stages 01 to 05 as subprocesses |
| `tools/fetch_gdo.py` | `quarcs-lab/gdo4bolivia` at the pinned commit | the four files in `data/raw/` and `MANIFEST.sha256`; with `--check` it writes nothing |
| `tools/inline_estimates.py` | `tables/estimates.tex` | `manuscript.tex`, `appendix.tex` |

Stage 05 reads `data/clean/README.md` because that file is the codebook.
The stage parses it and compares it against the columns actually exported.
A codebook that documents a column that no longer exists fails the build rather than the peer review.

## The three run modes

```bash
python code/run_all.py              # graceful
python code/run_all.py --strict     # any skipped stage is a failure
python code/run_all.py --fixtures   # the whole pipeline on synthetic data
```

Graceful mode is for a person who has just cloned the repository.
If a raw file is not on disk, the run reports what is missing, suggests `code/tools/fetch_gdo.py`, states that the committed outputs were left alone, and exits zero.
A traceback would teach that reader nothing about what to do next.

Strict mode is for continuous integration, where a skipped stage is exactly the failure worth hearing about.
Without it, a machine with no raw data reports a green build for a pipeline that ran nothing.
The flag changes no behaviour except the exit code when a stage was skipped.

Fixture mode runs every stage end to end on a synthetic world of 120 grid municipalities with a planted local slope that is positive in the west and negative in the east.
It sets `NTL_FIXTURES=1`, which points the inputs at `scripts/tests/fixtures/generated/` and redirects every output onto `data/derived/_fixture_run/`.
That is what makes the pipeline testable in seconds and without any risk to the committed `tables/` and `figures/`.

Stages run as subprocesses rather than as imports, and that is deliberate.
`config.py` reads the fixture switch from the environment once, at import, so fixture mode has to reach a fresh interpreter.
Running the stages in one process would bind the real configuration first and then write synthetic results into the committed outputs.

## What sits outside `run_all.py`, and why

`tools/inline_estimates.py` is the one script here that edits hand-authored prose.
It replaces each macro in `manuscript.tex` and `appendix.tex` with the literal value from `tables/estimates.tex`, and it leaves a `% src:` comment naming the macro it consumed.
`scripts/checks/inlined_numbers.py` reads those comments back and fails when the prose and the macro file disagree.

Keeping the tool out of `run_all.py` is the point rather than an oversight.
A data rebuild must never silently edit the manuscript, because the person who reruns the pipeline is not always the person revising the paper.
Run it deliberately, and read the diff:

```bash
.venv/bin/python code/tools/inline_estimates.py --dry-run   # show the diff, write nothing
.venv/bin/python code/tools/inline_estimates.py             # substitute or refresh
.venv/bin/python code/tools/inline_estimates.py --check     # verify, change nothing
```

The audit, robustness, replication and submission tiers also sit outside `run_all.py`, in `scripts/`.
Each one checks the pipeline from outside instead of contributing an output to it.
Adding any of them to the reproduction path would mean the pipeline grading its own work.

## The rule this folder exists to keep

Nothing in `code/` prints or pastes a number into the paper.
Scripts emit `.tex` and `.pdf` files that `manuscript.tex` pulls in with `\input{}` and `\includegraphics{}`, and macros that the prose cites by name.
If a number in the compiled PDF cannot be traced back to a file written here, that is a bug (CLAUDE.md section 8).
