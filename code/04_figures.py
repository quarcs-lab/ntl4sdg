"""Stage 04: draw every figure. This stage computes nothing.

Reads   data/derived/fig_annotations.json   every number drawn
        data/derived/municipalities_map.gpkg polygons, simplified for drawing
        data/derived/departments_map.gpkg    department outlines, simplified
        data/derived/nation_map.gpkg         the national outline, simplified
        data/derived/ntl_rasters.npz         the light rasters, prepared by 01_build.py
Writes  figures/figd1_ntl_raster.{pdf,png}   the lights of 2012 and 2024 and their change
        figures/figd2_sdg_map.{pdf,png}      the development index, mapped
        figures/fig1_ols.{pdf,png}           Figure 1, the average relationship
        figures/fig2_mgwr_slope.{pdf,png}    Figure 2, the local slope
        figures/fig3_mgwr_fit.{pdf,png}      Figure 3, what light adds to the local R-squared
        figures/fig4_compare.{pdf,png}       Figure 4, the four models compared

Every coefficient, band, class break and R-squared arrives from
03_analyze.py through the JSON file, already formatted to two decimals, so a
figure can never disagree with the text or the appendix table. The figures
carry no notes: the caption and the notes belong to the manuscript
(CLAUDE.md section 8).
"""
from __future__ import annotations

import json
import pathlib
import sys
import textwrap

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import patheffects
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import config as C          # noqa: E402
import figstyle as F        # noqa: E402

F.apply_rcparams()


def three_panel_axes(height: float, hspace: float, wspace: float):
    """Panels A and B side by side on top; Panel C centred in the row below.

    The grid has four columns: A takes the left two, B the right two, and C
    the middle two, so all three panels have one width and one height, as the
    maps of Figures 2 and 3 do.
    """
    fig = plt.figure(figsize=(F.WIDE_WIDTH_IN, height))
    gs = fig.add_gridspec(2, 4, hspace=hspace, wspace=wspace)
    return fig, {"initial": fig.add_subplot(gs[0, 0:2]),
                 "final": fig.add_subplot(gs[0, 2:4]),
                 "change": fig.add_subplot(gs[1, 1:3])}


def assert_equal_panels(axes: dict, stem) -> None:
    """Fail if the three panels of a figure are not drawn at one size."""
    sizes = {tuple(round(v, 4) for v in ax.get_position().size) for ax in axes.values()}
    if len(sizes) != 1:
        raise RuntimeError(f"the three panels of {stem.name} differ in size: {sizes}")


# --------------------------------------------------------------------------- #
# Figure 1: ordinary least squares
# --------------------------------------------------------------------------- #
def scatter_panel(ax, a: dict) -> None:
    ax.fill_between(a["grid"], a["lo"], a["hi"], color=F.ACCENT, alpha=0.18,
                    linewidth=0, label="95% confidence band")
    ax.scatter(a["x"], a["y"], s=7, color=F.CATEGORICAL[0], alpha=0.55,
               linewidths=0, label="Municipality")
    ax.plot(a["grid"], a["yhat"], color=F.ACCENT, linewidth=1.4, label="Ordinary least squares fit")
    ax.set_xlim(a["xlim"])
    ax.set_ylim(a["ylim"])
    ax.set_title(a["title"])
    ax.set_xlabel(a["xlabel"])
    ax.set_ylabel(a["ylabel"])
    text = f"Slope = {a['b_txt']},  R$^2$ = {a['r2_txt']}"
    ax.text(0.03, 0.97, text, transform=ax.transAxes, va="top", ha="left",
            fontsize=7, color=F.INK,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white",
                      edgecolor=F.GRID, linewidth=0.5))


def figure_ols(ann: dict, stem) -> None:
    # Height budget: the figure, its caption and the notes stating A1-A5 share
    # one 541 pt text block, which leaves about 340 pt for the figure.
    # Panel C is centred at the width of A and B, so its legend sits in the
    # free space to its right instead of over its points.
    fig, axes = three_panel_axes(height=4.45, hspace=0.62, wspace=0.9)
    for p, ax in axes.items():
        scatter_panel(ax, ann[p])
    axes["change"].axhline(0, color=F.BASELINE, linewidth=0.6, zorder=0)
    axes["change"].axvline(0, color=F.BASELINE, linewidth=0.6, zorder=0)
    handles, labels = axes["change"].get_legend_handles_labels()
    axes["change"].legend(handles, labels, loc="center left", bbox_to_anchor=(1.06, 0.5),
                          fontsize=7)
    fig.canvas.draw()
    assert_equal_panels(axes, stem)
    F.save_both(fig, stem)
    plt.close(fig)


