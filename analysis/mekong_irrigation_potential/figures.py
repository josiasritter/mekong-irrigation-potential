"""Phase 6 figures and tables for the paper (docs/plan.md §7; notes in docs/figures.md).

    python -m analysis.mekong_irrigation_potential.figures            # everything
    python -m analysis.mekong_irrigation_potential.figures maps       # one item

Items:
1. maps       AgERA5 historical maps: Y(RF_WS), G_ws, Y_ds, G_tot, I_tot, WP_exp.
              figures/map_historical.{png,pdf}
2. change     4-GCM median change (NEX future - NEX historical of the same GCM), one 2 x 4
              figure: rows G_tot and I_tot, columns near/far x SSP2-4.5/SSP5-8.5, stippled
              where fewer than 3 of 4 GCMs agree on the sign. figures/map_change.{png,pdf}
3. bars       Production gain per country, split into G_ws and Y_ds: AgERA5, NEX historical
              and the futures, with the 4-GCM range. figures/bars_production_gain.{png,pdf}
4. promising  "Most promising areas" classes (top quarter of each scenario), historical and
              future, and the top-10 province table. figures/map_promising.{png,pdf},
              tables/table_top10_provinces.csv
5. matrix     Yields (4 x 6 maps) and irrigation / gain per water (4 x 6 maps) for all
              climate inputs and scenarios, A4 size.
              figures/matrix_yield.{png,pdf}, figures/matrix_irrigation.{png,pdf}
6. relative   Relative production increase through irrigation per country and scenario
              (% of rainfed wet-season production, within each climate run), with the
              validation-based sensitivity of the dry-crop term. tables/relative_increase_country.csv

Style follows the High Plains case figures (Drafts/2025_AquaCropGrid/highplains_figs):
matplotlib default font, bold column titles (periods) and row titles (scenarios),
scenario/dataset label in a corner of each map, horizontal stepped colorbars with the
variable name and unit, SSP2-4.5 blue and SSP5-8.5 red, YlGnBu for irrigation and RdBu_r
for irrigation changes. Each other variable has its own colour-blind-safe scale; the same
scale is used only for the same variable, and always for it. Rivers are drawn on top of
every map.
"""

import argparse

import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr

from .postprocess import (CLASSES, PERIODS, SSPS, TABLES, ensemble_dir, indicator_file, out_root,
                          write_csv)
from .prepare_inputs import REPO_ROOT, load_study, logged
from .validate import pretty

FIGURES = REPO_ROOT / "figures"
RIVER = "#1f5aa6"           # mid-dark blue
OUTLINE = "black"
NODATA = "#efefef"          # basin area without simulated rainfed rice
MASKED = "#bdbdbd"          # cells where a ratio is not shown
SSP_COLOR = {"ssp245": "#1f77b4", "ssp585": "#d62728"}     # as in the High Plains figures
AGERA5_COLOR, NEX_COLOR = "#8c8c8c", "#262626"             # historical: AgERA5 grey, NEX black
SSP_LABEL = {"ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5"}
NOTE = "#444444"


def scale(label, cmap, levels, extend, ticks):
    return dict(label=label, cmap=cmap, levels=np.asarray(levels, float), extend=extend, ticks=ticks)


# One scale per variable; the same variable always has the same scale (all figures).
YIELD = dict(cmap="YlGn", levels=np.arange(3, 11.01, 0.5), extend="max", ticks=[3, 5, 7, 9, 11])
IRRIGATION = dict(cmap="YlGnBu", levels=np.arange(0, 700.1, 50), extend="max", ticks=[0, 200, 400, 600])
GAIN_PER_WATER = dict(cmap="YlOrBr", levels=[0, 0.1, 0.2, 0.3, 0.5, 0.75, 1, 1.25, 1.5, 1.6, 1.7, 1.8, 1.9, 2, 2.25, 2.5, 3, 4],
                      extend="both", ticks=[0, 0.5, 1, 1.5, 2, 3])
