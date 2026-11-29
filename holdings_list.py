# Builds output/team/Holdings_List.pdf: every fund and Treasury we buy, with a short reason for each.
# The evidence behind the reasons is in Bonds_and_Funds.pdf (sleeves.py, sleeves_report.py).
# Run: .venv/bin/python holdings_list.py
import os

import pandas as pd

import config
import ips_plan as ip
import report as rp
import sleeves as sl
import sleeves_report as sr
import visuals as v

PDF = os.path.join(v.OUT, "Holdings_List.pdf")
usd = rp.usd


def compose(D, S):
    det = ip.run_paths()["det"]
    g = float(det["share"][0, 0])
    grow, safe = 300000 * g, 300000 * (1 - g)
    sp, ndq = grow * 0.5 * sl.SP_SHARE, grow * 0.5 * (1 - sl.SP_SHARE)
    z = sr.security(S, "91282CFV8")

    D.page()
    D.text(D.M, 0.75, "Capital Crew  |  Laura Gao plan  |  29 November 2026", 10, True, v.BLUE)
    D.text(D.M, 1.03, "The funds and Treasuries we buy", 21, True, v.DARK)
    D.y = 1.62
    D.h2("Before 2033: bought in January 2027")
    D.table(["What we buy", "Jan 2027 (share)", "Why"], [
        [f"U.S. Treasury principal STRIPS due 15 Nov 2032, CUSIP {z['principal_strip_cusip']}", f"{usd(safe)} ({(1 - g):.1%})",
         "This is our safe money. The U.S. government pays a set amount on a set date, just before we build the 2033 ladder. Held to that date, price swings along the way do not change the payout. "
         "In our test it had the lowest chance of missing the reserve: 1.3%, against 2.1% to 2.4% for Treasury funds and 3.9% for Treasury bills."],
        ["VOO (Vanguard S&P 500 ETF)", f"{usd(sp)} ({sp / 300000:.1%})",
         "Covers the S&P 500 part of the IPS. It spreads money across about 500 large U.S. companies. Its 0.03% yearly fee ties IVV for the lowest of the S&P 500 funds we compared, and it moved almost exactly like them."],
        ["QQQM (Invesco Nasdaq-100 ETF)", f"{usd(ndq)} ({ndq / 300000:.1%})",
         "Covers the Nasdaq index part of the IPS. It tracks the Nasdaq-100 for a 0.15% yearly fee, below QQQ (0.18%). A Nasdaq Composite fund, ONEQ (0.21%), gave nearly the same result inside our plan, so the lower fee decided it."]],
        [1.9, 1.05, 3.85], size=8.8, align=["l", "l", "l"])
    D.p("Why 60% VOO and 40% QQQM: this is our judgment, because the backtests did not pick a clear winner. The S&P 500 is broader, so it gets the larger part. The Nasdaq-100 leans toward large technology and growth companies and has had deeper falls. The two funds own many of the same companies.", 9.6)
    D.p(f"The other {usd(grow * 0.5)} ({g * 0.5:.1%}) goes to individual stocks, which are not listed here. All amounts above are only the starting mix from our CPPI rule. Each January the rule sets new ones.", 9.6)
    D.h2("Backups, only if the first choice is not available")
    D.table(["Backup", "Replaces", "Why, and the catch"], [
        [f"Treasury note {z['int_rate']:g}% due 15 Nov 2032, CUSIP 91282CFV8", "The 2032 STRIPS",
         "Same government borrower and same end date. The catch: it pays interest along the way, which we must reinvest at whatever rate is then available."],
        ["IBTM (iShares iBonds Dec 2032 Term Treasury ETF)", "The 2032 STRIPS",
         "Holds Treasuries and ends in December 2032, and trades like a stock. Our test result was close (1.4% chance short). It charges 0.07% a year and does not promise a set payout."],
        ["IVV (iShares Core S&P 500 ETF)", "VOO", "Same index and same 0.03% fee. An equal substitute."]],
        [2.3, 1.05, 3.45], size=8.8, align=["l", "l", "l"])
    D.p("WInS is frozen, so this list changes nothing there. This is competition analysis, not personal financial advice.", 9.2, v.INK2)

    D.page()
    D.y = 0.75
    D.h2("From January 2033: the Treasury ladder")
    D.p("We buy this once, in January 2033, and hold each piece until it matures. Each STRIPS pays $50,000 the November before the January payment it covers. We buy $50,000 of face value on each line.", 9.8)
    rows = [["Jan 2033", "Cash", "none", "$50,000", "The first payment is due right away, so it needs no investment."]]
    first_interest = True
    for year, under, _ in sr.LADDER:
        due = f"15 Nov {year - 1}"
        cost = usd(config.PAYMENT / (1 + ip.Y) ** (year - 2033))
        if under:
            r = sr.security(S, under)
            assert pd.Timestamp(r["maturity_date"]) == pd.Timestamp(due)
            kind, code = f"Principal STRIPS due {due}", str(r["principal_strip_cusip"])
            why = "Matures about seven weeks before this payment."
        else:
            kind, code = f"Interest STRIPS due {due}", "ask broker"
            why = f"We found no note due {due}. An interest STRIPS is also a U.S. government payment on that date."
            if not first_interest:
                why = "Fills this date for the same reason as January 2037."
            first_interest = False
        rows.append([f"Jan {year}", kind, code, cost, why])
    rows.append(["Total", "Ten payments, $500,000", "", usd(ip.RESERVE), "What the reserve costs if yields are 3.5%. The real cost depends on yields in 2033."])
    D.table(["Pays", "What we buy", "CUSIP", "Cost at 3.5%", "Why"], rows, [0.7, 1.9, 0.85, 0.75, 2.6], size=8.6, align=["l", "l", "l", "r", "l"])
    D.h2("Why Treasuries and no funds in the reserve")
    D.p("Laura's ten payments must not depend on how markets do. Each STRIPS is matched to one payment, so nothing has to be sold early at an unknown price. A bond fund has no set payout date, and a stock fund can fall just when cash is needed. The reserve therefore holds no funds or stocks.", 9.8)
    D.h2("Before any real purchase")
    D.bullets(["These choices are our recommendation. The IPS names the categories, but not these tickers, CUSIPs or the 60 / 40 split, so the team should confirm them.",
               "Confirm every CUSIP, price and availability with a broker. STRIPS are bought through a broker, not TreasuryDirect.",
               "The starting amounts assume two things the IPS does not state: a 5% extra cushion on the reserve, and counting today's value of the $150,000 due in 2028 as safe money.",
               "Test figures come from simulations with Treasury yields starting at 3.5% and a floor fixed at 3.5%. They are not guarantees. Fees were checked on 28 November 2026."], size=9.2)


def main():
    S = {"sec": sl.treasury_securities()}
    D = rp.Doc(PDF)
    D.foot = "Holdings list"
    compose(D, S)
    D.done()
    print(PDF, D.n, "pages")


if __name__ == "__main__":
    main()
