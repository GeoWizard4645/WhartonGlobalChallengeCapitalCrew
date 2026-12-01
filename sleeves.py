# Backtests that decide exactly what each sleeve holds, before and after 2033, for the plan in the submitted IPS.
#   1. Index funds: the real ETFs against each other, and Nasdaq-100 against Nasdaq Composite inside the plan.
#   2. Safe money 2027-2032: a Treasury note maturing by 2033 against Treasury funds and bills, with real yield movements.
#   3. Reserve 2033-2042: the ladder against funds, replayed on every ten-year stretch of history.
#   4. The actual Treasury securities, from the U.S. Treasury's own records.
# Run: .venv/bin/python sleeves.py   (about 1 minute; downloads missing data once)   then   .venv/bin/python sleeves_report.py
# Writes output/sleeves/*.csv
import os

import numpy as np
import pandas as pd

import config
import ips_plan as ip
import optimize as o

OUT = os.path.join(o.OUT, "sleeves")
ETFS = {"VOO": "VOO", "IVV": "IVV", "SPY": "SPY", "VFINX": "VFINX", "QQQ": "QQQ", "QQQM": "QQQM", "ONEQ": "ONEQ", "IXIC": "^IXIC", "IBTM": "IBTM", "IEF": "IEF",
        "VFITX": "VFITX", "VBMFX": "VBMFX"}
# annual expense ratios in percent, as Yahoo Finance reported them on 28 November 2026 (check each fund's prospectus)
FEES = {"VOO": 0.03, "IVV": 0.03, "SPY": 0.0945, "VFINX": 0.14, "QQQ": 0.18, "QQQM": 0.15, "ONEQ": 0.21, "IBTM": 0.07, "IEF": 0.15}
YIELD_IDS = ["DGS3MO", "DGS1", "DGS2", "DGS3", "DGS5", "DGS7", "DGS10"]
SP_SHARE = ip.SP_SHARE
NOTE_CUSIP, NOTE_COUPON = "91282CFV8", 0.04125          # Treasury note 4.125% due 15 Nov 2032
NOTE_PICK, NOTE_IDLE = "Treasury note due Nov 2032", "Same note, interest left as cash"
# payment year -> the regular Treasury note or bond that matures in the year before it
LADDER = {2034: "91282CJJ1", 2035: "91282CLW9", 2036: "91282CPJ4", 2037: "91282CRF0", 2038: "912810PU6",
          2039: "912810PX0", 2040: "912810QD3", 2041: "912810QL5", 2042: "912810QT8"}
FACE_STEP = 1000                                       # face value is bought in $1,000 steps (rounded up)


# ---------- data ----------

def prices(name):
    path = os.path.join(config.DATA_DIR, name + ".csv")
    if not os.path.exists(path):
        import yfinance as yf
        s = yf.Ticker(ETFS[name]).history(period="max", interval="1d", auto_adjust=True)["Close"].dropna()
        s.index = s.index.strftime("%Y-%m-%d")
        s.rename("close").rename_axis("date").to_csv(path)
    return pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]


def month_returns(name, end):
    s = prices(name).loc[:end]
    m = s.resample("ME").last()
    first_full = s.index[0].day <= 4
    r = m.pct_change()
    return r.iloc[(1 if first_full else 2):].dropna()


def yields():
    """Month-end U.S. Treasury constant-maturity yields from FRED, as decimals."""
    path = os.path.join(config.DATA_DIR, "treasury_yields.csv")
    if not os.path.exists(path):
        import io

        import requests
        cols = {}
        for s in YIELD_IDS:
            txt = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}", timeout=60).text
            d = pd.read_csv(io.StringIO(txt), index_col=0, parse_dates=True, na_values=".")
            cols[s] = d.iloc[:, 0]
        pd.concat(cols, axis=1, sort=True).loc["1990-01-01":].dropna(how="all").rename_axis("date").to_csv(path)
    return pd.read_csv(path, index_col=0, parse_dates=True) / 100


