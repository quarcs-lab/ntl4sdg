# Replication package

This folder holds the data behind every table and figure in the paper.
Every data file is written by `code/05_export_clean.py`, which asserts its row counts and its zero-light counts against `data/derived/build_stats.json`.
It also checks the codebook below against the columns actually exported, so this document cannot fall behind the data.

`municipalities.parquet` is written from the analysis frame with no transformation beyond the order of its columns.
A reader who runs `scripts/replication/run_replication.py` therefore re-estimates the paper on the same values the paper used.
Never edit a data file in this folder by hand; rerun `python code/run_all.py` instead.

## Files

| File | What it is |
|---|---|
| `municipalities.parquet` | The analysis frame, one row per municipality, with every variable of every model. |
| `municipalities.csv` | The same rows in plain text, for readers without a parquet reader. |
| `mgwr_local.csv` | The local estimates of the multiscale model, one row per municipality and panel. |
| `ols_fits.csv` | Light alone (ordinary least squares): every light measure and panel, with HC1 and Conley standard errors. |
| `mgwr_fits.csv` | Place and light with a varying slope (the multiscale model): both bandwidth searches and every panel. |
| `place_fits.csv` | Place alone, and place and light with one slope: every panel. |
| `goal_fits.csv` | Section 4.5: light alone, place alone, and place and light with a varying slope, for the total index and each of the 15 goal indices, in every panel. |
| `goal_local.csv` | Section 4.5: the local slopes of the varying-slope model, one row per indicator, panel and municipality. |

The boundary polygons are not repeated here.
They are the committed raw files `data/raw/map343.geojson` and `data/raw/department.geojson`, and the maps need them.
The estimation itself needs only the coordinates `u` and `v` below.

## Codebook: `municipalities.parquet` and `municipalities.csv`

The unit of observation is a municipality or indigenous autonomy on the 343-unit map of SDSN Bolivia.
Columns ending in a year hold raw values, and the `y_` and `x_` columns are the variables the models use.
The panel names `initial`, `final` and `change` refer to Panels A, B and C of Figures 1 and 2.
The `sdgNN_` and `y_sdgNN_` columns hold the 15 goal indices of Section 4.5, SDG 1 to 11, 13, 15, 16 and 17; the Atlas publishes no index for SDG 12 or SDG 14.
Each goal is named and described in `data/raw/sdg_goals/sdgNN/datapackage.json`, and the goal names below are copied from there.

