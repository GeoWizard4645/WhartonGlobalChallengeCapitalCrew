# Charts 13-28 of the team PDF: the stock-strategy backtests (quality momentum, Magic Formula, merged, shelved trading comps).
# Run: .venv/bin/python stock_charts.py       (needs output/results.csv from quant.run and output/stock/*.csv from stock_data.py; about 20 s)
# Writes output/team/13_stock_growth.png ... 28_stock_comps.png
import json
import os

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["text.parse_math"] = False
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

import visuals as v  # noqa: E402

OUTDIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(OUTDIR, "output")
STOCK = os.path.join(OUT, "stock")
INK, INK2, SURFACE, GRID = v.INK, v.INK2, v.SURFACE, v.GRID
C = {"qm": "#2a78d6", "mf": "#eb6834", "mm": "#7b4fb0", "mix": "#2f9e63", "ew": "#8a8a85", "spy": "#0b0b0b", "comps": "#c9a227"}
NAME = {"qm": "Quality momentum", "mf": "Magic Formula", "mm": "Momentum + Magic Formula", "mix": "50/50 split", "ew": "Equal-weight S&P 900", "spy": "S&P 500 (SPY)"}
TEST_START = pd.Timestamp("2019-01-01")
import textwrap  # noqa: E402
_wrap = lambda t: "\n".join(textwrap.wrap(t.replace("\n", " "), 175))
NOTE = _wrap("Point-in-time S&P 500 + MidCap 400, signals at month-end, trades next close, 10 bps one way, returns net of costs. "
        "Parameters chosen on 2011-2018 only; 2019-2026 is the untouched test window. Before 2019 the data miss delisted names, so the test window is the cleaner one.")


def pg(title, sub=None, note=None):
    return v.page(title, sub, note=_wrap(note or NOTE))


# ---------- data ----------
def load():
    d = {"m": pd.read_csv(os.path.join(STOCK, "monthly_returns.csv"), index_col=0, parse_dates=True),
         "res": pd.read_csv(os.path.join(OUT, "results.csv")),
         "risk": pd.read_csv(os.path.join(STOCK, "risk_stats.csv")),
         "fac": pd.read_csv(os.path.join(STOCK, "factor_loadings.csv")),
         "cost": pd.read_csv(os.path.join(STOCK, "trading_costs.csv")),
         "abl": pd.read_csv(os.path.join(STOCK, "mf_ablations.csv")),
         "comps_res": pd.read_csv(os.path.join(STOCK, "comps_results.csv")),
         "hold": pd.read_csv(os.path.join(OUT, "holding_stats.csv")),
         "sel": json.load(open(os.path.join(OUT, "selection.json"))),
         "chosen": json.load(open(os.path.join(OUT, "chosen_params.json"))),
         "grids": {k: pd.read_csv(os.path.join(OUT, k, "grid.csv")) for k in ("quality_momentum", "magic_formula", "momentum_mf")},
         "comps_grid": pd.read_csv(os.path.join(OUT, "shelved", "trading_comps", "grid.csv")),
         "picks": {k: pd.read_csv(os.path.join(OUT, k, "picks.csv")) for k in ("quality_momentum", "magic_formula", "momentum_mf")},
         "orders": pd.read_csv(os.path.join(OUT, "orders.csv"))}
    m = d["m"]
    d["cw"] = m[["qm", "mf", "mm", "mix", "spy", "ew"]].dropna().index          # months every strategy and benchmark has
    return d


def cum(r):
    r = r.dropna()
    return pd.concat([pd.Series([1.0], index=[r.index[0] - pd.offsets.MonthEnd(1)]), (1 + r).cumprod()])


def cagr(r):
    r = r.dropna()
    return (1 + r).prod() ** (12 / len(r)) - 1


def sharpe(r, rf):
    x = (r - rf.reindex(r.index).fillna(0)).dropna()
    return x.mean() / x.std(ddof=1) * np.sqrt(12)


def dd(r):
    w = cum(r)
    return w / w.cummax() - 1


def fmt_pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def shade_test(ax, x0=None):
    import matplotlib.dates as mdates
    lo, hi = ax.get_xlim()
    ax.axvspan(mdates.date2num(TEST_START), hi, color="#eef5fd", zorder=0)
    ax.set_xlim(lo, hi)


def results_row(res, strategy, version, window):
    r = res[(res.strategy == strategy) & (res.version == version) & (res.window == window)]
    return r.iloc[0] if len(r) else None


# ---------- 13 growth ----------
def c13(d):
    m, cw = d["m"], d["cw"]
    fig = pg("Growth of $1: every strategy against the market", "Same months for everyone (July 2011 to September 2026), net of trading costs, log scale", note=NOTE)
    ax = fig.add_axes([0.06, 0.12, 0.80, 0.72])
    v.setup(ax, "y")
    ends = []
    for k in ("ew", "spy", "mf", "qm", "mm", "mix"):
        w = cum(m.loc[cw, k])
        ax.plot(w.index, w.values, color=C[k], lw=2.6 if k in ("mix", "qm", "mf") else 1.8, ls=":" if k == "spy" else "-", label=NAME[k], zorder=3)
        ends.append((w.iloc[-1], k))
    ax.set_yscale("log")
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_yticks([1, 2, 4, 8, 16])
    ax.get_yaxis().set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"${x:g}"))
    ax.set_xlim(cum(m.loc[cw, "spy"]).index[0], pd.Timestamp("2027-02-01"))
    shade_test(ax)
    ax.text(TEST_START + pd.Timedelta(days=40), 0.97, "test window (never used to pick settings)", transform=ax.get_xaxis_transform(), fontsize=9.5, color=INK2, va="top")
    ends.sort()
    last = None
    for val, k in ends:                                   # direct labels, nudged apart
        y = val if last is None else max(val, last * 1.11)
        ax.text(pd.Timestamp("2026-10-15"), y, f"{NAME[k]}  ${val:.1f}", color=C[k], fontsize=9.5, fontweight="bold", va="center")
        last = y
    ax.set_xlim(right=pd.Timestamp("2029-03-01"))
    ax.legend(loc="upper left", frameon=False, fontsize=9.5)
    v.save(fig, "13_stock_growth.png")