def treasury_securities():
    """Notes, bonds and principal STRIPS maturing 2032-2041, from the Treasury's Fiscal Data service."""
    path = os.path.join(config.DATA_DIR, "treasury_securities.csv")
    if not os.path.exists(path):
        import requests
        root = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
        a = requests.get(root + "v1/accounting/od/auctions_query", timeout=90, params={
            "filter": "maturity_date:gte:2032-01-01,maturity_date:lte:2041-12-31,security_type:in:(Note,Bond)",
            "fields": "cusip,security_type,int_rate,maturity_date,issue_date,inflation_index_security,floating_rate", "page[size]": "1000"}).json()["data"]
        a = pd.DataFrame(a)
        a = a[(a.inflation_index_security != "Yes") & (a.floating_rate != "Yes")].sort_values("issue_date").drop_duplicates("cusip")
        rec = requests.get(root + "v1/debt/mspd/mspd_table_5", params={"sort": "-record_date", "page[size]": "1"}, timeout=90).json()["data"][0]["record_date"]
        s = pd.DataFrame(requests.get(root + "v1/debt/mspd/mspd_table_5", params={"filter": f"record_date:eq:{rec}", "page[size]": "2000"}, timeout=90).json()["data"])
        s = s[["security_class2_desc", "cusip"]].rename(columns={"security_class2_desc": "note", "cusip": "principal_strip_cusip"})
        a = a.merge(s, how="left", left_on="cusip", right_on="note").drop(columns=["note", "inflation_index_security", "floating_rate"])
        a["strip_record_date"] = rec
        a.sort_values(["maturity_date", "issue_date"]).to_csv(path, index=False)
    return pd.read_csv(path)


# ---------- 1. index funds ----------

def fund_table(names, start, end, base):
    r = pd.concat({n: month_returns(n, end) for n in names}, axis=1, sort=True).dropna()
    r = r.loc[start:]
    rows = []
    for n in names:
        x = r[n]
        g = (1 + x).cumprod()
        rows.append({"fund": n, "from": r.index[0].strftime("%b %Y"), "to": r.index[-1].strftime("%b %Y"), "months": len(x), "cagr": g.iloc[-1] ** (12 / len(x)) - 1,
                     "vol": x.std() * np.sqrt(12), "max_drop": (g / np.maximum(g.cummax(), 1) - 1).min(), "fee": FEES.get(n),
                     "gap_vs_base": (g.iloc[-1] ** (12 / len(x))) - ((1 + r[base]).prod() ** (12 / len(x))),
                     "tracking_error": (x - r[base]).std() * np.sqrt(12), "corr": x.corr(r[base]), "base": base})
    return pd.DataFrame(rows)


def nasdaq_composite(index):
    """ONEQ (dividends reinvested) from November 2003, the Composite index (price only) before that."""
    etf = ip.monthly(prices("ONEQ"))
    idx = ip.monthly(prices("IXIC"))
    r = etf.reindex(index)
    r = r.where(r.index >= "2003-11-01", idx.reindex(index))
    assert r.notna().all()
    return r


def plan_with_funds(funds_returns):
    """The IPS plan with a given monthly return series for the index-fund sleeve (same random draws as ips_plan.py)."""
    rng = np.random.default_rng(config.SEED)
    h = o.load_history()
    h["Funds"] = funds_returns(h)
    h, info = o.fill_stocks(h, rng)
    X, _, _ = o.simulate_returns(h, info, rng)
    v, det = ip.cppi(X)
    vh, dh = ip.cppi(ip.windows(h))
    f = h["Funds"]
    g = (1 + f).cumprod()
    return {**ip.stats(v, det["share"]), "replay_short": float((vh < ip.RESERVE - 1).mean()), "replay_worst": float(vh.min()),
            "funds_cagr": g.iloc[-1] ** (12 / len(f)) - 1, "funds_vol": f.std() * np.sqrt(12), "funds_drop": (g / np.maximum(g.cummax(), 1) - 1).min()}


def nasdaq_choice():
    rows = []
    for label, series in (("Nasdaq-100", ip.nasdaq_monthly), ("Nasdaq Composite", nasdaq_composite)):
        for sp in (1.0, 0.8, 0.6, 0.5, 0.4, 0.2, 0.0):
            rows.append({"nasdaq": label, "sp_share": sp, **plan_with_funds(lambda h, s=sp, f=series: s * h["Mkt"] + (1 - s) * f(h.index))})
    return pd.DataFrame(rows)


