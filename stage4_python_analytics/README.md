# Stage 4 — Python Analytical Investigation

This package implements the approved Stage 4 design against the existing Stage 2 SQLite warehouse. It opens the database in read-only/query-only mode and writes deliverables only under `outputs/`. It does not rebuild the warehouse, redefine Stages 1–3, train Stage 5 models, or create a handoff ZIP.

The Stage 1 v3.1 contract remains the current candidate baseline; formal team/supervisor approval is pending. The full design contract is at `../docs/Stage_04_Analytical_Design_and_Data_Contract.md`.

## Reproducible run

Python 3.11+ is required; runtime code uses only the Python standard library. SQLite is accessed through `sqlite3`. No package download is needed.

From this folder:

```powershell
uv run --locked python -m stage4.run --db "../Stage2_ETL_&Warehouse/gift_galore_dw.db" --out outputs
uv run --locked python -m unittest discover -s tests -v
```

The pipeline checks `PRAGMA integrity_check`, foreign keys, expected schema/table and row counts, flags, date window, customer eligibility and core dimensions before analysis. It records SHA-256 hashes for both existing database copies and protected Stage 1–3 files, verifies the copies match, and checks them again after the run. A failed input or output gate stops the run.

## Analysis completed

- Recalculated the 23 Stage 3 K1–K10 reconciliation rows and supplemental measures from SQLite, with formulas, numerators/denominators, population scope, units, and baseline status.
- Reconciliation status compares values at the published precision: two decimals for all metrics except one decimal for K10 top-customer concentration shares. The CSV records precision and increment; no broad slack tolerance is used.
- Built revenue/cancellation bridges, monthly and seasonal views, product/category rankings, country/region summaries, registered/unidentified coverage, basket distributions, and a complete 365-day calendar spine.
- Built 53 Monday-start weeks from the complete daily spine, preserving zero-activity dates and explicitly including partial boundary weeks.
- Ran the approved one-year within-customer seasonal comparison (Friedman, tie-corrected chi-square), paired Wilcoxon follow-ups with Holm adjustment, Dec–Aug non-return feature comparisons (Mann–Whitney, Cliff's delta and bootstrap interval), and full-window trade-proxy association tests on outcomes not used in the proxy.
- Exported the three Stage 5 datasets, a field-level data dictionary, validation evidence, run manifest, results summary, and six SVG figures.

The statistical tests use documented large-sample normal/chi-square approximations implemented in `stage4/stats.py`, not SciPy. They are exploratory descriptive tests for one observed year/cohort and do not establish causality or recurring seasonality. Effect sizes and seeded bootstrap percentile intervals are reported. Holm correction is applied within each stated family.

## Stage 5 datasets

| File | Row grain | Expected rows | Key |
|---|---|---:|---|
| `outputs/stage5_handoff/customer_rfm.csv` | One registered eligible customer | 4,293 | `CustomerKey` |
| `outputs/stage5_handoff/nonreturn_model.csv` | One Dec–Aug active registered customer | 3,314 | `CustomerKey` |
| `outputs/stage5_handoff/basket_invoice_sku.csv` | One paid valid merchandise invoice × canonical StockCode | 492,911 | (`InvoiceNo`, `StockCode`) |

The non-return predictors stop on 2011-08-31. The target covers 2011-09-01 through 2011-11-30; a valid merchandise purchase is required to count as a return. The non-return CSV exports raw Dec–Aug proxy components only, without full-cohort ranks, proxy score, or flag. Fit percentile references, score cutoff, imputation, and scaling only on Stage 5 training rows, and apply saved parameters to holdout rows. The descriptive full-window proxy in RFM is not a prediction feature.

K6 customer spend uses the 4,293-customer eligible registered population and NumPy `method='linear'` percentile position `h=(N−1)×p`, with linear interpolation between the neighboring sorted values. The validation output separately reconciles negative net-spend counts for all registered in-window merchandise sale/cancellation customers, K6-eligible RFM customers, and the Dec–Aug non-return feature cohort; these have different eligibility populations.

Original monetary measures stay in GBP and are preserved unchanged. Stage 4 fits no model transformations. Stage 5 may evaluate `sign(x) * log1p(abs(x))` for signed net monetary value and `log1p(x)` for nonnegative right-skewed measures, then a documented RobustScaler or StandardScaler. Select from diagnostics; fit transformations/scalers on training data only, retain raw columns, and do not silently winsorize or clamp negatives.

## Output map

- `outputs/validation/`: source integrity/schema/row count checks, protected-input hashes, and output acceptance results.
- `outputs/tables/`: KPI reconciliation, calendar/month/season series, geographic/product/customer coverage, basket distributions, and statistical tests.
- `outputs/figures/`: SVG time, category, geography, basket, and cohort charts.
- `outputs/stage5_handoff/`: the three CSV datasets and field-level `data_dictionary.csv`.
- `outputs/RESULTS_SUMMARY.md`: human-readable findings, baseline reconciliation, statistical caveats, and figure links.
- `outputs/run_manifest.json`: environment, hashes, row counts, test counts, and output hashes.

No external COGS, margins, marketing, payment, customer-address, or ground-truth business-customer fields are available. Modal product descriptions are labels only. Unidentified (`CustomerKey=-1`) is pooled activity, not a single customer.
