# Unified Report — Stage 5

## General Introduction
This report presents the results of *Stage 5* of the project, analyzing customer and transaction behavior from three complementary perspectives: *Non-return Classification*, *RFM Clustering*, and *Association Rules*, while preserving the independence of each module and leaving all source deliverables unmodified.

---

## 1. Non-return Classification

### 1.1 Model Comparison and Best Model Selection
Based on the evaluation metrics saved in outputs/model_comparison.csv:

| Model | ROC-AUC | PR-AUC | F1-score | Accuracy | Precision | Recall |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| *LogisticRegression* | *0.7564* | *0.6661* | *0.6645* | *0.6908* | *0.6324* | *0.7000* |
| *RandomForest* | 0.7180 | 0.6032 | 0.6084 | 0.6486 | 0.5934 | 0.6241 |
| *HistGradientBoosting* | 0.6954 | 0.5760 | 0.6121 | 0.6425 | 0.5826 | 0.6448 |
| *Baseline_Dummy* | 0.5000 | 0.4374 | 0.0000 | 0.5626 | 0.0000 | 0.0000 |

- *Best Performing Model:* LogisticRegression outperforms the alternative models across the primary evaluation metrics, achieving the highest ROC-AUC (0.7564), PR-AUC (0.6661), and F1-score (0.6645).

### 1.2 Confusion Matrix (LogisticRegression)
The confusion matrix saved in outputs/confusion_matrices.json is [[255, 118], [87, 203]]:
- *True Negatives (255):* Negative cases correctly predicted as negative.
- *True Positives (203):* Actual positive cases (target_nonreturn = 1) correctly identified by the model.
- *False Negatives (87):* Actual positive cases missed and classified as negative.
- *False Positives (118):* Negative cases classified as positive.
- *For Comparison:* RandomForest recorded [[249, 124], [109, 181]], and HistGradientBoosting recorded [[239, 134], [103, 187]].

### 1.3 Feature Importance and Business Meaning
Based on outputs/feature_importance.csv for LogisticRegression:
- *ActiveMonths_DecAug (0.090361):* Highest impact; reflects customer activity continuity across the observation months and its association with non-return behavior.
- *RecencyDaysAtCutoff (0.017375):* Reflects the recency of a customer's last activity at the cutoff date, helping contextualize engagement patterns.
- *MedianBasketSKUs_DecAug (0.013475):* Reflects the typical number of distinct products per invoice, a supporting indicator of how broadly a customer buys.
- *Additional Supporting Factors:* Invoice frequency (FrequencyInvoices_DecAug), category breadth (CategoryBreadth_DecAug, 0.007060), and cancellation indicators (CancellationInvoiceRatePct_DecAug and CancellationAbsGBP_DecAug).
- *Method and direction:* Values are permutation importance (the drop in test-set ROC-AUC when a feature is shuffled). In the Logistic Regression coefficients (conditional on the other predictors), more active months and more invoices are associated with lower non-return risk, while a longer time since the last purchase (RecencyDaysAtCutoff) and higher cancellation value (CancellationAbsGBP_DecAug) are associated with higher risk.

### 1.4 Data Preparation and Validation Notes
- *Leakage Prevention and Split:* Feature preparation and model training/evaluation follow a leakage-safe workflow with stratified train/test splitting to preserve class proportions across splits.
- *Preprocessing and Class Balance:* All 15 predictors are numeric with no missing values (the preparation script stops if any appear), and StandardScaler is fitted on the training data only inside the Logistic Regression pipeline. Evaluation metrics (ROC-AUC, PR-AUC, F1-score, Precision, Recall) are inspected alongside class balance considerations rather than relying on accuracy alone.

### 1.5 Technique Justification and Limitations
- *Why classification:* Non-return (K7: 43.69% of the December–August cohort made no valid purchase in September–November) is a labelled outcome, so supervised classification can estimate which customers are at risk.
- *Why these models:* Logistic Regression is an interpretable baseline; Random Forest and HistGradientBoosting test whether non-linear interactions improve the results; a majority-class dummy model is the no-skill reference (accuracy 0.5626, ROC-AUC 0.5000).
- *Model selection:* Logistic Regression ranked first on every reported metric. In a supplementary 5-fold cross-validation on the training data only (not saved in outputs), its ROC-AUC (0.7432) was also higher than Random Forest (0.7158) and HistGradientBoosting (0.7085).
- *Limitations:* One cohort and one period; non-return is a one-period proxy, not permanent churn; the models were compared on the same test split that gives the final metrics, so the best score may be slightly optimistic; default hyperparameters were used; there is no external validation; results describe associations, not causes.

