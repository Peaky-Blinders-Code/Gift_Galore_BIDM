# Stage 4 — Analytical Design and Data Contract

**Status:** Approved analytical design; implementation artifacts are ready for review. Stage 4 acceptance is not declared; Stage 5 modeling and packaging have not started.  
**Baseline:** Stage 1 v3.1 is the current analytical contract candidate. Stage 4 design approval is recorded; formal Stage 1 team/supervisor KPI approval remains pending.  
**Source of truth:** Read the verified Stage 2 SQLite warehouse. Do not rebuild it or change Stage 1 KPI definitions.

## 1. Inspected inputs and fixed scope

The Stage 2 database was inspected directly with SQLite. It contains `Fact_Sales` (536,641 invoice-line rows), `Dim_Date` (305 transaction dates), `Dim_Customer` (4,373 rows including `CustomerKey=-1`), `Dim_Product` (3,958 canonical StockCodes), and `Dim_Geography` (38 countries/labels). There are no database views. `Fact_Sales` has foreign keys to all four dimensions. Verified fact counts are 524,877 `Valid Sale`, 9,251 `Cancellation`, and 2,513 `Adjustment` rows; 533,697 merchandise and 2,944 non-merchandise rows. The primary analysis window is **1 December 2010 through 30 November 2011**, represented by `Is_In_Window=1`; the source also contains partial December 2011 through 9 December, which is outside that KPI window.

The verified Stage 3 scope contains 508,544 in-window merchandise lines, 18,957 valid merchandise sales invoices, 4,293 registered eligible customers, and 15 merchandise categories. The Dec–Aug eligible non-return cohort contains 3,314 registered customers: 1,448 did not purchase in Sep–Nov and 1,866 did. The valid-sale basket population represents 492,911 distinct invoice–canonical-SKU pairs.

| Warehouse table | Inspected columns |
|---|---|
| `Fact_Sales` | `SalesKey`, `DateKey`, `CustomerKey`, `ProductKey`, `CountryKey`, `InvoiceNo`, `InvoiceTimestamp`, `HourOfDay`, `Quantity`, `UnitPrice`, `LineTotal`, `TransactionType`, `Is_Merchandise`, `Is_In_Window`, `Is_Bulk_Pair` |
| `Dim_Date` | `DateKey`, `FullDate`, `Year`, `Quarter`, `MonthNumber`, `MonthName`, `YearMonth`, `DayOfMonth`, `DayName`, `IsWeekend`, `Season`, `CohortPeriod` |
| `Dim_Customer` | `CustomerKey`, `CustomerID`, `IdentificationStatus` |
| `Dim_Product` | `ProductKey`, `StockCode`, `Description`, `ProductCategory`, `Is_Merchandise` |
| `Dim_Geography` | `CountryKey`, `Country`, `Region`, `Continent`, `MarketScope` |

The fact is at invoice-line grain. `StockCode` in `Dim_Product` is uppercase/canonicalized. D3 classifies C-prefixed invoices as cancellations; otherwise A-prefixed invoices, non-positive quantity, or non-positive unit price are adjustments; the remainder are valid sales. D4 merchandise is the established five-digit SKU pattern plus reviewed `DCGS*` codes. Missing IDs map to `CustomerKey=-1` / `Unidentified`. The raw line-level `Description` is not stored in `Fact_Sales`; `Dim_Product.Description` is a modal SKU-level description. Use it as a product label, not to recalculate the source-line description count. The Stage 1 count of 1,056 described zero-price merchandise rows is an audited source figure and is not independently reconstructible from the current warehouse alone. Geography has no customer address beyond transaction country. No cost, margin, marketing, payment, or known B2B/B2C field exists. `Trade-style` must therefore remain a behavioral proxy.

### Baseline KPIs to preserve

