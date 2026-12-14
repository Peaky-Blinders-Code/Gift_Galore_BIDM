from datetime import datetime, timezone
from pathlib import Path
import json, platform, shutil
import joblib
import numpy as np
import pandas as pd
import sklearn

BASE = Path(__file__).resolve().parent
OUT = BASE / "rfm_final_deliverables"

# Source file -> relative path inside the final package.
COPY = {
    "customer_rfm.csv": "02_data/source_customer_rfm.csv",
    "kmeans_experiment_outputs/models/all_purchases__candidate_A_core_rfm__standard__k03.joblib": "01_model/rfm_kmeans_model_bundle.joblib",
    "preparation_outputs/scalers/candidate_A_core_rfm_standard_scaler.joblib": "01_model/rfm_standard_scaler.joblib",
    "customer_profiling_outputs/customer_segment_assignments.csv": "02_data/customer_segment_assignments.csv",
    "customer_profiling_outputs/customer_cluster_profile.csv": "02_data/customer_cluster_profile.csv",
    "customer_profiling_outputs/cluster_feature_distributions.csv": "02_data/cluster_feature_distributions.csv",
    "customer_profiling_outputs/train_validation_cluster_profile.csv": "02_data/train_validation_cluster_profile.csv",
    "customer_profiling_outputs/selected_model_evidence.csv": "03_evaluation/selected_model_evidence.csv",
    "kmeans_experiment_outputs/kmeans_metrics.csv": "05_evidence/all_kmeans_experiment_metrics.csv",
    "kmeans_experiment_outputs/bulk_cluster_sensitivity_ari.csv": "05_evidence/bulk_cluster_sensitivity_ari.csv",
    "kmeans_experiment_outputs/experiment_manifest.json": "05_evidence/kmeans_experiment_manifest.json",
    "kmeans_experiment_outputs/experiment_summary.txt": "05_evidence/kmeans_experiment_summary.txt",
    "contract_review_outputs/contract_review_summary.txt": "05_evidence/contract_review_summary.txt",
    "contract_review_outputs/default_rfm_reconciliation.csv": "05_evidence/default_rfm_reconciliation.csv",
    "contract_review_outputs/transformation_diagnostics.csv": "05_evidence/transformation_diagnostics.csv",
    "preparation_outputs/preparation_manifest.json": "05_evidence/preparation_manifest.json",
    "preparation_outputs/feature_candidate_definitions.csv": "05_evidence/feature_candidate_definitions.csv",
    "preparation_outputs/feature_exclusion_decisions.csv": "05_evidence/feature_exclusion_decisions.csv",
    "preparation_outputs/scaler_parameters.csv": "05_evidence/scaler_parameters.csv",
    "customer_profiling_outputs/customer_profiling_report.txt": "06_reports/source_customer_profiling_report.txt",
    "algorithm_comparison_outputs/algorithm_comparison.csv": "05_evidence/algorithm_comparison.csv",
    "algorithm_comparison_outputs/algorithm_comparison.txt": "05_evidence/algorithm_comparison.txt",
    "algorithm_comparison_outputs/dbscan_grid.csv": "05_evidence/dbscan_grid.csv",
}

