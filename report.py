# Builds the team PDF: everything we did on the Laura Gao allocation, explained, with all 12 team charts and the 7 reference charts, plus the stock-strategy backtests (sections 15-22, charts 13-28).
# Run: .venv/bin/python optimize.py && .venv/bin/python visuals.py && .venv/bin/python report.py     (the last step takes about 1 minute)
# The stock part reads output/results.csv and output/stock/*.csv and the charts from stock_charts.py (see section 22 of the PDF).
# Writes output/team/Allocation_Report.pdf. Numbers are computed from the same simulation as the charts; only matplotlib is needed.
import os
import tempfile

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["text.parse_math"] = False
matplotlib.rcParams["pdf.fonttype"] = 42
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.textpath import TextPath  # noqa: E402

import config  # noqa: E402
import optimize as o  # noqa: E402
import stock_pages  # noqa: E402
import visuals as v  # noqa: E402
from goal import riskfree_reserve  # noqa: E402

TEAM = v.OUT
REF = os.path.join(o.OUT, "reference")
PDF = os.path.join(TEAM, "Allocation_Report.pdf")
INK, INK2, GRID, BLUE, DARK, LIGHT = "#0b0b0b", "#52514e", "#d9d8d3", "#2a78d6", "#184f95", "#cde2fb"
SURFACE = "#ffffff"
FP = {False: FontProperties(), True: FontProperties(weight="bold")}
_wc = {}


def tw(s, size, bold=False):
    """Width of a string in inches."""
    key = (s, size, bold)
    if key not in _wc:
        if not s.strip():
            _wc[key] = 0.0
        else:
            ext = lambda t: TextPath((0, 0), t, size=size, prop=FP[bold]).get_extents().width / 72
            lead = len(s) - len(s.lstrip())
            trail = len(s) - len(s.rstrip())
            _wc[key] = ext("|" * 0 + "x" + s + "x") - ext("xx") if (lead or trail) else ext(s)
    return _wc[key]


def wrap(text, size, maxw, bold=False, first=0.0):
    lines, line, avail = [], "", maxw - first
    for w in text.split():
        trial = (line + " " + w).strip()
        if tw(trial, size, bold) <= avail or not line:
            line = trial
        else:
            lines.append(line)
            line, avail = w, maxw
    if line:
        lines.append(line)
    return lines or [""]


class Doc:
    PW, PH, M = 8.5, 11.0, 0.85

    def __init__(self, path):
        self.pdf = PdfPages(path)
        self.found = []
        self.n = 0
        self.fig = None
        self.foot = "Laura Gao allocation report"

    # ---- pages ----
    def page(self, landscape=False):
        self.close()
        self.W, self.H = (self.PH, self.PW) if landscape else (self.PW, self.PH)
        self.fig = plt.figure(figsize=(self.W, self.H), facecolor=SURFACE)
        self.n += 1
        self.pagefoot = self.foot
        self.y = 0.75
        self.landscape = landscape

    def close(self):
        if self.fig is not None:
            self.fig.text(self.W / 2 / self.W, 0.35 / self.H, f"Capital Crew  |  {self.pagefoot}  |  page {self.n}", ha="center", va="center", fontsize=7.5, color=INK2)
            self.pdf.savefig(self.fig, dpi=200)
            plt.close(self.fig)
            self.fig = None

    def done(self):
        self.close()
        self.pdf.close()

    def fy(self, y):
        return 1 - y / self.H

    def need(self, h):
        if self.y + h > self.H - 0.75:
            self.page(self.landscape)

    def text(self, x, y, s, size=9.8, bold=False, color=INK, ha="left", va="top"):
        self.fig.text(x / self.W, self.fy(y), s, fontsize=size, fontweight="bold" if bold else "normal", color=color, ha=ha, va=va)

    # ---- text blocks ----
    def h1(self, t, landscape=False):
        self.page(landscape)
        self.found.append((t, self.n))
        size = 19
        while tw(t, size, True) > self.W - 2 * self.M and size > 12:
            size -= 0.5
        self.text(self.M, self.y, t, size, True, DARK)
        self.y += 0.42
        self.fig.add_artist(plt.Line2D([self.M / self.W, 1 - self.M / self.W], [self.fy(self.y), self.fy(self.y)], color=BLUE, lw=1.6))
        self.y += 0.2

    def h2(self, t):
        self.need(1.15)
        self.y += 0.1
        self.text(self.M, self.y, t, 13, True, INK)
        self.y += 0.3

    def h3(self, t):
        self.need(0.5)
        self.text(self.M, self.y, t, 10.5, True, DARK)
        self.y += 0.22

    def p(self, t, size=9.8, color=INK, after=0.1, indent=0.0, bold_lead=None):
        maxw = self.W - 2 * self.M - indent
        first = tw(bold_lead + " ", size, True) if bold_lead else 0.0
        lines = wrap(t, size, maxw, first=first)
        lh = size * 1.42 / 72
        for k, ln in enumerate(lines):
            self.need(lh)
            x = self.M + indent
            if k == 0 and bold_lead:
                self.text(x, self.y, bold_lead, size, True, color)
                x += first
            self.text(x, self.y, ln, size, False, color)
            self.y += lh
        self.y += after

    def bullets(self, items, size=9.8, after=0.12):
        for it in items:
            lead = None
            if isinstance(it, tuple):
                lead, it = it
            maxw = self.W - 2 * self.M - 0.25
            first = tw(lead + " ", size, True) if lead else 0.0
            lines = wrap(it, size, maxw, first=first)
            lh = size * 1.42 / 72
            for k, ln in enumerate(lines):
                self.need(lh)
                if k == 0:
                    self.text(self.M + 0.05, self.y, "•", size, False, BLUE)
                x = self.M + 0.25
                if k == 0 and lead:
                    self.text(x, self.y, lead, size, True)
                    x += first
                self.text(x, self.y, ln, size)
                self.y += lh
            self.y += 0.04
        self.y += after

    def callout(self, t, size=10, title=None):
        maxw = self.W - 2 * self.M - 0.4
        lines = wrap(t, size, maxw)
        lh = size * 1.42 / 72
        h = len(lines) * lh + 0.28 + (0.24 if title else 0)
        self.need(h + 0.1)
        self.fig.add_artist(Rectangle((self.M / self.W, self.fy(self.y + h)), (self.W - 2 * self.M) / self.W, h / self.H, fc="#eef5fd", ec=LIGHT, lw=1, transform=self.fig.transFigure))
        self.fig.add_artist(Rectangle((self.M / self.W, self.fy(self.y + h)), 0.05 / self.W, h / self.H, fc=BLUE, ec="none", transform=self.fig.transFigure))
        yy = self.y + 0.14
        if title:
            self.text(self.M + 0.2, yy, title, size, True, DARK)
            yy += 0.24
        for ln in lines:
            self.text(self.M + 0.2, yy, ln, size)
            yy += lh
        self.y += h + 0.14

    def table(self, header, rows, widths, size=8.4, align=None, bold_first=False, shade_rows=None):
        total = self.W - 2 * self.M
        ws = [w / sum(widths) * total for w in widths]
        align = align or ["l"] + ["r"] * (len(header) - 1)
        lh = size * 1.35 / 72
        pad = 0.05

        def cell_lines(txt, w):
            return wrap(str(txt), size, w - 2 * pad)

        def draw_row(cells, y, bold=False, fill=None):
            hts = [len(cell_lines(c_, w)) for c_, w in zip(cells, ws)]
            h = max(hts) * lh + 2 * pad
            if fill:
                self.fig.add_artist(Rectangle((self.M / self.W, self.fy(y + h)), total / self.W, h / self.H, fc=fill, ec="none", transform=self.fig.transFigure))
            x = self.M
            for c_, w, a in zip(cells, ws, align):
                for k, ln in enumerate(cell_lines(c_, w)):
                    tx = x + pad if a == "l" else (x + w - pad if a == "r" else x + w / 2)
                    self.text(tx, y + pad + k * lh, ln, size, bold, INK, ha={"l": "left", "r": "right", "c": "center"}[a])
                x += w
            return h
        hh = len(max([wrap(str(h_), size, ws[i] - 2 * pad) for i, h_ in enumerate(header)], key=len)) * lh + 2 * pad
        self.need(hh + 0.4)
        self.y += draw_row(header, self.y, True, LIGHT)
        for k, r in enumerate(rows):
            h = max(len(cell_lines(c_, w)) for c_, w in zip(r, ws)) * lh + 2 * pad
            if self.y + h > self.H - 0.75:
                self.page(self.landscape)
                self.y += draw_row(header, self.y, True, LIGHT)
            fill = "#f6f5f1" if k % 2 else None
            if shade_rows and k in shade_rows:
                fill = shade_rows[k]
            self.y += draw_row(r, self.y, bold_first and False, fill)
        self.fig.add_artist(plt.Line2D([self.M / self.W, 1 - self.M / self.W], [self.fy(self.y), self.fy(self.y)], color=GRID, lw=0.8))
        self.y += 0.16

    def image_page(self, title, path, blocks, size=8.9):
        self.page(landscape=True)
        self.found.append((title, self.n))
        tsize = 14.5
        while tw(title, tsize, True) > self.W - 1.0 and tsize > 10:
            tsize -= 0.5
        self.text(0.5, self.y - 0.05, title, tsize, True, DARK)
        self.y += 0.38
        img = plt.imread(path)
        ih, iw = img.shape[:2]
        w = self.W - 1.0
        h = w * ih / iw
        hmax = self.H - self.y - 0.55 - 1.5
        if h > hmax:
            h, w = hmax, hmax * iw / ih
        ax = self.fig.add_axes([(self.W - w) / 2 / self.W, self.fy(self.y + h), w / self.W, h / self.H])
        ax.imshow(img, interpolation="none")
        ax.axis("off")
        self.y += h + 0.12
        maxw = self.W - 1.0
        for lead, t in blocks:
            first = tw(lead + " ", size, True)
            lines = wrap(t, size, maxw, first=first)
            lh = size * 1.38 / 72
            for k, ln in enumerate(lines):
                if self.y + lh > self.H - 0.45:
                    break
                x = 0.5
                if k == 0:
                    self.text(x, self.y, lead, size, True, DARK)
                    x += first
                self.text(x, self.y, ln, size)
                self.y += lh
            self.y += 0.05


