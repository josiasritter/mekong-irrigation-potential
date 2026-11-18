"""Figure: how the local dry-season calendar was built (docs/crop_calendar.md, appendix).

    python -m analysis.mekong_irrigation_potential.figure_calendar

Writes figures/calendar_dry_season.{png,pdf}.
"""

import datetime as dt

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import ListedColormap, LinearSegmentedColormap
from matplotlib.patches import Patch

from .prepare_inputs import REPO_ROOT, load_study, static_dir

# Reference palette (dataviz skill): categorical slots 1-2, blue sequential ramp
BLUE, ORANGE = "#2a78d6", "#eb6834"
RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
SURFACE, NO_RICE, INK, INK_2 = "#fcfcfb", "#e9e8e4", "#0b0b0b", "#52514e"

# Dry-season transplanting dates span the year end: show them as days after 1 October
START = dt.date(2001, 10, 1)


def main():
    study = load_study()
    processed = static_dir(study, 0.1) / "processed"     # the explored local calendar, 0.1 deg
    cal = xr.open_dataset(processed / "cropcalendar_local" / "cropcalendar.nc")   # calendar.dry_season: local
    mask = xr.open_dataset(processed / "rainfed_rice_mask.nc")["mask"] == 1
    basin = gpd.read_file(study["domain"])

    x, y = cal.x.values, cal.y.values
    source = cal["dry_season_source"].where(mask).values
    group = np.where(np.isin(source, [3, 30]), 0, np.where(np.isin(source, [2, 20]), 1, np.nan))
    filled = np.isin(source, [20, 30]).astype(float)
    in_basin = np.isfinite(cal["PaddyRice1_rf_planting"].values)

    doy = cal["PaddyRice2_rf_planting"].where(mask).values
    days_after_start = np.mod(doy - START.timetuple().tm_yday, 365)

    plt.rcParams.update({"font.size": 9, "text.color": INK, "axes.labelcolor": INK_2,
                         "xtick.color": INK_2, "ytick.color": INK_2, "axes.edgecolor": INK_2,
                         "hatch.color": SURFACE, "hatch.linewidth": 1.0})
    fig, axes = plt.subplots(1, 2, figsize=(9, 7.4), sharey=True, facecolor=SURFACE)
    fig.subplots_adjust(left=0.07, right=0.9, top=0.95, bottom=0.25, wspace=0.08)

    for ax in axes:
        ax.set_facecolor(SURFACE)
        ax.pcolormesh(x, y, np.where(in_basin, 1.0, np.nan), cmap=ListedColormap([NO_RICE]),
                      shading="nearest")
        ax.set_aspect("equal")
        # Rice-growing part of the basin; no cell north of 23°N has > 100 ha rainfed rice
        ax.set_xlim(98.5, 109.2)
        ax.set_ylim(8.4, 23.0)
        ax.set_xlabel("Longitude (°E)")
        ax.set_ylabel("")
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)

    # (a) where the dates come from: hue = MARC group, hatch = filled from a neighbour
    ax = axes[0]
    ax.pcolormesh(x, y, group, cmap=ListedColormap([BLUE, ORANGE]), vmin=-0.5, vmax=1.5,
                  shading="nearest")
    ax.contourf(x, y, np.where(np.isfinite(group), filled, np.nan), levels=[0.5, 1.5],
                colors="none", hatches=["////"])
    basin.boundary.plot(ax=ax, color=INK_2, linewidth=0.8)
    ax.set_ylabel("Latitude (°N)")
    ax.set_title("a  Origin of the dry-season dates", loc="left", fontsize=10)
    ax.legend(handles=[
        Patch(facecolor=BLUE, label="MARC group 3 (Nov–Feb), observed"),
        Patch(facecolor=BLUE, hatch="////", edgecolor=SURFACE, label="filled from nearest group-3 cell"),
        Patch(facecolor=ORANGE, label="MARC group 2 (Mar–Jun, kept if by 30 Apr), observed"),
        Patch(facecolor=ORANGE, hatch="////", edgecolor=SURFACE, label="filled from nearest group-2 cell"),
        Patch(facecolor=NO_RICE, label="basin, < 100 ha rainfed rice"),
    ], loc="upper left", bbox_to_anchor=(0.0, -0.09), ncol=1, frameon=False, fontsize=8)

    # (b) the resulting transplanting date
    ax = axes[1]
    cmap = LinearSegmentedColormap.from_list("blue", RAMP)
    mesh = ax.pcolormesh(x, y, days_after_start, cmap=cmap, vmin=0, vmax=212, shading="nearest")
    basin.boundary.plot(ax=ax, color=INK_2, linewidth=0.8)
    ax.set_ylabel("")
    ax.set_title("b  Dry-season transplanting date", loc="left", fontsize=10)
    months = [dt.date(2001, m, 1) if m >= 10 else dt.date(2002, m, 1) for m in (10, 11, 12, 1, 2, 3, 4, 5)]
    bar = fig.colorbar(mesh, cax=fig.add_axes([0.915, 0.4, 0.015, 0.4]))
    bar.set_ticks([(d - START).days for d in months])
    bar.set_ticklabels([d.strftime("1 %b") for d in months])
    bar.outline.set_visible(False)

    out = REPO_ROOT / "figures" / "calendar_dry_season"
    for ext in ("png", "pdf"):
        fig.savefig(f"{out}.{ext}", dpi=200, facecolor=SURFACE)
    print(f"Saved {out}.png and .pdf")


if __name__ == "__main__":
    main()
