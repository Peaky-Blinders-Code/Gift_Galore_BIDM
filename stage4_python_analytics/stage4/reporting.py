"""Stage 4 descriptive tables, statistical analysis, SVG figures, and handoff docs."""
from __future__ import annotations

import csv
import html
import json
import math
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median

from .analysis import write_csv, query_csv
from .stats import friedman, holm_adjust, mann_whitney, paired_wilcoxon


def _read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _f(v):
    return float(v) if v not in (None, "") else 0.0


def make_descriptive_tables(conn, out: Path) -> dict:
    tables=out/"tables"
    # Generate a true daily calendar spine, not only dates represented in Dim_Date.
    daily_sql="""SELECT substr(f.InvoiceTimestamp,1,10) AS Date,
      COUNT(*) AS FactLines,
      SUM(CASE WHEN f.Is_Merchandise=1 AND f.TransactionType='Valid Sale' THEN 1 ELSE 0 END) AS ValidMerchandiseLines,
      SUM(CASE WHEN f.Is_Merchandise=1 AND f.TransactionType='Cancellation' THEN 1 ELSE 0 END) AS MerchandiseCancellationLines,
      COUNT(DISTINCT CASE WHEN f.Is_Merchandise=1 AND f.TransactionType='Valid Sale' THEN f.InvoiceNo END) AS ValidMerchandiseInvoices,
      COUNT(DISTINCT CASE WHEN f.Is_Merchandise=1 AND f.TransactionType='Cancellation' THEN f.InvoiceNo END) AS MerchandiseCancellationInvoices,
      SUM(CASE WHEN f.Is_Merchandise=1 AND f.TransactionType='Valid Sale' THEN f.LineTotal ELSE 0 END) AS GrossMerchSalesGBP,
      -SUM(CASE WHEN f.Is_Merchandise=1 AND f.TransactionType='Cancellation' THEN f.LineTotal ELSE 0 END) AS CancellationAbsMerchGBP,
      SUM(CASE WHEN f.Is_Merchandise=1 AND f.TransactionType IN ('Valid Sale','Cancellation') THEN f.LineTotal ELSE 0 END) AS NetMerchRevenueGBP,
      SUM(CASE WHEN f.TransactionType='Valid Sale' THEN f.LineTotal ELSE 0 END) AS GrossAllLinesGBP,
      -SUM(CASE WHEN f.TransactionType='Cancellation' THEN f.LineTotal ELSE 0 END) AS CancellationAbsAllLinesGBP
      FROM Fact_Sales f WHERE f.Is_In_Window=1 GROUP BY substr(f.InvoiceTimestamp,1,10)"""
    byday={r["Date"]:r for r in __import__("stage4.analysis",fromlist=["rows_as_dicts"]).rows_as_dicts(conn.execute(daily_sql))}
    daily=[]; d=date(2010,12,1)
    while d<=date(2011,11,30):
        row=byday.get(d.isoformat(),{"Date":d.isoformat(),"FactLines":0,"ValidMerchandiseLines":0,"MerchandiseCancellationLines":0,"ValidMerchandiseInvoices":0,"MerchandiseCancellationInvoices":0,"GrossMerchSalesGBP":0,"CancellationAbsMerchGBP":0,"NetMerchRevenueGBP":0,"GrossAllLinesGBP":0,"CancellationAbsAllLinesGBP":0})
        row={k:(round(float(v),2) if k.endswith("GBP") else int(v) if k!="Date" else v) for k,v in row.items()}
        row["DayOfWeek"]=d.strftime("%A"); row["Season"]=("Winter" if d.month in (12,1,2) else "Spring" if d.month in (3,4,5) else "Summer" if d.month in (6,7,8) else "Autumn")
        daily.append(row); d+=timedelta(days=1)
    day_headers=list(daily[0])
    write_csv(tables/"daily_trend_calendar_spine.csv",day_headers,daily)
    # Monday-start weeks; first/last rows are partial within the fixed KPI window.
    weeks=defaultdict(list)
    for r in daily:
        d=date.fromisoformat(r["Date"]); monday=d-timedelta(days=d.weekday()); weeks[monday.isoformat()].append(r)
    weekly=[]
    for monday,items in sorted(weeks.items()):
        w={"WeekStartMonday":monday,"WindowDays":len(items)}
        for k in ["FactLines","ValidMerchandiseLines","MerchandiseCancellationLines","ValidMerchandiseInvoices","MerchandiseCancellationInvoices","GrossMerchSalesGBP","CancellationAbsMerchGBP","NetMerchRevenueGBP","GrossAllLinesGBP","CancellationAbsAllLinesGBP"]:
            w[k]=round(sum(float(x[k]) for x in items),2) if k.endswith("GBP") else sum(int(x[k]) for x in items)
        weekly.append(w)
    write_csv(tables/"weekly_trend_monday.csv",list(weekly[0]),weekly)
    # Monthly complete period, derived from the calendar rows.
    months=defaultdict(list)
    for r in daily: months[r["Date"][:7]].append(r)
    monthly=[]
    for month,items in sorted(months.items()):
        row={"YearMonth":month}
        for k in ["FactLines","ValidMerchandiseLines","MerchandiseCancellationLines","ValidMerchandiseInvoices","MerchandiseCancellationInvoices","GrossMerchSalesGBP","CancellationAbsMerchGBP","NetMerchRevenueGBP"]:
            row[k]=round(sum(float(x[k]) for x in items),2) if k.endswith("GBP") else sum(int(x[k]) for x in items)
        row["MerchandiseLeakagePct"]=round(row["CancellationAbsMerchGBP"]/row["GrossMerchSalesGBP"]*100,2) if row["GrossMerchSalesGBP"] else 0
        monthly.append(row)
    write_csv(tables/"monthly_trends.csv",list(monthly[0]),monthly)
    seasons=defaultdict(list)
    for r in daily: seasons[r["Season"]].append(r)
    season_rows=[]
    for season in ("Winter","Spring","Summer","Autumn"):
        items=seasons[season]; season_rows.append({"Season":season,"CalendarDays":len(items),"ValidMerchandiseInvoices":sum(x["ValidMerchandiseInvoices"] for x in items),"GrossMerchSalesGBP":round(sum(x["GrossMerchSalesGBP"] for x in items),2),"CancellationAbsMerchGBP":round(sum(x["CancellationAbsMerchGBP"] for x in items),2),"NetMerchRevenueGBP":round(sum(x["NetMerchRevenueGBP"] for x in items),2)})
    write_csv(tables/"season_summary.csv",list(season_rows[0]),season_rows)

    query_csv(conn,"""SELECT p.ProductCategory,COUNT(DISTINCT CASE WHEN f.TransactionType='Valid Sale' THEN f.InvoiceNo END) ValidInvoices,
      SUM(CASE WHEN f.TransactionType='Valid Sale' THEN f.LineTotal ELSE 0 END) GrossSalesGBP,
      -SUM(CASE WHEN f.TransactionType='Cancellation' THEN f.LineTotal ELSE 0 END) CancellationAbsGBP,
      SUM(CASE WHEN f.TransactionType IN ('Valid Sale','Cancellation') THEN f.LineTotal ELSE 0 END) NetRevenueGBP,
      SUM(CASE WHEN f.TransactionType='Valid Sale' THEN f.Quantity ELSE 0 END) ValidSalesUnits
      FROM Fact_Sales f JOIN Dim_Product p USING(ProductKey) WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1
      GROUP BY p.ProductCategory ORDER BY NetRevenueGBP DESC""",tables/"category_performance.csv")
    query_csv(conn,"""SELECT p.StockCode,p.Description,p.ProductCategory,COUNT(DISTINCT CASE WHEN f.TransactionType='Valid Sale' THEN f.InvoiceNo END) ValidInvoices,
      SUM(CASE WHEN f.TransactionType='Valid Sale' THEN f.LineTotal ELSE 0 END) GrossSalesGBP,
      -SUM(CASE WHEN f.TransactionType='Cancellation' THEN f.LineTotal ELSE 0 END) CancellationAbsGBP,
      SUM(CASE WHEN f.TransactionType IN ('Valid Sale','Cancellation') THEN f.LineTotal ELSE 0 END) NetRevenueGBP,
      SUM(CASE WHEN f.TransactionType='Valid Sale' THEN f.Quantity ELSE 0 END) ValidSalesUnits
      FROM Fact_Sales f JOIN Dim_Product p USING(ProductKey) WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1
      GROUP BY p.StockCode,p.Description,p.ProductCategory ORDER BY NetRevenueGBP DESC LIMIT 100""",tables/"top_100_products.csv")
    query_csv(conn,"""SELECT g.Country,g.Region,g.Continent,g.MarketScope,
      COUNT(DISTINCT CASE WHEN f.TransactionType='Valid Sale' THEN f.InvoiceNo END) ValidMerchandiseInvoices,
      SUM(CASE WHEN f.TransactionType='Valid Sale' THEN f.LineTotal ELSE 0 END) GrossSalesGBP,
      -SUM(CASE WHEN f.TransactionType='Cancellation' THEN f.LineTotal ELSE 0 END) CancellationAbsGBP,
      SUM(CASE WHEN f.TransactionType IN ('Valid Sale','Cancellation') THEN f.LineTotal ELSE 0 END) NetRevenueGBP,
      SUM(CASE WHEN f.CustomerKey=-1 THEN f.LineTotal ELSE 0 END) UnidentifiedNetRevenueGBP
      FROM Fact_Sales f JOIN Dim_Geography g USING(CountryKey) WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1
      AND f.TransactionType IN ('Valid Sale','Cancellation') GROUP BY g.Country,g.Region,g.Continent,g.MarketScope ORDER BY NetRevenueGBP DESC""",tables/"geography_country.csv")
    query_csv(conn,"""SELECT g.Region,g.Continent,g.MarketScope,COUNT(DISTINCT f.InvoiceNo) TransactionInvoices,
      SUM(f.LineTotal) NetRevenueGBP,COUNT(DISTINCT f.CustomerKey) CustomerKeysIncludingSentinel
      FROM Fact_Sales f JOIN Dim_Geography g USING(CountryKey) WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1
      AND f.TransactionType IN ('Valid Sale','Cancellation') GROUP BY g.Region,g.Continent,g.MarketScope ORDER BY NetRevenueGBP DESC""",tables/"geography_region.csv")
    query_csv(conn,"""SELECT c.IdentificationStatus,COUNT(DISTINCT CASE WHEN f.TransactionType='Valid Sale' THEN f.InvoiceNo END) ValidSalesInvoices,
      COUNT(DISTINCT CASE WHEN f.TransactionType='Cancellation' THEN f.InvoiceNo END) CancellationInvoices,
      SUM(CASE WHEN f.TransactionType IN ('Valid Sale','Cancellation') THEN f.LineTotal ELSE 0 END) NetMerchRevenueGBP,
      AVG(CASE WHEN f.TransactionType='Valid Sale' THEN f.LineTotal END) MeanValidFactLineGBP
      FROM Fact_Sales f JOIN Dim_Customer c USING(CustomerKey) WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1
      AND f.TransactionType IN ('Valid Sale','Cancellation') GROUP BY c.IdentificationStatus""",tables/"registered_vs_unidentified.csv")
    query_csv(conn,"""WITH valid_invoice AS (
        SELECT CustomerKey,InvoiceNo,COUNT(DISTINCT ProductKey) BasketSKUs,SUM(Quantity) Units,SUM(LineTotal) GrossGBP
        FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1 AND TransactionType='Valid Sale'
        GROUP BY CustomerKey,InvoiceNo),
      valid_summary AS (
        SELECT c.IdentificationStatus,COUNT(*) ValidInvoices,AVG(v.BasketSKUs) MeanBasketSKUs,
          AVG(v.Units) MeanValidUnitsPerInvoice,AVG(v.GrossGBP) MeanGrossSalesGBPPerInvoice
        FROM valid_invoice v JOIN Dim_Customer c USING(CustomerKey) GROUP BY c.IdentificationStatus),
      cancel_summary AS (
        SELECT c.IdentificationStatus,COUNT(DISTINCT f.InvoiceNo) CancellationInvoices
        FROM Fact_Sales f JOIN Dim_Customer c USING(CustomerKey)
        WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType='Cancellation'
        GROUP BY c.IdentificationStatus)
      SELECT v.IdentificationStatus,v.ValidInvoices,v.MeanBasketSKUs,v.MeanValidUnitsPerInvoice,
        v.MeanGrossSalesGBPPerInvoice,COALESCE(c.CancellationInvoices,0) CancellationInvoices,
        COALESCE(c.CancellationInvoices,0)*100.0/v.ValidInvoices CancellationToValidInvoiceRatioPct
      FROM valid_summary v LEFT JOIN cancel_summary c USING(IdentificationStatus)""",tables/"registered_vs_unidentified_invoice_behavior.csv")
    query_csv(conn,"""SELECT BasketSKUs,COUNT(*) InvoiceCount,ROUND(COUNT(*)*100.0/(SELECT COUNT(DISTINCT InvoiceNo) FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1 AND TransactionType='Valid Sale'),4) InvoiceSharePct
      FROM (SELECT InvoiceNo,COUNT(DISTINCT ProductKey) BasketSKUs FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1 AND TransactionType='Valid Sale' GROUP BY InvoiceNo)
      GROUP BY BasketSKUs ORDER BY BasketSKUs""",tables/"basket_size_distribution.csv")
    query_csv(conn,"""SELECT p.ProductCategory,d.Season,COUNT(DISTINCT f.InvoiceNo) ValidInvoices,
      SUM(f.LineTotal) GrossSalesGBP FROM Fact_Sales f JOIN Dim_Product p USING(ProductKey) JOIN Dim_Date d USING(DateKey)
      WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType='Valid Sale'
      GROUP BY p.ProductCategory,d.Season ORDER BY p.ProductCategory,d.Season""",tables/"category_by_season.csv")
    query_csv(conn,"""SELECT CASE WHEN f.CustomerKey=-1 THEN 'Unidentified' ELSE 'Registered' END IdentificationStatus,
      COUNT(DISTINCT f.InvoiceNo) ValidInvoices,COUNT(DISTINCT f.ProductKey) DistinctProducts,
      SUM(f.Quantity) Units,SUM(f.LineTotal) GrossSalesGBP FROM Fact_Sales f WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType='Valid Sale'
      GROUP BY IdentificationStatus""",tables/"basket_coverage_summary.csv")
    return {"daily_rows":len(daily),"weekly_rows":len(weekly),"monthly_rows":len(monthly),"season_rows":len(season_rows),"zero_transaction_days":sum(r["FactLines"]==0 for r in daily),"first_week_days":weekly[0]["WindowDays"],"last_week_days":weekly[-1]["WindowDays"]}


