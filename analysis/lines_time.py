"""Line comparisons and time patterns (stories 1, 2, 3, 5, 6 and 10).

Line comparisons use the shared dates (from the last line's first complete day) and resample the same days for
every line, so differences between lines get paired confidence ranges.
"""

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

from . import stats
from .panels import (BANDS, COMMUTE_HISTOGRAM_COLUMNS, COMMUTE_MINUTES, COMPARED, FIRST_HALF_END, TIERS,
                     add_calendar)

MIN_DAY_SHARE = 0.5  # a day (or day-band) needs at least half its slots usable and not excluded to get a day share
PAIRS = (("metropolitan", "bakerloo"), ("metropolitan", "circle"), ("bakerloo", "circle"))
BAND_PAIRS = (("am_peak", "off_peak"), ("pm_peak", "off_peak"), ("am_peak", "pm_peak"))
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


def shared(frame, window):
    return frame[(frame["service_date"] >= window["sharedFirst"]) & frame["line"].isin(COMPARED)]


def wide(day, value, lines=COMPARED):
    return day.pivot(index="service_date", columns="line", values=value).reindex(columns=list(lines)).fillna(0)


def day_shares(day, tier, slots_per_unit=600):
    d = day[day["den"] >= MIN_DAY_SHARE * slots_per_unit]
    return d.assign(share=d[tier] / d["den"])


def ranking_text(values):
    """Order values from high to low while retaining ties."""
    groups = []
    for label, value in values.sort_values(ascending=False).items():
        if groups and value == groups[-1][0]:
            groups[-1][1].append(label)
        else:
            groups.append((value, [label]))
    return " > ".join(" = ".join(labels) for _, labels in groups)


