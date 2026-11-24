# The stock-strategy part of the team PDF (sections 15-22 and charts 13-28). Called by report.py; reads the CSVs from quant.run and stock_data.py.
import os

import numpy as np
import pandas as pd

import stock_charts as sc

TEAM = os.path.join(sc.OUT, "team")
NM = {"quality_momentum": "Quality momentum", "magic_formula": "Magic Formula", "momentum_mf": "Momentum + Magic Formula"}
P1 = lambda x, d=1: f"{x:.{d}f}%"


def load():
    d = sc.load()
    m, cw = d["m"], d["cw"]
    d["fin"] = {k: float(sc.cum(m.loc[cw, k]).iloc[-1]) for k in ("qm", "mf", "mm", "mix", "ew", "spy")}
    d["fin22"] = {k: float(sc.cum(m.loc[cw, k]).loc[:"2022-12-31"].iloc[-1]) for k in ("qm", "mf", "mm", "mix", "ew", "spy")}
    d["dd"] = {k: sc.dd(m.loc[cw, k]) for k in ("qm", "mf", "mm", "mix", "spy")}
    d["yr"] = {k: (1 + m.loc[cw, k]).groupby(m.loc[cw].index.year).prod() - 1 for k in ("qm", "mf", "mm", "mix", "spy")}
    try:
        led = pd.read_csv(os.path.join(os.path.dirname(sc.OUT), "cache", "ledger.csv"))
        d["trials"] = led[led.strategy.isin(["quality_momentum", "magic_formula", "momentum_mf", "trading_comps"])].drop_duplicates(["strategy", "cell_id"]).shape[0]
    except Exception:
        d["trials"] = None
    return d


def rr(d, ver, w, col, strat="Momentum + Magic Formula"):
    return float(sc.results_row(d["res"], strat, ver, w)[col])


def build_tables(D, d):
    pass