def statistical_tables(conn, out: Path) -> list[dict]:
    results=[]
    # Friedman within-customer seasonal count comparison, zero-filled by construction.
    seasons=["Winter","Spring","Summer","Autumn"]
    mapping=defaultdict(lambda:{s:0 for s in seasons})
    for customer,season,n in conn.execute("""SELECT f.CustomerKey,d.Season,COUNT(DISTINCT f.InvoiceNo) FROM Fact_Sales f JOIN Dim_Date d USING(DateKey)
        WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType='Valid Sale' AND f.CustomerKey<>-1 GROUP BY f.CustomerKey,d.Season"""):
        mapping[int(customer)][season]=int(n)
    matrix=[[mapping[c][s] for s in seasons] for c in sorted(mapping)]
    fr=friedman(matrix)
    results.append({"Family":"Seasonal within-customer","Question":"Do registered customers show different valid-purchase invoice counts across the four defined seasons?","Test":"Friedman repeated-measures chi-square; tie corrected","Population_N":len(matrix),"Statistic":fr["statistic"],"df":fr["df"],"p_value":fr["p"],"Adjusted_p_value":fr["p"],"Effect_size":"Kendall W","Effect_value":fr["kendalls_w"],"CI_low":"","CI_high":"","Median_Group_1":"","Median_Group_2":"","Assumptions":"Complete four-season repeated observations; zero-filled no-purchase seasons; one observed year only"})
    # Pairwise paired Wilcoxon follow-ups with family-wise Holm adjustment.
    pairs=[]
    for i in range(len(seasons)):
        for j in range(i+1,len(seasons)):
            a=[row[i] for row in matrix]; b=[row[j] for row in matrix]
            stat=paired_wilcoxon(a,b,seed=411+i*10+j)
            pairs.append((seasons[i],seasons[j],stat))
    adj=holm_adjust([p[2]["p"] for p in pairs])
    for (s1,s2,st),ap in zip(pairs,adj):
        results.append({"Family":"Seasonal pairwise","Question":f"Within customer, do valid-purchase counts differ between {s1} and {s2}?","Test":"Paired Wilcoxon signed-rank; normal approximation","Population_N":len(matrix),"Statistic":"","df":"","p_value":st["p"],"Adjusted_p_value":ap,"Effect_size":"Matched-pairs rank-biserial","Effect_value":st["rank_biserial"],"CI_low":st["median_diff_ci_low"],"CI_high":st["median_diff_ci_high"],"Median_Group_1":median(a),"Median_Group_2":median(b),"Assumptions":"Paired customer counts; zero differences omitted for rank test; median-difference bootstrap CI; one observed year"})
    # Non-return eligible cohort feature differences, all predictors are Dec-Aug only.
    handoff=out/"stage5_handoff/nonreturn_model.csv"
    data=_read_csv(handoff)
    features=[("RecencyDaysAtCutoff","Recency (days)"),("FrequencyInvoices_DecAug","Valid invoices"),("MonetaryNetGBP_DecAug","Net spend GBP"),("ActiveMonths_DecAug","Active months"),("MeanBasketSKUs_DecAug","Mean basket SKUs")]
    cohort_results=[]
    for idx,(field,label) in enumerate(features):
        no=[_f(r[field]) for r in data if r["target_nonreturn"]=="1"]
        yes=[_f(r[field]) for r in data if r["target_nonreturn"]=="0"]
        st=mann_whitney(no,yes)
        cohort_results.append((field,label,st,no,yes))
    adjusted=holm_adjust([x[2]["p"] for x in cohort_results])
    for (field,label,st,no,yes),ap in zip(cohort_results,adjusted):
        results.append({"Family":"Non-return exploratory","Question":f"Does pre-cutoff {label} differ between non-returners and returners?","Test":"Mann-Whitney U; tie-corrected normal approximation","Population_N":len(no)+len(yes),"Statistic":st["U"],"df":"","p_value":st["p"],"Adjusted_p_value":ap,"Effect_size":"Cliff's delta (non-return minus return)","Effect_value":st["cliffs_delta"],"CI_low":st["delta_ci_low"],"CI_high":st["delta_ci_high"],"Median_Group_1":st["median_x"],"Median_Group_2":st["median_y"],"Assumptions":"Independent customer rows; feature window Dec-Aug only; bootstrap percentile CI for delta; exploratory, single cohort"})
    # Trade proxy associations are full-window descriptive only, using outcomes not used to form score.
    rfm=_read_csv(out/"stage5_handoff/customer_rfm.csv")
    trade_results=[]
    for field,label in [("CancellationInvoiceRatePct","Cancellation invoice rate"),("InternationalInvoiceSharePct","International invoice share")]:
        x=[_f(r[field]) for r in rfm if int(r["TradeStyleProxy"])==1]
        y=[_f(r[field]) for r in rfm if int(r["TradeStyleProxy"])==0]
        st=mann_whitney(x,y); trade_results.append((field,label,st))
    adjusted=holm_adjust([x[2]["p"] for x in trade_results])
    for (field,label,st),ap in zip(trade_results,adjusted):
        results.append({"Family":"Trade proxy association","Question":f"Does full-window {label} differ by high behavioral-proxy flag?","Test":"Mann-Whitney U; tie-corrected normal approximation","Population_N":len(rfm),"Statistic":st["U"],"df":"","p_value":st["p"],"Adjusted_p_value":ap,"Effect_size":"Cliff's delta (proxy high minus other)","Effect_value":st["cliffs_delta"],"CI_low":st["delta_ci_low"],"CI_high":st["delta_ci_high"],"Median_Group_1":st["median_x"],"Median_Group_2":st["median_y"],"Assumptions":"Independent eligible customer rows; high group defined by full-window descriptive proxy; outcomes excluded from proxy inputs; association only"})
    headers=list(results[0])
    write_csv(out/"tables/statistical_tests.csv",headers,results)
    return results