def line_ranking(day, rng):
    """Pooled share per tier with day and week confidence ranges, day distribution and paired differences."""
    dates = wide(day, "den").index.to_numpy()
    weeks = pd.to_datetime(pd.Series(dates)).dt.strftime("%G-W%V").to_numpy()
    w_day = stats.resample_weights(dates, rng=rng)
    w_week = stats.resample_weights(weeks, rng=rng)
    den = wide(day, "den")
    usable = wide(day, "usable")
    shares, distribution, pairs = [], [], []
    for tier in ("raw", *TIERS):
        num = wide(day, tier)
        d = usable if tier == "raw" else den
        for line in COMPARED:
            est = stats.ratio(num[line], d[line])
            shares.append({"tier": tier, "line": line, "estimate": est,
                           "disrupted_slots": int(num[line].sum()), "eligible_slots": int(d[line].sum()),
                           "day_low": stats.interval(stats.ratio(num[line], d[line], w_day))[0],
                           "day_high": stats.interval(stats.ratio(num[line], d[line], w_day))[1],
                           "week_low": stats.interval(stats.ratio(num[line], d[line], w_week))[0],
                           "week_high": stats.interval(stats.ratio(num[line], d[line], w_week))[1]})
        if tier == "raw":
            continue
        for line in COMPARED:
            ds = day_shares(day[day["line"] == line], tier)
            mm = stats.bootstrap_mean_median(ds["share"].to_numpy(), ds["service_date"].to_numpy(), rng=rng,
                                             unit_blocks=dates)
            mm_week = stats.bootstrap_mean_median(ds["share"].to_numpy(), ds["week"].to_numpy(), rng=rng,
                                                  unit_blocks=weeks)
            total = ds[tier].sort_values(ascending=False)
            top = int(np.ceil(0.1 * len(total)))
            distribution.append({
                "tier": tier, "line": line, "days": len(ds),
                "daily_share_sum": float(ds["share"].sum()), "zero_days": int((ds[tier] == 0).sum()),
                "average": mm["average"]["estimate"], "average_low": mm["average"]["low"],
                "average_high": mm["average"]["high"],
                "average_week_low": mm_week["average"]["low"], "average_week_high": mm_week["average"]["high"],
                "median": mm["median"]["estimate"], "median_low": mm["median"]["low"],
                "median_high": mm["median"]["high"],
                "median_week_low": mm_week["median"]["low"], "median_week_high": mm_week["median"]["high"],
                "days_without_disruption": float((ds[tier] == 0).mean()),
                "worst_days": top, "worst_days_disrupted_slots": int(total.iloc[:top].sum()),
                "qualifying_disrupted_slots": int(total.sum()),
                "worst_10pct_days_share": float(total.iloc[:top].sum() / total.sum()) if total.sum() else np.nan,
            })
        halves = np.where(dates <= FIRST_HALF_END, "Feb-Jun", "Jul-Nov")
        for a, b in PAIRS:
            cols = [num[a].to_numpy(float), den[a].to_numpy(float), num[b].to_numpy(float), den[b].to_numpy(float)]
            h = _diff_halves(*cols, dates, halves, rng)
            hw = _diff_halves(*cols, weeks, halves, rng)
            p = stats.paired_swap_test(*cols, rng=rng)
            pairs.append({"tier": tier, "a": a, "b": b, **h["full"],
                          "week_low": hw["full"]["low"], "week_high": hw["full"]["high"],
                          "p": p, "feb_jun": h["Feb-Jun"]["estimate"], "feb_jun_low": h["Feb-Jun"]["low"],
                          "feb_jun_high": h["Feb-Jun"]["high"], "jul_nov": h["Jul-Nov"]["estimate"],
                          "jul_nov_low": h["Jul-Nov"]["low"], "jul_nov_high": h["Jul-Nov"]["high"],
                          "feb_jun_week_low": hw["Feb-Jun"]["low"], "feb_jun_week_high": hw["Feb-Jun"]["high"],
                          "jul_nov_week_low": hw["Jul-Nov"]["low"], "jul_nov_week_high": hw["Jul-Nov"]["high"],
                          "_h": h, "_hw": hw})
    pairs = pd.DataFrame(pairs)
    pairs["p_holm"] = stats.holm(pairs["p"])
    pairs["verdict"] = [stats.replication(h["full"], h["Feb-Jun"], h["Jul-Nov"], p)
                        for h, p in zip(pairs["_h"], pairs["p_holm"])]
    pairs["week_verdict"] = [stats.replication(h["full"], h["Feb-Jun"], h["Jul-Nov"], p)
                             for h, p in zip(pairs["_hw"], pairs["p_holm"])]
    pairs["week_range_excludes_zero"] = (pairs["week_low"] > 0) | (pairs["week_high"] < 0)
    pairs = pairs.drop(columns=["_h", "_hw"])
    shares = pd.DataFrame(shares)
    distribution = pd.DataFrame(distribution)
    ranks = []
    for tier in TIERS:
        s = shares[shares["tier"] == tier].set_index("line")["estimate"]
        dist = distribution[distribution["tier"] == tier].set_index("line")
        ranks.append({"tier": tier, "pooled": ranking_text(s), "average_day": ranking_text(dist["average"]),
                      "median_day": ranking_text(dist["median"])})
    rank = pd.DataFrame(ranks)
    rank["average_median_differ"] = rank["average_day"] != rank["median_day"]
    return {"shares": shares, "distribution": distribution, "pairs": pairs, "rankings": rank}


def episode_tiers(slots):
    """Core minutes per tier for each episode (strike/planned-only minutes left out)."""
    s = slots[slots["core"] & slots["episode_id"].notna()]
    tier = s["line_tier"]
    return s.assign(sev=tier.isin(("severe_or_worse", "no_service")), ns=tier.eq("no_service")).groupby(
        "episode_id").agg(core_slots=("core", "size"), severe_slots=("sev", "sum"), no_service_slots=("ns", "sum"))