# --------------------------------------------------------------------------- #
# Figures 2 and 3: classed maps
# --------------------------------------------------------------------------- #
def map_panel(ax, a: dict, colors: list[str], muni: gpd.GeoDataFrame,
              dept: gpd.GeoDataFrame, nation: gpd.GeoDataFrame) -> None:
    """One classed map: the class of every flagged municipality, white elsewhere."""
    gdf = muni.set_index(C.unit_col()).loc[a["keys"]].copy()
    gdf["color"] = [colors[c] if s else F.NOT_SIGNIFICANT_FILL
                    for c, s in zip(a["cls"], a["sig"])]
    sig = gdf[a["sig"]]
    ns = gdf[[not s for s in a["sig"]]]
    if len(sig):
        sig.plot(ax=ax, color=sig["color"], edgecolor="white", linewidth=0.15)
    if len(ns):
        ns.plot(ax=ax, color=F.NOT_SIGNIFICANT_FILL, edgecolor=F.NOT_SIGNIFICANT_EDGE,
                linewidth=0.15)
    dept.boundary.plot(ax=ax, color=F.BORDER, linewidth=0.5)
    nation.boundary.plot(ax=ax, color=F.NATION, linewidth=0.8)
    label_capitals(ax, muni)
    ax.set_axis_off()
    ax.set_aspect("equal")
    ax.set_title(a["title"], loc="left")


def label_capitals(ax, muni: gpd.GeoDataFrame, ink: str = F.INK,
                   halo: str = "white") -> None:
    """A dot and a name for each municipality of config.MAP_LABELS, with a
    halo so a name stays legible over any class colour. Every map uses the
    same names, places and sizes; the night maps only swap ink and halo."""
    if not C.MAP_LABELS:
        return
    pts = muni.set_index(C.unit_col()).loc[list(C.MAP_LABELS)].representative_point()
    stroke = [patheffects.withStroke(linewidth=1.6, foreground=halo)]
    for key, pt in pts.items():
        name, (dx, dy), ha = C.MAP_LABELS[key]
        ax.plot([pt.x], [pt.y], marker="o", markersize=2.2, color=ink,
                markeredgecolor=halo, markeredgewidth=0.4, zorder=5)
        ax.annotate(name, (pt.x, pt.y), xytext=(dx, dy), textcoords="offset points",
                    ha=ha, va="center", fontsize=5.5, color=ink, zorder=6,
                    path_effects=stroke)


MAP_HEIGHT_IN = 5.9           # leaves room on the page for the caption and the notes
MAP_ROWS = (1.0, 0.13, 1.0)
LEGEND_TOP = 0.72           # top of both map legends, as a fraction of Panel C


def map_grid():
    """Panels A and B side by side on the top row, Panel C centred below at
    the same size, and two legend slots either side of Panel C. Every map
    figure is laid out here, so all of them have one geometry."""
    fig = plt.figure(figsize=(F.WIDE_WIDTH_IN, MAP_HEIGHT_IN))
    gs = fig.add_gridspec(len(MAP_ROWS), 4, height_ratios=MAP_ROWS, hspace=0.0,
                          wspace=0.06, left=0.0, right=1.0, top=0.96, bottom=0.0)
    axes = {"initial": fig.add_subplot(gs[0, 0:2]),
            "final": fig.add_subplot(gs[0, 2:4]),
            "change": fig.add_subplot(gs[2, 1:3])}
    return fig, gs, axes


def figure_maps(ann: dict, colors: list[str], muni, dept, nation, stem) -> None:
    """Panels A and B side by side on the top row, each with half the width;
    Panel C below, centred, at the same size. The levels share one set of
    classes and the change has its own (D-0034), so the figure has two
    legends: the one for Panels A and B left of Panel C, the one for Panel C
    on its right, with the keys for white and for the borders. Figures 2 and
    3 both come from here, so the two sets of maps are drawn identically."""
    if any(len(ann[p]["labels"]) != len(colors) for p in C.PANELS):
        raise RuntimeError("the number of map classes in config.py and the number "
                           "of class colours in figstyle.py disagree")
    level, change = C.LEVEL_PANELS[0], [p for p in C.PANELS if p not in C.LEVEL_PANELS][0]
    if len({tuple(ann[p]["labels"]) for p in C.LEVEL_PANELS}) != 1:
        raise RuntimeError("Panels A and B must share one set of classes")
    fig, gs, axes = map_grid()
    for p, ax in axes.items():
        map_panel(ax, ann[p], colors, muni, dept, nation)
        ax.set_xlim(muni.total_bounds[[0, 2]])
        ax.set_ylim(muni.total_bounds[[1, 3]])

    def classes(p):
        return [Patch(facecolor=col, edgecolor=F.INK_2, linewidth=0.3, label=lab)
                for col, lab in zip(colors, ann[p]["labels"])]

    keys = []
    if not all(all(ann[p]["sig"]) for p in C.PANELS):
        keys.append(Patch(facecolor=F.NOT_SIGNIFICANT_FILL, edgecolor=F.MUTED,
                          linewidth=0.5, label="Not significant"))
    keys.append(Line2D([], [], color=F.NATION, linewidth=0.8, label="National border"))
    keys.append(Line2D([], [], color=F.BORDER, linewidth=0.5, label="Department border"))
    kw = dict(fontsize=7, title_fontsize=7, alignment="left", handlelength=1.4,
              handleheight=0.9, labelspacing=0.45, frameon=False)
    # Both legends hang from one height, so their titles line up.
    for col, loc, x, title, handles in (
            (0, "upper right", 1.0, "Panels A and B", classes(level)),
            (3, "upper left", 0.0, "Panel C", classes(change) + keys)):
        lax = fig.add_subplot(gs[2, col])
        lax.set_axis_off()
        lax.legend(handles=handles, loc=loc, bbox_to_anchor=(x, LEGEND_TOP), title=title, **kw)

    fig.canvas.draw()
    assert_equal_panels(axes, stem)
    F.save_both(fig, stem)
    plt.close(fig)