def _svg_bar(path: Path, title: str, labels: list[str], values: list[float], fmt="{:.1f}", x_label=""):
    w,h=1100,620; left,right,top,bottom=100,40,80,120
    maxv=max([abs(v) for v in values]+[1.0]); plotw=w-left-right; ploth=h-top-bottom
    barh=min(34,ploth/max(1,len(values))*0.65); gap=ploth/max(1,len(values))
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">','<rect width="100%" height="100%" fill="#ffffff"/>',f'<text x="{w/2}" y="42" text-anchor="middle" font-family="Arial" font-size="24" font-weight="bold">{html.escape(title)}</text>']
    for i,(label,v) in enumerate(zip(labels,values)):
        y=top+i*gap+(gap-barh)/2; bw=plotw*max(0,v)/maxv
        parts.append(f'<text x="{left-12}" y="{y+barh*.72}" text-anchor="end" font-family="Arial" font-size="14">{html.escape(str(label))}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bw:.2f}" height="{barh:.2f}" fill="#2878a5"/>')
        parts.append(f'<text x="{left+bw+8}" y="{y+barh*.72}" font-family="Arial" font-size="13">{html.escape(fmt.format(v))}</text>')
    parts.append(f'<text x="{left+plotw/2}" y="{h-35}" text-anchor="middle" font-family="Arial" font-size="14">{html.escape(x_label)}</text>')
    parts.append('</svg>'); path.parent.mkdir(parents=True,exist_ok=True); path.write_text('\n'.join(parts),encoding='utf-8')