Use the v3.1 definitions and their existing filters. Core reference values include K1 net merchandise revenue **£9,330,918.60**, K2 **17.33%**, K3 all-lines / merchandise / ex-bulk **6.89% / 3.13% / 2.35%**, K4 gross merchandise sales per valid merchandise invoice **£508.14** (ex-bulk **£504.09**), K5 repeat **63.87% (2,742/4,293)**, K6 median/P95/P99 **£632.04 / £5,536.46 / £16,668.93**, K7 **43.69% (1,448/3,314)**, K8 mean/median **26.00 / 15** and ≤5-SKU / single-SKU shares **21.99% / 7.61%**, K9 **15.47%**, and the country-specific K10 values in Stage 1. Recompute these as validation checks, not as new Stage 4 definitions.

**K6 population and calculation:** include the 4,293 registered eligible customers, each having at least one in-window merchandise `Valid Sale` invoice from 1 Dec 2010 through 30 Nov 2011. For each customer, calculate net merchandise spend as signed `LineTotal` across in-window merchandise `Valid Sale` and `Cancellation` rows; include cancellations and retain zero or negative net spend. Do not include unidentified customers, adjustments, non-merchandise rows, or out-of-window rows. Calculate P95 and P99 across these 4,293 customer-level spend values with NumPy `percentile` using `method='linear'`: for zero-based sorted observations and quantile p, set `h=(N−1)×p`, `j=floor(h)`, and interpolate `x[j] + (h−j)×(x[j+1]−x[j])` (using `x[j]` when h is integral). This is NumPy's default linear method. The verified values are **£5,536.46** and **£16,668.93** respectively; the median is **£632.04**. Do not substitute a nearest-rank or database-specific percentile convention.

**K10 EIRE identification coverage check:** on in-window merchandise `Valid Sale` and `Cancellation` rows, sum signed `LineTotal` by customer identification status for EIRE. Unidentified revenue is **£12,350.88** (numerator); total EIRE net merchandise revenue including registered and unidentified customers is **£252,256.98** (denominator); the unidentified share is **4.90%** after rounding. Do not use a registered-only denominator or include adjustments, non-merchandise, or out-of-window rows.

## 2. Stage 4 analysis plan

