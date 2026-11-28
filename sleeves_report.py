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
SAFE_PICK = "STRIPS due late 2032"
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
                 size=(13.5, 6.4), note="Same simulated futures for every bar. Yields start at 3.5% and move as they did in 1993-2026, with the average drift removed. Floor valued at a fixed 3.5% in this chart.")
    ax = fig.add_axes([0.28, 0.12, 0.67, 0.7])
    bars(ax, list(m["option"]), list(m["p_short"]), [o_ == SAFE_PICK for o_ in m["option"]], lambda x: pc(x, 1))
    v.save(fig, "sleeve_1_safe.png")


def chart_safe_history(S):
    s = S["series"]
    fig = v.page("What each safe choice delivered, against what STRIPS would have promised on day one",
                 "Each point is a six-year stretch of real history. Zero = the same as buying Treasury zeros that mature on the last day. Below zero = less money than promised.",
                 note="Constant-maturity yields from FRED stand in for zero-coupon yields. VFITX is the real fund's record. STRIPS are zero by definition if held to maturity and the Treasury pays.")
    ax = fig.add_axes([0.07, 0.11, 0.9, 0.7])
    v.setup(ax)
    for col, c, lab in (("Intermediate Treasury fund (VFITX, actual)", v.DARK, "Intermediate Treasury fund"),
                        ("7-10 year Treasury fund (from yields)", v.MID, "7-10 year Treasury fund"),
                        ("3-month Treasury bills, rolled", v.ORANGE, "3-month bills, rolled")):
        ax.plot(s.index, s[col], color=c, lw=2, label=lab)
    ax.axhline(0, color=v.INK, lw=1.4)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False, fontsize=11)
    ax.set_xlabel("Six-year stretch ending in", color=v.INK2)
    v.save(fig, "sleeve_2_safe_history.png")


def chart_after(S):
    a = S["after_2033"]
    m = S["meta"]
    fig = v.page("After 2033: how often could each choice make all ten payments?", f"Each was given exactly what the Treasury ladder cost on the starting date. {int(a['windows'].iloc[0])} ten-payment stretches of real history.",
                 size=(13.5, 6.4), note=f"Starting dates {m['first_start']} to {m['last_start']}; stretches overlap. The ladder is 100% because each payment is matched to a Treasury, not because markets were kind.")
    ax = fig.add_axes([0.28, 0.12, 0.67, 0.7])
    bars(ax, list(a["choice"]), list(a["all_paid"]), list(a["by_construction"].astype(bool)), lambda x: pc(x))
    v.save(fig, "sleeve_3_after.png")


# ---------- pages ----------

LADDER = [  # payment year, principal STRIPS note CUSIP (None = interest STRIPS), backup note CUSIP
    (2034, "91282CJJ1", "91282CJJ1"), (2035, "91282CLW9", "91282CLW9"), (2036, "91282CPJ4", "91282CPJ4"),
    (2037, None, "91282CRF0"), (2038, None, "912810PU6"), (2039, None, "912810PX0"),
    (2040, "912810QD3", "912810QD3"), (2041, "912810QL5", "912810QL5"), (2042, "912810QT8", "912810QT8")]


def security(S, cusip):
    return row(S["sec"], cusip=cusip)


def note_name(r):
    return f"{r['int_rate']:g}% {pd.Timestamp(r['maturity_date']):%d %b %Y}, {r['cusip']}"


