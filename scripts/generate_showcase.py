

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.pdf_builder import build_pdf  # noqa: E402
from app.schemas import (  # noqa: E402
    ChartData,
    CompanyData,
    Header,
    PricePerformance,
    ReportData,
    Row,
    SeriesPoint,
    Shareholding,
    Table,
)


def demo_data() -> ReportData:
    return ReportData(
        header=Header(
            company_name="Eternal Ltd.",
            sector="Internet & Catalogue Retail",
            report_date="29 July 2025",
            period="Q1FY26 Result Update",
            rating="HOLD",
            target_price="Rs. 337",
            cmp="Rs. 306",
            upside_return="+10%",
            stock_type="Large Cap",
            bloomberg_code="ETERNAL:IN",
            nse_code="ETERNAL",
            bse_code="543320",
            time_frame="12 Months",
            sensex="81,334",
        ),
        company_data=CompanyData(
            market_cap_cr="295,735",
            week52_high_low="314 – 190",
            enterprise_value_cr="294,166",
            outstanding_shares_cr="965.0",
            free_float_pct="71.9",
            dividend_yield_pct="—",
            avg_volume_6m_cr="6.1",
            beta="1.0",
            face_value="1.0",
        ),
        shareholding=Shareholding(
            periods=["Q3FY25", "Q4FY25", "Q1FY26"],
            promoters=["0.0", "0.0", "0.0"],
            fii=["47.3", "44.4", "42.3"],
            mf_institutions=["20.5", "23.6", "26.6"],
            public=["8.0", "8.5", "7.6"],
            others=["24.1", "23.6", "23.5"],
            promoter_pledge=["Nil", "Nil", "Nil"],
        ),
        price_performance=PricePerformance(
            absolute_return=["32.1%", "44.8%", "39.7%"],
            absolute_sensex=["3.0%", "7.9%", "2.5%"],
            relative_return=["29.2%", "36.9%", "37.1%"],
        ),
        thesis_title="Blinkit propels growth; valuation limits upside",
        description=(
            "Eternal Limited, formerly Zomato Limited, operates as an online food "
            "delivery company. It runs a B2C platform under the Zomato brand and "
            "also operates Hyperpure and Blinkit, organises events, provides "
            "payment services, and engages in investment activities."
        ),
        highlights=[
            "Consolidated revenue from operations surged 70.4% YoY in Q1FY26 to Rs. 7,167cr as all segments demonstrated robust growth.",
            "Revenue from the quick commerce business soared 154.8% YoY to Rs. 2,400cr, while Hyperpure supplies and India food ordering and delivery grew 89.4% and 16.4% YoY respectively.",
            "Net order value of B2C businesses rose 55% YoY to Rs. 20,183cr in Q1FY26, with quick commerce NOV exceeding food delivery NOV for the first time.",
            "EBITDA fell 35.0% YoY to Rs. 115cr in Q1FY26, mainly due to higher operating expenses; consequently EBITDA margin declined 260bps to 1.6%.",
            "Reported PAT plunged 90.1% YoY to Rs. 25cr in Q1FY26 because of lower EBITDA.",
            "Blinkit added 243 new stores in Q1FY26, taking the total to 1,544 stores, and aims to hit 2,000 stores by December 2025.",
        ],
        outlook=(
            "Eternal Limited is poised for long-term growth and improved "
            "profitability, driven by its strong market position and growth "
            "prospects in the quick commerce business. The company's focus on "
            "inventory ownership and margin improvement is expected to drive "
            "profitability. Although the industry outlook remains competitive, "
            "the company's strategy and long-term growth objectives, along with "
            "its strong management team, are expected to drive future growth. "
            "However, the stock's significant run-up in price and rich valuations "
            "limit the upside potential from current levels. Therefore, we "
            "downgrade our rating on the stock to HOLD from BUY with a revised "
            "target price of Rs. 337, based on 6x FY27 price/sales."
        ),
        key_highlights=[
            "NOV growth in food delivery edged lower to 13% YoY in Q1FY26 from 14% in the previous quarter. FY26 growth of >15% is anticipated with a potential upward trend towards 20% in FY27.",
            "Food delivery margins declined QoQ despite expanding YoY, due to lower availability of delivery partners on account of festivals and adverse weather — a seasonal Q1 impact.",
            "Long-term Blinkit profitability is not a concern; several cities have already achieved 2.5%+ adjusted EBITDA margin (% of NOV), consistent with the 5-6% long-term guidance.",
            "Blinkit NOV grew 127% YoY driven by a 123% increase in average monthly transacting customers; profitability improved despite new-store roll-outs and seasonal factors.",
            "Quick commerce is transitioning from a marketplace to inventory-ownership model over 2-3 quarters, expected to expand margins by ~1ppt while Hyperpure's non-restaurant B2B shrinks.",
        ],
        annual_estimates=Table(
            title="Y.E March (cr)",
            columns=["Metric", "FY25A", "FY26E", "FY27E"],
            rows=[
                Row(label="Sales", cells=["20,243", "35,020", "54,632"]),
                Row(label="Growth (%)", cells=["67.1", "73.0", "56.0"]),
                Row(label="EBITDA", cells=["637", "1,248", "3,575"]),
                Row(label="EBITDA Margin (%)", cells=["3.1", "3.6", "6.5"]),
                Row(label="PAT Adjusted", cells=["527", "927", "2,643"]),
                Row(label="Growth (%)", cells=["50.1", "75.9", "185.2"]),
                Row(label="Adjusted EPS", cells=["0.6", "1.0", "2.7"]),
                Row(label="P/E", cells=["335.8", "325.2", "114.1"]),
                Row(label="P/B", cells=["6.4", "9.6", "8.9"]),
                Row(label="EV/EBITDA", cells=["302.2", "240.3", "84.0"]),
                Row(label="ROE (%)", cells=["1.7", "3.0", "7.8"]),
                Row(label="D/E", cells=["0.1", "0.1", "0.1"]),
            ],
        ),
        quarterly_financials=Table(
            columns=["Rs.cr", "Q1FY26", "Q1FY25", "YoY %", "Q4FY25", "QoQ %"],
            rows=[
                Row(label="Sales", cells=["7,167", "4,206", "70.4", "5,833", "22.9"]),
                Row(label="EBITDA", cells=["115", "177", "-35.0", "72", "59.7"]),
                Row(label="Margin (%)", cells=["1.6", "4.2", "-260bps", "1.2", "40bps"]),
                Row(label="EBIT", cells=["-199", "28", "-810.7", "-215", "7.4"]),
                Row(label="PBT", cells=["88", "239", "-63.2", "97", "-9.3"]),
                Row(label="Rep. PAT", cells=["25", "253", "-90.1", "39", "-35.9"]),
                Row(label="Adj PAT", cells=["25", "253", "-90.1", "39", "-35.9"]),
                Row(label="Adj. EPS (Rs)", cells=["0.03", "0.3", "-90.1", "0.04", "-35.9"]),
            ],
        ),
        change_in_estimates=Table(
            columns=["Year / Rs cr", "Old FY26E", "Old FY27E", "New FY26E", "New FY27E", "Chg FY26E", "Chg FY27E"],
            rows=[
                Row(label="Revenue", cells=["30,738", "41,743", "35,020", "54,632", "13.9%", "30.9%"]),
                Row(label="EBITDA", cells=["1,686", "3,959", "1,248", "3,575", "-25.9%", "-9.7%"]),
                Row(label="Margins (%)", cells=["5.5", "9.5", "3.6", "6.5", "-190bps", "-300bps"]),
                Row(label="Adj. PAT", cells=["1,460", "3,254", "927", "2,643", "-36.5%", "-18.8%"]),
                Row(label="EPS", cells=["1.6", "3.6", "1.0", "2.7", "-40.4%", "-23.7%"]),
            ],
        ),
        profit_loss=Table(
            columns=["Rs.cr", "FY23A", "FY24A", "FY25A", "FY26E", "FY27E"],
            rows=[
                Row(label="Sales", cells=["7,079", "12,114", "20,243", "35,020", "54,632"]),
                Row(label="EBITDA", cells=["-1,210", "42", "637", "1,248", "3,575"]),
                Row(label="Depreciation", cells=["437", "526", "863", "1,233", "1,372"]),
                Row(label="EBIT", cells=["-1,647", "-484", "-226", "16", "2,203"]),
                Row(label="Interest", cells=["49", "72", "154", "181", "208"]),
                Row(label="Other Income", cells=["681", "847", "1,077", "1,401", "1,530"]),
                Row(label="PBT", cells=["-1,015", "291", "697", "1,236", "3,524"]),
                Row(label="Tax", cells=["44", "60", "-170", "309", "881"]),
                Row(label="Reported PAT", cells=["-971", "351", "527", "927", "2,643"]),
                Row(label="Adj. PAT", cells=["-971", "351", "527", "927", "2,643"]),
                Row(label="Shares (cr)", cells=["855.4", "882.0", "965.0", "965.0", "965.0"]),
                Row(label="Adj EPS (Rs.)", cells=["-1.2", "0.4", "0.6", "1.0", "2.7"]),
            ],
        ),
        balance_sheet=Table(
            columns=["Rs.cr", "FY23A", "FY24A", "FY25A", "FY26E", "FY27E"],
            rows=[
                Row(label="Cash", cells=["1,017", "731", "3,614", "3,203", "3,155"]),
                Row(label="Accts. Receivable", cells=["457", "794", "1,946", "3,309", "4,971"]),
                Row(label="Inventories", cells=["83", "88", "176", "350", "511"]),
                Row(label="Investments", cells=["2,280", "10,365", "10,920", "12,012", "13,814"]),
                Row(label="Net Fixed Assets", cells=["636", "977", "2,883", "3,063", "3,198"]),
                Row(label="Intangible Assets", cells=["5,708", "5,471", "6,649", "6,569", "6,888"]),
                Row(label="Total Assets", cells=["21,599", "23,356", "35,623", "38,346", "42,866"]),
                Row(label="Current Liabilities", cells=["1,406", "2,083", "3,326", "5,022", "6,791"]),
                Row(label="Debt Funds", cells=["392", "588", "1,654", "1,737", "1,824"]),
                Row(label="Shareholder Funds", cells=["19,460", "20,413", "30,317", "31,244", "33,887"]),
                Row(label="BVPS", cells=["23", "23", "31", "32", "35"]),
            ],
        ),
        cashflow=Table(
            columns=["Rs.cr", "FY23A", "FY24A", "FY25A", "FY26E", "FY27E"],
            rows=[
                Row(label="Net inc. + Depn.", cells=["-520", "836", "1,390", "2,160", "4,015"]),
                Row(label="Non-cash adj.", cells=["-7", "-48", "-506", "-1,803", "-2,925"]),
                Row(label="Changes in W.C", cells=["-317", "-142", "-576", "89", "-134"]),
                Row(label="CF - Operation", cells=["-844", "646", "308", "445", "956"]),
                Row(label="Capital exp.", cells=["-101", "-202", "-931", "-1,051", "-1,229"]),
                Row(label="CF - Investment", cells=["457", "-347", "-7,993", "-938", "-1,091"]),
                Row(label="Issue of equity", cells=["4", "23", "8,501", "—", "—"]),
                Row(label="CF - Finance", cells=["-127", "-207", "8,042", "83", "87"]),
                Row(label="Chg. in cash", cells=["-514", "92", "357", "-411", "-48"]),
                Row(label="Closing Cash", cells=["1,017", "731", "3,614", "3,203", "3,155"]),
            ],
        ),
        ratios=Table(
            columns=["Ratio", "FY23A", "FY24A", "FY25A", "FY26E", "FY27E"],
            rows=[
                Row(label="EBITDA margin (%)", cells=["-17.1", "0.3", "3.1", "3.6", "6.5"]),
                Row(label="EBIT margin (%)", cells=["-23.3", "-4.0", "-1.1", "0.0", "4.0"]),
                Row(label="Net profit mgn. (%)", cells=["-13.7", "2.9", "2.6", "2.6", "4.8"]),
                Row(label="ROE (%)", cells=["-5.0", "1.7", "1.7", "3.0", "7.8"]),
                Row(label="ROCE (%)", cells=["-8.3", "-2.3", "-0.7", "0.0", "6.2"]),
                Row(label="Current ratio (x)", cells=["7.5", "2.6", "3.5", "2.6", "2.2"]),
                Row(label="Debt/Equity (x)", cells=["0.0", "0.0", "0.1", "0.1", "0.1"]),
                Row(label="EV/Sales (x)", cells=["6.1", "13.3", "9.5", "8.6", "5.5"]),
                Row(label="EV/EBITDA (x)", cells=["n.m.", "3,825.7", "302.2", "240.3", "84.0"]),
                Row(label="P/E (x)", cells=["n.m.", "4,448.0", "335.8", "325.2", "114.1"]),
                Row(label="P/BV (x)", cells=["2.2", "7.9", "6.4", "9.6", "8.9"]),
            ],
        ),
        charts=[
            ChartData(
                title="Revenue",
                series_label="Revenue (Rs.cr)",
                growth_label="Growth (QoQ)",
                points=[
                    SeriesPoint(label="Q2FY24", value=2848, growth_pct=17.9),
                    SeriesPoint(label="Q3FY24", value=3288, growth_pct=15.4),
                    SeriesPoint(label="Q4FY24", value=3562, growth_pct=8.3),
                    SeriesPoint(label="Q1FY25", value=4206, growth_pct=18.1),
                    SeriesPoint(label="Q2FY25", value=4799, growth_pct=14.1),
                    SeriesPoint(label="Q3FY25", value=5405, growth_pct=12.6),
                    SeriesPoint(label="Q4FY25", value=5833, growth_pct=7.9),
                    SeriesPoint(label="Q1FY26", value=7167, growth_pct=22.9),
                ],
            ),
            ChartData(
                title="Gross Order Value",
                series_label="GOV (Rs. Bn)",
                growth_label="Growth (QoQ)",
                points=[
                    SeriesPoint(label="Q2FY24", value=110, growth_pct=13.4),
                    SeriesPoint(label="Q3FY24", value=126, growth_pct=12.8),
                    SeriesPoint(label="Q4FY24", value=133, growth_pct=5.0),
                    SeriesPoint(label="Q1FY25", value=152, growth_pct=14.2),
                    SeriesPoint(label="Q2FY25", value=173, growth_pct=14.3),
                    SeriesPoint(label="Q3FY25", value=198, growth_pct=14.4),
                    SeriesPoint(label="Q4FY25", value=210, growth_pct=5.8),
                    SeriesPoint(label="Q1FY26", value=245, growth_pct=16.7),
                ],
            ),
            ChartData(
                title="EBITDA",
                series_label="EBITDA (Rs.cr)",
                growth_label="Margin",
                points=[
                    SeriesPoint(label="Q2FY24", value=-48, growth_pct=-1.7),
                    SeriesPoint(label="Q3FY24", value=45, growth_pct=1.6),
                    SeriesPoint(label="Q4FY24", value=86, growth_pct=2.4),
                    SeriesPoint(label="Q1FY25", value=177, growth_pct=4.2),
                    SeriesPoint(label="Q2FY25", value=226, growth_pct=4.7),
                    SeriesPoint(label="Q3FY25", value=160, growth_pct=3.0),
                    SeriesPoint(label="Q4FY25", value=72, growth_pct=1.2),
                    SeriesPoint(label="Q1FY26", value=115, growth_pct=1.6),
                ],
            ),
            ChartData(
                title="PAT",
                series_label="PAT (Rs.cr)",
                growth_label="Margin",
                points=[
                    SeriesPoint(label="Q2FY24", value=35, growth_pct=1.3),
                    SeriesPoint(label="Q3FY24", value=138, growth_pct=4.2),
                    SeriesPoint(label="Q4FY24", value=175, growth_pct=4.9),
                    SeriesPoint(label="Q1FY25", value=253, growth_pct=6.0),
                    SeriesPoint(label="Q2FY25", value=176, growth_pct=3.7),
                    SeriesPoint(label="Q3FY25", value=59, growth_pct=1.1),
                    SeriesPoint(label="Q4FY25", value=39, growth_pct=0.7),
                    SeriesPoint(label="Q1FY26", value=25, growth_pct=0.3),
                ],
            ),
        ],
        analyst_name="Gopika Gopan (source: Geojit sample)",
    )


def main() -> None:
    out = ROOT / "examples" / "Eternal_Ltd_showcase.pdf"
    build_pdf(demo_data(), out)
    print(f"[ok] wrote {out.relative_to(ROOT)} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