| Analysis and business question | Required fields | Method | Expected output and Stage 1 links |
|---|---|---|---|
| **Scope and quality:** Does the warehouse still match the verified input contract? | All fact keys/flags, invoice/date fields, all dimension keys and attributes | Read-only schema, integrity and FK checks; assert expected counts, domains, date bounds, key joins, duplicate grain, and flag consistency. Profile null/sentinel values before analysis. | `input_validation.json`, `data_quality.csv`, schema/hash manifest; gates for all KPIs and downstream datasets. |
| **Revenue and cancellations:** How much gross and net merchandise revenue is observed, and how do cancellations affect it? | `LineTotal`, `TransactionType`, `InvoiceNo`, `Is_Merchandise`, `Is_In_Window`, `Is_Bulk_Pair` | Reproduce K1–K4 from signed lines and distinct invoice counts. Report gross valid sales, cancellation value, net revenue, invoice counts, monthly leakage, and labelled bulk sensitivity. Keep all-lines, merchandise, and ex-bulk denominators separate. | Revenue bridge, monthly tables/charts, cancellation profile; K1–K4. |
| **Time and season:** When does activity occur, and does the observed annual cycle vary by Stage 1 seasons? | `InvoiceTimestamp`, `DateKey`, `YearMonth`, `Season`, `DayName`, `HourOfDay`, `TransactionType`, `LineTotal` | Build a complete daily calendar spine from 2010-12-01 through 2011-11-30, independent of transaction dates, then left-join daily aggregates. Fill absent transaction/invoice counts and revenue measures with zero while preserving date attributes. Derive a complete weekly spine over the same interval (document week-start convention and partial first/last weeks), aggregate from the daily series, and retain zero-transaction days/weeks. `Dim_Date` contains only 305 transaction dates and is not a complete calendar. Produce one-year season summaries; make no extrapolation or recurring-seasonality claim. Use customer-level repeated-season test below only as a within-period exploratory test. | Complete daily/weekly series, monthly revenue/cancellation trends and season tables; K1–K3, K7. |
| **Product/category:** Which merchandise SKUs and categories contribute sales and cancellations? | `StockCode`, `Description`, `ProductCategory`, `ProductKey`, line measures and flags | Aggregate valid gross sales, cancellations, net revenue, valid invoices, units, and category breadth. Separate merchandise from fees. Keep zero-price audit rows outside paid-sale measures. | SKU/category rankings and category-by-season table; K1, K3, K8. |
| **Customer purchase and retention:** How do registered buyers vary in recency, frequency, value, and non-return? | `CustomerKey`, `IdentificationStatus`, `InvoiceNo`, `InvoiceTimestamp`, transaction/product fields, `CohortPeriod` | Create the RFM and non-return datasets below. Profile skew/outliers; retain negative net spend if cancellations exceed sales. Distinguish K5 valid-purchase frequency, K6 net spend, and K7's Dec–Aug/Sep–Nov cohort. | Customer profiles, distributions, cohort summary; K5–K7. |
| **Geography and concentration:** Which markets contribute revenue, and how concentrated is country revenue? | `Country`, `Region`, `Continent`, `MarketScope`, customer key, `LineTotal`, transaction and window flags | Report gross/net revenue and invoice counts by country and hierarchy. Keep `Unspecified` separate from international. Calculate top-1/top-3 registered shares over total country net revenue including unidentified activity. For the EIRE ID-coverage check, report unidentified £12,350.88 / total £252,256.98 = 4.90%, using in-window merchandise Valid Sale + Cancellation signed revenue for both numerator and denominator. | Country/region rollups, ID coverage and concentration tables; K9–K10. |
| **Basket composition:** What does a typical valid merchandise order contain? | `InvoiceNo`, canonical `StockCode`/`ProductKey`, `ProductCategory`, `Quantity`, `UnitPrice`, `LineTotal` | Build the invoice–SKU pairs below. Summarize SKU count, category breadth, units, and product/category co-occurrence descriptively. Do not mine or train association rules in Stage 4; that is Stage 5. | Basket-length and category-composition tables; K8. |
| **Registered vs unidentified:** How do observable invoice behaviors differ by customer-ID coverage? | `IdentificationStatus`, `CustomerKey`, invoice, geography, date, merchandise, quantity, price and line value | Compare invoice-level revenue, basket size, cancellation incidence, and market coverage descriptively. `CustomerKey=-1` combines many unknown people, so it is not one customer and must never enter customer-level RFM or retention calculations. | Side-by-side coverage table and caveated charts; K1, K9–K10. |
| **Trade-style vs individual-style proxy:** Are purchasing patterns associated with high-volume/broad-basket behavior? | Registered customer invoice quantities, distinct SKUs, invoice values, category breadth, cancellation behavior, and market shares | Build the continuous proxy below; compare proxy groups only on outcomes not used to define the proxy. Label all results behavioral, not known B2B/B2C. Report sensitivity to proxy cut points and bulk-pair treatment. | Proxy definition, cut-point table, group profiles and effect sizes; K5–K8, with K3/K10 context. |

## 3. Statistical testing plan

Tests are for prespecified, descriptive questions on this single observed year; they do not establish causality or recurring seasonality. Report effect sizes and confidence intervals with p-values. Use two-sided tests, state exclusions, and adjust related families of tests with Holm or Benjamini–Hochberg correction.

