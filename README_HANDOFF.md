# Gift-Galore BIDM — Stages 1–5 Independent Review & Team Handoff Package
**Purpose:** Consolidated working handoff covering Stages 1–4 review materials and current Stage 5 Data Mining implementation. This is not a completed final submission for all seven stages.
**Baseline:** Stage 1 v3.1 candidate dated 6 December 2026. Formal team/supervisor KPI approval remains pending.

## Business context and objective

Gift-Galore is a fictional UK giftware retailer used to analyse the public UCI Online Retail data. The project examines merchandise revenue/reversals, repeat buying and retention, basket composition, product/category performance, and geographic markets. Findings are descriptive and do not establish causality, profitability, or campaign impact.

The source workbook contains 541,909 rows and 8 fields. Exact duplicate removal retains 536,641 records. The KPI window is 1 December 2010–30 November 2011; partial December 2011 is excluded from primary KPIs.

## Current authority and rules

docs/Stage_01_Business_Problem_and_Context.md is the detailed KPI contract; stage1/Gift_Galore_BIDM_Stage_1_Final.pdf is its paired v3.1 candidate PDF. Version 3.1 incorporates the v3.0 baseline with documented corrections and supersedes earlier conflicting versions. Approval remains pending.

All currency is GBP. Merchandise uses Is_Merchandise. C-prefixed invoices are cancellations; otherwise A-prefixed invoices, nonpositive quantities, or nonpositive prices are adjustments. Adjustments are excluded from sales and basket denominators. Valid sales and cancellations make signed net merchandise revenue. CustomerKey=-1 is pooled unidentified activity: included in market revenue, excluded from registered-customer metrics. Zero-price positive-quantity lines are adjustments and excluded from paid-sales baskets. Full rules are in Stage 1 and Stage 2 documentation.

## Folder guide

- docs/: Stage 1 contract, approved Stage 4 design/data contract, Stage 3.2 change record.
- stage1/: paired Stage 1 v3.1 candidate PDF.
- online+retail/: supplied source workbook.
- Stage2_ETL_&Warehouse/: ETL, schema DDL, authoritative SQLite database, fact/dimension exports, zero-price audits, D14 change log, Stage 2 PDFs.
- stage3_olap_output/: identical database copy, nine OLAP queries, generator, outputs, QA, README and report.
- stage4_python_analytics/: source/tests, locked environment, analysis outputs, Stage 5 datasets, data dictionary, manifest and validation.
- Stage5_Data_Mining/: 01_RFM_Clustering (complete), 02_Nonreturn_Classification (complete), 03_Association_Rules (complete), Documentation/Stage5_Unified_Report.md (unified Stage 5 report), requirements.txt. Run scripts in numeric order within each folder. 03_rfm_contract_review.py reads Stage2_ETL_&Warehouse/gift_galore_dw.db from the package root, so keep the folder layout.
- reference/: supplied requirements summary.
- MARKDOWN_AUDIT.csv: every Markdown/README file inspected, including excluded historical backup documents.
- FILE_MANIFEST.csv: archive paths, classifications, sizes and SHA-256.

## Database and reproduction

Authoritative database: Stage2_ETL_&Warehouse/gift_galore_dw.db. Stage 3's copy is byte-identical; both SHA-256 values are 29a6844b446c16b5412aad07bcdbf23a8d2881639a06a6b2d59c693920b28b88. Existing Stage 4 validation reports SQLite integrity ok and zero foreign-key violations; Stage 4 opens the database read-only.

Use Python 3.11+ and uv. From stage4_python_analytics/ run:

    uv run --locked python -m stage4.run --db "../Stage2_ETL_&Warehouse/gift_galore_dw.db" --out outputs
    uv run --locked python -m unittest discover -s tests -v

Stage 4 runtime uses Python standard library. Stage 2 rebuild requires numpy, pandas, and an Excel reader such as openpyxl. Stage 3 regeneration additionally requires reportlab, matplotlib and pillow. Follow included stage READMEs. Rebuild Stage 2 only in a disposable extracted copy because it writes the warehouse and CSVs.

## Stage 5 datasets

Files are in stage4_python_analytics/outputs/stage5_handoff/. The data dictionary has one row per physical column: 66 unique dataset-column pairs.

| Dataset | Grain and rows | Purpose/restrictions |
|---|---|---|
| customer_rfm.csv | One K6-eligible registered customer; 4,293 | Full-window descriptive RFM, 1 Dec 2010–30 Nov 2011. MonetaryNetGBP is signed net merchandise spend. Full-window trade proxy is descriptive only. |
| nonreturn_model.csv | One eligible Dec–Aug registered customer; 3,314 | Raw predictors use 1 Dec 2010–31 Aug 2011; target is 1 Sep–30 Nov 2011; return requires a valid merchandise purchase. Fit mappings, cutoffs, imputation and scaling on training rows only, then apply unchanged to holdout. |
| basket_invoice_sku.csv | One paid valid merchandise invoice × canonical StockCode; 492,911 | Basket/co-occurrence input with category and available market fields. Adjustment/zero-price rows are excluded. |

