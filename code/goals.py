"""Section 4.5: light against the total index and the 15 goal indices (issue #16).

Called by 03_analyze.py; it reads only the panel that stage reads.

For each indicator of config.INDICATORS and each panel, three of the four
models of Section 3 are fitted, by the same functions that fit them for the
total index: light alone (ordinary least squares, Conley errors at
config.CONLEY_KM), place alone, and place and light with a varying slope (the
multiscale model). The model with place and one slope is left out, because the
figures of Section 4.5 do not show it.

Two choices differ from the fits of Figures 1 to 6, and DECISIONS.md records
both. The slopes are compared across indicators in standardized units (a
standard deviation of the index per standard deviation of log light), because
the goals spread very differently on their common 0-100 scale. The Monte
Carlo test of slope variation is not run, because no exhibit of Section 4.5
uses it and it would multiply the run time about fifteenfold.

The total index is refitted with the goals, and `check_total` fails the stage
unless that refit agrees with the fits of Figure 4 to 1e-10. The code that
produces the 45 goal fits is therefore proven on the one indicator whose
answer the paper already reports.

Writes (through 03_analyze.py)
        data/derived/goal_fits.parquet   one row per indicator and panel
        data/derived/goal_local.parquet  one row per indicator, panel and municipality
        tables/tabc1_goals.csv           the same fits, all three panels, for a reader
        tables/tabc1_goals.tex           bare tabular, appendix Table C.1 (2012 and 2024)
        tables/tabc2_goals_change.tex    bare tabular, appendix Table C.2 (the change)
        macros in tables/estimates.tex   the counts the prose of Section 4.5 cites
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy import stats

import config as C
import estimators as E
import latexout as L
import spatial as S

SIG_LEVEL = 0.05            # a slope of light alone counts as significant below this
CHECK_TOL = 1e-10           # the refit of the total must agree with Figure 4 this closely
NEAR_ZERO = 0.05            # a left-out R2 of light alone below this is "almost nothing"


# --------------------------------------------------------------------------- #
# fitting
# --------------------------------------------------------------------------- #
def fit_one(coords: np.ndarray, y: np.ndarray, x: np.ndarray) -> dict:
    """The three models for one indicator and panel, as plain numbers."""
    o = E.ols_conley(y, x, coords, C.CONLEY_KM)
    pl = S.fit_place(coords, y)
    mg = S.fit_mgwr(coords, y, x)
    b, se = float(o.params[E.SLOPE]), float(o.bse[E.SLOPE])
    half = float(stats.t.ppf(0.975, o.df_resid) * se)
    to_std = float(np.std(x) / np.std(y))      # original slope -> standardized slope
    b1s = mg.params_std[:, 1]
    return dict(
        n=int(o.nobs),
        b_ols=b, se_ols_conley=se, p_ols_conley=float(o.pvalues[E.SLOPE]),
        ci_lo_ols=b - half, ci_hi_ols=b + half,
        b_ols_std=b * to_std, ci_lo_ols_std=(b - half) * to_std,
        ci_hi_ols_std=(b + half) * to_std,
        r2_ols=float(o.r2), loo_r2_ols=float(mg.loo_r2_ols),
        bw_place=int(pl.bw), r2_place=float(pl.r2), loo_r2_place=float(pl.loo_r2),
        bw_intercept_mgwr=int(mg.bw[0]), bw_slope_mgwr=int(mg.bw[1]),
        slope_at_ceiling=bool(1 in mg.at_ceiling()), bw_at_floor=bool(mg.at_floor()),
        r2_mgwr=float(mg.r2), loo_r2_mgwr=float(mg.loo_r2), aicc_mgwr=float(mg.aicc),
        b1_std_min=float(b1s.min()), b1_std_median=float(np.median(b1s)),
        b1_std_max=float(b1s.max()),
        n_sig_pos=int((mg.sig & (b1s > 0)).sum()), n_sig_neg=int((mg.sig & (b1s < 0)).sum()),
        gain_loo=float(mg.loo_r2 - pl.loo_r2),
        _local=dict(b1_std=b1s, b1_original=mg.b1, significant=mg.sig),
    )


def fit_goals(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Every indicator and panel, fitted in parallel, as a tidy frame and a local frame.

    Each multiscale fit runs on one core, so the 48 fits run side by side;
    the order of the output does not depend on the order they finish in.
    """
    coords = panel[list(C.COORD_COLS)].to_numpy(float)
    jobs = [(ind, p) for ind in C.INDICATORS for p in C.PANELS]
    results = Parallel(n_jobs=-1)(
        delayed(fit_one)(coords, panel[C.indicator_y_col(ind, p)].to_numpy(float),
                         panel[C.x_col(p)].to_numpy(float))
        for ind, p in jobs)

    rows, local = [], []
    for (ind, p), r in zip(jobs, results):
        loc = r.pop("_local")
        r["share_sig"] = (r["n_sig_pos"] + r["n_sig_neg"]) / r["n"]
        rows.append(dict(indicator=ind, label=C.indicator_label(ind), panel=p, **r))
        local.append(pd.DataFrame({"indicator": ind, "panel": p,
                                   C.unit_col(): panel[C.unit_col()].to_numpy(), **loc}))
    tidy = pd.DataFrame(rows)
    floor = tidy.loc[tidy["bw_at_floor"], ["indicator", "panel"]]
    if len(floor):
        raise SystemExit(
            "03_analyze: a goal bandwidth sits on the search floor "
            f"({C.MGWR_BW_MIN} neighbours): {floor.to_dict('records')}. The search is "
            "constrained, so the bandwidth is not an AICc optimum. Lower "
            "config.MGWR_BW_MIN with a DECISIONS.md entry, or report the constraint.")
    return tidy.drop(columns="bw_at_floor"), pd.concat(local, ignore_index=True)


