GIFT GALORE - STAGE 5 ASSOCIATION RULES FINAL DELIVERABLES

SCRIPTS (in 03_Association_Rules, run in numeric order)
09 data audit | 10 transaction preparation | 11 FP-Growth experiments
12 rule review | 13 three-item analysis | 14 final rule selection
15 final deliverables | 16 export validation | 17 support-confidence-lift chart

TECHNIQUE AND TRANSACTIONS
FP-Growth on invoice-level baskets: one InvoiceNo = one transaction, one distinct StockCode = one item.
Supports: 0.5% (exploratory), 1.0% (main reporting), 1.5% (conservative sensitivity).

RESULTS AND METRICS
association_final_evaluation.csv: rule counts at 1% support.
association_methodology_and_metrics.csv: definitions of support, confidence, lift, and thresholds.
association_stability_evidence.csv: stability across four populations.
association_final_technical_report.txt: full technical summary.

ASSOCIATION RULES (CSV)
pairwise_strict_stable_rules_1pct.csv: 242 rules (confidence >= 50%, lift > 1).
pairwise_strong_stable_rules_1pct.csv: 56 rules (confidence >= 70%, lift > 5).
three_item_strict_stable_rules_1pct.csv: 532 rules.
three_item_strong_stable_rules_1pct.csv: 156 rules.
three_item_incremental_shortlist_148.csv and three_item_incremental_10pp_100.csv: incremental-confidence shortlists.
three_item_joint_consequent_secondary_rules_8.csv: secondary evidence.

BUSINESS INTERPRETATION
association_business_interpretations.csv: selected rules with business interpretation and limitation.
selected_pairwise_examples.csv, selected_three_item_support_examples.csv, selected_incremental_value_examples.csv: selected rule examples.

FIGURES (figures folder)
selected_pairwise_rules.png: selected pairwise rules by invoice count.
support_confidence_lift.png: support vs confidence vs lift for the 242 stable pairwise rules.
pairwise_vs_three_item.png and three_item_incremental_confidence.png: three-item analysis.

LIMITATIONS
Rules describe invoice-level co-occurrence, not causality.
Stability is tested across four variants of the same transaction set; it is not external validation.
No runtime benchmark against Apriori was conducted.
Business recommendations belong to Stage 7.

REPRODUCIBILITY NOTE
association_business_interpretations.csv was extended manually after script 15 ran.
Re-running script 15 overwrites it with the original three rows.