def usd(x, k=False):
    return f"${x / 1e3:,.0f}k" if k else f"${x:,.0f}"


def build(path, data):
    D = Doc(path)
    compose(D, data)
    D.done()
    return D.found


def compose(D, S):
    d, c, menu, paths = S["d"], S["c"], S["menu"], S["paths"]
    g, sg = S["g"], S["sg"]
    h = d["h"]
    R, RB = o.RESERVE, o.RESERVE * (1 + config.CPPI_BUFFER)
    st, sth = S["st"], S["sth"]
    flex = 1 - config.FLEX_PCT
    P = lambda x: f"{x:.1%}"
    sc_stats = {n: o.x_stats(d["v"][a:b]) for n, (a, b) in zip(config.SCENARIOS, d["slices"])}
    r50 = g.loc[((g.bonds - 0.5).abs() < 1e-9) & ((g.funds - 0.1).abs() < 1e-9) & ((g.stocks - 0.4).abs() < 1e-9)].iloc[0]
    sstat = sg[sg.variant.str.startswith("static") & sg.rules]
    sbest = sstat.loc[sstat.x_median.idxmax()] if len(sstat) else None
    sp = config.ADOPTED_SPLIT
    adopted = f"{sp[0] * 100:g} / {sp[1] * 100:g} / {sp[2] * 100:g}"

    # ===== cover =====
    D.page()
    D.y = 1.7
    D.text(D.M, D.y, "Laura Gao Plan", 30, True, DARK)
    D.y += 0.62
    D.text(D.M, D.y, "How we split the money between bonds, funds and stocks", 17, False, INK)
    D.y += 0.45
    D.text(D.M, D.y, "Everything we built, how it works, what it says, the 12 team charts, and the stock-strategy backtests", 12, False, INK2)
    D.y += 0.9
    D.callout(f"The plan we adopted: start in 2027 with Bonds {sp[0]:.1%} / Funds {sp[1]:.1%} / Stocks {sp[2]:.1%}. Each January from 2028, add 5 points to Bonds if the portfolio is under "
              f"{config.ADOPTED_FUNDED[0]:g}x what the reserve needs, and take 5 points off if it is over {config.ADOPTED_FUNDED[1]:g}x. "
              f"In the simulations the median extra contribution in 2033 is {usd(st['x_median'], True)}, {o.RC:.0%} of futures land between {usd(st['x_range_lo'], True)} and {usd(st['x_range_hi'], True)}, "
              f"and the ten $50k payments are covered in {1 - st['p_shortfall']:.1%} of futures.", 10.5, "Where we landed")
    D.p("Team: Capital Crew, Wharton Global High School Investment Competition 2026-27. Client: Laura Gao. Prepared 1 November 2026, with the stock-strategy backtests (sections 15-22) added 24 November 2026, from the code in this repository "
        "(optimize.py, visuals.py, report.py). Every number in this report is produced by that code, so it can be regenerated whenever an assumption changes.", 9.5, INK2)
    D.page()
    D.text(D.M, D.y, "Contents", 19, True, DARK)
    D.y += 0.62
    for t_, pg in S["toc"]:
        sub = t_.startswith(("Chart", "A1", "A2", "A3", "A4", "A5", "A6", "A7"))
        if D.y > D.H - 1.0:
            D.page()
            D.text(D.M, D.y, "Contents (continued)", 14, True, DARK)
            D.y += 0.5
        D.text(D.M + (0.3 if sub else 0.0), D.y, t_, 9.2 if sub else 10, not sub, INK2 if sub else INK)
        D.text(D.W - D.M, D.y, str(pg), 9.2 if sub else 10, False, INK2, ha="right")
        D.y += 0.19 if sub else 0.23

    # ===== 1 summary =====
    D.h1("1. Executive summary")
    D.p("The question we were asked: how should Laura's money be split between bonds, funds and stocks so that (a) ten yearly payments of $50,000 starting in 2033 are covered with a high "
        "degree of certainty, and (b) as much as possible is left over in 2033 to put towards her creative residency, while we can tell her co-sponsors a credible range for that amount?")
    D.h3("The short answer")
    D.bullets([
        ("The reserve comes first.", f"The ten payments cost {usd(R)} in 2033 if we buy Treasuries yielding {config.PLANNING_YIELD:.1%}. Her two deposits ($300k in 2027, $150k in 2028) add up to only $450k, "
                                     f"so only about a fifth of the money can be risked. Everything above the reserve is the extra contribution, called x."),
        ("Adopted plan: one split, small yearly nudges.", f"Start {adopted} (Bonds / Funds / Stocks). Median x {usd(st['x_median'], True)}; {o.RC:.0%} range {usd(st['x_range_lo'], True)} to {usd(st['x_range_hi'], True)}. "
                                                         f"After keeping {config.FLEX_PCT:.0%} back for flexibility, the range to quote to co-sponsors is {usd(np.percentile(d['x'] * flex, o.RLO), True)} to {usd(np.percentile(d['x'] * flex, o.RHI), True)}. "
                                                         f"The reserve is short in {P(st['p_shortfall'])} of simulated futures, inside our 5% limit."),
        ("Zero-risk alternative: CPPI with a 5% buffer.", f"If the team wants the reserve to never be short, CPPI does it, and it does not have to start at 100% bonds if the committed 2028 deposit is counted as safe money. "
                                                          f"Options A to E start at {', '.join(f'{c.loc[i, 'start_bonds']:.0%}' for i in menu.values())} bonds with median x of {', '.join(usd(c.loc[i, 'x_median'], True) for i in menu.values())} above a buffered reserve of {usd(RB)}."),
        ("Nothing earlier was thrown away.", "The first CPPI (which started at 100% bonds), the 55/12.5/32.5 plan and the earlier static-split analysis are all kept as labeled references in the new charts and in the appendix."),
    ])
    D.h3("What to take away")
    D.bullets([
        "The decision that really matters is the share in bonds: about 50-60% bonds keeps the reserve safe enough while leaving room to grow. The split between funds and stocks matters less and depends on how much we trust the stock strategy.",
        "More risk buys a higher best case but a lower worst case. The charts show both sides so the team can choose with open eyes.",
        "Several inputs are judgment calls, not facts: the market-scenario odds, how much of the stock strategy's past edge we keep (50%), the 3.5% yield used to price the reserve, and counting the 2028 deposit as safe. Section 11 lists them all.",
    ])

    # ===== 2 case =====
    D.h1("2. The client case and what the judges want")
    D.p("Laura Gao, a Wharton alumna, author and entrepreneur, plans to open a creative residency in Taiwan in 2033. Her money and promises, as set out in the case study:")
    D.table(["Item", "What the case says"], [
        ["Deposits", "$300,000 at the beginning of 2027 and $150,000 at the beginning of 2028. Nothing else goes in or out before 2033."],
        ["Operating commitment", "Ten payments of $50,000, one at the beginning of each year 2033 to 2042. Fixed in dollars, not adjusted for inflation."],
        ["Operating reserve", "At the beginning of 2033, before the first payment, a part of the portfolio is set aside to fund all ten payments. Teams must recommend its size and mix, how the mix changes as payments are made, define 'high degree of certainty' and explain how they tested it."],
        ["Facility contribution", "What Laura can put towards the building from what is left. Not predetermined. She wants to keep financial flexibility."],
        ["Co-sponsor range", "Laura starts talking to co-sponsors in 2031 and wants to quote a dollar range, with a stated confidence, that also protects the ten payments."],
        ["Not required", "Taxes, the facility's total cost, Taiwan regulations. WInS trading gains do not feed into Laura's projections."],
    ], [1.3, 4.9], 8.6, ["l", "l"])
    D.h3("What is judged")
    D.p("Wharton says this is not a trading contest. Portfolio rank, number of trades and WInS profit are not scored. Judges read the reasoning: a clear strategy, how risk and uncertainty were handled, "
        "how the reserve and the facility contribution follow from it, and how clearly it is communicated. The three deliverables should tell one consistent story.")
    D.table(["Deliverable", "Due", "What it needs"], [
        ["Trading Notes Analysis", "Oct 23 (done)", "Three WInS trade notes, each with a reflection of 100 words or fewer."],
        ["Investment Policy Statement (IPS)", "Nov 6", "50-word pitch plus 500-word statement. No charts, no calculations. Strategy and decision framework. Trading ends and WInS freezes."],
        ["Final Report", "Dec 4", "Reserve size, projections, facility range, flexibility, co-sponsor communication, across good and bad outcomes. This is where the numbers in this PDF belong."],
    ], [1.6, 1.0, 3.6], 8.6, ["l", "l", "l"])
    D.h3("How our work maps onto the case")
    D.bullets([
        ("Reserve:", f"{usd(R)} = present value of ten $50k payments (first one at once) at {config.PLANNING_YIELD:.1%}, held as a Treasury ladder. This is the 'safe' part."),
        ("High degree of certainty:", f"we define it as the reserve being fully covered in at least {config.SAFETY_PROB:.0%} of simulated futures for the adopted plan, and in effectively 100% (at most {config.CPPI_ZERO_RISK:.2%} short) for the zero-risk CPPI options."),
        ("Facility contribution:", f"x = portfolio in 2033 minus the reserve, then {config.FLEX_PCT:.0%} of it kept back for flexibility."),
        ("Co-sponsor range:", f"the central {o.RC:.0%} range of x (10th to 90th percentile), after the flexibility hold-back."),
        ("Inflation:", f"payments are fixed in dollars, so the reserve is not inflated; we show contributions in today's dollars by deflating at {config.INFLATION:.1%} a year."),
    ])

    # ===== 3 data =====
    D.h1("3. The building blocks: data and the three sleeves")
    D.p("We call the three parts of the portfolio 'sleeves'. Each needs a long price history so we can see how it behaved in booms and crashes.")
    D.table(["Sleeve", "What it is", "History used"], [
        ["Bonds", "Bond mutual-fund proxies: 40% total bond market (VBMFX), 30% intermediate Treasury (VFITX), 30% intermediate corporate (VFICX)", "Nov 1993 to Sep 2026"],
        ["Funds", "Equity index funds: 60% S&P 500 index fund (VFINX), 40% equity-income fund (VEIPX)", "Nov 1993 to Sep 2026"],
        ["Stocks", "Our own strategy: a 50/50 split of quality momentum and the Magic Formula, picked from the point-in-time S&P 500 + MidCap 400 and rebalanced monthly (output/stock_sleeve.csv)", "Jul 2011 to Sep 2026 (183 months). Earlier months are modeled, see below"],
        ["Cash and market", "13-week T-bill yield for cash; the S&P 500 fund (VFINX) as 'the market' for beta", "1993 to 2026"],
    ], [0.9, 3.9, 1.5], 8.5, ["l", "l", "l"])
    D.p("These are proxies used to measure behavior, not instructions on what to buy. WInS may only offer stocks, ETFs and some Treasuries, so the actual purchases may be ETFs that track the same things (for example an S&P 500 ETF in place of the index mutual fund). Check what WInS lists before trading.", 9.4, INK2)
    D.h2("How each sleeve behaved (annualized, from the data)")
    hist = []
    for nm, col in (("Bonds", "Bonds"), ("Funds", "Funds"), ("Stocks (strategy)", "Stocks"), ("S&P 500 (market)", "Mkt")):
        r_ = h[col]
        hist.append([nm, f"{r_.mean() * 12:.1%}", f"{r_.std() * np.sqrt(12):.1%}", f"{(r_ - h['rf']).mean() * 12:.1%}"])
    D.table(["", "Average return", "Volatility", "Average return above cash"], hist, [1.8, 1.4, 1.4, 1.8], 8.8)
    D.p("The Stocks row blends the real strategy (July 2011 onward) with modeled months before that, which is why its average is lower than the strategy's own 16.8% a year.", 8.8, INK2)
    corr = h[["Bonds", "Funds", "Stocks"]].corr()
    D.p(f"Correlations: Funds and Stocks move almost together ({corr.loc['Funds', 'Stocks']:.2f}); Bonds move only a little with them ({corr.loc['Bonds', 'Funds']:.2f} with Funds). Cash averaged {h['rf'].mean() * 12:.1%} over the period but is about 4% now. "
        "The 1993-2026 stock market was unusually strong, which is one reason the simulation does not simply replay history (section 4).", 9.6)
    D.h2("The stock strategy and why we trim its edge")
    D.p("The stock sleeve holds names chosen by two rules the team researched: quality-filtered momentum (stocks that have risen over the past year among financially strong companies, using residual momentum and gross profitability) "
        "and the Magic Formula (high return on capital and high earnings yield, no financials or utilities). We backtested both on the point-in-time universe with a 2011-2018 training window and a 2019-2026 test window. "
        "The 50/50 split returned 16.8% a year with 16.3% volatility, a Sharpe ratio of 0.94 and a worst drawdown of -24.1% over the 183 months, against about 14.4% and 0.91 for the S&P 500 (SPY) over a similar period.")
    D.p("Against the S&P 500 fund, the sleeve has a beta of about 1.04 and an 'alpha' (average extra return not explained by the market) of 2.2% a year. That alpha is not statistically strong (t-statistic about 0.8) and the "
        "backtest has some survivorship bias before 2019 (companies that were later acquired or delisted are missing). So the projections keep only half of that alpha (config.STOCK_ALPHA_KEEP = 0.5). "
        "For months before July 2011 the sleeve is modeled as cash plus the alpha we keep plus beta times the market's excess return, plus random noise drawn from the strategy's own residuals. "
        "That way the 2000-2002 and 2008 crashes still hit the stock sleeve in the backtest.")
    D.callout("If we kept none of the strategy's edge, the best split would move from about 55/12.5/32.5 to about 57.5/27.5/15 (more funds, fewer stocks). The bond share stays near 50-60% either way. So the funds-versus-stocks mix is the least certain part of the answer.", 9.6, "Sensitivity")

    # ===== 4 simulations =====
    D.h1("4. How the simulations work")
    D.h2("Two ways of looking at the same plan")
    D.bullets([
        ("Backtest (what actually happened).", f"We take every 72-month stretch of real history ({len(d['vh'])} overlapping stretches from 1993 to 2026), apply Laura's real deposit schedule, and see where the portfolio would have ended. It contains real crashes (dot-com, 2008, COVID, 2022) but is only a handful of independent periods, and the best years of 1993-2026 were unusually good."),
        ("Monte Carlo (what could happen).", f"We create {config.MC_PATHS:,} possible six-year futures. Each is stitched together from random 6-month blocks of real history, which keeps how stocks, funds and bonds move together and keeps crash-like months. "
                                              "Because plain history is too rosy for planning, each future is first assigned one of seven market scenarios."),
    ])
    D.h2("The seven market scenarios")
    D.p("Each scenario sets the long-run return of the S&P 500 and of bonds, and how wild the swings are. Funds and Stocks follow the S&P 500 through their betas, and Stocks get the share of the strategy's edge we keep. "
        "The probabilities are our judgment, chosen so that the combined spread of six-year S&P returns is at least as wide as the real record. They are not estimated from data and can be changed in config.SCENARIOS.")
    sc = S["sc"]
    rows = []
    for _, r_ in sc.iterrows():
        rows.append([r_["scenario"], f"{r_['probability']:.0%}", f"{r_['sp500_compound']:.1%}", f"{r_['bond_compound']:.1%}", f"{r_['vol_multiplier']:.2f}x",
                     f"{r_['avg_return_bonds']:.1%}", f"{r_['avg_return_funds']:.1%}", f"{r_['avg_return_stocks']:.1%}"])
    D.table(["Scenario", "Chance", "S&P 500 / yr", "Bonds / yr", "Swing", "Bonds avg", "Funds avg", "Stocks avg"], rows, [1.5, 0.7, 1.0, 0.9, 0.8, 0.8, 0.8, 0.8], 8.4)
    D.p("S&P 500 and Bonds columns are compound (geometric) yearly returns; the 'avg' columns are the arithmetic averages the simulation uses, which are a bit higher before the drag from volatility. "
        "A 'swing size' of 1.30x means month-to-month moves are 30% larger than history.", 8.8, INK2)
    q = [5, 25, 50, 75, 95]
    mkt6 = np.prod(1 + d["X"][:, :, 3].astype(np.float64), axis=1) ** (12 / o.MONTHS) - 1
    idx = np.arange(len(h) - o.MONTHS + 1)
    hist6 = np.prod(1 + h["Mkt"].to_numpy()[idx[:, None] + np.arange(o.MONTHS)], axis=1) ** (12 / o.MONTHS) - 1
    D.table(["S&P 500 compound return over 6 years", "5th pct", "25th", "median", "75th", "95th"],
            [["Simulated futures"] + [f"{x:.1%}" for x in np.percentile(mkt6, q)], ["Real history 1993-2026"] + [f"{x:.1%}" for x in np.percentile(hist6, q)]],
            [2.6, 0.8, 0.8, 0.8, 0.8, 0.8], 8.8)
    D.p(f"The simulation is more cautious in the middle (median about {np.median(mkt6):.1%} versus {np.median(hist6):.1%} in history) and has a fatter bad tail, on purpose: planning for a reserve should not lean on the best 30 years.", 9.4)
    D.h2("What the numbers in the tables mean")
    D.table(["Term", "Meaning"], [
        ["Reserve", f"The amount that must be in hand at the start of 2033 to pay all ten $50k payments: {usd(R)} (3.5% Treasury yield). With a 5% buffer it is {usd(RB)}."],
        ["x (extra contribution)", "Portfolio value at the start of 2033 minus the reserve, never below zero. This is what Laura could contribute to the facility, before keeping 20% back."],
        ["Reserve short", "The share of simulated futures in which the portfolio is worth less than the reserve in 2033, so the payments would need a top-up from Laura's other income."],
        ["Median", "The middle outcome: half of futures end higher, half lower."],
        ["80% range", "From the 10th to the 90th percentile of x: four futures in five land inside it. The 50% range (25th to 75th) is the 'middle half'. Other confidence levels work the same way."],
        ["Profit", "Average gain over the money put in (average 2033 value minus $450,000)."],
        ["Sharpe ratio", "Average return above cash divided by the size of the ups and downs. Higher means more return per unit of total risk."],
        ["Sortino ratio", "Like Sharpe but only counts the downs as risk. Higher is better."],
        ["Treynor ratio", "Return above cash per unit of market risk (beta). It favors holdings that barely move with the stock market, so it likes bonds."],
    ], [1.5, 4.7], 8.6, ["l", "l"])
    D.p(f"Sharpe, Sortino and Treynor are computed on the pooled monthly returns of all futures, using {config.RISK_FREE:.0%} for cash. Because the pool mixes crash and melt-up scenarios it shows the total risk an investor faces, so the ratios (about 0.3-0.4 Sharpe) are lower than the 0.7 or so seen in real history. "
        "The ranking of splits is what we use them for; the absolute level is less important.", 9.4)

    # ===== 5 static =====
    D.h1("5. First attempt: the best fixed split")
    D.p(f"We first treated this as a classic question: which fixed split of bonds, funds and stocks is best? We tried all {len(g)} splits in 2.5% steps (every mix that adds to 100%), rebalanced monthly, "
        "inside and outside the team bounds from config.py (Bonds 10-70%, Funds 10-70%, Stocks 10-40%), judged by four measures: profit, Sharpe, Treynor and Sortino.")
    names = {"profit": "Max profit", "sharpe": "Max Sharpe", "treynor": "Max Treynor", "sortino": "Max Sortino"}
    rows = []
    for tag, lbl in (("mc", "Monte Carlo"), ("bt", "Backtest")):
        for m in ("profit", "sharpe", "treynor", "sortino"):
            for bounded in (True, False):
                sub = g[g.in_bounds] if bounded else g
                r_ = sub.loc[sub[f"{tag}_{m}"].idxmax()]
                rows.append([lbl, names[m], "in bounds" if bounded else "no bounds", f"{r_.bonds * 100:g} / {r_.funds * 100:g} / {r_.stocks * 100:g}",
                             f"{r_[f'{tag}_x_median'] / 1e3:,.0f}k", f"{r_[f'{tag}_p_shortfall']:.1%}"])
    D.table(["Method", "Objective", "Bounds", "Best split (B / F / S %)", "Median x", "Reserve short"], rows, [1.0, 1.1, 0.9, 1.7, 0.9, 1.0], 8.3, ["l", "l", "l", "l", "r", "r"])
    base = g.iloc[(g[["bonds", "funds", "stocks"]] - np.array(config.BASELINE)).abs().sum(axis=1).idxmin()]
    D.p(f"What this told us. Maximum profit simply piles into the highest-return sleeves up to the stock cap (10/50/40). Treynor, on its own, runs to nearly all bonds. Sharpe and Sortino land near 50/10/40 inside the bounds. "
        f"The team's original plan-doc split of 37.5/37.5/25 leaves the reserve short in {base.mc_p_shortfall:.1%} of futures in the Monte Carlo, and the 50/10/40 pick leaves it short in {r50.mc_p_shortfall:.1%}.")
    D.callout("A split that wins on Sharpe or profit is not good enough here. The case asks for the ten payments to be funded with a high degree of certainty. A 6-8% chance that the portfolio cannot cover the reserve breaks the 95% standard we set. "
              "That is why the work moved from 'best ratio' to 'reserve first'. The static heatmaps are kept in the appendix (Appendix A) for reference.", 9.6, "Why we did not stop here")

    # ===== 6 reserve & CPPI =====
    D.h1("6. Reserve first, and what CPPI and the multiplier mean")
    D.h2("The thin cushion")
    pv_res = R / (1 + config.PLANNING_YIELD) ** (o.MONTHS / 12)
    pv_dep = sum(a / (1 + config.PLANNING_YIELD) ** (y_ - o.FIRST_YEAR) for y_, a in config.CONTRIBUTIONS.items())
    D.p(f"The reserve is {usd(R)} in 2033. Brought back to January 2027 at {config.PLANNING_YIELD:.1%} that is {usd(pv_res)}. Laura's two deposits are worth {usd(pv_dep)} in 2027 dollars. "
        f"So only about {usd(pv_dep - pv_res)} (roughly a fifth of the money) can be put at risk without the reserve depending on the stock market. A 5% buffer on the reserve cuts that cushion further.")
    D.h2("CPPI in plain words")
    D.p("CPPI stands for constant proportion portfolio insurance. Think of it as a rule for how much to risk. You split the money into two parts: a safe part (Treasuries that will grow into exactly the reserve) and a growth part (funds and stocks). "
        "The rule says how big the growth part is allowed to be.")
    D.table(["Piece", "Meaning"], [
        ["Floor", "The amount that, put into Treasuries today, grows to exactly the reserve in 2033. It rises a little each month at the Treasury yield. The floor is the money we must not lose."],
        ["Cushion", "Portfolio value minus the floor (plus the committed 2028 deposit, in the version that counts it). It is the only money that can be lost without breaking the reserve."],
        ["Multiplier m", "How many dollars of growth assets we hold for each dollar of cushion."],
        ["Rule (every month)", "Growth money = m x cushion, but never more than the whole portfolio and never less than zero. Everything else sits in Treasuries."],
    ], [1.1, 5.1], 8.6, ["l", "l"])
    D.h3("Worked example (5% buffer, 2028 deposit counted, January 2027)")
    cush0 = 300000 + 150000 / (1 + config.PLANNING_YIELD) - RB / (1 + config.PLANNING_YIELD) ** 6
    D.p(f"Portfolio $300,000. Committed 2028 deposit in 2027 dollars: ${150000 / (1 + config.PLANNING_YIELD):,.0f}. Reserve with buffer ({usd(RB)}) brought back to 2027: ${RB / (1 + config.PLANNING_YIELD) ** 6:,.0f}. Cushion: about ${cush0:,.0f}.")
    D.table(["Multiplier", "Growth money", "Share of $300k", "Start split B / F / S"],
            [[f"m = {m_:g}", f"${m_ * cush0:,.0f}", f"{min(m_ * cush0 / 300000, 1):.0%}", f"{(1 - min(m_ * cush0 / 300000, 1)) * 100:.0f} / {min(m_ * cush0 / 300000, 1) * 50:.0f} / {min(m_ * cush0 / 300000, 1) * 50:.0f}"]
             for m_ in (1, 1.5, 2, 2.5, 3)], [1.2, 1.6, 1.6, 2.4], 8.8, ["l", "r", "r", "r"])
    D.p("Funds and Stocks are split 50/50 inside the growth part in this table, which is the stock cap we use.", 8.8, INK2)
    D.h3("Why it protects the reserve")
    D.p("If the growth part loses money, the cushion shrinks, so next month the rule automatically holds less growth and more Treasuries. If the growth part gains, the cushion grows and the rule holds more. A bad market can only eat growth money, never the safe part. "
        "Every month the rule is re-applied, so protection builds up on the way down.")
    D.h3("What the multiplier trades off")
    D.bullets([
        ("Low m (1):", "growth money equals the cushion. This is the plain 'secure the reserve, grow only the surplus' plan. Very stable, but the upside is modest."),
        ("High m (3 and up):", "more growth money for the same cushion, so a bigger best case, but also a thinner worst case and larger swings in the split over time."),
        ("Too high (4.5 and up):", "if the growth part falls by more than 1/m in a single month (about a third at m=3, a fifth at m=5) the cushion is wiped out before the rule can react, and the reserve can end up short. In our simulations multipliers of 4.5 and above stop being zero risk."),
    ])
    D.h2("The first CPPI result, and why 100% bonds at the start")
    o2 = c[(c.buffer == 0) & (~c.count_deposit) & (c.multiplier == 2) & (c.stock_share_of_growth == 0.5)].iloc[0]
    D.p(f"The first CPPI (reserve of {usd(R)}, no buffer, multiplier 2, growth part half funds and half stocks) had a median x of {usd(o2.x_median, True)}, an {o.RC:.0%} range of {usd(o2.x_range_lo, True)} to {usd(o2.x_range_hi, True)}, and never left the reserve short. "
        f"But it started the very first year at 100% bonds: in January 2027 the portfolio is only $300,000 and the floor is about $350,000, so there is no cushion at all until the $150,000 arrives in 2028. "
        f"Its median Bonds weight then fell from 100% to about {float(np.median(d['cppi_orig']['bonds'][:, 1])) * 100:.0f}% in 2028 and to about {float(np.median(d['cppi_orig']['bonds'][:, 5])) * 100:.0f}% by 2032. "
        "That was too big a swing for the team, which is what led to the steady split and to counting the 2028 deposit as safe money.")

    # ===== 7 adopted =====
    D.h1("7. The adopted plan: one split now, small yearly nudges")
    D.p("The team asked for a single allocation to set now, adjusted by less than 5 points a year if needed. We searched for it with the reserve rule built in.")
    D.h2("How we searched")
    D.bullets([
        f"Every starting split inside the team bounds ({int(g.in_bounds.sum())} splits in 2.5% steps), each combined with 20 'nudge rules' (including no nudging at all), on {config.STEADY_SEARCH_PATHS:,} futures each; the winner was re-run on all {config.MC_PATHS:,}.",
        f"The nudge rule: each January from 2028 compute the funded ratio = (portfolio + deposit) divided by what the reserve needs today. Below a lower threshold, Bonds go up 5 points; above an upper threshold, Bonds go down 5 points; in between, nothing changes. Funds and Stocks keep their ratio to each other. We tried lower thresholds {config.FUNDED_LO} and upper thresholds {config.FUNDED_HI}.",
        f"A split counts only if the reserve is short in at most {1 - config.SAFETY_PROB:.0%} of futures and the {o.RC:.0%} range of x starts at {usd(config.MIN_X_LOW)} or more (a floor we set so the quoted range stays useful). Among those, we took the best average rank of median x, Sharpe, Sortino and Treynor.",
    ])
    D.h2("The result")
    rows = [["Start split (Bonds / Funds / Stocks)", f"{sp[0]:.1%} / {sp[1]:.1%} / {sp[2]:.1%}"],
            ["Rule", f"Bonds +5 points if funded ratio under {config.ADOPTED_FUNDED[0]:g}; -5 points if over {config.ADOPTED_FUNDED[1]:g}"],
            ["Median x (extra contribution)", usd(st["x_median"])],
            [f"{o.RC:.0%} range of x", f"{usd(st['x_range_lo'])} to {usd(st['x_range_hi'])}"],
            ["Mean x", usd(st["x_mean"])],
            ["95% range of x", f"{usd(st['x_p2_5'])} to {usd(st['x_p97_5'])}"],
            ["Middle half of x", f"{usd(st['x_p25'])} to {usd(st['x_p75'])}"],
            ["Reserve short (simulation)", P(st["p_shortfall"])],
            ["Real-history replay", f"x median {usd(sth['x_median'])}; worst stretch {usd(max(d['vh'].min() - R, 0))}; reserve short {P(sth['p_shortfall'])}"],
            [f"Range to quote after the {config.FLEX_PCT:.0%} hold-back", f"{usd(np.percentile(d['x'] * flex, o.RLO))} to {usd(np.percentile(d['x'] * flex, o.RHI))}"],
            ["In today's dollars (2.5% inflation)", f"90% confident of at least {usd(np.percentile(d['x'] * flex, o.RLO) / (1 + config.INFLATION) ** (config.TARGET_YEAR - 2026))}"]]
    D.table(["Measure", "Value"], rows, [2.6, 3.6], 8.8, ["l", "l"])
    D.h2("What the nudges actually do")
    bp = d["bonds"] * 100
    rows = []
    for k in range(1, bp.shape[0]):
        dl = bp[k] - bp[k - 1]
        rows.append([str(o.FIRST_YEAR + k), f"{np.percentile(bp[k], 25):.1f}% / {np.median(bp[k]):.1f}% / {np.percentile(bp[k], 75):.1f}%", f"{(dl > 1e-6).mean():.0%}", f"{(abs(dl) <= 1e-6).mean():.0%}", f"{(dl < -1e-6).mean():.0%}"])
    D.table(["January", "Bonds weight (25th / median / 75th pct)", "Moved up", "No change", "Moved down"], rows, [0.9, 2.9, 0.9, 0.9, 0.9], 8.8, ["l", "r", "r", "r", "r"])
    D.p("In 2028 the funded ratio is often just under 1.3 right after the $150,000 deposit, so about half of futures add 5 points to Bonds then. After that most years change nothing, and when a year does change it is 5 points. "
        "Later on the nudges go both ways: after good markets Bonds come down, after weak ones they go up.", 9.6)
    if sbest is not None:
        D.callout(f"The nudges add almost nothing. The best no-nudge split ({sbest.bonds * 100:g} / {sbest.funds * 100:g} / {sbest.stocks * 100:g}) has a median x of {usd(sbest.x_median, True)} against {usd(st['x_median'], True)} with nudges, "
                  f"and a reserve-short rate of {P(sbest.p_shortfall)} against {P(st['p_shortfall'])}, which is within simulation noise. So 'set one number now' is genuinely enough. The January rule is a safety guardrail, not a source of extra return.", 9.6, "An honest finding")
    D.h2("What to remember about it")
    D.bullets([
        f"The reserve-short rate of {P(st['p_shortfall'])} sits close to our 5% limit. In the 'crash decade' scenario the reserve is short in about {sc_stats['Crash decade']['p_shortfall']:.0%} of futures, in 'terrible' about {sc_stats['Terrible']['p_shortfall']:.0%}. A shortfall would have to be covered from Laura's other income, because the case does not allow co-sponsor money for the ten payments.",
        "The 'bonds' sleeve is a bond fund, so its value moves with rates. The real Treasury ladder is only bought in 2033, at whatever yields exist then.",
        "The funds-versus-stocks mix leans on the stock strategy's edge (see section 3). Bonds near 50-60% is the robust part.",
    ])
    D.p("Charts 1 to 7 on the following pages show this plan from every angle.", 9.6, INK2)

    # ===== charts 1-7 =====
    D.image_page("Chart 1. The plan on one page", os.path.join(TEAM, "1_plan.png"), [
        ("What it is.", "A one-page summary of the adopted plan: the starting split, the January rule and the headline numbers."),
        ("How to read it.", f"Left: the three bars are the starting weights. Middle: the funded ratio is portfolio value divided by what the reserve needs today. The three zones show what we do in January. The small line underneath is the median funded ratio the simulations reach each year ({', '.join(f'{o.FIRST_YEAR + k + 1}: {np.median(d['vpath'][12 * (k + 1)] / (R / (1 + config.PLANNING_YIELD) ** ((o.MONTHS - 12 * (k + 1)) / 12))):.2f}' for k in range(5))}). Right: four tiles with the median x, the {o.RC:.0%} range, how often the reserve is covered, and the range to quote after the hold-back."),
        ("Takeaway.", "One split, one simple rule, and a reserve that is covered in about 19 of 20 futures.")])
    D.image_page("Chart 2. Where the portfolio goes, 2027 to 2033", os.path.join(TEAM, "2_projection.png"), [
        ("What it is.", "The portfolio's value through time against the dashed line for what the reserve needs (the present value of the 2033 reserve, rising at the Treasury yield)."),
        ("How to read it.", f"The dark line is the median future, the dark band is the middle half of futures and the light band is {o.RC:.0%} of futures. The jump at 2028 is the $150,000 deposit. The portfolio ends 2033 with a median of about {usd(np.median(d['vpath'][-1]), True)}."),
        ("Takeaway.", f"The bottom of the light band stays above the dashed line almost everywhere; the few futures that fall below it make up the {P(st['p_shortfall'])} shortfall.")])
    D.image_page("Chart 3. The extra contribution x", os.path.join(TEAM, "3_extra_contribution.png"), [
        ("What it is.", f"How much could be left over in 2033 above the reserve. Left: how the {config.MC_PATHS:,} futures are spread (the orange bar at zero is the futures where the reserve is short). Right: the same thing split by market scenario."),
        ("How to read it.", f"The shaded area on the left is the {o.RC:.0%} range. On the right each row is a market scenario with its odds. The line is the {o.RC:.0%} range, the thick bar the middle half and the dot the median."),
        ("Takeaway.", f"Median x is {usd(st['x_median'], True)}. In a crash decade the median is only {usd(sc_stats['Crash decade']['x_median'], True)} and the reserve is short in {P(sc_stats['Crash decade']['p_shortfall'])} of those futures; in a melt-up it is about {usd(sc_stats['Insane']['x_median'], True)}.")])
    D.image_page("Chart 4. Where our split sits among every split we tested", os.path.join(TEAM, "4_heatmaps.png"), [
        ("What it is.", "Heatmaps over all starting splits inside the team bounds (each square is one split; Bonds across, Stocks up, Funds is the rest), all using the same January rule."),
        ("How to read it.", "Darker blue is better for profit, Sharpe, Sortino, Treynor and the low end of the range. Light gray squares fail the 95% reserve rule. The black dot is our split; a star marks the best safe split for that measure. The orange panel shows the chance the reserve is short, with a black line at our 5% limit."),
        ("Takeaway.", "Every split with less than about 47% in bonds fails the reserve rule. Among those that pass, results are flat across a wide area, so the exact pick matters much less than staying on the safe side of the line.")])
    D.image_page("Chart 5. Replaying real history", os.path.join(TEAM, "5_history.png"), [
        ("What it is.", "What our plan would have produced for every possible six-year stretch starting between 1993 and 2020, using real returns."),
        ("How to read it.", "Each point is a stretch's extra contribution x, plotted by the month it starts. The orange dots mark stretches that end in a crash. Left of the dotted line the stock picks are modeled from the market; right of it they are the real strategy returns."),
        ("Takeaway.", f"Lowest {usd(max(d['vh'].min() - R, 0), True)} (the stretch ending February 2009), median {usd(sth['x_median'], True)}, highest {usd(max(d['vh'].max() - R, 0), True)}. The reserve was covered in every stretch. Real history is kinder than our cautious simulation, which is expected.")])
    D.image_page("Chart 6. How little the split moves", os.path.join(TEAM, "6_nudges.png"), [
        ("What it is.", "How the Bonds weight changes year to year under the January rule."),
        ("How to read it.", "Left: the Bonds weight each January (median line, middle half, and lowest to highest future). Right: for each January, the share of futures where Bonds went up, stayed the same or went down."),
        ("Takeaway.", "After the 2028 deposit most years are no change, and any move is exactly 5 points. The split stays between about 45% and 64% Bonds in every simulated future.")])
    D.image_page("Chart 7. Why this split: the options compared", os.path.join(TEAM, "7_options.png"), [
        ("What it is.", "Our adopted split next to other candidates, measured on the same futures."),
        ("How to read it.", f"Dot = median x, thin line = {o.RC:.0%} range, thick bar = middle half. The right-hand column is the chance the reserve is short; orange means above our 5% limit."),
        ("Takeaway.", "The team's original split and the earlier 50/10/40 pick are both short too often. 70/10/20 is safe but gives up about $18k of median. The first CPPI is never short but has a lower median and the big swings in its split. Our split balances the two.")])

    # ===== 8 zero-risk CPPI =====
    D.h1("8. Zero-risk CPPI with a 5% buffer, not starting at 100% bonds")
    D.p("The team then asked a sharper question: what if we want no risk at all of missing the reserve, with an extra 5% buffer, and still do not want to start with 100% bonds? We ran permutations and combinations and made a menu.")
    D.h2("What changed in the model")
    D.bullets([
        ("5% buffer.", f"The reserve target becomes {usd(RB)} instead of {usd(R)}. x is what is left above the buffered amount, so the buffer is insurance, not spare cash."),
        ("Counting the committed 2028 deposit.", "The case timeline says $150,000 arrives in January 2028. A safe asset you are certain to receive is worth counting as part of the safe money, the same way a pension counts in a retirement plan. "
                                                "So the cushion = portfolio + present value of the 2028 deposit - the floor. That is what lets CPPI start below 100% bonds. If the deposit did not arrive, no allocation could fund the reserve anyway."),
        ("Zero risk.", f"We call it zero risk when the reserve is short in at most {config.CPPI_ZERO_RISK:.2%} of the {config.MC_PATHS:,} futures (15 futures)."),
        ("What we tried.", f"{len(c)} runs: buffers {config.CPPI_BUFFERS}, the 2028 deposit counted or not, {len(config.CPPI_MULTIPLIERS)} multipliers (1 to 6 in half steps) and {c['stock_share_of_growth'].nunique()} stock shares of the growth part (0% to 100% in 10% steps)."),
    ])
    D.h2("The menu of options")
    D.p("Counting the deposit, the starting Bonds weight depends only on the multiplier. We take the best setting for each multiplier with the growth part at the 50% stock cap (more stocks improved every ratio, so the cap binds).")
    rows, rows2 = [], []
    for letter, i in menu.items():
        r_ = c.loc[i]
        rows.append([letter, f"m = {r_.multiplier:g}", f"{r_.start_bonds * 100:.0f} / {r_.start_funds * 100:.0f} / {r_.start_stocks * 100:.0f}", usd(r_.x_median, True),
                     f"{r_.x_range_lo / 1e3:,.0f}k to {r_.x_range_hi / 1e3:,.0f}k", f"{r_.p_shortfall:.2%}", f"{r_.chg_after * 100:.0f} pts"])
        rows2.append([letter, f"{r_.sharpe:.2f}", f"{r_.sortino:.2f}", f"{r_.treynor:.3f}"] + [f"{r_[f'bonds_{o.FIRST_YEAR + k}'] * 100:.0f}%" for k in range(6)])
    D.table(["", "Multiplier", "Start B / F / S %", "Median x", f"{o.RC:.0%} range", "Reserve short", "Typical yearly move"], rows, [0.4, 0.9, 1.3, 0.9, 1.4, 0.9, 1.1], 8.4, ["l", "l", "r", "r", "r", "r", "r"])
    D.table(["", "Sharpe", "Sortino", "Treynor"] + [f"Bonds {o.FIRST_YEAR + k}" for k in range(6)], rows2, [0.4, 0.7, 0.7, 0.7] + [0.8] * 6, 8.2, ["l"] + ["r"] * 9)
    D.p("The last six columns are the median Bonds weight at the start of each year. The jump in 2028 is the $150,000 deposit arriving as safe money. 'Typical yearly move' is the average change in the Bonds weight from year to year after 2028.", 8.8, INK2)
    D.h2("How the options compare with everything we kept as references")
    ref = S["ref"]
    D.table(["", "Basis", "Start Bonds", "Median x", f"{o.RC:.0%} range of x", "Reserve short"], ref, [2.3, 1.1, 0.8, 0.8, 1.3, 0.9], 8.2, ["l", "l", "r", "r", "r", "r"])
    D.p("'Original basis' rows are exactly as first reported (reserve of $430k, no buffer). 'Same buffer' rows measure the earlier plans against the buffered reserve so they can be compared with the new options; the steady-split buffered row is approximate because its January rule was tuned for the unbuffered reserve.", 8.8, INK2)
    D.h2("What the 5% buffer costs")
    rows = []
    for letter, i in menu.items():
        r_ = c.loc[i]
        nb = c[(c.buffer == 0) & c.count_deposit & (c.multiplier == r_.multiplier) & (c.stock_share_of_growth == r_.stock_share_of_growth)].iloc[0]
        rows.append([f"{letter} (m = {r_.multiplier:g})", usd(nb.x_median, True), usd(r_.x_median, True), f"{(r_.x_median - nb.x_median) / 1e3:+,.0f}k"])
    D.table(["Option", "Median x, no buffer", "Median x, 5% buffer", "Change"], rows, [1.6, 1.5, 1.5, 1.0], 8.8)
    D.p("About $21,500 of that change is simply the buffer itself no longer counting as spare; the rest is the extra safety it asks for, since more money is held in Treasuries.", 9.4)
    D.h2("How to choose")
    D.bullets([
        ("Want the gentlest start and the least movement?", "Option A (74% bonds) moves about 2 points a year and has the narrowest range, but also the smallest median."),
        ("Want a balance?", "Options B and C (61% and 48% bonds) keep a reasonable low end ($53k and $39k for the 80% range) with a median of $146k and $158k. B's split moves about 5 points a year, C's about 9."),
        ("Want the most upside?", "D and E raise the median to $165-173k and the top of the range above $600k, but their low end falls to $27k and $18k, they start with 36% and 23% bonds, and in good markets they can go all the way to 0% bonds."),
        ("Prefer one fixed split?", "The adopted steady split has a higher median ($221k on the original basis) but it is not zero risk. If the team accepts a small chance of a top-up, it is simpler and moves less."),
    ])
    D.callout("Counting the 2028 deposit assumes the $150,000 really arrives (the case timeline says it does). The stock/fund mix is set to the 50% stock cap in the menu; lowering that cap trades some upside for less stock concentration. "
              "CPPI must be rebalanced every month, so check that this fits what the IPS says about rebalancing.", 9.4, "Conditions on the zero-risk options")

    # ===== charts 8-12 =====
    D.image_page("Chart 8. Every CPPI setting: start bonds versus payoff", os.path.join(TEAM, "8_cppi_options.png"), [
        ("What it is.", "Each dot is one CPPI setting (multiplier and stock/fund mix) with the 5% buffer and the 2028 deposit counted. The x-axis is the Bonds share in 2027, the y-axis is the median x."),
        ("How to read it.", "Darker blue means a higher multiplier. Hollow gray dots can leave the reserve short and are not allowed. Letters A to E are the menu. The orange squares are standard CPPI (deposit not counted), which starts at 100% bonds whatever the multiplier. The diamond and the white square are the references: the adopted steady split and the first CPPI on their original basis."),
        ("Takeaway.", "Counting the deposit opens up the whole range from 74% bonds down to 0%. Each step to the right adds median x but the cost is the thinner low end shown in chart 12.")])
    D.image_page("Chart 9. Every CPPI setting we tried, as heatmaps", os.path.join(TEAM, "9_cppi_heatmaps.png"), [
        ("What it is.", "Eight heatmaps over every combination of CPPI multiplier (columns) and share of stocks in the growth part (rows), with the 5% buffer and the deposit counted."),
        ("How to read it.", "Panels: Bonds % at the start, median x, the low end of the 80% range, the chance the reserve is short, Sharpe, Sortino, Treynor and the typical yearly move in the split after 2028. Light gray cells are not zero risk. Circled letters are the menu options."),
        ("Takeaway.", "Median x and the ratios improve with more stocks and a higher multiplier, while the low end of the range and the stability of the split worsen. Beyond multiplier 4 the reserve can be short.")])
    D.image_page("Chart 10. The options side by side", os.path.join(TEAM, "10_cppi_menu.png"), [
        ("What it is.", "For options A to E: the starting split, the payoff range and the chance the reserve is short. Below the line are the references kept from earlier work."),
        ("How to read it.", "Left: start split in 2027. Middle: x with the 80% range (thin line), middle half (thick bar) and median (dot). Right: chance the reserve is short."),
        ("Takeaway.", "All five new options and the first CPPI have no shortfall. The adopted steady split has the best median but a 4.6% (6.4% against the buffered reserve) chance of shortfall.")])
    D.image_page("Chart 11. How each option's split moves over time", os.path.join(TEAM, "11_cppi_glide.png"), [
        ("What it is.", "The Bonds weight at the start of each year for each option and for the two earlier plans (gray)."),
        ("How to read it.", "Line = median future; darker band = middle half; lighter band = 5th to 95th percentile. The 2028 jump is the $150,000 deposit arriving as safe money."),
        ("Takeaway.", "The first CPPI (REF 2) drops from 100% to about 57% then to 44%: the swing the team rejected. Option A barely moves; B and C drift gently; D and E can swing widely across futures.")])
    D.image_page("Chart 12. The numbers: ranges at every confidence level and the odds of reaching an amount", os.path.join(TEAM, "12_cppi_ranges.png"), [
        ("What it is.", "A table of the range of x at 10%, 20%, ... 90% and 95% confidence for each option and for the references, plus the chance x reaches at least $50k, $100k, $150k, $200k, $300k and $400k."),
        ("How to read it.", "A 50% range is the middle half of futures; an 80% range runs from the 10th to the 90th percentile. Shading shows how high the low end is (top table) or how likely the amount is (bottom table)."),
        ("Takeaway.", "A higher multiplier shifts odds from the middle to the extremes: the chance of at least $100k falls slightly from option A to E while the chance of at least $200k nearly triples. The full table is repeated as text in section 9.")])

    # ===== 9 range table text =====
    D.h1("9. The range of x at every confidence level (numbers)", landscape=True)
    cols, (lab1, cel1, _), (lab2, cel2, _) = S["tables"]
    D.p("All values are in thousands of dollars. Columns: REF 1 and REF 2 are the earlier plans as first reported (no buffer); REF 1b and REF 2b are the same plans measured against the 5% buffered reserve; A to E are the new zero-risk options.", 9.2, INK2)
    hdr = [""] + [f"{c_[0]}\n{c_[1]}" for c_ in cols]
    D.table([x_.replace("\n", " ") for x_ in hdr], [[lab1[i]] + cel1[i] for i in range(len(lab1))], [2.2] + [0.9] * len(cols), 8.0, ["l"] + ["c"] * len(cols))
    D.table(["Chance of reaching"] + [c_[0] for c_ in cols], [[lab2[i]] + cel2[i] for i in range(len(lab2))], [2.2] + [0.9] * len(cols), 8.0, ["l"] + ["c"] * len(cols))
    D.p("Example: option C's 80% range is $39k to $491k, so 4 futures in 5 land inside it; its 50% range, $80k to $291k, is the central half.", 8.6)

    # ===== 10 reserve sizing =====
    D.h1("10. Is the reserve big enough? Reserve size and yield sensitivity")
    D.p(f"The {usd(R)} reserve has no cushion built in. It is exactly the cost of ten $50,000 payments if bought as Treasuries yielding {config.PLANNING_YIELD:.1%} and held to maturity (the first payment is due at once). "
        "The payments total $500,000; the reserve is smaller because it earns interest while it waits. The only margin is that 3.5% is below the roughly 4% short-term T-bill rate in our data, but that is a short-term rate and says little about long-term yields in 2033.")
    rows = []
    for lbl, res in (("Yield 4.0%", riskfree_reserve(0.04)), ("As modeled, 3.5%", R), ("Yield 3.0%", riskfree_reserve(0.03)), ("Yield 2.5%", riskfree_reserve(0.025)), ("Yield 2.0%", riskfree_reserve(0.02)),
                     ("+5% buffer", R * 1.05), ("+10% buffer", R * 1.10)):
        x_ = np.maximum(d["v"] - res, 0)
        rows.append([lbl, usd(res), P(float((d["v"] < res).mean())), usd(np.median(x_), True), f"{np.percentile(x_, o.RLO) / 1e3:,.0f}k to {np.percentile(x_, o.RHI) / 1e3:,.0f}k"])
    D.table(["Assumption", "Reserve size", "Reserve short", "Median x", f"{o.RC:.0%} range"], rows, [1.7, 1.2, 1.1, 1.0, 1.4], 8.8)
    D.p("These rows hold the adopted split's path fixed (so they are approximate). The message: pricing the reserve at 3.0% already puts the adopted split just over the 5% limit. To keep the adopted split and stay under 5% with extra margin the model would have to pick a safer split, probably with more bonds and a lower median x. "
        "The zero-risk CPPI options in section 8 are the way to get a buffer and no shortfall at the same time.", 9.6)

    # ===== 11 risks =====
    D.h1("11. Assumptions, limits and what could go wrong")
    D.table(["Assumption or limit", "Why it matters", "How we handled it"], [
        ["Market-scenario odds", "They are our judgment, not estimates from data. Changing them moves every result.", "Editable in config.SCENARIOS; spread checked against real six-year returns."],
        ["Stock strategy edge", "2.2% a year, t-stat about 0.8, survivorship bias before 2019. It may not persist.", "Keep only half; sensitivity run with none and with all of it. Bonds stay near 50-60% either way."],
        ["Stocks before July 2011", "The strategy only has 183 months, so older months are modeled from the market.", "Beta, kept alpha and the strategy's own residual noise; flagged on chart 5."],
        ["Planning yield 3.5%", "2033 Treasury yields are unknown. Lower yields make the reserve more expensive.", "Sensitivity table in section 10; the 5% buffer option."],
        ["Bonds sleeve is a fund", "Its value moves with rates. The reserve itself is a held-to-maturity ladder bought in 2033.", "Simulation measures the fund; the CPPI versions model the safe part as exactly earning the planning yield."],
        ["Monthly rebalancing", "Real WInS trading is by hand and has costs.", "Model assumes monthly rebalancing with no costs; less frequent rebalancing needs a re-run."],
        ["The 2028 deposit", "The zero-risk CPPI options count it as safe money.", "It is in the case timeline; without it the reserve could not be funded by any split."],
        ["Gap risk in CPPI", "A very fast crash between rebalances can break the floor at high multipliers.", "Multipliers of 4.5 and above are not zero risk in our runs."],
        ["Judgment thresholds", "The $50k low end of the range, the 50% stock cap, the 20% flexibility hold-back and the 5% / 95% / 80% levels are team choices.", "All in config.py; change and re-run."],
        ["WInS vs projections", "WInS gains and losses are not part of Laura's projections. WInS may not offer mutual funds.", "Projections start from the case cash flows; use ETFs that track our sleeves where needed."],
    ], [1.5, 2.6, 2.3], 8.2, ["l", "l", "l"])

    # ===== 12 next steps =====
    D.h1("12. Decisions for the team and how this feeds the deliverables")
    D.h2("Decisions to make")
    D.bullets([
        ("Plan:", "stay with the adopted steady split (one number, small nudges, 4.6% chance of a top-up) or move to a zero-risk CPPI option (A to E) with a 5% buffer. Section 8 gives the trade-offs."),
        ("Thresholds:", f"is a {o.RC:.0%} range with a low end of at least {usd(config.MIN_X_LOW)} the right standard for what we tell co-sponsors? Is {config.SAFETY_PROB:.0%} (or the stricter zero-risk) the right meaning of 'high degree of certainty'?"),
        ("Stock cap:", "keep stocks at no more than half of the growth part, or lower it."),
        ("Reserve yield:", "keep 3.5% or price the reserve more cautiously (3.0% or a 5% buffer)."),
    ])
    D.h2("For the IPS (due Nov 6, 500 words, no calculations)")
    D.bullets([
        "Say the central idea in words: protect the ten payments first, grow only the surplus, keep the split steady and adjust slowly.",
        "Define high certainty (for example, the reserve is covered in at least 95% of tested futures) and say it was tested with simulation and real-history replays, without quoting numbers.",
        "Explain how the mix changes: Bonds near the middle of the portfolio now, small yearly nudges based on how comfortably the portfolio covers the reserve, and the actual Treasury ladder bought in 2033, with maturities matched to each payment.",
        "Say how flexibility is protected (part of the surplus is held back) and why the range quoted to co-sponsors is deliberately conservative.",
    ])
    D.h2("For the Final Report (due Dec 4)")
    D.bullets([
        "Use the numbers and charts in this PDF: reserve size and how it was found, the projection (chart 2), the extra contribution and its range (charts 3 and 12), the stress scenarios, the history replay (chart 5), and the option comparisons (charts 7 and 10).",
        "State all assumptions in section 11 and show how favorable and unfavorable outcomes change the recommendation.",
        "Cite sources for any research (momentum, Magic Formula, CPPI) as the Final Report requires, and record any AI help in the Works Cited as Wharton's rules ask.",
    ])
    D.h2("For WInS trading")
    D.p("The WInS portfolio is evidence of how the strategy is carried out, not part of the projections. It should look like the plan: a large bonds or Treasury-style sleeve, a diversified funds or ETF core, and a smaller sleeve of the strategy's stock picks. "
        "Trades are due to stop on Nov 6.")

    # ===== 13 regenerate =====
    D.h1("13. How to regenerate everything")
    D.p("All results come from the code in the repository. After changing an assumption in config.py run, in this order, from the repository folder:")
    D.table(["Command", "What it does"], [
        [".venv/bin/python -m quant.run --sleeve-only", "Re-exports the stock strategy's monthly returns (output/stock_sleeve.csv). Only needed if the strategies or prices changed."],
        [".venv/bin/python optimize.py", "About 2 minutes. Runs the backtest, Monte Carlo, static grid, CPPI grids, steady-split search and zero-risk CPPI options. Writes the CSVs in output/allocation/."],
        [".venv/bin/python visuals.py", "About 1 minute. Draws the 12 team charts in output/team/ for the adopted plan in config.ADOPTED_SPLIT."],
        [".venv/bin/python -m quant.run, stock_data.py, stock_charts.py", "Only for the stock-strategy part (sections 15-22): about 6 + 6 minutes + 20 seconds. See section 22."],
        [".venv/bin/python report.py", "About 1 minute. Builds this PDF."],
    ], [2.9, 3.3], 8.4, ["l", "l"])
    D.h2("Where things are")
    D.table(["File", "Contents"], [
        ["config.py", "All settings: scenarios, buffers, thresholds, adopted plan (ADOPTED_SPLIT, ADOPTED_FUNDED), bounds, reserve yield."],
        ["optimize.py", "The analysis: backtest, Monte Carlo, static grid, CPPI and steady-split searches."],
        ["visuals.py", "The 12 team charts. report.py: this PDF."],
        ["output/allocation/", "CSVs: grid, scenarios, x_projection, cppi_grid, cppi_options_grid, steady_grid."],
        ["output/team/", "The 12 charts and this PDF."],
        ["output/reference/", "Earlier technical charts kept as snapshots (Appendix A)."],
        ["output/stock_sleeve.csv", "Monthly returns of the 50/50 momentum + Magic Formula stock sleeve."],
        ["stock_data.py, stock_charts.py, stock_pages.py", "Stock-strategy backtest data (output/stock/), charts 13-28, and the PDF pages for sections 15-22."],
    ], [2.0, 4.2], 8.4, ["l", "l"])

    # ===== 14 glossary =====
    D.h1("14. Glossary")
    D.table(["Word", "Plain meaning"], [
        ["Allocation", "How the money is split between bonds, funds and stocks."],
        ["Alpha / Beta", "Beta: how much a holding moves with the stock market. Alpha: average extra return the market does not explain."],
        ["Backtest", "Applying a plan to what really happened in the past."],
        ["Buffer", "Extra money, here 5%, added on top of the reserve for safety."],
        ["Confidence range", "The band that holds the outcome that share of the time. 80%: from the 10th to the 90th percentile."],
        ["CPPI", "Constant proportion portfolio insurance: risk a multiple of the cushion above a protected floor."],
        ["Cushion / Floor", "Floor: the amount needed today to be certain of the reserve. Cushion: what we have above it."],
        ["Drawdown", "The biggest peak-to-trough fall."],
        ["Funded ratio", "Portfolio value divided by what the reserve needs today. Over 1 means enough on paper."],
        ["Monte Carlo", "Running thousands of randomly built possible futures to see the spread of results."],
        ["Percentile", "The 10th percentile is the value that 10% of outcomes are below."],
        ["Reserve", "The money set aside at the start of 2033 to pay the ten $50,000 payments."],
        ["Sharpe / Sortino / Treynor", "Return per unit of total risk / downside risk / market risk."],
        ["Sleeve", "One part of the portfolio (bonds, funds or stocks)."],
        ["Treasury ladder", "Treasuries timed to mature just before each payment, so each payment is covered if held to maturity."],
        ["x", "Extra contribution: the portfolio in 2033 minus the reserve."],
    ], [1.6, 4.6], 8.6, ["l", "l"])

    # ===== stock strategies =====
    stock_pages.add(D, S["stock"])

    # ===== appendix =====
    D.h1("Appendix A. Earlier technical charts kept as reference")
    D.p("These seven charts are snapshots from the earlier stages of the work, generated before the team charts. They are kept exactly as they were. They use the settings in force on 26 October 2026 (95% reserve rule, 80% range) and the 3.5% reserve with no buffer. "
        "They are no longer redrawn by the code; the files are in output/reference/.")
    for fn, title, txt in (
        ("heatmaps_montecarlo.png", "A1. Static split heatmaps, Monte Carlo", "Profit, Sharpe, Treynor and Sortino for every fixed split. Star = best overall, diamond = best inside the team bounds, dot = the 50/10/40 pick. Dashed line = team bounds."),
        ("heatmaps_backtest.png", "A2. Static split heatmaps, real-history backtest", "The same four measures on every real six-year stretch from 1993 to 2026. Real history favors slightly more bonds in Sharpe terms and shows much higher ratios than the cautious simulation."),
        ("x_projection.png", "A3. Extra contribution x for the 50/10/40 static split", "Portfolio value and x by market scenario for the earlier static pick, with a 95% range. It shows the reserve short in about 6% of futures."),
        ("heatmaps_cppi.png", "A4. First reserve-first CPPI heatmaps (no buffer, deposit not counted)", "Eight panels over multiplier and stock share. Black box = the first CPPI choice (m=2, 50/50). This is the CPPI that starts at 100% bonds."),
        ("cppi_projection.png", "A5. First reserve-first CPPI projection (m=2, 50/50)", "Value against the floor, the share in the growth part over time, and x by scenario. The growth share is 0% in 2027 and 43% in 2028."),
        ("heatmaps_steady.png", "A6. Steady-split heatmaps (search over starting splits)", "The search behind the adopted plan: eight panels over starting splits for the chosen nudge rule, with the safe region and the best split per measure."),
        ("steady_projection.png", "A7. Steady split projection", "Value against the reserve, the Bonds weight each January and x by scenario for the adopted 55/12.5/32.5 split."),
    ):
        D.image_page(title, os.path.join(REF, fn), [("About.", txt)])


