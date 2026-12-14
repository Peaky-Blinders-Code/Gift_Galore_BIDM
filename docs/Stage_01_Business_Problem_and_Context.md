# Stage 1: Business Problem & Analytical Context

**Project:** Business Intelligence & Data Mining (BIDM), Fourth Year MIS  
**Case organisation:** Gift-Galore, a fictional UK online giftware retailer  
**Source:** UCI Online Retail (`Online Retail.xlsx`)  
**Document:** Stage 1 Version 3.1 candidate for team approval, dated 6 December 2026  
**Authority:** Version 3.1 is the current and authoritative Stage 1 candidate. This Markdown is the detailed KPI contract; the accompanying v3.1 PDF is its sign-off copy.  
**Status:** Pending project team and supervisor approval. The approval/sign-off fields remain open.

> **Version history and supersession:** Version 3.1 incorporates the v3.0 baseline dated 4 December 2026, with the documented K4 gross-revenue formula and zero-price population/scope corrections. Version 3.1 supersedes v3.0 and the earlier conflicting unversioned Markdown as the current candidate contract for Stages 2–7. Approval remains pending; no approval is implied.

## 1. Business problem and analytical objective

Gift-Galore is a fictional online retailer used as the case organisation for the public UCI Online Retail transaction data. The project investigates three questions: which international markets have broad-based demand, how merchandise cancellations and credit notes affect revenue, and how customer repeat activity and baskets vary. These are descriptive questions; the data does not prove causes or campaign impact.

The work should support market prioritisation, cancellation diagnosis, customer and basket analysis, and evidence-based recommendations. Target stakeholders are Sales and Marketing, Operations and Fulfilment, Executive Leadership, and the MIS/Data Governance team.

The source contains 541,909 transaction lines and 8 columns. Exact duplicate removal retains 536,641 lines. The source date coverage is 1 December 2010 through 9 December 2011; the agreed KPI window is **1 December 2010 through 30 November 2011**. The partial December 2011 period is excluded from the primary KPIs and trends.

## 2. Authoritative KPI contract

All currency values are GBP. Unless a KPI explicitly says otherwise, the primary analysis scope is `Is_In_Window = 1`. Merchandise is `Is_Merchandise = 1`. `TransactionType` is `Valid Sale`, `Cancellation`, or `Adjustment` under D3 below. Valid-sale and cancellation records are retained for net revenue; adjustments are excluded from sales, cancellation, and basket denominators. Unidentified customers are included in eligible revenue but excluded from registered-customer metrics.

| KPI | Definition and denominator | Baseline |
|---|---|---:|
| **K1 Net Merchandise Revenue** | Sum signed `LineTotal` for in-window merchandise `Valid Sale` and `Cancellation` lines. Includes Unidentified revenue. | **£9,330,918.60** |
| **K2 Credit-Note Rate** | Distinct in-window C-prefixed invoices with merchandise cancellation lines divided by distinct in-window valid merchandise sales invoices. This is not a share of all invoices. | **17.33%** (`3,285 / 18,957`) |
| **K3 Revenue Leakage Rate** | Absolute cancellation value divided by gross `Valid Sale` value. Exclude `Adjustment` lines. Show the all-lines and merchandise bases separately; apply `Is_Bulk_Pair = 0` only for the labelled ex-bulk sensitivity. | **6.89% all-lines; 3.13% merchandise; 2.35% merchandise ex-bulk** |
| **K4 Average Order Value (AOV)** | **Gross valid merchandise sales revenue divided by distinct valid merchandise sales invoices**, in-window. The numerator is gross valid-sale revenue before cancellations. | **£508.14**; **£504.09** ex-bulk |
| **K5 Customer Repeat Rate** | Of the **4,293 registered customers with at least one distinct valid in-window merchandise purchase invoice**, **2,742** have at least two. Repeat rate = 2,742 / 4,293 = **63.87%**. | **63.87%** |
| **K6 Observed Customer Value** | Median, P95, and P99 of each eligible registered customer's cumulative in-window net merchandise spend. Eligibility requires at least 1 valid merchandise sales invoice in-window; spend includes valid sales and cancellations. This is observed historical spend, not predictive CLV. | **Median £632.04; P95 £5,536.46; P99 £16,668.93** |
| **K7 Autumn Non-Return Rate** | Dec–Aug active registered customers with no valid merchandise purchase in Sep–Nov divided by all registered customers with a valid merchandise purchase in Dec–Aug. One-period non-return proxy, not confirmed churn. | **43.69%** (`1,448 / 3,314`) |
| **K8 Basket Size** | Distinct eligible merchandise SKUs per in-window valid merchandise invoice. Report mean, median, share of invoices with 5 or fewer SKUs, and share with exactly 1 SKU. | **Mean 26.00; median 15; ≤5 SKUs 21.99%; single SKU 7.61%** |
| **K9 International Revenue Share** | In-window international net merchandise revenue divided by in-window net merchandise revenue for all markets except `Unspecified`. `Unspecified` is reported separately and is not international. | **15.47%** |
| **K10 Market Concentration and ID Coverage** | For each reported country, top-1/top-3 registered-customer net merchandise revenue divided by total country K1. The denominator includes Unidentified revenue; disclose its share. | **Netherlands top-1 98.3%; Australia 90.3%; EIRE top-3 95.1%; Germany top-1 7.4%; France top-1 10.6%. Unidentified share: UK 17.47%, EIRE 4.90%, France 0.39%.** |

