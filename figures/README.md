# `figures/`

Every file here is written by `code/04_figures.py`.
Never edit these files by hand (CLAUDE.md section 8); rerun `python code/run_all.py`.
They are committed so that the paper compiles from a fresh clone without the raw data, which makes them generated artifacts that happen to be tracked, not source.

## What each file becomes

| File | Becomes |
|---|---|
| `fig1_ols.pdf` | Figure 1 in `manuscript.tex`, `\label{fig:ols}`. Three scatter panels of equal width (2012, 2024, and the change) with the ordinary least squares fit, its 95 percent band from Conley standard errors, and a box with the slope and the R2 (D-0031, D-0033) |
| `fig2_mgwr_slope.pdf` | Figure 2 in `manuscript.tex`, `\label{fig:mgwr}`. Three maps of the local slope of the multiscale model in six Fisher–Jenks classes, with non-significant municipalities in white. Panels A and B share one set of classes and Panel C has its own, each with its own legend (D-0031, D-0033, D-0034) |
| `fig3_mgwr_fit.pdf` | Figure 3 in `manuscript.tex`, `\label{fig:fit}`. The same three maps of what light adds to the local R2 beyond place, in a green ramp, with the same classes rule and the same white as Figure 2; the legend of Panel C prints three decimals (D-0033, D-0034, D-0035) |
| `fig4_compare.pdf` | Figure 4 in `manuscript.tex`, `\label{fig:compare}`. The four models side by side: the slopes in Panel A and the stacked R2 in Panel B (D-0033) |
| `fig1_ols.png` to `fig4_compare.png` | The same figures at 300 dpi, as section 4 of `PROPOSAL.md` asks, for slides and web pages. The manuscript uses the PDFs |

## The size, and why the manuscript never rescales it

Each figure is drawn on a canvas whose width comes from `figstyle.WIDE_WIDTH_PT`, which is 430 pt, and is saved cropped to its content with `bbox_inches="tight"`.
`manuscript.tex` includes each one at its natural size, so the type inside a figure keeps the size it was drawn at.
The shipped media boxes are 419.1 by 312.8 (Figure 1), 442.8 by 464.5 (Figures 2 and 3) and 431.9 by 231.5 (Figure 4) big points.

The heights are set by the page rather than by taste.
Each float holds the figure, its caption and notes that state every assumption of section 4 of `PROPOSAL.md`, and all three must fit the 541 pt text block of elsarticle, because LaTeX clips a float that does not fit with only a "Float too large" warning in the log.
Panel C of Figures 2 and 3 is centred rather than full width for the same reason: a map keeps its aspect, so a full-width Panel C would be as tall as the page is wide.
The two legends sit on either side of Panel C, which is why those two figures are taller than they are wide.

Two further settings in `figstyle.py` are load-bearing, and both exist because of a real failure.
`mpl.use("Agg", force=True)` pins the backend, because an interactive backend and Agg write byte-different files from the same figure.
The PDF writer strips `CreationDate` and the PNG writer strips the `Software` field, without which `git status` is dirty after every run even when nothing changed.

## This stage computes no number of its own

`code/04_figures.py` reads `data/derived/fig_annotations.json`, which `code/03_analyze.py` writes.
Every slope, band, local estimate, local R2, significance flag, bandwidth, class break, legend label and axis label drawn in a figure was computed by the stage that produced the tables, and is read back rather than refitted.
The maps also read the simplified boundary layers that `code/01_build.py` writes, which change how a border is drawn and never which municipality a value belongs to.

That indirection is what keeps a figure from disagreeing with the table beside it.
A figure that fitted its own line would be a second estimator that nothing compares with the first.
Figures are not exempt from the rule that no number is computed twice.