# ---------- 14 drawdowns ----------
def c14(d):
    m, cw = d["m"], d["cw"]
    fig = pg("How bad did it get? Drops from the previous peak", "Monthly drawdown, same months; the deeper the dip, the harder it is to stay invested", note=NOTE)
    ax = fig.add_axes([0.06, 0.12, 0.90, 0.72])
    v.setup(ax, "y")
    spy = dd(m.loc[cw, "spy"])
    ax.fill_between(spy.index, spy.values * 100, 0, color="#e4e3de", zorder=1, label=f"S&P 500, worst {spy.min() * 100:.0f}%")
    for k in ("qm", "mf", "mix"):
        s = dd(m.loc[cw, k])
        ax.plot(s.index, s.values * 100, color=C[k], lw=2.2, zorder=3, label=f"{NAME[k]}, worst {s.min() * 100:.0f}%")
    ax.set_ylabel("below the previous high (%)", color=INK2)
    shade_test(ax)
    ax.legend(loc="lower left", frameon=False, fontsize=10)
    v.save(fig, "14_stock_drawdowns.png")


# ---------- 15 scorecard ----------
SCORE_ROWS = [("Momentum + Magic Formula", "momentum alone", "qm"), ("Momentum + Magic Formula", "Magic Formula alone", "mf"),
              ("Momentum + Magic Formula", "merged", "mm"), ("Momentum + Magic Formula", "50/50 split", "mix"),
              ("Momentum + Magic Formula", "equal-weight universe", "ew"), ("Momentum + Magic Formula", "SPY", "spy")]


def c15(d):
    res = d["res"]
    fig = pg("Scorecard: train window versus test window", "Each strategy's settings were chosen on 2011-2018 (dark bars); the lighter bars are 2019-2026, which was only looked at once", note=NOTE)
    panels = [("cagr_%", "Yearly return (CAGR, %)", "{:.1f}"), ("sharpe", "Sharpe ratio (return per unit of risk)", "{:.2f}"), ("max_drawdown_%", "Worst drop (%)", "{:.0f}"), ("alpha_%", "Alpha vs 6 factors (%/yr)", "{:.1f}")]
    for i, (col, ttl, f) in enumerate(panels):
        ax = fig.add_axes([0.17 + i * 0.21, 0.17, 0.17, 0.62])
        v.setup(ax, "x")
        ys = np.arange(len(SCORE_ROWS))[::-1]
        for j, (s, ver, k) in enumerate(SCORE_ROWS):
            for w, off, alpha in (("train", 0.19, 1.0), ("test", -0.19, 0.5)):
                val = results_row(res, s, ver, w)[col]
                ax.barh(ys[j] + off, val, height=0.34, color=C[k], alpha=alpha, zorder=3)
                ax.text(val + (0.02 * abs(ax.get_xlim()[1]) if val >= 0 else -0.02 * abs(ax.get_xlim()[1])), ys[j] + off, f.format(val), va="center", ha="left" if val >= 0 else "right", fontsize=8, color=INK2)
        ax.set_yticks(ys)
        ax.set_yticklabels([NAME[k] if i == 0 else "" for _, _, k in SCORE_ROWS], fontsize=9)
        ax.set_title(ttl, fontsize=10.5, color=INK, loc="left")
        ax.axvline(0, color=INK2, lw=0.8)
        lo, hi = ax.get_xlim()
        ax.set_xlim(lo - (hi - lo) * 0.12 if lo < 0 else lo, hi + (hi - lo) * 0.14)
    v.save(fig, "15_stock_scorecard.png")


# ---------- 16 doc vs improved ----------
def c16(d):
    res = d["res"]
    fig = pg("The team document's rules versus the improved rules", "What changed from the first sketch (document rules) to what we trade (improved rules), against the same benchmarks", note=NOTE)
    groups = [("Quality momentum", "Quality momentum", "train"), ("Quality momentum", "Quality momentum", "test"), ("Magic Formula", "Magic Formula", "train"), ("Magic Formula", "Magic Formula", "test")]
    bars = [("doc rules", "#b9b8b2", "Document rules"), ("improved", None, "Improved rules"), ("equal-weight universe", C["ew"], "Equal-weight S&P 900"), ("SPY", C["spy"], "S&P 500")]
    for pi, (col, ttl) in enumerate([("sharpe", "Sharpe ratio"), ("cagr_%", "Yearly return (CAGR, %)")]):
        ax = fig.add_axes([0.06 + pi * 0.48, 0.15, 0.43, 0.66])
        v.setup(ax, "y")
        for gi, (s, _, w) in enumerate(groups):
            for bi, (ver, color, lab) in enumerate(bars):
                val = results_row(res, s, ver, w)[col]
                c_ = color or (C["qm"] if s.startswith("Quality") else C["mf"])
                ax.bar(gi + (bi - 1.5) * 0.2, val, width=0.18, color=c_, zorder=3, label=lab if gi == 0 else None)
                ax.text(gi + (bi - 1.5) * 0.2, val + 0.01 * ax.get_ylim()[1] + 0.005, f"{val:.2f}" if col == "sharpe" else f"{val:.1f}", ha="center", va="bottom", fontsize=8, color=INK2)
        ax.set_xticks(range(4))
        ax.set_xticklabels(["Quality momentum\ntrain 2011-18", "Quality momentum\ntest 2019-26", "Magic Formula\ntrain 2011-18", "Magic Formula\ntest 2019-26"], fontsize=9)
        ax.set_title(ttl, fontsize=11.5, color=INK, loc="left")
        ax.set_ylim(top=ax.get_ylim()[1] * (1.2 if pi == 0 else 1.08))
        if pi == 0:
            h, l = ax.get_legend_handles_labels()
            ax.legend(h, l, frameon=False, fontsize=9, loc="upper left", ncol=2)
    v.save(fig, "16_stock_doc_vs_improved.png")