# ---------- 2. safe money before 2033 ----------

def par_price(coupon, y, maturity):
    """Price per $1 of a semiannual par bond with the given coupon, `maturity` years left, at yield y."""
    y = np.maximum(y, 1e-6)
    disc = (1 + y / 2) ** (-2 * maturity)
    return coupon / y * (1 - disc) + disc


def fund_return(y0, y1, maturity):
    """One month of a fund that keeps a constant maturity: a month of interest plus the price change from the yield move."""
    return y0 / 12 + par_price(y0, y1, maturity) - 1


def zero_returns(y, t_left):
    """y (..., months+1) yields at each month start, t_left years to maturity at each month start."""
    price = (1 + y) ** -t_left
    return price[..., 1:] / price[..., :-1] - 1


def note_returns(level, coupon, reinvest=True):
    """Monthly returns of a six-year semiannual Treasury note that matures at the end. level (..., months+1) is the yield each month.
    reinvest=True: interest waits as cash until the next January and then buys more of the same note. False: it stays cash."""
    level = np.asarray(level, float)
    n = level.shape[-1] - 1
    units, cash = np.ones(level.shape[:-1]), np.zeros(level.shape[:-1])
    value = np.empty(level.shape)
    for m in range(n + 1):
        y = level[..., m]
        price = np.zeros(level.shape[:-1])
        for due in range(6, n + 1, 6):
            if due > m:
                price = price + (coupon / 2 + (due == n)) / (1 + y / 2) ** ((due - m) / 6)
        if m and m % 6 == 0:
            cash = cash + units * (coupon / 2 + (m == n))
        if reinvest and m and m % 12 == 0 and m < n:
            units, cash = units + cash / price, cash * 0
        value[..., m] = units * price + cash
    return value[..., 1:] / value[..., :-1] - 1


def note_ladder(sec, step=FACE_STEP):
    """Face value to buy of each note or bond in January 2033, worked back from the last payment, so that
    the interest from later bonds plus the maturing bond gives at least $50,000 in the year before each payment."""
    rows, later = [], []
    for year in sorted(LADDER, reverse=True):
        r = sec[sec.cusip == LADDER[year]].iloc[0]
        coupon, mat = float(r["int_rate"]) / 100, pd.Timestamp(r["maturity_date"])
        assert mat.year == year - 1, (year, mat)
        from_later = sum(f * c / 2 * 2 for f, c in later)                # every longer bond pays two coupons that year
        own = 1 + coupon / 2 * (2 if mat.month > 6 else 1)
        face = (config.PAYMENT - from_later) / own
        if step:
            face = np.ceil(face / step - 1e-9) * step
        later.append((face, coupon))
        rows.append({"payment_year": year, "cusip": r["cusip"], "kind": r["security_type"], "coupon": coupon, "maturity": mat,
                     "face": face, "from_later": from_later, "cash_for_payment": from_later + face * own})
    return pd.DataFrame(rows[::-1])


def note_ladder_cost(ladder, curve):
    """Cost in January 2033 (first $50,000 included) of the ladder's cash flows at a flat yield or a Treasury curve {years: yield}."""
    start, total = pd.Timestamp("2033-01-01"), float(config.PAYMENT)
    for r in ladder.itertuples():
        due = r.maturity
        while due > start:
            t = (due - start).days / 365.25
            rate = curve if np.isscalar(curve) else np.interp(t, sorted(curve), [curve[k] for k in sorted(curve)])
            total += (r.face * r.coupon / 2 + (r.face if due == r.maturity else 0)) / (1 + rate) ** t
            due -= pd.DateOffset(months=6)
    return float(total)