# --------------------------------------------------------------------------- #
# The Data section: the lights at night
# --------------------------------------------------------------------------- #
def level_colors(n: int) -> list:
    """n flat colours spaced evenly along the ramp of NTL4Bolivia, from its
    orange end to its white end."""
    return [F.NTL_RAMP(i / (n - 1)) for i in range(n)]


def level_rgba(values: np.ndarray) -> np.ndarray:
    """The radiance in the classes of config.NTL_STRETCH, one flat colour each;
    a pixel below the floor (or NaN, outside Bolivia) is transparent, so the
    land tint shows through."""
    breaks = C.NTL_STRETCH["breaks"]
    cls = np.clip(np.digitize(np.nan_to_num(values), breaks) - 1, 0, len(breaks) - 1)
    rgba = np.array(level_colors(len(breaks)))[cls]
    rgba[~(values >= breaks[0])] = 0.0
    return rgba


def level_labels() -> list[str]:
    b = [f"{v:g}" for v in C.NTL_STRETCH["breaks"]]
    return [f"{lo} to {hi}" for lo, hi in zip(b, b[1:])] + [f"{b[-1]} or more"]


def change_rgba(lp: np.ndarray) -> np.ndarray:
    """The log change in the classes of NTL4Bolivia, one flat colour each;
    a pixel dark in both years (NaN) is transparent."""
    cls = np.digitize(np.nan_to_num(lp), C.NTL_CHANGE_BREAKS)
    rgba = np.array([to_rgba(col) for col in F.NTL_CHANGE_COLORS])[cls]
    rgba[np.isnan(lp)] = 0.0
    return rgba


def night_panel(ax, rgba: np.ndarray, extent, title: str, muni, dept, nation) -> None:
    ax.set_facecolor(F.NIGHT_SKY)
    nation.plot(ax=ax, color=F.NIGHT_LAND, linewidth=0, zorder=1)
    ax.imshow(rgba, extent=extent, origin="upper", interpolation="none", zorder=2)
    dept.boundary.plot(ax=ax, color=F.NIGHT_DEPT, linewidth=0.4, zorder=3)
    nation.boundary.plot(ax=ax, color=F.NIGHT_NATION, linewidth=0.8, zorder=4)
    label_capitals(ax, muni, ink=F.NIGHT_LABEL, halo=F.NIGHT_SKY)
    ax.set_xlim(muni.total_bounds[[0, 2]])
    ax.set_ylim(muni.total_bounds[[1, 3]])
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.grid(False)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_title(title, loc="left")


def figure_ntl(rasters, muni, dept, nation, stem) -> None:
    """The raster images of light in 2012 and 2024 and the log change of each
    pixel, at night, on the grid of the other maps, with the department lines
    and the capital labels of every map. Panel C maps the log change in the
    classes of NTL4Bolivia rather than the difference, because light roughly
    doubled where it already shone and the difference repeats the map of 2024
    (D-0038). Panels A and B draw the radiance in classes, like every other
    map; their key hangs left of Panel C and the key of the change right of it."""
    extent = rasters["extent"]
    images = {
        "initial": level_rgba(rasters["initial"]),
        "final": level_rgba(rasters["final"]),
        "change": change_rgba(rasters["log_change"]),
    }
    fig, gs, axes = map_grid()
    for p, ax in axes.items():
        night_panel(ax, images[p], extent, C.PANEL_LABELS[p], muni, dept, nation)

    # Both keys list their classes from the brightest down, in one style.
    key_style = dict(loc="upper left", bbox_to_anchor=(0.0, LEGEND_TOP), fontsize=7,
                     title_fontsize=7, alignment="left", handlelength=1.4, handleheight=0.9,
                     labelspacing=0.45, frameon=False)
    left = fig.add_subplot(gs[2, 0])
    left.set_axis_off()
    keys = [Patch(facecolor=col, edgecolor=F.INK_2, linewidth=0.3, label=lab)
            for col, lab in zip(level_colors(len(C.NTL_STRETCH["breaks"])), level_labels())][::-1]
    left.legend(handles=keys, title="Panels A and B\nRadiance, nW/cm$^2$/sr", **key_style)

    right = fig.add_subplot(gs[2, 3])
    right.set_axis_off()
    keys = [Patch(facecolor=col, edgecolor=F.INK_2, linewidth=0.3, label=lab)
            for col, lab in zip(F.NTL_CHANGE_COLORS, C.change_class_labels())][::-1]
    right.legend(handles=keys, title="Panel C\nChange in radiance", **key_style)
    fig.canvas.draw()
    assert_equal_panels(axes, stem)
    F.save_both(fig, stem)
    plt.close(fig)