# ---------- 17 calendar years ----------
def c17(d):
    m, cw = d["m"], d["cw"]
    fig = pg("Year by year", "Calendar-year return of each strategy; 2011 starts in July and 2026 ends in September", note=NOTE)
    ax = fig.add_axes([0.05, 0.13, 0.92, 0.70])
    v.setup(ax, "y")
    ks = ("qm", "mf", "mix", "spy")
    yr = {k: (1 + m.loc[cw, k]).groupby(m.loc[cw].index.year).prod() - 1 for k in ks}
    years = yr["spy"].index.tolist()
    for i, k in enumerate(ks):
        ax.bar(np.arange(len(years)) + (i - 1.5) * 0.2, yr[k].values * 100, width=0.19, color=C[k], zorder=3, label=NAME[k])
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(range(len(years)))
    ax.set_xticklabels([f"{y}{'*' if y in (years[0], years[-1]) else ''}" for y in years], fontsize=9.5)
    ax.set_ylabel("%", color=INK2)
    ax.legend(frameon=False, fontsize=10, ncol=4, loc="upper center")
    ax.set_ylim(top=ax.get_ylim()[1] * 1.12)
    v.save(fig, "17_stock_years.png")


# ---------- 18 rolling ----------
def c18(d):
    m = d["m"]
    cw = d["cw"]
    rf = m["rf"]
    fig = pg("Is the edge steady? Rolling three-year Sharpe and one-year lead over the market", "A strategy is only dependable if the lead shows up in most windows, not just in one lucky stretch", note=NOTE)
    a1 = fig.add_axes([0.06, 0.50, 0.90, 0.34])
    a2 = fig.add_axes([0.06, 0.12, 0.90, 0.30], sharex=a1)
    for a in (a1, a2):
        v.setup(a, "y")
    for k in ("qm", "mf", "mix", "spy"):
        r = m.loc[cw, k]
        ex = r - rf.reindex(r.index).fillna(0)
        rs = ex.rolling(36).mean() / ex.rolling(36).std() * np.sqrt(12)
        a1.plot(rs.index, rs.values, color=C[k], lw=2.1 if k != "spy" else 1.6, ls=":" if k == "spy" else "-", label=NAME[k])
    a1.axhline(0, color=INK2, lw=0.8)
    a1.set_ylabel("Sharpe, 36-month window", color=INK2)
    a1.legend(frameon=False, fontsize=9.5, ncol=4, loc="upper left")
    a1.tick_params(labelbottom=False)
    r12 = lambda k: (1 + m.loc[cw, k]).rolling(12).apply(np.prod, raw=True) - 1
    for k in ("qm", "mf", "mix"):
        e = (r12(k) - r12("spy")) * 100
        a2.plot(e.index, e.values, color=C[k], lw=2.0, label=NAME[k])
    a2.axhline(0, color=INK, lw=1)
    a2.set_ylabel("12-month return minus S&P 500 (pts)", color=INK2)
    for a in (a1, a2):
        shade_test(a)
    v.save(fig, "18_stock_rolling.png")


# ---------- 19 grid scatter ----------
GRID_LABEL = {"quality_momentum": ("Quality momentum", "qm"), "magic_formula": ("Magic Formula", "mf"), "momentum_mf": ("Momentum + Magic Formula", "mm")}


