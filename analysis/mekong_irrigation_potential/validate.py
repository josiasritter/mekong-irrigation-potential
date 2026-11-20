"""Phase 5 validation (docs/plan.md §6; method in docs/validation.md).

    python -m analysis.mekong_irrigation_potential.validate            # all steps
    python -m analysis.mekong_irrigation_potential.validate crosswalk  # one step

Steps:
1. crosswalk  Observed province names -> GADM 4.1 level-1 regions (GID_1).
              Automatic, accent/space/case-insensitive match on NAME_1 and
              VARNAME_1; inputs/observed/province_overrides.csv for the rest.
              Writes inputs/observed/province_crosswalk.csv.
2. reference  Observed yields as dry matter, through gac.simulate.build_reference:
              <data_root>/observed/reference_<wet|dry>.geojson (fields yield_<harvest year>)
              and the tidy table inputs/observed/observed_yields.csv.
3. compare    RF_WS (AgERA5, 1996-2025) vs observed wet-season yields:
              province and country (basin part) bias, r, RMSE; time series of the
              largest provinces; drought years.
              tables/validation_*.csv, figures/validation_*.{png,pdf}
4. factors    Paper summary: model / observed yield factor per country and season
              (median and range over provinces). tables/validation_factors.csv

Yields are compared as paddy at the statistics' moisture: model dry matter /
(1 - paddy_moisture). Model province values are means weighted by the SPAM 2020
rainfed rice area of the simulated cells (the post-processing weights).
"""

import argparse
import re
import unicodedata

import numpy as np
import pandas as pd
import xarray as xr

from .postprocess import TABLES, cell_regions, out_root, provinces, write_csv
from .prepare_inputs import REPO_ROOT, load_study, logged, write_record

OBSERVED = REPO_ROOT / "inputs" / "observed"
FIGURES = REPO_ROOT / "figures"
TABLE_GLOB = "*_rice_province.csv"
COUNTRY_ALIASES = {"Lao PDR": "Laos", "Lao": "Laos", "Vietnam": "Viet Nam"}   # -> GADM / config names


def key(name):
    """Accent-, case-, space- and punctuation-insensitive name key."""
    if not isinstance(name, str):
        return ""
    s = name.replace("Đ", "D").replace("đ", "d")          # not decomposed by NFKD
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"\b(province|changwat|khaet)\b", "", s, flags=re.I)
    return re.sub(r"[^a-z0-9]", "", s.lower())


# ---------------------------------------------------------------------------
# 1. Province names -> GID_1
# ---------------------------------------------------------------------------

def load_observed():
    """All country tables in inputs/observed/, concatenated."""
    frames = [pd.read_csv(p) for p in sorted(OBSERVED.glob(TABLE_GLOB))]
    if not frames:
        raise SystemExit(f"No {TABLE_GLOB} in {OBSERVED}")
    obs = pd.concat(frames, ignore_index=True)
    obs["country"] = obs["country"].replace(COUNTRY_ALIASES)
    return obs


def build_crosswalk(study):
    obs = load_observed()
    prov = provinces(study)
    lookup = {}
    for r in prov.itertuples():
        names = [r.NAME_1] + [v for v in str(getattr(r, "VARNAME_1", "")).split("|") if v and v != "NA"]
        for n in names:
            lookup.setdefault((r.COUNTRY, key(n)), set()).add(r.GID_1)

    overrides_file = OBSERVED / "province_overrides.csv"
    overrides = (pd.read_csv(overrides_file) if overrides_file.exists()
                 else pd.DataFrame(columns=["country", "province_source", "GID_1", "note"]))
    over = {(r.country, r.province_source): r.GID_1 for r in overrides.itertuples()}

    rows = []
    for (country, name), _ in obs.groupby(["country", "province_source"]):
        if (country, name) in over:
            gid, how = over[(country, name)], "override"
        else:
            hits = lookup.get((country, key(name)), set())
            gid, how = (next(iter(hits)), "name") if len(hits) == 1 else \
                ("", "ambiguous" if hits else "unmatched")
        rows.append(dict(country=country, province_source=name, GID_1=gid, method=how))
    cw = pd.DataFrame(rows)
    names = prov.set_index("GID_1")["NAME_1"]
    cw["NAME_1"] = cw["GID_1"].map(names)
    write_csv(cw, OBSERVED / "province_crosswalk.csv")
    bad = cw[cw["GID_1"].isna() | (cw["GID_1"] == "")]
    if len(bad):
        print(f"  {len(bad)} names not matched (national totals, non-basin or unknown); "
              f"add real provinces to {overrides_file.name}:")
        for r in bad.itertuples():
            print(f"    {r.country}: {r.province_source} ({r.method})")
    return cw