# --------------------------------------------------------------------------- #
# Figure 4: the slope and the fit of the four models
# --------------------------------------------------------------------------- #
OLS_COLOR, PLACE_COLOR = F.ACCENT, F.INK_2
MIXED_COLOR, MGWR_COLOR = F.FIT_ACCENT, F.CATEGORICAL[0]
RANGE_COLOR = F.SEQ_STEPS[3]
MODELS = ("ols", "place", "mixed", "mgwr")     # the row order inside every group
MODEL_COLOR = {"ols": OLS_COLOR, "place": PLACE_COLOR, "mixed": MIXED_COLOR,
               "mgwr": MGWR_COLOR}
MODEL_MARK = {
    "ols": dict(marker="D", markersize=4.5, color=OLS_COLOR, linestyle="none", clip_on=False),
    "place": dict(marker="^", markersize=4.5, color=PLACE_COLOR, linestyle="none",
                  clip_on=False),
    "mixed": dict(marker="s", markersize=4.5, color=MIXED_COLOR, linestyle="none",
                  clip_on=False),
    "mgwr": dict(marker="o", markersize=5, color=MGWR_COLOR, linestyle="none", clip_on=False),
}
VALUE_FONT = 6.5
COMPARE_HEIGHT_IN = 4.2
# Axes boxes in figure fractions: the model names sit left of Panel A, and
# Panel B shares its rows, so a model reads across both panels on one line.
COMPARE_AXES = {"slope": (0.235, 0.11, 0.39, 0.82), "r2": (0.69, 0.11, 0.26, 0.82)}
GROUP_GAP = 0.6              # extra space between groups, in rows
VALUE_PAD = 0.06             # gap between an interval and its printed value, in slope units


def compare_rows(groups: list[str]) -> tuple[dict, list[float], float]:
    """The y of every (group, model) row, top to bottom; the y of each group
    header; and the bottom of the last row."""
    y, rows, heads = 0.0, {}, []
    for g in groups:
        heads.append(y)
        y -= 1
        for m in MODELS:
            rows[(g, m)] = y
            y -= 1
        y -= GROUP_GAP
    return rows, heads, y


def compare_frame(ax, heads: list[float], bottom: float, title: str, xlabel: str) -> None:
    """No y axis; a thin rule between groups; the title and the x label."""
    ax.set_ylim(bottom + 0.4, 0.6)
    ax.set_yticks([])
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    for h in heads[1:]:
        ax.axhline(h + 0.8, color=F.INK_2, linewidth=0.4, alpha=0.4, clip_on=False)
    ax.set_title(title, loc="left")
    ax.set_xlabel(xlabel)


def slope_panel(ax, rows_in: list[dict], labels: dict) -> None:
    """Panel A: each slope with its 95 percent interval, or for the varying
    slope the range of the local slopes with a dot at their median. Place
    alone has no slope on light, and its row says so. The model names label
    the rows, left of the panel, in the colour of each model."""
    groups = [r["label"] for r in rows_in]
    ys, heads, bottom = compare_rows(groups)
    right = max(max(r["ols_hi"], r["mixed_hi"], r["max"]) for r in rows_in) * 1.32
    for r in rows_in:
        g = r["label"]
        for m, lo, hi, mid, txt in (("ols", r["ols_lo"], r["ols_hi"], r["ols"], r["ols_txt"]),
                                    ("mixed", r["mixed_lo"], r["mixed_hi"], r["mixed"],
                                     r["mixed_txt"])):
            y = ys[(g, m)]
            ax.plot([lo, hi], [y, y], color=MODEL_COLOR[m], linewidth=1.0, zorder=2)
            ax.plot([mid], [y], zorder=4, **MODEL_MARK[m])
            ax.text(hi + VALUE_PAD, y, txt, ha="left", va="center", fontsize=VALUE_FONT,
                    color=MODEL_COLOR[m])
        y = ys[(g, "place")]
        ax.text(VALUE_PAD, y, "no light term", ha="left", va="center", fontsize=VALUE_FONT,
                color=PLACE_COLOR, style="italic")
        y = ys[(g, "mgwr")]
        ax.plot([r["min"], r["max"]], [y, y], color=RANGE_COLOR, linewidth=3.5,
                solid_capstyle="butt", zorder=1)
        ax.plot([r["med"]], [y], zorder=4, **MODEL_MARK["mgwr"])
        ax.text(r["max"] + VALUE_PAD, y, f"{r['med_txt']} ({r['min_txt']}\u2013{r['max_txt']})",
                ha="left", va="center", fontsize=VALUE_FONT, color=MGWR_COLOR)
    ax.set_xlim(0, right)
    compare_frame(ax, heads, bottom, "A. Slope on light", "Slope of the development index on light")
    yaxis = ax.get_yaxis_transform()
    for g, h in zip(groups, heads):
        ax.text(-0.02, h, g, transform=yaxis, ha="right", va="center", fontsize=7.5,
                fontweight="bold", color=F.INK)
        for m in MODELS:
            ax.text(-0.02, ys[(g, m)], labels[m], transform=yaxis, ha="right", va="center",
                    fontsize=VALUE_FONT, color=MODEL_COLOR[m])