| Column | Type | Units | Definition |
|---|---|---|---|
| `geo_id` | string | | Municipality key, for example `BO-01-01-01`. |
| `name` | string | | Municipality name, from the boundary file. |
| `dept_id` | string | | Department key, the first five characters of `geo_id`. |
| `dept_name` | string | | Department name, from the department boundary file. |
| `u` | float | metres | Easting of a point inside the polygon (a representative point), in WGS 84 / UTM zone 20S. |
| `v` | float | metres | Northing of the same point. |
| `ids_2012` | float | index, 0–100 | Sustainable Development Index, initial Atlas value (near the 2012 census). |
| `ids_2024` | float | index, 0–100 | Sustainable Development Index, final Atlas value (near the 2024 census). |
| `ntl_2012` | float | nW/cm²/sr | Mean radiance over land pixels, VIIRS-like series, 2012 (April to December composite). |
| `ntl_2013` | float | nW/cm²/sr | The same, 2013, the base year of one robustness arm. |
| `ntl_2016` | float | nW/cm²/sr | The same, 2016, the last year before the step of January 2017 in the series. |
| `ntl_2017` | float | nW/cm²/sr | The same, 2017, the first year after the step. |
| `ntl_2024` | float | nW/cm²/sr | The same, 2024. |
| `y_initial` | float | index points | Outcome of Panel A: `ids_2012`. |
| `y_final` | float | index points | Outcome of Panel B: `ids_2024`. |
| `y_change` | float | index points | Outcome of Panel C: `ids_2024 - ids_2012`. |
| `x_initial` | float | log | Regressor of Panel A: `ln(ntl_2012 + 0.001)`. |
| `x_final` | float | log | Regressor of Panel B: `ln(ntl_2024 + 0.001)`. |
| `x_change` | float | log points | Regressor of Panel C: `x_final - x_initial`. |
| `x_initial_offset` | float | log | As `x_initial`, with offset 0.01. |
| `x_final_offset` | float | log | As `x_final`, with offset 0.01. |
| `x_change_offset` | float | log points | As `x_change`, with offset 0.01. |
| `x_initial_asinh` | float | | Inverse hyperbolic sine of `ntl_2012`. |
| `x_final_asinh` | float | | Inverse hyperbolic sine of `ntl_2024`. |
| `x_change_asinh` | float | | `x_final_asinh - x_initial_asinh`. |
| `x_initial_base` | float | log | `ln(ntl_2013 + 0.001)`, the light base year moved to 2013. |
| `x_final_base` | float | log | Identical to `x_final`; kept so that every arm has all three panels. |
| `x_change_base` | float | log points | `x_final_base - x_initial_base`. |
| `x_initial_step` | float | log | Identical to `x_initial`; kept so that every arm has all three panels. |
| `x_final_step` | float | log | Identical to `x_final`; kept so that every arm has all three panels. |
| `x_change_step` | float | log points | The change in light chained across the step of January 2017: `[ln(ntl_2016 + 0.001) - ln(ntl_2012 + 0.001)] + [ln(ntl_2024 + 0.001) - ln(ntl_2017 + 0.001)]`. |
| `sdg01_2012` | float | index, 0–100 | SDG 1 (No poverty) index of the Atlas, initial value (near the 2012 census): `index_sdg1` of `data/raw/sdg_goals/sdg01/sdg01.csv`. |
| `sdg01_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg01_initial` | float | index points | Outcome of SDG 1 in 2012 (Section 4.5): `sdg01_2012`. |
| `y_sdg01_final` | float | index points | Outcome of SDG 1 in 2024: `sdg01_2024`. |
| `y_sdg01_change` | float | index points | Outcome of SDG 1 in change: `sdg01_2024 - sdg01_2012`. |
| `sdg02_2012` | float | index, 0–100 | SDG 2 (Zero hunger) index of the Atlas, initial value (near the 2012 census): `index_sdg2` of `data/raw/sdg_goals/sdg02/sdg02.csv`. |
| `sdg02_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg02_initial` | float | index points | Outcome of SDG 2 in 2012 (Section 4.5): `sdg02_2012`. |
| `y_sdg02_final` | float | index points | Outcome of SDG 2 in 2024: `sdg02_2024`. |
| `y_sdg02_change` | float | index points | Outcome of SDG 2 in change: `sdg02_2024 - sdg02_2012`. |
| `sdg03_2012` | float | index, 0–100 | SDG 3 (Good health and well-being) index of the Atlas, initial value (near the 2012 census): `index_sdg3` of `data/raw/sdg_goals/sdg03/sdg03.csv`. |
| `sdg03_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg03_initial` | float | index points | Outcome of SDG 3 in 2012 (Section 4.5): `sdg03_2012`. |
| `y_sdg03_final` | float | index points | Outcome of SDG 3 in 2024: `sdg03_2024`. |
| `y_sdg03_change` | float | index points | Outcome of SDG 3 in change: `sdg03_2024 - sdg03_2012`. |
| `sdg04_2012` | float | index, 0–100 | SDG 4 (Quality education) index of the Atlas, initial value (near the 2012 census): `index_sdg4` of `data/raw/sdg_goals/sdg04/sdg04.csv`. |
| `sdg04_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg04_initial` | float | index points | Outcome of SDG 4 in 2012 (Section 4.5): `sdg04_2012`. |
| `y_sdg04_final` | float | index points | Outcome of SDG 4 in 2024: `sdg04_2024`. |
| `y_sdg04_change` | float | index points | Outcome of SDG 4 in change: `sdg04_2024 - sdg04_2012`. |
| `sdg05_2012` | float | index, 0–100 | SDG 5 (Gender equality) index of the Atlas, initial value (near the 2012 census): `index_sdg5` of `data/raw/sdg_goals/sdg05/sdg05.csv`. |
| `sdg05_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg05_initial` | float | index points | Outcome of SDG 5 in 2012 (Section 4.5): `sdg05_2012`. |
| `y_sdg05_final` | float | index points | Outcome of SDG 5 in 2024: `sdg05_2024`. |
| `y_sdg05_change` | float | index points | Outcome of SDG 5 in change: `sdg05_2024 - sdg05_2012`. |
| `sdg06_2012` | float | index, 0–100 | SDG 6 (Clean water and sanitation) index of the Atlas, initial value (near the 2012 census): `index_sdg6` of `data/raw/sdg_goals/sdg06/sdg06.csv`. |
| `sdg06_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg06_initial` | float | index points | Outcome of SDG 6 in 2012 (Section 4.5): `sdg06_2012`. |
| `y_sdg06_final` | float | index points | Outcome of SDG 6 in 2024: `sdg06_2024`. |
| `y_sdg06_change` | float | index points | Outcome of SDG 6 in change: `sdg06_2024 - sdg06_2012`. |
| `sdg07_2012` | float | index, 0–100 | SDG 7 (Affordable and clean energy) index of the Atlas, initial value (near the 2012 census): `index_sdg7` of `data/raw/sdg_goals/sdg07/sdg07.csv`. |
| `sdg07_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg07_initial` | float | index points | Outcome of SDG 7 in 2012 (Section 4.5): `sdg07_2012`. |
| `y_sdg07_final` | float | index points | Outcome of SDG 7 in 2024: `sdg07_2024`. |
| `y_sdg07_change` | float | index points | Outcome of SDG 7 in change: `sdg07_2024 - sdg07_2012`. |
| `sdg08_2012` | float | index, 0–100 | SDG 8 (Decent work and economic growth) index of the Atlas, initial value (near the 2012 census): `index_sdg8` of `data/raw/sdg_goals/sdg08/sdg08.csv`. |
| `sdg08_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg08_initial` | float | index points | Outcome of SDG 8 in 2012 (Section 4.5): `sdg08_2012`. |
| `y_sdg08_final` | float | index points | Outcome of SDG 8 in 2024: `sdg08_2024`. |
| `y_sdg08_change` | float | index points | Outcome of SDG 8 in change: `sdg08_2024 - sdg08_2012`. |
| `sdg09_2012` | float | index, 0–100 | SDG 9 (Industry, innovation and infrastructure) index of the Atlas, initial value (near the 2012 census): `index_sdg9` of `data/raw/sdg_goals/sdg09/sdg09.csv`. |
| `sdg09_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg09_initial` | float | index points | Outcome of SDG 9 in 2012 (Section 4.5): `sdg09_2012`. |
| `y_sdg09_final` | float | index points | Outcome of SDG 9 in 2024: `sdg09_2024`. |
| `y_sdg09_change` | float | index points | Outcome of SDG 9 in change: `sdg09_2024 - sdg09_2012`. |
| `sdg10_2012` | float | index, 0–100 | SDG 10 (Reduced inequalities) index of the Atlas, initial value (near the 2012 census): `index_sdg10` of `data/raw/sdg_goals/sdg10/sdg10.csv`. |
| `sdg10_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg10_initial` | float | index points | Outcome of SDG 10 in 2012 (Section 4.5): `sdg10_2012`. |
| `y_sdg10_final` | float | index points | Outcome of SDG 10 in 2024: `sdg10_2024`. |
| `y_sdg10_change` | float | index points | Outcome of SDG 10 in change: `sdg10_2024 - sdg10_2012`. |
| `sdg11_2012` | float | index, 0–100 | SDG 11 (Sustainable cities and communities) index of the Atlas, initial value (near the 2012 census): `index_sdg11` of `data/raw/sdg_goals/sdg11/sdg11.csv`. |
| `sdg11_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg11_initial` | float | index points | Outcome of SDG 11 in 2012 (Section 4.5): `sdg11_2012`. |
| `y_sdg11_final` | float | index points | Outcome of SDG 11 in 2024: `sdg11_2024`. |
| `y_sdg11_change` | float | index points | Outcome of SDG 11 in change: `sdg11_2024 - sdg11_2012`. |
| `sdg13_2012` | float | index, 0–100 | SDG 13 (Climate action) index of the Atlas, initial value (near the 2012 census): `index_sdg13` of `data/raw/sdg_goals/sdg13/sdg13.csv`. |
| `sdg13_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg13_initial` | float | index points | Outcome of SDG 13 in 2012 (Section 4.5): `sdg13_2012`. |
| `y_sdg13_final` | float | index points | Outcome of SDG 13 in 2024: `sdg13_2024`. |
| `y_sdg13_change` | float | index points | Outcome of SDG 13 in change: `sdg13_2024 - sdg13_2012`. |
| `sdg15_2012` | float | index, 0–100 | SDG 15 (Life on land) index of the Atlas, initial value (near the 2012 census): `index_sdg15` of `data/raw/sdg_goals/sdg15/sdg15.csv`. |
| `sdg15_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg15_initial` | float | index points | Outcome of SDG 15 in 2012 (Section 4.5): `sdg15_2012`. |
| `y_sdg15_final` | float | index points | Outcome of SDG 15 in 2024: `sdg15_2024`. |
| `y_sdg15_change` | float | index points | Outcome of SDG 15 in change: `sdg15_2024 - sdg15_2012`. |
| `sdg16_2012` | float | index, 0–100 | SDG 16 (Peace, justice and strong institutions) index of the Atlas, initial value (near the 2012 census): `index_sdg16` of `data/raw/sdg_goals/sdg16/sdg16.csv`. |
| `sdg16_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg16_initial` | float | index points | Outcome of SDG 16 in 2012 (Section 4.5): `sdg16_2012`. |
| `y_sdg16_final` | float | index points | Outcome of SDG 16 in 2024: `sdg16_2024`. |
| `y_sdg16_change` | float | index points | Outcome of SDG 16 in change: `sdg16_2024 - sdg16_2012`. |
| `sdg17_2012` | float | index, 0–100 | SDG 17 (Partnerships for the goals) index of the Atlas, initial value (near the 2012 census): `index_sdg17` of `data/raw/sdg_goals/sdg17/sdg17.csv`. |
| `sdg17_2024` | float | index, 0–100 | The same, final value (near the 2024 census). |
| `y_sdg17_initial` | float | index points | Outcome of SDG 17 in 2012 (Section 4.5): `sdg17_2012`. |
| `y_sdg17_final` | float | index points | Outcome of SDG 17 in 2024: `sdg17_2024`. |
| `y_sdg17_change` | float | index points | Outcome of SDG 17 in change: `sdg17_2024 - sdg17_2012`. |