# ---------------------------------------------------------------------------
# 2. Observed yields and the reference GeoJSONs
# ---------------------------------------------------------------------------

def observed_yields(study):
    """Tidy observed yields per GID_1, crop year and season (one source per value).

    Two yields per row, both recomputed from production and area where possible:
    `yield_harvested` = production / harvested area (else the reported yield) and
    `yield_planted` = production / planted area. The model's yield counts every
    planted season including failures, so the comparison uses the planted basis
    where the statistics give planted area (validation.yield_basis).
    Then converted from each source's moisture basis to paddy at the common basis.
    """
    cfg = study["validation"]
    obs = load_observed()
    cw = pd.read_csv(OBSERVED / "province_crosswalk.csv").dropna(subset=["GID_1"])
    obs = obs.merge(cw[["country", "province_source", "GID_1"]], on=["country", "province_source"])
    for c in ["yield_t_ha", "production_t", "harvested_area_ha", "planted_area_ha"]:
        obs[c] = pd.to_numeric(obs[c], errors="coerce")
    obs = obs.dropna(subset=["yield_t_ha", "production_t"], how="all")

    # one source per province-year-season: the source with most rows overall
    rank = obs.groupby("source_id").size().rank(ascending=False, method="first")
    obs["_rank"] = obs["source_id"].map(rank)

    def combine(g):
        # several source provinces in one GADM province: sum production and areas
        P, Ah, Ap = (g[c].sum(min_count=len(g)) for c in ("production_t", "harvested_area_ha", "planted_area_ha"))
        y_h = P / Ah if np.isfinite(P) and np.isfinite(Ah) and Ah > 0 else (
            g["yield_t_ha"].iloc[0] if len(g) == 1 else np.nan)
        y_p = P / Ap if np.isfinite(P) and np.isfinite(Ap) and Ap > 0 else np.nan
        return pd.Series(dict(country=g["country"].iloc[0], production_t=P, harvested_area_ha=Ah,
                              planted_area_ha=Ap, yield_harvested=y_h, yield_planted=y_p,
                              n_source_rows=len(g), _rank=g["_rank"].iloc[0]))
    obs = (obs.groupby(["GID_1", "year", "season", "source_id"])
              .apply(combine, include_groups=False).reset_index())
    obs = obs.sort_values("_rank").drop_duplicates(["GID_1", "year", "season"]).drop(columns="_rank")

    # moisture: each source's basis -> paddy at the common basis
    m = obs["source_id"].map(cfg.get("source_moisture", {})).fillna(cfg["paddy_moisture"])
    obs["source_moisture"] = m
    for b in ("harvested", "planted"):
        obs[f"yield_{b}"] = obs[f"yield_{b}"] * (1 - m) / (1 - cfg["paddy_moisture"])
    if cfg["yield_basis"] == "planted":
        obs["yield_t_ha"] = obs["yield_planted"].fillna(obs["yield_harvested"])
        obs["yield_basis"] = np.where(obs["yield_planted"].notna(), "planted", "harvested")
    else:
        obs["yield_t_ha"], obs["yield_basis"] = obs["yield_harvested"], "harvested"
    obs = obs.dropna(subset=["yield_t_ha"])
    obs["yield_dry_t_ha"] = obs["yield_t_ha"] * (1 - cfg["paddy_moisture"])
    return obs.sort_values(["country", "GID_1", "season", "year"]).reset_index(drop=True)