def r2_panel(ax, rows_in: list[dict]) -> None:
    """Panel B: the R2 of every model with each municipality left out of its
    own fit, as a filled point on a faint line from zero; and the in-sample R2
    as an open point of the same colour, joined to it, with both values
    printed beside them, the in-sample one in parentheses, so the distance between the two shows how much of
    the in-sample fit a model owes to fitting each municipality with its own
    value (D-0040). The left-out value is the one the paper compares."""
    groups = [r["label"] for r in rows_in]
    ys, heads, bottom = compare_rows(groups)
    for r in rows_in:
        for m in MODELS:
            y, v, v_in = ys[(r["label"], m)], max(r[f"{m}_loo"], 0.0), r[m]
            ax.plot([0, v], [y, y], color=MODEL_COLOR[m], linewidth=1.0, alpha=0.35, zorder=1)
            ax.plot([v, v_in], [y, y], color=MODEL_COLOR[m], linewidth=0.8, zorder=2)
            ax.plot([v_in], [y], zorder=3, **{**MODEL_MARK[m], "markerfacecolor": "white"})
            ax.plot([v], [y], zorder=4, **MODEL_MARK[m])
            ax.text(max(v, v_in) + 0.03, y, f'{r[f"{m}_loo_txt"]} ({r[f"{m}_txt"]})',
                    ha="left", va="center", fontsize=VALUE_FONT, color=MODEL_COLOR[m])
    ax.set_xlim(0, 1)
    compare_frame(ax, heads, bottom, "B. R$^2$",
                  "R$^2$: filled, each municipality left\nout of its own fit; open, in sample")


def figure_compare(ann: dict, stem) -> None:
    """Figure 4: the four models on the same rows of both panels, named at
    the left in the colour and marker each keeps throughout, so the figure
    needs no legend."""
    if [r["label"] for r in ann["slope"]] != [r["label"] for r in ann["fit"]]:
        raise RuntimeError("the panels of Figure 4 must list the same groups in one order")
    fig = plt.figure(figsize=(F.WIDE_WIDTH_IN, COMPARE_HEIGHT_IN))
    slope_panel(fig.add_axes(COMPARE_AXES["slope"]), ann["slope"], ann["labels"])
    r2_panel(fig.add_axes(COMPARE_AXES["r2"]), ann["fit"])
    F.save_both(fig, stem)
    plt.close(fig)


# --------------------------------------------------------------------------- #
# Section 4.5: the goal indices (Figures 7 and 8, and appendix Figures C.1 to C.4)
# --------------------------------------------------------------------------- #
GOAL_FIG_HEIGHT_IN = 4.9
GOAL_LABEL_RIGHT = 0.395       # the right edge of the indicator names, figure fraction
GOAL_PANEL_W, GOAL_PANEL_GAP = 0.18, 0.025
GOAL_BOTTOM, GOAL_TOP = 0.15, 0.86
GOAL_TOTAL_GAP = 0.6           # extra space under the total index, in rows
GOAL_FONT = 6.3


def minus(text: str) -> str:
    """A printed number with a true minus sign, as every axis of the paper has."""
    return text.replace("-", "\u2212")


def goal_rows(n: int) -> list[float]:
    """The y of each row, top to bottom: the total index, a gap, the goals."""
    return [0.0] + [-(i + GOAL_TOTAL_GAP) for i in range(1, n)]


def goal_axes(fig) -> dict:
    """Three panels side by side, right of the indicator names, one size each."""
    axes = {}
    for k, p in enumerate(C.PANELS):
        left = GOAL_LABEL_RIGHT + 0.015 + k * (GOAL_PANEL_W + GOAL_PANEL_GAP)
        axes[p] = fig.add_axes((left, GOAL_BOTTOM, GOAL_PANEL_W, GOAL_TOP - GOAL_BOTTOM))
    return axes


def goal_frame(ax, ys: list[float], title: str) -> None:
    ax.set_ylim(ys[-1] - 0.7, 0.7)
    ax.set_yticks([])
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    ax.axhline(-(GOAL_TOTAL_GAP + 1) / 2 - 0.25, color=F.INK_2, linewidth=0.4, alpha=0.4)
    ax.set_title(title, loc="left", fontsize=8, fontweight="bold")
    ax.tick_params(axis="x", labelsize=6.5)