FIGURES = [
    ("customer_profiling_outputs/figures/customer_segment_shares.png", "customer_segment_shares.png"),
    ("customer_profiling_outputs/figures/FrequencyInvoices_median_by_cluster.png", "frequency_median_by_cluster.png"),
    ("customer_profiling_outputs/figures/frequency_vs_monetary.png", "frequency_vs_monetary.png"),
    ("customer_profiling_outputs/figures/MonetaryNetGBP_median_by_cluster.png", "net_monetary_median_by_cluster.png"),
    ("customer_profiling_outputs/figures/net_monetary_contribution.png", "net_monetary_contribution.png"),
    ("customer_profiling_outputs/figures/RecencyDays_median_by_cluster.png", "recency_median_by_cluster.png"),
    ("contract_review_outputs/figures/raw_vs_transformed_distributions.png", "raw_vs_transformed_distributions.png"),
    ("eda_outputs/figures/spearman_correlation_heatmap.png", "spearman_correlation_heatmap.png"),

    # K-Means Elbow and Silhouette comparison charts
    (
        "kmeans_experiment_outputs/figures/metrics_all_purchases_candidate_A_core_rfm_standard.png",
        "elbow_silhouette_all_purchases_core_rfm_standard.png",
    ),
    (
        "kmeans_experiment_outputs/figures/metrics_all_purchases_candidate_A_core_rfm_robust.png",
        "elbow_silhouette_all_purchases_core_rfm_robust.png",
    ),
    (
        "kmeans_experiment_outputs/figures/metrics_all_purchases_candidate_B_rfm_behavior_standard.png",
        "elbow_silhouette_all_purchases_behavior_standard.png",
    ),
    (
        "kmeans_experiment_outputs/figures/metrics_all_purchases_candidate_B_rfm_behavior_robust.png",
        "elbow_silhouette_all_purchases_behavior_robust.png",
    ),
    (
        "kmeans_experiment_outputs/figures/metrics_excluding_bulk_candidate_A_core_rfm_standard.png",
        "elbow_silhouette_excluding_bulk_core_rfm_standard.png",
    ),
    (
        "kmeans_experiment_outputs/figures/metrics_excluding_bulk_candidate_A_core_rfm_robust.png",
        "elbow_silhouette_excluding_bulk_core_rfm_robust.png",
    ),
    (
        "kmeans_experiment_outputs/figures/metrics_excluding_bulk_candidate_B_rfm_behavior_standard.png",
        "elbow_silhouette_excluding_bulk_behavior_standard.png",
    ),
    (
        "kmeans_experiment_outputs/figures/metrics_excluding_bulk_candidate_B_rfm_behavior_robust.png",
        "elbow_silhouette_excluding_bulk_behavior_robust.png",
    ),

]