RFM eligibility requires at least one valid in-window merchandise purchase invoice. Non-return is a distinct cohort/time scope. Do not leak target-period fields into predictors.

## K1–K10 baselines

All use the Stage 1 window, filters and definitions. Detailed formulas/scopes/numerators/denominators are in Stage 1 and Stage 3 evidence.

| KPI | Baseline |
|---|---:|
| K1 Net merchandise revenue | £9,330,918.60 |
| K2 C-prefixed merchandise cancellation invoices / valid merchandise sales invoices | 17.33% (3,285/18,957) |
| K3 Absolute cancellations / gross valid sales | 6.89% all-lines; 3.13% merchandise; 2.35% ex-bulk merchandise |
| K4 Gross valid merchandise sales / distinct valid merchandise sales invoices | £508.14 |
| K5 Eligible registered repeat buyers / eligible registered buyers | 63.87% (2,742/4,293) |
| K6 Eligible buyers’ in-window cumulative signed net merchandise spend | Median £632.04; P95 £5,536.46; P99 £16,668.93. NumPy linear interpolation, position (N−1)×p. |
| K7 Dec–Aug cohort without Sep–Nov valid purchase / eligible cohort | 43.69% (1,448/3,314); one-period non-return proxy |
| K8 Distinct merchandise SKUs per valid merchandise invoice | Mean 26; median 15; ≤5 SKUs 21.99%; single SKU 7.61% |
| K9 International net merchandise revenue / all markets excluding Unspecified | 15.47% |
| K10 Customer concentration / unidentified revenue | Unidentified: UK 17.47%, EIRE 4.90%, France 0.39%. Top concentration: NL 98.3%, AU 90.3%, EIRE 95.1%, DE 7.4%, FR 10.6%. |

Stage 4 compares at published precision: two decimals except K10 top-customer shares at one decimal.

## Stage 4 findings and limits

Verified: 365 calendar dates (68 with no fact rows), 53 Monday-based weeks including partial boundaries, 18,957 valid merchandise invoices, gross valid-sale merchandise revenue £9,632,728.40, net revenue £9,330,918.60. EIRE unidentified revenue is £12,350.88 / £252,256.98 = 4.90%. Full descriptive tables and exploratory tests are included in the results summary.

The work covers one observed year/cohort. Tests use customer-level observations and documented large-sample approximations; results are observational, not causal. No COGS, margin, marketing, payment, customer address, or ground-truth B2B/B2C fields exist. Trade-style is a behavioural proxy. Stage 4 acceptance is not declared. Stage 5 implementation has started; current workstream status is documented below.


## Stage 5 — Data Mining: Current Status (10 December 2026)

Stage 5 contains three planned workstreams: RFM Clustering,
Association Rule Mining, and Non-return Classification.

### RFM Clustering — Assigned Workstream Completed

- Input: customer_rfm.csv; 4,293 eligible registered customers.
- 72 K-Means experiment configurations were evaluated.
- Selected candidate: K-Means, Core RFM, StandardScaler, K=3.
- Selected validation silhouette: 0.414622.
- Customer assignments: 4,293; unique keys: 4,293.
- Training/validation split: 3,434 / 859.
- Model/scaler compatibility and saved-assignment reproduction checks passed.
- All 4,293 saved assignments were reproduced with zero mismatches.
- Final package: Stage5_Data_Mining/01_RFM_Clustering/rfm_final_deliverables/
  containing model artifacts, data, evaluation, figures, evidence, reports,
  and reproducibility scripts.

Supplementary algorithm comparison:
08_rfm_algorithm_comparison.py compares K-Means with Agglomerative (Ward),
Gaussian Mixture and DBSCAN on the same Core-RFM StandardScaler features and
the same train/validation split (outputs: 01_RFM_Clustering/algorithm_comparison_outputs/).
K-Means was retained: it is essentially tied with Ward on validation silhouette,
better than Ward on Davies-Bouldin and Calinski-Harabasz, better than Gaussian
Mixture on all three metrics, and DBSCAN produced no balanced partition at any
tested setting. Ward has no predict(); its validation labels use the nearest
training centroid.

Important validation caveat:
The same 859-customer validation partition was used to compare
the 72 configurations and select the candidate. Its silhouette
is a model-selection metric, not an untouched final test estimate.
No independent external or later-period validation was conducted.