---

## 2. RFM Clustering

### 2.1 Selected Model Configuration and Evaluation Metrics
Based on the final technical report (rfm_final_technical_report.txt) and customer profiling report (customer_profiling_report.txt):
- *Selected Model:* K-Means using Core RFM features (RecencyDays, FrequencyInvoices_log1p, MonetaryNetGBP_signed_log1p), StandardScaler, and K = 3 across 4,293 total customers (3,434 training and 859 validation).
- *Performance and Stability Metrics:*
  - Validation Silhouette: 0.414622 (highest across 72 evaluated configurations).
  - Training Silhouette (sampled): 0.410904.
  - Davies-Bouldin: 0.835853.
  - Bulk Sensitivity Overall ARI: 0.999231 and Standard vs Robust ARI: 0.981155.

### 2.2 Customer Segment Profiles

| Cluster | Segment Name | Customer Count | Customer Share | Median Recency | Median Frequency | Median Net Monetary | Net Monetary Contribution |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| *Cluster 0* | Regular / Moderate-value Active | 2,052 | 47.80% | 42.00 days | 2.00 invoices | GBP 504.67 | 15.96% |
| *Cluster 1* | High-value Frequent Active | 1,234 | 28.74% | 17.00 days | 7.00 invoices | GBP 2506.68 | 79.34% |
| *Cluster 2* | Long-lapsed / Low-frequency | 1,007 | 23.46% | 245.00 days | 1.00 invoice | GBP 265.85 | 4.71% |

### 2.3 Alternative Algorithms Comparison and Interpretation Notes
- *Algorithm Comparison (K = 3):* Agglomerative (Ward) achieved a Validation Silhouette of 0.4150 versus 0.4146 for K-Means, whereas K-Means outperformed on Davies-Bouldin (0.8359 vs. 0.8800) and Calinski-Harabasz (3270.49 vs. 2891.60) while providing direct predict() support. Gaussian Mixture recorded a Validation Silhouette of 0.1728. DBSCAN at eps = 0.35 produced 3 clusters with 5.30%–20.50% noise and non-noise training Silhouette between 0.1809 and 0.2016.
- *Interpretation Notes:* Cluster labels and segment names are descriptive rather than causal; high Recency alone does not prove permanent churn; and the 79.34% net monetary contribution of Cluster 1 applies strictly to the 4,293 customers included in the clustering analysis.

### 2.4 Technique Justification and Limitations
- *Why clustering:* There is no labelled customer segmentation, so unsupervised clustering on recency, frequency and monetary value is used to discover behavioural groups relevant to retention and value (K5: 63.87% repeat buyers; K6: median net spend GBP 632.04).
- *Why K-Means and K = 3:* The features are continuous and scaled, K-Means gives interpretable centroids, and the saved model can score new customers through predict(). K = 3 was the best of K = 2 to 10 on validation silhouette (0.4146), Davies-Bouldin (0.8359) and Calinski-Harabasz (3270.49).
- *Limitations:* A silhouette of about 0.41 indicates moderate structure, because RFM data form a continuum rather than clearly separated groups. The validation partition was also used to compare the 72 configurations, so its silhouette is a model-selection metric, not an untouched test result. Formal Stage 1 v3.1 approval is still pending, so the segmentation is not yet a formally approved final model.

---

## 3. Association Rules

### 3.1 Methodology and Analysis Configuration
Based on the final technical report (association_final_technical_report.txt) and FP-Growth report (fp_growth_results_report.txt):
- *Algorithm and Transaction Structure:* FP-Growth applied to a sparse transaction matrix (18,957 primary invoices and 3,796 distinct StockCode items with approximately 0.685% matrix density, where each InvoiceNo represents one transaction and each distinct StockCode represents one item).
- *Support Levels and Screening Thresholds:* Primary reporting support is 1.0% (alongside 0.5% exploratory and 1.5% conservative thresholds), capped at maximum itemset length 2 for pairwise rules and 3 for three-item rules. Rules are screened as *Strict* (Confidence >= 0.50, Lift > 1.00) and *Strong* (Confidence >= 0.70, Lift > 5.00).
- *Sensitivity and Stability Validation:* Evaluated across 4 sensitivity populations (All transactions, Excluding bulk, Excluding largest basket, and Excluding both). A rule is classified as stable only if it appears and passes the required thresholds across all four populations.

### 3.2 Stable Rule Counts at 1.0% Support