def c19(d):
    fig = pg("Every pre-registered setting: does a good train score predict a good test score?", "Each dot is one parameter combination from the grid written down before it was run; the star is the one we chose from the train window",
                 note="Sharpe ratio of each cell, net of costs. Train 2011-2018, test 2019-2026. Dotted lines are the S&P 500's Sharpe in each window; the diagonal is 'same in both windows'.")
    res = d["res"]
    spy_tr, spy_te = results_row(res, "Momentum + Magic Formula", "SPY", "train")["sharpe"], results_row(res, "Momentum + Magic Formula", "SPY", "test")["sharpe"]
    for i, (key, (lab, k)) in enumerate(GRID_LABEL.items()):
        g = d["grids"][key]
        ax = fig.add_axes([0.06 + i * 0.32, 0.14, 0.27, 0.66])
        v.setup(ax, "both")
        ax.scatter(g.train_sharpe, g.test_sharpe, s=55, color="#b9b8b2", zorder=3, edgecolor="white", lw=0.8)
        c = g[g.chosen]
        ax.scatter(c.train_sharpe, c.test_sharpe, s=330, marker="*", color=C[k], zorder=4, edgecolor=INK, lw=0.8)
        lo, hi = 0.2, 1.3
        ax.plot([lo, hi], [lo, hi], color=GRID, lw=1.2, ls="--", zorder=1)
        ax.axhline(spy_te, color=INK2, lw=0.9, ls=":")
        ax.axvline(spy_tr, color=INK2, lw=0.9, ls=":")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        rho = g[["train_sharpe", "test_sharpe"]].corr(method="spearman").iloc[0, 1]
        ax.set_title(f"{lab}  ({len(g)} cells)", fontsize=11, loc="left", color=INK)
        ax.text(0.03, 0.97, f"rank correlation train vs test: {rho:+.2f}\nchosen: train {c.train_sharpe.iloc[0]:.2f}, test {c.test_sharpe.iloc[0]:.2f}", transform=ax.transAxes, fontsize=9, va="top", color=INK2)
        ax.set_xlabel("train Sharpe 2011-2018", color=INK2)
        if i == 0:
            ax.set_ylabel("test Sharpe 2019-2026", color=INK2)
    v.save(fig, "19_stock_grid_scatter.png")


# ---------- 20 heatmaps ----------
def c20(d):
    fig = pg("Every parameter combination as a heatmap (Sharpe ratio)", "Top row: train window 2011-2018. Bottom row: test window 2019-2026. The outlined cell is the one we chose",
                 note="Darker = higher Sharpe, same colour scale everywhere. A good setting sits in a dark neighbourhood, not a single dark cell (the plateau rule).")
    specs = {
        "quality_momentum": (lambda g: g.assign(row=g.mom_type + " | " + g.quality + " | " + g.technical), "row", "N", "momentum | quality | trend filter"),
        "magic_formula": (lambda g: g.assign(row=g.ranking + " | momentum filter " + (g.mom_filter * 100).astype(int).astype(str) + "%"), "row", "n", "ranking | value-trap filter"),
        "momentum_mf": (lambda g: g.assign(row="veto worst " + (g.mf_cut * 100).astype(int).astype(str) + "%"), "row", "N", "Magic Formula veto"),
    }
    for i, (key, (prep, rowc, colc, rlab)) in enumerate(specs.items()):
        g = prep(d["grids"][key])
        for j, w in enumerate(("train", "test")):
            ax = fig.add_axes([0.20 + i * 0.285 if i == 0 else 0.20 + i * 0.285, 0.50 - j * 0.40, 0.17 if i == 0 else 0.17, 0.30])
            ax.set_position([[0.17, 0.50 - j * 0.40, 0.19, 0.30], [0.49, 0.50 - j * 0.40, 0.19, 0.30], [0.80, 0.50 - j * 0.40, 0.19, 0.30]][i])
            pv = g.pivot_table(index="row", columns=colc, values=f"{w}_sharpe", sort=False)
            ch = g[g.chosen].iloc[0]
            im = ax.imshow(pv.values, cmap="Blues", vmin=0.2, vmax=1.25, aspect="auto")
            ax.set_xticks(range(pv.shape[1]))
            ax.set_xticklabels(pv.columns, fontsize=9)
            ax.set_yticks(range(pv.shape[0]))
            ax.set_yticklabels(pv.index, fontsize=7.6)
            ax.tick_params(length=0)
            for (r_, c_), val in np.ndenumerate(pv.values):
                ax.text(c_, r_, f"{val:.2f}", ha="center", va="center", fontsize=8, color="white" if val > 0.85 else INK)
            ri, ci = list(pv.index).index(ch["row"]), list(pv.columns).index(ch[colc])
            ax.add_patch(Rectangle((ci - 0.5, ri - 0.5), 1, 1, fill=False, ec=C["mf"], lw=2.6))
            for s in ax.spines.values():
                s.set_visible(False)
            if j == 0:
                ax.set_title(GRID_LABEL[key][0], fontsize=11, loc="left", color=INK)
            ax.set_xlabel(("holdings N" if colc == "N" else "holdings n") + f"  ({w})", fontsize=8.5, color=INK2)
    v.save(fig, "20_stock_grid_heatmaps.png")