def incident_rates(episodes, slots, day, window, lines=COMPARED, first=None, rng=None):
    """Incidents (line episodes with core disruption) per week and per 100 usable hours; durations."""
    first = first or window["sharedFirst"]
    tiers = episode_tiers(slots)
    e = episodes.join(tiers, on="episode_id")
    e = e[e["line"].isin(lines) & (e["service_date"] >= first) & (e["core_slots"] > 0)]
    e = add_calendar(e.copy())
    d = day[day["line"].isin(lines) & (day["service_date"] >= first)]
    weeks = d.groupby("week")["service_date"].nunique()
    full_weeks = weeks[weeks == 5].index
    rows, durations = [], []
    for line in lines:
        el, dl = e[e["line"] == line], d[d["line"] == line]
        for tier, column in (("any", "core_slots"), ("severe", "severe_slots"), ("no_service", "no_service_slots")):
            et = el[el[column] > 0]
            counts = et.groupby("week").size().reindex(full_weeks, fill_value=0)
            mm = stats.bootstrap_mean_median(counts.to_numpy(), counts.index.to_numpy(), rng=rng)
            full_days = dl[dl["week"].isin(full_weeks)]
            daily_counts = et.groupby("service_date").size().reindex(full_days["service_date"], fill_value=0)
            day_rate = stats.bootstrap_ratio(daily_counts.to_numpy() * 5, np.ones(len(daily_counts)),
                                             full_days["service_date"], rng=rng)
            per_day = et.groupby("service_date").size().reindex(dl["service_date"], fill_value=0).to_numpy()
            rate = stats.bootstrap_ratio(per_day * 100.0, dl["den"].to_numpy() / 30.0, dl["service_date"], rng=rng)
            rows.append({"line": line, "tier": tier, "incidents": len(et), "full_weeks": len(full_weeks),
                         "full_week_incidents": int(counts.sum()), "zero_weeks": int((counts == 0).sum()),
                         "per_week_average": mm["average"]["estimate"], "per_week_average_low": mm["average"]["low"],
                         "per_week_average_high": mm["average"]["high"],
                         "per_week_average_day_low": day_rate["low"], "per_week_average_day_high": day_rate["high"],
                         "per_week_median": mm["median"]["estimate"], "per_week_median_low": mm["median"]["low"],
                         "per_week_median_high": mm["median"]["high"],
                         "eligible_hours": float(dl["den"].sum() / 30),
                         "per_100_hours": rate["estimate"], "per_100_hours_low": rate["low"],
                         "per_100_hours_high": rate["high"]})
        minutes = (el["core_slots"] * 2).to_numpy(dtype=float)
        mm = stats.bootstrap_mean_median(minutes, el["service_date"].to_numpy(), rng=rng,
                                         unit_blocks=dl["service_date"].to_numpy())
        mm_week = stats.bootstrap_mean_median(minutes, el["week"].to_numpy(), rng=rng,
                                              unit_blocks=dl["week"].to_numpy())
        durations.append({"line": line, "incidents": len(el),
                          "core_minutes_total": int(minutes.sum()),
                          "average_minutes": mm["average"]["estimate"], "average_low": mm["average"]["low"],
                          "average_high": mm["average"]["high"], "median_minutes": mm["median"]["estimate"],
                          "median_low": mm["median"]["low"], "median_high": mm["median"]["high"],
                          "average_week_low": mm_week["average"]["low"], "average_week_high": mm_week["average"]["high"],
                          "median_week_low": mm_week["median"]["low"], "median_week_high": mm_week["median"]["high"],
                          "over_3_hours_share": float((minutes > 180).mean()),
                          "over_3_hours_minutes_share": float(minutes[minutes > 180].sum() / minutes.sum())})
    return {"rates": pd.DataFrame(rows), "durations": pd.DataFrame(durations)}


def commute_odds(commutes, rng, group=("line", "journey", "band")):
    rows = []
    for key, g in commutes.groupby(list(group)):
        g = g[g["windows"] > 0]
        r = stats.bootstrap_ratio(g["hit"], g["windows"], g["service_date"], rng=rng)
        weeks = pd.to_datetime(g["service_date"]).dt.strftime("%G-W%V")
        rw = stats.bootstrap_ratio(g["hit"], g["windows"], weeks, rng=rng)
        day_any = (g["hit"] > 0).mean()
        rows.append({**dict(zip(group, key)), "days": len(g), "windows": int(g["windows"].sum()),
                     "hit_windows": int(g["hit"].sum()),
                     "share": r["estimate"], "low": r["low"], "high": r["high"],
                     "week_low": rw["low"], "week_high": rw["high"],
                     "one_in": 1 / r["estimate"] if r["estimate"] else np.inf,
                     "days_with_any_hit": float(day_any)})
    return pd.DataFrame(rows)