def build_references(study):
    import geoaquacrop as gac

    obs = observed_yields(study)
    write_csv(obs, OBSERVED / "observed_yields.csv")
    folder = study["data_root"] / "observed"
    folder.mkdir(parents=True, exist_ok=True)
    regions_file = folder / "gadm41_level1.geojson"
    if not regions_file.exists():
        provinces(study).to_file(regions_file, driver="GeoJSON")
    for season, shift in [("wet", 0), ("dry", 1)]:
        sub = obs[obs["season"] == season].copy()
        if sub.empty:
            print(f"  no observed {season}-season yields")
            continue
        # the toolchain matches reference and model by harvest year:
        # wet season = crop year, dry season = crop year + 1
        sub["harvest_year"] = sub["year"] + shift
        table = folder / f"reference_{season}.csv"
        sub[["GID_1", "harvest_year", "yield_dry_t_ha"]].to_csv(table, index=False)
        gac.simulate.build_reference(
            regions=str(regions_file), region_id="GID_1", table=str(table), table_id="GID_1",
            year_col="harvest_year", value_col="yield_dry_t_ha",
            out=str(folder / f"reference_{season}.geojson"), quiet=True)
        print(f"  reference_{season}.geojson: {sub['GID_1'].nunique()} provinces, "
              f"harvest years {sub['harvest_year'].min()}-{sub['harvest_year'].max()}")
    write_record(folder, "reference", {"paddy_moisture": study["validation"]["paddy_moisture"],
                                       "year": "harvest year (wet = crop year, dry = crop year + 1)"},
                 prefix="validate")


# ---------------------------------------------------------------------------
# 3. Model vs observed
# ---------------------------------------------------------------------------

def model_province_yields(study, setup="RF_WS"):
    """AgERA5 paddy yield of one setup per GID_1 and crop year, rainfed-rice-area weighted."""
    ds = xr.open_dataset(out_root(study, study["grids"]["agera5"]) / "seasons" / f"agera5_{setup}.nc")
    cells = cell_regions(study)
    yi = pd.Index(ds.y.values.round(4)).get_indexer(cells["y"].round(4))
    xi = pd.Index(ds.x.values.round(4)).get_indexer(cells["x"].round(4))
    y = ds["yield"].values[:, yi, xi] / (1 - study["validation"]["paddy_moisture"])
    frames = []
    for i, year in enumerate(ds.crop_year.values):
        frames.append(pd.DataFrame(dict(GID_1=cells["GID_1"], COUNTRY=cells["COUNTRY"],
                                        year=int(year), y=y[i], w=cells["area_ha"])))
    df = pd.concat(frames)
    df["yw"] = df["y"] * df["w"]
    g = df.groupby(["COUNTRY", "GID_1", "year"])[["yw", "w"]].sum()
    out = (g["yw"] / g["w"]).rename("model").reset_index()
    out["area_ha"] = g["w"].values
    return out


def detrend(t, v):
    """Residuals from a linear trend (needs >= 3 points)."""
    ok = np.isfinite(v)
    if ok.sum() < 3:
        return np.full_like(v, np.nan, dtype=float)
    a, b = np.polyfit(t[ok], v[ok], 1)
    return v - (a * t + b)


def scores(df):
    """Bias, relative bias, RMSE, r and detrended r of a model/obs series."""
    d = df.dropna(subset=["model", "obs"])
    n = len(d)
    if n == 0:
        return dict(n=0)
    diff = d["model"] - d["obs"]
    out = dict(n=n, years=f"{d['year'].min()}-{d['year'].max()}",
               obs_mean=d["obs"].mean(), model_mean=d["model"].mean(),
               bias=diff.mean(), rel_bias=diff.mean() / d["obs"].mean(),
               rmse=float(np.sqrt((diff ** 2).mean())))
    if n >= 5:
        t = d["year"].to_numpy(float)
        out["r"] = float(np.corrcoef(d["model"], d["obs"])[0, 1])
        out["r_detrended"] = float(np.corrcoef(detrend(t, d["model"].to_numpy(float)),
                                               detrend(t, d["obs"].to_numpy(float)))[0, 1])
        out["obs_trend_t_ha_per_decade"] = float(np.polyfit(t, d["obs"], 1)[0] * 10)
        out["model_trend_t_ha_per_decade"] = float(np.polyfit(t, d["model"], 1)[0] * 10)
    return out


def anomaly(t, v, exclude):
    """Relative anomaly from a linear trend fitted without the years in ``exclude``."""
    ok = np.isfinite(v) & ~np.isin(t, exclude)
    if ok.sum() < 5:
        return np.full_like(v, np.nan, dtype=float)
    a, b = np.polyfit(t[ok], v[ok], 1)
    trend = a * t + b
    return v / trend - 1