## Codebook: `mgwr_local.csv`

| Column | Type | Definition |
|---|---|---|
| `geo_id` | string | Municipality key. |
| `name` | string | Municipality name. |
| `panel` | string | One of `initial`, `final`, `change`. |
| `b0` | float | Local intercept, in standardized units. |
| `b1_std` | float | Local slope, in standardized units. |
| `b1_original` | float | Local slope in original units, `b1_std * sd(y) / sd(x)`, comparable with the slope of the ordinary least squares fit. |
| `t_b1` | float | Local t-value of the slope. |
| `significant` | boolean | True when the absolute t-value exceeds the critical value at the corrected level, 0.05 divided by the effective number of parameters of the slope surface. |
| `significant_uncorrected` | boolean | True when the absolute t-value exceeds the critical value at an uncorrected 0.05 level. |
| `local_r2` | float | Local R-squared of the multiscale fit: one minus the kernel-weighted sum of squared residuals over the kernel-weighted total sum of squares around the municipality, with the adaptive bisquare kernel of the slope surface, on the standardized variables (Figure 3). |
| `local_r2_place` | float | Local R-squared of the place model (a local intercept, no light), on the same kernel as `local_r2`. |
| `local_r2_gain` | float | `local_r2 - local_r2_place`: what light adds to the local fit beyond place, mapped in Figure 3. |
| `dept_name` | string | Department name. |