SCALES = {
    "Y_RF_WS": scale("Rainfed wet-season yield, $Y_{RF,ws}$ (t/ha)", **YIELD),
    "Y_IR_WS": scale("Irrigated wet-season yield, $Y_{IR,ws}$ (t/ha)", **YIELD),
    "Y_ds": scale("Irrigated dry-season yield, $Y_{ds}$ (t/ha)", **YIELD),
    "Y_comb": scale("Irrigated wet + dry season (t/ha per year)", "OrRd", np.arange(10, 20.01, 1), "both",
                    list(range(10, 21, 2))),
    "G_ws": scale("Wet-season gain from irrigation, $G_{ws}$ (t/ha)", "RdPu",
                  [0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.75, 1, 1.5, 2, 3], "both",
                  [0, 0.1, 0.2, 0.4, 0.75, 1.5, 3]),
    "G_tot": scale("Total gain, $G_{tot}$ (t/ha per year)", "BuPu", np.arange(3, 10.01, 0.5), "neither",
                   list(range(3, 11))),
    "I_tot": scale("Net irrigation, $I_{tot}$ (mm per year)", **IRRIGATION),
    "I_ws": scale("Net irrigation (mm per season)", **IRRIGATION),
    "I_ds": scale("Net irrigation (mm per season)", **IRRIGATION),
    "WP_exp": scale("Yield gain per irrigation water, $WP_{exp}$ (kg/m³)", **GAIN_PER_WATER),
    "WP_ws": scale("Gain per irrigation water (kg/m³)", **GAIN_PER_WATER),
    "WP_ds": scale("Gain per irrigation water (kg/m³)", **GAIN_PER_WATER),
}
CHANGE_SCALES = {
    "G_tot": scale("Change in total gain, $\\Delta G_{tot}$ (t/ha per year)", "BrBG",
                   np.arange(-3, 3.01, 0.5), "both", list(range(-3, 4))),
    "I_tot": scale("Change in net irrigation, $\\Delta I_{tot}$ (mm per year)", "RdBu_r",
                   np.arange(-60, 60.1, 10), "both", list(range(-60, 61, 20))),
}
WET_WP_MIN_IRRIGATION = 10     # mm: wet-season gain per water shown only where I_ws >= this

# "Most promising" classes; colours validated colour-blind safe (dataviz reference palette,
# slots 1-3: orange, aqua, blue; all pairs, light mode), "other" in neutral grey
CLASS_COLORS = {1: "#eb6834", 2: "#1baf7a", 3: "#2a78d6", 4: "#d0d0d0"}

