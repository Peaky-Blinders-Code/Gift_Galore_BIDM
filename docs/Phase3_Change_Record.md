# Phase 3 Change Record — 6 December 2026

Scope: targeted reconciliation of Stages 1–3. The authoritative SQLite databases, schema, Stage 4, and final ZIP were not modified or created.

## Pre-change backup

`backups/Phase3_Prechange_2026-12-06/` contains pre-edit copies of the Stage 1 Markdown/PDF, Stage 2 documentation and change log, and Stage 3 source, SQL, QA, report, tables, and charts.

## Files updated

- `docs/Stage_01_Business_Problem_and_Context.md`
- `docs/Phase3_Change_Record.md`
- `Gift_Galore_BIDM_Stage_1_Final.pdf`
- `Stage 2 Summary & Team Handoff Guide.pdf`
- `Stage2_ETL_&Warehouse/Stage 2 Summary & Team Handoff Guide.pdf`
- `Stage2_ETL_&Warehouse/Stage 2 - Data Warehouse Architecture, Star Schema & ETL Documentation.pdf`
- `Stage2_ETL_&Warehouse/D14_Change_Log.csv`
- `stage3_olap_output/README.txt`
- `stage3_olap_output/stage3_olap_queries.py`
- `stage3_olap_output/stage3_olap_queries.sql`
- `stage3_olap_output/QA_Validation.txt`
- `stage3_olap_output/Stage3_OLAP_Report.pdf`
- `stage3_olap_output/tables/01_olap_rollup_geography.csv` through `09_olap_k10_market_concentration.csv`
- `stage3_olap_output/charts/01_monthly_revenue_and_return_trend.png` through `05_bulk_pair_sensitivity_comparison.png`

All Stage 3 generator outputs were regenerated from the existing database.

## Reconciliation changes

- Established Stage 1 v3.0 (4 December 2026) as the baseline candidate and issued synchronized v3.1 wording; the earlier conflicting unversioned Markdown is superseded. Team approval fields remain pending.
- Clarified K4 as gross valid merchandise sales revenue divided by distinct valid merchandise sales invoices; baseline £508.14.
- Clarified zero-price positive-quantity rows: 1,174 overall, 1,156 merchandise, 18 non-merchandise.
- Added Stage 3 evidence for all-lines K3 (6.89%), merchandise K3 (3.13%), ex-bulk K3 (2.35%), K8 <=5-SKU share (21.99%; 4,168/18,957), and single-SKU share (7.61%; 1,442/18,957).
- Added D15–D18 entries to the Stage 2 change log; all Stage 1 approval-dependent rows remain pending.

## Verification

- Stage 2 ETL was run against a disposable copy in the system temporary directory. It reproduced 536,641 rows, 9,251 cancellation rows, 2,510 zero-price rows, 1,174 positive-quantity zero-price rows overall, 2,944 non-merchandise rows, and the Stage 1 K1–K10 baseline.
- Stage 3 generator ran against the project Stage 3 database and exported 23 KPI reconciliation checks, all Reconciled.
- Stage 2 and Stage 3 database SHA256 remained identical: `29a6844b446c16b5412aad07bcdbf23a8d2881639a06a6b2d59c693920b28b88`.

## Phase 3.2 acceptance closure — 6 December 2026

Pre-edit copies of all files touched in this phase are in `backups/Phase3_2_Prechange_2026-12-06/`.

- Clarified that Stage 1 v3.1 is the current authoritative candidate, incorporating the v3.0 baseline with documented corrections. The Markdown is the detailed KPI contract and the PDF is its paired sign-off copy; team/supervisor approval remains pending.
- Expanded K5 in both Stage 1 documents: 4,293 eligible registered customers, 2,742 repeat buyers, and a 63.87% rate. Corrected the PDF zero-price description-count scope to 1,056 of the 2,492 merchandise zero-price rows; the positive-quantity scope remains 1,174 overall (1,156 merchandise, 18 non-merchandise).
- Verified 12 D14 data entries and corrected the legacy count in both Stage 2 handoff PDF copies.
- Extended the Stage 3 23-row KPI CSV with Formula_Definition, Numerator, Denominator, Population_Scope, and Unit. Distribution metrics use empirical-statistic definitions and population N. The Stage 3 report includes the corresponding evidence ledger; README and QA log describe and validate it.
- Regenerated the Stage 3 report, KPI CSV, and QA log from the existing database in a temporary output folder; only those affected outputs were copied back.
- Read-only regression executed all 9 Stage 3 SQL statements. Stage 2 and Stage 3 databases remain identical and unchanged (SHA256 `29a6844b446c16b5412aad07bcdbf23a8d2881639a06a6b2d59c693920b28b88`). No Stage 4 implementation or ZIP was created.
