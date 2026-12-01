# Builds output/team/Bonds_and_Funds.pdf: exactly what each sleeve holds before and after 2033, and the backtests behind it.
# Run: .venv/bin/python sleeves.py && .venv/bin/python sleeves_report.py
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
import ips_plan as ip  # noqa: E402
import optimize as o  # noqa: E402
import report as rp  # noqa: E402
import sleeves as sl  # noqa: E402
import visuals as v  # noqa: E402

TEAM = v.OUT
PDF = os.path.join(TEAM, "Bonds_and_Funds.pdf")
OTHER = "#b9c4d0"
usd, K = rp.usd, v.K
SAFE_PICK = sl.NOTE_PICK
RULE_PICK = "The lower of 3.5% and the market yield"


def pc(x, d=0):
    return f"{x * 100:.{d}f}%"


def load():
    read = lambda n: pd.read_csv(os.path.join(sl.OUT, n + ".csv"))
    S = {n: read(n) for n in ("fund_candidates", "nasdaq_choice", "safe_money_sim", "floor_rules", "safe_money_history", "after_2033")}
    S["series"] = pd.read_csv(os.path.join(sl.OUT, "safe_money_history_series.csv"), index_col=0, parse_dates=True)
    S["meta"] = pd.read_csv(os.path.join(sl.OUT, "after_2033_meta.csv"), index_col=0)["value"].to_dict()
    S["sec"] = sl.treasury_securities()
    S["paths"] = ip.run_paths()
    return S


def row(df, **kw):
    for k, val in kw.items():
        df = df[df[k] == val]
    assert len(df) == 1, kw
    return df.iloc[0]


# ---------- charts ----------

def bars(ax, labels, vals, picked, fmt):
    v.setup(ax, grid="x")
    y = np.arange(len(vals))[::-1]
    ax.barh(y, vals, color=[v.DARK if p else OTHER for p in picked], height=0.62)
    for yy, val in zip(y, vals):
        ax.text(val + max(vals) * 0.012, yy, fmt(val), va="center", fontsize=11, fontweight="bold", color=v.INK)
    ax.set_yticks(y, labels, fontsize=10.5)
    ax.set_xlim(0, max(vals) * 1.14)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    if max(vals) < 0.1:
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1))


def chart_safe(S):
    m = S["safe_money_sim"].iloc[1:]
    fig = v.page("Which safe investment leaves the least chance of missing the reserve?", "Chance the portfolio is below the $430,384 reserve in 2033. Dark bar = our pick.",
                 size=(13.5, 6.4), note="Same simulated futures for every bar. Yields start at 3.5% and move as they did in 1993-2026, with the average drift removed. Floor valued at a fixed 3.5% in this chart. Bills and funds are comparisons only.")
    ax = fig.add_axes([0.28, 0.12, 0.67, 0.7])
    bars(ax, list(m["option"]), list(m["p_short"]), [o_ == SAFE_PICK for o_ in m["option"]], lambda x: pc(x, 1))
    v.save(fig, "sleeve_1_safe.png")


def chart_safe_history(S):
    s = S["series"]
    fig = v.page("What each safe choice delivered, against the yield you could lock on day one",
                 "Each point is a six-year stretch of real history. Zero = earning the first day's Treasury yield for all six years. Below zero = less money than that.",
                 note="The note line is a six-year note bought at face, interest reinvested each January, priced from FRED 5 and 7 year yields. VFITX is the real fund's record.")
    ax = fig.add_axes([0.07, 0.11, 0.9, 0.7])
    v.setup(ax)
    for col, c, lab in ((sl.NOTE_PICK, v.INK, "Treasury note held to maturity"), ("Intermediate Treasury fund (VFITX, actual)", v.DARK, "Intermediate Treasury fund"),
                        ("7-10 year Treasury fund (from yields)", v.MID, "7-10 year Treasury fund"),
                        ("3-month Treasury bills, rolled", v.ORANGE, "3-month bills, rolled")):
        ax.plot(s.index, s[col], color=c, lw=2, label=lab)
    ax.axhline(0, color=v.INK, lw=1.4)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, frameon=False, fontsize=11)
    ax.set_xlabel("Six-year stretch ending in", color=v.INK2)
    v.save(fig, "sleeve_2_safe_history.png")