def compare(study):
    cfg = study["validation"]
    first, last = study["climate_series"]["agera5"]["years"]
    model = model_province_yields(study)
    obs = pd.read_csv(OBSERVED / "observed_yields.csv")
    obs = obs[(obs["season"] == "wet") & obs["year"].between(first + 1, last)]
    obs = obs.rename(columns={"yield_t_ha": "obs"})[["GID_1", "year", "obs", "harvested_area_ha"]]
    joined = model.merge(obs, on=["GID_1", "year"], how="left")
    names = provinces(study).set_index("GID_1")["NAME_1"]
    joined["NAME_1"] = joined["GID_1"].map(names)

    # --- provinces ---
    rows = []
    for (country, gid), g in joined.groupby(["COUNTRY", "GID_1"]):
        rows.append(dict(country=country, GID_1=gid, province=names.get(gid, gid),
                         rainfed_area_kha=g["area_ha"].iloc[0] / 1e3, **scores(g)))
    prov = pd.DataFrame(rows).sort_values(["country", "rainfed_area_kha"], ascending=[True, False])
    write_csv(prov, TABLES / "validation_province.csv")

    # --- country (basin part) and basin: area-weighted series over observed provinces ---
    area = joined.drop_duplicates("GID_1").set_index("GID_1")["area_ha"]
    rows, series = [], []
    groups = list(joined.groupby("COUNTRY")) + [("Mekong basin", joined)]
    for country, g in groups:
        total = g.drop_duplicates("GID_1")["area_ha"].sum()
        for year, gy in g.groupby("year"):
            o = gy.dropna(subset=["obs"])
            cover = o["area_ha"].sum() / total
            rec = dict(country=country, year=year, coverage=cover,
                       model_all=np.average(gy["model"], weights=gy["area_ha"]))
            if cover >= cfg["min_country_coverage"]:
                rec["model"] = np.average(o["model"], weights=o["area_ha"])
                rec["obs"] = np.average(o["obs"], weights=o["area_ha"])
            series.append(rec)
        s = pd.DataFrame([r for r in series if r["country"] == country])
        if "obs" not in s:
            s["obs"], s["model"] = np.nan, np.nan
        rows.append(dict(country=country, rainfed_area_kha=total / 1e3, **scores(s)))
        # pooled province-years, rainfed-rice-area weighted
        p = g.dropna(subset=["obs"])
        if len(p):
            w = p["area_ha"]
            d = p["model"] - p["obs"]
            rows[-1].update(pooled_n=len(p), pooled_bias=np.average(d, weights=w),
                            pooled_rmse=float(np.sqrt(np.average(d ** 2, weights=w))))
    country = pd.DataFrame(rows)
    series = pd.DataFrame(series)
    write_csv(country, TABLES / "validation_country.csv")
    write_csv(series, TABLES / "validation_country_series.csv")

    # --- drought years: anomalies from a linear trend fitted without them ---
    rows = []
    for level, df, idcol in [("province", joined, "GID_1"), ("country", series, "country")]:
        for rid, g in df.groupby(idcol):
            g = g.sort_values("year")
            t = g["year"].to_numpy(float)
            am = anomaly(t, g["model"].to_numpy(float), cfg["drought_years"])
            ao = anomaly(t, g["obs"].to_numpy(float), cfg["drought_years"])
            for yr in cfg["drought_years"]:
                i = np.where(t == yr)[0]
                if len(i):
                    rows.append(dict(level=level, region=rid,
                                     name=names.get(rid, rid) if level == "province" else rid,
                                     year=yr, model_anomaly=am[i[0]], obs_anomaly=ao[i[0]]))
    drought = pd.DataFrame(rows)
    write_csv(drought, TABLES / "validation_drought.csv")

    figure_timeseries(study, joined, prov, series)
    thailand_zone_check(study, model)
    print(country.round(3).to_string(index=False))
    return prov, country, drought