STYLE = {"font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
         "savefig.dpi": 300, "pdf.fonttype": 42, "hatch.linewidth": 0.5, "hatch.color": "#333333"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def periods(study):
    """Reporting periods as labels, e.g. {'near': '2031–2060'} (the first simulated year is spin-up)."""
    cfg = study["climate_series"]["nasanex"]
    out = {p: f"{a + 1}–{b}" for p, (a, b) in cfg["periods"].items()}
    a, b = cfg["historical"]
    out["nex_historical"] = f"{a + 1}–{b}"
    a, b = study["climate_series"]["agera5"]["years"]
    out["agera5"] = f"{a + 1}–{b}"
    return out


class Base:
    """Basin outline, rivers, map extent and lat/lon tick labels shared by all maps."""

    def __init__(self, study, mask):
        cfg = study["figures"]
        self.outline = gpd.read_file(REPO_ROOT / study["domain"])
        self.rivers = gpd.read_file(REPO_ROOT / cfg["rivers"])
        cells = mask.where(mask).to_dataframe(name="m").dropna().reset_index()
        pad = cfg["map_pad_deg"]
        self.xlim = (cells["x"].min() - pad, cells["x"].max() + pad)
        self.ylim = (cells["y"].min() - pad, cells["y"].max() + pad)
        self.aspect = 1 / np.cos(np.deg2rad(np.mean(self.ylim)))

    @property
    def shape(self):
        """Height / width of one map panel."""
        return (self.ylim[1] - self.ylim[0]) * self.aspect / (self.xlim[1] - self.xlim[0])

    def draw(self, ax, left=True, bottom=True, ticks=True, lw=1.0):
        self.outline.plot(ax=ax, color=NODATA, lw=0, zorder=0)
        self.outline.boundary.plot(ax=ax, color=OUTLINE, lw=0.6 * lw, zorder=4)
        self.rivers.plot(ax=ax, color=RIVER, lw=0.7 * lw, zorder=5)
        ax.set_xlim(self.xlim)
        ax.set_ylim(self.ylim)
        ax.set_aspect(self.aspect)
        if ticks:
            xt = np.arange(np.ceil(self.xlim[0] / 4) * 4, self.xlim[1], 4)
            yt = np.arange(np.ceil(self.ylim[0] / 4) * 4, self.ylim[1], 4)
            ax.set_xticks(xt, [f"{v:.0f}°E" for v in xt] if bottom else [])
            ax.set_yticks(yt, [f"{v:.0f}°N" for v in yt] if left else [])
            ax.tick_params(labelsize=9)
        else:
            ax.set_xticks([])
            ax.set_yticks([])
        ax.set_xlabel("")
        ax.set_ylabel("")


def stepped(sc):
    """Discrete colormap and norm: one colour per interval, plus the extensions."""
    levels, extend = sc["levels"], sc["extend"]
    n = len(levels) - 1 + (extend in ("both", "min")) + (extend in ("both", "max"))
    cmap = mpl.colormaps[sc["cmap"]].resampled(n)
    return cmap, mpl.colors.BoundaryNorm(levels, n, extend=extend)


def field(ax, da, cmap, norm):
    return ax.pcolormesh(da.x, da.y, da.values, cmap=cmap, norm=norm, shading="nearest",
                         rasterized=True, zorder=1)


def colorbar(fig, mappable, cax, sc, label=None, fontsize=10, ticks=None):
    cb = fig.colorbar(mappable, cax=cax, orientation="horizontal", spacing="uniform")
    ticks = ticks or sc["ticks"]
    cb.set_ticks(ticks)
    cb.set_ticklabels([f"{t:g}".replace("-", "−") for t in ticks])
    cb.set_label(label or sc["label"], fontsize=fontsize)
    cb.ax.tick_params(labelsize=fontsize - 1)
    return cb


def corner(ax, text, loc="upper right", fontsize=10):
    x, ha = (0.97, "right") if "right" in loc else (0.03, "left")
    y, va = (0.97, "top") if "upper" in loc else (0.03, "bottom")
    ax.text(x, y, text, transform=ax.transAxes, ha=ha, va=va, fontsize=fontsize, zorder=6,
            bbox=dict(facecolor="white", edgecolor="none", alpha=0.75, pad=1.5))


def inches(fig, W, H):
    """Axes placed in inches from the lower-left corner of a W x H figure."""
    return lambda x, y, w, h: fig.add_axes([x / W, y / H, w / W, h / H])


def save(fig, name):
    FIGURES.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIGURES / f"{name}.{ext}", bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {FIGURES / name}.png / .pdf")


def area_mean(da, area):
    ok = np.isfinite(da) & np.isfinite(area)
    return float((da.where(ok) * area).sum() / area.where(ok).sum())


# ---------------------------------------------------------------------------
# 1. Historical maps
# ---------------------------------------------------------------------------

def figure_maps(study):
    agera = xr.open_dataset(indicator_file(study, "agera5", study["grids"]["agera5"]))
    base = Base(study, np.isfinite(agera["area_ha"]))
    variables = ["Y_RF_WS", "G_ws", "Y_ds", "G_tot", "I_tot", "WP_exp"]
    titles = {"Y_RF_WS": "Rainfed yield", "G_ws": "Wet-season gain", "Y_ds": "Dry-season yield",
              "G_tot": "Total gain", "I_tot": "Net irrigation", "WP_exp": "Gain per irrigation water"}
    w, gap, left, top = 2.55, 0.2, 0.65, 0.4
    h = w * base.shape
    row = h + 1.75
    W, H = left + 3 * w + 2 * gap + 0.15, top + 2 * row
    fig = plt.figure(figsize=(W, H))
    add = inches(fig, W, H)
    for i, v in enumerate(variables):
        r, c = divmod(i, 3)
        x0 = left + c * (w + gap)
        y_map = H - top - r * row - h
        ax = add(x0, y_map, w, h)
        sc = SCALES[v]
        cmap, norm = stepped(sc)
        m = field(ax, agera[v].where(np.isfinite(agera["area_ha"])), cmap, norm)
        base.draw(ax, left=c == 0, bottom=True)
        ax.set_title(titles[v])
        if i == 0:
            corner(ax, f"AgERA5\n{periods(study)['agera5']}")
        colorbar(fig, m, add(x0 + 0.1 * w, y_map - 0.62, 0.8 * w, 0.12), sc,
                 sc["label"].replace(", $", ",\n$"))
    save(fig, "map_historical")


# ---------------------------------------------------------------------------
# 2. Future change maps
# ---------------------------------------------------------------------------

def figure_change(study):
    """2 x 4 matrix: rows Delta G_tot and Delta I_tot, columns period x SSP (as in the matrix figures)."""
    edir = ensemble_dir(study)
    median = xr.open_dataset(edir / "delta_median.nc")
    agree = xr.open_dataset(edir / "delta_agreement.nc")
    base = Base(study, np.isfinite(median["G_tot"].isel(ssp=0, period=0)))
    labels = periods(study)
    min_agree = study["figures"]["min_agreement"]
    row_titles = {"G_tot": "Total gain", "I_tot": "Net irrigation"}
    cb_labels = {"G_tot": "$\\Delta G_{tot}$ (t/ha per year)", "I_tot": "$\\Delta I_{tot}$ (mm per year)"}
    cb_ticks = {"G_tot": [-3, -2, -1, 0, 1, 2, 3], "I_tot": [-60, -40, -20, 0, 20, 40, 60]}
    w, gap, group_gap, left, top = 1.45, 0.06, 0.2, 0.95, 0.62
    h = w * base.shape
    cb_block = (0.8, 0.95)                # colorbar + its label under each row (+ x tick labels, bottom row)
    note = (f"Change = NEX-GDDP-CMIP6 future − NEX historical ({labels['nex_historical']}) of the same GCM;"
            " median of 4 GCMs.\n"
            "$G_{tot} = Y_{IR,ws} - Y_{RF,ws} + Y_{ds}$; $I_{tot}$ = net irrigation of the irrigated wet- and"
            " dry-season runs.\n"
            f"Dots: fewer than {min_agree} of 4 GCMs agree on the sign of the change.")
    note_h = 0.55
    W = left + 4 * w + 3 * gap + (group_gap - gap) + 0.1
    H = top + 2 * h + sum(cb_block) + note_h
    fig = plt.figure(figsize=(W, H))
    add = inches(fig, W, H)
    cols = [(p, ssp) for p in PERIODS for ssp in SSPS]
    x0 = {c: left + c * (w + gap) + (group_gap - gap) * (c >= 2) for c in range(4)}
    for r, v in enumerate(CHANGE_SCALES):
        y_map = H - top - h - r * (h + cb_block[0])
        cmap, norm = stepped(CHANGE_SCALES[v])
        for c, (p, ssp) in enumerate(cols):
            ax = add(x0[c], y_map, w, h)
            d = median[v].sel(ssp=ssp, period=p)
            m = field(ax, d, cmap, norm)
            weak = (agree[v].sel(ssp=ssp, period=p) < min_agree) & np.isfinite(d)
            if weak.any():
                ax.contourf(weak.x, weak.y, weak.astype(float), levels=[0.5, 1.5],
                            colors="none", hatches=["...."], zorder=2)
            base.draw(ax, left=c == 0, bottom=r == 1, lw=0.8)
            xt = [102, 106]       # the default 4-degree ticks collide between neighbouring panels
            ax.set_xticks(xt, [f"{t}°E" for t in xt] if r == 1 else [])
            ax.tick_params(labelsize=7.5)
        fig.text((left - 0.62) / W, (y_map + h / 2) / H, row_titles[v], rotation=90, ha="center",
                 va="center", fontsize=11, fontweight="bold")
        span = x0[3] + w - x0[0]
        cax = add(x0[0] + 0.25 * span, y_map - cb_block[r] + 0.45, 0.5 * span, 0.1)
        colorbar(fig, m, cax, CHANGE_SCALES[v], cb_labels[v], fontsize=9, ticks=cb_ticks[v])
    for g, p in enumerate(PERIODS):
        c0, c1 = 2 * g, 2 * g + 1
        xc = (x0[c0] + x0[c1] + w) / 2
        fig.text(xc / W, (H - 0.08) / H, labels[p], ha="center", va="top", fontsize=11, fontweight="bold")
        fig.add_artist(mpl.lines.Line2D([(x0[c0] + 0.05) / W, (x0[c1] + w - 0.05) / W],
                                        [(H - 0.33) / H] * 2, color="black", lw=0.8))
        for c in (c0, c1):
            fig.text((x0[c] + w / 2) / W, (H - 0.38) / H, SSP_LABEL[cols[c][1]], ha="center", va="top",
                     fontsize=9.5)
    fig.text(x0[0] / W, 0.02 / H, note, ha="left", va="bottom", fontsize=7.5, color=NOTE, linespacing=1.4)
    save(fig, "map_change")


# ---------------------------------------------------------------------------
# 3. Country bars
# ---------------------------------------------------------------------------

def bar_values(study):
    """Production gain (Mt per year) per region and scenario.
    AgERA5 as simulated; NEX historical and futures: 4-GCM median of the regional values of each
    part, range of the 4 GCMs for the total."""
    m = pd.read_csv(out_root(study) / "regional_indicators_members.csv")
    m = m[m["level"].isin(["basin", "country"]) & m["variable"].isin(["P_G_ws", "P_Y_ds", "P_G_tot"])]
    a = m[m["statistic"] == "agera5"].set_index(["region", "variable"])["value"]
    nh = m[m["statistic"] == "nex_historical_median"].set_index(["region", "variable"])["value"]
    rows = []
    for region in m["region"].unique():
        rows.append(dict(region=region, scenario="agera5", ws=a[(region, "P_G_ws")] / 1e6,
                         ds=a[(region, "P_Y_ds")] / 1e6, lo=np.nan, hi=np.nan))
        members = m[(m["region"] == region) & (m["statistic"] == "nex_historical")
                    & (m["variable"] == "P_G_tot")]["value"] / 1e6
        rows.append(dict(region=region, scenario="nex_historical", ws=nh[(region, "P_G_ws")] / 1e6,
                         ds=nh[(region, "P_Y_ds")] / 1e6, lo=members.min(), hi=members.max()))
        for ssp in SSPS:
            for p in PERIODS:
                sel = m[(m["region"] == region) & (m["ssp"] == ssp) & (m["period"] == p)]
                med = sel[sel["statistic"] == "future_absolute"].set_index("variable")["value"]
                members = sel[(sel["statistic"] == "nex_future") & (sel["variable"] == "P_G_tot")]["value"] / 1e6
                rows.append(dict(region=region, scenario=f"{ssp}_{p}", ws=med["P_G_ws"] / 1e6,
                                 ds=med["P_Y_ds"] / 1e6, lo=members.min(), hi=members.max()))
    out = pd.DataFrame(rows)
    out["total"] = out["ws"] + out["ds"]
    return out


def figure_bars(study):
    data = bar_values(study)
    write_csv(data.round(4), TABLES / "bars_production_gain.csv")
    regions = study["figures"]["bar_regions"]
    labels = periods(study)
    # two bars per group (0.9 apart), groups 2.4 apart
    keys = [("agera5", "nex_historical")] + [tuple(f"{s}_{p}" for s in SSPS) for p in PERIODS]
    slots = [(k, g * 2.4 + i * 0.9) for g, pair in enumerate(keys) for i, k in enumerate(pair)]
    group_x = [g * 2.4 + 0.45 for g in range(len(keys))]
    colors = {"agera5": AGERA5_COLOR, "nex_historical": NEX_COLOR,
              **{f"{s}_{p}": SSP_COLOR[s] for s in SSPS for p in PERIODS}}
    fig, axes = plt.subplots(1, len(regions), figsize=(2.2 * len(regions) + 0.6, 3.6),
                             gridspec_kw=dict(wspace=0.38))
    for ax, region in zip(axes, regions):
        d = data[data["region"] == region].set_index("scenario")
        for sc, x in slots:
            r = d.loc[sc]
            ax.bar(x, r["ds"], width=0.82, color=colors[sc], edgecolor="white", lw=0.8, zorder=2)
            ax.bar(x, r["ws"], width=0.82, bottom=r["ds"], color=colors[sc], alpha=0.4, edgecolor="white",
                   lw=0.8, zorder=2)
            if np.isfinite(r["lo"]):
                ax.errorbar(x, r["total"], yerr=[[r["total"] - r["lo"]], [r["hi"] - r["total"]]],
                            fmt="none", ecolor="black", elinewidth=0.9, capsize=2.5, zorder=3)
        ax.set_xticks(group_x, ["Hist.", *(labels[p].replace("–", "–\n") for p in PERIODS)], fontsize=8.5)
        ax.set_title(region)
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", color="#e0e0e0", lw=0.6, zorder=0)
        ax.tick_params(axis="y", labelsize=9)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel("Production gain (Mt per year)")
    handles = [mpl.patches.Patch(color=AGERA5_COLOR, label=f"AgERA5 ({labels['agera5']})"),
               mpl.patches.Patch(color=NEX_COLOR, label=f"NEX historical ({labels['nex_historical']}, 4-GCM median)"),
               mpl.patches.Patch(color=SSP_COLOR["ssp245"], label="SSP2-4.5 (NEX, 4-GCM median)"),
               mpl.patches.Patch(color=SSP_COLOR["ssp585"], label="SSP5-8.5 (NEX, 4-GCM median)"),
               mpl.patches.Patch(color="#808080", label="solid: dry-season crop ($Y_{ds}$)"),
               mpl.patches.Patch(color="#808080", alpha=0.4, label="light: wet-season gain ($G_{ws}$)"),
               mpl.lines.Line2D([], [], color="black", lw=0.9, marker="_", ms=6, label="range of 4 GCMs")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=9,
               bbox_to_anchor=(0.5, -0.2))
    save(fig, "bars_production_gain")


# ---------------------------------------------------------------------------
# 4. Most promising areas
# ---------------------------------------------------------------------------

def figure_promising(study):
    ds = xr.open_dataset(out_root(study) / "promising.nc")
    base = Base(study, np.isfinite(ds["area_ha"]))
    labels = periods(study)
    q = study["postprocess"]["promising_quantile"]
    top = f"top {100 * (1 - q):.0f} %"
    cmap = mpl.colors.ListedColormap([CLASS_COLORS[k] for k in CLASSES])
    norm = mpl.colors.BoundaryNorm(np.arange(0.5, len(CLASSES) + 1), len(CLASSES))
    w, gap, left, top_m, bottom = 2.55, 0.12, 0.65, 0.4, 1.15
    h = w * base.shape
    W, H = left + 3 * w + 2 * gap + 0.15, top_m + 2 * h + 0.35 + bottom
    fig = plt.figure(figsize=(W, H))
    add = inches(fig, W, H)
    panels = {(0, 0): ("historical_nex", f"NEX\n{labels['nex_historical']}"),
              (1, 0): ("historical_agera5", f"AgERA5\n{labels['agera5']}")}
    for j, p in enumerate(PERIODS):
        for i, ssp in enumerate(SSPS):
            panels[(i, j + 1)] = (f"{ssp}_{p}", SSP_LABEL[ssp])
    for (i, j), (scenario, text) in panels.items():
        ax = add(left + j * (w + gap), H - top_m - (i + 1) * h - i * 0.35, w, h)
        field(ax, ds["class"].sel(scenario=scenario), cmap, norm)
        base.draw(ax, left=j == 0, bottom=i == 1)
        corner(ax, text)
        g = float(ds["threshold_G_tot"].sel(scenario=scenario))
        wp = float(ds["threshold_WP_exp"].sel(scenario=scenario))
        corner(ax, f"$G_{{tot}}$ ≥ {g:.2f} t/ha\n$WP_{{exp}}$ ≥ {wp:.2f} kg/m³", loc="lower left", fontsize=8)
        if i == 0:
            ax.set_title(["Historical", *(labels[p] for p in PERIODS)][j])
    names = {1: "High gain and high gain per irrigation water",
             2: "High gain only ($G_{tot}$ in the top quarter)",
             3: "High gain per irrigation water only ($WP_{exp}$ in the top quarter)", 4: "Other"}
    handles = [mpl.patches.Patch(color=CLASS_COLORS[k], label=names[k]) for k in CLASSES]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(left / W, (bottom - 0.25) / H),
               ncol=2, frameon=False, fontsize=9, columnspacing=1.5, handlelength=1.5)
    fig.text(left / W, 0.02 / H,
             f"Top quarter: {top} of the rainfed rice area of the same panel (thresholds in the lower-left corner). "
             "$G_{tot}$: yield gain per year from irrigation;\n$WP_{exp} = G_{tot}$ / net irrigation: yield gain "
             "per irrigation water. NEX historical and futures: 4-GCM median of the NEX-GDDP-CMIP6 runs.",
             ha="left", va="bottom", fontsize=8.5, color=NOTE, linespacing=1.4)
    save(fig, "map_promising")