## Codebook: `ols_fits.csv`

| Column | Type | Definition |
|---|---|---|
| `arm` | string | The light measure or sample: `baseline`, `offset`, `asinh`, `base`, `step` (the change chained across the step of January 2017) or `lit` (only municipalities with initial light of at least 0.01), as defined in `code/config.py`. |
| `panel` | string | One of `initial`, `final`, `change`. |
| `a` | float | Intercept. |
| `se_a` | float | HC1 robust standard error of the intercept. |
| `b` | float | Slope on the light measure. |
| `se_b` | float | HC1 robust standard error of the slope. |
| `t_b` | float | Slope divided by its standard error. |
| `p_b` | float | Two-sided p-value of the slope with the HC1 error, from a t distribution with n − 2 degrees of freedom. |
| `se_a_conley` | float | Conley standard error of the intercept, Bartlett kernel, 200 km cutoff (the one the paper uses). |
| `se_b_conley100` | float | Conley standard error of the slope, Bartlett kernel, 100 km cutoff. |
| `se_b_conley200` | float | The same, 200 km cutoff: the standard error behind every band and star of the paper. |
| `se_b_conley300` | float | The same, 300 km cutoff. |
| `p_b_conley` | float | Two-sided p-value of the slope with the 200 km Conley error, t distribution with n − 2 degrees of freedom. |
| `moran` | float | Moran's I of the residuals, each municipality's 8 nearest neighbours, row-standardized. |
| `moran_p` | float | Permutation p-value of `moran`, 999 permutations, folded as in PySAL's esda. |
| `r2` | float | R-squared. |
| `n` | integer | Municipalities used. |