def commute_minutes(commutes, rng, group=("line", "journey", "band")):
    """Window-weighted mean and median disrupted minutes, resampling whole days or weeks."""
    rows = []
    minutes = np.asarray(COMMUTE_MINUTES, dtype=float)
    for key, frame in commutes.groupby(list(group)):
        g = frame[frame["windows"] > 0]
        counts = g.loc[:, list(COMMUTE_HISTOGRAM_COLUMNS)].to_numpy(dtype=int)
        if not np.array_equal(counts.sum(axis=1), g["windows"].to_numpy(dtype=int)):
            raise ValueError("commute duration histogram does not match complete windows")
        if not np.array_equal(counts[:, 1:].sum(axis=1), g["hit"].to_numpy(dtype=int)):
            raise ValueError("commute duration histogram does not match disrupted windows")
        total = counts.sum(axis=0)
        windows = int(total.sum())
        disrupted_minutes = int(total @ minutes)
        row = {**dict(zip(group, key)), "days": len(g), "windows": windows,
               "disrupted_minutes_total": disrupted_minutes, "zero_windows": int(total[0])}
        if not windows:
            row.update({name: np.nan for name in ("mean_minutes", "mean_low", "mean_high", "mean_week_low",
                       "mean_week_high", "median_minutes", "median_low", "median_high", "median_week_low",
                       "median_week_high", "zero_share")})
            rows.append(row)
            continue
        row.update(mean_minutes=disrupted_minutes / windows,
                   median_minutes=float(stats.weighted_median(minutes, total)[0]),
                   zero_share=int(total[0]) / windows)
        for label, blocks in (("", g["service_date"]), ("_week", g["week"])):
            weights = stats.resample_weights(blocks.to_numpy(), rng=rng)
            samples = weights @ counts
            with np.errstate(divide="ignore", invalid="ignore"):
                means = (samples @ minutes) / samples.sum(axis=1)
            medians = stats.weighted_median(minutes, samples)
            row[f"mean{label}_low"], row[f"mean{label}_high"] = stats.interval(means)
            row[f"median{label}_low"], row[f"median{label}_high"] = stats.interval(medians)
        rows.append(row)
    return pd.DataFrame(rows)


def _band_wide(band_panel, line, band, value, dates):
    g = band_panel[(band_panel["line"] == line) & (band_panel["band"] == band)].set_index("service_date")
    return g[value].reindex(dates).fillna(0).to_numpy(dtype=float)


def _diff_halves(num_a, den_a, num_b, den_b, blocks, halves, rng, reps=stats.REPS):
    out = {}
    for name, mask in (("full", np.ones(len(blocks), bool)), *[(h, halves == h) for h in ("Feb-Jun", "Jul-Nov")]):
        if not mask.any():
            out[name] = {"estimate": np.nan, "low": np.nan, "high": np.nan}
            continue
        w = stats.resample_weights(blocks[mask], reps=reps, rng=rng)
        a, b, c, d = num_a[mask], den_a[mask], num_b[mask], den_b[mask]
        out[name] = stats.summarise(stats.ratio(a, b) - stats.ratio(c, d), stats.ratio(a, b, w) - stats.ratio(c, d, w))
    return out