def check_total(tidy: pd.DataFrame, local: pd.DataFrame, ols: dict, mg: dict,
                place: dict) -> None:
    """Fail unless the refit of the total index equals the fits of Figure 4.

    `ols` holds the headline Conley fits, `mg` the multiscale fits and `place`
    the place models of 03_analyze.py.
    """
    t = tidy[tidy["indicator"] == C.TOTAL].set_index("panel")
    gaps = {}
    for p in C.PANELS:
        m, f, pl = ols[(C.BASELINE_ARM, p)], mg[("baseline", p)], place[p][0]
        pairs = {
            "b_ols": (t.loc[p, "b_ols"], m.params[E.SLOPE]),
            "se_ols_conley": (t.loc[p, "se_ols_conley"], m.bse[E.SLOPE]),
            "loo_r2_ols": (t.loc[p, "loo_r2_ols"], f.loo_r2_ols),
            "loo_r2_place": (t.loc[p, "loo_r2_place"], pl.loo_r2),
            "loo_r2_mgwr": (t.loc[p, "loo_r2_mgwr"], f.loo_r2),
            "bw_place": (t.loc[p, "bw_place"], pl.bw),
            "bw_slope_mgwr": (t.loc[p, "bw_slope_mgwr"], f.bw[1]),
        }
        b1 = local[(local["indicator"] == C.TOTAL) & (local["panel"] == p)]["b1_original"]
        pairs["local slopes"] = (float(np.max(np.abs(b1.to_numpy() - f.b1))), 0.0)
        for k, (a, b) in pairs.items():
            if abs(float(a) - float(b)) > CHECK_TOL:
                gaps[f"{p} {k}"] = (float(a), float(b))
    if gaps:
        raise RuntimeError(
            "03_analyze: the refit of the total index in goals.py disagrees with the "
            f"fits of Figure 4: {gaps}. The goal fits cannot be trusted until it agrees.")
    print(f"03_analyze: goals: the refit of the total index equals Figure 4 "
          f"(to {CHECK_TOL:g}) in all {len(C.PANELS)} panels", flush=True)