1. **Seasonal within-customer difference:** Null: registered customers' season-level valid merchandise purchase counts (zero-filled for seasons with no purchase) have the same distribution across Winter, Spring, Summer, Autumn. Use a Friedman repeated-measures test at customer level, followed only if warranted by paired Wilcoxon signed-rank comparisons with Holm correction; report Kendall's W. This is one observed seasonal cycle, not evidence of recurring seasonality.
2. **Non-return cohort feature differences:** Null: a prespecified Dec–Aug feature has the same customer-level distribution for the 1,448 non-returners and 1,866 returners. Use Mann–Whitney U, Cliff's delta, and bootstrap confidence intervals. For prespecified categorical features (for example dominant `MarketScope`), use chi-square when expected counts are adequate and Fisher's exact for sparse 2×2 tables. Correct across the feature family. These tests are exploratory and use only eligible cohort rows.
3. **Trade proxy association:** Compare customer-level outcomes not used to form the proxy (for example cancellation rate, category breadth, or international invoice share) across proxy groups using Mann–Whitney U and Cliff's delta; alternatively report Spearman association with the continuous score. Do not test basket size against a proxy defined from basket size and present it as independent evidence.
4. **Coverage-group comparison:** Do not perform a customer-level significance test for `Unidentified`. It is a pooled sentinel, not an independent customer. Show invoice-level distributions descriptively and clearly state that repeated registered customers and pooled unidentified invoices have different dependence structures.
5. **Revenue, category, and country summaries:** Treat the observed transactions as the descriptive population. Prioritize magnitudes, shares, rankings, and customer-cluster bootstrap intervals where uncertainty is useful; do not use line-level tests that treat repeated invoice/customer lines as independent observations.

## 4. Stage 5 handoff datasets

All CSVs use UTF-8, explicit units, one documented row grain, and surrogate `CustomerKey` only for joins. IDs and keys are never model predictors. `Unidentified` is retained in invoice/basket analyses but excluded from customer-level datasets. Dates are ISO `YYYY-MM-DD`; monetary fields are GBP.

### A. Customer RFM — `customer_rfm.csv`

**Grain and eligibility:** one row per registered `CustomerKey` with at least one in-window merchandise `Valid Sale` invoice. Expected 4,293 rows; unique key. Reference date is **2011-12-01** (the day after the closed KPI window). RFM features use the full 1 Dec 2010–30 Nov 2011 window.

| Column | Definition / unit |
|---|---|
| `CustomerKey` | Warehouse surrogate join key; excluded from modeling. |
| `ReferenceDate` | Constant `2011-12-01`. |
| `LastValidPurchaseDate`, `RecencyDays` | Latest date with a valid merchandise purchase; days from that date to ReferenceDate. Cancellations do not reset recency. |
| `FrequencyInvoices` | Distinct in-window merchandise `Valid Sale` invoice count. |
| `MonetaryNetGBP` | Signed `LineTotal` sum from in-window merchandise Valid Sale and Cancellation lines for the K6 eligibility population: 4,293 registered customers each with at least one valid in-window merchandise purchase invoice; preserves negative values. |
| `GrossSalesGBP`, `CancellationAbsGBP`, `CancellationInvoices`, `CancellationInvoiceRatePct` | Gross valid-sale total; absolute cancellation total; distinct invoices with merchandise Cancellation; cancellation invoices / valid purchase invoices × 100. |
| `CustomerAOV_GBP` | Gross merchandise Valid Sale revenue / distinct valid merchandise purchase invoices. |
| `MeanBasketSKUs`, `MedianBasketSKUs` | Mean and median distinct canonical SKUs per valid purchase invoice. |
| `CategoryBreadth` | Distinct merchandise categories bought on valid purchase invoices. |
| `ActiveMonths`, `ValidSalesUnits` | Distinct YearMonth with a valid purchase; sum of positive valid-sale quantity. |
| `DomesticInvoiceSharePct`, `InternationalInvoiceSharePct`, `UnspecifiedInvoiceSharePct` | Valid purchase invoice shares by `MarketScope`; sum to 100% subject to rounding. |
| `TradeMedianInvoiceUnits`, `TradeMedianBasketSKUs`, `TradeIntensityScore`, `TradeStyleProxy`, `TradeProxyRuleVersion` | Export the two raw components (customer median valid-invoice units and median distinct SKUs). For full-window descriptive RFM only, calculate their percentile ranks and mean score among eligible registered customers in the same full-window population; proxy flag is score ≥0.90, with 0.80/0.90 sensitivity. This is a behavioral proxy only. For any predictive/holdout use, do not export a full-population rank or cutoff as a predictor: fit percentile reference distributions and cutoffs on the training partition only, persist them, and apply those same fitted mappings to validation/holdout rows. |

