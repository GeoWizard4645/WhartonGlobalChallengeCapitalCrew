# Backtests the strategy exactly as the submitted IPS describes it:
#   CPPI, multiplier 2, re-set once a year (each January); safe money in U.S. Treasuries; growth money half S&P 500 + Nasdaq
#   index funds and half stocks (50/50 quality momentum + Magic Formula); Treasury ladder bought in January 2033.
# Two assumptions are needed to get the IPS's 48% Treasury start: a 5% buffer on the reserve, and counting the committed
# 2028 deposit as safe money. Both are tested below, along with everything else that could change the answer.
# Run: .venv/bin/python ips_plan.py   (about 1 minute)   then   .venv/bin/python ips_report.py
# Writes output/ips/: summary.csv, tests.csv, glide.csv, replay.csv, walkthrough.csv
import os

import numpy as np
import pandas as pd

import config
import optimize as o
from goal import riskfree_reserve

OUT = os.path.join(o.OUT, "ips")
M = 2.0                      # IPS: "invest double the cushion"
STOCK_SHARE = 0.5            # IPS: 26% funds, 26% stocks
BUFFER = config.CPPI_BUFFER  # 5%
SP_SHARE = 0.60              # S&P 500 share of the index-fund money (the IPS names both funds but no split; tested below)
Y = config.PLANNING_YIELD
RESERVE = o.RESERVE
TARGET = RESERVE * (1 + BUFFER)
MONTHS = o.MONTHS
YEARS = list(range(o.FIRST_YEAR, config.TARGET_YEAR))


def nasdaq_prices():
    """Nasdaq-100: the QQQ fund (dividends reinvested) from March 1999, the index itself (price only) before that."""
    out = {}
    for ticker, name in (("^NDX", "NDX"), ("QQQ", "QQQ")):
        path = os.path.join(config.DATA_DIR, name + ".csv")
        if not os.path.exists(path):
            import yfinance as yf
            s = yf.Ticker(ticker).history(period="max", interval="1d", auto_adjust=True)["Close"].dropna()
            s.index = s.index.strftime("%Y-%m-%d")
            s.rename("close").rename_axis("date").to_csv(path)
        out[name] = pd.read_csv(path, index_col=0, parse_dates=True)["close"]
    return out


def monthly(s):
    return s.resample("ME").last().pct_change()


def nasdaq_monthly(index):
    p = nasdaq_prices()
    etf, idx = monthly(p["QQQ"]), monthly(p["NDX"])
    r = etf.reindex(index)
    r = r.where(r.index >= "1999-04-01", idx.reindex(index))
    assert r.notna().all()
    return r


def build(sp_share=SP_SHARE, alpha_keep=None, safe_ticker=None):
    """History and simulated futures. Same seed and draw order as the earlier report, so only the changed sleeve differs."""
    keep0 = config.STOCK_ALPHA_KEEP
    if alpha_keep is not None:
        config.STOCK_ALPHA_KEEP = alpha_keep
    try:
        rng = np.random.default_rng(config.SEED)
        h = o.load_history()
        if sp_share is not None:                                   # None = the old VFINX/VEIPX funds, for comparison
            h["Funds"] = sp_share * h["Mkt"] + (1 - sp_share) * nasdaq_monthly(h.index)
        if safe_ticker:
            px = pd.read_csv(os.path.join(config.DATA_DIR, safe_ticker + ".csv"), index_col=0, parse_dates=True).iloc[:, 0]
            h["Bonds"] = monthly(px).reindex(h.index)
        h, info = o.fill_stocks(h, rng)
        X, slices, _ = o.simulate_returns(h, info, rng)
    finally:
        config.STOCK_ALPHA_KEEP = keep0
    return h, info, X, slices


