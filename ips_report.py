# Builds output/team/Final_Plan.pdf: the current plan, centred on the submitted IPS, with its backtests and charts.
# Run: .venv/bin/python ips_plan.py && .venv/bin/python ips_report.py
# Needs output/ips/ (ips_plan.py), output/stock/monthly_returns.csv (stock_data.py) and output/team/13_stock_growth.png.
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
import ips_plan as ip  # noqa: E402
import optimize as o  # noqa: E402
import report as rp  # noqa: E402
import sleeves as sl  # noqa: E402
import visuals as v  # noqa: E402
from goal import riskfree_reserve  # noqa: E402

TEAM = v.OUT
PDF = os.path.join(TEAM, "Final_Plan.pdf")
TREAS, FUNDS, STOCK = v.DARK, v.MID, v.ORANGE
OTHER = "#b9c4d0"
usd = rp.usd
K = v.K
RES, TGT, FLEX = ip.RESERVE, ip.TARGET, 1 - config.FLEX_PCT


def pc(x, d=0):
    return f"{x * 100:.{d}f}%"


def note_rungs():
    return sl.note_ladder(sl.treasury_securities())


def load():
    read = lambda n: pd.read_csv(os.path.join(ip.OUT, n + ".csv"))
    S = {n: read(n) for n in ("summary", "tests", "glide", "replay", "walkthrough", "crash", "cosponsor")}
    S["f"] = pd.read_csv(os.path.join(ip.OUT, "facts.csv"), index_col=0)["value"].to_dict()
    for k, val in S["f"].items():
        try:
            S["f"][k] = float(val)
        except (TypeError, ValueError):
            pass
    S["base"] = S["summary"].iloc[0]
    S["R"] = ip.run_paths()
    return S


def T(S, group, name=None):
    t = S["tests"]
    t = t[t["group"] == group]
    return t if name is None else t[t["test"] == name].iloc[0]


# ---------- charts ----------

def chart_glide(S):
    g = S["glide"]
    fig = v.page("Where the money sits each January", "Middle (median) outcome. The black lines show where the Treasury share lands in 8 of 10 futures.",
                 note=f"{config.MC_PATHS:,} simulated futures. Growth money = 2 x cushion, capped at 100% of the portfolio, split half index funds and half stocks.")
    ax = fig.add_axes([0.07, 0.11, 0.9, 0.72])
    v.setup(ax)
    x = np.arange(len(g))
    tr = g["median"].to_numpy()
    half = (1 - tr) / 2
    for bottom, h_, c, lab, tc in ((0, tr, TREAS, "U.S. Treasuries", "white"), (tr, half, FUNDS, "S&P 500 + Nasdaq-100 funds", v.INK),
                                   (tr + half, half, STOCK, "Stocks (our two strategies)", v.INK)):
        ax.bar(x, h_, bottom=bottom, width=0.58, color=c, label=lab, edgecolor=v.SURFACE, linewidth=2)
        for i in range(len(x)):
            b = bottom if np.isscalar(bottom) else bottom[i]
            ax.text(x[i], b + h_[i] / 2, pc(h_[i]), ha="center", va="center", color=tc, fontsize=11, fontweight="bold")
    ax.vlines(x + 0.36, g["p10"], g["p90"], color=v.INK, lw=1.6)
    for i in x:
        for val in (g["p10"][i], g["p90"][i]):
            ax.hlines(val, i + 0.32, i + 0.40, color=v.INK, lw=1.6)
    ax.set_xticks(x, [f"Jan {int(y)}" for y in g["year"]])
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False, fontsize=11)
    v.save(fig, "ips_1_holdings.png")


def chart_value(S):
    path = S["R"]["det"]["path"]
    months = pd.date_range("2027-01-01", periods=o.MONTHS + 1, freq="MS")
    q = np.percentile(path, [10, 25, 50, 75, 90], axis=1)
    floor = np.array([TGT / (1 + ip.Y) ** ((o.MONTHS - t) / 12) for t in range(o.MONTHS + 1)])
    floor_safe = floor - np.append(o.FUTURE_PV, 0)
    fig = v.page("The portfolio against its floor, 2027 to 2033", "Line: middle future. Dark band: middle half. Light band: 8 of 10 futures. The jump is the $150k deposit in January 2028.",
                 note="The orange floor is what the portfolio must be worth so that, in Treasuries at 3.5%, it grows to the buffered reserve. "
                      "Before January 2028 the committed deposit's present value is subtracted.")
    ax = fig.add_axes([0.08, 0.1, 0.8, 0.74])
    v.setup(ax)
    ax.fill_between(months, q[0], q[4], color=v.LIGHT, lw=0)
    ax.fill_between(months, q[1], q[3], color=v.MID, alpha=0.55, lw=0)
    ax.plot(months, q[2], color=v.DARK, lw=2.4)
    ax.plot(months[:12], floor_safe[:12], color=STOCK, lw=2)
    ax.plot(months[12:], floor_safe[12:], color=STOCK, lw=2)
    for val, lab, c in ((q[4][-1], "90th percentile", v.INK2), (q[2][-1], "middle", v.DARK), (q[0][-1], "10th percentile", v.INK2)):
        ax.text(months[-1] + pd.Timedelta(days=25), val, f"{K(val)}\n{lab}", va="center", fontsize=10, color=c)
    ax.text(months[-1] + pd.Timedelta(days=25), floor_safe[-1] - 45000, f"{K(TGT)}\nfloor", va="center", fontsize=10, color=v.INK)
    ax.set_xlim(months[0], months[-1] + pd.Timedelta(days=5))
    ax.set_ylim(0, None)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda a, _: K(a)))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    v.save(fig, "ips_2_value.png")