For the proxy, persist the percentile reference population, computed cut points, and whether bulk-pair invoices are included. Default descriptive RFM features include all valid purchases; provide a clearly labelled sensitivity excluding `Is_Bulk_Pair=1` rather than silently removing them.

### B. Non-return prediction — `nonreturn_model.csv`

**Grain and eligibility:** one row per registered customer with at least one valid merchandise purchase invoice during **1 Dec 2010–31 Aug 2011**. Expected 3,314 rows; unique `CustomerKey`. Target period is **1 Sep–30 Nov 2011**. Expected target counts: 1,448 `target_nonreturn=1`; 1,866 `target_nonreturn=0`.

| Column group | Definition / unit |
|---|---|
| Identity/period metadata | `CustomerKey` (join only), `FeatureStart`, `FeatureEnd`, `LabelStart`, `LabelEnd`, `FeatureCutoffDate`; fixed dates stated above. |
| RFM features | `RecencyDaysAtCutoff`, `FrequencyInvoices_DecAug`, `GrossSalesGBP_DecAug`, `MonetaryNetGBP_DecAug`, `CancellationAbsGBP_DecAug`, `CancellationInvoiceRatePct_DecAug`; calculated exclusively from Dec–Aug. Recency uses 31 Aug 2011 as reference date. |
| Behavior/market features | `MeanBasketSKUs_DecAug`, `CategoryBreadth_DecAug`, `ActiveMonths_DecAug`, `ValidSalesUnits_DecAug`, Dec–Aug market-scope invoice shares, plus raw `MedianValidInvoiceUnits_DecAug` and `MedianBasketSKUs_DecAug` components. Do not place full-cohort percentile ranks, scores, or flags in the raw handoff predictors. Within each model split, fit percentile mappings and the proxy cutoff using training rows only, then apply those fixed mappings/cutoff to validation and holdout rows. Persist fitted references, tie handling, cutoff, and rule version as model artifacts. |
| Target | `target_nonreturn`: 1 if the customer has zero valid merchandise purchase invoices in Sep–Nov; 0 if at least one. Cancellations alone are not a return. Unit: binary. |

No Sep–Nov value, count, cancellation, geography, product, or customer-activity field may appear among predictors. Keep label-window metadata separate from predictor columns. Stage 5 should split by customer (one row per customer), stratify where appropriate, fix and record the random seed, fit imputation/scaling/feature selection and proxy percentile mappings/cutoffs only on training data, then apply them unchanged to validation/holdout data. Report class balance and a simple baseline. This is a single-cohort target, not permanent churn.

**Trade-proxy handoff rule:** the full-window RFM percentile score and flag are descriptive features for the eligible 4,293-customer RFM population only, not prediction inputs. The non-return file contains the raw Dec–Aug proxy components and no precomputed percentile ranks, score, or flag. Stage 5 must fit the percentile reference mappings and any score cutoff from training rows only, persist those fitted values, and apply them unchanged to validation and holdout rows.

### C. Basket transactions — `basket_invoice_sku.csv`