def factors(study):
    """Light validation for the paper: how many times the model's yield exceeds the
    observed yield (model / observed, paddy basis), per country and season.

    Province factor = mean model yield / mean observed yield over the province's
    observed crop years. Per country: median, minimum and maximum over provinces with
    at least `postprocess.top_min_area_ha` rainfed rice in the basin, and the pooled
    factor (rainfed-rice-area-weighted sums over all province-years).
    Wet season: RF_WS vs observed wet season; dry season: IR_DS vs observed dry season.
    """
    min_area = study["postprocess"]["top_min_area_ha"]
    first, last = study["climate_series"]["agera5"]["years"]
    obs = pd.read_csv(OBSERVED / "observed_yields.csv")
    rows = []
    for season, setup in [("wet", "RF_WS"), ("dry", "IR_DS")]:
        model = model_province_yields(study, setup)
        o = obs[(obs["season"] == season) & obs["year"].between(first + 1, last)]
        j = model.merge(o.rename(columns={"yield_t_ha": "obs"})[["GID_1", "year", "obs"]],
                        on=["GID_1", "year"]).dropna(subset=["model", "obs"])
        j = j[j["area_ha"] >= min_area]
        prov = j.groupby(["COUNTRY", "GID_1"]).agg(model=("model", "mean"), obs=("obs", "mean"),
                                                    area_ha=("area_ha", "first"))
        prov["factor"] = prov["model"] / prov["obs"]
        for country, g in list(prov.groupby(level="COUNTRY")) + [("Mekong basin", prov)]:
            pj = j if country == "Mekong basin" else j[j["COUNTRY"] == country]
            rows.append(dict(
                season=season, setup=setup, country=country, provinces=len(g),
                province_years=len(pj), first_year=int(pj["year"].min()), last_year=int(pj["year"].max()),
                obs_mean_t_ha=np.average(pj["obs"], weights=pj["area_ha"]),
                model_mean_t_ha=np.average(pj["model"], weights=pj["area_ha"]),
                factor_pooled=(pj["model"] * pj["area_ha"]).sum() / (pj["obs"] * pj["area_ha"]).sum(),
                factor_median=g["factor"].median(), factor_min=g["factor"].min(),
                factor_max=g["factor"].max()))
    out = pd.DataFrame(rows)
    write_csv(out, TABLES / "validation_factors.csv")
    print(out.round(2).to_string(index=False))
    return out


# ---------------------------------------------------------------------------
# Figure
# ---------------------------------------------------------------------------

def pretty(name):
    """GADM names without spaces -> 'Ubon Ratchathani'."""
    return re.sub(r"(?<=[a-zàâéèêíóôûœ])(?=[A-Z])", " ", str(name))


