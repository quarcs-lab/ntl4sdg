# `tables/`

Every file here is written by `code/03_analyze.py`.
Never edit these files by hand (CLAUDE.md section 8); rerun `python code/run_all.py`.
They are committed so that the paper compiles from a fresh clone without the raw data, which makes them generated artifacts that happen to be tracked, not source.

## What each file becomes

| File | Becomes |
|---|---|
| `tabb1_estimates.tex` | Table B.1 in `appendix.tex`, `\label{tab:estimates}`: the slopes behind Figures 3 and 4, the ordinary least squares constant, the test of the one slope against light alone (difference, slope between neighbourhoods, share of the variance of light within them), and the robust and Conley standard errors at three cutoffs |
| `tabb2_models.tex` | Table B.2 in `appendix.tex`, `\label{tab:models}`: the bandwidths, the corrected Akaike information criterion, the in-sample and left-out $R^2$, and Moran's I of the residuals of the four models |
| `tabb3_local.tex` | Table B.3 in `appendix.tex`, `\label{tab:local}`: the significance counts and critical value of the local slopes, and the Monte Carlo p-values that the intercept and slope surfaces vary |
| `taba1_robustness.tex` | Table A.1 in `appendix.tex`, `\label{tab:robust}`: the three other light measures, the change chained across the 2017 step, the lit sample, the uncorrected level, and the package-default bandwidth floor |
| `estimates.tex` | no float; 270 `\newcommand` macros, `\input` by the preamble of both documents, so the prose can cite a number by name |
| `table1_ols.csv` | no float; the ordinary least squares fits of Figure 3 as data, with the columns section 4 of `PROPOSAL.md` names: `panel`, `a`, `b`, `se` (Conley, 200 km), `p`, `r2`, `n` |
| `table2_mgwr.csv` | no float; the multiscale fits as data: the two bandwidths, whether the slope bandwidth is at the ceiling, the AICc and R2 of the multiscale model and of ordinary least squares, the effective number of parameters and critical value of the slope surface, and `n` |
| `mgwr_local_estimates.csv` | no float; one row per municipality and panel (1,029 rows): `geo_id`, name, panel, `b0`, `b1_std`, `b1_original`, `t_b1`, `significant`, and the local R2 of the multiscale and place models with their difference (`local_r2`, `local_r2_place`, `local_r2_gain`) |

Tables 1 and 2 of earlier versions left the main text when the figures took over the finding (D-0032); their rows live on in Tables B.1 to B.3.

## The shared-column contract

Every table carries the same three columns, in the same order, with the same heads.
They are the three models of the paper: the level in 2012, the level in 2024, and the change between them.
The heads come from `config.PANEL_LABELS`, so Tables A.1, B.1 and B.2 and Figures 1 to 4 name the panels identically by construction.

| Column | Model |
|---|---|
| A. 2012 | the index in 2012 on the log of light in 2012 |
| B. 2024 | the index in 2024 on the log of light in 2024 |
| C. Change 2012–2024 | the change in the index on the change in the log of light |

## Bare tabulars, and who owns the caption

Every emitted `.tex` file is a bare `tabular`.
There is no float, no caption, no label and no notes paragraph inside any of them.
The manuscript owns all four.

That split is not cosmetic.
A caption inside a generated file would mean fixing a typo by editing a generated file, which is the one thing this repository forbids.
It would also break the writing rule that every exhibit is introduced by the paragraph before it and read by the paragraph after it, which can only be kept when the caption and the sentence around it are written together.
