# Stage 4 Analytical Results Summary

**Status:** Stage 4 analysis implemented; Stage 5 modeling and final handoff packaging have not started.
**Baseline:** Stage 1 v3.1 candidate; formal team/supervisor approval remains pending.
**Input:** Existing Stage 2 SQLite warehouse opened read-only. Runtime dependencies: Python standard library only.

## Scope and validation

- SQLite checks: integrity `['ok']`; foreign-key violations: 0.
- Fact rows: {'Adjustment': 2513, 'Cancellation': 9251, 'Valid Sale': 524877}; merchandise flag counts: {0: 2944, 1: 533697}; in-window merchandise lines: 508,544.
- Both database copies were SHA-256 `29a6844b446c16b5412aad07bcdbf23a8d2881639a06a6b2d59c693920b28b88` and passed the identical-copy check.
- Stage 5 handoff rows: customer RFM 4,293; non-return 3,314 (labels 1=1,448, 0=1,866); basket invoice-SKU 492,911.
- Output validation: **PASS**.

## KPI reconciliation

23/23 Stage 3 reconciliation checks match the v3.1 baseline at its published precision (two decimals, except one decimal for K10 top-customer shares).

| KPI | Recalculated value | Baseline | Status |
|---|---:|---:|---|
| K1 — Net merchandise revenue | 9,330,918.60 GBP | 9,330,918.60 | PASS |
| K2 — Credit-note rate | 17.33 Percent | 17.33 | PASS |
| K3_AllLines — All-lines leakage | 6.89 Percent | 6.89 | PASS |
| K3 — Merchandise leakage | 3.13 Percent | 3.13 | PASS |
| K4 — Average order value | 508.14 GBP/invoice | 508.14 | PASS |
| K5 — Registered repeat rate | 63.87 Percent | 63.87 | PASS |
| K6_Median — Registered customer net spend Median | 632.04 GBP/customer | 632.04 | PASS |
| K6_P95 — Registered customer net spend P95 | 5,536.46 GBP/customer | 5,536.46 | PASS |
| K6_P99 — Registered customer net spend P99 | 16,668.93 GBP/customer | 16,668.93 | PASS |
| K7 — Dec-Aug cohort non-return rate | 43.69 Percent | 43.69 | PASS |
| K8_Mean — Basket size mean | 26.00 SKUs/invoice | 26.00 | PASS |
| K8_Median — Basket size median | 15.00 SKUs/invoice | 15.00 | PASS |
| K8_UpTo5SKU — Invoices <=5 SKUs | 21.99 Percent | 21.99 | PASS |
| K8_SingleSKU — Single-SKU invoices | 7.61 Percent | 7.61 | PASS |
| K9 — International net revenue share | 15.47 Percent | 15.47 | PASS |
| K10_NL_Top1 — Market concentration / ID coverage | 98.3 Percent | 98.3 | PASS |
| K10_AU_Top1 — Market concentration / ID coverage | 90.3 Percent | 90.3 | PASS |
| K10_IE_Top3 — Market concentration / ID coverage | 95.1 Percent | 95.1 | PASS |
| K10_DE_Top1 — Market concentration / ID coverage | 7.4 Percent | 7.4 | PASS |
| K10_FR_Top1 — Market concentration / ID coverage | 10.6 Percent | 10.6 | PASS |
| K10_UK_Unid — Market concentration / ID coverage | 17.47 Percent | 17.47 | PASS |
| K10_IE_Unid — Market concentration / ID coverage | 4.90 Percent | 4.90 | PASS |
| K10_FR_Unid — Market concentration / ID coverage | 0.39 Percent | 0.39 | PASS |

Supplemental verified sensitivities: all-lines / merchandise / ex-bulk K3 = 6.89% / 3.13% / 2.35%; K8 invoices with ≤5 SKUs = 21.99%; single-SKU invoices = 7.61%. K6 uses N=4,293 and NumPy `method='linear'`: zero-based position `h=(N−1)×p`, `j=floor(h)`, then `x[j] + (h−j)×(x[j+1]−x[j])` (with the exact endpoint when h is integral). KPI reconciliation compares at the published decimal precision (two decimals, except one decimal for K10 top-customer shares), rather than applying a loose blanket tolerance.

## Descriptive findings