Approval status:
The K=3 candidate was selected based on comparative experiments and
internal clustering metrics. Formal Stage 1 v3.1 approval remains
pending, so the segmentation is not yet a formally approved final model.

### Association Rule Mining — Assigned Workstream Completed

- Input: basket_invoice_sku.csv; 492,911 invoice-SKU rows,
  18,957 transactions, and 3,796 distinct StockCodes.
- FP-Growth was used to mine frequent itemsets.
- Pairwise and three-item analyses used maximum itemset lengths
  of 2 and 3.
- Minimum support settings: 0.5%, 1.0%, and 1.5%.
- Main reporting support: 1.0%.

Project-defined rule thresholds:
- Strict: confidence >= 0.50 and lift > 1.00.
- Strong: confidence >= 0.70 and lift > 5.00.

Final stable-rule counts at 1.0% support:
- Pairwise strict: 242.
- Pairwise strong: 56.
- Three-item strict: 532.
- Three-item strong: 156.
- Strong stable two-item antecedent to one-item consequent rules: 148.
- Of these, 100 had at least 10 percentage points incremental confidence.

Stability means the rule appeared and passed the applicable
support-count, confidence, and lift thresholds in all four
sensitivity populations. These are variants of the same observed
transaction set, not independent out-of-sample validation.

No direct runtime benchmark against Apriori was conducted.
Association rules describe co-occurrence, not causality or
proven promotional effectiveness.

Product categories (Stage 2 keyword classification) are inconsistent for some
product families (e.g. Poppy's Playhouse Bedroom = Toys & Games, Kitchen =
Kitchen & Dining). 8 of the 10 strong pairwise rules that span two categories
link items of the same product family. Do not read them as cross-category
cross-sell.

Export integrity: 16_validate_final_rule_exports.py checks the exported rule
files (row counts, thresholds, duplicates, stability flags). It checks export
integrity, not the correctness of the mining itself.

Final package:
Stage5_Data_Mining/03_Association_Rules/association_final_deliverables/

### Non-return Classification — Workstream Completed

- Input: stage4_python_analytics/outputs/stage5_handoff/nonreturn_model.csv;
  3,314 eligible customers (1,448 non-return, 1,866 return).
- Predictors: 15 numeric features from 1 December 2010 through 31 August 2011.
  MedianBasketSKUs_Raw_DecAug was removed because it is identical to
  MedianBasketSKUs_DecAug.
- Stratified 80/20 train/test split (2,651 / 663), seed 42; StandardScaler is
  fitted on training data only inside the Logistic Regression pipeline.
- Models: Logistic Regression, Random Forest, HistGradientBoosting and a
  majority-class baseline.
- Best model: Logistic Regression — ROC-AUC 0.7564, PR-AUC 0.6661,
  F1 0.6645, accuracy 0.6908, precision 0.6324, recall 0.7000.
  Confusion matrix [[255, 118], [87, 203]]. Majority-class baseline:
  accuracy 0.5626, ROC-AUC 0.5000.
- Package: Stage5_Data_Mining/02_Nonreturn_Classification/ (scripts 01-04,
  processed_data, outputs). Run 01_data_exploration.py from the package root;
  scripts 02-04 run from any location.
- Metrics were reproduced in an independent rebuild during review.

Caveat: the models were compared on the same test split that gives the final
metrics, default hyperparameters were used, and no external validation was
conducted. Non-return is a one-period proxy, not permanent churn.

### Stage 5 Integration and Documentation — Completed

The three workstreams are integrated in one report:
Stage5_Data_Mining/Documentation/Stage5_Unified_Report.md. It includes the
technique justification, methodology, evaluation metrics, results and
limitations of each technique.

Stage 5 is a working handoff, not a completed final submission
for all seven project stages. Formal Stage 1 v3.1 approval, Stage 6,
Stage 7, and the final team-wide approval/submission remain separate
project requirements.

## Package Scope and Exclusions

Current Stage 1–5 working materials, datasets, scripts, outputs,
and documentation are included in this handoff.

The .venv directory is intentionally excluded from this clean
handoff because virtual environments are machine-specific.

Python 3.14 is required. To recreate the environment from the
project root, run:

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\Stage5_Data_Mining\requirements.txt

If PowerShell blocks environment activation, run:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

FILE_MANIFEST.csv and MARKDOWN_AUDIT.csv cover Stages 1-4 (plus the stage5_handoff datasets);
Stage 5 working files are not listed in them.

Historical pre-change backups and obsolete drafts remain excluded
where documented. MARKDOWN_AUDIT.csv records the reviewed Markdown
documents and their dispositions.

The Non-return Classification workstream and the consolidated Stage 5
report are included in this handoff.