def main():
    print("=" * 62)
    print("GIFT GALORE - RFM FINAL DELIVERABLES")
    print("=" * 62)

    missing = [p for p in COPY if not (BASE / p).is_file()]
    if missing:
        raise FileNotFoundError(
            "Required source files missing:\n" + "\n".join(missing)
        )

    bundle_path = BASE / "kmeans_experiment_outputs/models/all_purchases__candidate_A_core_rfm__standard__k03.joblib"
    scaler_path = BASE / "preparation_outputs/scalers/candidate_A_core_rfm_standard_scaler.joblib"

    bundle = joblib.load(bundle_path)
    external_scaler = joblib.load(scaler_path)

    model = bundle["model"]
    scaler = bundle["scaler"]
    features = list(bundle["features"])

    expected_features = [
        "RecencyDays",
        "FrequencyInvoices_log1p",
        "MonetaryNetGBP_signed_log1p"
    ]

    compatible = (
        features == expected_features
        and features == list(scaler.feature_names_in_) == list(external_scaler.feature_names_in_)
        and model.n_clusters == 3
        and model.n_features_in_ == 3
        and scaler.n_features_in_ == 3
        and external_scaler.n_features_in_ == 3
        and int(bundle.get("k", -1)) == 3
        and np.allclose(scaler.mean_, external_scaler.mean_)
        and np.allclose(scaler.scale_, external_scaler.scale_)
    )

    if not compatible:
        raise ValueError("Model bundle / standalone scaler compatibility check failed.")

    # Validate all customer assignments.
    a = pd.read_csv(
        BASE / "customer_profiling_outputs/customer_segment_assignments.csv"
    )

    if (
        len(a) != 4293
        or a.CustomerKey.nunique() != 4293
        or a.CustomerKey.isna().any()
        or a.CustomerKey.duplicated().any()
    ):
        raise ValueError("Customer assignment integrity check failed.")

    cluster_counts = {
        str(k): int(v)
        for k, v in a.cluster_id.value_counts().sort_index().items()
    }

    partition_counts = {
        str(k): int(v)
        for k, v in a.partition.value_counts().sort_index().items()
    }

    if cluster_counts != {"0": 2052, "1": 1234, "2": 1007}:
        raise ValueError(f"Unexpected cluster counts: {cluster_counts}")

    if partition_counts != {"train": 3434, "validation": 859}:
        raise ValueError(f"Unexpected partition counts: {partition_counts}")

    # Recreate the three model features using the original transformations.
    X = pd.DataFrame({
        "RecencyDays": pd.to_numeric(a.RecencyDays),
        "FrequencyInvoices_log1p": np.log1p(
            pd.to_numeric(a.FrequencyInvoices)
        ),
        "MonetaryNetGBP_signed_log1p": (
            np.sign(pd.to_numeric(a.MonetaryNetGBP))
            * np.log1p(np.abs(pd.to_numeric(a.MonetaryNetGBP)))
        ),
    })[features]

    predicted = model.predict(scaler.transform(X)).astype(int)
    actual = pd.to_numeric(a.cluster_id).to_numpy(dtype=int)

    matches = int((predicted == actual).sum())
    mismatches = int((predicted != actual).sum())

    if mismatches:
        raise ValueError(
            f"Model reproducibility check failed: {mismatches} mismatches."
        )

    # Copy the verified deliverables.
    OUT.mkdir(parents=True, exist_ok=True)

    for source_rel, target_rel in COPY.items():
        target = OUT / target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(BASE / source_rel, target)

    # Copy figures. Missing optional figures generate warnings only.
    figure_dir = OUT / "04_figures"
    figure_dir.mkdir(parents=True, exist_ok=True)

    for source_rel, filename in FIGURES:
        source = BASE / source_rel

        if source.is_file():
            shutil.copy2(source, figure_dir / filename)
        else:
            print(f"[WARN] Optional figure missing: {source_rel}")

    # Add EDA evidence.
    optional_evidence = [
        ("eda_outputs/data_quality_report.txt", "data_quality_report.txt"),
        ("eda_outputs/quality_checks.csv", "quality_checks.csv"),
        ("eda_outputs/numeric_profile.csv", "numeric_profile.csv"),
        ("eda_outputs/skewness_report.csv", "skewness_report.csv"),
        ("eda_outputs/spearman_correlation.csv", "spearman_correlation.csv"),
    ]

    evidence_dir = OUT / "05_evidence"

    for source_rel, filename in optional_evidence:
        source = BASE / source_rel
        if source.is_file():
            shutil.copy2(source, evidence_dir / filename)

    # Include scripts for audit and reproducibility.
    scripts_dir = OUT / "07_reproducibility_scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)

    for script_name in [
        "01_rfm_eda.py",
        "02_rfm_feature_preparation.py",
        "03_rfm_contract_review.py",
        "04_rfm_kmeans_experiments.py",
        "05_rfm_customer_profiling.py",
        "06_rfm_final_deliverables.py",
        "07_rfm_scatter_log_fix.py",
        "08_rfm_algorithm_comparison.py",
    ]:
        source = BASE / script_name
        if source.is_file():
            shutil.copy2(source, scripts_dir / script_name)

    requirements = BASE.parent / "requirements.txt"
    if requirements.is_file():
        shutil.copy2(requirements, scripts_dir / "requirements.txt")

    # Create final evaluation table.
    evidence = pd.read_csv(
        BASE / "customer_profiling_outputs/selected_model_evidence.csv"
    ).iloc[0]

    evaluation = [
        ("Algorithm", "K-Means"),
        ("Population", bundle.get("population")),
        ("Candidate", bundle.get("candidate")),
        ("Scaler", bundle.get("scaler_name")),
        ("Clusters", model.n_clusters),
        ("Features", " | ".join(features)),
        ("Training silhouette (sampled)", evidence.get("training_silhouette_sampled", "N/A")),
        ("Validation silhouette", evidence.get("validation_silhouette", "N/A")),
        ("Davies-Bouldin", evidence.get("davies_bouldin_train", "N/A")),
        ("Calinski-Harabasz", evidence.get("calinski_harabasz_train", "N/A")),
        ("Bulk sensitivity overall ARI", evidence.get("bulk_sensitivity_overall_ari", "N/A")),
        ("Standard vs Robust ARI", evidence.get("standard_vs_robust_ari", "N/A")),
        ("Customers", len(a)),
        ("Training", partition_counts["train"]),
        ("Validation", partition_counts["validation"]),
        ("Predictions matching saved labels", matches),
        ("Mismatches", mismatches),
        ("Selection status", "Selected based on comparative experiments and internal clustering metrics"),
    ]

    pd.DataFrame(
        evaluation, columns=["metric", "value"]
    ).to_csv(
        OUT / "03_evaluation/rfm_final_evaluation.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Create package validation checks.
    checks = [
        ("Model / scaler compatibility", compatible, "PASS"),
        ("Customer rows / unique keys", f"{len(a)} / {a.CustomerKey.nunique()}", "PASS"),
        ("Cluster counts", json.dumps(cluster_counts), "PASS"),
        ("Partition counts", json.dumps(partition_counts), "PASS"),
        ("Predictions matching saved labels", matches, "PASS"),
        ("Prediction mismatches", mismatches, "PASS"),
    ]

    pd.DataFrame(
        checks, columns=["check", "observed", "status"]
    ).to_csv(
        OUT / "03_evaluation/rfm_package_validation_checks.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Add reproducibility and approval notes to the technical report.
    original = (
        BASE / "customer_profiling_outputs/customer_profiling_report.txt"
    ).read_text(encoding="utf-8")


    addendum = f"""

MODEL SELECTION AND JUSTIFICATION

K-Means was selected as a practical centroid-based clustering
method because the objective is to partition customers into
mutually exclusive groups using numerical RFM features.
The method supports cluster-level profiling using centroids
and customer assignments.

A supplementary comparison was conducted using the same
prepared Core RFM / StandardScaler training and validation
features. K-Means, Agglomerative Clustering (Ward), and
Gaussian Mixture were evaluated with three clusters.
A separate DBSCAN parameter grid was evaluated on the
training partition.

ALTERNATIVE ALGORITHM COMPARISON

Fixed-K comparison results:

- K-Means: validation silhouette = 0.4146;
  training Davies-Bouldin = 0.8359;
  training Calinski-Harabasz = 3270.49;
  smallest training cluster = 23.38%.

- Agglomerative Clustering (Ward): validation silhouette = 0.4150;
  training Davies-Bouldin = 0.8800;
  training Calinski-Harabasz = 2891.60;
  smallest training cluster = 19.74%.

- Gaussian Mixture: validation silhouette = 0.1728;
  training Davies-Bouldin = 1.5616;
  training Calinski-Harabasz = 1355.87;
  smallest training cluster = 28.39%.

Ward achieved a validation silhouette only marginally above
K-Means (0.4150 versus 0.4146). This small difference should
not be interpreted as a meaningful or statistically tested
advantage. Agglomerative Clustering does not provide a native
predict() method, so validation customers were assigned to
the nearest training cluster centroid. K-Means used its native
predict() method, while Gaussian Mixture used predicted
component labels. This difference limits strict like-for-like
interpretation.

K-Means achieved a lower training Davies-Bouldin score and
a higher training Calinski-Harabasz score than the other
two fixed-K methods. It also provides direct prediction and
centroid-based customer profiling. Gaussian Mixture produced
weaker internal evaluation results in this comparison.

DBSCAN was evaluated using 15 combinations of eps and
min_samples on the training partition. At eps = 0.35,
the tested settings produced three clusters, with noise
ranging from 5.30% to 20.50% and non-noise training
silhouette scores from 0.1809 to 0.2016. Other parameter
settings produced different numbers of clusters, including
one, two, five, six, or thirteen clusters.

DBSCAN silhouette scores were calculated only on non-noise
training observations. They must not be directly compared
with the fixed-K validation silhouette scores above.

On balance, K-Means is selected for this RFM segmentation task based on the comparative evidence.
Its validation silhouette is essentially tied with Ward,
while its training Davies-Bouldin and Calinski-Harabasz
results are stronger. Its native prediction method and
centroid-based profiling also make it practical for this
customer segmentation task. This is a reasoned selection
among the tested methods, not proof that K-Means is
universally superior.

FEATURE SELECTION RATIONALE

Candidate A (Core RFM) was selected over Candidate B
(RFM + Behaviour) based on the comparative experiment results.

Candidate A contains:
- RecencyDays: days since the last valid purchase.
- FrequencyInvoices_log1p: log1p transformation of invoice frequency.
- MonetaryNetGBP_signed_log1p: signed-log transformation of net monetary value.

The signed-log transformation preserves zero and negative
monetary values while reducing the influence of extreme values.

Candidate B additionally included CategoryBreadth and
MeanBasketSKUs_log1p. Its best validation silhouette across
the tested runs was 0.318983, compared with 0.414622 for
the selected Core RFM configuration.

Redundant or descriptive variables were excluded from model
features. Examples include GrossSalesGBP (strongly correlated
with MonetaryNetGBP, approximately 0.993), ActiveMonths
(with FrequencyInvoices, approximately 0.962), and median
basket size (with mean basket size, approximately 0.978).

K AND SCALER SELECTION

The selected configuration uses K=3 and StandardScaler.

The selected configuration achieved a validation silhouette
of 0.414622, the highest validation silhouette among the
72 tested experiment runs.

The Elbow Method was assessed using normalized inertia per
training customer. The curve showed a substantial reduction
from K=2 to K=3, followed by smaller incremental reductions
as K increased. This suggests an elbow around K=3.

The Silhouette comparison also achieved its highest
validation value at K=3. Together, both diagnostics
support the three-cluster solution within the tested range.

StandardScaler achieved a validation silhouette of 0.414622,
compared with 0.414168 for RobustScaler under the same
all-purchases, Core RFM, K=3 configuration.

The Standard-versus-Robust Adjusted Rand Index was 0.981155,
indicating highly similar customer assignments between the
two scaling approaches.

The three-cluster solution also retained a minimum validation
cluster share of approximately 23.75%, avoiding very small
validation clusters in the selected configuration.

These results support the selected configuration within
the tested experiment design. They do not establish that
K=3 or StandardScaler is universally optimal.

FINAL PACKAGE VALIDATION

Model/scaler compatibility: PASS
Customer assignments tested: {len(a)}
Predictions matching saved assignments: {matches}
Prediction mismatches: {mismatches}
Reproducibility: PASS

This is a same-dataset artifact consistency check, not
independent external validation.


VALIDATION SELECTION CAVEAT

The same validation partition of 859 customers was used
to compare the 72 experiment configurations and select
the highest-scoring candidate.

Therefore, the reported validation silhouette is a
model-selection metric, not an untouched final test estimate.

Independent external validation using a new customer sample
or a later time period was not conducted.

The selected model should be evaluated on new data
before claiming out-of-sample generalization.

MODEL SELECTION AND INTERPRETATION NOTES

The selected configuration is K-Means / Core RFM /
StandardScaler / K=3, based on the comparative experiments
and internal clustering evaluation metrics.

This selection is supported within the tested data and
evaluation design. It does not establish universal
superiority or guarantee performance on future customers.

Before applying the segments to business actions, the
project team should confirm that the segment profiles
align with the project's business problem and objectives.

The 79.34% net monetary contribution for Cluster 1 applies
only to the 4,293 included customer records, not total
business revenue including unidentified customers.

Long Recency alone does not prove permanent customer churn.
Cluster IDs are arbitrary and segment names are descriptive.
TradeStyleProxy is not a selected model feature.
CancellationInvoiceRatePct is a count ratio, not a probability
or a revenue cancellation rate.

The model evaluation uses internal clustering metrics and
a customer-level validation partition. No ground-truth
customer segment labels are available.

Business recommendations belong to Stage 7.
"""

    (OUT / "06_reports/rfm_final_technical_report.txt").write_text(
        original.rstrip() + addendum,
        encoding="utf-8"
    )

    # Save a machine-readable package manifest.
    manifest = {
        "project": "Gift Galore - Stage 5 RFM Clustering",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "Selected based on comparative experiments and internal clustering metrics",
        "model": {
            "algorithm": "KMeans",
            "population": bundle.get("population"),
            "candidate": bundle.get("candidate"),
            "scaler": bundle.get("scaler_name"),
            "clusters": int(model.n_clusters),
            "features": features
        },
        "customer_count": len(a),
        "cluster_counts": cluster_counts,
        "partition_counts": partition_counts,
        "reproducibility": {
            "matches": matches,
            "mismatches": mismatches,
            "pass": mismatches == 0
        },
        "software": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__
        },
        "validation_scope": "Same-dataset consistency check; not independent external validation"
    }

    (OUT / "rfm_final_package_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    (OUT / "README.txt").write_text(
        "GIFT GALORE - STAGE 5 RFM FINAL DELIVERABLES\n\n"
        "01_model: selected K-Means model bundle and scaler.\n"
        "02_data: source data, customer assignments, and cluster profiles.\n"
        "03_evaluation: final metrics and package validation checks.\n"
        "04_figures: cluster profiles, EDA, Elbow, and Silhouette figures.\n"
        "05_evidence: K-Means experiments, algorithm comparison, DBSCAN grid, preparation, and contract evidence.\n"
        "06_reports: source profiling report and final technical report.\n"
        "07_reproducibility_scripts: copies of the RFM scripts (01-08) and requirements.\n\n"
        "ALGORITHM COMPARISON\n"
        "K-Means, Agglomerative Clustering (Ward), and Gaussian Mixture were compared using K=3.\n"
        "DBSCAN was evaluated over 15 combinations of eps and min_samples.\n"
        "Ward validation assignments use nearest training centroids because Ward has no native predict() method.\n"
        "DBSCAN silhouette excludes noise observations and is not directly comparable with fixed-K validation scores.\n\n"
        "MODEL AND VALIDATION STATUS\n"
        "Selected model: K-Means / Core RFM / StandardScaler / K=3.\n"
        "Model status: Selected based on comparative experiments and internal clustering metrics.\n"
        "Business note: Confirm segment usefulness against project objectives before action.\n"
        "The 859-customer validation partition was used for model selection; it is not an untouched independent test set.\n"
        "The prediction consistency check is a same-dataset artifact check, not independent external validation.\n\n"
        "REPRODUCIBILITY NOTE\n"
        "The scripts in 07_reproducibility_scripts are provided as copies for audit and reference.\n"
        "Run the original scripts from Stage5_Data_Mining/01_RFM_Clustering, where their source data and output folders are located.\n"
        "Do not run the copied scripts from inside this final package folder.\n",
        encoding="utf-8"
    )

    print("\n[PASS] Model and scaler compatibility.")
    print("[PASS] 4,293 unique customer assignments.")
    print(f"[PASS] Reproducibility: {matches}/{len(a)}; mismatches={mismatches}.")
    print("[PASS] Final files packaged.")
    print("\nRFM FINAL DELIVERABLES COMPLETED.")
    print(f"Output directory: {OUT}")
    print(f"Files created: {sum(p.is_file() for p in OUT.rglob('*'))}")


if __name__ == "__main__":
    main()
