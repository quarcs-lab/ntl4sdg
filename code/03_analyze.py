"""Stage 03: every estimate in the paper, and every file that carries one.

Reads   data/derived/panel.parquet          (and nothing else)
Writes  tables/table1_ols.csv         the section 4 CSV of Figure 1
        tables/table2_mgwr.csv        the section 4 CSV of the MGWR fits
        tables/mgwr_local_estimates.csv   one row per municipality and panel
        tables/taba1_robustness.tex   bare tabular, appendix Table A.1
        tables/tabb1_estimates.tex    bare tabular, appendix Table B.1: slopes,
                                      standard errors and constants
        tables/tabb2_models.tex       bare tabular, appendix Table B.2: bandwidths,
                                      information criteria, both R2, Moran's I
        tables/tabb3_local.tex        bare tabular, appendix Table B.3: local
                                      slope counts, Monte Carlo test
        tables/tabc1_goals.tex        bare tabular, appendix Table C.1: the
                                      goal indices of Section 4.5 in levels
        tables/tabc2_goals_change.tex bare tabular, appendix Table C.2: the same
                                      for the change (both from code/goals.py)
        tables/tabc1_goals.csv        the fits of both tables, every column
        tables/estimates.tex          one \\newcommand per number the prose cites
        data/derived/ols_fits.parquet, mgwr_fits.parquet, mgwr_local.parquet,
                     place_fits.parquet, goal_fits.parquet, goal_local.parquet
                                      tidy fits, exported to data/clean/
        data/derived/summary.txt      the plain-language summary of section 4
        data/derived/fig_annotations.json  everything 04_figures.py draws

Four models are estimated for each panel (D-0033): light alone (ordinary
least squares), place alone (a local intercept, no light), place and light
with one slope, and place and light with a varying slope (the multiscale
model). Every standard error, band and star uses the Conley errors at
config.CONLEY_KM.

Nothing downstream recomputes anything. 04_figures.py draws from the JSON
written here, so a figure can never disagree with the table beside it, and
05_export_clean.py copies the tidy fits rather than refitting them. Every
decimal the paper prints has two decimals (latexout.num, D-0032); the log
offset alone keeps the three it was chosen with.
"""
from __future__ import annotations

import json
import pathlib
import sys

import mapclassify
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import config as C          # noqa: E402
import estimators as E      # noqa: E402
import goals as G           # noqa: E402
import latexout as L        # noqa: E402
import spatial as S         # noqa: E402

GRID_POINTS = 101           # resolution of the fitted line and its band
CUTOFF_NAMES = ("Short", "Mid", "Long")   # macro names of the Conley cutoffs, in order
assert len(CUTOFF_NAMES) == len(C.CONLEY_CUTOFFS_KM)
AXIS_PAD = 0.04             # share of the data range added to each axis end


# --------------------------------------------------------------------------- #
# Ordinary least squares: Figure 1, Table 1 and the robustness arms
# --------------------------------------------------------------------------- #
def coords_of(panel: pd.DataFrame) -> np.ndarray:
    return panel[list(C.COORD_COLS)].to_numpy(float)


def arm_rows(panel: pd.DataFrame, arm: str) -> pd.DataFrame:
    """The municipalities an arm estimates on (every one, except a sample arm)."""
    return panel.loc[C.arm_sample(panel, arm)]


def fit_ols(panel: pd.DataFrame) -> dict[tuple[str, str], E.Fit]:
    """One HC1 fit per (arm, panel). The baseline arm is Figure 1."""
    out = {}
    for arm in C.ARMS:
        sub = arm_rows(panel, arm)
        for p in C.PANELS:
            out[(arm, p)] = E.ols_hc1(sub[C.y_col(p)], sub[C.x_col(p, arm)])
    return out


def fit_ols_conley(panel: pd.DataFrame) -> dict[tuple[str, str, int], E.Fit]:
    """The same fits with Conley errors, one per (arm, panel, cutoff in km)."""
    out = {}
    for arm in C.ARMS:
        sub = arm_rows(panel, arm)
        coords = coords_of(sub)
        for p in C.PANELS:
            for km in C.CONLEY_CUTOFFS_KM:
                out[(arm, p, km)] = E.ols_conley(sub[C.y_col(p)], sub[C.x_col(p, arm)],
                                                 coords, km)
    return out


def headline(conley: dict) -> dict[tuple[str, str], E.Fit]:
    """The Conley fits at the headline cutoff, keyed like `fit_ols`."""
    return {(arm, p): m for (arm, p, km), m in conley.items() if km == C.CONLEY_KM}