def chart_after(S):
    a = S["after_2033"]
    m = S["meta"]
    fig = v.page("After 2033: how often could each choice make all ten payments?", f"Each was given about what the note ladder would have cost on the starting date. {int(a['windows'].iloc[0])} ten-payment stretches of real history.",
                 size=(13.5, 6.4), note=f"Starting dates {m['first_start']} to {m['last_start']}; stretches overlap. The ladder is 100% because each payment is matched to a Treasury, not because markets were kind.")
    ax = fig.add_axes([0.28, 0.12, 0.67, 0.7])
    bars(ax, list(a["choice"]), list(a["all_paid"]), list(a["by_construction"].astype(bool)), lambda x: pc(x) if x == 1 else pc(x, 1))
    v.save(fig, "sleeve_3_after.png")


# ---------- pages ----------

def security(S, cusip):
    return row(S["sec"], cusip=cusip)


def ladder_rows(S):
    L = sl.note_ladder(S["sec"])
    rows = [["Jan 2033", "Cash", "none", "none", "$50,000"]]
    for r in L.itertuples():
        rows.append([f"Jan {r.payment_year}", f"{r.kind} {r.coupon * 100:g}% due {r.maturity:%d %b %Y}", r.cusip, usd(r.face), usd(r.cash_for_payment)])
    rows.append(["Total", "$500,000 of payments", "", usd(L.face.sum()), usd(config.PAYMENT + L.cash_for_payment.sum())])
    return rows