# ---------- 21 factors ----------
def c21(d):
    fac = d["fac"]
    fig = pg("What is driving the returns? Six well-known factors, and what is left over", "Regression of monthly excess returns on market, size, value, profitability, investment and momentum (Fama-French 5 + momentum), full period",
                 note="Bars: factor loadings (1.0 on the market means it moves like the market). A solid bar means the loading is statistically different from zero (|t| >= 2). Alpha = the part no factor explains; with 15 years of data it is hard to tell apart from luck.")
    factors = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]
    flab = ["Market", "Size (small)", "Value", "Profitability", "Investment", "Momentum"]
    ax = fig.add_axes([0.06, 0.15, 0.55, 0.66])
    v.setup(ax, "y")
    ks = ["qm", "mf", "mix"]
    rows = {k: fac[(fac.strategy == {"qm": "Quality momentum", "mf": "Magic Formula", "mix": "50/50 momentum + Magic Formula"}[k]) & (fac.window == "full")].iloc[0] for k in ks}
    for i, k in enumerate(ks):
        for j, f in enumerate(factors):
            val, t = rows[k][f"b_{f}"], rows[k][f"t_{f}"]
            ax.bar(j + (i - 1) * 0.27, val, width=0.25, color=C[k], alpha=1.0 if abs(t) >= 2 else 0.35, zorder=3, label=NAME[k] if j == 0 else None)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(range(6))
    ax.set_xticklabels(flab, fontsize=9)
    ax.legend(frameon=False, fontsize=9.5)
    ax.set_title("Factor loadings", fontsize=11.5, loc="left", color=INK)
    ax2 = fig.add_axes([0.70, 0.15, 0.27, 0.66])
    v.setup(ax2, "x")
    ys = [0, 1, 2, 3]
    names = ["Quality momentum", "Magic Formula", "Momentum + Magic Formula", "50/50 momentum + Magic Formula"]
    cols = [C["qm"], C["mf"], C["mm"], C["mix"]]
    for y, nm, col in zip(ys[::-1], names, cols):
        r = fac[(fac.strategy == nm) & (fac.window == "full")].iloc[0]
        a, se = r["alpha_ann"] * 100, r["alpha_se"] * 100
        ax2.errorbar(a, y, xerr=1.96 * se, fmt="o", color=col, ms=9, capsize=4, lw=2)
        ax2.text(a, y + 0.22, f"{a:+.1f}%/yr  (t = {r['alpha_t']:.1f})", ha="center", fontsize=8.5, color=INK2)
    ax2.axvline(0, color=INK, lw=1)
    ax2.set_yticks(ys[::-1])
    ax2.set_yticklabels(["Quality\nmomentum", "Magic\nFormula", "Momentum +\nMagic Formula", "50/50\nsplit"], fontsize=9)
    ax2.set_title("Alpha with 95% range", fontsize=11.5, loc="left", color=INK)
    ax2.set_ylim(-0.6, 3.7)
    v.save(fig, "21_stock_factors.png")


# ---------- 22 honesty ----------
def c22(d):
    sel, risk = d["sel"], d["risk"]
    fig = pg("How much should we believe it? Overfitting checks and the odds of beating the market", "Three honest tests: did we just pick the luckiest cell, how often does it beat the S&P 500 over 1 and 3 years, and how does it behave when the market falls",
                 note="PBO = probability the best-in-train cell lands below the median cell in test (lower is better; 50% is a coin flip). DSR = probability the true Sharpe is above zero after allowing for how many cells we tried (higher is better). P(beat) uses overlapping windows with bootstrap ranges.")
    ks = [("quality_momentum", "qm"), ("magic_formula", "mf"), ("momentum_mf", "mm")]
    ax = fig.add_axes([0.05, 0.16, 0.24, 0.62])
    v.setup(ax, "y")
    for i, (key, k) in enumerate(ks):
        ax.bar(i - 0.2, sel[key]["pbo"], width=0.38, color=C[k], zorder=3, alpha=0.5)
        ax.bar(i + 0.2, sel[key]["dsr"], width=0.38, color=C[k], zorder=3)
        ax.text(i - 0.2, sel[key]["pbo"] + 0.02, f"{sel[key]['pbo']:.2f}", ha="center", fontsize=9, color=INK2)
        ax.text(i + 0.2, sel[key]["dsr"] + 0.02, f"{sel[key]['dsr']:.2f}", ha="center", fontsize=9, color=INK2)
    ax.axhline(0.5, color=INK2, lw=0.9, ls="--")
    ax.set_xticks(range(3))
    ax.set_xticklabels(["Quality\nmomentum", "Magic\nFormula", "Momentum +\nMF"], fontsize=9)
    ax.set_ylim(0, 1.15)
    ax.set_title("Overfitting: PBO (light) and DSR (dark)", fontsize=10.5, loc="left", color=INK)
    ax2 = fig.add_axes([0.37, 0.16, 0.30, 0.62])
    v.setup(ax2, "y")
    names = {"qm": "Quality momentum", "mf": "Magic Formula", "mm": "Momentum + Magic Formula", "mix": "50/50 momentum + Magic Formula"}
    for i, k in enumerate(("qm", "mf", "mm", "mix")):
        r = risk[(risk.strategy == names[k]) & (risk.window == "full")].iloc[0]
        for j, h in enumerate((12, 36)):
            p, lo, hi = r[f"p_beat_{h}m"], r[f"p_beat_{h}m_lo"], r[f"p_beat_{h}m_hi"]
            x = i + (j - 0.5) * 0.36
            ax2.bar(x, p, width=0.34, color=C[k], alpha=0.5 if h == 12 else 1.0, zorder=3)
            ax2.errorbar(x, p, yerr=[[p - lo], [hi - p]], color=INK, capsize=3, lw=1.2, zorder=4)
            ax2.text(x, hi + 0.02, f"{p:.0%}", ha="center", fontsize=8.5, color=INK2)
    ax2.axhline(0.5, color=INK2, lw=0.9, ls="--")
    ax2.set_xticks(range(4))
    ax2.set_xticklabels(["Quality\nmomentum", "Magic\nFormula", "Momentum\n+ MF", "50/50\nsplit"], fontsize=9)
    ax2.set_ylim(0, 1.15)
    ax2.set_title("Chance of beating the S&P 500 (light 1 yr, dark 3 yr)", fontsize=10.5, loc="left", color=INK)
    ax3 = fig.add_axes([0.76, 0.16, 0.21, 0.62])
    v.setup(ax3, "y")
    for i, k in enumerate(("qm", "mf", "mm", "mix")):
        r = risk[(risk.strategy == names[k]) & (risk.window == "full")].iloc[0]
        ax3.bar(i - 0.2, r.up_capture * 100, width=0.38, color=C[k], alpha=0.5, zorder=3)
        ax3.bar(i + 0.2, r.down_capture * 100, width=0.38, color=C[k], zorder=3)
        ax3.text(i - 0.2, r.up_capture * 100 + 2, f"{r.up_capture * 100:.0f}", ha="center", fontsize=8.5, color=INK2)
        ax3.text(i + 0.2, r.down_capture * 100 + 2, f"{r.down_capture * 100:.0f}", ha="center", fontsize=8.5, color=INK2)
    ax3.axhline(100, color=INK2, lw=0.9, ls="--")
    ax3.set_xticks(range(4))
    ax3.set_xticklabels(["QM", "MF", "Mom+MF", "50/50"], fontsize=9)
    ax3.set_title("Up (light) / down (dark) capture, %", fontsize=10.5, loc="left", color=INK)
    v.save(fig, "22_stock_honesty.png")