def add(D, d=None):
    d = d or load()
    D.foot = "Stock strategy backtests"
    res, risk, fac = d["res"], d["risk"], d["fac"]
    fin, fin22 = d["fin"], d["fin22"]
    MM = "Momentum + Magic Formula"
    cs = lambda ver, w, col, strat=MM: rr(d, ver, w, col, strat)
    pct_beat = {k: int((d["yr"][k] > d["yr"]["spy"]).sum()) for k in ("qm", "mf", "mm", "mix")}
    nyears = len(d["yr"]["spy"])

    # ================= 15. what we tested and how =================
    D.h1("15. Stock strategies: what we tested and how")
    D.p("This part of the report holds everything we have from backtesting the individual stock strategies, re-run from the saved data on 24 November 2026: the three strategies the team traded or considered, "
        "their parameter grids, every result table, and 16 charts (13 to 28). Prices run to 20 October 2026 and the monthly backtests to September 2026. The stock sleeve in the allocation work (section 3) is the 50/50 split of momentum and Magic Formula tested here.")
    D.callout(f"Quality momentum made ${fin['qm']:.1f} from $1 between July 2011 and September 2026, the merged momentum + Magic Formula strategy ${fin['mm']:.1f}, the 50/50 split ${fin['mix']:.1f}, and the S&P 500 ${fin['spy']:.1f}. "
              f"Magic Formula (${fin['mf']:.1f}) only kept pace with the market and trailed it in the 2019-2026 test window ({P1(cs('Magic Formula alone', 'test', 'cagr_%'))} a year against {P1(cs('SPY', 'test', 'cagr_%'))}). "
              f"The edge is real in the sense that it shows up in the test window for momentum, but it is not statistically proven: the six-factor alpha of the 50/50 split is {P1(cs('50/50 split', 'full', 'alpha_%'))} a year with a t-statistic of {cs('50/50 split', 'full', 'alpha_t'):.1f}, and a t-statistic needs to be about 2 to count as evidence. "
              f"Most of the momentum edge comes with market risk (beta {risk[(risk.strategy == 'Quality momentum') & (risk.window == 'full')].beta.iloc[0]:.2f}) and a heavy momentum factor loading.", 10, "Bottom line")
    D.h2("The strategies")
    D.table(["Strategy", "The idea", "Rules we trade (improved)", "Team-document rules (first sketch)"], [
        ["Quality momentum", "Buy stocks that have been winning for a year (not the last month) and that are profitable businesses.",
         "Residual 12-1 month momentum (market effect removed). Top 20% of the universe by momentum, then keep the half with the best gross profit over assets (Novy-Marx). Hold the 20 with the strongest momentum, equal weight. Re-ranked monthly, sold when it drops out. No stop loss, no trend filter.",
         "Raw 12-1 month momentum, quality rule: positive income, debt/equity of 1 or less, margin or ROE above the industry median. Price above its 200-day average and RSI between 50 and 70. Hold 10."],
        ["Magic Formula", "Greenblatt: buy cheap (earnings yield) and good (return on capital) companies, hold a year.",
         "Rank on return on capital + earnings yield. Drop the worst half by 12-1 month momentum (value-trap guard). Market cap at least $5B. Buy the 25 best each month, hold each purchase 12 months (twelve staggered monthly slices).",
         "Same ranking, 30 stocks, market cap at least $1B, no momentum filter."],
        ["Momentum + Magic Formula", "Momentum chooses, Magic Formula vetoes poor businesses.",
         "Quality momentum's candidates, minus any in the worst 25% of the Magic Formula rank (or with non-positive EBIT, enterprise value or capital). Hold the 20 best survivors, cash if fewer.", "Veto at the worst 50% was the first design; the grid chose 25%."],
        ["Trading comps (shelved)", "Buy stocks cheaper than their GICS peers on P/E and EV/EBITDA.", "Not traded: it did not beat its benchmark (section 21).", "Discount of 15% to the peer median, size-matched peers."],
    ], [1.2, 1.7, 3.3, 2.3], 7.8, ["l", "l", "l", "l"])
    D.h2("How the tests were run")
    D.bullets([
        ("Point in time.", "Each month we use only the S&P 500 and MidCap 400 members of that month with the sector classification they had then, and only company filings dated before the signal date. Financials and real estate are excluded (utilities too for Magic Formula) because the metrics do not apply."),
        ("Realistic trading.", "Signals are computed at the month-end close and traded at the next close. Every trade costs 10 basis points each way; section 19 shows 0, 25 and 50."),
        ("Train and test.", "Parameters were chosen on 2011-2018 only. The 2019-2026 window was looked at once to confirm the choice. Within the training window we pick a plateau (a setting whose neighbours also work), never the single best cell."),
        ("Written down first.", f"Each parameter grid was pre-registered before it was run: 24 quality momentum cells, 18 Magic Formula cells, 12 merged cells and 9 trading comps cells in the final round" + (f"; counting earlier rounds, {d['trials']} different settings have been tried in total, which is what the deflated Sharpe check below allows for." if d["trials"] else ".")),
        ("Benchmarks.", "The S&P 500 (SPY), and an equal-weight portfolio of the same point-in-time universe with the same exclusions, which tells us whether the signal beats simply owning the same stocks."),
        ("Statistics.", "Return, volatility, Sharpe, worst drop, and alpha from a regression on the Fama-French five factors plus momentum (Newey-West errors, 4 lags). Overfitting checks: PBO (probability of backtest overfitting) and DSR (deflated Sharpe ratio)."),
    ])
    D.h2("Limits to keep in mind")
    D.bullets([
        "Before 2019 the price data are missing many companies that were later delisted or acquired (about 69% of the S&P 500 is covered in 2011, 100% now), so 2011-2018 results are somewhat flattered. The 2019-2026 test window is the cleaner one.",
        "Fifteen years is one market regime: a long bull market with a short crash in 2020 and a bear year in 2022. A t-statistic below 2 means we cannot tell the alpha from luck.",
        "The residual-momentum cells of the quality momentum grid moved by up to 0.03 in training Sharpe when we re-ran on 24 November (nothing else moved). We attribute it to the refreshed Fama-French factor files the residual signal is built on. The chosen parameters did not change.",
    ])

    # ================= 16. results =================
    D.h1("16. Stock results: the numbers")
    D.p("Every row of output/results.csv. 'Train' is 2011-2018, 'test' is 2019-2026, 'full' is both. Return and volatility are yearly, 'worst drop' is the largest fall from a previous high (month-end data), alpha is yearly versus the six factors and t is its t-statistic. Each strategy starts when its data are complete: quality momentum in January 2011, Magic Formula and the merged strategy in July 2011.")
    blocks = {"Quality momentum": "Quality momentum (own start, January 2011)", "Magic Formula": "Magic Formula (own start, July 2011)", MM: "Same months for all (July 2011 to September 2026)"}
    for strat, ttl in blocks.items():
        D.need(2.6)
        D.h3(ttl)
        if strat == MM:
            D.p("Momentum alone, Magic Formula alone, the merged strategy, the 50/50 split of the first two, the equal-weight S&P 900 and the S&P 500, all on the same months.", 8.8, sc.INK2, after=0.05)
        rows, shade = [], {}
        sub = res[res.strategy == strat]
        for _, r in sub.iterrows():
            lab = {"improved": "improved rules", "doc rules": "document rules", "SPY": "S&P 500", "equal-weight universe": "equal-weight S&P 900"}.get(r.version, r.version)
            rows.append([lab if r.window == "train" else "", r.window, f"{r['cagr_%']:.1f}%", f"{r['vol_%']:.1f}%", f"{r.sharpe:.2f}", f"{r['max_drawdown_%']:.1f}%", int(r.months), f"{r['alpha_%']:.1f}%", f"{r.alpha_t:.2f}"])
        D.table(["Version", "Window", "Return", "Volatility", "Sharpe", "Worst drop", "Months", "Alpha", "t"], rows, [2.2, 0.8, 0.9, 1.0, 0.8, 1.0, 0.8, 0.8, 0.7], 8.2, ["l", "l", "r", "r", "r", "r", "r", "r", "r"])
    D.p("Reading the table: a good strategy has a higher Sharpe than the benchmark in both windows. The improved quality momentum has a Sharpe of 1.04 (train) and 0.97 (test) against 0.95 and 0.89 for the S&P 500. Magic Formula was ahead in training (1.06 against 0.90) but behind in the test window (0.69 against 0.89). "
        "The document rules were weaker than the improved rules in both windows, but the improved rules were designed after seeing the training window, so the test window is the fair comparison.", 9.6, sc.INK2)

    def img(n, title, fn, blocks):
        D.image_page(f"Chart {n}. {title}", os.path.join(TEAM, fn), blocks)

    # ---- charts 13-18 ----
    img(13, "Growth of $1: every strategy against the market", "13_stock_growth.png", [
        ("What it shows.", f"$1 invested in July 2011 and rebalanced as each strategy says, net of costs, would be worth ${fin['qm']:.1f} (quality momentum), ${fin['mm']:.1f} (momentum + Magic Formula), ${fin['mix']:.1f} (50/50 split), ${fin['spy']:.1f} (S&P 500), ${fin['mf']:.1f} (Magic Formula) and ${fin['ew']:.1f} (equal-weight S&P 900) by September 2026."),
        ("How the lead built up.", f"The strategies were close to the market until the end of 2022 (quality momentum ${fin22['qm']:.1f}, 50/50 split ${fin22['mix']:.1f}, S&P 500 ${fin22['spy']:.1f}); most of the lead came in 2023 and in 2026. A lead that depends on a few strong years is one reason the alpha is not statistically significant."),
        ("Shaded area.", "The 2019-2026 test window. The settings were fixed before it was looked at.")])
    r12 = lambda k: (1 + d["m"].loc[d["cw"], k]).rolling(12).apply(np.prod, raw=True) - 1
    lead = {k: float((r12(k) - r12("spy")).dropna().gt(0).mean()) for k in ("qm", "mf", "mix")}
    lead_t = {k: float((r12(k) - r12("spy")).dropna().loc["2019-01-01":].gt(0).mean()) for k in ("qm", "mf", "mix")}
    ddmin = {k: (d["dd"][k].min(), d["dd"][k].idxmin()) for k in d["dd"]}
    img(14, "How bad did it get? Drops from the previous peak", "14_stock_drawdowns.png", [
        ("What it shows.", f"The worst fall from a previous high, measured at month-ends: S&P 500 {ddmin['spy'][0] * 100:.0f}% ({ddmin['spy'][1]:%b %Y}), quality momentum {ddmin['qm'][0] * 100:.0f}% ({ddmin['qm'][1]:%b %Y}), Magic Formula {ddmin['mf'][0] * 100:.0f}% ({ddmin['mf'][1]:%b %Y}), 50/50 split {ddmin['mix'][0] * 100:.0f}% ({ddmin['mix'][1]:%b %Y})."),
        ("Take-away.", f"The strategies do not protect against a market fall: they have market exposure of about 1 and Magic Formula's worst drop ({ddmin['mf'][0] * 100:.0f}%) was deeper than the market's. Drops inside a month were larger than these month-end numbers.")])
    img(15, "Scorecard: train window versus test window", "15_stock_scorecard.png", [
        ("What it shows.", f"Four measures per strategy, with the train window (2011-2018, dark) and the test window (2019-2026, light), all on the same months. Sharpe in the test window: momentum {cs('momentum alone', 'test', 'sharpe'):.2f}, Magic Formula {cs('Magic Formula alone', 'test', 'sharpe'):.2f}, merged {cs('merged', 'test', 'sharpe'):.2f}, 50/50 split {cs('50/50 split', 'test', 'sharpe'):.2f}, equal-weight {cs('equal-weight universe', 'test', 'sharpe'):.2f}, S&P 500 {cs('SPY', 'test', 'sharpe'):.2f}."),
        ("Take-away.", "Momentum held up in the test window and Magic Formula did not. The 50/50 split sits between the two: it beat the market on return in both windows but only equalled its Sharpe ratio in the test window.")])
    img(16, "The team document's rules versus the improved rules", "16_stock_doc_vs_improved.png", [
        ("What it shows.", f"Sharpe and yearly return of the first-sketch rules, the improved rules, the equal-weight universe and the S&P 500. Quality momentum: document rules {cs('doc rules', 'train', 'sharpe', 'Quality momentum'):.2f} (train) and {cs('doc rules', 'test', 'sharpe', 'Quality momentum'):.2f} (test), improved {cs('improved', 'train', 'sharpe', 'Quality momentum'):.2f} and {cs('improved', 'test', 'sharpe', 'Quality momentum'):.2f}. Magic Formula: document {cs('doc rules', 'train', 'sharpe', 'Magic Formula'):.2f} and {cs('doc rules', 'test', 'sharpe', 'Magic Formula'):.2f}, improved {cs('improved', 'train', 'sharpe', 'Magic Formula'):.2f} and {cs('improved', 'test', 'sharpe', 'Magic Formula'):.2f}."),
        ("Take-away.", "For quality momentum the changes (residual momentum, Novy-Marx quality, dropping the trend and RSI filters, 20 holdings) helped in both windows. For Magic Formula the improvement is large in training and small in the test window.")])
    img(17, "Year by year", "17_stock_years.png", [
        ("What it shows.", f"Calendar-year returns (2011 from July, 2026 through September). Years beating the S&P 500 out of {nyears}: quality momentum {pct_beat['qm']}, Magic Formula {pct_beat['mf']}, momentum + Magic Formula {pct_beat['mm']}, 50/50 split {pct_beat['mix']}."),
        ("Take-away.", "No strategy beats the market every year. Momentum had its biggest years in 2023 and 2026 and lagged in 2024; Magic Formula was strongest in 2013 and weakest in 2018 and 2022.")])
    img(18, "Is the edge steady? Rolling three-year Sharpe and one-year lead", "18_stock_rolling.png", [
        ("What it shows.", "Top: Sharpe ratio over each trailing 36 months. Bottom: how many points the trailing 12-month return is above (or below) the S&P 500."),
        ("Take-away.", f"The lead is uneven. Share of months in which the trailing 12-month return was ahead of the S&P 500: quality momentum {lead['qm']:.0%}, Magic Formula {lead['mf']:.0%}, 50/50 split {lead['mix']:.0%}; in the test window alone {lead_t['qm']:.0%}, {lead_t['mf']:.0%} and {lead_t['mix']:.0%}.")])

    # ================= 17. year, risk, factors =================
    D.h1("17. Year by year, risk and factor tables")
    D.h2("Calendar-year returns")
    yrs = d["yr"]["spy"].index
    rows = []
    for y in yrs:
        rows.append([f"{y}{'*' if y in (yrs[0], yrs[-1]) else ''}"] + [f"{d['yr'][k][y] * 100:.1f}%" for k in ("qm", "mf", "mm", "mix", "spy")] + [f"{(d['yr']['mix'][y] - d['yr']['spy'][y]) * 100:+.1f}"])
    rows.append(["Beat S&P 500"] + [f"{pct_beat[k]} of {nyears}" for k in ("qm", "mf", "mm", "mix")] + ["", ""])
    D.table(["Year", "Quality momentum", "Magic Formula", "Momentum + MF", "50/50 split", "S&P 500", "50/50 vs S&P (pts)"], rows, [1.1, 1.4, 1.3, 1.4, 1.1, 1.0, 1.4], 8.2)
    D.p("* 2011 starts in July and 2026 ends in September.", 8.5, sc.INK2)
    D.h2("Risk and relative-performance statistics, July 2011 to September 2026")
    lab = {"Quality momentum": "Quality momentum", "Magic Formula": "Magic Formula", MM: "Momentum + MF", "50/50 momentum + Magic Formula": "50/50 split"}
    rf_ = risk[risk.window == "full"].set_index("strategy").loc[list(lab)]
    f_ = lambda c, fm: [fm(rf_.loc[k, c]) for k in lab]
    stat_rows = [["Beta to the S&P 500"] + f_("beta", lambda x: f"{x:.2f}"), ["Tracking error (yearly)"] + f_("tracking_error", lambda x: f"{x * 100:.1f}%"),
                 ["Information ratio"] + f_("info_ratio", lambda x: f"{x:.2f}"), ["Months beating the S&P 500"] + f_("hit_rate", lambda x: f"{x:.0%}"),
                 ["Upside capture"] + f_("up_capture", lambda x: f"{x:.0%}"), ["Downside capture"] + f_("down_capture", lambda x: f"{x:.0%}"),
                 ["Sortino ratio"] + f_("sortino", lambda x: f"{x:.2f}"), ["Calmar ratio (return / worst drop)"] + f_("calmar", lambda x: f"{x:.2f}"),
                 ["Skew of monthly returns"] + f_("skew", lambda x: f"{x:+.2f}"), ["Best / worst month"] + [f"{rf_.loc[k, 'best_month'] * 100:+.1f}% / {rf_.loc[k, 'worst_month'] * 100:.1f}%" for k in lab],
                 ["Share of months up"] + f_("pct_up_months", lambda x: f"{x:.0%}"),
                 ["Chance of beating S&P 500 over 12 months"] + [f"{rf_.loc[k, 'p_beat_12m']:.0%} ({rf_.loc[k, 'p_beat_12m_lo']:.0%}-{rf_.loc[k, 'p_beat_12m_hi']:.0%})" for k in lab],
                 ["Chance of beating S&P 500 over 36 months"] + [f"{rf_.loc[k, 'p_beat_36m']:.0%} ({rf_.loc[k, 'p_beat_36m_lo']:.0%}-{rf_.loc[k, 'p_beat_36m_hi']:.0%})" for k in lab],
                 ["Chance of losing money over 12 months"] + f_("p_loss_12m", lambda x: f"{x:.0%}"),
                 ["Median 12-month lead over S&P 500"] + f_("median_excess_12m", lambda x: f"{x * 100:+.1f} pts"), ["Worst 12-month lag"] + f_("worst_excess_12m", lambda x: f"{x * 100:.1f} pts"),
                 ["Median 36-month lead over S&P 500"] + f_("median_excess_36m", lambda x: f"{x * 100:+.1f} pts"), ["Worst 36-month lag"] + f_("worst_excess_36m", lambda x: f"{x * 100:.1f} pts")]
    D.table(["Measure", "Quality momentum", "Magic Formula", "Momentum + MF", "50/50 split"], stat_rows, [2.4, 1.5, 1.5, 1.5, 1.4], 8.0)
    D.p("Ranges in brackets are 95% bootstrap intervals. Windows overlap, so about 15 years gives only five independent three-year periods: treat the three-year odds as suggestive.", 8.6, sc.INK2)
    D.h2("Factor regression (Fama-French five factors + momentum), full period")
    rows = []
    for nm in ["Quality momentum", "Magic Formula", MM, "50/50 momentum + Magic Formula"]:
        for w in ("full", "train", "test"):
            r = fac[(fac.strategy == nm) & (fac.window == w)].iloc[0]
            rows.append([lab[nm] if w == "full" else "", w, f"{r.alpha_ann * 100:+.1f}% (t {r.alpha_t:.1f})"] + [f"{r['b_' + f]:+.2f}" + ("*" if abs(r["t_" + f]) >= 2 else "") for f in ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]] + [f"{r.r2:.2f}"])
    D.table(["Strategy", "Window", "Alpha (yearly)", "Market", "Size", "Value", "Profit.", "Invest.", "Mom.", "R2"], rows, [1.5, 0.7, 1.5, 0.8, 0.7, 0.7, 0.8, 0.8, 0.7, 0.6], 7.8, ["l", "l"] + ["r"] * 8)
    D.p("* = loading differs from zero (|t| 2 or more). Market 1.0 means the strategy moves like the market; Size = small stocks; Value = cheap stocks; Profit. = profitable firms; Invest. = conservative investment; Mom. = past winners.", 8.6, sc.INK2)
    img(19, "Every pre-registered setting: does a good train score predict a good test score?", "19_stock_grid_scatter.png", [
        ("What it shows.", "Each dot is one parameter combination, with its Sharpe ratio in the train window (across) and the test window (up). If good settings in training stayed good, the dots would run along the diagonal."),
        ("Take-away.", " ".join(f"{GL}: rank correlation {d['grids'][k][['train_sharpe', 'test_sharpe']].corr(method='spearman').iloc[0, 1]:+.2f}." for k, GL in NM.items()) + " Training scores barely predict test scores for quality momentum, and only moderately for the other two: that is why we use plateaus, not best cells, and why the PBO check matters.")])
    img(20, "Every parameter combination as a heatmap", "20_stock_grid_heatmaps.png", [
        ("What it shows.", "The Sharpe ratio of every grid cell. Rows are the design choices; columns are the number of holdings. Outlined cells are the ones we chose."),
        ("Take-away.", "In quality momentum, residual momentum with the gross-profit quality screen (Q1-50) is dark in every column, in both windows. For Magic Formula the momentum filter helps in training but the test window is flat across the grid (0.56 to 0.70). In the merged strategy, vetoing the worst 25% (or none) beat vetoing half or more in training.")])

    # ================= 18. grids =================
    D.h1("18. Every parameter combination tested", landscape=True)
    D.p("All cells of the final pre-registered grids (output/<strategy>/grid.csv). The highlighted row is the cell chosen from the training window. Constant settings: quality momentum and the merged strategy shortlist the top 20% by momentum, debt/equity limit 1, no stop loss, no volatility targeting; Magic Formula uses market cap of at least $5B, 12-month staggered holds, S&P 900 universe, 10 bps costs.", 9.2)
    hl = "#fdf3c9"

    def gridtable(key, cols, header, fmt):
        g = d["grids"][key]
        rows = [[f(r[c]) if f else r[c] for c, f in zip(cols, fmt)] for _, r in g.iterrows()]
        D.table(header, rows, [1.0] * len(header), 8.2, shade_rows={i: hl for i, ch in enumerate(g.chosen) if ch})
    D.h3("Quality momentum (24 cells)")
    gridtable("quality_momentum", ["mom_type", "quality", "technical", "N", "train_sharpe", "train_cagr", "test_sharpe", "test_cagr", "chosen"],
              ["Momentum", "Quality rule", "Trend filter", "Holdings", "Train Sharpe", "Train return", "Test Sharpe", "Test return", "Chosen"],
              [None, None, None, lambda x: int(x), lambda x: f"{x:.2f}", lambda x: f"{x * 100:.1f}%", lambda x: f"{x:.2f}", lambda x: f"{x * 100:.1f}%", lambda x: "yes" if x else ""])
    D.h3("Magic Formula (18 cells)")
    gridtable("magic_formula", ["ranking", "n", "mom_filter", "train_sharpe", "train_cagr", "test_sharpe", "test_cagr", "chosen"],
              ["Ranking (MF = ROC + earnings yield, GPA = gross profit / assets)", "Holdings", "Drop worst X by momentum", "Train Sharpe", "Train return", "Test Sharpe", "Test return", "Chosen"],
              [None, lambda x: int(x), lambda x: f"{x:.0%}", lambda x: f"{x:.2f}", lambda x: f"{x * 100:.1f}%", lambda x: f"{x:.2f}", lambda x: f"{x * 100:.1f}%", lambda x: "yes" if x else ""])
    D.h3("Momentum + Magic Formula (12 cells)")
    gridtable("momentum_mf", ["mf_cut", "N", "train_sharpe", "train_cagr", "test_sharpe", "test_cagr", "chosen"],
              ["Magic Formula veto (worst X%)", "Holdings", "Train Sharpe", "Train return", "Test Sharpe", "Test return", "Chosen"],
              [lambda x: f"{x:.0%}", lambda x: int(x), lambda x: f"{x:.2f}", lambda x: f"{x * 100:.1f}%", lambda x: f"{x:.2f}", lambda x: f"{x * 100:.1f}%", lambda x: "yes" if x else ""])
    sel = d["sel"]
    D.h3("Overfitting checks on the chosen cell")
    D.table(["Strategy", "PBO (lower is better)", "DSR (higher is better)", "Fell back to the document default?"], [[NM[k], f"{sel[k]['pbo']:.2f}", f"{sel[k]['dsr']:.2f}", "no" if not sel[k]["fallback"] else "yes"] for k in NM], [2.5, 1.5, 1.5, 2.0], 8.6)
    D.p("PBO is the probability that the cell that looked best in training lands below the median cell in testing, over many random splits of the history; above 0.5 would be a warning. DSR is the probability that the true Sharpe ratio is above zero after allowing for the number of settings we tried; above 0.95 is the usual bar. "
        f"Momentum + Magic Formula passes DSR but its PBO is {sel['momentum_mf']['pbo']:.2f}, the weakest of the three, which is one reason the team kept the simple 50/50 split instead of the merged strategy.", 9.4)
    img(21, "What is driving the returns? Six well-known factors, and what is left over", "21_stock_factors.png", [
        ("What it shows.", " ".join(f"{lab[nm]}: alpha {fac[(fac.strategy == nm) & (fac.window == 'full')].alpha_ann.iloc[0] * 100:+.1f}% a year (t {fac[(fac.strategy == nm) & (fac.window == 'full')].alpha_t.iloc[0]:.1f})." for nm in lab)),
        ("Take-away.", "Quality momentum has a market beta of 1.10 and a strong momentum loading (0.42), so a big part of its return is a bet on the market and on momentum. Magic Formula loads on profitability (0.32) and small stocks, not momentum. No alpha is statistically different from zero.")])
    img(22, "How much should we believe it? Overfitting checks and the odds of beating the market", "22_stock_honesty.png", [
        ("What it shows.", f"Left: PBO and DSR of each chosen cell. Middle: the chance a random 1-year (light) or 3-year (dark) period beats the S&P 500, with 95% bootstrap ranges. Right: how much of the market's up and down months each strategy captures."),
        ("Take-away.", f"Over 12 months the 50/50 split beat the market {rf_.loc['50/50 momentum + Magic Formula', 'p_beat_12m']:.0%} of the time; over 36 months {rf_.loc['50/50 momentum + Magic Formula', 'p_beat_36m']:.0%}. Quality momentum captures {rf_.loc['Quality momentum', 'up_capture']:.0%} of up months and {rf_.loc['Quality momentum', 'down_capture']:.0%} of down months: a real asymmetry, but based on few independent periods. Magic Formula has no such asymmetry.")])
    img(23, "What a typical month looks like, and the extremes", "23_stock_distribution.png", [
        ("What it shows.", "How monthly returns are spread, and the best and worst single month of each strategy."),
        ("Take-away.", f"The worst month for every strategy was March 2020. Quality momentum has the largest best month ({rf_.loc['Quality momentum', 'best_month'] * 100:+.1f}%) and the largest worst month ({rf_.loc['Quality momentum', 'worst_month'] * 100:.1f}%) of the three, against {d['m'].loc[d['cw'], 'spy'].min() * 100:.1f}% for the S&P 500., so it is the more volatile ride.")])

    # ================= 19. exits, costs, robustness =================
    D.h1("19. What a pick returns, trading costs and robustness", landscape=True)
    D.h2("Expected return of one pick (output/holding_stats.csv)")
    D.p("For each month-end signal in the backtest, the total return of each pick from the next close (the trade) over its first month and until the strategy would sell it, next to the average stock the strategy could have bought over the same days. The 2019-2026 rows are the cleaner ones.", 9.2)
    h = d["hold"]
    hn = {"first_month": "first month", "to_exit": "to exit"}
    rows = [[NM[r.strategy], hn[r.horizon], r.picks.replace("top", "top "), r.window, int(r.n), f"{r.months_avg:.1f}", f"{r['mean'] * 100:.1f}%", f"{r['median'] * 100:.1f}%", f"{r.p25 * 100:.1f}%", f"{r.p75 * 100:.1f}%", f"{r.pct_positive:.0%}", f"{r.mean_vs_universe * 100:+.1f} pts"] for _, r in h.iterrows()]
    D.table(["Strategy", "Horizon", "Picks", "Window", "Signals", "Months held", "Mean", "Median", "25th pct.", "75th pct.", "Up", "Mean vs universe"], rows, [1.7, 0.9, 0.7, 0.9, 0.7, 0.8, 0.7, 0.7, 0.8, 0.8, 0.6, 1.0], 7.6, ["l", "l", "l", "l"] + ["r"] * 8)
    D.h2("Trading costs and turnover (July 2011 to September 2026)")
    c = d["cost"]
    rows = [[r.strategy, f"{int(r.cost_bps)} bps", f"{r.cagr * 100:.1f}%", f"{r.sharpe:.2f}", f"{r.avg_holdings:.0f}", f"{r.turnover_per_year:.0%}", f"{r.cost_drag_per_year * 100:.2f}%"] for _, r in c.iterrows()]
    D.table(["Strategy", "One-way cost", "Return (yearly)", "Sharpe", "Stocks held", "Turnover per year", "Return lost to costs"], rows, [2.2, 1.0, 1.1, 0.8, 1.1, 1.4, 1.5], 8.0, ["l"] + ["r"] * 6)
    cc = lambda nm, b, col: float(c[(c.strategy == nm) & (c.cost_bps == b)][col].iloc[0])
    D.p(f"Quality momentum turns over about {cc('Quality momentum', 10, 'turnover_per_year'):.1f} times a year, so its trading costs take about {cc('Quality momentum', 10, 'cost_drag_per_year') * 100:.1f} points off the yearly return at 10 bps; Magic Formula holds each stock a year and barely notices costs. "
        f"At 50 basis points the Sharpe of quality momentum falls from {cc('Quality momentum', 10, 'sharpe'):.2f} to {cc('Quality momentum', 50, 'sharpe'):.2f} and the merged strategy from {cc(MM, 10, 'sharpe'):.2f} to {cc(MM, 50, 'sharpe'):.2f}, against Magic Formula's {cc('Magic Formula', 50, 'sharpe'):.2f}.", 9.2)
    D.need(3.4)
    D.h2("Magic Formula robustness: one change at a time")
    a = d["abl"].pivot(index="case", columns="window")
    order = [k for k in ["selected settings", "ey_only", "roc_only", "gpa_quality", "us_all_universe", "sp1500_universe", "all_cash", "ebit_pretax_interest", "cost_25bps", "cost_50bps"] if k in a.index]
    dsc = {"selected settings": "Selected settings", "ey_only": "Earnings yield only", "roc_only": "Return on capital only", "gpa_quality": "Gross profit / assets", "us_all_universe": "All US-listed (survivorship-biased)", "sp1500_universe": "S&P 1500 (adds S&P 600 from 2018)",
           "all_cash": "All cash counted as excess", "ebit_pretax_interest": "EBIT = pretax + interest", "cost_25bps": "Costs 25 bps", "cost_50bps": "Costs 50 bps"}
    rows = [[dsc[k]] + [f"{a.loc[k, ('sharpe', w)]:.2f}" for w in ("train", "test")] + [f"{a.loc[k, ('cagr', w)] * 100:.1f}%" for w in ("train", "test")] + [f"{a.loc[k, ('max_drawdown', w)] * 100:.0f}%" for w in ("train", "test")] for k in order]
    D.table(["Change", "Train Sharpe", "Test Sharpe", "Train return", "Test return", "Train worst drop", "Test worst drop"], rows, [3.0, 1.0, 1.0, 1.0, 1.0, 1.2, 1.2], 8.2, shade_rows={0: hl})
    img(24, "What does one pick return? Our picks versus the average stock we could have bought", "24_stock_picks.png", [
        ("What it shows.", "The average return of the strategy's picks (bars), the middle half of outcomes (whiskers) and the average stock in the same universe (diamond), for the 5 best-ranked picks, the 10 best, and all picks, 2019-2026."),
        ("Take-away.", f"Quality momentum picks earned {h[(h.strategy == 'quality_momentum') & (h.horizon == 'first_month') & (h.picks == 'all') & (h.window == '2019-2026')]['mean'].iloc[0] * 100:.1f}% in the first month against {(h[(h.strategy == 'quality_momentum') & (h.horizon == 'first_month') & (h.picks == 'all') & (h.window == '2019-2026')]['mean'].iloc[0] - h[(h.strategy == 'quality_momentum') & (h.horizon == 'first_month') & (h.picks == 'all') & (h.window == '2019-2026')].mean_vs_universe.iloc[0]) * 100:.1f}% for the average stock; Magic Formula picks were a little behind the universe in the first month and level to a year. A single pick is very uncertain: the middle half of outcomes spans about 12 points in a month and, for Magic Formula, about 40 points over a year.")])
    img(25, "What trading costs us: turnover, number of stocks held, and cost sensitivity", "25_stock_costs.png", [
        ("What it shows.", "Left: Sharpe ratio if each trade cost 0, 10, 25 or 50 basis points. Right: turnover, number of stocks and the return lost to costs at the 10 bps base case."),
        ("Take-away.", "Quality momentum and the merged strategy hold about 20 stocks and trade 4.5 times a year; Magic Formula holds about 66 names at once (twelve overlapping slices) and trades under once a year. Costs are the main risk to the momentum edge, not to Magic Formula.")])
    img(26, "Magic Formula robustness: change one thing at a time", "26_stock_mf_ablations.png", [
        ("What it shows.", "Sharpe ratio of the Magic Formula when one design choice is changed."),
        ("Take-away.", "Ranking on earnings yield alone is clearly worse; return on capital alone looked best in training (1.20) and middling in test (0.64). The universe and the cash and EBIT definitions barely matter, and costs of 50 bps cost only about 0.04 of Sharpe. The strategy's problem is the test-window return, not fragility.")])

    # ================= 20. today =================
    D.h1("20. What we hold today and the competition trades")
    D.p("Picks as of the 20 October 2026 close (output/<strategy>/picks.csv), the day before the 21 October trades. Equal weight inside each strategy. 'Alternates' are the next-ranked names, used when a pick cannot be traded.", 9.4)
    pk = d["picks"]
    q = pk["quality_momentum"]
    qh = q[~q.alternate.astype(bool)]
    D.h3(f"Quality momentum: {len(qh)} stocks")
    D.table(["Rank", "Ticker", "Company", "Sector", "Price", "12-1 momentum", "GP / assets", "ROE", "Debt / equity"],
            [[int(r["rank"]), r.ticker, r["name"], r.gics_sector, f"${r.price:,.2f}", f"{r.mom_12_1 * 100:.0f}%", f"{r.gpoa:.2f}", f"{r.roe:.2f}", f"{r.debt_to_equity:.2f}" if pd.notna(r.debt_to_equity) else "n/a"] for _, r in qh.iterrows()], [0.5, 0.7, 2.2, 1.6, 0.8, 1.0, 0.9, 0.7, 0.9], 7.8, ["r", "l", "l", "l", "r", "r", "r", "r", "r"])
    mfp = pk["magic_formula"]
    mh = mfp[~mfp.alternate.astype(bool)]
    D.need(2.2)
    D.h3(f"Magic Formula: {len(mh)} stocks")
    D.table(["Rank", "Ticker", "Company", "Sector", "Price", "Earnings yield", "Return on capital", "Market cap"],
            [[int(r["rank"]), r.ticker, r["name"], r.gics_sector, f"${r.price_raw:,.2f}", f"{r.ey * 100:.1f}%", f"{r.roc * 100:.0f}%" if r.roc < 50 else f"{r.roc * 100:,.0f}%", f"${r.mcap / 1e9:,.1f}B"] for _, r in mh.iterrows()], [0.5, 0.7, 2.2, 1.6, 0.8, 1.0, 1.1, 0.9], 7.8, ["r", "l", "l", "l", "r", "r", "r", "r"])
    mp = pk["momentum_mf"]
    mmh = mp[~mp.alternate.astype(bool)]
    D.need(2.2)
    D.h3(f"Momentum + Magic Formula: {len(mmh)} stocks")
    D.table(["Rank", "Ticker", "Company", "Sector", "Price", "12-1 momentum", "Magic Formula percentile (0 = best)"],
            [[int(r["rank"]), r.ticker, r["name"], r.gics_sector, f"${r.price:,.2f}", f"{r.mom_12_1 * 100:.0f}%", f"{r.mf_pct * 100:.0f}" if pd.notna(r.mf_pct) else "n/a"] for _, r in mmh.iterrows()], [0.5, 0.7, 2.2, 1.6, 0.8, 1.0, 1.6], 7.8, ["r", "l", "l", "l", "r", "r", "r"])
    D.need(2.6)
    D.h3("The order list written for the 21 October trades (output/orders.csv)")
    o = d["orders"]
    D.table(["Ticker", "Company", "Strategies", "Rank", "Dollars", "Shares", "Price", "Entry", "First review", "Planned sale"],
            [[r.ticker, r["name"], r.strategies.replace("quality_momentum", "momentum").replace("magic_formula", "Magic Formula"), int(r["rank"]), f"${r.dollars:,.0f}", int(r.shares), f"${r.price:,.2f}", r.entry_date, r.first_review, r.expected_sale] for _, r in o.iterrows()],
            [0.6, 1.9, 1.3, 0.5, 0.8, 0.6, 0.8, 0.9, 0.9, 0.9], 7.6, ["l", "l", "l", "r", "r", "r", "r", "l", "l", "l"])
    D.p("Names that were skipped (takeover announced, inputs doubtful or not tradable) are listed in quant/trade_plan.py (DO_NOT_BUY). Any new pick still needs a takeover and one-off-gain check before trading.", 9.0, sc.INK2)
    img(27, "What we hold today: sectors and overlap", "27_stock_picks_sectors.png", [
        ("What it shows.", f"Sector mix of each strategy's picks, and the names that appear in more than one strategy. Momentum leans on health care and technology; Magic Formula is spread across technology, industrials, health care and consumer names."),
        ("Take-away.", "The merged strategy is largely overlapping with quality momentum (14 of its 20 names are also quality momentum picks), so buying both separately mostly buys the same stocks twice; a name held by two strategies gets a double weight in the portfolio.")])

    # ================= 21. comps =================
    D.h1("21. Shelved: trading comps")
    cg = d["comps_grid"]
    cr = d["comps_res"]
    D.p("Strategy 3 in the team document: compare each stock's P/E and EV/EBITDA with the median of its GICS sub-industry peers and buy those at a discount on both, subject to leverage, cash-flow and return-on-capital checks. It was tested exactly like the others (code in quant/shelved/). A first round of 54 settings and a second round of 9 (adding the momentum filter) did not produce a version that beat its benchmarks, so the strategy was shelved on 20 October 2026.", 9.6)
    rows = []
    for _, r in cr.iterrows():
        rows.append([r.version if r.window == "train" else "", r.window, f"{r.cagr * 100:.1f}%", f"{r.vol * 100:.1f}%", f"{r.sharpe:.2f}", f"{r.max_drawdown * 100:.1f}%", int(r.months), f"{r.alpha * 100:.1f}%", f"{r.alpha_t:.2f}"])
    for ver, w in [("S&P 500", None)]:
        pass
    D.h3("Result of the chosen cell and the document rules")
    D.table(["Version", "Window", "Return", "Volatility", "Sharpe", "Worst drop", "Months", "Alpha", "t"], rows, [3.0, 0.8, 0.8, 0.9, 0.7, 0.9, 0.7, 0.7, 0.6], 8.0, ["l", "l"] + ["r"] * 7)
    D.p(f"For comparison, over 2019-2026 the S&P 500 returned {cs('SPY', 'test', 'cagr_%'):.1f}% a year with a Sharpe of {cs('SPY', 'test', 'sharpe'):.2f}, and the equal-weight S&P 900 {cs('equal-weight universe', 'test', 'cagr_%'):.1f}% with {cs('equal-weight universe', 'test', 'sharpe'):.2f}. Trading comps made {cr[(cr.version.str.startswith('chosen')) & (cr.window == 'test')].cagr.iloc[0] * 100:.1f}% with {cr[(cr.version.str.startswith('chosen')) & (cr.window == 'test')].sharpe.iloc[0]:.2f}, with a worst drop of {cr[(cr.version.str.startswith('chosen')) & (cr.window == 'test')].max_drawdown.iloc[0] * 100:.0f}%.", 9.4)
    D.h3("The second-round grid (output/shelved/trading_comps/grid.csv)")
    D.table(["Discount needed (theta)", "Drop worst X by momentum", "Train Sharpe", "Train return", "Test Sharpe", "Test return", "Chosen"],
            [[f"{r.theta:.0%}", f"{r.mom_filter:.0%}", f"{r.train_sharpe:.2f}", f"{r.train_cagr * 100:.1f}%", f"{r.test_sharpe:.2f}", f"{r.test_cagr * 100:.1f}%", "yes" if r.chosen else ""] for _, r in cg.iterrows()], [1.5, 1.5, 1.0, 1.0, 1.0, 1.0, 0.8], 8.4, shade_rows={i: hl for i, c_ in enumerate(cg.chosen) if c_})
    D.p("Why it failed (from the first round): requiring peers of similar size hurt in every cell, the caps on the multiples made almost no difference, and forward multiples cannot be backtested without historical analyst estimates. Cheapness against peers probably also picks up value traps: the momentum filter helped but not enough.", 9.4)
    img(28, "Shelved: trading comps could not beat its benchmark", "28_stock_comps.png", [
        ("What it shows.", "Left: Sharpe ratios of the nine second-round cells; none reaches the S&P 500's Sharpe ratio in either window. Right: growth of $1 of the chosen cell and of the document rules against the market."),
        ("Take-away.", f"$1 became ${float(sc.cum(d['m'].loc[d['cw'], 'spy']).iloc[-1]):.1f} in the S&P 500 and ${float(sc.cum(d['m'].loc[d['cw'], 'comps']).iloc[-1]):.1f} in the chosen trading comps cell, with deeper drops. This is why the team traded only momentum and Magic Formula.")])

    # ================= 22. feeding the allocation and regenerate =================
    D.h1("22. How the stock sleeve feeds the allocation, and how to regenerate this part")
    D.p("The allocation model (sections 3 to 7) draws the stock sleeve's monthly returns from output/stock_sleeve.csv: the 50/50 split of quality momentum and Magic Formula, net of costs, July 2011 to September 2026. It models the years before 2011 with a beta of 1.04 to the S&P 500, and counts on only half (config.STOCK_ALPHA_KEEP) of the backtested alpha going forward.")
    sl = "50/50 split"
    D.table(["50/50 split vs S&P 500", "Return", "Volatility", "Sharpe", "Worst drop", "Alpha", "t"],
            [[w, f"{cs(sl, w, 'cagr_%'):.1f}% vs {cs('SPY', w, 'cagr_%'):.1f}%", f"{cs(sl, w, 'vol_%'):.1f}% vs {cs('SPY', w, 'vol_%'):.1f}%", f"{cs(sl, w, 'sharpe'):.2f} vs {cs('SPY', w, 'sharpe'):.2f}", f"{cs(sl, w, 'max_drawdown_%'):.1f}% vs {cs('SPY', w, 'max_drawdown_%'):.1f}%", f"{cs(sl, w, 'alpha_%'):.1f}%", f"{cs(sl, w, 'alpha_t'):.2f}"] for w in ("train", "test", "full")],
            [1.4, 1.6, 1.6, 1.3, 1.6, 0.8, 0.7], 8.2, ["l"] + ["r"] * 6)
    D.bullets([
        "The re-run on 24 November reproduced the chosen settings. The monthly sleeve returns moved by at most 0.2 points in any month and the yearly return is the same to the first decimal (16.8%), so output/stock_sleeve.csv, the allocation numbers and charts 1 to 12 were left as they were.",
        f"The allocation's pick leans on the alpha assumption: with a t-statistic of about {cs('50/50 split', 'full', 'alpha_t'):.1f} (full period) we cannot rule out zero alpha, which is why only half is counted and why the Bond share, not the Funds/Stocks mix, is the robust part of the plan.",
    ])
    D.h3("How to regenerate")
    D.bullets([
        ("Backtests (about 6 minutes):", ".venv/bin/python -m quant.run  writes results.csv, performance.png, the three grid.csv files, picks.csv, holding_stats.csv, chosen_params.json, selection.json and stock_sleeve.csv. If cache/fundamentals/snapshots.parquet is missing, run  .venv/bin/python -m quant.data.fundamentals  first (no download needed)."),
        ("Extra data (about 6 minutes):", ".venv/bin/python stock_data.py  writes output/stock/ (monthly_returns, risk_stats, factor_loadings, trading_costs, mf_ablations, comps_results)."),
        ("Charts 13 to 28:", ".venv/bin/python stock_charts.py"),
        ("This PDF:", ".venv/bin/python report.py  (also needs optimize.py and visuals.py to have been run)."),
        ("Newer prices:", ".venv/bin/python -m quant.data.prices update  then re-run the steps above. Needs internet; results and today's picks will move."),
    ])
    D.foot = "Laura Gao allocation report"