def compose(D, S, toc):
    sim, floors, nc, fc, after, meta = (S[k] for k in ("safe_money_sim", "floor_rules", "nasdaq_choice", "fund_candidates", "after_2033", "meta"))
    det = S["paths"]["det"]
    g0 = float(det["share"][0, 0])
    grow0, safe0 = 300000 * g0, 300000 * (1 - g0)
    z = row(S["sec"], cusip="91282CFV8")
    start35 = "Yields start at 3.5%"
    today_label = [s for s in floors["start"].unique() if "today" in s][0]
    today = today_label.split("today's ")[1]
    fl = lambda start, rule: row(floors, start=start, floor_rule=rule)
    ideal = sim.iloc[0]["p_short"]

    # ---- 1: the answer ----
    D.page()
    D.found.append(("1. The answer", D.n))
    D.text(D.M, 0.8, "Capital Crew  |  Laura Gao plan  |  30 November 2026", 10, True, v.BLUE)
    D.text(D.M, 1.08, "Exactly what each sleeve holds", 21, True, v.DARK)
    D.y = 1.65
    D.h3("Before 2033 (January 2027 to December 2032)")
    D.table(["Sleeve", "Holding", "Identifier", "Jan 2027", "Share"], [
        ["Bonds (safe money)", "U.S. Treasury Note 4.125% due 15 Nov 2032", f"CUSIP {sl.NOTE_CUSIP}", usd(safe0), pc(1 - g0, 1)],
        ["Funds", "Vanguard S&P 500 ETF", "VOO", usd(grow0 * 0.5 * sl.SP_SHARE), pc(g0 * 0.5 * sl.SP_SHARE, 1)],
        ["Funds", "Invesco Nasdaq-100 ETF", "QQQM", usd(grow0 * 0.5 * (1 - sl.SP_SHARE)), pc(g0 * 0.5 * (1 - sl.SP_SHARE), 1)],
        ["Stocks", "Half quality momentum, half Magic Formula", "names picked Jan 2027", usd(grow0 * 0.5), pc(g0 * 0.5, 1)]],
        [1.35, 2.5, 1.45, 0.85, 0.6], align=["l", "l", "l", "r", "r"])
    D.p("The Jan 2027 amount is money invested, not face value. Backup for the note: the iShares iBonds Dec 2032 Term Treasury ETF (IBTM). Equal substitute for VOO: IVV.", 9.2)
    D.h3("After 2033 (January 2033 to January 2042)")
    D.p("Bonds: $50,000 cash plus nine regular Treasury notes and bonds. Funds: none. Stocks: none. The reserve is only cash and Treasuries. Interest from the later rungs helps pay earlier years, so each face value is below $50,000.", 9.8)
    D.table(["Payment", "Note or bond to buy", "CUSIP", "Face value", "Cash ready"], ladder_rows(S),
            [0.7, 2.7, 1.0, 0.9, 0.9], size=8.2, align=["l", "l", "l", "r", "r"])
    ladder = sl.note_ladder(S["sec"])
    D.p(f"Cash ready = the maturing rung plus that year's interest from it and all later rungs. At a 3.5% yield the whole ladder, with the first $50,000, costs about {usd(sl.note_ladder_cost(ladder, ip.Y))}. Face value is what is repaid, not the price. Confirm prices with a broker before any real purchase.", 9.2)
    D.callout("The sleeve choices are our recommendation. Your IPS fixes the categories (Treasuries, S&P 500 and Nasdaq index funds, two stock strategies, a 2033 ladder). The tickers, CUSIPs and the 60 / 40 fund split are the team's call to confirm. "
              "WInS is frozen, so none of this changes your WInS portfolio. This is competition analysis, not personal financial advice.", 9.0)

    # ---- 2: funds ----
    D.h1("2. Funds sleeve: the backtests")
    D.h2("S&P 500: the real funds against each other")
    cols = ["Fund", "Period", "Return / yr", "Worst drop", "Tracking error", "Fee / yr"]

    def fund_rows(tests, pick):
        out, shade = [], {}
        for t in tests:
            for r in fc[fc.test == t].itertuples():
                if r.fund == pick:
                    shade[len(out)] = "#eef5fd"
                out.append([r.fund, f"{r._2} to {r.to}", pc(r.cagr, 2), pc(r.max_drop), "benchmark" if r.fund == r.base else pc(r.tracking_error, 2),
                            f"{r.fee:g}%"])
        return out, shade
    rows, shade = fund_rows(["sp_since_2010", "sp_since_2000"], "VOO")
    D.table(cols, rows, [0.8, 1.9, 1.0, 0.9, 1.1, 0.7], shade_rows=shade)
    D.p("All four track the same index and moved almost identically (correlation above 0.999). The gaps in return are small and follow the fees. VOO and IVV are tied at the lowest fee; we use VOO. The worst drops use month-end values, so daily falls were deeper.")
    D.h2("Nasdaq: the real funds against each other")
    rows, shade = fund_rows(["ndq_since_2020", "ndq_since_2003"], "QQQM")
    D.table(cols, rows, [0.8, 1.9, 1.0, 0.9, 1.1, 0.7], shade_rows=shade)
    D.p("QQQM and QQQ follow the Nasdaq-100; QQQM costs less. ONEQ follows the broader Nasdaq Composite and earned less over both periods, with similar swings. Past returns do not show which index will earn more.")
    D.h2("Nasdaq-100 or Composite inside your plan?")
    D.p("Past return is a poor guide, so we also ran the whole IPS plan with each. The simulation ignores any extra return either index earned over the market.", 9.4)
    D.table(["Nasdaq index (with 60% S&P 500)", "Middle x", "80% range of x", "Chance short", "Worst real stretch"], [
        [n, usd(r["x_median"], True), f"{usd(r['x_p10'], True)} to {usd(r['x_p90'], True)}", pc(r["p_short"], 2), usd(r["replay_worst"], True)]
        for n in ("Nasdaq-100", "Nasdaq Composite") for r in [row(nc, nasdaq=n, sp_share=sl.SP_SHARE)]], [2.4, 0.9, 1.5, 1.0, 1.1])
    D.p("It is a near tie: the Composite is very slightly less risky. We use the Nasdaq-100 through QQQM for its lower fee (0.15% against ONEQ's 0.21%). Either one fits the IPS wording.")
    D.h2("How much S&P 500 and how much Nasdaq-100?")
    D.table(["S&P 500 / Nasdaq-100", "Return / yr", "Worst drop", "Middle x", "Chance short", "Worst real stretch"], [
        [f"{r.sp_share:.0%} / {1 - r.sp_share:.0%}" + (" (ours)" if abs(r.sp_share - sl.SP_SHARE) < 1e-9 else ""), pc(r.funds_cagr, 1), pc(r.funds_drop), usd(r.x_median, True), pc(r.p_short, 2), usd(r.replay_worst, True)]
        for r in nc[nc.nasdaq == "Nasdaq-100"].itertuples()], [1.6, 1.1, 1.1, 0.9, 0.9, 1.1])
    D.p("Return and worst drop are history, November 1993 to September 2026. The backtest does not pick a winner. The simulation prefers more S&P 500 by a small margin; the worst real stretch ended highest at 60 / 40; history alone favors more Nasdaq but with falls as deep as 81%. "
        "Your IPS requires both, so 60 / 40 is a judgment: the broader index is the larger part.")

    # ---- 3: safe money ----
    D.h1("3. Bonds sleeve before 2033: the backtests")
    D.p("Ways to hold the safe money, each run through the whole IPS plan with Treasury yields that move. This is a stricter test than the earlier one, which let the safe money earn a steady 3.5%. Bills and the two modeled funds are comparisons, not part of the plan.")
    D.table(["Safe money choice", "Safe money after 6 years (1st to 99th pct)", "Middle x", "Chance short"], [
        [r.option, f"{pc(r.safe_p1)} to {pc(r.safe_p99)} total", usd(r.x_median, True), pc(r.p_short, 1)] for r in sim.itertuples()], [2.8, 2.3, 0.8, 0.9], shade_rows={1: "#eef5fd"})
    D.p("The second column is what safe money left untouched for six years earned. The note's result varies only because its interest is reinvested at later rates. The 'interest left as cash' row is the cautious case where none of it is ever reinvested.", 8.8, v.INK2)
    D.p(f"The 2032 note leaves the least chance of falling short, with IBTM about equal: {pc(row(sim, option=SAFE_PICK)['p_short'], 1)} against "
        f"{pc(row(sim, option='Intermediate Treasury fund (about 5 years)')['p_short'], 1)} for an intermediate fund, {pc(row(sim, option='7-10 year Treasury fund (like IEF)')['p_short'], 1)} for a 7-10 year fund "
        f"and {pc(row(sim, option='3-month Treasury bills, rolled')['p_short'], 1)} for bills.")
    hs = S["safe_money_history"]
    D.h2("The same history in numbers")
    D.table(["Choice", "Stretches", "Worst", "Middle", "Best", "Share more than 2% short"], [
        [r.option, str(r.windows), pc(r.worst_miss, 1), pc(r.median_miss, 1), pc(r.best_miss, 1), pc(r.share_short_by_2pct, 1)] for r in hs.itertuples()], [2.7, 0.8, 0.9, 0.9, 0.7, 1.1])
    D.p("Each figure compares the result with earning the first day's yield for six years. The note stayed close to it. Stretches overlap and are not independent tests.", 9.0, v.INK2)

    D.image_page("Chart 1. Safe-money choices", os.path.join(TEAM, "sleeve_1_safe.png"), [
        ("What it shows.", "The note and IBTM are close. Leaving the note's interest as cash costs a little. Bills are worst because their interest can fall away.")])
    D.image_page("Chart 2. The same question with real history", os.path.join(TEAM, "sleeve_2_safe_history.png"), [
        ("What it shows.", "The funds often beat the day-one yield and bills usually fell short of it. Both sometimes missed badly. The note held to maturity stayed close. For money that must be there on a date, the misses matter more.")])
    # ---- 4: floor rule ----
    D.h1("4. One change to how you compute the floor")
    D.p("A Treasury note pays set amounts if held to maturity, but its price moves before then. Your yearly rule uses that price. If yields fall, the note looks more valuable today and the cushion looks bigger, yet the money will grow more slowly than 3.5% from then on. A floor fixed at 3.5% misses this.")
    D.callout(f"Recommended: each January, value the floor and the coming deposit at the LOWER of 3.5% and the current Treasury yield to 2033. While yields stay above 3.5% (they are about {today} now) nothing changes and you start at 48%. "
              "If yields drop below 3.5%, the floor rises and the rule moves money to safety. Your IPS does not name a discount rate, so this fits it. State it as an assumption.", 10)
    D.table(["Starting yields", "Floor valued at", "Treasury start", "Middle x", "80% range of x", "Chance short"], [
        [r.start.replace("Yields start ", ""), r.floor_rule, pc(r.start_treasury), usd(r.x_median, True), f"{usd(r.x_p10, True)} to {usd(r.x_p90, True)}", pc(r.p_short, 2)] for r in floors.itertuples()],
        [1.2, 1.9, 0.8, 0.8, 1.4, 0.8], align=["l", "l", "r", "r", "r", "r"], shade_rows={2: "#eef5fd", 5: "#eef5fd"})
    D.p("'Chance short' means ending below the $430,384 planning figure. Using only the market yield would start at 33% Treasuries at today's yields, which contradicts the IPS, so do not use it.", 9.4)
    D.h2("How often the reserve is covered, with the recommended floor rule")
    need = sl.note_ladder_cost(sl.note_ladder(S["sec"]), ip.Y)
    cov = []
    for start, lab in ((start35, "Yields start at 3.5%"), (today_label, f"Yields start at {today}")):
        r = fl(start, RULE_PICK)
        cov.append([lab, "reinvested each January", pc(1 - r["p_short"], 1), pc(1 - r["p_below_ladder"], 1)])
        cov.append([lab, "left as cash", pc(1 - r["p_short_idle"], 1), pc(1 - r["p_below_ladder_idle"], 1)])
    D.table(["Starting yields", "Note's interest", f"Covers {usd(ip.RESERVE)} (planning figure)", f"Covers {usd(need)} (note ladder)"], cov, [1.7, 1.7, 1.7, 1.7], align=["l", "l", "r", "r"], shade_rows={0: "#eef5fd"})
    worst = fl(start35, RULE_PICK)
    D.p(f"The ladder you describe costs {usd(need)} at 3.5%, so the last column is the stricter test. In the cautious case it is {pc(1 - worst['p_below_ladder'], 1)}, "
        f"{'just under' if worst['p_below_ladder'] > 0.01 else 'meeting'} a 99% standard; against the planning figure it is {pc(1 - worst['p_short'], 1)}. Say which one a number uses. "
        "The last column assumes the ladder is bought at 3.5% yields; at higher yields in 2033 it costs less.")
    D.p("The other tests in Final_Plan.pdf (scenarios, crash, ladder yield, co-sponsor rule, facility range) used steady 3.5% safe money and were not re-run with moving note prices. Say which assumption each number uses.", 9.4, v.INK2)

    # ---- 5: timeline ----
    D.h1("5. What happens on each date before 2033")
    D.table(["Date", "Action"], [
        ["Jan 2027", f"Invest $300,000: {usd(safe0)} Treasury note due Nov 2032, {usd(grow0 * 0.5 * sl.SP_SHARE)} VOO, {usd(grow0 * 0.5 * (1 - sl.SP_SHARE))} QQQM, {usd(grow0 * 0.5)} stocks."],
        ["Jan 2028", "Add the $150,000. Recompute floor and cushion, then trade to the new amounts."],
        ["Jan 2029 to 2032", "Recompute. Growth money = 2 x cushion (at most the whole portfolio). Buy or sell the same 2032 note for the rest."],
        ["Each May and Nov", "The note pays interest. Hold it as cash until the January re-set, then put it to work under the rule."],
        ["15 Nov 2032", "The note matures. Hold the cash until January."],
        ["Jan 2033", "Sell funds and stocks as needed. Take $50,000 for the first payment and buy the nine ladder notes and bonds."]], [1.4, 5.4], align=["l", "l"])
    D.p("How to split any growth amount G: 30% of G in VOO, 20% in QQQM, 50% in stocks (25% quality momentum, 25% Magic Formula).", 10)
    D.h2("Middle amounts each January in the simulation")
    safe = (1 - det["share"]) * det["value"]
    grow = det["share"] * det["value"]
    trs = []
    for k, yr in enumerate(ip.YEARS):
        gm = np.median(grow[k])
        trs.append([str(yr), usd(np.median(det["value"][k])), pc(1 - np.median(det["share"][k])), usd(np.median(safe[k])), usd(gm * 0.3), usd(gm * 0.2), usd(gm * 0.5)])
    D.table(["January", "Portfolio", "Safe share", "2032 note", "VOO", "QQQM", "Stocks"], trs, [0.8, 1.1, 0.9, 1.0, 0.9, 0.9, 0.9])
    D.p("Each column is its own middle value, so a row need not add up. These are not targets: your real amounts come from the rule and that day's values. They assume the steady 3.5% safe money.", 9.0, v.INK2)

    # ---- 6: after 2033 ----
    D.h1("6. After 2033: why the ladder, tested")
    D.p(f"The ladder is on page 1. At a flat 3.5% it costs about {usd(sl.note_ladder_cost(sl.note_ladder(S['sec']), ip.Y))}. At the Treasury yield curve of {meta['yield_date']} it would cost about {usd(float(meta['cost_today']))} (an illustration; you buy in 2033). "
        f"In the historical test each other choice got an estimate of that day's ladder cost, raised {pc(float(meta['extra']) - 1, 1)} to match the note ladder at 3.5%. It ranged from {usd(float(meta['cost_min']), True)} to {usd(float(meta['cost_max']), True)}. "
        "The estimate uses constant-maturity yields.")
    D.table(["Where the reserve is held", "All ten paid", "Worst total shortfall", "Middle money left over"], [
        [r.choice, ("100% (by design)" if r.by_construction else pc(r.all_paid, 1)), usd(r.worst_missing), usd(r.median_left)] for r in after.itertuples()], [2.7, 1.3, 1.4, 1.4], shade_rows={0: "#eef5fd"})
    D.p("Be fair about this result: the two bond funds came close, paying all ten in about 99% of stretches with small shortfalls. The history is mostly a time of falling yields, which helped them. They are mutual funds, tested only for comparison. The ladder does not depend on how yields move, and the IPS commits to it.")
    D.h2("How the reserve changes from 2033 to 2042")
    D.p("Nothing is traded. Interest from the remaining rungs, and each rung as it matures, are held as cash until the next January payment. The reserve goes from ten payments' worth of cash and Treasuries to nothing after January 2042, with about $5,300 of rounding left over.")
    D.p("Money above the reserve in 2033: the plan suggests 80% for the facility and 20% kept for flexibility. The case does not ask how kept money is invested, and your IPS does not say. We assign it no funds or stocks.")
    D.image_page("Chart 3. After 2033", os.path.join(TEAM, "sleeve_3_after.png"), [
        ("What it shows.", "The bond funds nearly always lasted but not always. Bills did worst, as interest rates fell, and the stock fund next.")])

    # ---- 7: limits ----
    D.h1("7. Limits, checks and sources")
    D.h2("What these tests cannot tell you")
    D.bullets(["The note's price moves are built from FRED 5-year yields; this uses one yield for any time left, places the interest dates six months apart from January, and ignores bid-ask costs.",
               "The yield test keeps stock and yield moves from the same months, removes any average drift in yields, and keeps yields at 0.1% or more.",
               "The 5-year and 7-10 year funds in the simulation are modeled from yields, not copied from a particular ETF.",
               "QQQM has traded only since 2020. Longer tests use QQQ and, before 1999, the Nasdaq-100 index without dividends. Before 2003 the Composite test uses its price index.",
               "Stock sleeve results are unchanged from the earlier stock backtest and were not re-run.",
               "Taxes are excluded, as the case allows. ETF returns include fund fees; bond trading costs are not modeled. The ladder assumes interest is held as cash and earns nothing."])
    D.h2("Before relying on a name")
    D.bullets(["Confirm each CUSIP and price with a broker. The payments for 2037 to 2039 use rungs maturing in May or August of the year before, because Treasury's auction records listed no note or bond maturing on 15 November of those years.",
               "Read the VOO, QQQM and IBTM prospectuses. Fees were read from Yahoo Finance on 28 November 2026 and can change.",
               "Compare with your frozen WInS holdings and explain any difference in the Final Report. Write the report in your own words and cite AI help."])
    D.h2("Sources")
    D.bullets(["Treasury notes and bonds (rates, maturity dates, CUSIPs): U.S. Treasury Fiscal Data, Treasury auctions data. api.fiscaldata.treasury.gov",
               f"Yields: Federal Reserve Economic Data (FRED), series {', '.join(sl.YIELD_IDS)}, through {meta['yield_date']}. fred.stlouisfed.org",
               "Fund prices (dividends reinvested) and fees: Yahoo Finance. Backtest window for the plan: November 1993 to September 2026."])
    D.p("To re-run: sleeves.py, then sleeves_report.py. Results are saved in output/sleeves/.", 9.0, v.INK2)


def main():
    S = load()
    for fn in (chart_safe, chart_safe_history, chart_after):
        fn(S)
    D = rp.Doc(PDF)
    D.foot = "Bonds and funds by sleeve"
    compose(D, S, [])
    D.done()
    print(PDF, D.n, "pages")


if __name__ == "__main__":
    main()
