import csv
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from stage4.analysis import apply_trade_proxy, fit_trade_proxy, matches_display_precision, percentile_linear
from stage4.stats import friedman, holm_adjust, mann_whitney, paired_wilcoxon


class CalculationTests(unittest.TestCase):
    def test_linear_percentile_interpolation(self):
        self.assertAlmostEqual(percentile_linear([0,10,20,30],.95),28.5)
        self.assertAlmostEqual(percentile_linear([0,10,20,30],.99),29.7)

    def test_kpi_reconciliation_uses_published_precision(self):
        self.assertTrue(matches_display_precision(508.135696,508.14,2))
        self.assertFalse(matches_display_precision(508.15,508.14,2))
        self.assertTrue(matches_display_precision(98.2699,98.3,1))
        self.assertFalse(matches_display_precision(98.36,98.3,1))

    def test_trade_proxy_fit_uses_training_reference(self):
        train=[{"MedianValidInvoiceUnits_DecAug":v,"MedianBasketSKUs_Raw_DecAug":v} for v in [1,2,3,4,5,6,7,8,9,10]]
        fitted=fit_trade_proxy(train,.90)
        holdout=[{"MedianValidInvoiceUnits_DecAug":1000,"MedianBasketSKUs_Raw_DecAug":1000}]
        score=apply_trade_proxy(holdout,fitted)[0]
        self.assertEqual(fitted["training_rows"],10)
        self.assertEqual(len(fitted["unit_reference"]),10)
        self.assertGreater(score["TradeIntensityScore"],fitted["score_cutoff"])
        self.assertLessEqual(score["TradeIntensityScore"],1.0)
        self.assertEqual(score["TradeStyleProxy"],1)
        self.assertLessEqual(max(fitted["unit_reference"]),10)

    def test_nonparametric_statistics_are_bounded(self):
        result=mann_whitney([1,2,3,4],[5,6,7,8])
        self.assertGreaterEqual(result["p"],0)
        self.assertLessEqual(result["p"],1)
        self.assertEqual(result["cliffs_delta"],-1)
        self.assertEqual(len(holm_adjust([.01,.03,.02])),3)
        self.assertLessEqual(friedman([[1,1,2,3],[2,2,1,4],[1,3,2,2]])["p"],1)
        self.assertLessEqual(paired_wilcoxon([1,2,3],[2,3,4])["p"],1)


class GeneratedArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=ROOT/"outputs"

    def _rows(self,rel):
        with (self.out/rel).open(encoding="utf-8-sig",newline="") as fh:
            return list(csv.DictReader(fh))

    def test_three_handoff_dataset_grains(self):
        rfm=self._rows("stage5_handoff/customer_rfm.csv")
        nr=self._rows("stage5_handoff/nonreturn_model.csv")
        basket=self._rows("stage5_handoff/basket_invoice_sku.csv")
        self.assertEqual(len(rfm),4293)
        self.assertEqual(len(nr),3314)
        self.assertEqual(len(basket),492911)
        self.assertEqual(len({r["CustomerKey"] for r in rfm}),len(rfm))
        self.assertEqual(len({r["CustomerKey"] for r in nr}),len(nr))
        self.assertEqual(len({(r["InvoiceNo"],r["StockCode"]) for r in basket}),len(basket))
        self.assertEqual(sum(r["target_nonreturn"]=="1" for r in nr),1448)
        self.assertEqual(sum(r["target_nonreturn"]=="0" for r in nr),1866)

    def test_reconciliation_and_calendar(self):
        kpis=self._rows("tables/kpi_reconciliation.csv")
        daily=self._rows("tables/daily_trend_calendar_spine.csv")
        weekly=self._rows("tables/weekly_trend_monday.csv")
        self.assertEqual(len(kpis),23)
        self.assertTrue(all(r["Status"]=="PASS" for r in kpis))
        self.assertEqual(len(daily),365)
        self.assertEqual(len(weekly),53)
        self.assertTrue(all((__import__("datetime").date.fromisoformat(r["WeekStartMonday"]).weekday()==0) for r in weekly))

    def test_manifest_and_validation_pass(self):
        import json
        report=json.loads((self.out/"validation/output_validation.json").read_text())
        manifest=json.loads((self.out/"run_manifest.json").read_text())
        self.assertEqual(report["status"],"PASS")
        self.assertEqual(manifest["input_validation_status"],"PASS")
        self.assertEqual(manifest["output_validation_status"],"PASS")
        self.assertTrue(manifest["source_sha256"])
        self.assertTrue((self.out/"RESULTS_SUMMARY.md").exists())

    def test_stage3_comparison_and_dictionary_cover_contract(self):
        comparisons=self._rows("tables/stage3_reconciliation_comparison.csv")
        dictionary=self._rows("stage5_handoff/data_dictionary.csv")
        self.assertEqual(len(comparisons),23)
        self.assertTrue(all(r["Status"]=="PASS" for r in comparisons))
        for dataset in ["customer_rfm.csv","nonreturn_model.csv","basket_invoice_sku.csv"]:
            rows=self._rows(f"stage5_handoff/{dataset}")
            documented=[r["Field_or_Group"] for r in dictionary if r["Dataset"]==dataset]
            self.assertEqual(len(documented),len(rows[0]))
            self.assertEqual(set(rows[0]),set(documented),f"dictionary coverage mismatch in {dataset}")
            self.assertEqual(len(documented),len(set(documented)),f"duplicate dictionary fields in {dataset}")
        self.assertEqual(len(dictionary),66)

    def test_negative_spend_populations_are_explicit(self):
        rows=self._rows("validation/negative_spend_population_reconciliation.csv")
        self.assertEqual([int(r["Negative_Net_Spend_N"]) for r in rows],[30,2,4])
        self.assertEqual([int(r["Eligible_N"]) for r in rows],[4321,4293,3314])
        self.assertEqual(int(rows[0]["Eligible_N"])-int(rows[1]["Eligible_N"]),28)
        self.assertEqual(int(rows[0]["Negative_Net_Spend_N"])-int(rows[1]["Negative_Net_Spend_N"]),28)

    def test_invoice_coverage_aggregates_and_svg_figures(self):
        coverage=self._rows("tables/registered_vs_unidentified_invoice_behavior.csv")
        self.assertEqual(sum(int(r["ValidInvoices"]) for r in coverage),18957)
        self.assertEqual(sum(int(r["CancellationInvoices"]) for r in coverage),3285)
        figures=list((self.out/"figures").glob("*.svg"))
        self.assertEqual(len(figures),6)
        for figure in figures:
            ET.parse(figure)


if __name__=="__main__": unittest.main()
