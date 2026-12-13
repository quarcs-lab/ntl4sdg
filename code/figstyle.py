"""Shared figure style, and the two settings that make a figure reproducible.

The palette is a validated reference set: the categorical order is CVD-safe in
adjacent pairs, the sequential ramp is one hue running light to dark so that
near-zero recedes, and the chrome inks are deliberately recessive so the data
carries the figure. Do not re-order the categorical slots, because a figure
regenerated after a re-order changes colour without changing meaning.

TWO LINES BELOW ARE LOAD-BEARING, and both exist because of a real failure.

`mpl.use("Agg", force=True)` pins the backend before anything is drawn. An
interactive backend and Agg write BYTE-DIFFERENT PDFs from the same figure, so
without the pin it is whoever ran the stage, rather than the data, that decides
whether a regenerated figure matches the committed one.

`metadata={"CreationDate": None}` strips the timestamp matplotlib otherwise
embeds in every PDF (and `{"Software": None}` the version string in a PNG, so
a patch release of matplotlib does not rewrite every committed image). With the timestamp in place, `git status` is dirty after
every run even when nothing changed, which destroys the merge-checklist item
that says a clean tree proves the committed outputs match the code.
"""
from __future__ import annotations

import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap

# Categorical slots, fixed order (blue, orange, aqua, yellow, magenta, green).
CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]

# Sequential blue ramp, light -> dark.
SEQ_STEPS = ["#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7",
             "#3987e5", "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281",
             "#0d366b"]
SEQ_CMAP = LinearSegmentedColormap.from_list("seq_blue", SEQ_STEPS)

INK = "#0b0b0b"          # primary ink
INK_2 = "#52514e"        # secondary ink
MUTED = "#898781"        # axis and tick labels
GRID = "#e1e0d9"         # hairline gridlines
BASELINE = "#c3c2b7"     # axis lines
NODATA = "#f0efec"       # neutral no-data fill
ACCENT = CATEGORICAL[1]  # fit lines and emphasis

# The figure is drawn at exactly the width the manuscript sets for an exhibit,
# so \includegraphics never rescales it and the type inside a figure matches
# the type inside a table. Keep this equal to \widewidth in manuscript.tex.
WIDE_WIDTH_PT = 430.0
WIDE_WIDTH_IN = WIDE_WIDTH_PT / 72.27


def apply_rcparams() -> None:
    mpl.use("Agg", force=True)
    mpl.rcParams.update({
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "font.size": 8.5,
        "font.family": "sans-serif",
        "text.color": INK,
        "axes.edgecolor": BASELINE,
        "axes.labelcolor": INK,
        "axes.labelsize": 8.5,
        "axes.titlesize": 9,
        "axes.titlecolor": INK,
        "axes.titlelocation": "left",
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.5,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
        "legend.fontsize": 7.5,
        "pdf.fonttype": 42,
        "hatch.linewidth": 0.35,
        "hatch.color": MUTED,
    })


def save_pdf(fig, path) -> None:
    """Byte-stable PDF output: no embedded creation date."""
    fig.savefig(path, metadata={"CreationDate": None}, bbox_inches="tight")


def save_png(fig, path, dpi: int = 300) -> None:
    """Byte-stable PNG output at print resolution: no software stamp."""
    fig.savefig(path, dpi=dpi, metadata={"Software": None}, bbox_inches="tight")


def save_both(fig, stem) -> None:
    """Write `<stem>.pdf` and `<stem>.png` from one figure (PROPOSAL.md s4)."""
    save_pdf(fig, f"{stem}.pdf")
    save_png(fig, f"{stem}.png")


# Classed map scale of every choropleth map (Figures 2, 5 and 6): six steps
# of viridis, evenly spaced from its dark purple to its yellow, at the user's
# request, because the single-hue ramps did not separate the classes clearly
# (D-0041). Viridis is perceptually uniform, ordered in lightness and legible
# to readers with the common colour-vision deficiencies. Its lightest step is
# a saturated yellow, so it is never confused with the white fill of a
# municipality whose local slope is not significant. The hex values are
# fixed here, not sampled at run time, so the figures stay byte-stable.
VIRIDIS_6 = ["#440154", "#414487", "#2a788e", "#22a884", "#7ad151", "#fde725"]
MAP_CLASS_COLORS = VIRIDIS_6

# Figure 6, what light adds to the local R2, uses the same scale (D-0041).
FIT_CLASS_COLORS = VIRIDIS_6

# Figure 4 colours each model the same way in both panels (D-0033): orange is
# light alone (the fit of Figure 1), grey is place alone, green is place and
# light with one slope (green, because Figure 3 maps what light adds), and
# blue is place and light with a varying slope (the slopes of Figure 2).
FIT_ACCENT = "#298857"
PLACE_FILL = BASELINE
NOT_SIGNIFICANT_FILL = "white"
NOT_SIGNIFICANT_EDGE = GRID
BORDER = INK_2

# Figure 2, the Sustainable Development Index, uses the same scale (D-0041).
SDG_CLASS_COLORS = VIRIDIS_6

# National outline on every map, drawn over the department lines.
NATION = INK

# The rasters of nighttime lights (D-0038) are drawn at night, as NTL4Bolivia
# draws them: a near-black sky, a faint land tint inside Bolivia, faint
# department lines, a bright national border and white capital labels.
NIGHT_SKY = "#05070d"
NIGHT_LAND = "#11161f"
NIGHT_DEPT = "#5c6575"
NIGHT_NATION = "#d9dde5"
NIGHT_LABEL = "white"
# The light ramp of NTL4Bolivia (site/scripts/imagery.py, STOPS): orange,
# amber, cream, white, nearly opaque from its first step, so the faintest
# light reads as a clear orange.
NTL_RAMP = LinearSegmentedColormap.from_list("ntl4bolivia", [
    (0.00, "#b24210"), (0.25, "#e47018"), (0.50, "#faa82c"), (0.75, "#ffde8a"),
    (1.00, "#fffff5")])
# The classes of the log change in Panel C (D-0038): the diverging palette of
# NTL4Bolivia (site/src/lib/palette.ts, DIVERGING), teal for a loss of light,
# a dark grey for little change, gold to cream for a gain.
NTL_CHANGE_COLORS = ["#7fe3d6", "#3fa9a0", "#2a7a74", "#454d4f", "#93692c", "#c9953f",
                     "#f1dcae"]


# Section 4.5: the five Ps of the 2030 Agenda mark each goal with a small
# square beside its name. None of these colours is a model colour of Figures
# 4, 7 and 8 (orange, grey, green, blue), so a pillar is never read as a model.
PILLAR_COLORS = {"People": "#e87ba4", "Prosperity": "#eda100", "Planet": "#008300",
                 "Peace": "#7b5bc4", "Partnership": "#2a788e"}
# The scorecard of the appendix: a sequential ramp for R2, gains and shares,
# and a diverging one for the standardized slope, orange below zero and blue
# above, white at zero.
DIVERGING_CMAP = LinearSegmentedColormap.from_list(
    "orange_blue", ["#eb6834", "#f6b89c", "#ffffff", "#9ec5f4", "#2a78d6"])