# ---------- 23 distribution ----------
def c23(d):
    m, cw, risk = d["m"], d["cw"], d["risk"]
    fig = pg("What a typical month looks like, and the extremes", "Distribution of monthly returns on the same months; the fatter the left tail, the more a bad month can hurt", note=NOTE)
    ax = fig.add_axes([0.06, 0.14, 0.52, 0.66])
    v.setup(ax, "y")
    bins = np.arange(-0.16, 0.2, 0.015)
    for k in ("spy", "qm", "mf", "mix"):
        h, e = np.histogram(m.loc[cw, k], bins=bins)
        ax.step(e[:-1], h, where="post", color=C[k], lw=2.2 if k != "spy" else 1.6, ls=":" if k == "spy" else "-", label=f"{NAME[k]}  (average {m.loc[cw, k].mean() * 100:.1f}%/month)")
    ax.set_xlabel("monthly return", color=INK2)
    ax.set_ylabel("number of months", color=INK2)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.legend(frameon=False, fontsize=9.5, loc="upper left")
    ax2 = fig.add_axes([0.66, 0.14, 0.31, 0.66])
    v.setup(ax2, "x")
    names = {"qm": "Quality momentum", "mf": "Magic Formula", "mix": "50/50 momentum + Magic Formula"}
    rows = [(NAME["spy"], "spy", m.loc[cw, "spy"])] + [(NAME[k], k, m.loc[cw, k]) for k in ("qm", "mf", "mix")]
    for y, (lab, k, r) in zip(range(len(rows))[::-1], rows):
        ax2.barh(y, r.min() * 100, color=C[k], height=0.5, zorder=3)
        ax2.barh(y, r.max() * 100, color=C[k], height=0.5, alpha=0.5, zorder=3)
        ax2.text(r.min() * 100 - 0.4, y, f"{r.min() * 100:.1f}%", ha="right", va="center", fontsize=9, color=INK2)
        ax2.text(r.max() * 100 + 0.4, y, f"{r.max() * 100:+.1f}%", ha="left", va="center", fontsize=9, color=INK2)
        ax2.text(-25.5, y - 0.38, f"{(r > 0).mean():.0%} of months up; worst: {r.idxmin():%b %Y}", fontsize=8, ha="left", color=INK2)
    ax2.axvline(0, color=INK, lw=1)
    ax2.set_yticks(range(len(rows))[::-1])
    ax2.set_yticklabels([r[0].replace("Momentum + Magic Formula", "Mom + MF") for r in rows], fontsize=9)
    ax2.set_xlim(-26, 28)
    ax2.set_title("Worst and best single month", fontsize=11, loc="left", color=INK)
    v.save(fig, "23_stock_distribution.png")


# ---------- 24 holding stats ----------
def c24(d):
    h = d["hold"]
    fig = pg("What does one pick return? Our picks versus the average stock we could have bought", "Every month-end signal in the backtest; 'to exit' = until the strategy sells it (drops out of the top N, or 12 months for Magic Formula)",
                 note="Window 2019-2026 (cleaner data). Bars are the average pick return, whiskers the middle half of outcomes (25th-75th percentile), the diamond is the average stock in the same universe over the same days.")
    for pi, (hz, ttl) in enumerate([("first_month", "First month after the trade"), ("to_exit", "From the trade to the exit")]):
        ax = fig.add_axes([0.06 + pi * 0.48, 0.15, 0.43, 0.65])
        v.setup(ax, "y")
        xs, labs = [], []
        i = 0
        for key, k in (("quality_momentum", "qm"), ("magic_formula", "mf")):
            for pk in ("top5", "top10", "all"):
                r = h[(h.strategy == key) & (h.horizon == hz) & (h.picks == pk) & (h.window == "2019-2026")].iloc[0]
                ax.bar(i, r["mean"] * 100, width=0.62, color=C[k], alpha={"top5": 1, "top10": 0.75, "all": 0.5}[pk], zorder=3)
                ax.plot([i, i], [r.p25 * 100, r.p75 * 100], color=INK, lw=1.6, zorder=4)
                ax.scatter([i], [(r["mean"] - r.mean_vs_universe) * 100], marker="D", s=40, color="white", edgecolor=INK, zorder=5)
                ax.text(i + 0.36, r["mean"] * 100, f"{r['mean'] * 100:.1f}%", ha="left", va="center", fontsize=8.5, color=INK, bbox=dict(fc="white", ec="none", pad=1.2, alpha=0.9), zorder=6)
                labs.append(f"{'QM' if key.startswith('qual') else 'MF'}\n{pk.replace('top', 'top ')}")
                i += 1
            i += 0.5
        ax.set_xticks([0, 1, 2, 3.5, 4.5, 5.5])
        ax.set_xticklabels(labs, fontsize=9)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_title(ttl, fontsize=11.5, loc="left", color=INK)
        ax.set_ylabel("%", color=INK2)
    v.save(fig, "24_stock_picks.png")


