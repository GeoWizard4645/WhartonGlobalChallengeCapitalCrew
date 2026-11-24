# Recomputes the stock-strategy backtest data that the stock charts and PDF pages are drawn from.
# Run after `.venv/bin/python -m quant.run` (needs the data cache, about 6 minutes):   .venv/bin/python stock_data.py
# Writes output/stock/: monthly_returns.csv, risk_stats.csv, factor_loadings.csv, trading_costs.csv, mf_ablations.csv, comps_results.csv
import json
import logging
import os

import numpy as np
import pandas as pd

from quant import run as R
from quant import settings
from quant.backtest import metrics, stats
from quant.shelved import trading_comps as tc
from quant.strategies import magic_formula as mf
from quant.strategies import momentum_mf as mm
from quant.strategies import quality_momentum as qm

OUT = os.path.join(str(settings.OUTPUT), "stock")
CODE = {"qm": "Quality momentum", "mf": "Magic Formula", "mm": "Momentum + Magic Formula", "mix": "50/50 momentum + Magic Formula"}
TRAIN_END, TEST_START = R.TRAIN_END, R.TEST_START


def build_series(ctx, ch, end):
    """Monthly net returns of every version, each from its own start; rf and SPY included."""
    qs, ms, mms = qm.first_signal_date(ctx), mf.common_start(ctx), mm.first_signal_date(ctx)
    s = {}
    s["qm"] = qm.monthly_returns(ch["quality_momentum"], ctx=ctx, start=qs, end=end)
    s["qm_doc"] = qm.monthly_returns(dict(qm.DOC_DEFAULT), ctx=ctx, start=qs, end=end)
    s["mf"] = mf.monthly_returns(ctx, ch["magic_formula"], ms, end)
    s["mf_doc"] = mf.monthly_returns(ctx, dict(mf.DOC_DEFAULT), ms, end)
    s["mm"] = mm.monthly_returns(ch["momentum_mf"], ctx=ctx, start=mms, end=end)
    both = pd.concat([s["qm"], s["mf"]], axis=1).dropna()
    s["mix"] = both.mean(axis=1)
    s["ew"] = R.ew_benchmark(ctx, qs, end, ("Financials", "Real Estate"))
    s["spy"] = R.spy_monthly(ctx)
    s["rf"] = R.monthly_rf(ctx)
    s["comps"] = tc.monthly_returns(tc.V1_CHOSEN, ctx=ctx, end=end)
    s["comps_doc"] = tc.monthly_returns(tc.DOC_DEFAULT, ctx=ctx, end=end)
    for k, x in s.items():                      # one row per calendar month, nothing after the last complete month
        x = x.copy()
        x.index = pd.to_datetime(x.index).to_period("M")
        s[k] = x[~x.index.duplicated(keep="last")]
    df = pd.DataFrame(s)
    df = df.loc[:pd.Period(end, "M")]
    df.index = df.index.to_timestamp(how="end").normalize()
    return df


def risk_and_factors(df, factors):
    rows, frows = [], []
    rf = df["rf"]
    common = df[["qm", "mf", "mm", "mix", "spy"]].dropna().index
    wins = {"full": (common[0], None), "train": (common[0], TRAIN_END), "test": (TEST_START, None)}
    for k in ["qm", "mf", "mm", "mix"]:
        for w, (a, b) in wins.items():
            r, sp, f = df.loc[a:b, k].dropna(), df.loc[a:b, "spy"].dropna(), rf.loc[a:b]
            r = r.loc[r.index.intersection(sp.index)]
            sp = sp.loc[r.index]
            up, down = metrics.capture_ratios(r, sp)
            row = dict(strategy=CODE[k], window=w, months=len(r), beta=metrics.beta(r, sp, f.reindex(r.index).fillna(0)),
                       tracking_error=metrics.tracking_error(r, sp, 12), info_ratio=metrics.information_ratio(r, sp, 12),
                       hit_rate=metrics.hit_rate(r, sp), up_capture=up, down_capture=down,
                       sortino=metrics.sortino(r, f.reindex(r.index).fillna(0), 12), calmar=metrics.calmar(r, 12),
                       skew=float(r.skew()), best_month=float(r.max()), worst_month=float(r.min()),
                       pct_up_months=float((r > 0).mean()))
            if w == "full":
                for h in (12, 36):
                    hr = metrics.horizon_report(r, sp, h, B=1000)
                    row.update({f"p_beat_{h}m": hr["p_beat"], f"p_beat_{h}m_lo": hr["p_beat_ci"][0], f"p_beat_{h}m_hi": hr["p_beat_ci"][1],
                                f"p_loss_{h}m": hr["p_loss"], f"median_excess_{h}m": hr["median_excess"],
                                f"worst_excess_{h}m": hr["worst_excess"], f"best_excess_{h}m": hr["best_excess"]})
            rows.append(row)
            x = r - R._align_rf(r, rf)
            try:
                reg = stats.factor_regression(x, factors, model="ff5mom", lags=4)
                frows.append(dict(strategy=CODE[k], window=w, n=reg["n"], alpha_ann=reg["alpha_ann"], alpha_se=reg["alpha_ann_se"], alpha_t=reg["t_alpha"],
                                  r2=reg["r2"], **{f"b_{n}": v for n, v in reg["loadings"].items()}, **{f"t_{n}": v for n, v in reg["t_loadings"].items()}))
            except Exception as e:
                print("factor regression failed", k, w, e)
    return pd.DataFrame(rows), pd.DataFrame(frows)