def _svg_line(path:Path,title:str,labels:list[str],values:list[float],fmt="£{:,.0f}"):
    w,h=1100,620; l,r,t,b=80,35,85,125; pw=w-l-r; ph=h-t-b; lo=min(0,min(values)); hi=max(values) if values else 1; span=hi-lo or 1
    pts=[]
    for i,v in enumerate(values): pts.append((l+(pw*i/max(1,len(values)-1)),t+ph-(v-lo)/span*ph))
    pointstr=' '.join(f'{x:.1f},{y:.1f}' for x,y in pts)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">','<rect width="100%" height="100%" fill="white"/>',f'<text x="{w/2}" y="42" text-anchor="middle" font-family="Arial" font-size="24" font-weight="bold">{html.escape(title)}</text>',f'<polyline fill="none" stroke="#2878a5" stroke-width="4" points="{pointstr}"/>']
    for i,(x,y) in enumerate(pts): parts.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#2878a5"/><text x="{x}" y="{h-70}" transform="rotate(-40 {x} {h-70})" font-family="Arial" font-size="12">{html.escape(labels[i])}</text>')
    for i in range(5):
        v=lo+(hi-lo)*i/4; y=t+ph-ph*i/4
        parts.append(f'<line x1="{l}" x2="{w-r}" y1="{y}" y2="{y}" stroke="#e2e8f0"/><text x="{l-8}" y="{y+4}" text-anchor="end" font-family="Arial" font-size="12">{html.escape(fmt.format(v))}</text>')
    parts.append('</svg>'); path.parent.mkdir(parents=True,exist_ok=True); path.write_text('\n'.join(parts),encoding='utf-8')