def table_top10(study):
    """Paper table: top 10 provinces by production gain (AgERA5 historical), with the
    far-future change of the gain relative to NEX historical (4-GCM medians)."""
    top = pd.read_csv(TABLES / "top_provinces.csv")
    top = top[top["ranked_by"] == "P_G_tot"]
    reg = pd.read_csv(TABLES / "regional_indicators.csv")
    prov = reg[(reg["level"] == "province") & (reg["variable"] == "P_G_tot")]
    fut = prov[(prov["period"] == "far") & (prov["statistic"] == "future_absolute")]
    out = pd.DataFrame({
        "Rank": top["rank"],
        "Province": top["region_name"].map(pretty),
        "Country": top["country"],
        "Rainfed rice area (kha)": (top["area_ha"] / 1e3).round(0).astype(int),
        "G_ws (t/ha)": top["G_ws"].round(2),
        "Y_ds (t/ha)": top["Y_ds"].round(2),
        "G_tot (t/ha)": top["G_tot"].round(2),
        "Production gain (Mt)": (top["P_G_tot"] / 1e6).round(2),
        "Share of basin gain (%)": (100 * top["share_of_basin_P_G_tot"]).round(1),
        "I_tot (mm)": top["I_tot"].round(0).astype(int),
        "V_tot (km3)": (top["V_tot"] / 1e9).round(2),
        "WP_exp (kg/m3)": top["WP_exp"].round(2),
        "Area in class 1 (%)": (100 * top["share_area_class1"]).round(1),
    })
    hist = prov[prov["statistic"] == "nex_historical_median"].set_index("region")["value"]
    for ssp in SSPS:
        d = fut[fut["ssp"] == ssp].set_index("region")["value"]
        out[f"Change in production gain, {periods(study)['far']} {SSP_LABEL[ssp]} (%)"] = \
            (100 * (top["region"].map(d) / top["region"].map(hist) - 1)).round(0).astype(int).to_numpy()
    write_csv(out, TABLES / "table_top10_provinces.csv")