def goal_names(fig, ax, rows: list[dict], ys: list[float]) -> None:
    """The indicator names right-aligned left of the first panel, each goal
    with the square of its pillar; the total index in bold, without one."""
    tr = ax.get_yaxis_transform()
    for r, y in zip(rows, ys):
        ax.text(-0.075, y, r["label"], transform=tr, ha="right", va="center",
                fontsize=GOAL_FONT, color=F.INK,
                fontweight="bold" if r["pillar"] is None else "normal")
        if r["pillar"]:
            ax.plot([-0.035], [y], transform=tr, marker="s", markersize=3.2, clip_on=False,
                    color=F.PILLAR_COLORS[r["pillar"]], linestyle="none")


def pillar_legend(fig, pillars: list[str], y: float) -> None:
    keys = [Line2D([], [], marker="s", markersize=4, linestyle="none",
                   color=F.PILLAR_COLORS[p], label=p) for p in pillars]
    fig.legend(handles=keys, loc="lower left", ncol=len(keys), fontsize=6.3,
               bbox_to_anchor=(0.0, y), handletextpad=0.2, columnspacing=1.0,
               title="Goals grouped by the five Ps of the 2030 Agenda:", title_fontsize=6.3,
               alignment="left")


def figure_goals_fit(ann: dict, stem) -> None:
    """Figure 7: for each indicator, the left-out R2 of light alone, of place
    alone and of place and light with a varying slope, in each panel. The
    blue bar runs from place alone to the multiscale model, so its length is
    what light adds beyond place."""
    fig = plt.figure(figsize=(F.WIDE_WIDTH_IN, GOAL_FIG_HEIGHT_IN))
    axes = goal_axes(fig)
    n = len(ann["order"])
    ys = goal_rows(n)
    for p, ax in axes.items():
        rows = ann["rows"][p]
        for r, y in zip(rows, ys):
            ax.plot([r["place_loo"], r["mgwr_loo"]], [y, y], color=MGWR_COLOR, alpha=0.35,
                    linewidth=2.4, solid_capstyle="butt", zorder=1)
            ax.plot([r["place_loo"]], [y], zorder=3, **{**MODEL_MARK["place"], "markersize": 3.8})
            ax.plot([r["mgwr_loo"]], [y], zorder=4, **{**MODEL_MARK["mgwr"], "markersize": 4.2})
            ax.plot([r["ols_loo"]], [y], zorder=5, **{**MODEL_MARK["ols"], "markersize": 3.8})
        ax.axvline(0, color=F.BASELINE, linewidth=0.6, zorder=0)
        ax.set_xlim(-0.05, 1.0)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
        ax.set_xticklabels(["0", "0.25", "0.50", "0.75", "1"])
        goal_frame(ax, ys, ann["panel_titles"][p])
    goal_names(fig, axes[C.PANELS[0]], ann["rows"][C.PANELS[0]], ys)
    axes[C.PANELS[1]].set_xlabel("R$^2$ with each municipality left out of its own fit",
                                 fontsize=7.5)
    lab = ann["model_labels"]
    keys = [Line2D([], [], **{**MODEL_MARK["ols"], "markersize": 4}, label=lab["ols"]),
            Line2D([], [], **{**MODEL_MARK["place"], "markersize": 4}, label=lab["place"]),
            Line2D([], [], **{**MODEL_MARK["mgwr"], "markersize": 4.4}, label=lab["mgwr"]),
            Line2D([], [], color=MGWR_COLOR, alpha=0.35, linewidth=2.4,
                   label="What light adds beyond place")]
    fig.legend(handles=keys, loc="upper left", ncol=2, fontsize=6.5, frameon=False,
               bbox_to_anchor=(GOAL_LABEL_RIGHT, 1.0), handletextpad=0.4, columnspacing=1.2)
    pillar_legend(fig, ann["pillars"], 0.0)
    F.save_both(fig, stem)
    plt.close(fig)