def make_charts(out:Path) -> list[str]:
    tables=out/"tables"; charts=out/"figures"
    obsolete=charts/"basket_size_frequency_1_to_60.svg"
    if obsolete.exists(): obsolete.unlink()
    monthly=_read_csv(tables/"monthly_trends.csv")
    _svg_line(charts/"monthly_net_merchandise_revenue.svg","Monthly net merchandise revenue",[r["YearMonth"] for r in monthly],[_f(r["NetMerchRevenueGBP"]) for r in monthly])
    _svg_line(charts/"monthly_merchandise_cancellations.svg","Monthly absolute merchandise cancellation value",[r["YearMonth"] for r in monthly],[_f(r["CancellationAbsMerchGBP"]) for r in monthly])
    cats=_read_csv(tables/"category_performance.csv")[:10]
    _svg_bar(charts/"top_categories_net_revenue.svg","Top merchandise categories by net revenue",[r["ProductCategory"] for r in cats],[_f(r["NetRevenueGBP"]) for r in cats],"£{:,.0f}","GBP")
    geos=_read_csv(tables/"geography_country.csv")[:10]
    _svg_bar(charts/"top_countries_net_revenue.svg","Top countries by net merchandise revenue",[r["Country"] for r in geos],[_f(r["NetRevenueGBP"]) for r in geos],"£{:,.0f}","GBP")
    basket=_read_csv(tables/"basket_size_distribution.csv")
    bins=[("1–5",1,5),("6–10",6,10),("11–20",11,20),("21–50",21,50),("51–100",51,100),(">100",101,10**9)]
    bin_counts=[sum(int(r["InvoiceCount"]) for r in basket if lo<=int(r["BasketSKUs"])<=hi) for _,lo,hi in bins]
    _svg_bar(charts/"basket_size_buckets.svg","Valid merchandise invoice basket-size distribution",[b[0] for b in bins],bin_counts,"{:.0f}","Distinct canonical merchandise SKUs per invoice")
    cohort=Counter(r["target_nonreturn"] for r in _read_csv(out/"stage5_handoff/nonreturn_model.csv"))
    _svg_bar(charts/"nonreturn_cohort_counts.svg","Dec–Aug cohort labels: Sep–Nov purchase outcome",["No valid purchase (target=1)","At least one valid purchase (target=0)"],[cohort["1"],cohort["0"]],"{:.0f}","Eligible registered customers")
    return sorted(p.name for p in charts.glob("*.svg"))