def time_bands(band_panel, rng, lines=COMPARED, tiers=("any", "severe")):
    """Share by peak/off-peak for each line, with paired differences and the two-halves replication rule."""
    shares, diffs = [], []
    for line in lines:
        bp = band_panel[band_panel["line"] == line]
        dates = np.array(sorted(bp["service_date"].unique()))
        weeks = pd.to_datetime(pd.Series(dates)).dt.strftime("%G-W%V").to_numpy()
        halves = np.where(dates <= pd.Timestamp("2026-06-30").date(), "Feb-Jun", "Jul-Nov")
        for tier in tiers:
            for band in BANDS:
                g = bp[bp["band"] == band]
                r = stats.bootstrap_ratio(g[tier], g["den"], g["service_date"], rng=rng)
                rw = stats.bootstrap_ratio(g[tier], g["den"], g["week"], rng=rng)
                slots = {"am_peak": 90, "pm_peak": 90, "off_peak": 420}[band]
                ds = g[g["den"] >= MIN_DAY_SHARE * slots]
                mm = stats.bootstrap_mean_median((ds[tier] / ds["den"]).to_numpy(), ds["service_date"].to_numpy(),
                                                 rng=rng)
                mm_week = stats.bootstrap_mean_median((ds[tier] / ds["den"]).to_numpy(), ds["week"].to_numpy(),
                                                     rng=rng)
                half = {h: stats.ratio(g.loc[g["half"] == h, tier], g.loc[g["half"] == h, "den"])
                        for h in ("Feb-Jun", "Jul-Nov")}
                shares.append({"line": line, "tier": tier, "band": band, **r,
                               "week_low": rw["low"], "week_high": rw["high"],
                               "disrupted_slots": int(g[tier].sum()), "eligible_slots": int(g["den"].sum()),
                               "eligible_days": len(ds), "zero_days": int((ds[tier] == 0).sum()),
                               "daily_share_sum": float((ds[tier] / ds["den"]).sum()),
                               "day_average": mm["average"]["estimate"], "day_median": mm["median"]["estimate"],
                               "day_average_low": mm["average"]["low"], "day_average_high": mm["average"]["high"],
                               "day_median_low": mm["median"]["low"], "day_median_high": mm["median"]["high"],
                               "day_average_week_low": mm_week["average"]["low"],
                               "day_average_week_high": mm_week["average"]["high"],
                               "day_median_week_low": mm_week["median"]["low"],
                               "day_median_week_high": mm_week["median"]["high"],
                               "days_without_disruption": float((ds[tier] == 0).mean()),
                               "feb_jun": half["Feb-Jun"], "jul_nov": half["Jul-Nov"]})
            for a, b in BAND_PAIRS:
                na, da = _band_wide(bp, line, a, tier, dates), _band_wide(bp, line, a, "den", dates)
                nb, db = _band_wide(bp, line, b, tier, dates), _band_wide(bp, line, b, "den", dates)
                h = _diff_halves(na, da, nb, db, dates, halves, rng, reps=10000)
                hw = _diff_halves(na, da, nb, db, weeks, halves, rng, reps=10000)
                p = stats.paired_swap_test(na, da, nb, db, rng=rng)
                diffs.append({"line": line, "tier": tier, "a": a, "b": b, **h["full"], "p": p,
                              "week_low": hw["full"]["low"], "week_high": hw["full"]["high"],
                              "feb_jun": h["Feb-Jun"]["estimate"], "feb_jun_low": h["Feb-Jun"]["low"],
                              "feb_jun_high": h["Feb-Jun"]["high"], "jul_nov": h["Jul-Nov"]["estimate"],
                              "jul_nov_low": h["Jul-Nov"]["low"], "jul_nov_high": h["Jul-Nov"]["high"],
                              "feb_jun_week_low": hw["Feb-Jun"]["low"], "feb_jun_week_high": hw["Feb-Jun"]["high"],
                              "jul_nov_week_low": hw["Jul-Nov"]["low"], "jul_nov_week_high": hw["Jul-Nov"]["high"],
                              "_h": h, "_hw": hw})
    diffs = pd.DataFrame(diffs)
    diffs["p_holm"] = stats.holm(diffs["p"])
    diffs["verdict"] = [stats.replication(h["full"], h["Feb-Jun"], h["Jul-Nov"], p)
                        for h, p in zip(diffs["_h"], diffs["p_holm"])]
    diffs["week_verdict"] = [stats.replication(h["full"], h["Feb-Jun"], h["Jul-Nov"], p)
                             for h, p in zip(diffs["_hw"], diffs["p_holm"])]
    return {"shares": pd.DataFrame(shares), "differences": diffs.drop(columns=["_h", "_hw"])}


def hourly_profile(flags, window, lines=COMPARED):
    f = flags[flags["line"].isin(lines) & (flags["service_date"] >= window["sharedFirst"])]
    g = f.groupby(["line", "hour"])[["any", "severe", "usable", "excluded"]].sum()
    g["den"] = g["usable"] - g["excluded"]
    g["any_share"] = g["any"] / g["den"]
    g["severe_share"] = g["severe"] / g["den"]
    # Hours run 05..23 then 00 (after midnight belongs to the previous service day).
    out = g.reset_index()
    out["order"] = (out["hour"] - 5) % 24
    return out.sort_values(["line", "order"]).drop(columns="order")