## Codebook: `mgwr_fits.csv`

| Column | Type | Definition |
|---|---|---|
| `arm` | string | The bandwidth search: `baseline` (floor of 10 neighbours) or `pkgfloor` (the package default floor of 44). |
| `panel` | string | One of `initial`, `final`, `change`. |
| `bw_intercept` | integer | Selected bandwidth of the intercept surface, in nearest neighbours. |
| `bw_slope` | integer | Selected bandwidth of the slope surface, in nearest neighbours. |
| `bw_min` | float | The floor the bandwidth search started from. |
| `slope_at_ceiling` | boolean | True when the slope bandwidth reaches n − 1 or more neighbours: the data do not support a slope that varies over space. |
| `enp_intercept` | float | Effective number of parameters of the intercept surface. |
| `enp_slope` | float | Effective number of parameters of the slope surface. |
| `crit_t_slope` | float | Critical absolute t-value for the slope at the corrected level. |
| `crit_t_uncorrected` | float | Critical absolute t-value at an uncorrected 0.05 level. |
| `aicc_mgwr` | float | Corrected Akaike criterion of the multiscale model, standardized variables. |
| `r2_mgwr` | float | R-squared of the multiscale model. |
| `loo_r2_mgwr` | float | R-squared of the multiscale model with each municipality left out of its own fit: one minus the sum of squared leave-one-out residuals `e_i / (1 - h_ii)` over the total sum of squares, with `h_ii` the diagonal of the hat matrix. |
| `moran_mgwr` | float | Moran's I of the residuals of the multiscale model, standardized units, as `moran` in `ols_fits.csv`. |
| `moran_mgwr_p` | float | Permutation p-value of `moran_mgwr`. |
| `aicc_ols` | float | Corrected Akaike criterion of ordinary least squares on the same standardized variables. |
| `loo_r2_ols` | float | R-squared of ordinary least squares with each municipality left out of its own fit. |
| `p_vary_intercept` | float | Monte Carlo p-value that the intercept surface does not vary over space: the share of shuffles of the locations whose surface varies at least as much as the observed one, counting the observed fit. Baseline arm only. |
| `p_vary_slope` | float | The same for the slope surface. Baseline arm only. |
| `r2_ols` | float | R-squared of ordinary least squares. |
| `b1_min` | float | Smallest local slope, original units. |
| `b1_median` | float | Median local slope, original units. |
| `b1_max` | float | Largest local slope, original units. |
| `n_sig_pos` | integer | Municipalities with a significant positive local slope, corrected level. |
| `n_sig_neg` | integer | Municipalities with a significant negative local slope, corrected level. |
| `n_ns` | integer | Municipalities whose local slope is not significant at the corrected level. |
| `n_sig_pos_uncorrected` | integer | As `n_sig_pos`, at the uncorrected level. |
| `n_sig_neg_uncorrected` | integer | As `n_sig_neg`, at the uncorrected level. |
| `n` | integer | Municipalities used. |