| Metric / Category | Stable Count (All Four Populations) | Notes |
| :--- | :---: | :--- |
| *Pairwise strict stable rules* | 242 | Confidence >= 0.50 and Lift > 1.00 |
| *Pairwise strong stable rules* | 56 | Confidence >= 0.70 and Lift > 5.00 |
| *Three-item strict stable rules* | 532 | Three-item rules passing strict thresholds |
| *Three-item strong stable rules* | 156 | Three-item rules passing strong thresholds |
| *Strong stable 2-to-1 rules* | 148 | Includes 100 rules with >= 10 pp incremental confidence over the best single antecedent |
| *Strong stable 1-to-2 rules* | 8 | Single antecedent predicting a joint pair (Joint consequent) |

### 3.3 Illustrative Business Examples and Limitations
- *Coordinated Party Tableware (Red Spotty Paper Cups and Plates):* 81.84% confidence, 347 invoices, and Lift = 29.72, reflecting frequent invoice-level co-occurrence consistent with coordinated party-tableware purchases.
- *Seasonal Christmas Decorations (Wooden Star and Wooden Heart):* 76.53% confidence, 362 invoices, and Lift = 28.90, illustrating complementary seasonal co-occurrence.
- *Regency Three-Item Combination:* (Pink + Roses Regency Teacup) -> (Green Regency Teacup) achieves 90.56% confidence, 518 invoices, and Lift = 17.48, indicating a three-product collection co-purchase pattern.
- *Interpretation Boundaries:* Association rules capture invoice-level co-occurrence and do not establish causality or promotional effectiveness; final business recommendations are deferred to *Stage 7*.

### 3.4 Technique Justification and Limitations
- *Why association rules:* The data are invoice-level transactions with no outcome label, and association rules show which products are bought together in a form that can be read and tested (K8: mean basket 26 distinct SKUs, median 15).
- *Why FP-Growth:* FP-Growth finds the same frequent itemsets as Apriori without generating candidate sets, which suits 18,957 invoices and 3,796 products. No runtime benchmark against Apriori was run.
- *Why these thresholds:* A 1.0% minimum support (at least 190 invoices) keeps every rule backed by enough invoices; 0.5% and 1.5% were run as sensitivity checks. The strict (confidence >= 0.50, lift > 1) and strong (confidence >= 0.70, lift > 5) levels are project-defined.
- *Limitations:* Stability was tested on four variants of the same transaction set, not on independent data. About two thirds of the strong rules (by a rough name-based check) link variants of the same product line, so they indicate set completion more than cross-category cross-sell. Product categories come from the Stage 2 keyword classification and are inconsistent for some product families, so they should not be used to claim cross-category effects.

---

## 4. Final Synthesis and Cross-Module Comparison

### 4.1 Integration Across the Three Stage 5 Modules
The three analytical modules examine Gift Galore customer and invoice behavior from distinct yet complementary angles without altering any underlying module outputs:
- *Non-return Classification:* Operates at the customer level to predict non-return behavior (target_nonreturn), where LogisticRegression achieved the strongest performance (ROC-AUC = 0.7564, PR-AUC = 0.6661, F1 = 0.6645), driven primarily by ActiveMonths_DecAug, RecencyDaysAtCutoff, and MedianBasketSKUs_DecAug.
- *RFM Clustering:* Segments 4,293 customers into 3 behavioral groups via K-Means (Core RFM, StandardScaler, Validation Silhouette = 0.414622), highlighting the contrast between the high-value frequent active segment (Cluster 1: 28.74% of customers accounting for 79.34% of net monetary contribution among clustered customers) and moderate or long-lapsed segments (Cluster 0 and Cluster 2).
- *Association Rules:* Mines product co-occurrence across 18,957 invoices using FP-Growth with four-population sensitivity validation, identifying stable rules at 1.0% support (242 pairwise strict and 56 pairwise strong rules; 532 three-item strict and 156 three-item strong rules, including 148 strong stable 2-to-1 rules).

### 4.2 Convergence Points and Methodological Boundaries
- *Analytical Complementarity:* Non-return classification (3,314 customers; predictors from December to August, target September to November) and RFM clustering (4,293 customers; full December to November window) both describe customer-level activity continuity, recency, and monetary contribution, but they use different cohorts and time windows, so their results are not directly linked and RFM segments are not used as predictors, while association rules identify which products frequently co-occur within the same invoice (such as seasonal items and coordinated tableware sets).
- *Generalization and Causal Limits:* All findings remain descriptive or predictive within the scope of the observed data and evaluation setup; invoice co-occurrence does not prove causality or promotional impact, high Recency alone does not confirm permanent churn, and final business recommendations are reserved for *Stage 7*.