def table_relative_increase(study):
    """Paper table: relative increase of production on today's rainfed rice land through
    irrigation, within each climate run (country and basin).

    Per member (GCM): wet-season gain and added dry-season crop as % of the rainfed wet-season
    production of the same run (P_G_ws / P_RF_WS, P_Y_ds / P_RF_WS); then median and range over
    the 4 GCMs. The ratio removes most of the model's multiplicative yield bias and of the CO2 and
    GCM effects that act on both setups alike.

    Sensitivity ("stats"): the dry-crop term scaled by factor_wet / factor_dry, the pooled
    model / observed yield factors of tables/validation_factors.csv, i.e. as if farm-level
    dry-season yields related to wet-season yields as in today's statistics. That ratio comes
    from land that is already irrigated, so it is an upper bracket.
    """
    m = pd.read_csv(out_root(study) / "regional_indicators_members.csv")
    m = m[m["level"].isin(["basin", "country"]) & m["variable"].isin(["P_RF_WS", "P_G_ws", "P_Y_ds"])]
    m[["gcm", "ssp", "period"]] = m[["gcm", "ssp", "period"]].fillna("")
    wide = m.pivot_table(index=["region", "statistic", "gcm", "ssp", "period"], columns="variable",
                         values="value").reset_index()
    wide["wet"] = 100 * wide["P_G_ws"] / wide["P_RF_WS"]
    wide["dry"] = 100 * wide["P_Y_ds"] / wide["P_RF_WS"]
    f = pd.read_csv(TABLES / "validation_factors.csv").pivot(index="country", columns="season",
                                                               values="factor_pooled")
    scale = f["wet"] / f["dry"]
    labels = periods(study)
    cases = [("Historical", "AgERA5", labels["agera5"], "agera5", "", ""),
             ("Historical", "NEX historical", labels["nex_historical"], "nex_historical", "", "")]
    cases += [(labels[p], SSP_LABEL[s], labels[p], "nex_future", s, p) for p in PERIODS for s in SSPS]
    rows = []
    for region in study["figures"]["bar_regions"]:
        k = scale.get(region, np.nan)
        hist = wide[(wide["region"] == region) & (wide["statistic"] == "nex_historical")].set_index("gcm")
        for period, climate, years, stat, ssp, p in cases:
            d = wide[(wide["region"] == region) & (wide["statistic"] == stat) & (wide["ssp"] == ssp)
                     & (wide["period"] == p)].set_index("gcm")
            tot = d["wet"] + d["dry"]
            tot_s = d["wet"] + d["dry"] * k
            row = dict(region=region, period=period, climate=climate, years=years, members=len(d),
                       wet_gain_pct=d["wet"].median(), dry_crop_pct=d["dry"].median(),
                       total_pct=tot.median(), total_pct_min=tot.min(), total_pct_max=tot.max(),
                       dry_scale_stats=k, total_pct_stats=tot_s.median())
            if stat == "nex_future":
                change = tot - (hist["wet"] + hist["dry"]).reindex(tot.index)
                row.update(change_vs_nex_hist_pts=change.median(), change_min=change.min(),
                           change_max=change.max(),
                           change_agreement=int((np.sign(change) == np.sign(change.median())).sum()))
            rows.append(row)
    out = pd.DataFrame(rows)
    write_csv(out.round(2), TABLES / "relative_increase_country.csv")
    return out