## Codebook: `place_fits.csv`

Both models are estimated on the standardized variables, with the adaptive bisquare kernel of the multiscale model; each bandwidth minimizes the corrected Akaike criterion over every number of neighbours from 10 to 343.

| Column | Type | Meaning |
|---|---|---|
| `panel` | string | One of `initial`, `final`, `change`. |
| `bw_place` | integer | Bandwidth of the place model, a local intercept with no light, in nearest neighbours. |
| `enp_place` | float | Effective number of parameters of the place model, the trace of its smoother. |
| `r2_place` | float | R-squared of the place model. |
| `loo_r2_place` | float | R-squared of the place model with each municipality left out of its own fit. |
| `self_weight_place` | float | Mean weight a municipality receives in its own fitted value under the place model, the mean diagonal of the smoother. |
| `aicc_place` | float | Corrected Akaike criterion of the place model. |
| `moran_place` | float | Moran's I of the residuals of the place model, as `moran` in `ols_fits.csv`. |
| `moran_place_p` | float | Permutation p-value of `moran_place`. |
| `bw_mixed` | integer | Bandwidth of the local intercept of the model with place and one slope on light. |
| `enp_mixed` | float | Effective number of parameters of that model, the trace of its hat matrix. |
| `b_mixed` | float | Its slope on light, in original units, comparable with `b` in `ols_fits.csv`. |
| `se_mixed_hc` | float | Standard error of `b_mixed`, robust to heteroskedasticity only. |
| `se_mixed_conley100` | float | Conley standard error of `b_mixed`, Bartlett kernel, 100 km cutoff. |
| `se_mixed_conley200` | float | The same, 200 km cutoff, the one the paper uses. |
| `se_mixed_conley300` | float | The same, 300 km cutoff. |
| `p_mixed_conley` | float | Two-sided p-value of `b_mixed` with the 200 km Conley error, t distribution with n minus `enp_mixed` degrees of freedom. |
| `ci_lo_mixed` | float | Lower end of the 95 percent interval of `b_mixed`, 200 km Conley error. |
| `ci_hi_mixed` | float | Upper end of that interval. |
| `r2_mixed` | float | R-squared of the model with place and one slope. |
| `loo_r2_mixed` | float | R-squared of the model with place and one slope, with each municipality left out of its own fit. |
| `diff_mixed_ols` | float | The slope of the model with place and one slope minus the slope of ordinary least squares, original units. |
| `se_diff_mixed_ols` | float | Conley standard error of that difference at the headline cutoff, from the residuals of the model with place and one slope. |
| `p_diff_mixed_ols` | float | Two-sided p-value of that difference. |
| `b_between` | float | Slope between neighbourhoods: the least squares slope of the local mean of the index on the local mean of light, at the bandwidth of the model with place and one slope, original units. |
| `share_within` | float | Share of the variance of light left after its local mean is removed, the variation the slope with place is estimated from. |
| `aicc_mixed` | float | Its corrected Akaike criterion. |
| `moran_mixed` | float | Moran's I of its residuals. |
| `moran_mixed_p` | float | Permutation p-value of `moran_mixed`. |
| `n` | integer | Municipalities used. |

## Codebook: `goal_fits.csv`