def figure_goals_slope(ann: dict, stem) -> None:
    """Figure 8: for each indicator, the standardized slope of light alone
    with its 95 percent interval (filled when significant, open when not),
    and below it the range of the local standardized slopes of the varying-
    slope model with a dot at their median. All panels share one axis."""
    fig = plt.figure(figsize=(F.WIDE_WIDTH_IN, GOAL_FIG_HEIGHT_IN))
    axes = goal_axes(fig)
    ys = goal_rows(len(ann["order"]))
    every = [r for p in C.PANELS for r in ann["rows"][p]]
    lo = min(min(r["lo_std"], r["min"]) for r in every)
    hi = max(max(r["hi_std"], r["max"]) for r in every)
    pad = 0.05 * (hi - lo)
    off = 0.18
    for p, ax in axes.items():
        for r, y in zip(ann["rows"][p], ys):
            ax.plot([r["min"], r["max"]], [y + off, y + off], color=RANGE_COLOR, linewidth=2.6,
                    solid_capstyle="butt", zorder=1)
            ax.plot([r["med"]], [y + off], zorder=3, **{**MODEL_MARK["mgwr"], "markersize": 3.4})
            ax.plot([r["lo_std"], r["hi_std"]], [y - off, y - off], color=OLS_COLOR,
                    linewidth=0.9, zorder=2)
            face = OLS_COLOR if r["ols_sig"] else "white"
            ax.plot([r["b_std"]], [y - off], zorder=4,
                    **{**MODEL_MARK["ols"], "markersize": 3.6, "markerfacecolor": face})
        ax.axvline(0, color=F.INK_2, linewidth=0.6, zorder=0)
        ax.set_xlim(lo - pad, hi + pad)
        goal_frame(ax, ys, ann["panel_titles"][p])
    goal_names(fig, axes[C.PANELS[0]], ann["rows"][C.PANELS[0]], ys)
    axes[C.PANELS[1]].set_xlabel("Standardized slope on light (SD of the index per SD of light)",
                                 fontsize=7.5)
    lab = ann["model_labels"]
    keys = [Line2D([], [], **{**MODEL_MARK["ols"], "markersize": 4}, linewidth=0.9,
                   label=f"{lab['ols']}, 95% interval (open: p ≥ {ann['sig_level']:g})"),
            Line2D([], [], color=RANGE_COLOR, linewidth=2.6,
                   marker="o", markersize=3.8, markerfacecolor=MGWR_COLOR,
                   markeredgecolor=MGWR_COLOR,
                   label=f"{lab['mgwr']}: median and range of local slopes")]
    for k in keys:
        k.set_linestyle("-")
    fig.legend(handles=keys, loc="upper left", ncol=1, fontsize=6.5, frameon=False,
               bbox_to_anchor=(GOAL_LABEL_RIGHT, 1.0), handletextpad=0.5)
    pillar_legend(fig, ann["pillars"], 0.0)
    F.save_both(fig, stem)
    plt.close(fig)


SCORE_COLUMNS = (("b_std", "Slope", "diverging", 1.0), ("ols_loo", "light", "seq", 1.0),
                 ("place_loo", "place", "seq", 1.0), ("mgwr_loo", "both", "seq", 1.0),
                 ("gain", "Gain", "seq", 0.5), ("share_sig", "% sig.", "seq", 1.0))
SCORE_R2_SPAN = (1, 4)          # the columns under the one header "Left-out R2"
SCORE_LABEL_RIGHT = 0.33       # the scorecard needs its width for the cells


def figure_goals_scorecard(ann: dict, stem) -> None:
    """Appendix Figure C.1: every number of Figures 7 and 8 in one grid, a
    block per panel. Each cell is shaded by its value on a fixed scale (R2 and
    shares from 0 to 1, the gain from 0 to 0.5, the slope from -1 to 1 on a
    diverging ramp) and prints the value itself. The stars of the slope are
    in Table C.1, beside it; a grid this fine has no room for them."""
    fig = plt.figure(figsize=(F.WIDE_WIDTH_IN, 4.6))
    ncol = len(SCORE_COLUMNS)
    width = (1 - SCORE_LABEL_RIGHT - 0.02 - 2 * 0.012) / 3
    ys = goal_rows(len(ann["order"]))
    first = None
    for k, p in enumerate(C.PANELS):
        ax = fig.add_axes((SCORE_LABEL_RIGHT + 0.02 + k * (width + 0.012), 0.03, width, 0.82))
        first = first or ax
        for r, y in zip(ann["rows"][p], ys):
            for j, (key, _, ramp, top) in enumerate(SCORE_COLUMNS):
                v = r[key]
                if ramp == "diverging":
                    rgba = F.DIVERGING_CMAP((max(-top, min(top, v)) + top) / (2 * top))
                else:
                    rgba = F.SEQ_CMAP(max(0.0, min(1.0, v / top)))
                ax.add_patch(plt.Rectangle((j, y - 0.5), 1, 1, facecolor=rgba,
                                           edgecolor="white", linewidth=0.6))
                light = 0.299 * rgba[0] + 0.587 * rgba[1] + 0.114 * rgba[2]
                ax.text(j + 0.5, y, minus(r["txt"][key]), ha="center", va="center", fontsize=4.5,
                        color="white" if light < 0.5 else F.INK)
        ax.set_xlim(0, ncol)
        ax.set_ylim(ys[-1] - 0.5, 0.5)
        ax.set_axis_off()
        for j, (_, head, _, _) in enumerate(SCORE_COLUMNS):
            ax.text(j + 0.5, 0.6, head, ha="center", va="bottom", fontsize=5.0,
                    color=F.INK_2)
        a0, a1 = SCORE_R2_SPAN
        ax.text((a0 + a1) / 2, 1.15, "Left-out R$^2$", ha="center", va="bottom", fontsize=5.0,
                color=F.INK_2)
        ax.plot([a0 + 0.1, a1 - 0.1], [1.12, 1.12], color=F.INK_2, linewidth=0.4,
                clip_on=False)
        ax.text(0, 2.0, ann["panel_titles"][p], ha="left", va="bottom", fontsize=8,
                fontweight="bold")
    goal_names(fig, first, ann["rows"][C.PANELS[0]], ys)
    F.save_both(fig, stem)
    plt.close(fig)