# ---------- 25 costs ----------
def c25(d):
    c = d["cost"]
    fig = pg("What trading costs us: turnover, number of stocks held, and the cost sensitivity", "The backtests charge 10 bps each way; the left chart shows what 0, 25 and 50 bps would do to the Sharpe ratio",
                 note="Turnover = one-way share of the portfolio traded per year. Cost drag = yearly return lost to trading costs at the 10 bps base case. 50 bps would be a rough ceiling for large and mid caps.")
    labels = {"Quality momentum": "qm", "Magic Formula": "mf", "Momentum + Magic Formula": "mm"}
    ax = fig.add_axes([0.06, 0.14, 0.28, 0.66])
    v.setup(ax, "y")
    for nm, k in labels.items():
        s = c[c.strategy == nm]
        ax.plot(s.cost_bps, s.sharpe, "o-", color=C[k], lw=2.4, ms=7, label=nm)
        ax.text(s.cost_bps.iloc[-1] + 1, s.sharpe.iloc[-1], f"{s.sharpe.iloc[-1]:.2f}", fontsize=9, color=C[k], va="center")
    ax.set_xlabel("one-way trading cost (bps)", color=INK2)
    ax.set_ylabel("Sharpe ratio, July 2011 to Sept 2026", color=INK2)
    ax.set_xticks([0, 10, 25, 50])
    ax.set_xlim(-2, 56)
    ax.legend(frameon=False, fontsize=9)
    base = c[c.cost_bps == 10].set_index("strategy")
    for ai, (col, ttl, f, sc) in enumerate([("turnover_per_year", "Turnover per year", "{:.0%}", 1), ("avg_holdings", "Average stocks held", "{:.0f}", 1), ("cost_drag_per_year", "Return lost to costs per year", "{:.2%}", 1)]):
        a = fig.add_axes([0.43 + ai * 0.19, 0.14, 0.15, 0.66])
        v.setup(a, "y")
        for i, (nm, k) in enumerate(labels.items()):
            val = base.loc[nm, col]
            a.bar(i, val, color=C[k], width=0.6, zorder=3)
            a.text(i, val * 1.02, f.format(val), ha="center", fontsize=9, color=INK2)
        a.set_xticks(range(3))
        a.set_xticklabels(["QM", "MF", "Mom+MF"], fontsize=9)
        a.set_title(ttl, fontsize=9.5, loc="left", color=INK)
        a.set_ylim(top=a.get_ylim()[1] * 1.1)
        if col != "avg_holdings":
            a.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1 if col == "cost_drag_per_year" else 0))
    v.save(fig, "25_stock_costs.png")