**Grain and eligibility:** one row per **in-window valid merchandise invoice × canonical StockCode** pair. Expected 492,911 pairs; unique (`InvoiceNo`, `StockCode`). Use `Is_In_Window=1`, `Is_Merchandise=1`, `TransactionType='Valid Sale'`, `Quantity>0`, and `UnitPrice>0`. Aggregate multiple fact lines for the same invoice/SKU pair; do not treat line duplicates as separate items.

| Column | Definition / unit |
|---|---|
| `InvoiceNo`, `InvoiceDate`, `YearMonth`, `Season` | Invoice join key and purchase date/time labels; not model features by themselves. |
| `CustomerKey`, `IdentificationStatus` | Surrogate customer and registered/unidentified marker; `-1` is allowed for basket analysis. |
| `Country`, `Region`, `Continent`, `MarketScope` | Invoice geography from `Dim_Geography`; retain `Unspecified` as its own value. |
| `ProductKey`, `StockCode`, `Description`, `ProductCategory` | Canonical product identity and mapped attributes from `Dim_Product`. |
| `PairQuantity` | Sum of positive valid-sale quantity for the invoice/SKU pair. |
| `PairGrossRevenueGBP` | Sum of valid-sale `LineTotal` for the pair. |
| `WeightedUnitPriceGBP` | `PairGrossRevenueGBP / PairQuantity`. |
| `PairFactLineCount` | Number of valid fact lines aggregated into the pair; QA field, not a basket multiplicity. |
| `IsBulkPair` | Existing flag, retained for labelled analysis/sensitivity. |

Zero-price candidates are retained in the Stage 2 audit outputs but excluded from this paid valid-sale basket file: 2,510 zero-price rows overall include 2,492 merchandise rows; 1,174 rows have positive quantity (1,156 merchandise and 18 non-merchandise). The separate 1,056-description figure applies to merchandise zero-price source rows and is not a line-level feature available in the warehouse. Verify no zero-price `Valid Sale` pair enters the output; do not reclassify warehouse rows in Stage 4. The invoice–SKU file is sufficient for Stage 5 Apriori/FP-Growth after conversion to one item set per invoice. No additional required dataset is proposed; category preference can be derived from the same pair file if Stage 5 later needs it.

## 5. Data quality, leakage controls, and reproducibility

- **Read-only source:** connect with Python `sqlite3` URI `file:<path>?mode=ro` and `PRAGMA query_only=ON`. Stage 4 must never call `build_warehouse.py`; that ETL deletes/rebuilds its database. Record the input database SHA256 and confirm it is unchanged after a run.
- **Input gates:** assert database integrity is `ok`, zero FK violations, expected table/column signatures and row counts, expected transaction/flag domains, `SalesKey` uniqueness, all foreign keys resolve, fact grain remains line-level, and joins do not multiply fact rows. Reconcile the 508,544 in-window merchandise scope and relevant Stage 1 KPI reference counts before producing outputs.
- **Missing values:** preserve `CustomerKey=-1` as Unidentified in line/invoice outputs; exclude it from registered customer and model datasets. Keep `ProductCategory`/description sentinels visible and report their counts. Do not impute keys, countries, descriptions, spend, or targets silently. Any feature imputation must be fitted on training data and separately manifested.
- **Duplicate handling:** do not deduplicate the warehouse again. Assert one fact row per `SalesKey`. Aggregate repeated lines to one basket invoice–SKU pair using sums; assert pair uniqueness after aggregation. Do not drop multiple same-SKU lines without aggregation.
- **Date and transaction filters:** make the primary interval half-open in code (`2010-12-01 <= date < 2011-12-01`) and cross-check `Is_In_Window=1`. K1–K10 filters remain as v3.1. RFM uses Valid Sale for recency/frequency and Valid Sale + Cancellation for net spend/cancellation features. Basket rows use Valid Sale only. Non-return predictors stop at 2011-08-31; target is Sep–Nov only.
- **Feature leakage:** maintain an explicit predictor allowlist. Target labels and label-period fields are written after feature aggregation and never joined into predictor calculations. Reject any predictor whose source timestamp exceeds 2011-08-31. Compute proxy thresholds, scaling, imputation, selection, and resampling on training data only. Do not use keys, invoice IDs, post-cutoff values, or target counts as predictors.
- **Reproducibility:** pin Python and package versions in a Stage 4 lock file; use `sqlite3` from the standard library and documented versions of pandas/NumPy/SciPy/Matplotlib as needed. Fix random seeds for bootstrap/permutation work. Record baseline version/status, DB hash, script/config hash, run timestamp, row counts, output hashes, and validation results in a run manifest.