One row per indicator and panel: the total index (`total`) and the 15 goals, each in `initial`, `final` and `change`.
The three models are those of Figure 4, fitted by the same code; the row of the total index equals the fits of Figure 4.
The model with place and one slope is not fitted here, and the Monte Carlo test of slope variation is not run.
A standardized slope is in standard deviations of the index per standard deviation of the light measure.

| Column | Type | Definition |
|---|---|---|
| `indicator` | string | `total`, or the two-digit code of a goal, `01` to `17`. |
| `label` | string | The printed name: the Sustainable Development Index, or `SDG N:` and the goal title of its `datapackage.json`. |
| `panel` | string | One of `initial`, `final`, `change`. |
| `n` | integer | Municipalities used. |
| `b_ols` | float | Slope of light alone (ordinary least squares), original units: index points per log unit of light. |
| `se_ols_conley` | float | Conley standard error of `b_ols`, Bartlett kernel, 200 km cutoff. |
| `p_ols_conley` | float | Two-sided p-value of `b_ols` with that error, t distribution with n − 2 degrees of freedom. |
| `ci_lo_ols` | float | Lower end of the 95 percent interval of `b_ols`. |
| `ci_hi_ols` | float | Upper end of that interval. |
| `b_ols_std` | float | `b_ols` in standardized units, `b_ols * sd(x) / sd(y)` with population standard deviations. |
| `ci_lo_ols_std` | float | `ci_lo_ols` in standardized units. |
| `ci_hi_ols_std` | float | `ci_hi_ols` in standardized units. |
| `r2_ols` | float | R-squared of light alone. |
| `loo_r2_ols` | float | R-squared of light alone with each municipality left out of its own fit. |
| `bw_place` | integer | Bandwidth of the place model, in nearest neighbours. |
| `r2_place` | float | R-squared of the place model. |
| `loo_r2_place` | float | R-squared of the place model with each municipality left out of its own fit. |
| `bw_intercept_mgwr` | integer | Bandwidth of the intercept surface of the multiscale model. |
| `bw_slope_mgwr` | integer | Bandwidth of its slope surface. |
| `slope_at_ceiling` | boolean | True when the slope bandwidth reaches n − 1 or more neighbours: the data do not support a slope that varies over space. |
| `r2_mgwr` | float | R-squared of the multiscale model. |
| `loo_r2_mgwr` | float | R-squared of the multiscale model with each municipality left out of its own fit. |
| `aicc_mgwr` | float | Corrected Akaike criterion of the multiscale model, standardized variables. |
| `b1_std_min` | float | Smallest local slope, standardized units. |
| `b1_std_median` | float | Median local slope, standardized units. |
| `b1_std_max` | float | Largest local slope, standardized units. |
| `n_sig_pos` | integer | Municipalities with a significant positive local slope, corrected level. |
| `n_sig_neg` | integer | Municipalities with a significant negative local slope, corrected level. |
| `gain_loo` | float | `loo_r2_mgwr - loo_r2_place`: what light adds beyond place, with each municipality left out of its own fit. |
| `share_sig` | float | `(n_sig_pos + n_sig_neg) / n`. |

## Codebook: `goal_local.csv`

| Column | Type | Definition |
|---|---|---|
| `indicator` | string | As in `goal_fits.csv`. |
| `panel` | string | One of `initial`, `final`, `change`. |
| `geo_id` | string | Municipality key. |
| `b1_std` | float | Local slope of the multiscale model, standardized units. |
| `b1_original` | float | The same slope in original units, `b1_std * sd(y) / sd(x)`. |
| `significant` | boolean | True when the local slope is significant at the corrected level, as in `mgwr_local.csv`. |

## Sources, license, and citation

The development data is the SDG Atlas of Bolivia 2026 by SDSN Bolivia, and the light data is NTL4Bolivia v2.2, built on the VIIRS-like series of Cheng et al. (2026).
Both were read from the GeoDevelopment Observatory of Bolivia at a pinned commit, which `data/raw/README.md` records.
Cite the original producers when you use these values, and see their documentation for the terms that apply.

## Rebuild

```
python code/run_all.py
```