def ladder_rows(S):
    rows = [["Jan 2033", "Cash: first $50,000", "none needed", "none needed", "$50,000"]]
    for year, under, backup in LADDER:
        due = f"15 Nov {year - 1}"
        if under:
            r = security(S, under)
            assert r["maturity_date"] == f"{year - 1}-11-15", (year, r["maturity_date"])
            strip, code = f"Principal, {due}", str(r["principal_strip_cusip"])
        else:
            strip, code = f"Interest, {due}", "ask the broker"
        b = security(S, backup)
        assert pd.Timestamp(b["maturity_date"]) < pd.Timestamp(f"{year}-01-01")
        rows.append([f"Jan {year}", strip, code, note_name(b), usd(config.PAYMENT / (1 + ip.Y) ** (year - 2033))])
    rows.append(["Total", "$500,000 paid", "", "", usd(ip.RESERVE)])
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
    D.text(D.M, 0.8, "Capital Crew  |  Laura Gao plan  |  28 November 2026", 10, True, v.BLUE)
    D.text(D.M, 1.08, "Exactly what each sleeve holds", 21, True, v.DARK)
    D.y = 1.65
    D.h3("Before 2033 (January 2027 to December 2032)")
    D.table(["Sleeve", "Holding", "Identifier", "Jan 2027", "Share"], [
        ["Bonds (safe money)", "U.S. Treasury principal STRIPS due 15 Nov 2032", f"CUSIP {z['principal_strip_cusip']}", usd(safe0), pc(1 - g0, 1)],
        ["Funds", "Vanguard S&P 500 ETF", "VOO", usd(grow0 * 0.5 * sl.SP_SHARE), pc(g0 * 0.5 * sl.SP_SHARE, 1)],
        ["Funds", "Invesco Nasdaq-100 ETF", "QQQM", usd(grow0 * 0.5 * (1 - sl.SP_SHARE)), pc(g0 * 0.5 * (1 - sl.SP_SHARE), 1)],
        ["Stocks", "Half quality momentum, half Magic Formula", "names picked Jan 2027", usd(grow0 * 0.5), pc(g0 * 0.5, 1)]],
        [1.35, 2.5, 1.45, 0.85, 0.6], align=["l", "l", "l", "r", "r"])
    D.p(f"Backups if the STRIPS are not available: the {note_name(z)} note (reinvest its interest), or the iShares iBonds Dec 2032 Term Treasury ETF (IBTM). Equal substitute for VOO: IVV.", 9.2)
    D.h3("After 2033 (January 2033 to January 2042)")
    D.p("Bonds: $50,000 cash plus nine Treasury STRIPS, one maturing before each payment. Funds: none. Stocks: none. The reserve is only cash and Treasuries.", 9.8)
    D.table(["Payment", "STRIPS to buy (type, due)", "STRIPS CUSIP", "Backup note (rate, due, CUSIP)", "Cost at 3.5%"], ladder_rows(S),
            [0.7, 1.85, 1.0, 2.45, 0.75], size=8.0, align=["l", "l", "l", "l", "r"])
    D.p("Buy $50,000 of face value on each STRIPS line, so each pays exactly $50,000 when it matures. STRIPS are bought through a broker, not TreasuryDirect. CUSIPs come from U.S. Treasury records; confirm them with the broker before any real purchase.", 9.2)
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
    D.p("Five ways to hold the safe money, each run through the whole IPS plan with Treasury yields that move. This is a stricter test than the earlier one, which let the safe money earn a steady 3.5%.")
    D.table(["Safe money choice", "Safe money after 6 years (1st to 99th pct)", "Middle x", "Chance short"], [
        [r.option, f"{pc(r.safe_p1)} to {pc(r.safe_p99)} total", usd(r.x_median, True), pc(r.p_short, 1)] for r in sim.itertuples()], [2.8, 2.3, 0.8, 0.9], shade_rows={1: "#eef5fd"})
    D.p("The second column is what safe money left untouched for six years earned. STRIPS held to maturity earn the same in every future; the others do not.", 8.8, v.INK2)
    D.callout(f"Correction. I earlier said a Treasury fund raises the chance short from {pc(ideal, 1)} to about 3.6%. That compared a fund with moving prices, and a higher assumed return, against STRIPS with no price moves. "
              f"On equal terms it is {pc(row(sim, option=SAFE_PICK)['p_short'], 1)} for STRIPS, {pc(row(sim, option='Intermediate Treasury fund (about 5 years)')['p_short'], 1)} for an intermediate fund and "
              f"{pc(row(sim, option='7-10 year Treasury fund (like IEF)')['p_short'], 1)} for a 7-10 year fund. STRIPS are still best, by less than I said.", 9.8)
    hs = S["safe_money_history"]
    D.h2("The same history in numbers")
    D.table(["Choice", "Stretches", "Worst", "Middle", "Best", "Share more than 2% short"], [
        [r.option, str(r.windows), pc(r.worst_miss, 1), pc(r.median_miss, 1), pc(r.best_miss, 1), pc(r.share_short_by_2pct)] for r in hs.itertuples()], [2.7, 0.8, 0.9, 0.9, 0.7, 1.1])
    D.p("STRIPS show zero by definition, so this table measures how uncertain the other choices were. Stretches overlap and are not independent tests.", 9.0, v.INK2)

    D.image_page("Chart 1. Safe-money choices", os.path.join(TEAM, "sleeve_1_safe.png"), [
        ("What it shows.", "STRIPS and IBTM are close: IBTM also holds Treasuries ending in December 2032, and in this model the only difference is its fee. Bills are worst because their interest can fall away.")])
    D.image_page("Chart 2. The same question with real history", os.path.join(TEAM, "sleeve_2_safe_history.png"), [
        ("What it shows.", "The funds often beat the day-one promise and bills usually fell short of it. All three sometimes missed badly. For money that must be there on a date, the misses matter more.")])
    # ---- 4: floor rule ----
    D.h1("4. One change to how you compute the floor")
    D.p("STRIPS are certain at maturity, but their price moves before then. Your yearly rule uses that price. If yields fall, STRIPS look more valuable today and the cushion looks bigger, yet the money will grow more slowly than 3.5% from then on. A floor fixed at 3.5% misses this.")
    D.callout(f"Recommended: each January, value the floor and the coming deposit at the LOWER of 3.5% and the current Treasury yield to 2033. While yields stay above 3.5% (they are about {today} now) nothing changes and you start at 48%. "
              "If yields drop below 3.5%, the floor rises and the rule moves money to safety. Your IPS does not name a discount rate, so this fits it. State it as an assumption.", 10)
    D.table(["Starting yields", "Floor valued at", "Treasury start", "Middle x", "80% range of x", "Chance short"], [
        [r.start.replace("Yields start ", ""), r.floor_rule, pc(r.start_treasury), usd(r.x_median, True), f"{usd(r.x_p10, True)} to {usd(r.x_p90, True)}", pc(r.p_short, 2)] for r in floors.itertuples()],
        [1.2, 1.9, 0.8, 0.8, 1.4, 0.8], align=["l", "l", "r", "r", "r", "r"], shade_rows={2: "#eef5fd", 5: "#eef5fd"})
    D.p("Using only the market yield would start at 33% Treasuries at today's yields, which contradicts the IPS, so do not use it.", 9.4)
    D.h2("Which safety number to quote")
    D.table(["Assumption", "Reserve covered"], [
        [f"Safe money earns a steady 3.5% (the earlier Final_Plan.pdf figure)", pc(1 - ideal, 1)],
        [f"STRIPS prices move, yields start at {today}, recommended floor rule", pc(1 - fl(today_label, RULE_PICK)["p_short"], 1)],
        ["STRIPS prices move, yields start at 3.5%, recommended floor rule", pc(1 - fl(start35, RULE_PICK)["p_short"], 1)],
        ["STRIPS prices move, yields start at 3.5%, floor always 3.5%", pc(1 - fl(start35, "Always 3.5%")["p_short"], 1)]], [5.0, 1.8])
    D.p(f"In the Final Report, quote the cautious one with the recommended rule, {pc(1 - fl(start35, RULE_PICK)['p_short'], 1)}, and say it assumes yields start at 3.5%. It still meets a 'at least 99%' standard. Without the floor rule, that case would not.")
    D.p("The other tests in Final_Plan.pdf (scenarios, crash, ladder yield, co-sponsor rule, facility range) used the steady 3.5% safe money and were not re-run with moving STRIPS prices. Say which assumption each number uses.", 9.4, v.INK2)

    # ---- 5: timeline ----
    D.h1("5. What happens on each date before 2033")
    D.table(["Date", "Action"], [
        ["Jan 2027", f"Invest $300,000: {usd(safe0)} STRIPS due Nov 2032, {usd(grow0 * 0.5 * sl.SP_SHARE)} VOO, {usd(grow0 * 0.5 * (1 - sl.SP_SHARE))} QQQM, {usd(grow0 * 0.5)} stocks."],
        ["Jan 2028", "Add the $150,000. Recompute floor and cushion, then trade to the new amounts."],
        ["Jan 2029 to 2032", "Recompute. Growth money = 2 x cushion (at most the whole portfolio). Buy or sell the same STRIPS for the rest."],
        ["15 Nov 2032", "The STRIPS mature. Hold the cash in Treasury bills until January."],
        ["Jan 2033", "Sell funds and stocks as needed. Take $50,000 for the first payment and buy the nine ladder STRIPS."]], [1.4, 5.4], align=["l", "l"])
    D.p("How to split any growth amount G: 30% of G in VOO, 20% in QQQM, 50% in stocks (25% quality momentum, 25% Magic Formula).", 10)
    D.h2("Middle amounts each January in the simulation")
    safe = (1 - det["share"]) * det["value"]
    grow = det["share"] * det["value"]
    trs = []
    for k, yr in enumerate(ip.YEARS):
        gm = np.median(grow[k])
        trs.append([str(yr), usd(np.median(det["value"][k])), pc(1 - np.median(det["share"][k])), usd(np.median(safe[k])), usd(gm * 0.3), usd(gm * 0.2), usd(gm * 0.5)])
    D.table(["January", "Portfolio", "Safe share", "STRIPS", "VOO", "QQQM", "Stocks"], trs, [0.8, 1.1, 0.9, 1.0, 0.9, 0.9, 0.9])
    D.p("Each column is its own middle value, so a row need not add up. These are not targets: your real amounts come from the rule and that day's values. They assume the steady 3.5% safe money.", 9.0, v.INK2)

    # ---- 6: after 2033 ----
    D.h1("6. After 2033: why the ladder, tested")
    D.p(f"The ladder is on page 1. At a flat 3.5% it costs {usd(ip.RESERVE)}. At the Treasury yield curve of {meta['yield_date']} it would cost about {usd(float(meta['cost_today']))} (an illustration; you buy in 2033). "
        f"On the starting dates tested, its cost ranged from {usd(float(meta['cost_min']), True)} to {usd(float(meta['cost_max']), True)}. These costs use constant-maturity yields as a stand-in for zero-coupon yields.")
    D.table(["Where the reserve is held", "All ten paid", "Worst total shortfall", "Middle money left over"], [
        [r.choice, pc(r.all_paid) + (" (by design)" if r.by_construction else ""), usd(r.worst_missing), usd(r.median_left)] for r in after.itertuples()], [2.7, 1.3, 1.4, 1.4], shade_rows={0: "#eef5fd"})
    D.p("The funds often left money over, but each also failed in some stretches. The case requires all ten payments with a high degree of certainty, and the IPS commits to a ladder. The history is mostly a time of falling yields, which helped bond funds.")
    D.h2("How the reserve changes from 2033 to 2042")
    D.p("Nothing is traded. Each January one payment goes out, and the STRIPS that matured the previous November supplies it. Hold that cash in Treasury bills for the weeks in between. The reserve goes from ten payments' worth of cash and STRIPS to nothing after January 2042.")
    D.p("Money above the reserve in 2033: the plan suggests 80% for the facility and 20% kept for flexibility. The case does not ask how kept money is invested, and your IPS does not say. We assign it no funds or stocks.")
    D.image_page("Chart 3. After 2033", os.path.join(TEAM, "sleeve_3_after.png"), [
        ("What it shows.", "A bond fund given the same money did not always last. Bills did worst, as interest rates fell, and the stock fund next.")])

    # ---- 7: limits ----
    D.h1("7. Limits, checks and sources")
    D.h2("What these tests cannot tell you")
    D.bullets(["The STRIPS due 2032 have no long price history of their own. Their price moves are built from FRED 5-year yields; this keeps one yield for any time left and ignores bid-ask costs.",
               "The yield test keeps stock and yield moves from the same months, removes any average drift in yields, and keeps yields at 0.1% or more.",
               "The 5-year and 7-10 year funds in the simulation are modeled from yields, not copied from a particular ETF.",
               "QQQM has traded only since 2020. Longer tests use QQQ and, before 1999, the Nasdaq-100 index without dividends. Before 2003 the Composite test uses its price index.",
               "Stock sleeve results are unchanged from the earlier stock backtest and were not re-run.",
               "Taxes are excluded, as the case allows. ETF returns include fund fees; STRIPS broker costs are not modeled."])
    D.h2("Before relying on a name")
    D.bullets(["Confirm each CUSIP, price and availability with a broker; confirm interest STRIPS CUSIPs for November 2036, 2037 and 2038. When checked, Treasury's auction records listed no note maturing on 15 November of those years.",
               "Read the VOO, QQQM and IBTM prospectuses. Fees were read from Yahoo Finance on 28 November 2026 and can change.",
               "Compare with your frozen WInS holdings and explain any difference in the Final Report. Write the report in your own words and cite AI help."])
    D.h2("Sources")
    D.bullets(["Treasury securities and principal STRIPS CUSIPs: U.S. Treasury Fiscal Data, Treasury auctions data, and table 5 of the Monthly Statement of the Public Debt (securities held in stripped form), 31 October 2026. api.fiscaldata.treasury.gov",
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