def main():
    os.makedirs(TEAM, exist_ok=True)
    d = v.compute()
    c, menu, paths = v.cppi_data(d)
    cols, T1, T2 = v.range_tables(d, c, menu, paths)
    g = pd.read_csv(os.path.join(o.OUT_DIR, "grid.csv"))
    sg = pd.read_csv(os.path.join(o.OUT_DIR, "steady_grid.csv"))
    sc = pd.read_csv(os.path.join(o.OUT_DIR, "scenarios.csv"))
    x_ = lambda st_: f"{st_['x_range_lo'] / 1e3:,.0f}k to {st_['x_range_hi'] / 1e3:,.0f}k"
    so, co, ob = d["steady_orig"], d["cppi_orig"], d["cppi_orig_buf"]
    ref = [["REF 1  Adopted steady split 55 / 12.5 / 32.5", "original", "55%", f"{so['x_median'] / 1e3:,.0f}k", x_(so), f"{so['p_short']:.1%}"],
           ["REF 1b  same split", "same buffer (approx.)", "55%", f"{d['steady_ref']['x_median'] / 1e3:,.0f}k", x_(d["steady_ref"]), f"{d['steady_ref']['p_short']:.1%}"],
           ["REF 2  First reserve CPPI m=2, 50/50", "original", "100%", f"{co['x_median'] / 1e3:,.0f}k", x_(co), f"{co['p_short']:.2%}"],
           ["REF 2b  same CPPI", "same buffer", "100%", f"{ob['x_median'] / 1e3:,.0f}k", x_(ob), f"{ob['p_short']:.2%}"]]
    for letter, i in menu.items():
        r_ = c.loc[i]
        ref.append([f"{letter}  CPPI m={r_.multiplier:g}, deposit counted", "5% buffer", f"{r_.start_bonds:.0%}", f"{r_.x_median / 1e3:,.0f}k", f"{r_.x_range_lo / 1e3:,.0f}k to {r_.x_range_hi / 1e3:,.0f}k", f"{r_.p_shortfall:.2%}"])
    S = {"d": d, "c": c, "menu": menu, "paths": paths, "g": g, "sg": sg, "sc": sc, "st": o.x_stats(d["v"]), "sth": o.x_stats(d["vh"]), "tables": (cols, T1, T2), "ref": ref, "toc": []}
    S["stock"] = stock_pages.load()
    tmp = os.path.join(tempfile.gettempdir(), "report_pass1.pdf")
    found = build(tmp, {**S, "toc": [("placeholder", 0)] * 70})        # pass 1 only collects the page numbers
    for _ in range(3):                                                  # the contents list can run to two pages: repeat until the page numbers settle
        found2 = build(PDF, {**S, "toc": found})
        if found2 == found:
            break
        found = found2
    print("Wrote", PDF, f"({len(found2)} sections)")


if __name__ == "__main__":
    main()