# ---------- 26 MF ablations ----------
def c26(d):
    a = d["abl"]
    fig = pg("Magic Formula robustness: change one thing at a time", "Each row changes one design choice of the selected Magic Formula and re-runs the backtest",
                 note="Sharpe ratio, net of costs. 'US all' uses today's listed companies only (survivorship-biased, optimistic); the S&P 1500 adds the S&P 600 only from 2018-09, which changes the universe midway.")
    desc = {"selected settings": "Selected settings (reference)", "ey_only": "Rank on earnings yield only", "roc_only": "Rank on return on capital only", "gpa_quality": "Gross profit / assets instead of ROC",
            "us_all_universe": "All US-listed companies (survivorship-biased)", "sp1500_universe": "Add the S&P 600 from 2018", "all_cash": "Treat all cash as excess cash",
            "ebit_pretax_interest": "EBIT = pretax + interest", "cost_25bps": "Costs 25 bps each way", "cost_50bps": "Costs 50 bps each way"}
    cases = [c for c in desc if c in set(a.case)]
    ax = fig.add_axes([0.30, 0.12, 0.66, 0.70])
    v.setup(ax, "x")
    ys = np.arange(len(cases))[::-1]
    for y, cs in zip(ys, cases):
        for w, off, alpha in (("train", 0.2, 1.0), ("test", -0.2, 0.5)):
            r = a[(a.case == cs) & (a.window == w)]
            if r.empty:
                continue
            val = r.sharpe.iloc[0]
            ax.barh(y + off, val, height=0.36, color=C["mf"], alpha=alpha, zorder=3)
            ax.text(val + 0.01, y + off, f"{val:.2f}", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(ys)
    ax.set_yticklabels([desc[c] for c in cases], fontsize=10)
    ax.axvline(0, color=INK2, lw=0.8)
    ax.barh([], [])
    ax.text(0.99, 0.02, "dark = train 2011-2018, light = test 2019-2026", transform=ax.transAxes, ha="right", fontsize=9, color=INK2)
    v.save(fig, "26_stock_mf_ablations.png")


# ---------- 27 picks ----------
def c27(d):
    p = d["picks"]
    fig = pg("What we hold today: sectors and overlap", "Today's picks from each strategy (data to 20 October 2026) and the names more than one strategy likes",
                 note="Equal weight within each strategy. A name that appears in more than one strategy is bought once per strategy it qualifies for in the competition portfolio (see the order table).")
    held = {k: v_[~v_["alternate"].astype(bool)] for k, v_ in p.items()}
    sectors = sorted(set().union(*[set(h.gics_sector) for h in held.values()]))
    cmap = plt.get_cmap("tab20")
    ax = fig.add_axes([0.22, 0.14, 0.40, 0.66])
    v.setup(ax, "x")
    for i, (key, (lab, k)) in enumerate(GRID_LABEL.items()):
        left = 0
        cnt = held[key].gics_sector.value_counts()
        for si, s in enumerate(sectors):
            n = cnt.get(s, 0)
            if n:
                ax.barh(2 - i, n, left=left, color=cmap(si % 20), edgecolor="white", height=0.6, zorder=3)
                if n >= 2:
                    ax.text(left + n / 2, 2 - i, str(n), ha="center", va="center", fontsize=9, color="white", fontweight="bold")
                left += n
    ax.set_yticks([2, 1, 0])
    ax.set_yticklabels([f"{GRID_LABEL[k][0]}\n({len(held[k])} stocks)" for k in GRID_LABEL], fontsize=10)
    ax.set_xlabel("number of stocks", color=INK2)
    handles = [Rectangle((0, 0), 1, 1, color=cmap(i % 20)) for i in range(len(sectors))]
    ax.legend(handles, sectors, frameon=False, fontsize=8.5, loc="upper left", bbox_to_anchor=(1.03, 1.0))
    allp = pd.concat([h.assign(strategy=GRID_LABEL[k][0]) for k, h in held.items()])
    ov = allp.groupby("ticker").strategy.apply(lambda s: sorted(set(s)))
    ov = ov[ov.map(len) > 1]
    lines = ["Held by more than one strategy:"] + [f"{t}: {', '.join(x.replace('Momentum + Magic Formula', 'Mom+MF') for x in s)}" for t, s in ov.items()][:14]
    fig.text(0.70, 0.50, "\n".join(lines), fontsize=8.5, color=INK, va="top", linespacing=1.5)
    v.save(fig, "27_stock_picks_sectors.png")


# ---------- 28 comps ----------
def c28(d):
    g, m = d["comps_grid"], d["m"]
    res = d["res"]
    fig = pg("Shelved: trading comps (GICS-peer relative value) could not beat its benchmark", "Strategy 3 in the team document: buy stocks trading at a discount to their industry peers' P/E and EV/EBITDA, tested the same way as the other two",
                 note="Same universe, costs and train/test split as the other strategies. The strategy was moved to quant/shelved/ because it did not beat the equal-weight benchmark or the S&P 500 over the test window.")
    ax = fig.add_axes([0.06, 0.14, 0.34, 0.66])
    v.setup(ax, "both")
    spy_tr, spy_te = results_row(res, "Momentum + Magic Formula", "SPY", "train")["sharpe"], results_row(res, "Momentum + Magic Formula", "SPY", "test")["sharpe"]
    ax.scatter(g.train_sharpe, g.test_sharpe, s=65, color="#b9b8b2", edgecolor="white", zorder=3)
    c = g[g.chosen]
    ax.scatter(c.train_sharpe, c.test_sharpe, s=340, marker="*", color=C["comps"], edgecolor=INK, zorder=4, label="chosen cell")
    ax.axhline(spy_te, color=INK2, ls=":", lw=1)
    ax.axvline(spy_tr, color=INK2, ls=":", lw=1)
    ax.text(0.99, spy_te + 0.01, "S&P 500 test", ha="right", fontsize=8.5, color=INK2, transform=ax.get_yaxis_transform())
    ax.text(spy_tr + 0.005, 0.02, "S&P 500 train", fontsize=8.5, color=INK2, rotation=90, transform=ax.get_xaxis_transform())
    ax.set_xlim(0.2, 1.1)
    ax.set_ylim(0.3, 1.0)
    ax.set_xlabel("train Sharpe 2011-2018", color=INK2)
    ax.set_ylabel("test Sharpe 2019-2026", color=INK2)
    ax.set_title(f"All {len(g)} pre-registered cells", fontsize=11, loc="left", color=INK)
    ax2 = fig.add_axes([0.50, 0.14, 0.46, 0.66])
    v.setup(ax2, "y")
    cw = m[["comps", "spy", "ew"]].dropna().index
    for k, lab, col, ls in (("ew", NAME["ew"], C["ew"], "-"), ("spy", NAME["spy"], C["spy"], ":"), ("comps_doc", "Trading comps, document rules", "#d8c36a", "--"), ("comps", "Trading comps, chosen cell", C["comps"], "-")):
        w = cum(m.loc[cw, k] if k in ("comps", "spy", "ew") else m.loc[cw, k].dropna())
        ax2.plot(w.index, w.values, color=col, lw=2.4 if k == "comps" else 1.8, ls=ls, label=f"{lab}  ${w.iloc[-1]:.1f}")
    ax2.set_yscale("log")
    ax2.set_yticks([1, 2, 4, 8])
    ax2.get_yaxis().set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"${x:g}"))
    ax2.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    shade_test(ax2)
    ax2.legend(frameon=False, fontsize=9, loc="upper left")
    ax2.set_title("Growth of $1", fontsize=11, loc="left", color=INK)
    v.save(fig, "28_stock_comps.png")


CHARTS = [c13, c14, c15, c16, c17, c18, c19, c20, c21, c22, c23, c24, c25, c26, c27, c28]


def main():
    os.makedirs(v.OUT, exist_ok=True)
    d = load()
    for f in CHARTS:
        f(d)
        print("drew", f.__name__, flush=True)


if __name__ == "__main__":
    main()