def weekday_effect(day, rng, lines=COMPARED, tier="any"):
    rows, table = [], []
    for line in lines:
        d = day[day["line"] == line].copy()
        for wd in WEEKDAYS:
            g = d[d["weekday"] == wd]
            r = stats.bootstrap_ratio(g[tier], g["den"], g["service_date"], rng=rng)
            ds = day_shares(g, tier)
            table.append({"line": line, "weekday": wd, **r, "days": len(g),
                          "day_median": float(ds["share"].median())})
        fri = (d["weekday"] == "Friday").to_numpy()
        h = {}
        for name, mask in (("full", np.ones(len(d), bool)),
                           *[(x, (d["half"] == x).to_numpy()) for x in ("Feb-Jun", "Jul-Nov")]):
            dd, ff = d[mask], fri[mask]
            w = stats.resample_weights(dd["service_date"].to_numpy(), rng=rng)
            n, de = dd[tier].to_numpy(float), dd["den"].to_numpy(float)
            boot = (stats.ratio(n * ff, de * ff, w) - stats.ratio(n * ~ff, de * ~ff, w))
            h[name] = stats.summarise(stats.ratio(n[ff], de[ff]) - stats.ratio(n[~ff], de[~ff]), boot)
        p = stats.label_permutation_test(d[tier], d["den"], fri, rng=rng)
        ds = day_shares(d, tier)
        mw = stats.mann_whitney(ds.loc[ds["weekday"] == "Friday", "share"], ds.loc[ds["weekday"] != "Friday", "share"])
        # Robustness: drop the worst 5% of days (any weekday) and recompute the difference.
        cut = ds["share"].quantile(0.95)
        trimmed = ds[ds["share"] <= cut]
        tf = trimmed["weekday"].eq("Friday")
        trimmed_diff = (stats.ratio(trimmed.loc[tf, tier], trimmed.loc[tf, "den"])
                        - stats.ratio(trimmed.loc[~tf, tier], trimmed.loc[~tf, "den"]))
        rows.append({"line": line, "tier": tier, **h["full"], "p": p, "mann_whitney_p": mw,
                     "trimmed_difference": trimmed_diff,
                     "feb_jun": h["Feb-Jun"]["estimate"], "feb_jun_low": h["Feb-Jun"]["low"],
                     "feb_jun_high": h["Feb-Jun"]["high"], "jul_nov": h["Jul-Nov"]["estimate"],
                     "jul_nov_low": h["Jul-Nov"]["low"], "jul_nov_high": h["Jul-Nov"]["high"], "_h": h})
    rows = pd.DataFrame(rows)
    rows["p_holm"] = stats.holm(rows["p"])
    rows["verdict"] = [stats.replication(h["full"], h["Feb-Jun"], h["Jul-Nov"], p)
                       for h, p in zip(rows["_h"], rows["p_holm"])]
    return {"friday": rows.drop(columns="_h"), "weekdays": pd.DataFrame(table)}


def monthly(day, rng, lines=COMPARED, tier="any"):
    rows = []
    for (line, month), g in day[day["line"].isin(lines)].groupby(["line", "month"]):
        r = stats.bootstrap_ratio(g[tier], g["den"], g["service_date"], rng=rng)
        ds = day_shares(g, tier)
        rows.append({"line": line, "month": month, "days": len(g), **r, "day_median": float(ds["share"].median())})
    return pd.DataFrame(rows)