K3 sensitivity denominators are explicit: all-lines includes merchandise and non-merchandise `Valid Sale`/`Cancellation` rows in-window; merchandise includes only `Is_Merchandise = 1`; ex-bulk removes the in-window bulk-pair invoices from both numerator and denominator. K4 uses gross valid-sale value, not K1 net revenue.

### Eligible customer and basket populations

The warehouse contains 4,372 registered IDs. K5 and K6 use the **4,293 registered customers with at least one in-window valid merchandise purchase invoice**; customers without such an invoice are not eligible buyers for these metrics. K5 counts **2,742** eligible customers with at least two such invoices. K7 uses a separate cohort: the **3,314 registered customers active in Dec–Aug**, with Sep–Nov as the outcome label.

K8 baskets count distinct merchandise SKUs on valid merchandise invoices only. Zero-price lines classified as `Adjustment` are not silently added to the basket population. The <=5-SKU and single-SKU shares use all **18,957** valid merchandise invoices as their denominator.

## 3. Dataset governance and business rules

| Rule | Contract |
|---|---|
| **D1–D2: Retention and deduplication** | Remove only the 5,268 exact duplicate source rows using all original columns. Retain other records, including missing IDs, fees, negative quantities, zero prices, and the partial-month records; apply analytical filters downstream. |
| **D3: Transaction classification** | C-prefixed `InvoiceNo` = `Cancellation`. Otherwise, A-prefixed invoices, `Quantity <= 0`, or `UnitPrice <= 0` = `Adjustment`. Remaining rows = `Valid Sale`. |
| **D4: Merchandise** | Merchandise is a five-digit stock code with optional alphanumeric suffix, plus reviewed DCGS gift-code exceptions. Keep the explicit `Is_Merchandise` flag and do not treat fees as gift products. |
| **D5: Customer identification** | Map missing `CustomerID` to `CustomerKey = -1` / `Unidentified`. Include in revenue; exclude from registered-customer, RFM, repeat, and non-return metrics. |
| **D6: Analysis window** | 1 December 2010–30 November 2011. Exclude partial December 2011 from primary KPIs and trends. |
| **D7: Seasons** | Winter = Dec–Feb; Spring = Mar–May; Summer = Jun–Aug; Autumn = Sep–Nov. One Autumn observation does not establish recurring seasonality. |
| **D8: Non-return cohort** | Dec–Aug is the active/feature period and Sep–Nov is the label period. Use 31 August as the recency/feature cutoff and a customer-level holdout for later model evaluation. Disclose the one-cohort limitation. |
| **D9: Bulk-pair sensitivity** | Flag StockCodes 23843 and 23166: invoices 541431/C541433 (£77,183.60, Jan 2011) and 581483/C581484 (£168,469.60, Dec 2011). The January pair is in-window; the December pair is outside it. Exclude only for labelled sensitivity. |
| **D10: Hierarchies** | Derive and document product-category and geography mappings; retain source fields. |
| **D11: Customer type** | “Trade-style” and “individual-style” are behavioural proxies, not known B2B/B2C labels. |
| **D12: Financial limits** | There are no COGS or operating-cost fields. Do not claim profit, margin, ROI, shipping savings, or cost-to-serve. |
| **D13: Architecture** | Use the SQLite star schema / ROLAP warehouse. Simulate roll-ups with `GROUP BY` and `UNION ALL`; SQLite has no native `ROLLUP`/`CUBE`. |
| **D14: Change control** | Log changes to definitions, filters, classifications, formulas, or the analysis window with rationale, impact, version, and approval status. |

### Zero-price merchandise audit gate

After deduplication there are **2,510** rows with `UnitPrice = 0`: **2,492 merchandise** and 18 non-merchandise. Across all 2,510 rows, **1,174** have positive quantity: **1,156 merchandise** and **18 non-merchandise**. The separate **1,056-description** count is for rows among the **2,492 merchandise zero-price rows**; it does not describe all 1,174 positive-quantity rows. Of the merchandise zero-price rows, 1,336 have non-positive quantity. Profile the 1,156 positive-quantity merchandise candidates by SKU, description, invoice, quantity, and customer before basket mining. They may be free promotional or bundled items; do not silently include them in paid-sales baskets.

## 4. Stage traceability and handoff

| Stage | Work and acceptance focus |
|---|---|
| **2 — Warehouse and ETL** | SQLite star schema, deduplicated line grain, governed dimensions and flags, data-quality checks, zero-price audit, K1–K10 reconciliation. |
| **3 — OLAP** | Document and execute Slice, Dice, Roll-Up, Drill-Down, and Pivot on approved hierarchies; justify SQLite ROLAP; reproduce governed totals. |
| **4 — Python analytics** | EDA on verified warehouse scope; profile reversals, seasonality, geography, customer activity and baskets; keep feature and label periods separate; apply the zero-price audit gate. |
| **5 — Data mining** | Justified clustering, association, and/or classification; customer-level time split for non-return; report appropriate quality metrics and limitations. |
| **6 — Dashboards** | Interactive Python and Power BI dashboards connected to governed measures with definitions, filters, period, and coverage. |
| **7 — Insights** | Evidence-based recommendations tied to the original business questions; separate findings from hypotheses and data needs. |

## 5. Limitations and approval

The case organisation is fictional. The dataset covers about one year plus a partial December and cannot establish multi-year growth, recurring seasonality, causal reasons for cancellations/non-return, campaign effectiveness, profitability, or production-grade churn performance. Missing CustomerID affects customer-level coverage. Association rules describe co-occurrence, not causation.

**Approval status:** Pending. Project representative and supervisor/instructor approval fields remain blank. This document records the corrected candidate contract only; no team approval is represented.