def chart_risk(S):
    panels = [("How often the rule is applied", [("Once a year\n(IPS)", T(S, "frequency", "Once a year (IPS)")),
                                                 ("Every\n6 months", T(S, "frequency", "Every 6 months")),
                                                 ("Every\nquarter", T(S, "frequency", "Every quarter")),
                                                 ("Every\nmonth", T(S, "frequency", "Every month (old report)"))]),
              ("What the safe money is", [("Treasuries\ndue by 2033", T(S, "safe", "Treasuries maturing by 2033, earning 3.5%")),
                                          ("Treasury\nfund", T(S, "safe", "Intermediate-Treasury fund (VFITX history)")),
                                          ("Old 3-fund\nbond mix", T(S, "safe", "Old three-fund bond mix"))]),
              ("Multiplier", [(f"{m:g}" + ("\n(IPS)" if m == 2 else ""), T(S, "multiplier", f"Multiplier {m:g}")) for m in (1, 1.5, 2, 2.5, 3, 4)])]
    fig = v.page("Chance the portfolio cannot pay for the reserve in 2033", "Dark bar = the plan in the IPS. Each panel changes one thing and keeps the rest.",
                 note="'Cannot pay' = portfolio below the $430,384 planned reserve for the Treasury ladder at 3.5%. Same simulated futures in every bar. The three panels have different vertical scales.")
    for i, (title, items) in enumerate(panels):
        ax = fig.add_axes([0.05 + i * 0.325, 0.13, 0.29, 0.67])
        v.setup(ax)
        vals = [it["p_short"] for _, it in items]
        cols = [TREAS if bool(it["plan"]) else OTHER for _, it in items]
        ax.bar(range(len(items)), vals, color=cols, width=0.62)
        for k, val in enumerate(vals):
            ax.text(k, val + max(vals) * 0.015, pc(val, 2 if i == 0 else 1), ha="center", va="bottom", fontsize=11, color=v.INK, fontweight="bold")
        ax.set_xticks(range(len(items)), [n for n, _ in items], fontsize=9)
        ax.set_ylim(0, max(vals) * 1.15)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=2 if max(vals) < 0.02 else 0))
        ax.set_title(title, fontsize=12.5, color=v.INK, loc="left")
    v.save(fig, "ips_3_risk.png")


def chart_history(S):
    r = S["replay"]
    d = pd.to_datetime(r["end"] + "-01")
    fig = v.page("The IPS rules replayed on every six-year stretch of real market history",
                 f"Each point is one stretch ({len(r)} of them, ending {d.iloc[0]:%b %Y} to {d.iloc[-1]:%b %Y}): the portfolio value after six years of following the rules.",
                 note="Stock-sleeve returns before July 2011 are modeled from the market. The safe money is assumed to earn 3.5%, not the yields of the time. Stretches overlap, so these are not independent tests.")
    ax = fig.add_axes([0.08, 0.1, 0.8, 0.74])
    v.setup(ax)
    ax.plot(d, r["value_2033"], color=v.BLUE, lw=2)
    ax.axhline(TGT, color=STOCK, lw=2)
    ax.text(d.iloc[-1] + pd.Timedelta(days=60), TGT + 22000, f"{K(TGT)}\nbuffered\nreserve", fontsize=10, va="bottom", color=v.INK)
    ax.axhline(RES, color=v.INK2, lw=1, ls=":")
    ax.text(d.iloc[-1] + pd.Timedelta(days=60), RES - 22000, f"{K(RES)}\nreserve", fontsize=10, va="top", color=v.INK2)
    i = int(r["value_2033"].idxmin())
    ax.annotate(f"worst: {K(r['value_2033'][i])}\n(six years ending {d[i]:%b %Y})", (d[i], r["value_2033"][i]), xytext=(d[i] + pd.Timedelta(days=500), 250000),
                fontsize=10, color=v.INK, arrowprops=dict(arrowstyle="-", color=v.INK2, lw=0.8))
    ax.set_ylim(0, None)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda a, _: K(a)))
    v.save(fig, "ips_4_history.png")


# ---------- pages ----------

def stock_table():
    m = pd.read_csv(os.path.join(o.OUT, "stock", "monthly_returns.csv"), index_col=0, parse_dates=True)
    cols = {"qm": "Quality momentum", "mf": "Magic Formula", "mix": "50/50 of the two (our stock sleeve)", "mm": "Merged version (not used)", "spy": "S&P 500 fund (SPY)"}
    m = m[list(cols) + ["rf"]].dropna()
    rows = []
    for k, name in cols.items():
        r = m[k]
        g = (1 + r).cumprod()
        ex = r - m["rf"]
        dd = (g / np.maximum(g.cummax(), 1) - 1).min()
        rows.append([name, pc(g.iloc[-1] ** (12 / len(r)) - 1, 1), f"{ex.mean() * 12 / (ex.std() * np.sqrt(12)):.2f}", pc(dd), f"${g.iloc[-1]:.1f}"])
    return rows, f"{m.index[0]:%b %Y} to {m.index[-1]:%b %Y}"


