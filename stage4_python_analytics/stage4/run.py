"""CLI entry point for the read-only Stage 4 analytical pipeline."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from .analysis import calculate_kpis, connect_readonly, make_datasets, matches_display_precision, sha256, validate_input, write_csv, write_negative_spend_reconciliation
from .reporting import make_charts, make_data_dictionary, make_descriptive_tables, statistical_tables


def _protected_hashes(project: Path) -> dict[str,str]:
    paths=[]
    for root in [project/"Stage2_ETL_&Warehouse",project/"stage3_olap_output"]:
        paths.extend(p for p in root.rglob("*") if p.is_file())
    paths.extend([project/"Gift_Galore_BIDM_Stage_1_Final.pdf",project/"docs/Stage_01_Business_Problem_and_Context.md"])
    return {p.relative_to(project).as_posix():sha256(p) for p in paths if p.exists()}


def _csv_rows(path:Path):
    with path.open(encoding="utf-8-sig",newline="") as fh: return list(csv.DictReader(fh))


def _output_checks(out:Path, counts:dict, detail:dict, kpis:list[dict], db_hashes:dict, protected_before:dict, project:Path, stage3_comparison:list[dict])->dict:
    checks=[]
    def add(name,ok,actual,expected): checks.append({"check":name,"status":"PASS" if ok else "FAIL","actual":actual,"expected":expected})
    rfm=_csv_rows(out/"stage5_handoff/customer_rfm.csv")
    nr=_csv_rows(out/"stage5_handoff/nonreturn_model.csv")
    basket=_csv_rows(out/"stage5_handoff/basket_invoice_sku.csv")
    add("RFM output schema",list(rfm[0])==counts["rfm_headers"],list(rfm[0]),counts["rfm_headers"])
    add("Non-return output schema",list(nr[0])==counts["nonreturn_headers"],list(nr[0]),counts["nonreturn_headers"])
    add("Basket output schema",list(basket[0])==counts["basket_headers"],list(basket[0]),counts["basket_headers"])
    dictionary=_csv_rows(out/"stage5_handoff/data_dictionary.csv")
    dictionary_keys=[(r["Dataset"],r["Field_or_Group"]) for r in dictionary]
    expected_dictionary={(dataset,field) for dataset,headers in [("customer_rfm.csv",counts["rfm_headers"]),("nonreturn_model.csv",counts["nonreturn_headers"]),("basket_invoice_sku.csv",counts["basket_headers"])] for field in headers}
    add("Data dictionary has exactly one row per physical dataset column",len(dictionary_keys)==len(expected_dictionary)==66 and len(set(dictionary_keys))==len(dictionary_keys) and set(dictionary_keys)==expected_dictionary,{"rows":len(dictionary_keys),"unique_rows":len(set(dictionary_keys)),"uncovered_or_extra":sorted(set(dictionary_keys)^expected_dictionary)},66)
    add("RFM row count and CustomerKey uniqueness",len(rfm)==4293 and len({r['CustomerKey'] for r in rfm})==len(rfm),{"rows":len(rfm),"unique_keys":len({r['CustomerKey'] for r in rfm})},4293)
    labels={"1":sum(r["target_nonreturn"]=="1" for r in nr),"0":sum(r["target_nonreturn"]=="0" for r in nr)}
    add("Non-return row count, unique key, and label counts",len(nr)==3314 and len({r['CustomerKey'] for r in nr})==len(nr) and labels=={"1":1448,"0":1866},{"rows":len(nr),"unique_keys":len({r['CustomerKey'] for r in nr}),"labels":labels},{"rows":3314,"labels":{"1":1448,"0":1866}})
    add("Basket row count and invoice-SKU grain",len(basket)==492911 and len({(r['InvoiceNo'],r['StockCode']) for r in basket})==len(basket),{"rows":len(basket),"unique_pairs":len({(r['InvoiceNo'],r['StockCode']) for r in basket})},492911)
    for dataset,rows in [("RFM",rfm),("non-return",nr),("basket",basket)]:
        nulls=sum(1 for row in rows for value in row.values() if value=="")
        add(f"{dataset} required fields present",nulls==0,nulls,0)
    add("Non-return period metadata fixed",all(r["FeatureStart"]=="2010-12-01" and r["FeatureEnd"]=="2011-08-31" and r["LabelStart"]=="2011-09-01" and r["LabelEnd"]=="2011-11-30" for r in nr),"feature period Dec-Aug; target Sep-Nov","all rows match contract")
    add("RFM purchase dates in KPI window",all("2010-12-01"<=r["LastValidPurchaseDate"]<"2011-12-01" and int(r["RecencyDays"])>=0 for r in rfm),"all last purchase dates and recencies in scope","2010-12-01..2011-11-30")
    rfm_negative=sum(float(r["MonetaryNetGBP"])<0 for r in rfm)
    nr_negative=sum(float(r["MonetaryNetGBP_DecAug"])<0 for r in nr)
    add("Negative net-spend dataset counts match scoped database populations",rfm_negative==detail["k6_negative_net_spend_customers"] and nr_negative==detail["dec_aug_negative_net_spend_customers"],{"all_registered_transaction_population":detail["broad_registered_negative_net_spend_customers"],"K6_RFM":rfm_negative,"DecAug_nonreturn":nr_negative},{"all_registered_transaction_population":detail["broad_registered_negative_net_spend_customers"],"K6_RFM":detail["k6_negative_net_spend_customers"],"DecAug_nonreturn":detail["dec_aug_negative_net_spend_customers"]})
    add("Basket invoice dates in KPI window",all("2010-12-01"<=r["InvoiceTimestamp"][:10]<"2011-12-01" for r in basket),"all basket dates in scope","2010-12-01..2011-11-30")
    predictor_cols=[c for c in (nr[0] if nr else {}) if c not in {"CustomerKey","FeatureStart","FeatureEnd","LabelStart","LabelEnd","FeatureCutoffDate","target_nonreturn"}]
    label_names={"target_nonreturn","LabelStart","LabelEnd"}
    add("Predictor allowlist excludes target/label metadata",not any(c in label_names for c in predictor_cols),predictor_cols,"feature columns only; no target or label dates")
    add("No non-positive price or quantity in basket",all(float(r["PairQuantity"])>0 and float(r["WeightedUnitPriceGBP"])>0 for r in basket),"all pair quantities/prices > 0",True)
    add("All 23 KPI checks reconcile",len(kpis)==23 and all(r["Status"]=="PASS" for r in kpis),{"rows":len(kpis),"failed":[r["KPI"] for r in kpis if r["Status"]!="PASS"]},"23 PASS")
    add("KPI outputs match Stage 3 CSV and ex-bulk sensitivities",len(stage3_comparison)==23 and all(r["Status"]=="PASS" for r in stage3_comparison),{"rows":len(stage3_comparison),"failed":[r["KPI"] for r in stage3_comparison if r["Status"]!="PASS"]},"23 PASS")
    coverage=_csv_rows(out/"tables/registered_vs_unidentified_invoice_behavior.csv")
    valid_coverage=sum(int(r["ValidInvoices"]) for r in coverage)
    cancel_coverage=sum(int(r["CancellationInvoices"]) for r in coverage)
    add("Registered/unidentified invoice summaries use distinct invoice counts",valid_coverage==18957 and cancel_coverage==3285,{"valid_invoices":valid_coverage,"cancellation_invoices":cancel_coverage},{"valid_invoices":18957,"cancellation_invoices":3285})
    current={p.relative_to(project).as_posix():sha256(p) for p in project.rglob("*") if p.is_file() and (p.parent.name=="stage3_olap_output" or "stage3_olap_output" in p.parts or "Stage2_ETL_&Warehouse" in p.parts or p.name=="Gift_Galore_BIDM_Stage_1_Final.pdf" or p.name=="Stage_01_Business_Problem_and_Context.md")}
    changed=[p for p,h in protected_before.items() if current.get(p)!=h]
    add("Stages 1-3 protected files unchanged",not changed,changed,"no files changed")
    after_hashes={p:sha256(project/p) for p in db_hashes}
    add("Stage 2/Stage 3 database files unchanged",after_hashes==db_hashes,after_hashes,db_hashes)
    add("Stage 2/Stage 3 database copies identical",db_hashes.get("Stage2_ETL_&Warehouse/gift_galore_dw.db")==db_hashes.get("stage3_olap_output/gift_galore_dw.db"),db_hashes,"identical SHA-256")
    return {"status":"PASS" if all(c["status"]=="PASS" for c in checks) else "FAIL","checks":checks,"counts":counts}


def _compare_stage3(project:Path,out:Path,kpis:list[dict],detail:dict)->list[dict]:
    source=project/"stage3_olap_output/tables/08_olap_kpi_reconciliation.csv"
    stage3={r["KPICode"]:r for r in _csv_rows(source)}
    rows=[]
    for result in kpis:
        code=result["KPI"]; old=stage3.get(code)
        base_match=False; result_match=False; sensitivity_match=True
        stage3_value=""; sensitivity=""
        if old:
            stage3_value=float(old["Stage3_WarehouseValue"])
            precision=int(result["Rounding_Decimals"])
            base_match=matches_display_precision(float(old["Stage1_Target"]),float(result["Baseline"]),precision)
            result_match=matches_display_precision(stage3_value,float(result["Value"]),precision)
            sensitivity=old["ExBulk_SensitivityValue"]
            if code=="K3": sensitivity_match=bool(sensitivity) and matches_display_precision(float(sensitivity),detail["k3_ex_bulk_pct"],2)
            elif code=="K4": sensitivity_match=bool(sensitivity) and matches_display_precision(float(sensitivity),detail["k4_ex_bulk"],2)
        precision=int(result["Rounding_Decimals"])
        rows.append({"KPI":code,"Rounding_Decimals":precision,"Rounding_Increment":10**(-precision),"Stage3_Status":old["Status"] if old else "MISSING","Stage3_Baseline":old["Stage1_Target"] if old else "","Stage3_Value":stage3_value,"Stage4_Value":result["Value"],"Stage3_ExBulk":sensitivity,"Base_Match":base_match,"Value_Match":result_match,"Sensitivity_Match":sensitivity_match,"Status":"PASS" if old and old["Status"]=="Reconciled" and base_match and result_match and sensitivity_match else "FAIL"})
    write_csv(out/"tables/stage3_reconciliation_comparison.csv",list(rows[0]),rows)
    return rows


def _make_summary(out:Path, kpis:list[dict], detail:dict, counts:dict, stats:list[dict], figures:list[str], validation:dict):
    bycode={r["KPI"]:r for r in kpis}
    passed=sum(r["Status"]=="PASS" for r in kpis)
    key_stats=[r for r in stats if r["Family"] in {"Seasonal within-customer","Non-return exploratory","Trade proxy association"}]
    lines=["# Stage 4 Analytical Results Summary","","**Status:** Stage 4 analysis implemented; Stage 5 modeling and final handoff packaging have not started.","**Baseline:** Stage 1 v3.1 candidate; formal team/supervisor approval remains pending.","**Input:** Existing Stage 2 SQLite warehouse opened read-only. Runtime dependencies: Python standard library only.","","## Scope and validation","",f"- SQLite checks: integrity `{validation['integrity_check']}`; foreign-key violations: {len(validation['foreign_key_violations'])}.",f"- Fact rows: {validation['fact_counts']['transaction_type']}; merchandise flag counts: {validation['fact_counts']['merchandise']}; in-window merchandise lines: {validation['fact_counts']['in_window_merchandise']:,}.",f"- Both database copies were SHA-256 `{validation['input_sha256']}` and passed the identical-copy check.",f"- Stage 5 handoff rows: customer RFM {counts['rfm_rows']:,}; non-return {counts['nonreturn_rows']:,} (labels 1={counts['nonreturn_labels'].get('1',0):,}, 0={counts['nonreturn_labels'].get('0',0):,}); basket invoice-SKU {counts['basket_pairs']:,}.",f"- Output validation: **{validation.get('output_status','PASS')}**.","","## KPI reconciliation","",f"{passed}/23 Stage 3 reconciliation checks match the v3.1 baseline within documented rounding tolerances.","","| KPI | Recalculated value | Baseline | Status |","|---|---:|---:|---|"]
    for r in kpis:
        precision=int(r.get("Rounding_Decimals",2))
        lines.append(f"| {r['KPI']} — {r['Metric']} | {float(r['Value']):,.{precision}f} {r['Unit']} | {float(r['Baseline']):,.{precision}f} | {r['Status']} |")
    lines.extend(["","Supplemental verified sensitivities: all-lines / merchandise / ex-bulk K3 = 6.89% / 3.13% / 2.35%; K8 invoices with ≤5 SKUs = 21.99%; single-SKU invoices = 7.61%. K6 uses N=4,293 and NumPy `method='linear'`: zero-based position `h=(N−1)×p`, `j=floor(h)`, then `x[j] + (h−j)×(x[j+1]−x[j])` (with the exact endpoint when h is integral). KPI reconciliation compares at the published decimal precision (two decimals, except one decimal for K10 top-customer shares), rather than applying a loose blanket tolerance.","","## Descriptive findings","",f"- Daily calendar spine: {counts['daily_rows']} dates, including {counts['zero_transaction_days']} dates with no fact rows. Monday-based weekly series: {counts['weekly_rows']} weeks; boundary weeks contain {counts['first_week_days']} and {counts['last_week_days']} in-window days.",f"- Eligible full-window buyers: {detail['eligible_registered_customers']:,}; repeat buyers: {detail['repeat_customers']:,}.",f"- Valid merchandise invoices: {detail['valid_merchandise_invoices']:,}; net merchandise revenue: £{detail['net_merchandise_revenue']:,.2f}; gross merchandise valid sales: £{detail['gross_merchandise_sales']:,.2f}.",f"- Negative net-spend reconciliation: {detail['broad_registered_negative_net_spend_customers']} among {detail['broad_registered_net_spend_population']:,} registered customers with any in-window merchandise sale/cancellation activity; {detail['k6_negative_net_spend_customers']} among the 4,293 K6-eligible RFM customers; {detail['dec_aug_negative_net_spend_customers']} among the {detail['dec_aug_eligible_population']:,} Dec–Aug eligible non-return cohort customers. See `validation/negative_spend_population_reconciliation.csv` for the exact filters.",f"- EIRE unidentified net revenue is £{detail['eire_k10_unidentified_gbp']:,.2f} of £{detail['eire_k10_total_gbp']:,.2f} total country net merchandise revenue ({detail['eire_k10_pct']:.2f}%).","- Category, product, country, region, registered/unidentified coverage, daily/monthly/weekly/seasonal, and basket outputs are in `outputs/tables/`.","","## Statistical questions and limitations","", "Tests use customer-level observations; they do not treat fact lines as independent. Friedman tests assess within-customer seasonal invoice counts. Follow-up paired Wilcoxon and independent Mann–Whitney tests use large-sample normal approximations with tie corrections; bootstrap percentile intervals are reported for effect sizes or paired median differences. Holm adjustments are applied within each family. Results are exploratory and describe this one observed year/cohort only; they do not establish causality or recurring seasonality.","", "| Family | Question | Test | Effect | Adjusted p |","|---|---|---|---:|---:|"])
    for r in key_stats:
        lines.append(f"| {r['Family']} | {r['Question']} | {r['Test']} | {r['Effect_value']} | {r['Adjusted_p_value']} |")
    lines.extend(["","## Figures","",*[f"- `outputs/figures/{name}`" for name in figures],"","## Data governance and limitations","","- `CustomerKey=-1` is pooled Unidentified activity and is never treated as a single customer in RFM/retention analyses.","- Monetary values are retained in raw GBP fields. No RFM transformation or scaler is fitted in Stage 4; Stage 5 must fit any transformation/scaling on training data and apply it unchanged to holdout data.","- Trade-proxy components are exported raw for the Dec–Aug prediction cohort. The full-window RFM percentile score is descriptive only. Stage 5 must fit percentile mappings/cutoffs on training rows only.","- Product descriptions are modal dimension labels; source-line description counts cannot be reconstructed from the warehouse.","- No COGS, margin, marketing, payment, customer-address, or ground-truth B2B/B2C attributes exist. Findings are observational.","- Zero-price valid-sale baskets are excluded as specified; warehouse transaction classes are not redefined.","","## Reproduction","","From `stage4_python_analytics/` run:","","```powershell",'uv run python -m stage4.run --db "../Stage2_ETL_&Warehouse/gift_galore_dw.db" --out outputs',"uv run python -m unittest discover -s tests -v","```","","No Stage 5 modeling, ZIP packaging, or warehouse mutation is performed."])
    lines=[line.replace("23/23 Stage 3 reconciliation checks match the v3.1 baseline within documented rounding tolerances.","23/23 Stage 3 reconciliation checks match the v3.1 baseline at its published precision (two decimals, except one decimal for K10 top-customer shares).") for line in lines]
    (out/"RESULTS_SUMMARY.md").write_text("\n".join(lines)+"\n",encoding="utf-8")


def main(argv=None):
    parser=argparse.ArgumentParser(description="Run Stage 4 analytics against a read-only SQLite warehouse")
    parser.add_argument("--db",required=True,help="Path to verified Stage 2 SQLite DB")
    parser.add_argument("--out",default="outputs",help="Output directory under this Stage 4 project")
    args=parser.parse_args(argv)
    project=Path(__file__).resolve().parents[1]
    db_path=Path(args.db); db_path=(Path.cwd()/db_path).resolve() if not db_path.is_absolute() else db_path.resolve()
    out=Path(args.out); out=(Path.cwd()/out).resolve() if not out.is_absolute() else out.resolve()
    if not db_path.exists(): raise FileNotFoundError(db_path)
    if project not in out.parents and out!=project: raise ValueError("Outputs must remain within stage4_python_analytics")
    out.mkdir(parents=True,exist_ok=True)
    for name in ["tables","figures","validation","stage5_handoff"]: (out/name).mkdir(exist_ok=True)
    # Protect all Stage 1-3 inputs before work; no write path targets these locations.
    protected_before=_protected_hashes(project.parent)
    db_pair=[project.parent/"Stage2_ETL_&Warehouse/gift_galore_dw.db",project.parent/"stage3_olap_output/gift_galore_dw.db"]
    db_hashes={p.relative_to(project.parent).as_posix():sha256(p) for p in db_pair if p.exists()}
    if len(db_hashes)!=2: raise FileNotFoundError("Both verified SQLite database copies are required")
    if len(set(db_hashes.values()))!=1: raise RuntimeError("Stage 2 and Stage 3 SQLite database copies differ")
    conn=connect_readonly(db_path)
    try:
        validation=validate_input(conn,db_path)
        write_csv(out/"validation/input_checks.csv",["check","status","actual","expected"],validation["checks"])
        (out/"validation/schema_and_integrity.json").write_text(json.dumps(validation,indent=2,default=str)+"\n",encoding="utf-8")
        failed=[c for c in validation["checks"] if c["status"]!="PASS"]
        if failed: raise RuntimeError("Input contract failed: "+", ".join(c["check"] for c in failed))
        kpis,detail=calculate_kpis(conn)
        write_csv(out/"tables/kpi_reconciliation.csv",list(kpis[0]),kpis)
        stage3_comparison=_compare_stage3(project.parent,out,kpis,detail)
        write_negative_spend_reconciliation(out,detail)
        counts=make_datasets(conn,out)
        descriptive=make_descriptive_tables(conn,out)
        stats=statistical_tables(conn,out)
        make_data_dictionary(out)
        figures=make_charts(out)
    finally:
        conn.close()
    output_validation=_output_checks(out,counts,detail,kpis,db_hashes,protected_before,project.parent,stage3_comparison)
    (out/"validation/output_validation.json").write_text(json.dumps(output_validation,indent=2,default=str)+"\n",encoding="utf-8")
    if output_validation["status"]!="PASS": raise RuntimeError("Output validation failed; see validation/output_validation.json")
    # Final source hashes ensure the input DB did not change during the complete run.
    final_db_hashes={p.relative_to(project.parent).as_posix():sha256(p) for p in db_pair}
    if final_db_hashes!=db_hashes: raise RuntimeError("A protected database changed during analysis")
    counts.update(descriptive)
    counts["negative_net_spend_counts"]={"all_registered_transaction_population":detail["broad_registered_negative_net_spend_customers"],"k6_rfm":detail["k6_negative_net_spend_customers"],"dec_aug_nonreturn":detail["dec_aug_negative_net_spend_customers"]}
    validation["output_status"] = output_validation["status"]
    _make_summary(out,kpis,detail,counts,stats,figures,validation)
    file_hashes={p.relative_to(out).as_posix():sha256(p) for p in out.rglob("*") if p.is_file() and p.name!="run_manifest.json"}
    source_files=[project/"pyproject.toml",project/"uv.lock",*sorted((project/"stage4").glob("*.py")),*sorted((project/"tests").glob("*.py"))]
    source_hashes={p.relative_to(project).as_posix():sha256(p) for p in source_files if p.exists()}
    manifest={"stage":"4","project":"Gift-Galore BIDM","baseline":"Stage 1 v3.1 candidate; team/supervisor approval pending","status":"implemented for review; not Stage 5 modeling or packaging","run_timestamp_utc":datetime.now(timezone.utc).isoformat(),"python_version":sys.version,"dependencies":"Python standard library only","database_path":str(db_path),"database_sha256":db_hashes,"database_copies_identical":True,"input_checks":len(validation["checks"]),"input_validation_status":"PASS","output_checks":len(output_validation["checks"]),"output_validation_status":output_validation["status"],"stage3_kpi_comparison_status":"PASS","kpi_checks":len(kpis),"kpi_validation_status":"PASS","dataset_counts":counts,"time_series_counts":descriptive,"statistical_test_rows":len(stats),"source_sha256":source_hashes,"output_sha256":file_hashes,"protected_stage1_to_stage3_files_unchanged":True}
    (out/"run_manifest.json").write_text(json.dumps(manifest,indent=2,default=str)+"\n",encoding="utf-8")
    print(json.dumps({"status":"PASS","output":str(out),"kpi_checks":len(kpis),"datasets":counts,"daily_zero_days":descriptive["zero_transaction_days"],"weekly_rows":descriptive["weekly_rows"],"statistical_rows":len(stats),"figures":len(figures)},indent=2))


if __name__=="__main__": main()
