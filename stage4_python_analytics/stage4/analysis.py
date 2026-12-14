"""Read-only Stage 4 pipeline for the verified Gift-Galore star schema."""
from __future__ import annotations

import csv
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import math
import sqlite3
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean, median

from .stats import friedman, holm_adjust, mann_whitney, paired_wilcoxon

START = date(2010, 12, 1)
END = date(2011, 11, 30)
FEATURE_END = date(2011, 8, 31)
LABEL_START = date(2011, 9, 1)
LABEL_END = date(2011, 11, 30)
EXPECTED = {"Fact_Sales": 536641, "Dim_Date": 305, "Dim_Customer": 4373, "Dim_Product": 3958, "Dim_Geography": 38}
TX_TYPES = {"Valid Sale", "Cancellation", "Adjustment"}
EXPECTED_COLUMNS = {
    "Fact_Sales": ["SalesKey","DateKey","CustomerKey","ProductKey","CountryKey","InvoiceNo","InvoiceTimestamp","HourOfDay","Quantity","UnitPrice","LineTotal","TransactionType","Is_Merchandise","Is_In_Window","Is_Bulk_Pair"],
    "Dim_Date": ["DateKey","FullDate","Year","Quarter","MonthNumber","MonthName","YearMonth","DayOfMonth","DayName","IsWeekend","Season","CohortPeriod"],
    "Dim_Customer": ["CustomerKey","CustomerID","IdentificationStatus"],
    "Dim_Product": ["ProductKey","StockCode","Description","ProductCategory","Is_Merchandise"],
    "Dim_Geography": ["CountryKey","Country","Region","Continent","MarketScope"],
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def connect_readonly(path: Path) -> sqlite3.Connection:
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def write_csv(path: Path, headers: list[str], rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def rows_as_dicts(cursor):
    names = [d[0] for d in cursor.description]
    for row in cursor:
        yield dict(zip(names, row))


def query_csv(conn: sqlite3.Connection, sql: str, path: Path) -> int:
    cur = conn.execute(sql)
    names = [d[0] for d in cur.description]
    count = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(names)
        for row in cur:
            writer.writerow(row)
            count += 1
    return count


def percentile_linear(values: list[float], p: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile requires at least one observation")
    position = (len(ordered) - 1) * p
    lo = math.floor(position)
    hi = math.ceil(position)
    return ordered[lo] + (position - lo) * (ordered[hi] - ordered[lo])


def matches_display_precision(value: float, expected: float, decimal_places: int) -> bool:
    """Match the published number at its declared decimal precision, not loose slack."""
    quantum=Decimal("1").scaleb(-decimal_places)
    actual=Decimal(str(value)).quantize(quantum,rounding=ROUND_HALF_UP)
    target=Decimal(str(expected)).quantize(quantum,rounding=ROUND_HALF_UP)
    return actual==target


def _schema_report(conn: sqlite3.Connection) -> dict:
    objects = [dict(r) for r in conn.execute("SELECT name, type, sql FROM sqlite_master WHERE type IN ('table','view') ORDER BY type,name")]
    tables = {}
    fks = []
    for obj in objects:
        if obj["type"] != "table":
            continue
        name = obj["name"]
        columns = [dict(r) for r in conn.execute(f'PRAGMA table_info("{name}")')]
        foreign_keys = [dict(r) for r in conn.execute(f'PRAGMA foreign_key_list("{name}")')]
        tables[name] = {"columns": columns, "foreign_keys": foreign_keys, "create_sql": obj["sql"]}
        fks.extend({"table": name, **fk} for fk in foreign_keys)
    return {"objects": objects, "tables": tables, "foreign_keys": fks}


def validate_input(conn: sqlite3.Connection, db_path: Path) -> dict:
    checks = []
    def add(name, ok, actual, expected):
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "actual": actual, "expected": expected})

    integrity = [r[0] for r in conn.execute("PRAGMA integrity_check")]
    add("SQLite integrity_check", integrity == ["ok"], integrity, ["ok"])
    fk_errors = [tuple(r) for r in conn.execute("PRAGMA foreign_key_check")]
    add("Foreign-key integrity", not fk_errors, len(fk_errors), 0)
    schema = _schema_report(conn)
    objects = {(o["name"], o["type"]) for o in schema["objects"]}
    add("Required table objects", all((t, "table") in objects for t in EXPECTED), sorted(objects), "5 required tables; no views in verified baseline")
    actual_columns={name:[col["name"] for col in details["columns"]] for name,details in schema["tables"].items()}
    actual_pks={name:[col["name"] for col in details["columns"] if col["pk"]] for name,details in schema["tables"].items()}
    expected_pks={name:[EXPECTED_COLUMNS[name][0]] for name in EXPECTED_COLUMNS}
    add("Exact baseline schema and primary keys",actual_columns==EXPECTED_COLUMNS and actual_pks==expected_pks,{"columns":actual_columns,"primary_keys":actual_pks},{"columns":EXPECTED_COLUMNS,"primary_keys":expected_pks})
    add("Four fact-to-dimension foreign keys",len(schema["tables"].get("Fact_Sales",{}).get("foreign_keys",[]))==4,len(schema["tables"].get("Fact_Sales",{}).get("foreign_keys",[])),4)
    for table, target in EXPECTED.items():
        actual = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        add(f"Row count {table}", actual == target, actual, target)
    date_span = conn.execute("SELECT MIN(InvoiceTimestamp), MAX(InvoiceTimestamp), MIN(CASE WHEN Is_In_Window=1 THEN InvoiceTimestamp END), MAX(CASE WHEN Is_In_Window=1 THEN InvoiceTimestamp END) FROM Fact_Sales").fetchone()
    add("Source date coverage", str(date_span[0]).startswith("2010-12-01") and str(date_span[1]).startswith("2011-12-09"), list(date_span), "2010-12-01 to 2011-12-09; in-window ends 2011-11-30")
    tx_counts = {r[0]: r[1] for r in conn.execute("SELECT TransactionType, COUNT(*) FROM Fact_Sales GROUP BY TransactionType")}
    add("Transaction type domain/counts", set(tx_counts) == TX_TYPES and tx_counts == {"Valid Sale": 524877, "Cancellation": 9251, "Adjustment": 2513}, tx_counts, {"Valid Sale": 524877, "Cancellation": 9251, "Adjustment": 2513})
    merch = {r[0]: r[1] for r in conn.execute("SELECT Is_Merchandise, COUNT(*) FROM Fact_Sales GROUP BY Is_Merchandise")}
    add("Merchandise flag counts", merch == {0: 2944, 1: 533697}, merch, {0: 2944, 1: 533697})
    dup_sales = conn.execute("SELECT COUNT(*)-COUNT(DISTINCT SalesKey) FROM Fact_Sales").fetchone()[0]
    add("Fact grain SalesKey uniqueness", dup_sales == 0, dup_sales, 0)
    invalid_flags = conn.execute("SELECT COUNT(*) FROM Fact_Sales WHERE Is_In_Window NOT IN (0,1) OR Is_Merchandise NOT IN (0,1) OR Is_Bulk_Pair NOT IN (0,1)").fetchone()[0]
    add("Binary flag domains", invalid_flags == 0, invalid_flags, 0)
    merch_window = conn.execute("SELECT COUNT(*) FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1").fetchone()[0]
    add("In-window merchandise scope", merch_window == 508544, merch_window, 508544)
    sku_count = conn.execute("SELECT COUNT(*) FROM Dim_Product").fetchone()[0]
    cat_count = conn.execute("SELECT COUNT(DISTINCT ProductCategory) FROM Dim_Product WHERE Is_Merchandise=1").fetchone()[0]
    add("Canonical SKU and merchandise category counts", sku_count == 3958 and cat_count == 15, {"canonical_stockcodes": sku_count, "merchandise_categories": cat_count}, {"canonical_stockcodes": 3958, "merchandise_categories": 15})
    eligible = conn.execute("SELECT COUNT(*) FROM (SELECT CustomerKey FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1 AND TransactionType='Valid Sale' AND CustomerKey<>-1 GROUP BY CustomerKey)").fetchone()[0]
    add("Eligible registered full-window buyers", eligible == 4293, eligible, 4293)
    cohort = conn.execute("SELECT COUNT(*) FROM (SELECT CustomerKey FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1 AND TransactionType='Valid Sale' AND CustomerKey<>-1 AND InvoiceTimestamp<'2011-09-01' GROUP BY CustomerKey)").fetchone()[0]
    add("Eligible Dec-Aug non-return cohort", cohort == 3314, cohort, 3314)
    return {"integrity_check": integrity, "foreign_key_violations": fk_errors, "schema": schema, "checks": checks, "input_sha256": sha256(db_path), "fact_counts": {"transaction_type": tx_counts, "merchandise": merch, "in_window_merchandise": merch_window}, "date_coverage": list(date_span)}


def _eligible_spend(conn):
    return [float(r[0]) for r in conn.execute("""
        SELECT spend FROM (
          SELECT CustomerKey, SUM(LineTotal) spend
          FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1
            AND TransactionType IN ('Valid Sale','Cancellation')
            AND CustomerKey IN (
              SELECT DISTINCT CustomerKey FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1
                AND TransactionType='Valid Sale' AND CustomerKey<>-1
            ) GROUP BY CustomerKey
        )
    """)]


def calculate_kpis(conn: sqlite3.Connection) -> tuple[list[dict], dict]:
    cur = conn.cursor()
    val = lambda sql, params=(): cur.execute(sql, params).fetchone()[0]
    gross_all = float(val("SELECT SUM(LineTotal) FROM Fact_Sales WHERE Is_In_Window=1 AND TransactionType='Valid Sale'"))
    cancel_all = abs(float(val("SELECT SUM(LineTotal) FROM Fact_Sales WHERE Is_In_Window=1 AND TransactionType='Cancellation'")))
    base = "Is_In_Window=1 AND Is_Merchandise=1"
    gross = float(val(f"SELECT SUM(LineTotal) FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale'"))
    canc = float(val(f"SELECT SUM(LineTotal) FROM Fact_Sales WHERE {base} AND TransactionType='Cancellation'"))
    net = gross + canc
    v_inv = int(val(f"SELECT COUNT(DISTINCT InvoiceNo) FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale'"))
    c_inv = int(val(f"SELECT COUNT(DISTINCT InvoiceNo) FROM Fact_Sales WHERE {base} AND TransactionType='Cancellation'"))
    k3_ex_gross = float(val(f"SELECT SUM(LineTotal) FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale' AND Is_Bulk_Pair=0"))
    k3_ex_cancel = float(val(f"SELECT SUM(LineTotal) FROM Fact_Sales WHERE {base} AND TransactionType='Cancellation' AND Is_Bulk_Pair=0"))
    k4_ex_den = int(val(f"SELECT COUNT(DISTINCT InvoiceNo) FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale' AND Is_Bulk_Pair=0"))
    repeat_n = int(val(f"SELECT COUNT(*) FROM (SELECT CustomerKey FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale' AND CustomerKey<>-1 GROUP BY CustomerKey HAVING COUNT(DISTINCT InvoiceNo)>=2)"))
    buyer_n = int(val(f"SELECT COUNT(DISTINCT CustomerKey) FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale' AND CustomerKey<>-1"))
    spend = _eligible_spend(conn)
    broad_spend = conn.execute("""SELECT COUNT(*),SUM(CASE WHEN net<0 THEN 1 ELSE 0 END) FROM (
        SELECT CustomerKey,SUM(LineTotal) net FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1
        AND TransactionType IN ('Valid Sale','Cancellation') AND CustomerKey<>-1 GROUP BY CustomerKey)""").fetchone()
    cohort_spend = conn.execute("""WITH eligible AS (
        SELECT DISTINCT CustomerKey FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1
          AND TransactionType='Valid Sale' AND CustomerKey<>-1 AND InvoiceTimestamp>='2010-12-01' AND InvoiceTimestamp<'2011-09-01'),
        spend AS (SELECT CustomerKey,SUM(LineTotal) net FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1
          AND TransactionType IN ('Valid Sale','Cancellation') AND CustomerKey<>-1
          AND InvoiceTimestamp>='2010-12-01' AND InvoiceTimestamp<'2011-09-01' GROUP BY CustomerKey)
        SELECT COUNT(*),SUM(CASE WHEN spend.net<0 THEN 1 ELSE 0 END) FROM eligible JOIN spend USING(CustomerKey)""").fetchone()
    basket = [int(r[0]) for r in conn.execute(f"SELECT COUNT(DISTINCT ProductKey) FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale' GROUP BY InvoiceNo")]
    active = {int(r[0]) for r in conn.execute(f"SELECT DISTINCT CustomerKey FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale' AND CustomerKey<>-1 AND InvoiceTimestamp<'2011-09-01'")}
    returned = {int(r[0]) for r in conn.execute(f"SELECT DISTINCT CustomerKey FROM Fact_Sales WHERE {base} AND TransactionType='Valid Sale' AND CustomerKey<>-1 AND InvoiceTimestamp>='2011-09-01'")}
    k7_den, k7_num = len(active), len(active - returned)
    intl = float(val(f"SELECT SUM(f.LineTotal) FROM Fact_Sales f JOIN Dim_Geography g USING(CountryKey) WHERE {base.replace('Is_', 'f.Is_')} AND f.TransactionType IN ('Valid Sale','Cancellation') AND g.MarketScope='International'"))
    specified = float(val(f"SELECT SUM(f.LineTotal) FROM Fact_Sales f JOIN Dim_Geography g USING(CountryKey) WHERE {base.replace('Is_', 'f.Is_')} AND f.TransactionType IN ('Valid Sale','Cancellation') AND g.MarketScope<>'Unspecified'"))
    k10 = {}
    for country, suffix, topn in [("Netherlands","NL_Top1",1),("Australia","AU_Top1",1),("EIRE","IE_Top3",3),("Germany","DE_Top1",1),("France","FR_Top1",1)]:
        grouped = list(conn.execute("""SELECT CustomerKey,SUM(LineTotal) revenue FROM Fact_Sales f JOIN Dim_Geography g USING(CountryKey)
            WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType IN ('Valid Sale','Cancellation') AND g.Country=? AND f.CustomerKey<>-1 GROUP BY CustomerKey ORDER BY revenue DESC""",(country,)))
        total = float(val("""SELECT SUM(f.LineTotal) FROM Fact_Sales f JOIN Dim_Geography g USING(CountryKey) WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType IN ('Valid Sale','Cancellation') AND g.Country=?""",(country,)))
        numerator = sum(float(r[1]) for r in grouped[:topn])
        k10[suffix] = (numerator, total, numerator/total*100)
    for country, suffix in [("United Kingdom","UK_Unid"),("EIRE","IE_Unid"),("France","FR_Unid")]:
        numerator = float(val("""SELECT SUM(f.LineTotal) FROM Fact_Sales f JOIN Dim_Geography g USING(CountryKey) WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType IN ('Valid Sale','Cancellation') AND g.Country=? AND f.CustomerKey=-1""",(country,)))
        total = float(val("""SELECT SUM(f.LineTotal) FROM Fact_Sales f JOIN Dim_Geography g USING(CountryKey) WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType IN ('Valid Sale','Cancellation') AND g.Country=?""",(country,)))
        k10[suffix] = (numerator,total,numerator/total*100)
    rows = []
    def add(code,label,value,target,formula,num,den,scope,unit,display_precision=2):
        increment=10**(-display_precision)
        rows.append({"KPI":code,"Metric":label,"Value":value,"Baseline":target,"Status":"PASS" if matches_display_precision(value,target,display_precision) else "FAIL","Formula":formula,"Numerator":num,"Denominator":den,"Population_Scope":scope,"Unit":unit,"Rounding_Decimals":display_precision,"Rounding_Increment":increment})
    add("K1","Net merchandise revenue",net,9330918.60,"Signed sum LineTotal",f"GBP {net:.2f}","sum","In-window merchandise Valid Sale + Cancellation; Unidentified included; Adjustment excluded","GBP")
    add("K2","Credit-note rate",c_inv/v_inv*100,17.33,"Distinct merchandise cancellation invoices / valid merchandise sale invoices",c_inv,v_inv,"In-window merchandise; numerator cancellation invoices, denominator Valid Sale invoices","Percent")
    add("K3_AllLines","All-lines leakage",cancel_all/gross_all*100,6.89,"Absolute Cancellation LineTotal / Valid Sale LineTotal",f"GBP {cancel_all:.2f}",f"GBP {gross_all:.2f}","In-window all product codes; Valid Sale + Cancellation; Adjustment excluded","Percent")
    add("K3","Merchandise leakage",abs(canc)/gross*100,3.13,"Absolute merchandise Cancellation / gross merchandise Valid Sale",f"GBP {abs(canc):.2f}",f"GBP {gross:.2f}","In-window merchandise Valid Sale + Cancellation; Adjustment excluded","Percent")
    add("K4","Average order value",gross/v_inv,508.14,"Gross valid merchandise revenue / distinct valid merchandise invoices",f"GBP {gross:.2f}",v_inv,"In-window merchandise Valid Sale","GBP/invoice")
    add("K5","Registered repeat rate",repeat_n/buyer_n*100,63.87,"Eligible registered customers with >=2 invoices / eligible registered customers",repeat_n,buyer_n,"In-window distinct merchandise Valid Sale invoices; CustomerKey -1 excluded","Percent")
    for code,p,target in [("K6_Median",.5,632.04),("K6_P95",.95,5536.46),("K6_P99",.99,16668.93)]:
        value=median(spend) if p==.5 else percentile_linear(spend,p)
        add(code,"Registered customer net spend "+code.split("_")[1],value,target,"Customer-level signed net spend; position=(N-1)*p with linear interpolation","N/A (distribution statistic)",f"N={len(spend)}","4,293 eligible registered buyers; merchandise Valid Sale + Cancellation, in-window","GBP/customer")
    add("K7","Dec-Aug cohort non-return rate",k7_num/k7_den*100,43.69,"Dec-Aug active customers with no Sep-Nov valid purchase / Dec-Aug active customers",k7_num,k7_den,"Registered eligible merchandise Valid Sale buyers; feature Dec-Aug, label Sep-Nov","Percent")
    add("K8_Mean","Basket size mean",mean(basket),26.00,"Mean distinct canonical SKUs per valid merchandise invoice","N/A (mean statistic)",f"N={len(basket)} invoices","In-window merchandise Valid Sale invoices","SKUs/invoice")
    add("K8_Median","Basket size median",median(basket),15.00,"Empirical median distinct canonical SKUs per valid merchandise invoice","N/A (median statistic)",f"N={len(basket)} invoices","In-window merchandise Valid Sale invoices","SKUs/invoice")
    add("K8_UpTo5SKU","Invoices <=5 SKUs",sum(x<=5 for x in basket)/len(basket)*100,21.99,"Valid merchandise invoices with <=5 distinct canonical SKUs / all valid merchandise invoices",sum(x<=5 for x in basket),len(basket),"In-window merchandise Valid Sale invoices","Percent")
    add("K8_SingleSKU","Single-SKU invoices",sum(x==1 for x in basket)/len(basket)*100,7.61,"Valid merchandise invoices with exactly 1 distinct canonical SKU / all valid merchandise invoices",sum(x==1 for x in basket),len(basket),"In-window merchandise Valid Sale invoices","Percent")
    add("K9","International net revenue share",intl/specified*100,15.47,"International net merchandise revenue / specified-market net merchandise revenue",f"GBP {intl:.2f}",f"GBP {specified:.2f}","In-window merchandise Valid Sale + Cancellation; Unspecified excluded from denominator","Percent")
    for suffix,(num,den,value) in k10.items():
        target={"NL_Top1":98.3,"AU_Top1":90.3,"IE_Top3":95.1,"DE_Top1":7.4,"FR_Top1":10.6,"UK_Unid":17.47,"IE_Unid":4.90,"FR_Unid":.39}[suffix]
        precision=1 if "Top" in suffix else 2
        add("K10_"+suffix,"Market concentration / ID coverage",value,target,"Country top registered customer share or unidentified revenue / total country net merchandise revenue",f"GBP {num:.2f}",f"GBP {den:.2f}","Country; in-window merchandise Valid Sale + Cancellation; total includes unidentified","Percent",precision)
    detail={"gross_merchandise_sales":gross,"merchandise_cancellation_signed":canc,"net_merchandise_revenue":net,"valid_merchandise_invoices":v_inv,"cancellation_invoices":c_inv,"eligible_registered_customers":buyer_n,"repeat_customers":repeat_n,"k6_n":len(spend),"k6_negative_net_spend_customers":sum(x<0 for x in spend),"broad_registered_net_spend_population":int(broad_spend[0]),"broad_registered_negative_net_spend_customers":int(broad_spend[1] or 0),"dec_aug_eligible_population":int(cohort_spend[0]),"dec_aug_negative_net_spend_customers":int(cohort_spend[1] or 0),"k6_p95":percentile_linear(spend,.95),"k6_p99":percentile_linear(spend,.99),"k3_ex_bulk_pct":abs(k3_ex_cancel)/k3_ex_gross*100,"k4_ex_bulk":k3_ex_gross/k4_ex_den,"k7_nonreturn":k7_num,"k7_cohort":k7_den,"eire_k10_unidentified_gbp":k10["IE_Unid"][0],"eire_k10_total_gbp":k10["IE_Unid"][1],"eire_k10_pct":k10["IE_Unid"][2]}
    return rows, detail


def write_negative_spend_reconciliation(out: Path, detail: dict) -> None:
    rows=[
        {"Population":"All registered customers with any in-window merchandise Valid Sale or Cancellation activity","Eligible_N":detail["broad_registered_net_spend_population"],"Negative_Net_Spend_N":detail["broad_registered_negative_net_spend_customers"],"Filters":"Is_In_Window=1; Is_Merchandise=1; TransactionType IN (Valid Sale, Cancellation); CustomerKey<>-1; no valid-purchase eligibility requirement"},
        {"Population":"K6 / customer_rfm.csv eligible registered buyers","Eligible_N":detail["k6_n"],"Negative_Net_Spend_N":detail["k6_negative_net_spend_customers"],"Filters":"Same full-window merchandise signed net spend; additionally at least one in-window merchandise Valid Sale invoice; 1 Dec 2010–30 Nov 2011"},
        {"Population":"Dec–Aug eligible non-return cohort feature population","Eligible_N":detail["dec_aug_eligible_population"],"Negative_Net_Spend_N":detail["dec_aug_negative_net_spend_customers"],"Filters":"At least one Dec–Aug in-window merchandise Valid Sale; signed merchandise Valid Sale + Cancellation spend from 1 Dec 2010 through 31 Aug 2011 only"},
    ]
    write_csv(out/"validation/negative_spend_population_reconciliation.csv",["Population","Eligible_N","Negative_Net_Spend_N","Filters"],rows)


def _date(s: str) -> date:
    return date.fromisoformat(s[:10])


def _percentile(values: list[float], p: float) -> float:
    return percentile_linear(values,p)


def rank_percentiles(values: dict[int, float]) -> dict[int, float]:
    ids=list(values)
    ranks={}
    sorted_items=sorted(values.items(),key=lambda it:it[1])
    i=0
    while i<len(sorted_items):
        j=i+1
        while j<len(sorted_items) and sorted_items[j][1]==sorted_items[i][1]: j+=1
        pct=((i+1+j)/2)/len(sorted_items)
        for customer,_ in sorted_items[i:j]: ranks[customer]=pct
        i=j
    return ranks


def fit_trade_proxy(training_rows: list[dict], percentile_cutoff: float = 0.90) -> dict:
    """Fit empirical percentile references and score cutoff on training rows only."""
    if not training_rows:
        raise ValueError("training_rows cannot be empty")
    unit_values=[float(r["MedianValidInvoiceUnits_DecAug"]) for r in training_rows]
    sku_values=[float(r["MedianBasketSKUs_Raw_DecAug"]) for r in training_rows]
    unit_sorted=sorted(unit_values); sku_sorted=sorted(sku_values)
    def pctl(v,ref):
        import bisect
        left,right=bisect.bisect_left(ref,v),bisect.bisect_right(ref,v)
        return min(1.0,max(0.0,(left+(right-left+1)/2)/len(ref)))
    scores=[(pctl(u,unit_sorted)+pctl(s,sku_sorted))/2 for u,s in zip(unit_values,sku_values)]
    cutoff=percentile_linear(scores,percentile_cutoff)
    return {"unit_reference":unit_sorted,"sku_reference":sku_sorted,"score_cutoff":cutoff,"cutoff_quantile":percentile_cutoff,"training_rows":len(training_rows),"rule":"mean empirical percentile rank; average ties; train-fit references and cutoff"}


def apply_trade_proxy(rows: list[dict], fitted: dict) -> list[dict]:
    """Apply saved training reference distributions and cutoff to any later rows."""
    import bisect
    n=len(fitted["unit_reference"])
    def pctl(v,ref):
        left,right=bisect.bisect_left(ref,float(v)),bisect.bisect_right(ref,float(v))
        return min(1.0,max(0.0,(left+(right-left+1)/2)/n))
    out=[]
    for row in rows:
        score=(pctl(row["MedianValidInvoiceUnits_DecAug"],fitted["unit_reference"])+pctl(row["MedianBasketSKUs_Raw_DecAug"],fitted["sku_reference"]))/2
        out.append({"TradeIntensityScore":score,"TradeStyleProxy":int(score>=fitted["score_cutoff"])})
    return out


def make_datasets(conn: sqlite3.Connection, out: Path) -> dict:
    """Aggregate the customer handoffs and invoice-SKU pairs from verified facts."""
    eligible_full: dict[int,dict] = {}
    eligible_cohort: dict[int,dict] = {}
    # Stream customer/product/market attributes by period; SQL dates are ISO strings.
    q="""SELECT f.CustomerKey,f.InvoiceNo,f.InvoiceTimestamp,f.Quantity,f.LineTotal,f.UnitPrice,f.TransactionType,
                 f.Is_Bulk_Pair,p.StockCode,p.ProductCategory,g.MarketScope,f.Is_In_Window
          FROM Fact_Sales f JOIN Dim_Product p USING(ProductKey) JOIN Dim_Geography g USING(CountryKey)
          WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType IN ('Valid Sale','Cancellation')
            AND f.CustomerKey<>-1 ORDER BY f.InvoiceTimestamp"""
    # per-period state indexed by scope name
    states={"full":{},"feature":{}}
    invoices={"full":{},"feature":{}}
    def state(period,c):
        return states[period].setdefault(c,{"purchase_invoices":set(),"cancel_invoices":set(),"spend":0.0,"gross":0.0,"cancel_abs":0.0,"last":"","active_months":set(),"categories":set(),"units":0,"markets":Counter()})
    for r in conn.execute(q):
        c=int(r[0]); inv=r[1]; ts=r[2]; d=_date(ts); typ=r[6]
        periods=[]
        if d<=END: periods.append("full")
        if d<=FEATURE_END: periods.append("feature")
        for period in periods:
            st=state(period,c)
            st["spend"]+=float(r[4])
            if typ=="Valid Sale":
                st["gross"]+=float(r[4]); st["purchase_invoices"].add(inv); st["units"]+=int(r[3])
                st["active_months"].add(ts[:7]); st["categories"].add(r[9]);
                if ts[:10]>st["last"]: st["last"]=ts[:10]
                invstate=invoices[period].setdefault(inv,{"customer":c,"units":0,"skus":set(),"categories":set(),"markets":set(),"bulk":0})
                invstate["units"]+=int(r[3]); invstate["skus"].add(r[8]); invstate["categories"].add(r[9]); invstate["markets"].add(r[10]); invstate["bulk"]=max(invstate["bulk"],int(r[7]))
            elif typ=="Cancellation":
                st["cancel_abs"]+=abs(float(r[4])); st["cancel_invoices"].add(inv)

    # Add valid invoices market mix and per-customer basket distributions.
    for period, invs in invoices.items():
        for inv in invs.values():
            inv["market"] = sorted(inv.pop("markets"))[0] if inv.get("markets") else "Unspecified"
            states[period][inv["customer"]]["markets"][inv["market"]]+=1
    for c,st in states["full"].items():
        if st["purchase_invoices"]: eligible_full[c]=st
    for c,st in states["feature"].items():
        if st["purchase_invoices"]: eligible_cohort[c]=st

    def inv_metrics(period):
        byc=defaultdict(lambda:{"skus":[],"units":[]})
        for inv,info in invoices[period].items():
            byc[info["customer"]]["skus"].append(len(info["skus"]))
            byc[info["customer"]]["units"].append(info["units"])
        return byc
    full_inv=inv_metrics("full"); feat_inv=inv_metrics("feature")
    sku_components={c:median(full_inv[c]["skus"]) for c in eligible_full}
    unit_components={c:median(full_inv[c]["units"]) for c in eligible_full}
    sku_ranks=rank_percentiles(sku_components); unit_ranks=rank_percentiles(unit_components)
    scores={c:(sku_ranks[c]+unit_ranks[c])/2 for c in eligible_full}

    full_headers=["CustomerKey","ReferenceDate","LastValidPurchaseDate","RecencyDays","FrequencyInvoices","MonetaryNetGBP","GrossSalesGBP","CancellationAbsGBP","CancellationInvoices","CancellationInvoiceRatePct","CustomerAOV_GBP","MeanBasketSKUs","MedianBasketSKUs","CategoryBreadth","ActiveMonths","ValidSalesUnits","DomesticInvoiceSharePct","InternationalInvoiceSharePct","UnspecifiedInvoiceSharePct","TradeMedianInvoiceUnits","TradeMedianBasketSKUs","TradeIntensityScore","TradeStyleProxy","TradeProxyRuleVersion"]
    full_rows=[]
    for c,st in sorted(eligible_full.items()):
        b=full_inv[c]; n=len(st["purchase_invoices"]); shares={k:st["markets"].get(k,0)/n*100 for k in ("Domestic (UK)","International","Unspecified")}
        rec=(END+timedelta(days=1)-_date(st["last"])).days
        full_rows.append({"CustomerKey":c,"ReferenceDate":"2011-12-01","LastValidPurchaseDate":st["last"],"RecencyDays":rec,"FrequencyInvoices":n,"MonetaryNetGBP":round(st["spend"],2),"GrossSalesGBP":round(st["gross"],2),"CancellationAbsGBP":round(st["cancel_abs"],2),"CancellationInvoices":len(st["cancel_invoices"]),"CancellationInvoiceRatePct":len(st["cancel_invoices"])/n*100,"CustomerAOV_GBP":st["gross"]/n,"MeanBasketSKUs":mean(b["skus"]),"MedianBasketSKUs":median(b["skus"]),"CategoryBreadth":len(st["categories"]),"ActiveMonths":len(st["active_months"]),"ValidSalesUnits":st["units"],"DomesticInvoiceSharePct":shares["Domestic (UK)"],"InternationalInvoiceSharePct":shares["International"],"UnspecifiedInvoiceSharePct":shares["Unspecified"],"TradeMedianInvoiceUnits":unit_components[c],"TradeMedianBasketSKUs":sku_components[c],"TradeIntensityScore":scores[c],"TradeStyleProxy":int(scores[c]>=.90),"TradeProxyRuleVersion":"stage4-v1; empirical average percentile ranks, full-window descriptive only"})
    write_csv(out/"stage5_handoff/customer_rfm.csv",full_headers,full_rows)

    # Label period is intentionally queried only after pre-cutoff feature aggregation.
    returned={int(r[0]) for r in conn.execute("SELECT DISTINCT CustomerKey FROM Fact_Sales WHERE Is_In_Window=1 AND Is_Merchandise=1 AND TransactionType='Valid Sale' AND CustomerKey<>-1 AND InvoiceTimestamp>=? AND InvoiceTimestamp<?",(LABEL_START.isoformat(),"2011-12-01"))}
    feat_headers=["CustomerKey","FeatureStart","FeatureEnd","LabelStart","LabelEnd","FeatureCutoffDate","RecencyDaysAtCutoff","FrequencyInvoices_DecAug","GrossSalesGBP_DecAug","MonetaryNetGBP_DecAug","CancellationAbsGBP_DecAug","CancellationInvoiceRatePct_DecAug","MeanBasketSKUs_DecAug","MedianBasketSKUs_DecAug","CategoryBreadth_DecAug","ActiveMonths_DecAug","ValidSalesUnits_DecAug","DomesticInvoiceSharePct_DecAug","InternationalInvoiceSharePct_DecAug","UnspecifiedInvoiceSharePct_DecAug","MedianValidInvoiceUnits_DecAug","MedianBasketSKUs_Raw_DecAug","target_nonreturn"]
    feat_rows=[]
    for c,st in sorted(eligible_cohort.items()):
        b=feat_inv[c]; n=len(st["purchase_invoices"]); shares={k:st["markets"].get(k,0)/n*100 for k in ("Domestic (UK)","International","Unspecified")}
        feat_rows.append({"CustomerKey":c,"FeatureStart":"2010-12-01","FeatureEnd":"2011-08-31","LabelStart":"2011-09-01","LabelEnd":"2011-11-30","FeatureCutoffDate":"2011-08-31","RecencyDaysAtCutoff":(FEATURE_END-_date(st["last"])).days,"FrequencyInvoices_DecAug":n,"GrossSalesGBP_DecAug":round(st["gross"],2),"MonetaryNetGBP_DecAug":round(st["spend"],2),"CancellationAbsGBP_DecAug":round(st["cancel_abs"],2),"CancellationInvoiceRatePct_DecAug":len(st["cancel_invoices"])/n*100,"MeanBasketSKUs_DecAug":mean(b["skus"]),"MedianBasketSKUs_DecAug":median(b["skus"]),"CategoryBreadth_DecAug":len(st["categories"]),"ActiveMonths_DecAug":len(st["active_months"]),"ValidSalesUnits_DecAug":st["units"],"DomesticInvoiceSharePct_DecAug":shares["Domestic (UK)"],"InternationalInvoiceSharePct_DecAug":shares["International"],"UnspecifiedInvoiceSharePct_DecAug":shares["Unspecified"],"MedianValidInvoiceUnits_DecAug":median(b["units"]),"MedianBasketSKUs_Raw_DecAug":median(b["skus"]),"target_nonreturn":int(c not in returned)})
    write_csv(out/"stage5_handoff/nonreturn_model.csv",feat_headers,feat_rows)

    # Invoice x canonical SKU dataset: paid valid merchandise only, aggregated to pair grain.
    basket_sql="""SELECT f.InvoiceNo,MIN(f.InvoiceTimestamp) InvoiceTimestamp,MIN(d.YearMonth) YearMonth,MIN(d.Season) Season,
        f.CustomerKey,MIN(c.IdentificationStatus) IdentificationStatus,MIN(g.Country) Country,MIN(g.Region) Region,MIN(g.Continent) Continent,MIN(g.MarketScope) MarketScope,
        f.ProductKey,p.StockCode,p.Description,p.ProductCategory,SUM(f.Quantity) PairQuantity,SUM(f.LineTotal) PairGrossRevenueGBP,
        SUM(f.LineTotal)*1.0/SUM(f.Quantity) WeightedUnitPriceGBP,COUNT(*) PairFactLineCount,MAX(f.Is_Bulk_Pair) IsBulkPair
        FROM Fact_Sales f JOIN Dim_Date d USING(DateKey) JOIN Dim_Customer c USING(CustomerKey) JOIN Dim_Geography g USING(CountryKey) JOIN Dim_Product p USING(ProductKey)
        WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1 AND f.TransactionType='Valid Sale' AND f.Quantity>0 AND f.UnitPrice>0
        GROUP BY f.InvoiceNo,f.ProductKey,p.StockCode ORDER BY f.InvoiceNo,p.StockCode"""
    basket_count=query_csv(conn,basket_sql,out/"stage5_handoff/basket_invoice_sku.csv")
    return {"rfm_rows":len(full_rows),"nonreturn_rows":len(feat_rows),"nonreturn_labels":dict(Counter(str(r["target_nonreturn"]) for r in feat_rows)),"basket_pairs":basket_count,"rfm_headers":full_headers,"nonreturn_headers":feat_headers,"basket_headers":[d[0] for d in conn.execute(basket_sql).description]}