# --------------------------------------------------------------------------- #
# outputs
# --------------------------------------------------------------------------- #
def table_tex(tidy: pd.DataFrame, path, panels=C.PANELS) -> None:
    """Appendix Tables C.1 and C.2: one block per panel, one row per indicator.

    Three blocks of 16 rows do not fit on one page, so the levels and the
    change ship as two tables, each with the same columns.

    The slope carries stars from its Conley p-value; the three R2 are left
    out, so they compare across models; the gain is what light adds beyond
    place; the last column is the share of municipalities whose local slope
    is significant at the corrected level.
    """
    t = tidy.set_index(["indicator", "panel"])
    ncol = 7
    body = [
        r" & Slope & \multicolumn{3}{c}{Left-out $R^2$} & Gain & Significant \\",
        r"\cmidrule(lr){3-5}",
        r"Indicator & (std.) & Light & Place & Multiscale & of light & local slopes (\%) \\",
        r"\midrule",
    ]
    for k, p in enumerate(panels):
        if k:
            body.append(r"\addlinespace")
        body.append(rf"\multicolumn{{{ncol}}}{{l}}{{\textit{{{L.esc(C.PANEL_LABELS[p])}}}}} \\")
        for ind in C.INDICATORS:
            r = t.loc[(ind, p)]
            body.append(" & ".join([
                L.esc(C.indicator_label(ind)),
                f"{L.cell(zero(r['b_ols_std']))}{L.stars(r['p_ols_conley'])}",
                L.cell(zero(r["loo_r2_ols"])), L.cell(zero(r["loo_r2_place"])),
                L.cell(zero(r["loo_r2_mgwr"])), L.cell(zero(r["gain_loo"])),
                L.num_int(round(100 * r["share_sig"])),
            ]) + r" \\")
    L.raw_tabular(path, "l" + "c" * (ncol - 1), body, size="footnotesize")


def table_csv(tidy: pd.DataFrame, path) -> None:
    tidy.to_csv(path, index=False, float_format="%.6f")


def zero(value: float) -> float:
    """A value that prints as 0.00 at two decimals loses its sign, so a table
    never shows a negative zero."""
    return 0.0 if round(float(value), 2) == 0 else float(value)


def unsigned_zero(text: str) -> str:
    """A value that rounds to zero prints as 0.00, not as a negative zero."""
    return "0.00" if text == "-0.00" else text


def goal_list(codes) -> str:
    """"SDG 1, SDG 11 and SDG 7", in the order given; "none" for an empty list."""
    names = [f"SDG {int(c)}" for c in codes]
    if not names:
        return "none"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def macros(tidy: pd.DataFrame) -> dict[str, str]:
    """The counts, extremes and lists of goals the prose of Section 4.5 cites, per panel.

    Counts and lists are over the 15 goals; the total index is the yardstick,
    and the subject of Sections 4.1 to 4.4. A list names the goals in the
    order of their value, from the highest down, so the prose can say which
    goals a result holds for without a goal name ever being typed by hand.
    The one list with no value to order by, the goals whose local slopes take
    both signs, follows the goal number.
    """
    g = tidy[tidy["indicator"] != C.TOTAL]
    total = tidy[tidy["indicator"] == C.TOTAL].set_index("panel")
    out = {"nGoals": L.num_int(len(C.SDG_GOALS)), "nearZeroLoo": L.num(NEAR_ZERO)}
    for p in C.PANELS:
        d = g[g["panel"] == p]
        P = C.PANEL_MACRO[p]
        sig = d["p_ols_conley"] < SIG_LEVEL
        best_ols = d.loc[d["loo_r2_ols"].idxmax()]
        best_gain = d.loc[d["gain_loo"].idxmax()]
        out.update({
            f"goalsSigPos{P}": L.num_int((sig & (d["b_ols"] > 0)).sum()),
            f"goalsSigNeg{P}": L.num_int((sig & (d["b_ols"] < 0)).sum()),
            f"goalsLightOverPlace{P}": L.num_int((d["loo_r2_ols"] > d["loo_r2_place"]).sum()),
            f"goalsGain{P}": L.num_int((d["gain_loo"] > 0).sum()),
            f"goalBestOls{P}": f"SDG {int(best_ols['indicator'])}",
            f"looBestOls{P}": unsigned_zero(L.num(best_ols["loo_r2_ols"])),
            f"goalBestGain{P}": f"SDG {int(best_gain['indicator'])}",
            f"gainBest{P}": unsigned_zero(L.num(best_gain["gain_loo"])),
            f"gainMedGoals{P}": unsigned_zero(L.num(float(d["gain_loo"].median()))),
        })
        above = d[d["loo_r2_ols"] > total.loc[p, "loo_r2_ols"]].sort_values(
            "loo_r2_ols", ascending=False, kind="mergesort")
        near = d[d["loo_r2_ols"] < NEAR_ZERO].sort_values(
            "loo_r2_ols", ascending=False, kind="mergesort")
        neg = d[sig & (d["b_ols"] < 0)].sort_values("b_ols_std", kind="mergesort")
        both = (d["n_sig_pos"] > 0) & (d["n_sig_neg"] > 0)
        out.update({
            f"goalsAboveTotal{P}": L.num_int(len(above)),
            f"goalListAboveTotal{P}": goal_list(above["indicator"]),
            f"goalsNearZero{P}": L.num_int(len(near)),
            f"goalListNearZero{P}": goal_list(near["indicator"]),
            f"goalListSigNeg{P}": goal_list(neg["indicator"]),
            f"goalsLocalBothSigns{P}": L.num_int(int(both.sum())),
            f"goalListLocalBothSigns{P}": goal_list(sorted(d.loc[both, "indicator"])),
        })
    return out