- Daily calendar spine: 365 dates, including 68 dates with no fact rows. Monday-based weekly series: 53 weeks; boundary weeks contain 5 and 3 in-window days.
- Eligible full-window buyers: 4,293; repeat buyers: 2,742.
- Valid merchandise invoices: 18,957; net merchandise revenue: £9,330,918.60; gross merchandise valid sales: £9,632,728.40.
- Negative net-spend reconciliation: 30 among 4,321 registered customers with any in-window merchandise sale/cancellation activity; 2 among the 4,293 K6-eligible RFM customers; 4 among the 3,314 Dec–Aug eligible non-return cohort customers. See `validation/negative_spend_population_reconciliation.csv` for the exact filters.
- EIRE unidentified net revenue is £12,350.88 of £252,256.98 total country net merchandise revenue (4.90%).
- Category, product, country, region, registered/unidentified coverage, daily/monthly/weekly/seasonal, and basket outputs are in `outputs/tables/`.

## Statistical questions and limitations

Tests use customer-level observations; they do not treat fact lines as independent. Friedman tests assess within-customer seasonal invoice counts. Follow-up paired Wilcoxon and independent Mann–Whitney tests use large-sample normal approximations with tie corrections; bootstrap percentile intervals are reported for effect sizes or paired median differences. Holm adjustments are applied within each family. Results are exploratory and describe this one observed year/cohort only; they do not establish causality or recurring seasonality.

| Family | Question | Test | Effect | Adjusted p |
|---|---|---|---:|---:|
| Seasonal within-customer | Do registered customers show different valid-purchase invoice counts across the four defined seasons? | Friedman repeated-measures chi-square; tie corrected | 0.0680141040310941 | 1.4546489009487761e-189 |
| Non-return exploratory | Does pre-cutoff Recency (days) differ between non-returners and returners? | Mann-Whitney U; tie-corrected normal approximation | 0.3684173905834562 | 7.361450093481037e-74 |
| Non-return exploratory | Does pre-cutoff Valid invoices differ between non-returners and returners? | Mann-Whitney U; tie-corrected normal approximation | -0.4463431839311198 | 8.149455605401984e-117 |
| Non-return exploratory | Does pre-cutoff Net spend GBP differ between non-returners and returners? | Mann-Whitney U; tie-corrected normal approximation | -0.43631493785270586 | 9.176461916127376e-103 |
| Non-return exploratory | Does pre-cutoff Active months differ between non-returners and returners? | Mann-Whitney U; tie-corrected normal approximation | -0.4514983153020317 | 4.3025652216739626e-122 |
| Non-return exploratory | Does pre-cutoff Mean basket SKUs differ between non-returners and returners? | Mann-Whitney U; tie-corrected normal approximation | -0.14728227721423792 | 3.250253845391427e-13 |
| Trade proxy association | Does full-window Cancellation invoice rate differ by high behavioral-proxy flag? | Mann-Whitney U; tie-corrected normal approximation | 0.08009815677831375 | 0.018762907073448902 |
| Trade proxy association | Does full-window International invoice share differ by high behavioral-proxy flag? | Mann-Whitney U; tie-corrected normal approximation | 0.2024159921510915 | 8.742106284412656e-23 |

## Figures

- `outputs/figures/basket_size_buckets.svg`
- `outputs/figures/monthly_merchandise_cancellations.svg`
- `outputs/figures/monthly_net_merchandise_revenue.svg`
- `outputs/figures/nonreturn_cohort_counts.svg`
- `outputs/figures/top_categories_net_revenue.svg`
- `outputs/figures/top_countries_net_revenue.svg`

## Data governance and limitations

- `CustomerKey=-1` is pooled Unidentified activity and is never treated as a single customer in RFM/retention analyses.
- Monetary values are retained in raw GBP fields. No RFM transformation or scaler is fitted in Stage 4; Stage 5 must fit any transformation/scaling on training data and apply it unchanged to holdout data.
- Trade-proxy components are exported raw for the Dec–Aug prediction cohort. The full-window RFM percentile score is descriptive only. Stage 5 must fit percentile mappings/cutoffs on training rows only.
- Product descriptions are modal dimension labels; source-line description counts cannot be reconstructed from the warehouse.
- No COGS, margin, marketing, payment, customer-address, or ground-truth B2B/B2C attributes exist. Findings are observational.
- Zero-price valid-sale baskets are excluded as specified; warehouse transaction classes are not redefined.

## Reproduction

From `stage4_python_analytics/` run:

```powershell
uv run python -m stage4.run --db "../Stage2_ETL_&Warehouse/gift_galore_dw.db" --out outputs
uv run python -m unittest discover -s tests -v
```

No Stage 5 modeling, ZIP packaging, or warehouse mutation is performed.