def compose(D, S, toc):
    b, f = S["base"], S["f"]
    fac = lambda x: x * FLEX
    plan_short = b["p_short"]
    old = T(S, "bridge", "Old report option C (monthly, old funds)")

    # ---- cover ----
    D.page()
    D.text(D.M, 1.2, "Capital Crew", 14, True, v.BLUE)
    D.text(D.M, 1.55, "The Final Plan for Laura Gao", 26, True, v.DARK)
    D.text(D.M, 2.15, "Built around the submitted IPS, with its backtests", 13, False, v.INK2)
    D.y = 2.75
    D.callout("The IPS is final: CPPI with a multiplier of 2, re-set once a year; start 48% U.S. Treasuries, 26% S&P 500 and Nasdaq index funds, 26% stocks "
              "(Magic Formula and quality momentum); Treasury ladder in January 2033. Everything in this document follows that. Where an older document disagrees, this one replaces it.", 10.5, "Read this first")
    D.p("This is an internal reference for the team, dated 28 November 2026. It is not the Final Report. Your team guide says Wharton does not allow AI-written text to be submitted as your own and "
        "requires AI use to be cited, so write the report in your own words and list the AI help in your Works Cited.", 9.6, v.INK2)
    D.y += 0.15
    D.text(D.M, D.y, "Contents", 13, True)
    D.y += 0.32
    for title, page in toc:
        D.text(D.M + 0.05, D.y, title, 10)
        D.text(D.PW - D.M, D.y, str(page), 10, ha="right")
        D.y += 0.215

    # ---- 1 ----
    D.h1("1. The plan on one page")
    D.h3("What to hold at the start of 2027 ($300,000)")
    g0 = 1 - b["start_treasury"]
    D.table(["Bucket", "Share", "Dollars", "What it is"], [
        ["U.S. Treasuries", pc(b["start_treasury"]), usd(300000 * b["start_treasury"]), "Treasuries that mature by the end of 2032 (details in section 4)"],
        ["S&P 500 and Nasdaq index funds", pc(g0 / 2), usd(150000 * g0), f"Suggested {ip.SP_SHARE:.0%} S&P 500 ({usd(150000 * g0 * ip.SP_SHARE)}) and {1 - ip.SP_SHARE:.0%} Nasdaq-100 ({usd(150000 * g0 * (1 - ip.SP_SHARE))})"],
        ["Selected stocks", pc(g0 / 2), usd(150000 * g0), f"Half quality momentum, half Magic Formula ({usd(75000 * g0)} each)"]],
        [2.0, 0.6, 0.85, 3.4], align=["l", "r", "r", "l"])
    D.p("Shares are shown rounded; the exact start is 48.5 / 25.8 / 25.8, which is the IPS's 48 / 26 / 26.", 8.8, v.INK2)
    D.h3("The rule, every January from 2028 to 2032")
    D.bullets([("Cushion:", "portfolio value (including the present value of any deposit still to come) minus the floor."),
               ("Growth money:", "2 x cushion, never more than the whole portfolio and never below zero. Split half index funds, half stocks."),
               ("Treasuries:", "everything else."),
               ("January 2033:", "buy the Treasury ladder: $50,000 cash for the first payment and one Treasury for each of the other nine.")])
    D.h3("What the backtest of exactly this plan says")
    D.table(["Question", "Answer"], [
        ["Can the portfolio pay for the reserve in 2033?", f"Yes in {pc(1 - plan_short, 1)} of {config.MC_PATHS:,} simulated futures. It falls short in {pc(plan_short, 1)} (about {plan_short * config.MC_PATHS:.0f})."],
        ["And on real market history?", f"All {f['windows']:.0f} six-year stretches from {f['hist_first']} to {f['hist_last']} covered it. The worst ended at {usd(f['replay_worst'])}."],
        ["Left over above the buffered reserve (x), middle outcome", usd(b["x_median"])],
        [f"Laura's facility contribution after keeping {config.FLEX_PCT:.0%} back", f"Middle {usd(fac(b['x_median']), True)}. 80% of futures land between {usd(fac(b['x_p10']), True)} and {usd(fac(b['x_p90']), True)}."],
        ["Biggest assumption", f"The $150,000 arrives in January 2028. If it never does, the reserve is short in {pc(T(S, 'deposit', '2028 deposit never arrives')['p_short'])} of futures."]],
        [2.5, 4.3], align=["l", "l"])
    D.callout(f"Older documents say the reserve is never short (0.00%). That was a test that adjusted every MONTH. Your IPS adjusts once a YEAR, and with yearly adjustment the answer is {pc(plan_short, 1)}. "
              "Use the yearly number.", 10, "The one number that changed")
    D.p("Update: this figure lets the safe money earn a steady 3.5%. Bonds_and_Funds.pdf adds the 2032 Treasury note's real price moves, a floor valued at the lower of 3.5% and the market yield, and the cost of the note ladder. Quote its figures.", 9.4, v.DARK)

    # ---- 2 ----
    D.h1("2. What was confusing, cleared up")
    D.p("Several plans were studied before the IPS was written. Only the last row is yours now.")
    D.table(["Plan you may have seen", "What it was", "Status"], [
        ["Static splits such as 50 / 10 / 40", "One fixed mix", "Studied, not used"],
        ["First CPPI (starts 100% Treasuries)", "No buffer, 2028 deposit not counted", "Studied, not used"],
        ["Steady split 55 / 12.5 / 32.5 with yearly 5-point nudges", "Called the 'adopted plan' in Allocation_Report.pdf", "Replaced by the IPS. Do not present it"],
        ["CPPI option C, monthly", "48 / 26 / 26, equity-income fund, adjusted monthly", "Close, but its results are not yours"],
        ["IPS plan (this document)", "48 / 26 / 26, S&P 500 + Nasdaq, adjusted yearly", "FINAL"]], [2.5, 2.7, 1.7], align=["l", "l", "l"], shade_rows={4: "#eef5fd"})
    D.h2("Corrections to earlier notes, including mine")
    D.table(["Earlier statement", "Correct version"], [
        ["My earlier answer in this chat: the plan is 55 / 12.5 / 32.5 with funded-ratio nudges.", "That was the old report's plan. The IPS plan is CPPI, 48 / 26 / 26."],
        ["Reserve short in 0.00% (old report) or covered in 'effectively 100%' (team Google Doc).", f"True only for monthly adjustment. Yearly: short in {pc(plan_short, 1)}."],
        [f"Option C: middle x {usd(old['x_median'], True)}, 80% range {usd(old['x_p10'], True)} to {usd(old['x_p90'], True)}.", f"IPS plan: middle x {usd(b['x_median'], True)}, 80% range {usd(b['x_p10'], True)} to {usd(b['x_p90'], True)}."],
        ["Chat: the IPS states a 62% Treasury share in 2028.", f"The IPS text you pasted gives no 2028 number. The model's middle value is {pc(b['treasury_2028'])}."],
        ["Chat: IEF or another Treasury fund could be the safe part.", "A fund has no maturity date and did worse than a maturing Treasury note. The like-for-like numbers are in Bonds_and_Funds.pdf."],
        ["Chat: match the WInS holdings to the new choices.", "WInS trading ended and the portfolio was frozen on 6 November. Nothing there can change."],
        ["Google Doc: at a 3.0% yield the 5% buffer covers part of the extra reserve cost.", f"It covers all of it: the note ladder costs {usd(sl.note_ladder_cost(note_rungs(), 0.03))} at 3.0% and the buffered reserve is {usd(TGT)}."],
        ["Old bond and equity funds (VBMFX, VFITX, VFICX, VFINX, VEIPX).", "Measuring tools only. The IPS says Treasuries, S&P 500 and Nasdaq. VEIPX and corporate bonds are not in it."]],
        [3.2, 3.7], align=["l", "l"])
    D.p("In Allocation_Report.pdf, the case facts, data notes and stock backtests (sections 15 to 22) still hold. Its 'adopted plan', nudge rules and CPPI results are superseded.", 9.6)

    # ---- 3 ----
    D.h1("3. How the CPPI rule works")
    D.p(f"The reserve is what ten $50,000 payments cost in January 2033 if bought as Treasuries earning {ip.Y:.1%}: {usd(RES)}. The first $50,000 is due at once; the other nine earn interest while they wait. "
        f"We add a 5% safety buffer: {usd(TGT)}.")
    floor0 = TGT / (1 + ip.Y) ** 6
    fut0 = float(o.FUTURE_PV[0])
    cush = 300000 + fut0 - floor0
    D.h3("January 2027, step by step")
    D.table(["Step", "Calculation", "Amount"], [
        ["Floor", f"{usd(TGT)} divided by 1.035 six times", usd(floor0)],
        ["Value of the coming deposit", "$150,000 divided by 1.035 once", usd(fut0)],
        ["Cushion", f"$300,000 + {usd(fut0)} - {usd(floor0)}", usd(cush)],
        ["Growth money", "2 x cushion", usd(2 * cush)],
        ["Treasuries", f"$300,000 - {usd(2 * cush)}", usd(300000 - 2 * cush)]], [1.8, 3.4, 1.2], align=["l", "l", "r"])
    D.callout("The 48% start only works with TWO assumptions that the IPS does not spell out. (1) The reserve carries a 5% buffer. (2) The committed 2028 deposit counts as safe money. "
              f"Drop (2) and the rule puts 100% in Treasuries in 2027. Drop (1) and it starts at {pc(T(S, 'assumptions', 'No buffer, deposit counted')['start_treasury'])} Treasuries. "
              "State both in the Final Report. They explain your IPS; they do not change it.", 10, "Important")
    D.h3("The floor each January")
    D.table(["Year", "Floor (what the reserve is worth today)", "How to compute the cushion"], [
        [str(y), usd(TGT / (1 + ip.Y) ** (2033 - y)), "portfolio + " + usd(fut0) + " - floor" if y == 2027 else "portfolio (with the deposit, once in) - floor"] for y in ip.YEARS],
        [0.7, 2.7, 3.2], align=["l", "r", "l"])
    D.p("The floor in the IPS is described as 'the base line minimum amount of profit we need to cover the reserve'. In the Final Report, define it precisely: the amount that, held in Treasuries at 3.5%, grows into the buffered reserve by January 2033. It is not profit.")
    D.h3("Does the Treasury share move the way the IPS says?")
    D.bullets([f"After the 2028 deposit it rises above 48% in {pc(f['rose_2028'])} of futures (middle value {pc(b['treasury_2028'])}). In the rest, a very strong 2027 outweighed the deposit.",
               f"In years 2028 to 2031: after a losing year for the growth money, the January trade bought Treasuries {pc(f['bought_after_loss'])} of the time. After a gain above 8%, it sold Treasuries {pc(f['sold_after_big_gain'])} of the time.",
               f"By January 2032 the Treasury share is anywhere from {pc(S['glide']['p10'].iloc[-1])} to {pc(S['glide']['p90'].iloc[-1])} in 8 of 10 futures. In {pc(S['glide']['no_treasury'].iloc[-1], 1)} it is zero, because the rule is capped at 100% growth (no borrowing)."])

    # ---- 4 ----
    D.h1("4. The bonds, funds and stocks")
    D.p("The IPS names categories, not tickers. The names below are our proposed way to carry it out. They are for a competition client, the team decides, and this is not personal investment advice.", 9.6, v.INK2)
    D.h2("Bonds: U.S. Treasuries that mature by the end of 2032")
    D.p("Choose either of these:")
    D.bullets([("Individual Treasuries:", "the U.S. Treasury note 4.125% due 15 November 2032 (CUSIP 91282CFV8). Held to maturity, it repays its face value; it also pays interest twice a year, held as cash until the January re-set."),
               ("One fund that behaves like that:", "iShares iBonds Dec 2032 Term Treasury ETF (IBTM). It holds Treasuries and has an end date in December 2032, unlike an ordinary bond fund. Check its prospectus for how it winds up.")])
    D.p("Why not VBMFX, VFITX, VFICX or IEF? They never mature, so their value can be down on the day you need it, and two of the first three hold corporate or mortgage bonds. "
        "In the like-for-like test in Bonds_and_Funds.pdf the chance of falling short was 1.4% with the 2032 note, 2.1% with an intermediate Treasury fund and 2.4% with a 7-10 year fund.")
    D.p("What the model simplifies: it lets the safe money earn a steady 3.5%. A real Treasury's price still moves before it matures, so selling some in a January trade can bring a little more or less than the model shows. "
        "On 25 November 2026 the 5-year and 7-year Treasury yields were 4.65% and 4.74% (FRED series DGS5 and DGS7), so 3.5% is cautious today. Keep 3.5% as the planning rate: changing it would change the 48% start. If real yields stay higher, that is extra safety.")
    D.h2("Funds: one S&P 500 fund and one Nasdaq-100 fund")
    D.bullets([("S&P 500:", "for example VOO (Vanguard S&P 500 ETF). Backtest data: VFINX, an S&P 500 index fund."),
               ("Nasdaq:", "for example QQQM (Invesco Nasdaq-100 ETF). Backtest data: QQQ since April 1999 and the Nasdaq-100 index before that, which leaves out its small dividends. 'Nasdaq' could also mean the Nasdaq Composite; say Nasdaq-100 in the report.")])
    D.p(f"The IPS sets no split between them. We suggest {ip.SP_SHARE:.0%} / {1 - ip.SP_SHARE:.0%}, with the broader index as the larger part. The choice barely changes the middle outcome. More Nasdaq widens the range and slightly raises the risk.")
    D.table(["S&P 500 / Nasdaq-100", "Middle x", "80% range of x", "Chance short"], [
        [t["test"].replace(" S&P 500", "").replace(" Nasdaq-100", "") + (" (suggested)" if t["plan"] else ""), usd(t["x_median"], True), f"{usd(t['x_p10'], True)} to {usd(t['x_p90'], True)}", pc(t["p_short"], 1)]
        for _, t in T(S, "funds").iterrows() if t["note"] != "not in the IPS"], [2.2, 1.2, 2.0, 1.2])
    D.p(f"History {f['hist_first']} to {f['hist_last']}: S&P 500 fund {pc(f['sp_cagr'], 1)} a year with {pc(f['sp_vol'])} volatility; Nasdaq-100 {pc(f['ndx_cagr'], 1)} with {pc(f['ndx_vol'])}. "
        "The simulation does not assume Nasdaq keeps beating the market. It only keeps how strongly the funds move with it (beta "
        f"{f['beta_funds']:.2f}) and their ups and downs.", 9.6)
    D.h2("Stocks: half quality momentum, half Magic Formula")
    rows, span = stock_table()
    D.p(f"Stock backtests, {span}, same months for every row, trading costs included. These are re-used from the full stock backtest, not re-run today.", 9.6)
    D.table(["Strategy", "Return / year", "Sharpe", "Worst drop", "$1 grew to"], rows, [3.0, 1.1, 0.8, 1.0, 1.0], shade_rows={2: "#eef5fd"})
    D.bullets([("Quality momentum:", "ranks 12-month price strength (skipping the latest month) after removing market, size and value effects, keeps financially strong firms, holds 20 names, re-ranked monthly."),
               ("Magic Formula:", "ranks return on capital plus earnings yield, skips the weaker half on momentum, holds 25 names of at least $5 billion for 12 months each. No financials, real estate or utilities."),
               ("Honest limits:", "the 50/50 mix's edge over what common risk factors explain is not statistically significant, and results before 2019 are flattered because many delisted companies are missing from the price data."),
               ("Safety does not rest on it:", f"with none of the backtested edge, the chance short is still {pc(T(S, 'stock_edge', 'Stock picks keep 0% of their backtested edge')['p_short'], 1)}; only the middle x falls, to {usd(T(S, 'stock_edge', 'Stock picks keep 0% of their backtested edge')['x_median'], True)}."),
               ("Timing wording:", "the once-a-year step in the IPS is the CPPI re-set. The stock rules as tested re-rank monthly inside the stock bucket. Say both clearly in the report. Yearly stock re-ranking was not tested."),
               ("Names:", "do not use the October list for 2027. Re-run the screens in January 2027.")])
    D.image_page("Chart A. The stock strategies against the S&P 500 (from the full stock backtest)", os.path.join(TEAM, "13_stock_growth.png"), [
        ("What it shows.", "Growth of $1 for each stock strategy and its comparisons. Full detail, including every setting tried, is in sections 15 to 22 of Allocation_Report.pdf.")])

    # ---- 5 ----
    D.h1("5. Results of the IPS plan")
    D.p(f"{config.MC_PATHS:,} six-year futures, built from six-month blocks of real {f['hist_first']} to {f['hist_last']} returns and tilted into seven market scenarios. The scenario odds are the team's judgment, not data. "
        "x = portfolio in January 2033 minus the buffered reserve, never below zero.")
    sm = S["summary"]
    D.table(["Market scenario", "Odds", "Treasuries 2028", "Middle x", "80% range of x", "Chance short"], [
        [r.scenario, pc(r.probability), pc(r.treasury_2028), usd(r.x_median, True), f"{usd(r.x_p10, True)} to {usd(r.x_p90, True)}", pc(r.p_short, 1)] for r in sm.itertuples()],
        [1.7, 0.6, 1.0, 0.9, 1.6, 0.9])
    D.p(f"The buffer is dipped into in {pc(b['p_buffer_used'], 1)} of futures: the portfolio ends below {usd(TGT)}, usually still above the {usd(RES)} planned reserve. "
        f"The single worst of the {config.MC_PATHS:,} futures ended at {usd(b['worst_value'])}; 99% ended above {usd(b['value_p1'])}.")
    D.h2("From the old report's option C to your IPS")
    br = T(S, "bridge")
    D.table(["Version", "Middle x", "80% range of x", "Chance short"], [
        [t["test"], usd(t["x_median"], True), f"{usd(t['x_p10'], True)} to {usd(t['x_p90'], True)}", pc(t["p_short"], 1)] for _, t in br.iterrows()], [3.4, 1.0, 1.7, 1.0])
    D.image_page("Chart 1. Holdings by year", os.path.join(TEAM, "ips_1_holdings.png"), [
        ("What it shows.", "The middle split each January. Funds and stocks are equal by rule. The middle of each bucket is shown, so a bar is not any single future."),
        ("Why it matters.", "Your portfolio will not stay 48 / 26 / 26. It rises in Treasuries after the deposit, then follows the markets.")])
    D.image_page("Chart 2. Value against the floor", os.path.join(TEAM, "ips_2_value.png"), [
        ("What it shows.", "The space between the portfolio and the floor is the cushion, and the rule invests twice that. In January 2027 the floor line already subtracts the coming deposit.")])

    # ---- 6 ----
    D.h1("6. How safe is it? The tests")
    D.p("Four checks: real periods year by year, a sudden crash, wrong assumptions, then two charts on what changes the risk and on all of real history.", 9.6)
    D.h2("Four real periods, year by year")
    D.p("Each column replays calendar years of history as if they were 2027 to 2032: the dot-com bust, a period ending in the 2008 crash, one ending in the 2022 fall, and a recent one. Each cell shows the portfolio in January and the share put in Treasuries.", 9.6)
    w = S["walkthrough"]
    names = list(w["example"].unique())
    heads = ["Plan year"] + [f"{int(w[w.example == n]['market_year'].iloc[0])} to {int(w[w.example == n]['market_year'].iloc[0]) + 5}" for n in names]
    trs = []
    for yr in ip.YEARS + [2033]:
        row = [str(yr)]
        for n in names:
            r = w[(w.example == n) & (w.plan_year == yr)].iloc[0]
            row.append(f"{usd(r.value_january, True)} at the end" if yr == 2033 else f"{usd(r.value_january, True)}  |  {pc(r.treasury_share)} T")
        trs.append(row)
    D.table(heads, trs, [0.8, 1.5, 1.5, 1.5, 1.5], size=8.4, align=["l", "r", "r", "r", "r"])
    D.p(f"All four ended above {usd(TGT)}. The first (dot-com) column shows the weak point: after three strong years the rule held very little in Treasuries just before the fall, but the cushion built up earlier absorbed it.", 9.6)
    D.h2("A sudden crash between adjustments")
    D.p("Test: the growth money falls by a set amount in one year, and earns 7% in every other year. It is the gap risk the IPS mentions.")
    cr = S["crash"]
    D.table(["One-year fall in growth money", "Crash in 2027", "Crash in 2029", "Crash in 2032"], [
        [pc(fall)] + [f"{usd(r.value_2033, True)} ({'reserve covered' if r.covers_ladder else 'SHORT'})" for r in cr[cr.fall == fall].itertuples()] for fall in cr.fall.unique()],
        [1.9, 1.7, 1.7, 1.7])
    D.p("With a multiplier of 2, the floor holds unless the growth money loses about 48% or more between two January re-sets. Since half the growth money is stocks, this is a bad year but not an impossible one.")
    D.need(3.4)
    D.h2("What if an assumption is wrong?")
    D.table(["Change", "Treasury start", "Middle x", "Chance short"], [
        [t["test"], pc(t["start_treasury"]), usd(t["x_median"], True), pc(t["p_short"], 1)] for g_ in ("assumptions", "yield", "stock_edge", "deposit") for _, t in T(S, g_).iterrows() if not (g_ != "assumptions" and t["plan"])],
        [3.8, 1.1, 0.9, 1.0])
    D.p("Middle x is measured above that row's own buffered reserve. In the rows with a different Treasury yield, the yield changes the whole plan from day one, including the starting split.", 8.8, v.INK2)
    D.callout(f"The 2028 deposit is the assumption that matters most. The plan counts on it from day one. If it never arrived, the reserve would be short in {pc(T(S, 'deposit', '2028 deposit never arrives')['p_short'])} of futures. "
              "No mix of safe money could rescue it: $300,000 at 3.5% grows to about $369,000, below the reserve. But counting the deposit does mean more is invested in 2027. The case states the contribution as given. Say that you rely on it.", 10)

    D.image_page("Chart 3. What changes the risk", os.path.join(TEAM, "ips_3_risk.png"), [
        ("Yearly adjustment.", f"It costs a little safety: {pc(plan_short, 1)} against {pc(T(S, 'frequency', 'Every month (old report)')['p_short'], 1)} monthly. The IPS is yearly, so report the yearly figure and name sudden declines as the risk, as the IPS already does."),
        ("Safe money.", "Maturing Treasuries do best. This middle panel overstates the gap: it compares funds whose prices move with safe money that earns a steady 3.5%. Bonds_and_Funds.pdf has the fair test."),
        ("Multiplier.", "2 sits where risk is still small. At 3 the chance short is many times higher. This backs the choice in the IPS.")])
    D.image_page("Chart 4. Real market history", os.path.join(TEAM, "ips_4_history.png"), [
        ("What it shows.", f"No stretch ended below the reserve. The middle left-over was {usd(f['replay_median_x'], True)}. The worst single rebalance-year loss for the growth money was {pc(abs(f['worst_growth_year']))}, close to the danger level of about 48% from the crash test.")])
    # ---- 7 ----
    D.h1("7. The operating reserve and the 2033 ladder")
    D.p("The case asks for the reserve's size, what it holds, how that changes, and what 'high degree of certainty' means.")
    D.p(f"Size: about {usd(sl.note_ladder_cost(note_rungs(), ip.Y))} at {ip.Y:.1%} yields (the floor math uses {usd(RES)}, plus 5%). Holds: cash and U.S. Treasury notes and bonds, no stocks or funds. "
        "Nothing is traded after purchase.")
    L = note_rungs()
    rungs = [["2033", "Cash on hand", "none", "$50,000"]]
    for r in L.itertuples():
        rungs.append([str(r.payment_year), f"{r.kind} {r.coupon * 100:g}% due {r.maturity:%b %Y}, {r.cusip}", usd(r.face), usd(r.cash_for_payment)])
    D.table(["Payment (January)", "Rung", "Face value to buy", "Cash ready"], rungs, [1.0, 3.5, 1.1, 1.1], align=["l", "l", "r", "r"])
    D.p("Cash ready = the maturing rung plus that year's interest from it and later rungs, held until the January payment. Face value is what is repaid, not the price.", 9.4)
    D.h3("If 2033 yields are different from 3.5%")
    v_end = S["R"]["v"]
    D.table(["Yield in January 2033", "Note ladder costs", "Chance the portfolio cannot pay it"], [
        [pc(y_, 1), usd(sl.note_ladder_cost(L, max(y_, 1e-9))), pc(float((v_end < sl.note_ladder_cost(L, max(y_, 1e-9))).mean()), 1)] for y_ in (0.0, 0.027, 0.030, 0.035)], [2.0, 1.6, 2.6])
    D.p("It costs more than the planning figure because money arrives early and face value is bought in $1,000 steps. The 5% buffer covers it down to a yield of about 2.7%.", 9.4)
    D.need(1.35)
    D.h3("A definition of 'high degree of certainty' you can defend")
    D.callout(f"Suggested: the reserve is fully paid for in at least 99% of tested futures before 2033, and after the January 2033 purchase every payment is matched to its own Treasury held to maturity. "
              f"With steady 3.5% safe money: {pc(1 - plan_short, 1)} of futures against {usd(RES)}, {pc(float((S['R']['v'] >= sl.note_ladder_cost(note_rungs(), ip.Y)).mean()), 1)} against the note ladder's cost. Bonds_and_Funds.pdf has stricter figures. The team must choose the standard. "
              "Avoid 'guaranteed' for 2027 to 2032 (your pitch uses the word): only a Treasury held to maturity is backed that way, and the pre-2033 plan can fall short.", 10)

    # ---- 8 ----
    D.h1("8. Facility contribution and co-sponsors")
    D.p(f"Suggested rule: Laura contributes {FLEX:.0%} of whatever is left above the buffered reserve and keeps {config.FLEX_PCT:.0%} for flexibility. The 20% is a team choice.")
    D.h2("What we expect today (before any money is invested)")
    D.table(["Outcome", "Left over (x)", "Facility contribution (80%)"], [
        ["Weak market (10th percentile)", usd(b["x_p10"]), usd(fac(b["x_p10"]))],
        ["Lower quarter", usd(b["x_p25"]), usd(fac(b["x_p25"]))],
        ["Middle", usd(b["x_median"]), usd(fac(b["x_median"]))],
        ["Upper quarter", usd(b["x_p75"]), usd(fac(b["x_p75"]))],
        ["Strong market (90th percentile)", usd(b["x_p90"]), usd(fac(b["x_p90"]))]], [3.0, 1.6, 2.0])
    D.p(f"So today: 80% confidence of a contribution between about {usd(fac(b['x_p10']), True)} and {usd(fac(b['x_p90']), True)}, and 90% confidence of at least {usd(fac(b['x_p10']), True)}, under this model.")
    D.h2("What Laura should tell co-sponsors in 2031")
    D.p("She speaks to them in 2031, when she can see her real portfolio. A range set from that value is much better than one fixed today. In January 2031 compute:")
    D.callout(f"S = 1.0712 x (portfolio value in January 2031) - {usd(TGT)}. This is the surplus over the floor, carried forward two years at 3.5%.\n", 10.5)
    D.p(f"Then quote {FLEX * f['cs_r10']:.2f} x S to {FLEX * f['cs_r90']:.2f} x S as the facility contribution, with 80% confidence (these already include the 20% hold-back). "
        f"The middle estimate is {FLEX * f['cs_r50']:.2f} x S. If S is near zero or below, promise no facility contribution. That happened in {pc(f['cs_p_no_surplus'], 1)} of futures.")
    cs = S["cosponsor"]
    ex = []
    for val in (480000, 550000, 650000, 750000):
        s = (1 + ip.Y) ** 2 * val - TGT
        ex.append([usd(val), usd(s), f"{usd(FLEX * f['cs_r10'] * s, True)} to {usd(FLEX * f['cs_r90'] * s, True)}", usd(FLEX * f["cs_r50"] * s, True)])
    D.table(["Portfolio in Jan 2031", "S", "Range to quote (80%)", "Middle"], ex, [1.7, 1.2, 2.2, 1.0])
    D.p(f"Check: across five groups of futures, from small surplus to large, the real result fell inside this range {pc(cs['inside'].min())} to {pc(cs['inside'].max())} of the time. This tests the rule inside the model only. "
        "Before quoting in 2031, re-run the model with that day's portfolio, yields and market view.", 9.6)
    D.h3("Points to cover in the co-sponsor message (write it yourselves)")
    D.bullets(["The ten operating payments come first and do not depend on co-sponsors.",
               "A dollar range, its confidence level and its date; it is an estimate, not a fixed pledge.",
               "Good markets raise it; bad markets lower it, even below the range."], after=0.0)

    # ---- 9 ----
    D.h1("9. Your IPS, line by line")
    D.table(["What the IPS says", "What the backtest shows", "In the Final Report"], [
        ["Payments funded with a high degree of certainty.", f"{pc(1 - plan_short, 1)} simulated; all historical stretches.", "Define the number and explain the test."],
        ["Floor and cushion; cushion = value above floor.", "Gives 48% only if the 2028 deposit's present value counts and the reserve has a 5% buffer.", "State both assumptions and show the January 2027 arithmetic."],
        ["Every year invest double the cushion; rest in Treasuries.", "Tested yearly. Capped at 100%.", "Say no borrowing is used."],
        ["A higher multiplier raises gains and losses.", "Confirmed (Chart 3 and tests).", "Show multiplier 2 against others."],
        ["Sudden declines can hurt before the next adjustment.", "The floor holds unless growth money loses about 48% between re-sets.", "Give this number."],
        ["48% Treasuries, 26% S&P 500 and Nasdaq funds, 26% stocks.", "Reproduced: 48.5 / 25.8 / 25.8.", "Name the funds and the S&P / Nasdaq split."],
        ["Magic Formula and quality momentum; crash and value-trap risk.", "Backtested; edge not statistically proven.", "Show results with their limits."],
        ["Only the surplus carries market risk.", "Growth money is twice the cushion, so more than the surplus is invested. The surplus takes losses first, up to the 48% limit.", "Explain it this way so the claim is accurate."],
        ["Conservative co-sponsor range with a stated confidence.", "Today's range and a 2031 rule.", "Use section 8."],
        ["After the second deposit the Treasury share rises, then drifts: down after gains, up after losses.", f"Rises in {pc(f['rose_2028'])} of futures; moves as described in about {pc(min(f['bought_after_loss'], f['sold_after_big_gain']))} or more of cases tested.", "Show Chart 1. 'Gains' means beating the floor's 3.5% growth."],
        ["January 2033 ladder, one rung per payment, held to maturity.", "Costed rung by rung.", "Use section 7."],
        ["Reviewed every year with our Python analysis.", "ips_plan.py runs the whole test.", "Describe the yearly check."],
        ["Pitch: 'guaranteed'; funds and stocks 'from backtested strategies'.", "Before 2033 nothing is guaranteed. The index funds were backtested but not picked by a strategy.", "Use 'high degree of certainty'; describe the funds as broad index funds."]],
        [2.4, 2.4, 2.1], align=["l", "l", "l"], size=8.2)

    # ---- 10 ----
    D.h1("10. What to do before 4 December")
    D.h2("Urgent")
    D.bullets([("School documentation:", "the template needs a letter on school letterhead signed by a school administrator, with the advisor and every student named. It is due 4 December with the Final Report. Ask now."),
               ("Final Report requirements:", "the guide says they are released at the start of Week 7. They were not in the files shared for this document, so nothing here has been checked against them. Get them from SurveyMonkey Apply and read them first."),
               ("WInS record:", "export the frozen holdings and trade history.")])
    D.h2("Be ready to explain WInS honestly")
    od = pd.read_csv(os.path.join(o.OUT, "orders.csv"))
    D.p(f"The repo holds a planned order list for 21 October: {len(od)} stocks, about {usd(od['value'].sum())} ({', '.join(od['ticker'])}). We have not seen what was actually filled, or whether any Treasuries or funds were bought. "
        f"If those orders filled in a $300,000 account, stocks were about {pc(od['value'].sum() / 300000)} against the IPS's 26%. If so, say it plainly and explain why (these orders came before the IPS was final). Do not recast past trades to fit. WInS gains or losses never enter Laura's projections.")
    D.h2("Final Report outline from the case")
    D.bullets(["Reserve size, make-up, how it changes, your certainty definition, how it was tested, assumptions (sections 3, 6, 7).",
               "Facility contribution, how much flexibility she keeps and why (section 8).",
               "Co-sponsor range, confidence, effect of good and bad markets, draft message (section 8).",
               "Inflation: the payments are fixed in dollars by the case. For the facility, discuss what the dollars will buy by 2033 (at an assumed 2.5% a year, $1 in 2033 is worth about 84 cents in 2026).",
               "Outside funding: none is used for the ten payments. Taxes and Taiwan legal matters are out of scope.",
               "Sources and AI use in the Works Cited."])
    D.h2("Assumptions and limits of this model")
    D.bullets([f"Planning yield {ip.Y:.1%} for the floor, the safe money and the ladder. No trading costs or fund fees on the January re-sets (stock backtests include trading costs). No taxes, per the case.",
               "Re-sets happen on 1 January. Within a year Treasuries, funds and stocks drift; the S&P 500 and Nasdaq mix is held steady month to month.",
               f"Scenario odds are judgment. Returns come from {f['hist_first']} to {f['hist_last']}. The stock sleeve has real backtest results only from July 2011 ({f['stock_live_months']:.0f} months); earlier months are modeled. Half of its backtested edge is kept.",
               "A simulation cannot promise anything. A future unlike the past can do worse than every test here."])
    D.p("To re-run: ips_plan.py, then ips_report.py. Results are saved in output/ips/. Older files and reports are unchanged.", 9.0, v.INK2, after=0.0)


def main():
    S = load()
    for fn in (chart_glide, chart_value, chart_risk, chart_history):
        fn(S)
    toc = [("", 0)] * 11
    found = None
    for _ in range(3):
        D = rp.Doc(PDF)
        D.foot = "Final plan, matched to the submitted IPS"
        compose(D, S, toc)
        D.done()
        new = [(t, p) for t, p in D.found if not t.startswith("Chart ")]
        if new == found:
            break
        found = toc = new
    print(PDF, D.n, "pages")


if __name__ == "__main__":
    main()