# ---------------------------------------------------------------------------
# 5. Matrices: all climate inputs and scenarios
# ---------------------------------------------------------------------------

def scenario_rows(study):
    """[(outer label, inner label, Dataset)]: AgERA5, NEX historical and the futures (both the
    4-GCM median of the NEX runs)."""
    labels = periods(study)
    edir = ensemble_dir(study)
    agera = xr.open_dataset(indicator_file(study, "agera5", study["grids"]["agera5"]))
    fut = xr.open_dataset(edir / "future_absolute.nc")
    rows = [("Historical", "AgERA5", agera),
            ("Historical", "NEX historical", xr.open_dataset(edir / "nex_historical_median.nc"))]
    for p in PERIODS:
        for ssp in SSPS:
            rows.append((labels[p], SSP_LABEL[ssp], fut.sel(ssp=ssp, period=p)))
    return rows, agera["area_ha"]


def matrix_figure(study, name, columns, headers, colorbars, note, ticks=None):
    """4 columns x 6 scenario rows of small maps, sized for an A4 page.

    columns: [(key, function(Dataset) -> (DataArray, basin value), masked DataArray or None)]
    headers: list of header rows; each a list of (text, first column, last column)
    colorbars: [(scale key, first column, last column, label)]
    """
    rows, area = scenario_rows(study)
    base = Base(study, np.isfinite(area))
    ticks = ticks or {}
    w, gap, group_gap = 0.84, 0.05, 0.14
    h = w * base.shape
    left, top = 0.72, 0.22 + 0.24 * len(headers)
    note_h = 0.12 * (note.count("\n") + 1) + 0.08
    cb_h = note_h + 0.75 + 0.14 * max(lab.count("\n") for *_, lab in colorbars)
    H = top + 6 * h + 5 * gap + 2 * (group_gap - gap) + cb_h
    W = left + 4 * w + 3 * gap + 0.08
    fig = plt.figure(figsize=(W, H))
    add = inches(fig, W, H)
    x0 = {c: left + c * (w + gap) for c in range(4)}
    y_top = {}
    y = H - top
    for r in range(6):
        if r in (2, 4):
            y -= group_gap - gap
        y_top[r] = y
        y -= h + gap
    mappables = {}
    for r, (outer, inner, ds) in enumerate(rows):
        for c, (key, func) in enumerate(columns):
            ax = add(x0[c], y_top[r] - h, w, h)
            da, value, masked = func(ds, area)
            if masked is not None and masked.any():
                ax.pcolormesh(masked.x, masked.y, masked.where(masked).values,
                              cmap=mpl.colors.ListedColormap([MASKED]), shading="nearest",
                              rasterized=True, zorder=1)
            cmap, norm = stepped(SCALES[key])
            mappables[key] = field(ax, da.where(np.isfinite(area)), cmap, norm)
            base.draw(ax, ticks=False, lw=0.6)
            corner(ax, f"{value:.3g}", fontsize=7)
        yc = y_top[r] - h / 2
        fig.text((left - 0.12) / W, yc / H, inner, rotation=90, ha="center", va="center", fontsize=8.5)
        if r % 2 == 0:
            y0, y1 = y_top[r + 1] - h, y_top[r]
            fig.add_artist(mpl.lines.Line2D([(left - 0.3) / W] * 2, [(y0 + 0.08) / H, (y1 - 0.08) / H],
                                            color="black", lw=0.8))
            fig.text((left - 0.46) / W, (y0 + y1) / 2 / H, outer, rotation=90, ha="center", va="center",
                     fontsize=9.5, fontweight="bold")
    for level, header in enumerate(headers):
        yh = H - 0.12 - level * 0.27
        for text, c0, c1 in header:
            xc = (x0[c0] + x0[c1] + w) / 2
            bold = level == 0
            fig.text(xc / W, yh / H, text, ha="center", va="top", fontsize=9 if bold else 8.5,
                     fontweight="bold" if bold else "normal")
            if c1 > c0:
                fig.add_artist(mpl.lines.Line2D([(x0[c0] + 0.05) / W, (x0[c1] + w - 0.05) / W],
                                                [(yh - 0.2) / H] * 2, color="black", lw=0.8))
    for key, c0, c1, label in colorbars:
        span = x0[c1] + w - x0[c0]
        cax = add(x0[c0] + 0.06 * span, cb_h - 0.3, 0.88 * span, 0.09)
        colorbar(fig, mappables[key], cax, SCALES[key], label, fontsize=8, ticks=ticks.get(key))
    fig.text(left / W, 0.02 / H, note, ha="left", va="bottom", fontsize=7.5, color=NOTE, linespacing=1.35)
    save(fig, name)