def trading_costs(ctx, ch, end):
    qs, ms, mms = qm.first_signal_date(ctx), mf.common_start(ctx), mm.first_signal_date(ctx)
    runs = {
        "qm": lambda c: qm.backtest(ctx, ch["quality_momentum"], qs, end, c, store_weights=False),
        "mf": lambda c: mf.backtest(ctx, ch["magic_formula"], ms, end, c, store_weights=False),
        "mm": lambda c: mm.backtest(ctx, ch["momentum_mf"], mms, end, c, store_weights=False),
    }
    rows = []
    rf = R.monthly_rf(ctx)
    for k, fn in runs.items():
        for c in (0, 10, 25, 50):
            res = fn(float(c))
            m = res.monthly()
            m.index = pd.to_datetime(m.index).to_period("M").to_timestamp(how="end").normalize()
            m = m.loc[ms:end]
            d = res.daily
            yrs = len(d) / 252
            rows.append(dict(strategy=CODE[k], cost_bps=c, cagr=metrics.cagr(m, 12), sharpe=metrics.sharpe(m, R._align_rf(m, rf), 12),
                             avg_holdings=float(d["n_holdings"].mean()), avg_exposure=float(d["exposure"].mean()),
                             turnover_per_year=float(d["turnover"].sum() / yrs), cost_drag_per_year=float(d["cost"].sum() / yrs)))
    return pd.DataFrame(rows)


def mf_ablations(ctx, ch, end, rf, factors):
    ms = mf.common_start(ctx)
    base = dict(ch["magic_formula"])
    rows = []
    cases = {"selected settings": {}, **mf.ABLATIONS}
    for name, ov in cases.items():
        try:
            r = mf.monthly_returns(ctx, {**base, **ov}, ms, end).dropna()
        except Exception as e:
            print("ablation failed", name, e)
            continue
        for w, (a, b) in {"train": (None, R.TRAIN_END), "test": (R.TEST_START, end)}.items():
            s = R.window_stats(r, rf, factors, a or ms, b)
            rows.append(dict(case=name, window=w, cagr=s.get("cagr"), sharpe=s.get("sharpe"), max_drawdown=s.get("max_drawdown")))
    return pd.DataFrame(rows)


def comps_results(df, rf, factors):
    rows = []
    for k, label in [("comps", "chosen (theta 10%, caps 40/35, no size filter)"), ("comps_doc", "team doc rules (theta 15%, size filter on)")]:
        r = df[k].dropna()
        for w, (a, b) in {"train": (None, R.TRAIN_END), "test": (R.TEST_START, None), "full": (None, None)}.items():
            s = R.window_stats(r, rf, factors, a or r.index[0], b)
            rows.append(dict(version=label, window=w, **s))
    return pd.DataFrame(rows)


def main():
    logging.basicConfig(level=logging.WARNING)
    from quant.data import factors as fm
    from quant.data.context import get_context
    os.makedirs(OUT, exist_ok=True)
    ctx = get_context()
    end = R.last_complete_month_end(ctx)
    ch = json.loads(R.PARAMS_FILE.read_text())
    rf = R.monthly_rf(ctx)
    factors = fm.ff_factors_for_regression("M")
    df = build_series(ctx, ch, end)
    df.round(6).rename_axis("month").to_csv(os.path.join(OUT, "monthly_returns.csv"))
    print("series", df.shape, df.index[0].date(), df.index[-1].date(), flush=True)
    rs, fr = risk_and_factors(df, factors)
    rs.round(4).to_csv(os.path.join(OUT, "risk_stats.csv"), index=False)
    fr.round(4).to_csv(os.path.join(OUT, "factor_loadings.csv"), index=False)
    print("risk + factors done", flush=True)
    trading_costs(ctx, ch, end).round(4).to_csv(os.path.join(OUT, "trading_costs.csv"), index=False)
    print("costs done", flush=True)
    comps_results(df, rf, factors).round(4).to_csv(os.path.join(OUT, "comps_results.csv"), index=False)
    mf_ablations(ctx, ch, end, rf, factors).round(4).to_csv(os.path.join(OUT, "mf_ablations.csv"), index=False)
    print("done")


if __name__ == "__main__":
    main()