def figure_goal_maps(ann: dict, panel: str, muni, dept, nation, stem) -> None:
    """Appendix Figures C.2 to C.4: one small map of the local standardized
    slope for each indicator, in the order of Figures 7 and 8, for one panel.
    The classes and the white follow Figure 5."""
    a = ann["panels"][panel]
    colors = F.MAP_CLASS_COLORS
    if len(a["labels"]) != len(colors):
        raise RuntimeError("the goal map classes and the class colours disagree")
    order = ann["order"]
    ncol = 4
    nrow = -(-len(order) // ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(F.WIDE_WIDTH_IN, 7.4))
    gdf = muni.set_index(C.unit_col()).loc[ann["keys"]]
    for ax, ind in zip(axes.flat, order):
        m = a["maps"][ind]
        fill = [colors[c] if s else F.NOT_SIGNIFICANT_FILL for c, s in zip(m["cls"], m["sig"])]
        gdf.plot(ax=ax, color=fill, edgecolor=F.NOT_SIGNIFICANT_EDGE, linewidth=0.08)
        dept.boundary.plot(ax=ax, color=F.BORDER, linewidth=0.25)
        nation.boundary.plot(ax=ax, color=F.NATION, linewidth=0.5)
        ax.set_xlim(muni.total_bounds[[0, 2]])
        ax.set_ylim(muni.total_bounds[[1, 3]])
        # Every map hangs from the top of its cell and every title from one
        # line above it, so the titles of a row line up whatever their length.
        ax.set_aspect("equal")
        ax.set_anchor("N")
        ax.set_axis_off()
        ax.text(0.5, 1.2, textwrap.fill(m["label"], 30), transform=ax.transAxes,
                ha="center", va="top", fontsize=5.8, linespacing=1.1,
                fontweight="bold" if m["pillar"] is None else "normal")
    for ax in list(axes.flat)[len(order):]:
        ax.set_axis_off()
    keys = [Patch(facecolor=c, edgecolor=F.INK_2, linewidth=0.3, label=minus(lab))
            for c, lab in zip(colors, a["labels"])]
    keys.append(Patch(facecolor=F.NOT_SIGNIFICANT_FILL, edgecolor=F.MUTED, linewidth=0.5,
                      label="Not significant"))
    fig.legend(handles=keys, loc="lower center", ncol=4, fontsize=6.3, frameon=False,
               title=f"Local standardized slope on light: {a['title']}", title_fontsize=6.8,
               bbox_to_anchor=(0.5, 0.0))
    fig.subplots_adjust(left=0.0, right=1.0, top=0.94, bottom=0.08, hspace=0.36, wspace=0.03)
    F.save_both(fig, stem)
    plt.close(fig)


def main() -> None:
    C.ensure_dirs()
    ann = json.loads((C.DERIVED / C.FIG_ANNOTATIONS).read_text())
    muni = gpd.read_file(C.DERIVED / C.MUNI_MAP)
    dept = gpd.read_file(C.DERIVED / C.DEPT_MAP)
    nation = gpd.read_file(C.DERIVED / C.NATION_MAP)
    rasters = np.load(C.DERIVED / C.NTL_RASTERS)

    figure_ntl(rasters, muni, dept, nation, C.FIGURES / "figd1_ntl_raster")
    figure_maps(ann["sdg"], F.SDG_CLASS_COLORS, muni, dept, nation, C.FIGURES / "figd2_sdg_map")
    figure_ols(ann["ols"], C.FIGURES / "fig1_ols")
    figure_maps(ann["mgwr"], F.MAP_CLASS_COLORS, muni, dept, nation,
                C.FIGURES / "fig2_mgwr_slope")
    figure_maps(ann["fit"], F.FIT_CLASS_COLORS, muni, dept, nation, C.FIGURES / "fig3_mgwr_fit")
    figure_compare(ann["compare"], C.FIGURES / "fig4_compare")
    figure_goals_fit(ann["goals"], C.FIGURES / "fig5_goals_fit")
    figure_goals_slope(ann["goals"], C.FIGURES / "fig6_goals_slope")
    figure_goals_scorecard(ann["goals"], C.FIGURES / "figc1_goals_scorecard")
    for k, p in enumerate(C.PANELS, start=2):
        figure_goal_maps(ann["goal_maps"], p, muni, dept, nation,
                         C.FIGURES / f"figc{k}_goals_map_{p}")
    print(f"04_figures: figd1_ntl_raster, figd2_sdg_map, fig1_ols, fig2_mgwr_slope, "
          f"fig3_mgwr_fit, fig4_compare, fig5_goals_fit, fig6_goals_slope, "
          f"figc1_goals_scorecard, figc2-4_goals_map (.pdf, .png) -> {C.FIGURES}")


if __name__ == "__main__":
    main()