def tidy_ols(fits: dict, conley: dict, panel: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (arm, p), m in fits.items():
        sub = arm_rows(panel, arm)
        coords = coords_of(sub)
        h = conley[(arm, p, C.CONLEY_KM)]
        resid = (sub[C.y_col(p)].to_numpy(float) - m.params[E.CONST]
                 - m.params[E.SLOPE] * sub[C.x_col(p, arm)].to_numpy(float))
        moran, moran_p = S.moran_i(resid, coords)
        row = dict(arm=arm, panel=p, a=m.params[E.CONST], se_a=m.bse[E.CONST],
                   b=m.params[E.SLOPE], se_b=m.bse[E.SLOPE],
                   t_b=m.tvalues[E.SLOPE], p_b=m.pvalues[E.SLOPE],
                   se_a_conley=h.bse[E.CONST])
        row.update({f"se_b_conley{km}": conley[(arm, p, km)].bse[E.SLOPE]
                    for km in C.CONLEY_CUTOFFS_KM})
        row.update(p_b_conley=h.pvalues[E.SLOPE], moran=moran, moran_p=moran_p,
                   r2=m.r2, n=m.nobs)
        rows.append(row)
    return pd.DataFrame(rows)


def table1_csv(fits: dict, path) -> None:
    """The section 4 CSV: a, b, SE, p, R2, N for each panel of Figure 1.

    `fits` are the headline Conley fits, so the errors are the paper's.
    """
    rows = []
    for p in C.PANELS:
        m = fits[(C.BASELINE_ARM, p)]
        rows.append(dict(panel=C.PANEL_LABELS[p], a=m.params[E.CONST],
                         b=m.params[E.SLOPE], se=m.bse[E.SLOPE],
                         p=m.pvalues[E.SLOPE], r2=m.r2, n=m.nobs))
    pd.DataFrame(rows).to_csv(path, index=False, float_format="%.6f")


def robustness_rows(fits: dict) -> list[str]:
    """One row per arm: slope with stars over its Conley standard error."""
    body = [" & " + " & ".join(L.esc(C.PANEL_LABELS[p]) for p in C.PANELS) + r" \\",
            r"\midrule",
            r"\multicolumn{4}{l}{\textit{Ordinary least squares slope}} \\"]
    for arm in C.ARMS:
        ms = [fits[(arm, p)] for p in C.PANELS]
        # An arm that changes the change alone repeats the baseline in levels,
        # so its level cells print a dash rather than a copy.
        shown = [arm not in C.CHANGE_ONLY_ARMS or p not in C.LEVEL_PANELS for p in C.PANELS]
        body.append(C.ARM_LABELS[arm] + " & "
                    + " & ".join(f"{L.cell(m.params[E.SLOPE])}{L.stars(m.pvalues[E.SLOPE])}"
                                 if on else "--" for m, on in zip(ms, shown)) + r" \\")
        body.append(" & " + " & ".join(f"({L.num(m.bse[E.SLOPE])})" if on else ""
                                       for m, on in zip(ms, shown)) + r" \\")
    return body


def ols_macros(fits: dict, hc1: dict, conley: dict) -> dict[str, str]:
    """`fits` are the headline Conley fits; `hc1` and `conley` the other errors."""
    out: dict[str, str] = {"conleyKm": L.num_int(C.CONLEY_KM),
                           "moranNeighbours": L.num_int(C.MORAN_K),
                           "moranPermutations": L.num_int(C.MORAN_PERMUTATIONS)}
    out.update({f"conleyKm{CUTOFF_NAMES[i]}": L.num_int(km)
                for i, km in enumerate(C.CONLEY_CUTOFFS_KM)})
    out["dimFloor"] = f"{C.DIM_FLOOR:g}"
    out["nLit"] = L.num_int(fits[("lit", "initial")].nobs)
    for arm in C.ARMS:
        for p in C.PANELS:
            if arm in C.CHANGE_ONLY_ARMS and p in C.LEVEL_PANELS:
                continue
            m = fits[(arm, p)]
            tag = "Ols" + C.ARM_MACRO[arm] + C.PANEL_MACRO[p]
            out["beta" + tag] = L.num(m.params[E.SLOPE])
            out["se" + tag] = L.num(m.bse[E.SLOPE])
            if arm in C.SAMPLE_ARMS:
                out["rsq" + tag] = L.num(m.r2)
            if arm == C.BASELINE_ARM:
                out["seHc" + tag] = L.num(hc1[(arm, p)].bse[E.SLOPE])
                for i, km in enumerate(C.CONLEY_CUTOFFS_KM):
                    out[f"seConley{CUTOFF_NAMES[i]}" + tag] = L.num(
                        conley[(arm, p, km)].bse[E.SLOPE])
                out["p" + tag] = L.pfmt(m.pvalues[E.SLOPE])
                out["rsq" + tag] = L.num(m.r2)
                out["const" + tag] = L.num(m.params[E.CONST])
    return out


def ols_annotations(panel: pd.DataFrame, fits: dict) -> dict:
    """Scatter points, fitted line and band for each panel of Figure 1.

    `fits` are the headline Conley fits, so the band is spatially robust.
    """
    out = {}
    for p in C.PANELS:
        m = fits[(C.BASELINE_ARM, p)]
        x = panel[C.x_col(p)].to_numpy(float)
        y = panel[C.y_col(p)].to_numpy(float)
        grid = np.linspace(x.min(), x.max(), GRID_POINTS)
        yhat, lo, hi = E.confidence_band(m, grid)
        out[p] = dict(
            title=C.PANEL_LABELS[p], xlabel=C.XLABELS[p], ylabel=C.YLABELS[p],
            x=x.tolist(), y=y.tolist(), grid=grid.tolist(),
            yhat=yhat.tolist(), lo=lo.tolist(), hi=hi.tolist(),
            a=float(m.params[E.CONST]), b=float(m.params[E.SLOPE]),
            se=float(m.bse[E.SLOPE]), p=float(m.pvalues[E.SLOPE]),
            r2=float(m.r2), n=int(m.nobs),
            b_txt=L.num(m.params[E.SLOPE]), r2_txt=L.num(m.r2),
        )
    # Panels A and B share identical axis ranges, so levels compare across years.
    xs = np.concatenate([out[p]["x"] for p in C.LEVEL_PANELS])
    ys = np.concatenate([out[p]["y"] for p in C.LEVEL_PANELS])
    shared = dict(xlim=_padded(xs), ylim=_padded(ys))
    for p in C.LEVEL_PANELS:
        out[p].update(shared)
    out["change"].update(xlim=_padded(np.asarray(out["change"]["x"])),
                         ylim=_padded(np.asarray(out["change"]["y"])))
    return out


def _padded(v: np.ndarray) -> list[float]:
    lo, hi = float(np.min(v)), float(np.max(v))
    pad = (hi - lo) * AXIS_PAD
    return [lo - pad, hi + pad]


# --------------------------------------------------------------------------- #
# Multiscale geographically weighted regression: Figures 2 to 4, Table B.1
# --------------------------------------------------------------------------- #
def fit_all_mgwr(panel: pd.DataFrame) -> dict[tuple[str, str], S.MgwrFit]:
    coords = coords_of(panel)
    fits = {}
    for marm, spec in C.MGWR_ARMS.items():
        for p in C.PANELS:
            fits[(marm, p)] = S.fit_mgwr(coords, panel[C.y_col(p)],
                                         panel[C.x_col(p)], bw_min=spec["bw_min"])
            f = fits[(marm, p)]
            print(f"03_analyze: MGWR {marm:>8} {p:>7}: bw = {f.bw.astype(int).tolist()}, "
                  f"AICc {f.aicc:.1f} (OLS {f.aicc_ols:.1f})", flush=True)
    bound = {p: fits[("baseline", p)].at_floor() for p in C.PANELS}
    bound = {p: j for p, j in bound.items() if j}
    if bound:
        raise SystemExit(
            f"03_analyze: a baseline bandwidth sits on the search floor "
            f"({C.MGWR_BW_MIN} neighbours) in {bound}. The search is constrained, so "
            "the bandwidth is not an AICc optimum. Lower config.MGWR_BW_MIN with a "
            "DECISIONS.md entry, or report the constraint; never ignore it.")
    # A bandwidth on the ceiling is a result, not a failure: the AICc kept
    # falling as the surface widened, so the data do not support a surface that
    # varies. It is reported, and the model with one slope is read (D-0033).
    # The Monte Carlo test that each surface varies over space (D-0040), on
    # the baseline fits.
    for p in C.PANELS:
        f = fits[("baseline", p)]
        f.p_vary = S.spatial_variability(coords, panel[C.y_col(p)], panel[C.x_col(p)], f)
        print(f"03_analyze: spatial variability {p:>7}: p = {f.p_vary.round(3).tolist()} "
              f"({C.VARIABILITY_PERMUTATIONS} shuffles)", flush=True)
    for p in C.PANELS:
        for j in fits[("baseline", p)].at_ceiling():
            print(f"03_analyze: NOTICE the {C.PARAM_NAMES[j]} bandwidth of the {p} panel "
                  f"reaches the search ceiling ({int(fits[('baseline', p)].bw[j])} of "
                  f"{fits[('baseline', p)].n}); read that surface as one value.", flush=True)
    return fits


def fit_place_models(panel: pd.DataFrame) -> dict[str, tuple[S.PlaceFit, S.MixedFit]]:
    """Place alone, and place and light with one slope, for every panel (baseline)."""
    coords = coords_of(panel)
    out = {}
    for p in C.PANELS:
        pl = S.fit_place(coords, panel[C.y_col(p)])
        mx = S.fit_mixed(coords, panel[C.y_col(p)], panel[C.x_col(p)])
        print(f"03_analyze: place {p:>7}: bw {pl.bw}, R2 {pl.r2:.2f} (left out {pl.loo_r2:.2f}), "
              f"AICc {pl.aicc:.1f}; one slope: bw {mx.bw}, slope {mx.b:.2f}, R2 {mx.r2:.2f} "
              f"(left out {mx.loo_r2:.2f}), AICc {mx.aicc:.1f}; minus light alone "
              f"{mx.diff:.2f} (se {mx.se_diff:.2f}); between {mx.b_between:.2f}", flush=True)
        out[p] = (pl, mx)
    return out


def tidy_place(place: dict, panel: pd.DataFrame) -> pd.DataFrame:
    coords = coords_of(panel)
    rows = []
    for p, (pl, mx) in place.items():
        mp, mp_p = S.moran_i(pl.resid, coords)
        mm, mm_p = S.moran_i(mx.resid, coords)
        row = dict(panel=p, bw_place=pl.bw, enp_place=pl.enp, r2_place=pl.r2,
                   loo_r2_place=pl.loo_r2, self_weight_place=pl.self_weight,
                   aicc_place=pl.aicc, moran_place=mp, moran_place_p=mp_p,
                   bw_mixed=mx.bw, enp_mixed=mx.enp, b_mixed=mx.b, se_mixed_hc=mx.se["hc"])
        row.update({f"se_mixed_conley{km}": mx.se[km] for km in C.CONLEY_CUTOFFS_KM})
        row.update(p_mixed_conley=mx.p[C.CONLEY_KM], ci_lo_mixed=mx.ci[0],
                   ci_hi_mixed=mx.ci[1], r2_mixed=mx.r2, loo_r2_mixed=mx.loo_r2,
                   diff_mixed_ols=mx.diff, se_diff_mixed_ols=mx.se_diff,
                   p_diff_mixed_ols=mx.p_diff, b_between=mx.b_between,
                   share_within=mx.share_within, aicc_mixed=mx.aicc,
                   moran_mixed=mm, moran_mixed_p=mm_p, n=pl.n)
        rows.append(row)
    return pd.DataFrame(rows)


def counts(f: S.MgwrFit, corrected: bool = True) -> tuple[int, int, int]:
    sig = f.sig if corrected else f.sig_unc
    pos = int((sig & (f.b1 > 0)).sum())
    neg = int((sig & (f.b1 < 0)).sum())
    return pos, neg, f.n - pos - neg


def tidy_mgwr(fits: dict, panel: pd.DataFrame) -> pd.DataFrame:
    coords = coords_of(panel)
    rows = []
    for (marm, p), f in fits.items():
        pos, neg, ns = counts(f)
        upos, uneg, _ = counts(f, corrected=False)
        moran, moran_p = S.moran_i(f.resid, coords)
        rows.append(dict(arm=marm, panel=p, bw_intercept=int(f.bw[0]), bw_slope=int(f.bw[1]),
                         bw_min=f.bw_min, slope_at_ceiling=1 in f.at_ceiling(),
                         enp_intercept=f.enp[0], enp_slope=f.enp[1],
                         crit_t_slope=f.crit_corrected[1], crit_t_uncorrected=f.crit_uncorrected,
                         aicc_mgwr=f.aicc, r2_mgwr=f.r2, loo_r2_mgwr=f.loo_r2,
                         moran_mgwr=moran, moran_mgwr_p=moran_p,
                         aicc_ols=f.aicc_ols, r2_ols=f.r2_ols, loo_r2_ols=f.loo_r2_ols,
                         p_vary_intercept=(f.p_vary[0] if f.p_vary is not None else np.nan),
                         p_vary_slope=(f.p_vary[1] if f.p_vary is not None else np.nan),
                         b1_min=float(f.b1.min()), b1_median=float(np.median(f.b1)),
                         b1_max=float(f.b1.max()), n_sig_pos=pos, n_sig_neg=neg, n_ns=ns,
                         n_sig_pos_uncorrected=upos, n_sig_neg_uncorrected=uneg, n=f.n))
    return pd.DataFrame(rows)


def table2_csv(tidy: pd.DataFrame, path) -> None:
    """The section 4 CSV: bandwidths, AICc, global R2 of the MGWR fit, OLS AICc."""
    t = tidy[tidy["arm"] == "baseline"].copy()
    t["panel"] = t["panel"].map(C.PANEL_LABELS)
    cols = ["panel", "bw_intercept", "bw_slope", "slope_at_ceiling", "aicc_mgwr", "r2_mgwr",
            "aicc_ols", "r2_ols", "enp_slope", "crit_t_slope", "n"]
    t[cols].to_csv(path, index=False, float_format="%.6f")


def tabb_tex(ols: dict, hc1: dict, conley: dict, fits: dict, place: dict,
             tidy_ols_frame: pd.DataFrame, tidy_mgwr_frame: pd.DataFrame,
             tidy_place_frame: pd.DataFrame, path_slopes, path_models,
             path_local) -> None:
    """Appendix Tables B.1 to B.3: every estimate behind Figures 1 to 4 that no figure shows.

    Figure 1 shows each slope and R2, and Figure 4 every slope and R2 of the
    four models. Table B.1 carries the slopes with their standard errors and
    the constants, and the test of the one slope against light alone; Table
    B.2 the bandwidths, information criteria, both forms of R2 and the spatial
    dependence left in the residuals of each model; Table B.3 the local slopes
    of the varying-slope model (the counts behind the white municipalities of
    the maps and the Monte Carlo test of variation). One table would not fit
    on a page.
    `ols` holds the headline Conley fits.
    """
    ms = [ols[(C.BASELINE_ARM, p)] for p in C.PANELS]
    fs = [fits[("baseline", p)] for p in C.PANELS]
    pls = [place[p][0] for p in C.PANELS]
    mxs = [place[p][1] for p in C.PANELS]
    to = tidy_ols_frame.set_index(["arm", "panel"])
    tm = tidy_mgwr_frame.set_index(["arm", "panel"])
    tp = tidy_place_frame.set_index("panel")
    lab = C.MODEL_LABELS

    def row(label, cells):
        return label + " & " + " & ".join(cells) + r" \\"

    def head(text):
        return r"\multicolumn{4}{l}{\textit{" + text + r"}} \\"

    def coef(term):
        return [row(r"Slope" if term == E.SLOPE else "Constant",
                    [f"{L.cell(m.params[term])}{L.stars(m.pvalues[term])}" for m in ms]),
                row("", [f"({L.num(m.bse[term])})" for m in ms])]

    def moran(values, pvalues):
        return [f"{L.cell(v)}{L.stars(q)}" for v, q in zip(values, pvalues)]

    km = C.CONLEY_KM
    body = [" & " + " & ".join(L.esc(C.PANEL_LABELS[p]) for p in C.PANELS) + r" \\",
            r"\midrule",
            head(f"{lab['ols']} (ordinary least squares)"),
            *coef(E.SLOPE), *coef(E.CONST),
            row("Municipalities", [L.num_int(m.nobs) for m in ms]),
            r"\addlinespace",
            head(f"{lab['mixed']}"),
            row("Slope", [f"{L.cell(x.b)}{L.stars(x.p[km])}" for x in mxs]),
            row("", [f"({L.num(x.se[km])})" for x in mxs]),
            r"\addlinespace",
            head(f"{lab['mixed']} against {lab['ols'].lower()}"),
            row("Difference of the two slopes",
                [f"{L.cell(x.diff)}{L.stars(x.p_diff)}" for x in mxs]),
            row("", [f"({L.num(x.se_diff)})" for x in mxs]),
            row("Slope between neighbourhoods", [L.cell(x.b_between) for x in mxs]),
            row("Share of the variance of light within neighbourhoods",
                [L.num(x.share_within) for x in mxs]),
            r"\addlinespace",
            head("Standard error of the slope"),
            row(f"{lab['ols']}, heteroskedasticity only",
                [L.num(hc1[(C.BASELINE_ARM, p)].bse[E.SLOPE]) for p in C.PANELS])]
    for k in C.CONLEY_CUTOFFS_KM:
        body.append(row(f"{lab['ols']}, Conley {L.num_int(k)} km",
                        [L.num(conley[(C.BASELINE_ARM, p, k)].bse[E.SLOPE]) for p in C.PANELS]))
    body.append(row(f"{lab['mixed']}, heteroskedasticity only", [L.num(x.se["hc"]) for x in mxs]))
    for k in C.CONLEY_CUTOFFS_KM:
        body.append(row(f"{lab['mixed']}, Conley {L.num_int(k)} km",
                        [L.num(x.se[k]) for x in mxs]))
    L.raw_tabular(path_slopes, "lccc", body)
    # Table B.3: the local slopes of the varying-slope model, the counts behind
    # the white municipalities of the maps and the Monte Carlo test that the
    # slope and intercept surfaces vary over space (D-0040).
    body = [
        " & " + " & ".join(L.esc(C.PANEL_LABELS[p]) for p in C.PANELS) + r" \\",
        r"\midrule",
        head("Municipalities by local slope, corrected level"),
        row("Significant and positive", [L.num_int(counts(f)[0]) for f in fs]),
        row("Significant and negative", [L.num_int(counts(f)[1]) for f in fs]),
        row("Not significant", [L.num_int(counts(f)[2]) for f in fs]),
        row(r"Critical $|t|$ for the slope", [L.num(f.crit_corrected[1]) for f in fs]),
        r"\addlinespace",
        head(f"Monte Carlo $p$-value that a surface does not vary "
             f"({L.num_int(C.VARIABILITY_PERMUTATIONS)} shuffles)"),
        row("Intercept", [L.num(f.p_vary[0]) for f in fs]),
        row("Slope", [L.num(f.p_vary[1]) for f in fs]),
    ]
    L.raw_tabular(path_local, "lccc", body)
    body = [
        " & " + " & ".join(L.esc(C.PANEL_LABELS[p]) for p in C.PANELS) + r" \\",
        r"\midrule",
        head("Bandwidth (nearest neighbours of " + L.num_int(fs[0].n) + ")"),
        row(lab["place"], [L.num_int(x.bw) for x in pls]),
        row(lab["mixed"], [L.num_int(x.bw) for x in mxs]),
        row(lab["mgwr"] + ", intercept", [L.num_int(f.bw[0]) for f in fs]),
        row(lab["mgwr"] + ", slope", [L.num_int(f.bw[1]) for f in fs]),
        r"\addlinespace",
        head("Corrected Akaike information criterion (standardized variables)"),
        row(lab["ols"], [L.cell(f.aicc_ols) for f in fs]),
        row(lab["place"], [L.cell(x.aicc) for x in pls]),
        row(lab["mixed"], [L.cell(x.aicc) for x in mxs]),
        row(lab["mgwr"], [L.cell(f.aicc) for f in fs]),
        r"\addlinespace",
        head("$R^2$ (standardized variables)"),
        row(lab["ols"], [L.num(f.r2_ols) for f in fs]),
        row(lab["place"], [L.num(x.r2) for x in pls]),
        row(lab["mixed"], [L.num(x.r2) for x in mxs]),
        row(lab["mgwr"], [L.num(f.r2) for f in fs]),
        r"\addlinespace",
        head("$R^2$ with each municipality left out of its own fit"),
        row(lab["ols"], [L.num(f.loo_r2_ols) for f in fs]),
        row(lab["place"], [L.num(x.loo_r2) for x in pls]),
        row(lab["mixed"], [L.num(x.loo_r2) for x in mxs]),
        row(lab["mgwr"], [L.num(f.loo_r2) for f in fs]),
        r"\addlinespace",
        head("Moran's $I$ of the residuals (" + L.num_int(C.MORAN_K) + " nearest neighbours)"),
        row(lab["ols"], moran([to.loc[(C.BASELINE_ARM, p), "moran"] for p in C.PANELS],
                              [to.loc[(C.BASELINE_ARM, p), "moran_p"] for p in C.PANELS])),
        row(lab["place"], moran([tp.loc[p, "moran_place"] for p in C.PANELS],
                                [tp.loc[p, "moran_place_p"] for p in C.PANELS])),
        row(lab["mixed"], moran([tp.loc[p, "moran_mixed"] for p in C.PANELS],
                                [tp.loc[p, "moran_mixed_p"] for p in C.PANELS])),
        row(lab["mgwr"], moran([tm.loc[("baseline", p), "moran_mgwr"] for p in C.PANELS],
                               [tm.loc[("baseline", p), "moran_mgwr_p"] for p in C.PANELS])),
    ]
    L.raw_tabular(path_models, "lccc", body)


def mgwr_robustness_rows(fits: dict) -> list[str]:
    def pair(a, b):
        return f"{L.num_int(a)} / {L.num_int(b)}"

    body = [r"\addlinespace",
            r"\multicolumn{4}{l}{\textit{Multiscale model: significant local slopes, "
            r"positive / negative}} \\"]
    for marm in C.MGWR_ARMS:
        fs = [fits[(marm, p)] for p in C.PANELS]
        body.append(C.MGWR_ARM_LABELS[marm] + ", corrected level & "
                    + " & ".join(pair(*counts(f)[:2]) for f in fs) + r" \\")
        if marm == "baseline":
            body.append(f"Baseline, uncorrected {L.num(C.SIG_ALPHA * 100, 0)} percent level & "
                        + " & ".join(pair(*counts(f, corrected=False)[:2]) for f in fs)
                        + r" \\")
    body += [r"\addlinespace",
             r"\multicolumn{4}{l}{\textit{Multiscale model: bandwidths, intercept / slope}} \\"]
    for marm in C.MGWR_ARMS:
        fs = [fits[(marm, p)] for p in C.PANELS]
        body.append(C.MGWR_ARM_LABELS[marm] + " & "
                    + " & ".join(pair(f.bw[0], f.bw[1]) for f in fs) + r" \\")
    return body


def local_estimates(panel: pd.DataFrame, fits: dict, place: dict) -> pd.DataFrame:
    """One row per municipality and panel, with the local R2 of the multiscale
    model, of the place model on the same kernel, and their difference: what
    light adds to the local fit beyond place (Figure 3)."""
    coords = coords_of(panel)
    frames = []
    for p in C.PANELS:
        f = fits[("baseline", p)]
        r2_place = S.local_r2(coords, E.standardize(panel[C.y_col(p)]), place[p][0].yhat, f.bw[1])
        frames.append(S.local_frame(f, panel[C.unit_col()], panel[C.name_col()], p, r2_place))
    out = pd.concat(frames, ignore_index=True)
    out[C.DEPT_NAME] = out[C.unit_col()].map(panel.set_index(C.unit_col())[C.DEPT_NAME])
    return out


def pct(k: int, n: int) -> str:
    return L.num(100.0 * k / n)


def mgwr_macros(fits: dict, local: pd.DataFrame) -> dict[str, str]:
    out: dict[str, str] = {"bwMin": L.num_int(C.MGWR_BW_MIN),
                           "nShuffles": L.num_int(C.VARIABILITY_PERMUTATIONS)}
    for marm in C.MGWR_ARMS:
        for p in C.PANELS:
            f = fits[(marm, p)]
            tag = "Mgwr" + C.MGWR_ARM_MACRO[marm] + C.PANEL_MACRO[p]
            pos, neg, ns = counts(f)
            out["bwInterceptBw" + tag] = L.num_int(f.bw[0])
            out["bwSlope" + tag] = L.num_int(f.bw[1])
            out["nPos" + tag] = L.num_int(pos)
            out["nNeg" + tag] = L.num_int(neg)
            if marm != "baseline":
                continue
            upos, uneg, _ = counts(f, corrected=False)
            out["nNs" + tag] = L.num_int(ns)
            out["sharePos" + tag] = pct(pos, f.n)
            out["shareNeg" + tag] = pct(neg, f.n)
            out["shareNs" + tag] = pct(ns, f.n)
            out["nPosUnc" + tag] = L.num_int(upos)
            out["nNegUnc" + tag] = L.num_int(uneg)
            out["aicc" + tag] = L.num(f.aicc)
            out["aiccOls" + tag] = L.num(f.aicc_ols)
            out["rsq" + tag] = L.num(f.r2)
            out["loo" + tag] = L.num(f.loo_r2)
            out["looOls" + C.PANEL_MACRO[p]] = L.num(f.loo_r2_ols)
            out["pVarySlope" + tag] = L.pfmt(f.p_vary[1])
            out["pVaryIntercept" + tag] = L.pfmt(f.p_vary[0])
            gain = local.loc[local["panel"] == p, "local_r2_gain"].to_numpy(float)
            out["gainMin" + tag] = L.num(gain.min())
            out["gainMed" + tag] = L.num(float(np.median(gain)))
            out["gainMax" + tag] = L.num(gain.max())
            dg = dept_medians(local, p, "local_r2_gain")
            out["gainDeptMax" + tag] = L.esc(dg.index[0])
            out["gainDeptMaxVal" + tag] = L.num(dg.iloc[0])
            out["gainDeptMin" + tag] = L.esc(dg.index[-1])
            out["gainDeptMinVal" + tag] = L.num(dg.iloc[-1])
            # Is light worth most where place fits worst? The rank correlation,
            # across municipalities, of the gain with the local R2 of place.
            # The gain subtracts that R2, so part of a negative value is mechanical.
            sub = local[local["panel"] == p]
            out["corrGainPlace" + C.PANEL_MACRO[p]] = L.num(float(stats.spearmanr(
                sub["local_r2_gain"], sub["local_r2_place"]).statistic))
            out["slopeMin" + tag] = L.num(f.b1.min())
            out["slopeMed" + tag] = L.num(float(np.median(f.b1)))
            out["slopeMax" + tag] = L.num(f.b1.max())
            out["critT" + tag] = L.num(f.crit_corrected[1])
            dm = dept_means(local, p)
            out["deptMax" + tag] = L.esc(dm.index[0])
            out["deptMin" + tag] = L.esc(dm.index[-1])
    # "bwInterceptBw..." reads badly; keep one clean name per concept.
    return {k.replace("bwInterceptBw", "bwIntercept"): v for k, v in out.items()}


def dept_means(local: pd.DataFrame, p: str) -> pd.Series:
    sub = local[local["panel"] == p]
    return sub.groupby(C.DEPT_NAME)["b1_original"].mean().sort_values(ascending=False)


def dept_medians(local: pd.DataFrame, p: str, col: str) -> pd.Series:
    sub = local[local["panel"] == p]
    return sub.groupby(C.DEPT_NAME)[col].median().sort_values(ascending=False)


def place_macros(place: dict, tidy_place_frame: pd.DataFrame, tidy_ols_frame: pd.DataFrame,
                 tidy_mgwr_frame: pd.DataFrame) -> dict[str, str]:
    """Macros of the place model and the model with one slope (D-0033)."""
    out: dict[str, str] = {}
    tp = tidy_place_frame.set_index("panel")
    to = tidy_ols_frame.set_index(["arm", "panel"])
    tm = tidy_mgwr_frame.set_index(["arm", "panel"])
    for p, (pl, mx) in place.items():
        tag = C.PANEL_MACRO[p]
        out["bwPlace" + tag] = L.num_int(pl.bw)
        out["rsqPlace" + tag] = L.num(pl.r2)
        out["looPlace" + tag] = L.num(pl.loo_r2)
        out["selfWeightPlace" + tag] = L.num(100.0 * pl.self_weight, 0)
        out["aiccPlace" + tag] = L.num(pl.aicc)
        out["bwMixed" + tag] = L.num_int(mx.bw)
        out["betaMixed" + tag] = L.num(mx.b)
        out["seMixed" + tag] = L.num(mx.se[C.CONLEY_KM])
        out["pMixed" + tag] = L.pfmt(mx.p[C.CONLEY_KM])
        out["ciLoMixed" + tag] = L.num(mx.ci[0])
        out["ciHiMixed" + tag] = L.num(mx.ci[1])
        out["rsqMixed" + tag] = L.num(mx.r2)
        out["looMixed" + tag] = L.num(mx.loo_r2)
        out["diffMixedOls" + tag] = L.num(mx.diff)
        out["seDiffMixedOls" + tag] = L.num(mx.se_diff)
        out["pDiffMixedOls" + tag] = L.pfmt(mx.p_diff)
        out["betaBetween" + tag] = L.num(mx.b_between)
        out["shareWithin" + tag] = L.num(100.0 * mx.share_within, 0)
        out["aiccMixed" + tag] = L.num(mx.aicc)
        out["moranOls" + tag] = L.num(to.loc[(C.BASELINE_ARM, p), "moran"])
        out["moranPlace" + tag] = L.num(tp.loc[p, "moran_place"])
        out["moranMixed" + tag] = L.num(tp.loc[p, "moran_mixed"])
        out["moranMgwr" + tag] = L.num(tm.loc[("baseline", p), "moran_mgwr"])
    return out


def map_classes(values: np.ndarray) -> tuple[list[float], np.ndarray]:
    """Fisher-Jenks classes: the k + 1 class edges and the class of each value.

    The edges are the minimum followed by the k upper bounds mapclassify
    returns, so class c holds the values in (edges[c], edges[c + 1]], the
    first class also holding the minimum itself.
    """
    values = np.asarray(values, dtype=float)
    fj = getattr(mapclassify, C.MAP_SCHEME)(values, k=C.MAP_CLASSES)
    edges = [float(values.min())] + [float(b) for b in fj.bins]
    return edges, np.asarray(fj.yb, dtype=int)


LABEL_DECIMALS = (2, 3)     # two, as everywhere; three only where two fail (D-0034)


def class_labels(values: np.ndarray, cls: np.ndarray, edges: list[float]) -> list[str]:
    """Each class labelled by the smallest and largest value it holds.

    Labelling by the values rather than by the breaks keeps a gap in the data
    visible (D-0033). An empty class, which Fisher-Jenks does not produce on
    real data, keeps its breaks. The labels print two decimals, like every
    number in the paper, unless two decimals cannot tell the classes apart:
    two labels that read the same, or a class whose smallest and largest values
    print as one number. Then they print three (D-0034). On the data of the
    paper that happens only for the change in Figure 3, whose gains in local
    R2 all lie below 0.014.
    """
    ranges = []
    for c in range(len(edges) - 1):
        members = values[cls == c]
        ranges.append((members.min(), members.max()) if members.size
                      else (edges[c], edges[c + 1]))
    for d in LABEL_DECIMALS:
        labels = [f"{L.num(lo, d)} to {L.num(hi, d)}" for lo, hi in ranges]
        collapsed = any(lo < hi and L.num(lo, d) == L.num(hi, d) for lo, hi in ranges)
        if len(set(labels)) == len(labels) and not collapsed:
            break
    return labels


def classed(values: dict[str, list[float]], n: int) -> dict[str, dict]:
    """Fisher-Jenks classes: one set for the two levels, one for the change.

    The levels share breaks computed on their pooled values, so a colour means
    the same value in 2012 and 2024. The change is on a far smaller scale, so
    it gets breaks of its own and its variation shows (config.MAP_CLASSES,
    D-0034). Both use every value, significant or not, so a class keeps its
    meaning when some of its municipalities are white.
    """
    out = {}
    for group in (list(C.LEVEL_PANELS), [p for p in C.PANELS if p not in C.LEVEL_PANELS]):
        pooled = np.concatenate([values[p] for p in group])
        edges, cls = map_classes(pooled)
        labels = class_labels(pooled, cls, edges)
        for i, p in enumerate(group):
            out[p] = dict(breaks=edges, labels=labels, cls=cls[i * n:(i + 1) * n].tolist())
    return out


def map_annotations(panel: pd.DataFrame, values: dict[str, np.ndarray],
                    sig: dict[str, np.ndarray]) -> dict:
    """Everything one 2+1 set of maps needs: values, flags, classes, labels.

    Figure 2 maps the local slope and Figure 3 what light adds to the local
    R2. Both leave white the municipalities whose local slope is not
    significant at the corrected level, so the two figures colour the same
    municipalities (D-0035). In levels every slope is significant, so only
    Panel C has white.
    """
    out = {p: dict(title=C.PANEL_LABELS[p], keys=panel[C.unit_col()].tolist(),
                   value=np.asarray(values[p], dtype=float).tolist(),
                   sig=np.asarray(sig[p], dtype=bool).tolist())
           for p in C.PANELS}
    for p, c in classed({p: out[p]["value"] for p in C.PANELS}, len(panel)).items():
        out[p].update(c)
    return out


def goal_map_annotations(panel: pd.DataFrame, goal_local: pd.DataFrame,
                         order: list[str]) -> dict:
    """The small multiples of the appendix: the local standardized slope of
    every indicator, one figure per panel.

    The classes follow the rule of Figure 5 (D-0034): Panels A and B share one
    set of Fisher-Jenks breaks, pooled over every indicator and both years, and
    the change has its own. Pooling across indicators means a colour means the
    same standardized slope in every small map of one figure. A municipality
    is white when its local slope is not significant at the corrected level.
    """
    n = len(panel)
    keys = panel[C.unit_col()].tolist()

    def values(ind, p):
        sub = goal_local[(goal_local["indicator"] == ind) & (goal_local["panel"] == p)]
        sub = sub.set_index(C.unit_col()).loc[keys]
        return sub["b1_std"].to_numpy(float), sub["significant"].to_numpy(bool)

    out = {"order": order, "keys": keys, "panels": {}}
    for group in (list(C.LEVEL_PANELS), [p for p in C.PANELS if p not in C.LEVEL_PANELS]):
        cells = [(p, ind) for p in group for ind in order]
        vals = {c: values(c[1], c[0]) for c in cells}
        pooled = np.concatenate([vals[c][0] for c in cells])
        edges, cls = map_classes(pooled)
        labels = class_labels(pooled, cls, edges)
        for p in group:
            title = C.PANEL_SHORT[p] if p in C.LEVEL_PANELS else C.PANEL_LABELS[p][3:]
            out["panels"][p] = dict(title=title, breaks=edges, labels=labels,
                                    maps={})
        for i, (p, ind) in enumerate(cells):
            out["panels"][p]["maps"][ind] = dict(
                label=C.indicator_label(ind), pillar=C.INDICATOR_PILLAR[ind],
                cls=cls[i * n:(i + 1) * n].tolist(), sig=vals[(p, ind)][1].tolist())
    return out


def compare_annotations(ols: dict, fits: dict, place: dict) -> dict:
    """Figure 4: the slope and the R2 of the four models (D-0033).

    Panel A sets the slope of light alone and of place and light with one
    slope, each with its 95 percent interval from the headline Conley errors,
    against the range and median of the local slopes. Panel B gives each
    model's R2 on the standardized variables, which the figure stacks: place
    alone, then what light adds with one slope, then what letting the slope
    vary adds. `ols` holds the headline Conley fits.
    """
    slope, fit = [], []
    for p in C.PANELS:
        m, f = ols[(C.BASELINE_ARM, p)], fits[("baseline", p)]
        pl, mx = place[p]
        b = float(m.params[E.SLOPE])
        half = float(stats.t.ppf(0.975, m.df_resid) * m.bse[E.SLOPE])
        lb = [float(f.b1.min()), float(np.median(f.b1)), float(f.b1.max())]
        slope.append(dict(label=C.PANEL_SHORT[p],
                          ols=b, ols_lo=b - half, ols_hi=b + half, ols_txt=L.num(b),
                          mixed=mx.b, mixed_lo=mx.ci[0], mixed_hi=mx.ci[1],
                          mixed_txt=L.num(mx.b),
                          min=lb[0], med=lb[1], max=lb[2], min_txt=L.num(lb[0]),
                          med_txt=L.num(lb[1]), max_txt=L.num(lb[2])))
        r2 = dict(ols=float(m.r2), place=pl.r2, mixed=mx.r2, mgwr=f.r2)
        loo = dict(ols=f.loo_r2_ols, place=pl.loo_r2, mixed=mx.loo_r2, mgwr=f.loo_r2)
        fit.append(dict(label=C.PANEL_SHORT[p], **r2,
                        **{k + "_txt": L.num(v) for k, v in r2.items()},
                        **{k + "_loo": v for k, v in loo.items()},
                        **{k + "_loo_txt": L.num(v) for k, v in loo.items()}))
    return dict(slope=slope, fit=fit, labels=C.MODEL_LABELS)


def summary_text(ols: dict, fits: dict, place: dict, local: pd.DataFrame) -> str:
    """The plain-language summary section 4 asks for, printed and saved."""
    lines = ["Plain-language summary (PROPOSAL.md section 4)", ""]
    lines.append(f"Average relationship, ordinary least squares with Conley errors "
                 f"({C.CONLEY_KM} km):")
    for p in C.PANELS:
        m = ols[(C.BASELINE_ARM, p)]
        lines.append(f"  {C.PANEL_LABELS[p]:<22} slope {m.params[E.SLOPE]:7.2f} "
                     f"(se {m.bse[E.SLOPE]:.2f}, p {L.pfmt(m.pvalues[E.SLOPE])}), "
                     f"R2 {m.r2:.2f}, N {m.nobs}")
    lines += ["", "R2 of the four models (standardized variables):"]
    for p in C.PANELS:
        pl, mx = place[p]
        f = fits[("baseline", p)]
        lines.append(f"  {C.PANEL_LABELS[p]:<22} light alone {f.r2_ols:.2f}, place alone "
                     f"{pl.r2:.2f}, place and light with one slope {mx.r2:.2f} (slope "
                     f"{mx.b:.2f}, se {mx.se[C.CONLEY_KM]:.2f}), varying slope {f.r2:.2f}")
        lines.append(f"  {'':<22} left out of own fit: light alone {f.loo_r2_ols:.2f}, place "
                     f"alone {pl.loo_r2:.2f}, one slope {mx.loo_r2:.2f}, varying slope "
                     f"{f.loo_r2:.2f}")
        lines.append(f"  {'':<22} one slope minus light alone {mx.diff:.2f} (se "
                     f"{mx.se_diff:.2f}, p {L.pfmt(mx.p_diff)}); slope between "
                     f"neighbourhoods {mx.b_between:.2f}; share of light within "
                     f"{mx.share_within:.2f}; slope varies p {L.pfmt(f.p_vary[1])}")
        lines.append(f"  {'':<22} AICc: light alone {f.aicc_ols:.2f}, place alone "
                     f"{pl.aicc:.2f}, one slope {mx.aicc:.2f}, varying slope {f.aicc:.2f}")
    lines += ["", "Local slope from the multiscale model, original units "
              f"(search floor {C.MGWR_BW_MIN} neighbours):"]
    for p in C.PANELS:
        f = fits[("baseline", p)]
        pos, neg, ns = counts(f)
        dm = dept_means(local, p)
        sub = local[local["panel"] == p]
        top = sub.loc[sub["b1_original"].idxmax()]
        bot = sub.loc[sub["b1_original"].idxmin()]
        lines += [
            f"  {C.PANEL_LABELS[p]}",
            f"    bandwidths: intercept {int(f.bw[0])}, slope {int(f.bw[1])} of {f.n}",
            f"    min {f.b1.min():.2f}, median {np.median(f.b1):.2f}, max {f.b1.max():.2f}"
            f"   (OLS slope {ols[(C.BASELINE_ARM, p)].params[E.SLOPE]:.2f})",
            f"    significant positive {pos} ({pct(pos, f.n)}%), significant negative {neg} "
            f"({pct(neg, f.n)}%), not significant {ns} ({pct(ns, f.n)}%)",
            f"    corrected critical |t| for the slope {f.crit_corrected[1]:.2f}; "
            f"uncorrected 5% gives {counts(f, False)[0]} positive, "
            f"{counts(f, False)[1]} negative",
            f"    department means: largest {dm.index[0]} ({dm.iloc[0]:.2f}), "
            f"smallest {dm.index[-1]} ({dm.iloc[-1]:.2f})",
            f"    largest local slope: {top[C.name_col()]} ({top[C.DEPT_NAME]}), "
            f"{top['b1_original']:.2f}; smallest: {bot[C.name_col()]} "
            f"({bot[C.DEPT_NAME]}), {bot['b1_original']:.2f}",
        ]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# Descriptive macros the prose and the captions cite
# --------------------------------------------------------------------------- #
def descriptive_macros(panel: pd.DataFrame) -> dict[str, str]:
    """Counts and ranges, computed from the panel alone.

    Reading nothing but the panel is what lets the replication runner rebuild
    this file from data/clean/ with no adapter; 05_export_clean.py asserts the
    same counts against build_stats.json, so the two routes cannot disagree.
    """
    ids = panel[[C.ids_col(y) for y in C.DEV_YEARS]].to_numpy(float)
    # The mean change of the index in each department, for the Data section.
    dev_by_dept = panel.groupby(C.DEPT_NAME)[C.y_col("change")].mean()
    # The mean level of the index in each department in the initial year.
    lev_by_dept = panel.groupby(C.DEPT_NAME)[C.y_col("initial")].mean()

    def zeros(year: int) -> str:
        return L.num_int(int((panel[C.ntl_year_col(year)] == 0).sum()))

    return {
        "nMuni": L.num_int(len(panel)),
        "nDept": L.num_int(panel[C.DEPT_ID].nunique()),
        "logOffset": f"{C.LOG_OFFSET_C:g}",
        "logOffsetAlt": f"{C.ARMS['offset']['c']:g}",
        "zerosInitial": zeros(C.INITIAL_YEAR),
        "zerosFinal": zeros(C.FINAL_YEAR),
        "zerosBase": zeros(C.ALT_BASE_YEAR),
        "idsMin": L.num(float(ids.min())),
        "idsMax": L.num(float(ids.max())),
        "idsMeanInitial": L.num(panel[C.y_col("initial")].mean()),
        "idsMeanFinal": L.num(panel[C.y_col("final")].mean()),
        "idsMeanChange": L.num(panel[C.y_col("change")].mean()),
        "idsMinChange": L.num(panel[C.y_col("change")].min()),
        "idsMaxChange": L.num(panel[C.y_col("change")].max()),
        "nDevDecline": L.num_int(int((panel[C.y_col("change")] < 0).sum())),
        "corrDevChangeInitial": L.num(float(np.corrcoef(panel[C.y_col("change")],
                                                        panel[C.y_col("initial")])[0, 1])),
        "deptMaxDevChange": dev_by_dept.idxmax(),
        "deptMinDevChange": dev_by_dept.idxmin(),
        "deptMaxDevInitial": L.esc(lev_by_dept.idxmax()),
        "deptMinDevInitial": L.esc(lev_by_dept.idxmin()),
        # The drawing constants of the light rasters (config.py, D-0038).
        "ntlFloor": f"{C.NTL_STRETCH['floor']:g}",
        "ntlTop": f"{C.NTL_STRETCH['top']:g}",
        "rasterRes": L.num_int(C.RASTER_RES_M),
        "rasterBlock": L.num_int(C.RASTER_BLOCK),
    }


def raster_macros(rasters) -> dict[str, str]:
    """Counts of the light rasters inside Bolivia, on the grid of the figure
    (D-0038): pixels lit in each year, and how their log change is spread
    over the classes of NTL4Bolivia."""
    floor = C.NTL_STRETCH["floor"]
    v0, v1 = rasters["inside_initial"], rasters["inside_final"]
    lit0, lit1 = v0 >= floor, v1 >= floor
    lp = rasters["inside_log_change"]
    lp = lp[np.isfinite(lp)]
    lo, hi = C.NTL_CHANGE_BREAKS[0], C.NTL_CHANGE_BREAKS[-1]
    near = C.NTL_CHANGE_BREAKS[2:4]
    return {
        "pxLitInitial": L.num_int(int(lit0.sum())),
        "pxLitFinal": L.num_int(int(lit1.sum())),
        "pctNewOfLitFinal": L.num(100 * float((~lit0 & lit1).sum()) / float(lit1.sum())),
        "radianceRatio": L.num(float(np.nansum(v1) / np.nansum(v0))),
        "ntlEps": L.num(float(rasters["eps"])),
        "pctChangeTop": L.num(100 * float((lp >= hi).mean())),
        "pctChangeFlat": L.num(100 * float(((lp >= near[0]) & (lp < near[1])).mean())),
        "pctChangeLoss": L.num(100 * float((lp < near[0]).mean())),
        "pctChangeTopBreak": f"{100 * np.expm1(hi):.0f}",
    }


# --------------------------------------------------------------------------- #
def main() -> None:
    C.ensure_dirs()
    panel = pd.read_parquet(C.DERIVED / C.PANEL)

    hc1 = fit_ols(panel)
    conley = fit_ols_conley(panel)
    ols = headline(conley)
    tidy_o = tidy_ols(hc1, conley, panel)
    tidy_o.to_parquet(C.DERIVED / C.OLS_FITS, index=False)
    table1_csv(ols, C.TABLES / "table1_ols.csv")

    mg = fit_all_mgwr(panel)
    tidy = tidy_mgwr(mg, panel)
    tidy.to_parquet(C.DERIVED / C.MGWR_FITS, index=False)
    table2_csv(tidy, C.TABLES / "table2_mgwr.csv")

    place = fit_place_models(panel)
    tidy_p = tidy_place(place, panel)
    tidy_p.to_parquet(C.DERIVED / C.PLACE_FITS, index=False)

    tabb_tex(ols, hc1, conley, mg, place, tidy_o, tidy, tidy_p,
             C.TABLES / "tabb1_estimates.tex", C.TABLES / "tabb2_models.tex",
             C.TABLES / "tabb3_local.tex")
    local = local_estimates(panel, mg, place)
    local.to_parquet(C.DERIVED / C.MGWR_LOCAL, index=False)
    local.drop(columns=[C.DEPT_NAME, "significant_uncorrected"]).to_csv(
        C.TABLES / "mgwr_local_estimates.csv", index=False, float_format="%.6f")

    L.raw_tabular(C.TABLES / "taba1_robustness.tex", "lccc",
                  robustness_rows(ols) + mgwr_robustness_rows(mg))

    # Section 4.5: the total index and the 15 goals (code/goals.py).
    goal_tidy, goal_local = G.fit_goals(panel)
    G.check_total(goal_tidy, goal_local, ols, mg, place)
    goal_tidy.to_parquet(C.DERIVED / C.GOAL_FITS, index=False)
    goal_local.to_parquet(C.DERIVED / C.GOAL_LOCAL, index=False)
    G.table_csv(goal_tidy, C.TABLES / "tabc1_goals.csv")
    G.table_tex(goal_tidy, C.TABLES / "tabc1_goals.tex", panels=("initial", "final"))
    G.table_tex(goal_tidy, C.TABLES / "tabc2_goals_change.tex", panels=("change",))

    macros = {**descriptive_macros(panel), **raster_macros(np.load(C.DERIVED / C.NTL_RASTERS)), **ols_macros(ols, hc1, conley),
              **mgwr_macros(mg, local), **place_macros(place, tidy_p, tidy_o, tidy),
              **G.macros(goal_tidy)}
    L.write_macros(C.TABLES / C.ESTIMATES_TEX, macros)

    slopes = {p: mg[("baseline", p)].b1 for p in C.PANELS}
    gains = {p: local.loc[local["panel"] == p, "local_r2_gain"].to_numpy(float)
             for p in C.PANELS}
    sig = {p: mg[("baseline", p)].sig for p in C.PANELS}
    # The index itself, mapped in the Data section: every municipality is
    # coloured, so every flag is True and the maps carry no white.
    dev = {p: panel[C.y_col(p)].to_numpy(float) for p in C.PANELS}
    every = {p: np.ones(len(panel), dtype=bool) for p in C.PANELS}
    ann = {"sdg": map_annotations(panel, dev, every),
           "ols": ols_annotations(panel, ols),
           "mgwr": map_annotations(panel, slopes, sig),
           "fit": map_annotations(panel, gains, sig),
           "compare": compare_annotations(ols, mg, place),
           "goals": G.annotations(goal_tidy),
           "goal_maps": goal_map_annotations(panel, goal_local, G.row_order(goal_tidy))}
    (C.DERIVED / C.FIG_ANNOTATIONS).write_text(json.dumps(ann, indent=1, sort_keys=True) + "\n")

    text = summary_text(ols, mg, place, local) + "\n".join(G.summary_lines(goal_tidy)) + "\n"
    (C.DERIVED / C.SUMMARY).write_text(text)
    print()
    print(text)
    print(f"03_analyze: {len(macros)} macros -> {C.TABLES / C.ESTIMATES_TEX}")


if __name__ == "__main__":
    main()
