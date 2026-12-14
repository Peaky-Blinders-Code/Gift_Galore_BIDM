<div align="center">

# 🎁 Gift Galore

### A Business Intelligence & Data Mining Framework for Retention, Revenue Leakage and Market Concentration

*End-to-end BIDM project on the Gift-Galore online giftware retailer: governed KPIs → star-schema warehouse → OLAP → statistics → data mining → dashboards → business recommendations.*

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-ROLAP%20Star%20Schema-003B57?logo=sqlite&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-K--Means%20%7C%20LogReg-F7931E?logo=scikitlearn&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-6%20Pages-FF4B4B?logo=streamlit&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-5%20Pages-F2C811?logo=powerbi&logoColor=black)
![Status](https://img.shields.io/badge/Status-Course%20Project-blue)

</div>

---

## 📑 Table of Contents

1. [Overview](#-overview)
2. [Business Questions](#-business-questions)
3. [Key Findings](#-key-findings)
4. [Project Architecture](#-project-architecture)
5. [Dataset & Lineage](#-dataset--lineage)
6. [Governance: KPI Contract & Business Rules](#-governance-kpi-contract--business-rules)
7. [Stage-by-Stage Summary](#-stage-by-stage-summary)
8. [Data Warehouse Design](#-data-warehouse-design)
9. [Data Mining Results](#-data-mining-results)
10. [Dashboards](#-dashboards)
11. [Strategic Recommendations](#-strategic-recommendations)
12. [Repository Structure](#-repository-structure)
13. [Getting Started](#-getting-started)
14. [Limitations & Analytical Integrity](#-limitations--analytical-integrity)
15. [Tech Stack](#-tech-stack)
16. [Team & Acknowledgements](#-team--acknowledgements)
17. [License](#-license)

---

## 🔎 Overview

**Gift Galore** is a course project for *Business Intelligence & Data Mining (BIDM)*, Faculty of Commerce, Management Information Systems (MIS) Department.

The case organisation, **Gift-Galore**, is a **fictional** UK-based online giftware retailer. The project uses the public **UCI Online Retail** transaction dataset as the data source and follows a seven-stage, governance-first pipeline:

```
Business Problem → Warehouse & ETL → OLAP → EDA & Statistics → Data Mining → Dashboards → Insights & Recommendations
     Stage 1           Stage 2        Stage 3      Stage 4          Stage 5        Stage 6            Stage 7
```

> **Note:** Gift-Galore is a project scenario. It is not a claim about the real owner of the data.

| | |
|---|---|
| **Observation window** | 1 December 2010 – 30 November 2011 (partial December 2011 excluded) |
| **Retained fact rows** | 536,641 (after removing 5,268 exact duplicates) |
| **Valid merchandise invoices** | 18,957 |
| **Registered customers analysed** | 4,293 |
| **KPI contract** | 10 KPIs (K1–K10) and 14 governance rules (D1–D14) |
| **KPI reconciliation** | 23 / 23 checks matched exactly against the warehouse |

---

## ❓ Business Questions

| ID | Question |
|----|----------|
| **Q1** | Which international markets show broad-based revenue, and which depend on only a few registered customers? |
| **Q2** | How much merchandise revenue is reversed through cancellations and credit notes, and where? |
| **Q3** | How do customers repeat, who stops returning, and which products are bought together? |

---

## 📊 Key Findings

| Area | Finding |
|------|---------|
| **Revenue** | Net merchandise revenue **£9,330,918.60** (gross £9,632,728.40); AOV **£508.14** |
| **Customer value** | The *High-value Frequent Active* segment is **28.74%** of clustered customers but holds **79.34%** of their net value |
| **Revenue leakage** | **3.13%** merchandise leakage (2.35% excluding the bulk pair), though the credit-note rate by invoice count is **17.33%** |
| **Return-rate spikes** | January 2011 (13.65%) is mainly one bulk reversal pair (£77,183.60); April 2011 (6.46%) is mainly one credit note, `C550456` (−£22,998.40) |
| **International** | Only **15.47%** of eligible revenue. Netherlands (top-1 customer 98.3%) and Australia (90.3%) rely on about nine registered customers each. Germany (7.4%) and France (10.6%) are the broad-based markets |
| **Non-return** | **43.69%** of Dec–Aug active customers made no purchase in Sep–Nov. Logistic Regression predicts this with **ROC-AUC 0.7564** |
| **Basket behaviour** | Purchases are dominated by *set completion* inside a product line, not cross-category cross-sell (median conditional enrichment **1.036**) |
| **Seasonality (descriptive)** | Autumn is the highest-revenue season (£3.50M net, about 37.5%) in the observed year. This is not evidence of recurring seasonality |

---

## 🏗 Project Architecture

```mermaid
flowchart LR
    A[UCI Online Retail<br/>541,909 raw rows] --> B[7-Step ETL<br/>Rules D1–D14]
    B --> C[(SQLite ROLAP<br/>Star Schema)]
    C --> D[OLAP<br/>5 operations]
    C --> E[Python EDA<br/>+ Non-parametric tests]
    C --> F[Data Mining<br/>K-Means · Logistic Reg. · FP-Growth]
    D --> G[Streamlit<br/>6 pages]
    E --> G
    F --> G
    C --> H[Power BI<br/>5 pages]
    F --> H
    G --> I[Insights I1–I9<br/>Recommendations R1–R9]
    H --> I
```

---

## 🗄 Dataset & Lineage

| Audit item | Result |
|------------|--------|
| Source | UCI Online Retail (public transaction dataset) |
| Raw size | 541,909 rows × 8 columns |
| Exact duplicates removed | 5,268 → **536,641** retained rows |
| Missing `CustomerID` | 135,080 raw rows (24.93%), mapped to `CustomerKey = -1` (*Unidentified*) |
| Country values | 38 distinct values including "Unspecified" (not 38 confirmed countries) |
| Invoice identifiers | 25,900 distinct, of which 3,836 are `C`-prefixed |
| Transaction classes | Valid Sale **524,877** · Cancellation **9,251** · Adjustment **2,513** |
| Non-merchandise rows | 2,944 (`POST`, `DOT`, `M`, `BANK CHARGES`, `AMAZONFEE`, etc.) |
| Zero-price rows | 2,510 (2,492 merchandise, 18 non-merchandise) |

---

## 📐 Governance: KPI Contract & Business Rules

### KPI Contract (verified baselines)

| KPI | Definition (summary) | Baseline |
|-----|----------------------|----------|
| **K1** | Net Merchandise Revenue | **£9,330,918.60** |
| **K2** | Credit-Note Rate (invoice count based) | **17.33%** (3,285 / 18,957) |
| **K3** | Revenue Leakage Rate (value based) | **3.13%** · 2.35% ex-bulk · 6.89% all lines |
| **K4** | Average Order Value | **£508.14** (£504.09 ex-bulk) |
| **K5** | Customer Repeat Rate | **63.87%** (2,742 / 4,293) |
| **K6** | Observed Customer Value (median / P95 / P99) | **£632.04 / £5,536.46 / £16,668.93** |
| **K7** | Autumn Non-Return Rate (one-period proxy) | **43.69%** (1,448 / 3,314) |
| **K8** | Basket Size (distinct SKUs per invoice) | Mean **26.00** · Median **15** |
| **K9** | International Revenue Share | **15.47%** |
| **K10** | Market Concentration (top-1 / top-3 share) | NL **98.3%** · AU **90.3%** · EIRE top-3 **95.1%** · DE **7.4%** · FR **10.6%** |

### Governance Rules (D1–D14), highlights

| Rule | Summary |
|------|---------|
| **D2** | Remove only exact duplicates (all source columns) |
| **D3** | `C`-prefixed invoice = Cancellation; `A`-prefixed, quantity ≤ 0 or price ≤ 0 = Adjustment; the rest = Valid Sale |
| **D5** | Missing `CustomerID` → `CustomerKey = -1`: kept in revenue metrics, excluded from customer-level, RFM and non-return metrics |
| **D6** | Analysis window 1 Dec 2010 – 30 Nov 2011 |
| **D8** | Non-return proxy: Dec–Aug features, Sep–Nov label, 31 Aug cutoff |
| **D9** | Bulk reversal pairs flagged for sensitivity analysis only (never silently deleted) |
| **D12** | No cost data: no profit, margin, ROI or shipping-savings claims |
| **D13** | SQLite ROLAP star schema; roll-ups simulated with `GROUP BY` + `UNION ALL` |
| **D14** | Every definition change is logged with rationale, impact, approver and version |

**Mandatory filter for all downstream analysis:**

```sql
WHERE Is_In_Window = 1 AND Is_Merchandise = 1
-- Net revenue (K1):   TransactionType IN ('Valid Sale', 'Cancellation')
-- Gross / orders / repeat / baskets: TransactionType = 'Valid Sale'
-- Ex-bulk sensitivity only: AND Is_Bulk_Pair = 0
```

---

## 🧭 Stage-by-Stage Summary

### Stage 1: Business Problem, Stakeholders & KPI Contract
Defines the three analytical questions, stakeholder needs (Sales & Marketing, Operations, Executive, MIS Governance), the dataset audit, the KPI contract (K1–K10), governance rules (D1–D14), the zero-price audit gate and the project scope.

### Stage 2: Data Warehouse & ETL
Builds the SQLite star schema through a **seven-step ETL**: de-duplication, text/SKU standardisation, transaction classification, merchandise filtering, window and bulk flags, customer and geography keys, and calendar/cohort tags. All three acceptance gates passed with **zero foreign-key violations**.

### Stage 3: OLAP Operations
Nine SQL queries cover the five OLAP operations, all reconciled to the KPI baseline.

| Operation | What it shows |
|-----------|---------------|
| **Roll-Up** | Country → Region → Continent → MarketScope; Month → Season → Year. Domestic 84.53% / International 15.47% |
| **Drill-Down** | Season → Day → Hour. Orders peak Tue–Thu, 10:00–15:00; Wednesday 12:00 is the single peak (580+ invoices); **zero Saturday activity** |
| **Slice** | Registered vs Unidentified buyers: AOV £466.64 vs **£1,057.65** |
| **Dice** | International markets × Autumn/Winter × top-5 categories |
| **Pivot** | Category × Season (Seasonal & Party is 50.49% autumn-weighted); Dec–Aug cohort return status |

### Stage 4: Exploratory & Statistical Analysis
Rank-based tests were used because the data are skewed and heavy-tailed.

| Test | Result |
|------|--------|
| **Friedman** | Significant (p ≈ 1.45 × 10⁻¹⁸⁹) but small effect size (0.068) |
| **Mann–Whitney U** (returners vs non-returners) | Recency +0.368 · Frequency −0.446 · Monetary −0.436 · ActiveMonths −0.451 · Median basket −0.147 |

### Stage 5: Data Mining
Three complementary techniques at three different units of analysis (see [Data Mining Results](#-data-mining-results)).

### Stage 6: Interactive Dashboards
A six-page Streamlit + Plotly application and a five-page Power BI report, both reconciled to the same governed KPIs.

### Stage 7: Insights & Recommendations
Nine evidence-backed insights (I1–I9), an evidence-to-insight traceability matrix, nine recommendations (R1–R9), an implementation roadmap and a demo walkthrough script.

---

## 🧱 Data Warehouse Design

A single invoice-line fact table surrounded by four conformed dimensions (`gift_galore_dw.db`).

```mermaid
erDiagram
    Fact_Sales }o--|| Dim_Date : DateKey
    Fact_Sales }o--|| Dim_Customer : CustomerKey
    Fact_Sales }o--|| Dim_Product : ProductKey
    Fact_Sales }o--|| Dim_Geography : CountryKey
```

| Table | Rows | Role |
|-------|------|------|
| **Fact_Sales** | 536,641 | One de-duplicated invoice line; signed `Quantity`, `UnitPrice`, `LineTotal`; degenerate `InvoiceNo`; flags `TransactionType`, `Is_Merchandise`, `Is_In_Window`, `Is_Bulk_Pair` |
| **Dim_Date** | 305 active days | Year → Quarter → Season → Month → Day; `CohortPeriod` |
| **Dim_Customer** | 4,373 | `IdentificationStatus` → `CustomerID`; key `-1` = Unidentified |
| **Dim_Product** | 3,958 | `Is_Merchandise` → `ProductCategory` (15 merchandise categories) → `StockCode` |
| **Dim_Geography** | 38 | `MarketScope` → Continent → Region → Country |

---

## 🤖 Data Mining Results

### 1. Customer Segmentation: K-Means on RFM (K = 3)

Features: `RecencyDays`, `Frequency (log1p)`, `Monetary (signed log1p)`, scaled with `StandardScaler`. 4,293 customers; 72 configurations compared; K = 3 was best on all three internal indices among K = 2–10.

| Metric | Value |
|--------|-------|
| Validation Silhouette | 0.4146 |
| Davies–Bouldin (lower is better) | 0.8359 |
| Calinski–Harabasz | 3,270.49 |
| Stability ARI (bulk sensitivity / scaling) | 0.9992 / 0.9812 |

| Segment | Customers | Share | Median recency | Median frequency | Net value share |
|---------|-----------|-------|----------------|------------------|-----------------|
| **High-value Frequent Active** | 1,234 | 28.74% | 17 days | 7 invoices | **79.34%** |
| **Regular / Moderate-value Active** | 2,052 | 47.80% | 42 days | 2 invoices | 15.96% |
| **Long-lapsed / Low-frequency** | 1,007 | 23.46% | 245 days | 1 invoice | 4.71% |

### 2. Classification: Autumn Non-Return Prediction

Leakage-safe workflow: 15 numeric predictors from Dec–Aug only, stratified customer-level split, scaler fitted inside the pipeline.

| Model | ROC-AUC | PR-AUC | F1 | Accuracy | Recall |
|-------|---------|--------|----|----------|--------|
| **Logistic Regression** | **0.7564** | **0.6661** | **0.6645** | **69.08%** | **70.00%** |
| Random Forest | 0.7180 | 0.6032 | 0.6084 | 64.86% | 62.41% |
| HistGradientBoosting | 0.6954 | 0.5760 | 0.6121 | 64.25% | 64.48% |
| Baseline (Dummy) | 0.5000 | 0.4374 | 0.0000 | 56.26% | 0.00% |

**Confusion matrix (663 test customers):** TN = 255 · FP = 118 · FN = 87 · TP = 203.
**Top features (permutation importance):** `ActiveMonths_DecAug` (0.0904), `RecencyDaysAtCutoff` (0.0174), `MedianBasketSKUs_DecAug` (0.0135).

### 3. Association Rules: FP-Growth (1% support)

| Rule family (stable) | Strict (conf ≥ 0.50, lift > 1) | Strong (conf ≥ 0.70, lift > 5) |
|----------------------|-------------------------------|--------------------------------|
| Pairwise rules | 242 | **56** |
| Three-item rules | 532 | **156** |

About two-thirds of strong rules link variants of the **same product line**, so they indicate **set completion** rather than cross-category cross-sell.

---

## 📈 Dashboards

### Streamlit + Plotly (6 pages)

| Page | Purpose |
|------|---------|
| **P1 Executive Overview** | KPI cards, monthly trend, season split, top countries, RFM donut |
| **P2 Sales Analytics** | Trends, cancellation analysis, category revenue, AOV, day-of-week |
| **P3 Customer Analytics** | K5–K7, segmentation, one-time vs repeat, Registered vs Unidentified |
| **P4 Product & Basket** | Category and product rankings, basket size (K8), category diversity |
| **P5 Market Analytics** | Geography, domestic vs international, K10 concentration table |
| **P6 Data Mining Insights** | Model comparison, confusion matrix, feature importance, association rules |

Eight global filters: Date Range, Year, Month, Country, Product Category, Transaction Type, Customer Identification, Season.

> ⚠️ RFM and data-mining outputs on P1, P3 and P6 are **static Stage 5 reference outputs** and do not respond to sidebar filters.

### Power BI (5 pages)

Executive overview · Sales & Returns · Customer Analytics · Basket & Products · Data Mining.

### Display conventions

- **Gross vs net:** some Streamlit season/category charts show gross valid sales (autumn £3,583,751), while KPI cards, Stage 3/4 and Power BI show net (autumn £3,500,165.50).
- **Cancellation unit:** cancellation views count **3,285 distinct in-window merchandise credit-note invoices**, not cancellation lines.

<!--
### Screenshots
Add images under docs/images/ and uncomment:

![Executive Overview](docs/images/streamlit_p1_executive_overview.png)
![Customer Analytics](docs/images/streamlit_p3_customer_analytics.png)
![Power BI](docs/images/powerbi_executive_overview.png)
-->

---

## 🎯 Strategic Recommendations

> All targets are **assumptions**, not measured values, and need a baseline and calibration before any commitment. No recommendation refers to profit, margin or ROI (Rule D12).

| Rec | Action | Linked insight |
|-----|--------|----------------|
| **R1** | Tiered retention: priority service for the High-value segment, controlled re-activation pilot for the Long-lapsed segment | I1 |
| **R2** | Forward-looking, time-split deployment of the non-return model | I2 |
| **R3** | Align stock, resources and campaigns to the autumn peak | I3 |
| **R4** | Monthly leakage monitoring that separates bulk events; capture cancellation reasons | I4 |
| **R5** | Encourage an early second order after first purchase | I5 |
| **R6** | Review concentration risk in Netherlands / Australia / EIRE | I6 |
| **R7** | Prioritise stock for Kitchen & Dining and Home Décor; prepare Seasonal & Party for autumn | I7 |
| **R8** | Within-line "complete the set" bundles | I8 |
| **R9** | Customer-ID capture as a testable data-governance initiative | I9 |

**Roadmap:** *Quick wins* → R1, R3, R4, R7, R8 · *Long-term* → R2, R5, R6, R9.

---

## 📂 Repository Structure

```
GiftLens_BIDM/
├── 01_data/                # Raw (UCI Online Retail) and cleaned data
├── 02_warehouse/           # gift_galore_dw.db, schema_ddl.sql, ETL scripts, D14_Change_Log.csv
├── 03_olap/                # stage3_olap_queries.sql and output tables
├── 04_eda_stats/           # EDA and non-parametric test notebooks / scripts
├── 05_data_mining/         # K-Means, non-return classification, FP-Growth
├── 06_dashboards/
│   ├── streamlit_app/      # app.py, utils.py, pages/1–6
│   └── powerbi/            # Power BI report (.pbix)
├── 07_insights/            # Insights, recommendations, traceability matrix
├── reports/                # Final report (.docx) and figures
├── requirements.txt
├── .gitignore
└── README.md
```

> Adjust folder names to match your actual layout.

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- Microsoft Power BI Desktop (only to open the `.pbix` report)

### Installation

```bash
git clone https://github.com/<your-username>/GiftLens_BIDM.git
cd GiftLens_BIDM

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

### Run the Streamlit dashboard

```bash
cd 06_dashboards/streamlit_app
streamlit run app.py
```

### Query the warehouse

```bash
sqlite3 02_warehouse/gift_galore_dw.db
sqlite> PRAGMA foreign_keys = ON;
sqlite> .read 03_olap/stage3_olap_queries.sql
```

### Reproduce the data mining stage

Run the scripts / notebooks in `05_data_mining/` in this order: clustering → classification → association rules. Outputs are written to the stage output folders consumed by the dashboards.

### Open Power BI

Open the `.pbix` file in `06_dashboards/powerbi/` with Power BI Desktop. It reads the CSV exports (or the SQLite database through ODBC) of the warehouse.

---

## ⚖️ Limitations & Analytical Integrity

All findings describe the **12-month window 1 Dec 2010 – 30 Nov 2011** and are descriptive, diagnostic or predictive within the observed data only.

- **No causality:** cancellations, non-return and association rules are correlational.
- **No financial claims (D12):** there is no unit cost, marketing spend or return-reason field, so no profit, margin, campaign ROI or shipping-savings claims are made.
- **One year only:** one autumn does not establish recurring seasonality (D7).
- **Non-return is a proxy (D8):** a one-period indicator, not confirmed churn.
- **Model limits:** the silhouette of 0.4146 is a selection metric (the validation split was also used for model selection); the classifier was trained on a single cohort and compared on the same test split; association stability was tested on four variants of the same data.
- **Category quality:** keyword-based product categories are inconsistent for some families, so association results are read within product lines.
- **Identification gap:** unidentified buyers (UK: 17.47% of country revenue) distort customer-level indicators.
- **Governance status:** Stage 1 v3.1 and the RFM model are *final candidates pending formal approval*.

---

## 🛠 Tech Stack

| Layer | Tools |
|-------|-------|
| **Data warehouse** | SQLite (ROLAP star schema), SQL |
| **Data processing & EDA** | Python, pandas, NumPy, SciPy |
| **Data mining** | scikit-learn (K-Means, Logistic Regression, Random Forest, HistGradientBoosting), FP-Growth |
| **Dashboards** | Streamlit, Plotly, Microsoft Power BI |
| **Documentation** | Markdown, Word |

---

## 👥 Team & Acknowledgements

**Team:** Peaky Blinders Code

| # | Team Member |
|---|-------------|
| 1 | Mohamed Essam Mohamed Ibrahim |
| 2 | Jassmin Moustafa Mohamed Ali |
| 3 | Rowan Elsayed Mahdy Elsayed |
| 4 | Mohamed Ahmed Almaz |
| 5 | Mark Mina Sidhom Farid |
| 6 | Hasnaa Islam Fawzy Abdelaal |
| 7 | Yousef Mostafa Mahmoud Ibrahim |
| 8 | Menna Allah Ashraf Ahmed Mohamed Hassan |
| 9 | Aliaa Mohamed Ali Hamed |
| 10 | Mohamed Saad Abady Hamed |
| 11 | Malek Osama Mohamed Mahmoud |

| | |
|---|---|
| **Supervisor** | _Prof. Ghada Elkhayat_ |
| **Institution** | Faculty of Commerce, Management Information Systems (MIS) Department |
| **Course** | Business Intelligence & Data Mining (BIDM) |

**Data source:** [UCI Machine Learning Repository: Online Retail dataset](https://archive.ics.uci.edu/dataset/352/online+retail).

---

## 📄 License

This project is released for academic and educational purposes. Add a license of your choice (for example, MIT) in a `LICENSE` file.

<div align="center">

⭐ *If you find this project useful, consider giving it a star.*

</div>
