# Builds output/team/IPS_Allocation_Table.png: the IPS starting mix (48% Treasuries / 26% index funds / 26% stocks).
# Run: .venv/bin/python allocation_table.py
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

import sleeves as sl  # noqa: E402
import visuals as v  # noqa: E402

PNG = os.path.join(v.OUT, "IPS_Allocation_Table.png")
TOTAL = 300_000
TREASURY, FUNDS, STOCKS = 0.48, 0.26, 0.26
NAVY, LINE = "#21498a", "#b7b7b7"

STOCK_NAMES = [
    ("ANF", "Abercrombie & Fitch Co."), ("BMY", "Bristol-Myers Squibb Co."), ("CROX", "Crocs, Inc."),
    ("CSCO", "Cisco Systems, Inc."), ("GEN", "Gen Digital Inc."), ("HPQ", "HP Inc."), ("ILMN", "Illumina, Inc."),
    ("INCY", "Incyte Corporation"), ("MLI", "Mueller Industries, Inc."), ("MO", "Altria Group, Inc."),
    ("MRK", "Merck & Co., Inc."), ("MU", "Micron Technology, Inc."), ("WST", "West Pharmaceutical Services"),
    ("RS", "Reliance, Inc."), ("PII", "Polaris Inc."), ("SAIC", "Science Applications International"),
    ("TTEK", "Tetra Tech, Inc."), ("STX", "Seagate Technology Holdings"), ("TGT", "Target Corporation"),
    ("SNDK", "Sandisk Corporation")]

HEAD = ["Ticker", "Name of Investment", "Asset Type", "Amount", "% of Portfolio", "Annual Re-evaluation"]
WIDTHS = [185, 640, 200, 245, 245, 335]
ALIGN = ["l", "l", "c", "c", "c", "c"]


def holdings():
    rows = [(sl.NOTE_CUSIP, "U.S. Treasury Note 4.125%, due 11/15/2032", "Bond", TREASURY, "Percentage"),
            ("VOO", "Vanguard S&P 500 ETF", "Fund", FUNDS * sl.SP_SHARE, "Percentage"),
            ("QQQM", "Invesco NASDAQ 100 ETF", "Fund", FUNDS * (1 - sl.SP_SHARE), "Percentage")]
    rows += [(t, n, "Stock", STOCKS / len(STOCK_NAMES), "Asset & Percentage") for t, n in STOCK_NAMES]
    assert abs(sum(r[3] for r in rows) - 1) < 1e-9
    return [[t, n, kind, f"${w * TOTAL:,.2f}", f"{w:.1%}", review] for t, n, kind, w, review in rows]


def draw():
    rows = holdings()
    rh, pad, margin = 40.5, 7, 20
    width = sum(WIDTHS) + 2 * margin
    height = rh * (len(rows) + 2) + 2 * margin
    fig = plt.figure(figsize=(width / 100, height / 100), dpi=100, facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.axis("off")
    plt.rcParams["font.family"] = ["Arial", "Helvetica", "DejaVu Sans"]

    def row(cells, top, bold=False, color="black"):
        x = margin
        for text, w, a in zip(cells, WIDTHS, ALIGN):
            tx = x + pad if a == "l" else x + w / 2
            ax.text(tx, top + rh / 2 + 1, text, fontsize=21.5, color=color, fontweight="bold" if bold else "normal",
                    ha="left" if a == "l" else "center", va="center", parse_math=False)
            x += w

    right, bottom = width - margin, margin + rh * (len(rows) + 2)
    ax.add_patch(Rectangle((margin, margin), right - margin, rh, fc=NAVY, ec="none"))
    row(HEAD, margin, True, "white")
    for k, cells in enumerate(rows):
        row(cells, margin + rh * (k + 1))
    total_top = bottom - rh
    row(["Total", "", "", f"${TOTAL:,.2f}", "100.0%", ""], total_top, True)
    for k in range(1, len(rows) + 3):
        ax.plot([margin, right], [margin + rh * k] * 2, color=LINE, lw=1.2, zorder=3)
    x = margin
    for w in [0] + WIDTHS:
        x += w
        ax.plot([x, x], [margin + rh, bottom], color=LINE, lw=1.2, zorder=3)
    ax.plot([margin, right], [total_top] * 2, color=NAVY, lw=3.6, zorder=4)
    fig.savefig(PNG, dpi=200)
    plt.close(fig)
    return rows


if __name__ == "__main__":
    draw()
    print(PNG)