def figure_matrix(study):
    labels = periods(study)
    note_rows = (f"NEX historical ({labels['nex_historical']}) and futures: 4-GCM median of the NEX-GDDP-CMIP6 runs.\n"
                 "Number: basin mean, rainfed-rice-area weighted.")

    def mean(da, area):
        return da, area_mean(da, area), None

    yield_cols = [("Y_RF_WS", lambda d, a: mean(d["Y_RF_WS"], a)),
                  ("Y_IR_WS", lambda d, a: mean(d["Y_IR_WS"], a)),
                  ("Y_ds", lambda d, a: mean(d["Y_ds"], a)),
                  ("Y_comb", lambda d, a: mean(d["Y_IR_WS"] + d["Y_ds"], a))]
    matrix_figure(
        study, "matrix_yield", yield_cols,
        headers=[[("Wet season,\nrainfed", 0, 0), ("Wet season,\nirrigated", 1, 1),
                  ("Dry season,\nirrigated", 2, 2), ("Combined,\nirrigated", 3, 3)]],
        colorbars=[("Y_ds", 0, 2, "Yield per season (t/ha, dry matter)"),
                   ("Y_comb", 3, 3, "Wet + dry (t/ha per year)")],
        note=note_rows, ticks={"Y_comb": [10, 15, 20]})

    def ratio(gain, irr, area, min_irr=0):
        ok = irr >= min_irr
        da = (gain * 100 / irr).where(ok)
        value = float((gain * area).where(ok).sum() * 100 / (irr * area).where(ok).sum())
        masked = (~ok) & np.isfinite(irr) & np.isfinite(area)
        return da, value, masked

    water_cols = [("I_ws", lambda d, a: mean(d["I_ws"], a)),
                  ("WP_ws", lambda d, a: ratio(d["Y_IR_WS"] - d["Y_RF_WS"], d["I_ws"], a, WET_WP_MIN_IRRIGATION)),
                  ("I_ds", lambda d, a: mean(d["I_ds"], a)),
                  ("WP_ds", lambda d, a: ratio(d["Y_ds"], d["I_ds"], a))]
    matrix_figure(
        study, "matrix_irrigation", water_cols,
        headers=[[("Wet season", 0, 1), ("Dry season", 2, 3)],
                 [("Irrigation\n(mm)", 0, 0), ("Gain per\nwater (kg/m³)", 1, 1),
                  ("Irrigation\n(mm)", 2, 2), ("Gain per\nwater (kg/m³)", 3, 3)]],
        colorbars=[("I_ws", 0, 1, "Net irrigation\n(mm per season)"),
                   ("WP_ws", 2, 3, "Yield gain per irrigation\nwater (kg/m³)")],
        ticks={"I_ws": [0, 200, 400, 600], "WP_ws": [0, 0.5, 1, 2, 4]},
        note=note_rows + "\nYield gain per irrigation water: wet $(Y_{IR,ws} - Y_{RF,ws})/I_{ws}$, dry $Y_{ds}/I_{ds}$; basin number = "
                         "basin gain / basin irrigation.\n"
                         f"Grey: $I_{{ws}}$ < {WET_WP_MIN_IRRIGATION} mm, ratio not shown.")


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

ITEMS = {"maps": [figure_maps], "change": [figure_change], "bars": [figure_bars],
         "promising": [figure_promising, table_top10], "matrix": [figure_matrix],
         "relative": [table_relative_increase]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("item", nargs="?", choices=list(ITEMS) + ["all"], default="all")
    args = parser.parse_args(argv)
    study = load_study()
    plt.rcParams.update(STYLE)
    with logged(study, args.item, prefix="figures"):
        for item in (ITEMS if args.item == "all" else [args.item]):
            print(f"== {item}")
            for f in ITEMS[item]:
                f(study)


if __name__ == "__main__":
    main()