def make_data_dictionary(out:Path) -> None:
    definitions={
      "customer_rfm.csv":{
        "CustomerKey":"Registered warehouse surrogate key; join only, not predictor.","ReferenceDate":"Constant 2011-12-01.","LastValidPurchaseDate":"Most recent in-window merchandise Valid Sale invoice date.","RecencyDays":"Days from latest valid merchandise purchase to 2011-12-01.","FrequencyInvoices":"Distinct valid merchandise invoices in 2010-12-01..2011-11-30.","MonetaryNetGBP":"Signed merchandise Valid Sale + Cancellation LineTotal in GBP, original amount preserved; for the K6 population of 4,293 registered customers each with at least one valid in-window merchandise purchase invoice (1 Dec 2010–30 Nov 2011).","GrossSalesGBP":"Gross merchandise Valid Sale LineTotal, GBP.","CancellationAbsGBP":"Absolute value of merchandise Cancellation LineTotal, GBP.","CancellationInvoices":"Distinct in-window merchandise Cancellation invoices for the customer.","CancellationInvoiceRatePct":"Distinct merchandise cancellation invoices divided by valid purchase invoices, percent.","CustomerAOV_GBP":"Gross merchandise sales divided by distinct valid merchandise purchase invoices, GBP/invoice.","MeanBasketSKUs":"Mean distinct canonical StockCodes per valid purchase invoice.","MedianBasketSKUs":"Median distinct canonical StockCodes per valid purchase invoice.","CategoryBreadth":"Distinct merchandise categories purchased on valid sale invoices.","ActiveMonths":"Distinct YearMonth with a valid purchase.","ValidSalesUnits":"Sum of positive valid-sale quantity.","DomesticInvoiceSharePct":"Valid invoice share with Domestic (UK) market scope.","InternationalInvoiceSharePct":"Valid invoice share with International market scope.","UnspecifiedInvoiceSharePct":"Valid invoice share with Unspecified market scope.","TradeMedianInvoiceUnits":"Median valid units per invoice; raw proxy component.","TradeMedianBasketSKUs":"Median distinct SKUs per invoice; raw proxy component.","TradeIntensityScore":"Descriptive full-window mean percentile score using the 4,293 eligible RFM customers only; never a prediction feature.","TradeStyleProxy":"Descriptive full-window flag (score >=0.90); never a prediction feature and not known B2B/B2C.","TradeProxyRuleVersion":"Descriptive proxy rule and scope identifier."},
      "nonreturn_model.csv":{
        "CustomerKey":"Registered warehouse surrogate key; join only, not predictor.","FeatureStart/FeatureEnd":"Inclusive predictor window 2010-12-01 to 2011-08-31.","LabelStart/LabelEnd":"Inclusive target window 2011-09-01 to 2011-11-30; metadata only.","FeatureCutoffDate":"2011-08-31; recency reference date.","RecencyDaysAtCutoff":"Days since latest valid merchandise purchase on/before 2011-08-31.","FrequencyInvoices_DecAug":"Distinct valid merchandise purchase invoices in feature window.","GrossSalesGBP_DecAug":"Gross merchandise Valid Sale revenue in feature window, GBP.","MonetaryNetGBP_DecAug":"Signed merchandise Valid Sale + Cancellation revenue in feature window, GBP.","CancellationAbsGBP_DecAug":"Absolute merchandise cancellation line revenue in feature window, GBP.","CancellationInvoiceRatePct_DecAug":"Distinct cancellation invoices divided by valid purchase invoices in feature window, percent.","MeanBasketSKUs_DecAug":"Mean distinct StockCodes per valid feature-window purchase invoice.","MedianBasketSKUs_DecAug":"Median distinct StockCodes per valid feature-window purchase invoice.","CategoryBreadth_DecAug":"Distinct categories in valid feature-window purchases.","ActiveMonths_DecAug":"Distinct YearMonth with valid purchase in feature window.","ValidSalesUnits_DecAug":"Sum of valid purchase quantities in feature window.","DomesticInvoiceSharePct_DecAug":"Feature-window valid invoice share, Domestic (UK), percent.","InternationalInvoiceSharePct_DecAug":"Feature-window valid invoice share, International, percent.","UnspecifiedInvoiceSharePct_DecAug":"Feature-window valid invoice share, Unspecified, percent.","MedianValidInvoiceUnits_DecAug":"Raw median valid units per invoice for Dec-Aug; percentile rank is not precomputed.","MedianBasketSKUs_Raw_DecAug":"Raw median distinct SKUs per invoice for Dec-Aug; percentile rank is not precomputed.","target_nonreturn":"1=no valid merchandise purchase in Sep–Nov; 0=at least one; cancellations do not count as returns."},
      "basket_invoice_sku.csv":{
        "InvoiceNo":"Invoice key; basket grouping only.","InvoiceTimestamp":"Minimum source timestamp for invoice.","YearMonth":"Invoice month, YYYY-MM.","Season":"Stage 1 D7 season.","CustomerKey":"Customer join key; -1 Unidentified is allowed for basket analysis.","IdentificationStatus":"Registered or Unidentified.","Country/Region/Continent/MarketScope":"Transaction geography attributes.","ProductKey/StockCode":"Canonical product dimension identity.","Description":"Modal dimension description; label only, not source-line description.","ProductCategory":"Existing warehouse merchandise category.","PairQuantity":"Sum of positive valid sale quantity for invoice-SKU pair.","PairGrossRevenueGBP":"Sum of pair LineTotal, GBP.","WeightedUnitPriceGBP":"PairGrossRevenueGBP divided by PairQuantity.","PairFactLineCount":"Number of fact lines aggregated into pair.","IsBulkPair":"Existing warehouse sensitivity flag."}}
    rows=[]
    for dataset,fields in definitions.items():
        for field,definition in fields.items():
            # Split grouped dictionary labels so every physical CSV column has a row.
            for physical_field in field.split("/"):
                rows.append({"Dataset":dataset,"Field_or_Group":physical_field,"Definition_Unit_and_Constraints":definition})
    write_csv(out/"stage5_handoff/data_dictionary.csv",["Dataset","Field_or_Group","Definition_Unit_and_Constraints"],rows)