def figure_timeseries(study, joined, prov, series):
    """Model vs observed wet-season yield (absolute and as relative deviation from
    each series' own linear trend): country series and the largest provinces."""
    import matplotlib.pyplot as plt

    # Reference palette (dataviz skill): categorical slots 1 and 2
    MODEL, OBS, INK, INK_2, GRID = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e9e8e4"
    cfg = study["validation"]
    top = prov[prov["n"] > 0].nlargest(cfg["timeseries_provinces"], "rainfed_area_kha")
    countries = [c for c in ["Thailand", "Cambodia", "Laos"]
                 if c in set(series["country"]) and series.loc[series["country"] == c, "obs"].notna().any()]
    panels = [("country", c) for c in countries] + [("province", g) for g in top["GID_1"]]
    ncol = 4
    nrow = int(np.ceil(len(panels) / ncol))

    for mode in ("yield", "anomaly"):
        fig, axes = plt.subplots(nrow, ncol, figsize=(11, 2.3 * nrow), sharex=True, sharey=True)
        axes = np.atleast_1d(axes).ravel()
        for ax, (level, rid) in zip(axes, panels):
            if level == "country":
                g = series[series["country"] == rid]
                title = f"{rid}, observed provinces"
            else:
                g = joined[joined["GID_1"] == rid]
                r = top.set_index("GID_1").loc[rid]
                title = f"{pretty(r['province'])}, {r['country']}"
            g = g.sort_values("year")
            t = g["year"].to_numpy(float)
            ym, yo = g["model"].to_numpy(float), g["obs"].to_numpy(float)
            if mode == "anomaly":
                ym = 100 * anomaly(t, np.where(np.isfinite(yo), ym, np.nan), [])   # same years as observed
                yo = 100 * anomaly(t, yo, [])
                ax.axhline(0, color=INK_2, lw=0.6)
            ax.plot(t, ym, color=MODEL, lw=1.6)
            ax.plot(t, yo, color=OBS, lw=1.6, marker="o", ms=2.5)
            for yr in cfg["drought_years"]:
                ax.axvspan(yr - 0.5, yr + 0.5, color=GRID, lw=0, zorder=0)
            ax.set_title(title, fontsize=8.5, color=INK, loc="left")
            ax.tick_params(labelsize=7.5, colors=INK_2)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            ax.grid(axis="y", color=GRID, lw=0.6)
        for ax in axes[len(panels):]:
            ax.set_visible(False)
        label = "paddy yield (t/ha)" if mode == "yield" else "deviation from trend (%)"
        for ax in axes[::ncol]:
            ax.set_ylabel(label, fontsize=8, color=INK_2)
        if mode == "yield":
            axes[0].set_ylim(bottom=0)
        else:
            axes[0].set_ylim(-35, 35)
        handles = [plt.Line2D([], [], color=MODEL, lw=1.6, label="Model, RF_WS (AgERA5)"),
                   plt.Line2D([], [], color=OBS, lw=1.6, marker="o", ms=2.5,
                              label="Observed, wet season (per planted area where reported)"),
                   plt.Rectangle((0, 0), 1, 1, color=GRID, label="Drought years")]
        fig.legend(handles=handles, loc="upper center", ncol=3, frameon=False, fontsize=8.5)
        fig.subplots_adjust(top=1 - 0.55 / (2.3 * nrow), hspace=0.45, wspace=0.12,
                            left=0.07, right=0.99, bottom=0.05)
        FIGURES.mkdir(exist_ok=True)
        name = "validation_timeseries" if mode == "yield" else "validation_anomalies"
        for ext in ("png", "pdf"):
            fig.savefig(FIGURES / f"{name}.{ext}", dpi=200)
        plt.close(fig)
        print(f"  wrote {FIGURES / name}.png")


def thailand_zone_check(study, model):
    """Sensitivity: Thai wet-season yields outside irrigation zones (rainfed proxy) vs totals."""
    path = OBSERVED / "thailand_rice_province_irrigation_zone.csv"
    if not path.exists():
        return None
    cfg = study["validation"]
    z = pd.read_csv(path)
    z = z[z["season"] == "wet"].copy()
    cw = pd.read_csv(OBSERVED / "province_crosswalk.csv").dropna(subset=["GID_1"])
    z = z.merge(cw[["country", "province_source", "GID_1"]], on=["country", "province_source"])
    m = z["source_id"].map(cfg.get("source_moisture", {})).fillna(cfg["paddy_moisture"])
    z["obs"] = z["production_t"] / z["planted_area_ha"] * (1 - m) / (1 - cfg["paddy_moisture"])
    rows = []
    for zone, g in z.groupby("zone"):
        j = model.merge(g.groupby(["GID_1", "year"])["obs"].first().reset_index(), on=["GID_1", "year"])
        for gid, h in j.groupby("GID_1"):
            rows.append(dict(zone=zone, GID_1=gid, area_ha=h["area_ha"].iloc[0], **scores(h)))
    out = pd.DataFrame(rows)
    write_csv(out, TABLES / "validation_thailand_zone.csv")
    summary = out.dropna(subset=["r_detrended"]).groupby("zone").apply(
        lambda g: pd.Series(dict(provinces=len(g), obs_mean=np.average(g["obs_mean"], weights=g["area_ha"]),
                                 bias=np.average(g["bias"], weights=g["area_ha"]),
                                 r_detrended_median=g["r_detrended"].median())), include_groups=False)
    print("  Thailand by irrigation zone (wet, planted basis, 2009-2015 and 2017):")
    print(summary.round(3).to_string())
    return summary


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

STEPS = ["crosswalk", "reference", "compare", "factors"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", nargs="?", choices=STEPS + ["all"], default="all")
    args = parser.parse_args(argv)
    study = load_study()
    with logged(study, args.step, prefix="validate"):
        for step in (STEPS if args.step == "all" else [args.step]):
            print(f"== {step}")
            {"crosswalk": build_crosswalk, "reference": build_references, "compare": compare,
             "factors": factors}[step](study)


if __name__ == "__main__":
    main()