def cppi(X, m=M, every=12, target=TARGET, count=True, y=Y, stock_share=STOCK_SHARE, safe=None, deposits=None, detail=False, floor_y=None):
    """X (paths, months, [Bonds, Funds, Stocks, Mkt]). The rule is applied every `every` months; between those dates the three
    holdings are left alone. safe = None: the safe money earns y (Treasuries matched to 2033); safe = array (paths, months): it
    earns those returns instead. deposits = what really arrives; the rule still plans on config.CONTRIBUTIONS.
    floor_y (paths, months): discount the floor (and the coming deposit) at this yield each month instead of at y."""
    n = X.shape[0]
    planned = o.DEPOSITS
    actual = planned if deposits is None else deposits
    fut = np.array([sum(planned[k] / (1 + y) ** ((k - t) / 12) for k in range(t + 1, MONTHS)) for t in range(MONTHS)])
    g = (1 + y) ** (1 / 12) - 1
    tsy, fnd, stk = np.zeros(n), np.zeros(n), np.zeros(n)
    jan_share, jan_value = np.empty((len(YEARS), n)), np.empty((len(YEARS), n))
    drift = np.empty((len(YEARS), n))                              # Treasury share just before each January reset
    growth_ret = np.empty((len(YEARS), n))
    path = np.empty((MONTHS + 1, n)) if detail else None
    acc = np.ones(n)
    for t in range(MONTHS):
        if floor_y is None:
            floor, coming = target / (1 + y) ** ((MONTHS - t) / 12), fut[t]
        else:
            fy = floor_y[:, t]
            floor = target / (1 + fy) ** ((MONTHS - t) / 12)
            coming = sum(planned[k] / (1 + fy) ** ((k - t) / 12) for k in range(t + 1, MONTHS) if planned[k])
        before = tsy + fnd + stk
        if t % 12 == 0:
            drift[t // 12] = np.divide(tsy, before, out=np.ones(n), where=before > 0)
        tsy = tsy + actual[t]
        tot = tsy + fnd + stk
        if t % every == 0:
            grow = np.clip(m * (tot - floor + (coming if count else 0.0)), 0, tot)
            fnd, stk = grow * (1 - stock_share), grow * stock_share
            tsy = tot - grow
        if t % 12 == 0:
            jan_share[t // 12] = (fnd + stk) / tot
            jan_value[t // 12] = tot
            acc = np.ones(n)
        if detail:
            path[t] = tot
        rf_ = (1 - stock_share) * X[:, t, 1] + stock_share * X[:, t, 2]
        acc = acc * (1 + rf_)
        tsy = tsy * (1 + (g if safe is None else safe[:, t]))
        fnd = fnd * (1 + X[:, t, 1])
        stk = stk * (1 + X[:, t, 2])
        if t % 12 == 11:
            growth_ret[t // 12] = acc - 1
    v = tsy + fnd + stk
    if detail:
        path[MONTHS] = v
        return v, dict(share=jan_share, value=jan_value, drift=drift, path=path, growth_ret=growth_ret)
    return v, dict(share=jan_share, value=jan_value, drift=drift, growth_ret=growth_ret)


def stats(v, share, target=TARGET, ladder=RESERVE):
    """x = what is left above the buffered reserve in 2033. 'short' = the portfolio cannot even pay for the ladder itself."""
    x = np.maximum(v - target, 0)
    q = np.percentile(x, [2.5, 10, 25, 50, 75, 90, 97.5])
    return {"start_treasury": 1 - float(share[0].mean()), "treasury_2028": 1 - float(np.median(share[1])),
            "x_median": q[3], "x_mean": x.mean(), "x_p10": q[1], "x_p90": q[5], "x_p25": q[2], "x_p75": q[4], "x_p2_5": q[0], "x_p97_5": q[6],
            "p_short": float((v < ladder - 1).mean()), "p_buffer_used": float((v < target - 1).mean()),
            "worst_value": float(v.min()), "value_p1": float(np.percentile(v, 1)), "value_median": float(np.median(v))}


def windows(h):
    sleeves = h[o.NAMES + ["Mkt"]].to_numpy()
    starts = np.arange(len(h) - MONTHS + 1)
    return sleeves[starts[:, None] + np.arange(MONTHS)]


def cosponsor(det, v):
    """What can be said in January 2031. surplus31 = portfolio minus the floor, grown to 2033 dollars at the planning yield."""
    t = (2031 - o.FIRST_YEAR) * 12
    floor31 = TARGET / (1 + Y) ** ((MONTHS - t) / 12)
    s = (det["value"][2031 - o.FIRST_YEAR] - floor31) * (1 + Y) ** 2
    x = np.maximum(v - TARGET, 0)
    ok = s > 5000
    ratio = x[ok] / s[ok]
    q = np.percentile(ratio, [5, 10, 50, 90])
    rows = []
    cuts = np.percentile(s[ok], [0, 20, 40, 60, 80, 100])
    for lo, hi in zip(cuts[:-1], cuts[1:]):
        k = ok & (s >= lo) & (s <= hi)
        rows.append({"surplus_lo": lo, "surplus_hi": hi, "surplus_mid": float(np.median(s[k])), "x_p10": float(np.percentile(x[k], 10)),
                     "x_median": float(np.median(x[k])), "x_p90": float(np.percentile(x[k], 90)),
                     "inside": float(((x[k] >= q[1] * s[k]) & (x[k] <= q[3] * s[k])).mean())})
    return dict(r5=q[0], r10=q[1], r50=q[2], r90=q[3], p_no_surplus=float((~ok).mean())), pd.DataFrame(rows)


def run_all():
    h, info, X, slices = build()
    v, det = cppi(X, detail=True)
    base = stats(v, det["share"])
    tests = []

    def add(group, name, v_, share, note="", target=TARGET, ladder=RESERVE, is_plan=False):
        tests.append({"group": group, "test": name, "plan": is_plan, "note": note, **stats(v_, share, target, ladder)})

    def run(group, name, XX=X, note="", is_plan=False, ladder=RESERVE, **kw):
        v_, d_ = cppi(XX, **kw)
        add(group, name, v_, d_["share"], note, kw.get("target", TARGET), ladder, is_plan)

    # 1. how often the rule is applied
    run("frequency", "Once a year (IPS)", is_plan=True)
    for every, nm in ((6, "Every 6 months"), (3, "Every quarter"), (1, "Every month (old report)")):
        run("frequency", nm, every=every)
    # 2. which index funds
    for sp in (1.0, 0.8, 0.6, 0.5, 0.3, 0.0):
        h2, _, X2, _ = build(sp_share=sp)
        run("funds", f"{sp:.0%} S&P 500 / {1 - sp:.0%} Nasdaq-100", X2, is_plan=abs(sp - SP_SHARE) < 1e-9)
    _, _, X_old, _ = build(sp_share=None)
    run("funds", "Old report funds: 60% S&P 500 / 40% equity-income", X_old, note="not in the IPS")
    v_old_m, d_old_m = cppi(X_old, every=1)
    add("bridge", "Old report option C (monthly, old funds)", v_old_m, d_old_m["share"])
    v_old_a, d_old_a = cppi(X_old)
    add("bridge", "+ rebalance once a year", v_old_a, d_old_a["share"])
    add("bridge", "+ Nasdaq in place of equity-income = IPS plan", v, det["share"], is_plan=True)
    # 3. multiplier
    for m in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0):
        run("multiplier", f"Multiplier {m:g}", m=m, is_plan=m == M)
    # 4. what the safe money is
    run("safe", "Treasuries maturing by 2033, earning 3.5%", is_plan=True)
    _, _, X_it, _ = build(safe_ticker="VFITX")
    run("safe", "Intermediate-Treasury fund (VFITX history)", X_it, safe=X_it[:, :, 0])
    run("safe", "Old three-fund bond mix", safe=X[:, :, 0])
    # 5. the two assumptions behind the 48% start
    run("assumptions", "5% buffer, 2028 deposit counted (needed for 48%)", is_plan=True)
    run("assumptions", "No buffer, deposit counted", target=RESERVE)
    run("assumptions", "10% buffer, deposit counted", target=RESERVE * 1.10)
    run("assumptions", "5% buffer, deposit NOT counted", count=False)
    # 6. other things that could be wrong
    for yy in (0.025, 0.030, 0.035, 0.040, 0.045):
        res = riskfree_reserve(yy)
        run("yield", f"Treasuries earn {yy:.1%} all the way", y=yy, target=res * (1 + BUFFER), ladder=res, is_plan=yy == Y)
    for yy in (0.0, 0.015, 0.023, 0.030, 0.035):
        add("ladder_yield", f"Ladder yield in 2033 turns out {yy:.1%}", v, det["share"], ladder=riskfree_reserve(yy))
    for keep in (0.0, 0.5, 1.0):
        _, _, X3, _ = build(alpha_keep=keep)
        run("stock_edge", f"Stock picks keep {keep:.0%} of their backtested edge", X3, is_plan=keep == config.STOCK_ALPHA_KEEP)
    gone = o.DEPOSITS.copy()
    gone[12] = 0
    run("deposit", "2028 deposit arrives (case timeline)", is_plan=True)
    run("deposit", "2028 deposit never arrives", deposits=gone)

    os.makedirs(OUT, exist_ok=True)
    tests = pd.DataFrame(tests)
    tests.round(5).to_csv(os.path.join(OUT, "tests.csv"), index=False)

    # by scenario
    rows = [{"scenario": "All futures", "probability": 1.0, **base}]
    for (name, spec), (a, b) in zip(config.SCENARIOS.items(), slices):
        rows.append({"scenario": name, "probability": spec[3], **stats(v[a:b], det["share"][:, a:b])})
    pd.DataFrame(rows).round(5).to_csv(os.path.join(OUT, "summary.csv"), index=False)

    # glide path
    gl = []
    for k, yr in enumerate(YEARS):
        tr = 1 - det["share"][k]
        q = np.percentile(tr, [10, 25, 50, 75, 90])
        gl.append({"year": yr, "p10": q[0], "p25": q[1], "median": q[2], "p75": q[3], "p90": q[4], "all_treasury": float((tr > 0.999).mean()),
                   "no_treasury": float((tr < 0.001).mean()),
                   "value_median": float(np.median(det["value"][k]))})
    pd.DataFrame(gl).round(5).to_csv(os.path.join(OUT, "glide.csv"), index=False)

    # real history, every 6-year stretch
    Wh = windows(h)
    vh, dh = cppi(Wh)
    ends = h.index[MONTHS - 1:]
    rep = pd.DataFrame({"start": h.index[:len(vh)].strftime("%Y-%m"), "end": ends.strftime("%Y-%m"), "value_2033": vh, "x": np.maximum(vh - TARGET, 0),
                        "worst_growth_year": dh["growth_ret"].min(0)})
    rep.round(4).to_csv(os.path.join(OUT, "replay.csv"), index=False)

    # worked examples on calendar years of real history
    walk = []
    for label, first in (("Dot-com bust", 1997), ("Financial crisis at the end", 2003), ("2022 bear at the end", 2017), ("Latest full years", 2020)):
        i = int(np.where(h.index.strftime("%Y-%m") == f"{first}-01")[0][0])
        one = h[o.NAMES + ["Mkt"]].to_numpy()[i:i + MONTHS][None]
        vw, dw = cppi(one)
        for k, yr in enumerate(YEARS):
            floor = TARGET / (1 + Y) ** (config.TARGET_YEAR - yr)
            walk.append({"example": label, "market_year": first + k, "plan_year": yr, "value_january": dw["value"][k, 0], "floor": floor,
                         "treasury_share": 1 - dw["share"][k, 0], "growth_return": dw["growth_ret"][k, 0]})
        walk.append({"example": label, "market_year": first + 6, "plan_year": config.TARGET_YEAR, "value_january": vw[0], "floor": TARGET,
                     "treasury_share": np.nan, "growth_return": np.nan})
    pd.DataFrame(walk).round(5).to_csv(os.path.join(OUT, "walkthrough.csv"), index=False)

    # one-year crash test: growth money falls by d in one chosen year, 7% a year otherwise
    crash = []
    for d in (0.20, 0.35, 0.48, 0.60, 0.75):
        for k, yr in ((0, 2027), (2, 2029), (5, 2032)):
            r = np.full((1, MONTHS, 4), 1.07 ** (1 / 12) - 1)
            r[0, 12 * k:12 * k + 12, :] = (1 - d) ** (1 / 12) - 1
            vc, _ = cppi(r)
            crash.append({"fall": d, "year": yr, "value_2033": vc[0], "x": max(vc[0] - TARGET, 0), "covers_ladder": bool(vc[0] >= RESERVE - 1)})
    pd.DataFrame(crash).round(2).to_csv(os.path.join(OUT, "crash.csv"), index=False)

    cs, cs_rows = cosponsor(det, v)
    cs_rows.round(4).to_csv(os.path.join(OUT, "cosponsor.csv"), index=False)

    # does the Treasury share move the way the IPS says?
    s28 = 1 - det["share"][1]
    rose_2028 = float((s28 > 1 - det["share"][0] + 1e-9).mean())
    gr = det["growth_ret"][1:5]                                     # years 2028-2031
    change = (1 - det["share"][2:6]) - det["drift"][2:6]            # the January trade: + = bought Treasuries
    ndx = nasdaq_monthly(h.index)
    p = nasdaq_prices()
    both = pd.concat([monthly(p["QQQ"]), monthly(p["NDX"])], axis=1, sort=True).dropna()
    fund = h["Funds"]
    facts = {"rose_2028": rose_2028, "bought_after_loss": float((change[gr < 0] > 1e-9).mean()),
             "sold_after_big_gain": float((change[gr > 0.08] < -1e-9).mean()),
             "funds_cagr": float(np.prod(1 + fund) ** (12 / len(fund)) - 1), "funds_vol": float(fund.std() * np.sqrt(12)),
             "ndx_cagr": float(np.prod(1 + ndx) ** (12 / len(ndx)) - 1), "ndx_vol": float(ndx.std() * np.sqrt(12)),
             "sp_cagr": float(np.prod(1 + h["Mkt"]) ** (12 / len(h)) - 1), "sp_vol": float(h["Mkt"].std() * np.sqrt(12)),
             "splice_gap": float((both.iloc[:, 0] - both.iloc[:, 1]).mean() * 12), "beta_funds": info["beta_f"], "beta_stocks": info["beta_s"],
             "alpha_stocks": info["alpha"], "stock_live_months": info["live_months"], "hist_first": h.index[0].strftime("%b %Y"),
             "hist_last": h.index[-1].strftime("%b %Y"), "windows": len(vh), "replay_short": float((vh < RESERVE - 1).mean()),
             "replay_worst": float(vh.min()), "replay_median_x": float(np.median(np.maximum(vh - TARGET, 0))),
             "worst_growth_year": float(dh["growth_ret"].min()), "cs_r5": cs["r5"], "cs_r10": cs["r10"], "cs_r50": cs["r50"], "cs_r90": cs["r90"],
             "cs_p_no_surplus": cs["p_no_surplus"]}
    pd.Series(facts).to_csv(os.path.join(OUT, "facts.csv"), header=["value"])
    return {"h": h, "info": info, "X": X, "slices": slices, "v": v, "det": det, "base": base, "tests": tests, "facts": facts}


def run_paths():
    """Only the plan's own monthly value paths, for the charts."""
    _, _, X, _ = build()
    v, det = cppi(X, detail=True)
    return {"v": v, "det": det}


if __name__ == "__main__":
    R = run_all()
    pd.set_option("display.width", 250)
    cols = ["group", "test", "start_treasury", "treasury_2028", "x_median", "x_p10", "x_p90", "p_short", "p_buffer_used", "worst_value"]
    print(R["tests"][cols].round(4).to_string(index=False))
    for k, val in R["facts"].items():
        print(f"{k:22} {val}")
    for f in ("glide", "summary", "cosponsor", "crash", "walkthrough"):
        print("\n" + f)
        print(pd.read_csv(os.path.join(OUT, f + ".csv")).round(3).to_string(index=False))