def month_outlier(day, episodes, line="metropolitan", month="2026-07", tier="any", rng=None):
    """How unusual one month is, and whether a few days explain it."""
    d = day[day["line"] == line]
    inside = d["month"].eq(month).to_numpy()
    w = stats.resample_weights(d["service_date"].to_numpy(), rng=rng)
    ww = stats.resample_weights(d["week"].to_numpy(), rng=rng)
    n, de = d[tier].to_numpy(float), d["den"].to_numpy(float)
    diff = stats.summarise(stats.ratio(n[inside], de[inside]) - stats.ratio(n[~inside], de[~inside]),
                           stats.ratio(n * inside, de * inside, w) - stats.ratio(n * ~inside, de * ~inside, w))
    diff_week = stats.summarise(diff["estimate"],
                                stats.ratio(n * inside, de * inside, ww) - stats.ratio(n * ~inside, de * ~inside, ww))

    def daily_distribution(group):
        ds = day_shares(group, tier)
        if ds.empty:
            empty = {"estimate": np.nan, "low": np.nan, "high": np.nan}
            return {"days": 0, "zero_days": 0, "daily_share_sum": 0.0,
                    **{name: empty.copy() for name in ("average", "median", "average_week", "median_week")}}
        values = (ds[tier] / ds["den"]).to_numpy()
        by_day = stats.bootstrap_mean_median(values, ds["service_date"], rng=rng,
                                             unit_blocks=group["service_date"])
        by_week = stats.bootstrap_mean_median(values, ds["week"], rng=rng, unit_blocks=group["week"])
        return {"days": len(ds), "zero_days": int((ds[tier] == 0).sum()), "daily_share_sum": float(values.sum()),
                "average": by_day["average"], "median": by_day["median"],
                "average_week": by_week["average"], "median_week": by_week["median"]}

    m = d[inside].assign(share=lambda f: f[tier] / f["den"]).sort_values(tier, ascending=False)
    worst = m.head(3)
    rest = m.iloc[3:]
    top_days = []
    for _, row in worst.iterrows():
        eps = episodes[(episodes["line"] == line) & (episodes["service_date"] == row["service_date"])]
        main = eps.sort_values("core_minutes", ascending=False).head(1)
        top_days.append({"service_date": str(row["service_date"]), "share": row["share"],
                         "core_minutes": int(row[tier] * 2),
                         "main_reason": main["first_reason"].iat[0] if len(main) else ""})
    return {"line": line, "month": month, "tier": tier, "difference": diff, "difference_week": diff_week,
            "month_daily": daily_distribution(d[inside]), "other_daily": daily_distribution(d[~inside]),
            "month_share": stats.ratio(m[tier], m["den"]),
            "other_months_share": stats.ratio(n[~inside], de[~inside]),
            "month_disrupted_slots": int(m[tier].sum()), "month_eligible_slots": int(m["den"].sum()),
            "other_disrupted_slots": int(n[~inside].sum()), "other_eligible_slots": int(de[~inside].sum()),
            "without_worst_3_days": stats.ratio(rest[tier], rest["den"]),
            "without_worst_3_disrupted_slots": int(rest[tier].sum()),
            "without_worst_3_eligible_slots": int(rest["den"].sum()),
            "worst_3_days_share_of_month": float(worst[tier].sum() / m[tier].sum()) if m[tier].sum() else np.nan,
            "days_above_median_of_other_months": (
                float((m["share"] > np.median(n[~inside] / np.maximum(de[~inside], 1))).mean())
                if len(m) and (~inside).any() else np.nan),
            "top_days": top_days}


def adjusted_model(band_panel, rng, reps=200, tier="any"):
    """Binomial model of the share disrupted by line, time band, weekday and month (clustered by day).

    Reported as average predicted shares per line and per line x band (margins), with day-bootstrap ranges.
    """
    data = band_panel[band_panel["den"] > 0].copy()
    data["hit"] = data[tier]
    data["miss"] = data["den"] - data[tier]
    formula = "hit + miss ~ C(line) * C(band) + C(weekday) + C(month)"

    def fit(frame, **kwargs):
        return smf.glm(formula, frame, family=sm.families.Binomial()).fit(**kwargs)

    def margins(model, frame):
        out = {}
        for line in COMPARED:
            out[(line, "all")] = np.average(model.predict(frame.assign(line=line)), weights=frame["den"])
            for band in BANDS:
                out[(line, band)] = np.average(model.predict(frame.assign(line=line, band=band)),
                                               weights=frame["den"])
        return out

    model = fit(data)
    clustered = fit(data, cov_type="cluster", cov_kwds={"groups": pd.factorize(data["service_date"])[0]})
    point = margins(model, data)
    dates = data["service_date"].unique()
    boots = []
    for _ in range(reps):
        pick = rng.choice(dates, len(dates), replace=True)
        counts = pd.Series(pick).value_counts()
        frame = data.merge(counts.rename("k"), left_on="service_date", right_index=True)
        frame = frame.loc[frame.index.repeat(frame["k"])]
        boots.append(margins(fit(frame), data))
    rows = []
    for key, value in point.items():
        lo, hi = stats.interval([b[key] for b in boots])
        rows.append({"line": key[0], "band": key[1], "predicted_share": value, "low": lo, "high": hi})
    terms = clustered.summary2().tables[1].reset_index().rename(columns={"index": "term"})
    return {"margins": pd.DataFrame(rows), "terms": terms}


def planned_strike_effect(day):
    rows = []
    for line, g in day.groupby("line"):
        rows.append({"line": line, "raw": stats.ratio(g["raw"], g["usable"]), "reliability": stats.ratio(g["any"], g["den"]),
                     "excluded_time_share": stats.ratio(g["excluded"], g["usable"])})
    out = pd.DataFrame(rows)
    out["raw_rank"] = out["raw"].rank(ascending=False).astype(int)
    out["reliability_rank"] = out["reliability"].rank(ascending=False).astype(int)
    return out
