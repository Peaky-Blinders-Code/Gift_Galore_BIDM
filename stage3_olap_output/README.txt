GIFT-GALORE BIDM - STAGE 3 OLAP PACKAGE (DOCUMENTATION RELEASE v2.2)

Baseline: Stage 1 v3.1 is the current authoritative candidate incorporating the v3.0 baseline with documented corrections; team approval remains pending.
Warehouse: Stage 2 SQLite Star Schema v2.1. The warehouse database and architecture are unchanged.

Deliverables
- stage3_olap_queries.sql: 9 standalone SQLite statements covering the OLAP outputs, K10, and supplemental K3/K8 measures.
- stage3_olap_queries.py: reproducible SQL/Python pipeline, 23 KPI checks, five charts, tables, and Stage3_OLAP_Report.pdf.
- Stage3_OLAP_Report.pdf: SQLite ROLAP rationale, KPI reconciliation and definitions, K10 concentration, OLAP tables, charts, and findings.
- tables/: 9 CSVs (7 OLAP outputs, KPI reconciliation, and K10 concentration). The 23-row KPI reconciliation includes formula, numerator, denominator, population/scope, and unit evidence columns. Distribution rows identify empirical statistics and population N rather than inventing ratio numerators.
- charts/: 5 PNGs at 300 DPI.
- QA_Validation.txt: required-file, chart-DPI, scope, sensitivity, and KPI status checks.

Run from this folder with the required Python packages available:
  uv run --with reportlab --with pandas --with numpy --with matplotlib --with pillow python stage3_olap_queries.py --db gift_galore_dw.db --out .

Scope and metric definitions
- Primary revenue scope: Is_In_Window = 1; valid net revenue includes Is_Merchandise = 1 and TransactionType in ('Valid Sale', 'Cancellation'). Adjustment rows are excluded.
- K3 all-lines: absolute in-window cancellation value across merchandise and non-merchandise codes divided by gross in-window valid-sale value across all codes; adjustments excluded. Baseline 6.89%.
- K3 merchandise: absolute in-window merchandise cancellation value divided by gross valid merchandise sales value. Baseline 3.13%.
- K3 ex-bulk merchandise: same formula with Is_Bulk_Pair = 0 in numerator and denominator. Baseline 2.35%.
- K4 AOV: gross valid merchandise sales revenue divided by distinct valid merchandise sales invoices. Baseline GBP 508.14; GBP 504.09 ex-bulk.
- K8 <=5-SKU share: 4,168 valid merchandise invoices with at most 5 distinct SKUs divided by 18,957 valid merchandise invoices = 21.99%.
- K8 single-SKU share: 1,442 single-SKU valid merchandise invoices divided by 18,957 valid merchandise invoices = 7.61%.
- K5/K6 eligible registered buyers: 4,293 customers with at least one valid merchandise sales invoice in-window. K7 is a separate Dec-Aug cohort with Sep-Nov return labels.
- K5 repeat: 2,742 of those 4,293 registered customers have at least two distinct valid in-window merchandise purchase invoices = 63.87%.
- Zero-price gate: 1,174 positive-quantity zero-price rows overall (1,156 merchandise and 18 non-merchandise). The separate 1,056-description count is among all 2,492 merchandise zero-price rows.

The original 20 K1-K10 reconciliation checks are retained. Three supplemental checks cover all-lines K3, K8 <=5-SKU share, and K8 single-SKU share. All 23 values reconcile against the Stage 1 candidate baselines.

Architecture
SQLite ROLAP is used over the Stage 2 relational Star Schema. Queries execute directly in SQLite. Roll-ups use GROUP BY with UNION ALL because SQLite has no native ROLLUP/CUBE; pivots use conditional aggregation. No cube or new server is introduced.