def mc_draws():
    """Rebuild the month picked for every simulated month (same random stream as the plan), so yields move with the same months as stocks."""
    h, info, X, _ = ip.build()
    rng = np.random.default_rng(config.SEED)
    h2 = o.load_history()
    h2["Funds"] = SP_SHARE * h2["Mkt"] + (1 - SP_SHARE) * ip.nasdaq_monthly(h2.index)
    o.fill_stocks(h2, rng)
    blocks = -(-o.MONTHS // config.BLOCK_MONTHS)
    parts = []
    for n in o.draw_counts():
        starts = rng.integers(0, len(h), size=(n, blocks))
        parts.append(((starts[:, :, None] + np.arange(config.BLOCK_MONTHS)) % len(h)).reshape(n, -1)[:, :o.MONTHS])
    idx = np.concatenate(parts)
    # proof that these are the same months: the simulated market return must equal scenario mean + multiplier x (that month - average)
    mk = h["Mkt"].to_numpy()
    dm = (mk - mk.mean())[idx]
    resid = X[:, :, 3] - dm * np.array([s[2] for s in config.SCENARIOS.values()]).repeat(o.draw_counts())[:, None]
    assert float(resid.std(axis=1).max()) < 1e-6, "yield months are not aligned with the simulated market months"
    return h, X, idx


def safe_money():
    h, X, idx = mc_draws()
    y = yields().resample("ME").last().ffill()
    dy = y.diff().reindex(h.index)
    assert dy[["DGS3MO", "DGS5", "DGS10"]].notna().all().all()
    Y = config.PLANNING_YIELD

    def path(col):
        d = (dy[col] - dy[col].mean()).to_numpy()[idx]                   # no built-in drift up or down: only the wiggles
        lv = np.concatenate([np.zeros((len(idx), 1)), np.cumsum(d, axis=1)], axis=1)
        return np.maximum(Y + lv, 0.001)

    y5, y10, y3m = path("DGS5"), path("DGS10"), path("DGS3MO")
    t_left = (o.MONTHS - np.arange(o.MONTHS + 1)) / 12
    zero = zero_returns(y5, t_left)
    options = {
        NOTE_PICK: note_returns(y5, NOTE_COUPON),
        NOTE_IDLE: note_returns(y5, NOTE_COUPON, reinvest=False),
        "iBonds Dec 2032 ETF (IBTM)": zero - FEES["IBTM"] / 100 / 12,
        "3-month Treasury bills, rolled": y3m[:, :-1] / 12,
        "Intermediate Treasury fund (about 5 years)": fund_return(y5[:, :-1], y5[:, 1:], 5.0),
        "7-10 year Treasury fund (like IEF)": fund_return(y10[:, :-1], y10[:, 1:], 8.5),
    }
    rows = []
    ideal_v, ideal = ip.cppi(X)
    rows.append({"option": "Model ideal: a steady 3.5%", **ip.stats(ideal_v, ideal["share"]), "safe_p1": (1 + Y) ** 6 - 1, "safe_p99": (1 + Y) ** 6 - 1})
    for name, r in options.items():
        v, det = ip.cppi(X, safe=r)
        total = np.prod(1 + r, axis=1) - 1                              # six years of safe money left untouched
        rows.append({"option": name, **ip.stats(v, det["share"]), "safe_p1": np.percentile(total, 1), "safe_p99": np.percentile(total, 99)})
    mc = pd.DataFrame(rows)

    # which yield the floor is discounted at, with the real price moves of the note
    ladder = note_ladder(treasury_securities())
    need = note_ladder_cost(ladder, Y)                               # what the note ladder itself costs at 3.5%
    today = float(yields().dropna()["DGS5"].iloc[-1] + yields().dropna()["DGS7"].iloc[-1]) / 2
    y_today = np.maximum(y5 - Y + today, 0.001)
    frows = []
    for start_label, level in (("Yields start at 3.5%", y5), (f"Yields start near today's {today:.1%}", y_today)):
        r, idle = note_returns(level, NOTE_COUPON), note_returns(level, NOTE_COUPON, reinvest=False)
        for rule, fy in (("Always 3.5%", None), ("Today's market yield to 2033", level[:, :-1]), ("The lower of 3.5% and the market yield", np.minimum(level[:, :-1], Y))):
            v, det = ip.cppi(X, safe=r, floor_y=fy)
            vi, _ = ip.cppi(X, safe=idle, floor_y=fy)
            frows.append({"start": start_label, "floor_rule": rule, **ip.stats(v, det["share"]), "p_below_ladder": float((v < need).mean()),
                          "p_short_idle": float((vi < ip.RESERVE - 1).mean()), "p_below_ladder_idle": float((vi < need).mean())})
    floors = pd.DataFrame(frows)

    # real history: what each choice delivered over six years against the yield you could lock on the first day
    yy = y.loc[h.index[0] - pd.offsets.MonthEnd(1):h.index[-1]]
    n = len(yy) - o.MONTHS
    hist = {}
    vfitx = month_returns("VFITX", h.index[-1]).reindex(yy.index)
    for s in range(n):
        w = yy.iloc[s:s + o.MONTHS + 1]
        y6 = (w["DGS5"].iloc[0] + w["DGS7"].iloc[0]) / 2
        promise = (1 + y6) ** 6
        path = ((w["DGS5"] + w["DGS7"]) / 2).to_numpy()
        res = {NOTE_PICK: np.prod(1 + note_returns(path, y6)),          # bought at face: coupon equals the day-one yield
               "3-month Treasury bills, rolled": np.prod(1 + w["DGS3MO"].to_numpy()[:-1] / 12),
               "Intermediate Treasury fund (VFITX, actual)": np.prod(1 + vfitx.iloc[s + 1:s + o.MONTHS + 1].to_numpy()),
               "7-10 year Treasury fund (from yields)": np.prod(1 + fund_return(w["DGS10"].to_numpy()[:-1], w["DGS10"].to_numpy()[1:], 8.5))}
        for k, v_ in res.items():
            hist.setdefault(k, []).append((v_ / promise - 1, w.index[-1]))
    hrows, series = [], {}
    for k, vals in hist.items():
        miss = np.array([m for m, _ in vals])
        series[k] = pd.Series(miss, index=[d for _, d in vals])
        hrows.append({"option": k, "windows": len(miss), "worst_miss": miss.min(), "median_miss": float(np.median(miss)), "best_miss": miss.max(),
                      "share_short_by_2pct": float((miss < -0.02).mean())})
    return mc, floors, pd.DataFrame(hrows), pd.DataFrame(series)


# ---------- 3. the reserve after 2033 ----------

def ladder_cost(curve):
    """Cost of ten $50k payments (first one now) at a Treasury curve {years: yield}. Constant-maturity yields stand in for zero-coupon yields."""
    yrs = np.array(sorted(curve))
    vals = np.array([curve[k] for k in yrs])
    rates = np.interp(np.arange(1, config.N_PAYMENTS), yrs, vals)
    return config.PAYMENT * (1 + float(((1 + rates) ** -np.arange(1, config.N_PAYMENTS)).sum()))


def curve_at(row):
    return {1: row["DGS1"], 2: row["DGS2"], 3: row["DGS3"], 5: row["DGS5"], 7: row["DGS7"], 10: row["DGS10"]}


def after_2033():
    """Give each choice exactly what the ladder cost on that day, then make the ten payments through real history."""
    h = o.load_history()
    y = yields().resample("ME").last().ffill()
    months = (config.N_PAYMENTS - 1) * 12
    fit, agg, sp = (month_returns(n, h.index[-1]).reindex(h.index) for n in ("VFITX", "VBMFX", "VFINX"))
    bills = y["DGS3MO"].shift(1).reindex(h.index) / 12
    choices = {"3-month Treasury bills": bills, "Intermediate Treasury fund (VFITX)": fit, "Total bond market fund (VBMFX)": agg,
               "80% bond fund / 20% S&P 500": 0.8 * agg + 0.2 * sp, "S&P 500 fund": sp}
    start_dates = [h.index[0] - pd.offsets.MonthEnd(1)] + list(h.index)
    rows = {k: [] for k in choices}
    ladder = note_ladder(treasury_securities())
    extra = note_ladder_cost(ladder, config.PLANNING_YIELD) / ip.RESERVE   # early cash and $1,000 steps cost a little more
    costs = []
    for s in range(len(h) - months + 1):
        cost = ladder_cost(curve_at(y.loc[start_dates[s]])) * extra
        costs.append(cost)
        for k, r in choices.items():
            bal, missing = cost, 0.0
            rr = r.to_numpy()[s:s + months]
            for year in range(config.N_PAYMENTS):
                paid = min(bal, config.PAYMENT)
                missing += config.PAYMENT - paid
                bal -= paid
                if year < config.N_PAYMENTS - 1:
                    bal *= np.prod(1 + rr[12 * year:12 * year + 12])
            rows[k].append((missing, bal))
    out = [{"choice": "Treasury ladder held to maturity", "windows": len(costs), "all_paid": 1.0, "worst_missing": 0.0,
            "median_left": float((ladder.cash_for_payment - config.PAYMENT).sum()), "by_construction": True}]
    for k, v in rows.items():
        miss = np.array([m for m, _ in v])
        left = np.array([b for _, b in v])
        out.append({"choice": k, "windows": len(miss), "all_paid": float((miss < 1).mean()), "worst_missing": float(miss.max()), "median_left": float(np.median(left)),
                    "by_construction": False})
    last = yields().dropna().iloc[-1]
    meta = {"first_start": start_dates[0].strftime("%b %Y"), "last_start": start_dates[len(costs) - 1].strftime("%b %Y"), "cost_min": min(costs), "cost_max": max(costs),
            "cost_today": note_ladder_cost(ladder, curve_at(last)), "extra": extra, "yield_date": str(yields().dropna().index[-1].date()), "y5": last["DGS5"], "y7": last["DGS7"], "y10": last["DGS10"]}
    return pd.DataFrame(out), meta


def main():
    os.makedirs(OUT, exist_ok=True)
    end = o.load_history().index[-1]                      # last complete month of the plan's data
    save = lambda d, n: d.round(6).to_csv(os.path.join(OUT, n + ".csv"), index=False)
    sp_long = fund_table(["IVV", "SPY", "VFINX"], "2000-06-01", end, "IVV")
    sp_voo = fund_table(["VOO", "IVV", "SPY", "VFINX"], "2010-10-01", end, "VOO")
    nd_long = fund_table(["QQQ", "ONEQ"], "2003-11-01", end, "QQQ")
    nd_new = fund_table(["QQQM", "QQQ", "ONEQ"], "2020-11-01", end, "QQQ")
    funds = pd.concat([sp_voo.assign(test="sp_since_2010"), sp_long.assign(test="sp_since_2000"), nd_new.assign(test="ndq_since_2020"), nd_long.assign(test="ndq_since_2003")])
    save(funds, "fund_candidates")
    print(funds.round(4).to_string(index=False), flush=True)
    nc = nasdaq_choice()
    save(nc, "nasdaq_choice")
    print(nc[["nasdaq", "sp_share", "x_median", "x_p10", "x_p90", "p_short", "replay_short", "replay_worst", "funds_cagr", "funds_vol", "funds_drop"]].round(4).to_string(index=False), flush=True)
    mc, floors, hs, series = safe_money()
    save(mc, "safe_money_sim")
    save(floors, "floor_rules")
    print(floors[["start", "floor_rule", "start_treasury", "treasury_2028", "x_median", "x_p10", "x_p90", "p_short", "p_buffer_used"]].round(4).to_string(index=False))
    save(hs, "safe_money_history")
    series.round(6).rename_axis("window_end").to_csv(os.path.join(OUT, "safe_money_history_series.csv"))
    print(mc[["option", "x_median", "x_p10", "x_p90", "p_short", "p_buffer_used", "safe_p1", "safe_p99"]].round(4).to_string(index=False))
    print(hs.round(4).to_string(index=False), flush=True)
    post, meta = after_2033()
    save(post, "after_2033")
    pd.Series(meta).to_csv(os.path.join(OUT, "after_2033_meta.csv"), header=["value"])
    print(post.round(4).to_string(index=False))
    print(meta)
    sec = treasury_securities()
    print(sec[sec.maturity_date.str[5:] == "11-15"].to_string(index=False))


if __name__ == "__main__":
    main()