def summary_lines(tidy: pd.DataFrame) -> list[str]:
    """Section 4.5 in plain text, for data/derived/summary.txt."""
    out = ["", "Section 4.5: the goal indices (left-out R2; slope standardized, Conley p)"]
    for p in C.PANELS:
        out.append(f"  {C.PANEL_LABELS[p]}")
        out.append(f"    {'indicator':<46} {'slope':>6} {'p':>5}  {'light':>5} {'place':>5} "
                   f"{'mgwr':>5} {'gain':>6} {'%sig':>4}")
        for _, r in tidy[tidy["panel"] == p].iterrows():
            out.append(f"    {r['label'][:46]:<46} {r['b_ols_std']:6.2f} {r['p_ols_conley']:5.2f}  "
                       f"{r['loo_r2_ols']:5.2f} {r['loo_r2_place']:5.2f} {r['loo_r2_mgwr']:5.2f} "
                       f"{r['gain_loo']:6.2f} {100 * r['share_sig']:4.0f}")
    return out


# --------------------------------------------------------------------------- #
# figure annotations (04_figures.py draws these and computes nothing)
# --------------------------------------------------------------------------- #
def row_order(tidy: pd.DataFrame) -> list[str]:
    """The total index first, then the goals from the highest left-out R2 of
    light alone in config.GOAL_ORDER_PANEL down; ties keep the goal order."""
    d = tidy[(tidy["panel"] == C.GOAL_ORDER_PANEL) & (tidy["indicator"] != C.TOTAL)]
    goals = d.sort_values("loo_r2_ols", ascending=False, kind="mergesort")["indicator"]
    return [C.TOTAL, *goals.tolist()]


def annotations(tidy: pd.DataFrame) -> dict:
    """The rows of Figures 7 and 8 and of the scorecard of the appendix.

    One list per panel, in the order of `row_order`, so every exhibit of
    Section 4.5 lists the indicators in one order. A slope of light alone is
    drawn filled when its Conley p-value is below SIG_LEVEL and open otherwise.
    """
    order = row_order(tidy)
    t = tidy.set_index(["indicator", "panel"])
    rows = {}
    for p in C.PANELS:
        rows[p] = []
        for ind in order:
            r = t.loc[(ind, p)]
            rows[p].append(dict(
                indicator=ind, label=C.indicator_label(ind), pillar=C.INDICATOR_PILLAR[ind],
                ols_loo=float(r["loo_r2_ols"]), place_loo=float(r["loo_r2_place"]),
                mgwr_loo=float(r["loo_r2_mgwr"]), gain=float(r["gain_loo"]),
                b_std=float(r["b_ols_std"]), lo_std=float(r["ci_lo_ols_std"]),
                hi_std=float(r["ci_hi_ols_std"]),
                ols_sig=bool(r["p_ols_conley"] < SIG_LEVEL),
                stars=L.stars(float(r["p_ols_conley"])),
                min=float(r["b1_std_min"]), med=float(r["b1_std_median"]),
                max=float(r["b1_std_max"]), share_sig=float(r["share_sig"]),
                txt=dict(b_std=unsigned_zero(L.num(float(r["b_ols_std"]))),
                         ols_loo=unsigned_zero(L.num(float(r["loo_r2_ols"]))),
                         place_loo=unsigned_zero(L.num(float(r["loo_r2_place"]))),
                         mgwr_loo=unsigned_zero(L.num(float(r["loo_r2_mgwr"]))),
                         gain=unsigned_zero(L.num(float(r["gain_loo"]))),
                         share_sig=L.num_int(round(100 * float(r["share_sig"]))))))
    return dict(order=order, rows=rows, panel_titles={p: C.PANEL_SHORT[p] for p in C.PANELS},
                pillars=list(C.PILLARS), model_labels=C.MODEL_LABELS,
                sig_level=SIG_LEVEL)