## 6. Stage 4 implementation structure and outputs

The approved implementation uses the following layout:

```text
stage4_python_analytics/
  README.md
  pyproject.toml
  uv.lock
  stage4/
    __init__.py
    analysis.py
    reporting.py
    run.py
    stats.py
  tests/test_stage4.py
  outputs/
    validation/
    tables/
    figures/
    stage5_handoff/
      customer_rfm.csv
      nonreturn_model.csv
      basket_invoice_sku.csv
      data_dictionary.csv
      dataset_manifest.json
    run_manifest.json
```

Reproducible command: `uv run --locked python -m stage4.run --db "../Stage2_ETL_&Warehouse/gift_galore_dw.db" --out outputs`, followed by `uv run --locked python -m unittest discover -s tests -v`. The project uses the Python standard library only. The runner fails closed on schema, row-count, KPI, or leakage validation errors and writes outputs only under `stage4_python_analytics/outputs/`.

## 7. Acceptance criteria and Stage 5 handoff

Stage 4 is acceptable when: (1) read-only validation passes without changing the database hash; (2) K1–K10 and the v3.1 supplemental K3/K8 values reconcile at their published rounding precision (two decimal places, except one decimal place for K10 top-customer concentration shares); (3) each handoff file matches its specified row grain, eligibility, dates, and unique key; (4) the RFM file has 4,293 eligible customers, the non-return file has 3,314 customers with 1,448/1,866 labels, and the basket file has 492,911 unique invoice–SKU pairs; (5) all monetary/ratio/basket units, missingness, proxy rules, and feature windows are documented; (6) automated leakage checks prove no post-August data enters predictors; and (7) repeated runs on the same DB/config reproduce values, row counts, and output hashes (excluding manifest timestamp fields).

For Stage 5 RFM segmentation, retain and hand off the original `MonetaryNetGBP`, `GrossSalesGBP`, and `CancellationAbsGBP` unchanged for interpretation and audit. Create separate transformed modeling columns: a sign-preserving `sign(x) * log1p(abs(x))` candidate for signed net monetary value, and `log1p(x)` candidates for nonnegative gross sales, cancellation amount, frequency, and other strongly right-skewed nonnegative measures. Compare untransformed and transformed distributions, and use a documented scaler such as RobustScaler for skew/outlier-prone features or StandardScaler where appropriate; do not silently winsorize or clamp negative net values. Select and document the final feature transformations based on diagnostics. Fit every transformation and scaler on the training partition only, then apply the saved parameters to validation/holdout data. Preserve raw units alongside transformed features. For unsupervised clustering, define and record a reproducible train/validation protocol and fit preprocessing only on the designated training partition before evaluating stability.

The three datasets are sufficient for the proposed Stage 5 tasks: customer segmentation from RFM/behavior features, binary classification from the fixed non-return cohort, and association-rule mining from invoice–SKU baskets. Keys are join fields only. Preserve the target definition, proxy caveats, stage baseline status, dataset manifests, and validation reports with the handoff. Stage 5 must not interpret the trade proxy as true customer type or the one-period non-return label as permanent churn.

**Approval dependency:** Stage 1 v3.1 team/supervisor sign-off is still pending. Stage 4 design approval does not imply Stage 1 KPI sign-off; freeze no model features until the Stage 1 candidate is formally approved.
