
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.metrics import adjusted_rand_score


# ============================================================
# GIFT GALORE - STAGE 5
# RFM CUSTOMER PROFILING
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_PATH = BASE_DIR / "customer_rfm.csv"

EXPERIMENT_DIR = (
    BASE_DIR / "kmeans_experiment_outputs"
)

ASSIGNMENTS_PATH = (
    EXPERIMENT_DIR / "cluster_assignments.csv"
)

METRICS_PATH = (
    EXPERIMENT_DIR / "kmeans_metrics.csv"
)

ARI_PATH = (
    EXPERIMENT_DIR / "bulk_cluster_sensitivity_ari.csv"
)

SPLIT_PATH = (
    BASE_DIR
    / "preparation_outputs"
    / "split_assignments.csv"
)

OUTPUT_DIR = BASE_DIR / "customer_profiling_outputs"

FIGURE_DIR = OUTPUT_DIR / "figures"


# Selected RFM model
POPULATION = "all_purchases"

CANDIDATE = "candidate_A_core_rfm"

SCALER = "standard"

K = 3

CLUSTER_NAMES = {
    0: "Regular / Moderate-value Active",
    1: "High-value Frequent Active",
    2: "Long-lapsed / Low-frequency",
}


# ============================================================
# 1. LOAD AND VALIDATE FILES
# ============================================================

def main():

    for path in [
        DATA_PATH,
        ASSIGNMENTS_PATH,
        METRICS_PATH,
        ARI_PATH,
        SPLIT_PATH,
    ]:

        if not path.exists():
            raise FileNotFoundError(
                f"Missing required file: {path}"
            )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    FIGURE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    raw = pd.read_csv(DATA_PATH)

    assignments = pd.read_csv(
        ASSIGNMENTS_PATH
    )

    metrics = pd.read_csv(
        METRICS_PATH
    )

    bulk_ari = pd.read_csv(
        ARI_PATH
    )

    split = pd.read_csv(
        SPLIT_PATH
    )

    print("=" * 62)
    print("GIFT GALORE - RFM CUSTOMER PROFILING")
    print("=" * 62)

    # --------------------------------------------------------
    # Input integrity
    # --------------------------------------------------------

    for name, df in [
        ("Raw customer data", raw),
        ("Assignments", assignments),
        ("Split", split),
    ]:

        if df["CustomerKey"].isna().any():
            raise ValueError(
                f"{name}: missing CustomerKey."
            )

        if df["CustomerKey"].duplicated().any():
            raise ValueError(
                f"{name}: duplicate CustomerKey."
            )

    if len(raw) != 4293:
        raise ValueError(
            "Expected 4,293 original customers."
        )


    train_column = (
        f"{POPULATION}__{CANDIDATE}__"
        f"{SCALER}__k{K}__train"
    )
    validation_column = (
        f"{POPULATION}__{CANDIDATE}__"
        f"{SCALER}__k{K}__validation"
    )
    robust_train_col = (
        f"{POPULATION}__{CANDIDATE}__"
        f"robust__k{K}__train"
    )
    robust_validation_col = (
        f"{POPULATION}__{CANDIDATE}__"
        f"robust__k{K}__validation"
    )
    required_assignment_columns = [
        "CustomerKey",
        train_column,
        validation_column,
        robust_train_col,
        robust_validation_col,
    ]
    missing_assignment_columns = [
        col for col in required_assignment_columns
        if col not in assignments.columns
    ]
    if missing_assignment_columns:
        raise ValueError(
            "Missing assignment columns: "
            f"{missing_assignment_columns}"
        )
    assignment_data = assignments[
        required_assignment_columns
    ].merge(
        split[
            ["CustomerKey", "partition"]
        ],
        on="CustomerKey",
        how="inner",
        validate="one_to_one"
    )

    # Validate assignment row count

    if len(assignment_data) != len(raw):
        raise ValueError(
            "Assignment and raw customer row counts differ."
        )

    # Reconstruct the correct cluster label
    # according to each customer's partition

    cluster_labels = np.where(
        assignment_data["partition"].eq("train"),
        assignment_data[train_column],
        assignment_data[validation_column]
    )

    if pd.isna(cluster_labels).any():
        raise ValueError(
            "Missing cluster assignments detected."
        )

    assignment_data["cluster_id"] = (
        cluster_labels.astype(int)
    )

    if set(assignment_data["cluster_id"]) != {0, 1, 2}:
        raise ValueError(
            "Expected exactly three populated clusters."
        )

    # --------------------------------------------------------
    # 3. JOIN ORIGINAL BUSINESS FEATURES
    # --------------------------------------------------------

    data = raw.merge(
        assignment_data[
            [
                "CustomerKey",
                "partition",
                "cluster_id"
            ]
        ],
        on="CustomerKey",
        how="inner",
        validate="one_to_one"
    )

    if len(data) != 4293:
        raise ValueError(
            "Customer join did not preserve all 4,293 records."
        )

    data["cluster_name"] = (
        data["cluster_id"].map(CLUSTER_NAMES)
    )

    # Save individual customer assignments.
    # Original RFM attributes remain unchanged.

    data.to_csv(
        OUTPUT_DIR / "customer_segment_assignments.csv",
        index=False
    )

    print("\n[PASS] Customer assignments reconstructed.")
    print("[PASS] Original customer attributes joined.")

    # --------------------------------------------------------
    # 4. FULL CUSTOMER SEGMENT PROFILE
    # --------------------------------------------------------

    total_net = data["MonetaryNetGBP"].sum()

    total_gross = data["GrossSalesGBP"].sum()

    records = []

    for cluster_id, group in data.groupby(
        "cluster_id",
        sort=True
    ):

        net_sum = group["MonetaryNetGBP"].sum()

        gross_sum = group["GrossSalesGBP"].sum()

        record = {

            "cluster_id": cluster_id,

            "cluster_name": CLUSTER_NAMES[cluster_id],

            "customers": len(group),

            "customer_share_pct": (
                len(group) / len(data) * 100
            ),

            "recency_mean": group["RecencyDays"].mean(),

            "recency_median": group["RecencyDays"].median(),

            "recency_q25": group["RecencyDays"].quantile(.25),

            "recency_q75": group["RecencyDays"].quantile(.75),

            "frequency_mean": group["FrequencyInvoices"].mean(),

            "frequency_median": group["FrequencyInvoices"].median(),

            "frequency_q25": group["FrequencyInvoices"].quantile(.25),

            "frequency_q75": group["FrequencyInvoices"].quantile(.75),

            "monetary_mean": group["MonetaryNetGBP"].mean(),

            "monetary_median": group["MonetaryNetGBP"].median(),

            "net_monetary_total_gbp": net_sum,

            "net_monetary_contribution_pct": (
                net_sum / total_net * 100
            ),

            "gross_sales_total_gbp": gross_sum,

            "gross_sales_contribution_pct": (
                gross_sum / total_gross * 100
            ),

            "customer_aov_median": (
                group["CustomerAOV_GBP"].median()
            ),

            "mean_basket_median": (
                group["MeanBasketSKUs"].median()
            ),

            "category_breadth_median": (
                group["CategoryBreadth"].median()
            ),

            "active_months_median": (
                group["ActiveMonths"].median()
            ),

            "cancellation_invoice_rate_median_pct": (
                group["CancellationInvoiceRatePct"].median()
            ),

            "cancellation_invoice_rate_mean_pct": (
                group["CancellationInvoiceRatePct"].mean()
            ),

            "cancellation_invoices_total": (
                group["CancellationInvoices"].sum()
            ),
        }

        records.append(record)

    profile = pd.DataFrame(records)

    profile.to_csv(
        OUTPUT_DIR / "customer_cluster_profile.csv",
        index=False
    )

    # --------------------------------------------------------
    # 5. DETAILED FEATURE DISTRIBUTIONS
    # --------------------------------------------------------

    profile_features = [

        "RecencyDays",

        "FrequencyInvoices",

        "MonetaryNetGBP",

        "GrossSalesGBP",

        "CustomerAOV_GBP",

        "MeanBasketSKUs",

        "MedianBasketSKUs",

        "CategoryBreadth",

        "ActiveMonths",

        "ValidSalesUnits",

        "CancellationAbsGBP",

        "CancellationInvoiceRatePct",
    ]

    quantile_records = []

    for cluster_id, group in data.groupby(
        "cluster_id",
        sort=True
    ):

        for feature in profile_features:

            series = group[feature].astype(float)

            quantile_records.append({

                "cluster_id": cluster_id,

                "cluster_name": CLUSTER_NAMES[cluster_id],

                "feature": feature,

                "count": series.count(),

                "mean": series.mean(),

                "std": series.std(),

                "min": series.min(),

                "q25": series.quantile(.25),

                "median": series.median(),

                "q75": series.quantile(.75),

                "q95": series.quantile(.95),

                "max": series.max(),
            })

    detailed = pd.DataFrame(quantile_records)

    detailed.to_csv(
        OUTPUT_DIR / "cluster_feature_distributions.csv",
        index=False
    )

    # --------------------------------------------------------
    # 6. TRAIN / VALIDATION CLUSTER COMPARISON
    # --------------------------------------------------------

    partition_profile = (
        data.groupby(
            ["partition", "cluster_id"]
        )
        .size()
        .rename("customers")
        .reset_index()
    )

    partition_totals = (
        data.groupby("partition")
        .size()
        .to_dict()
    )

    partition_profile["partition_total"] = (
        partition_profile["partition"].map(
            partition_totals
        )
    )

    partition_profile["share_pct"] = (
        partition_profile["customers"]
        / partition_profile["partition_total"]
        * 100
    )

    partition_profile["cluster_name"] = (
        partition_profile["cluster_id"]
        .map(CLUSTER_NAMES)
    )

    partition_profile.to_csv(
        OUTPUT_DIR / "train_validation_cluster_profile.csv",
        index=False
    )

    # --------------------------------------------------------
    # 7. SCALER AND BULK SENSITIVITY EVIDENCE
    # --------------------------------------------------------

    selected_metrics = metrics[
        metrics["population"].eq(POPULATION)
        & metrics["candidate"].eq(CANDIDATE)
        & metrics["scaler"].eq(SCALER)
        & metrics["k"].eq(K)
    ]

    selected_bulk_ari = bulk_ari[
        bulk_ari["candidate"].eq(CANDIDATE)
        & bulk_ari["scaler"].eq(SCALER)
        & bulk_ari["k"].eq(K)
    ]

    if (
        len(selected_metrics) != 1
        or len(selected_bulk_ari) != 1
    ):

        raise ValueError(
            "Could not identify selected model evidence."
        )

    robust_train_col = (
        f"{POPULATION}__{CANDIDATE}__"
        f"robust__k{K}__train"
    )

    robust_validation_col = (
        f"{POPULATION}__{CANDIDATE}__"
        f"robust__k{K}__validation"
    )

    robust_labels = np.where(
        assignment_data["partition"].eq("train"),
        assignment_data[robust_train_col],
        assignment_data[robust_validation_col]
    )

    standard_robust_ari = adjusted_rand_score(
        assignment_data["cluster_id"],
        robust_labels.astype(int)
    )

    model_row = selected_metrics.iloc[0]

    bulk_row = selected_bulk_ari.iloc[0]

    evidence = pd.DataFrame([{

        "candidate": CANDIDATE,

        "scaler": SCALER,

        "k": K,

        "training_silhouette_sampled":
            model_row["training_silhouette_sampled"],

        "validation_silhouette":
            model_row["validation_silhouette"],

        "davies_bouldin_train":
            model_row["davies_bouldin_train"],

        "calinski_harabasz_train":
            model_row["calinski_harabasz_train"],

        "minimum_train_cluster_pct":
            model_row["minimum_train_cluster_pct"],

        "minimum_validation_cluster_pct":
            model_row["minimum_validation_cluster_pct"],

        "bulk_sensitivity_overall_ari":
            bulk_row["overall_adjusted_rand_index"],

        "bulk_sensitivity_train_ari":
            bulk_row["training_adjusted_rand_index"],

        "bulk_sensitivity_validation_ari":
            bulk_row["validation_adjusted_rand_index"],

        "standard_vs_robust_ari":
            standard_robust_ari,

    }])

    evidence.to_csv(
        OUTPUT_DIR / "selected_model_evidence.csv",
        index=False
    )

    # --------------------------------------------------------
    # 8. CUSTOMER SHARE CHART
    # --------------------------------------------------------

    plt.figure(figsize=(9, 5))

    plt.bar(
        profile["cluster_name"],
        profile["customer_share_pct"]
    )

    plt.ylabel("Customer share (%)")

    plt.title("Customer Distribution by Segment")

    plt.xticks(
        rotation=12,
        ha="right"
    )

    plt.grid(
        axis="y",
        alpha=.2
    )

    plt.tight_layout()

    plt.savefig(
        FIGURE_DIR / "customer_segment_shares.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close()

    # --------------------------------------------------------
    # 9. NET MONETARY CONTRIBUTION CHART
    # --------------------------------------------------------

    plt.figure(figsize=(9, 5))

    plt.bar(
        profile["cluster_name"],
        profile["net_monetary_contribution_pct"]
    )

    plt.ylabel("Net Monetary Contribution (%)")

    plt.title("Net Monetary Contribution by Segment")

    plt.xticks(
        rotation=12,
        ha="right"
    )

    plt.grid(
        axis="y",
        alpha=.2
    )

    plt.tight_layout()

    plt.savefig(
        FIGURE_DIR / "net_monetary_contribution.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close()

    # --------------------------------------------------------
    # 10. RFM MEDIAN CHARTS
    # --------------------------------------------------------

    chart_features = [
        ("RecencyDays", "Median Recency by Segment"),
        ("FrequencyInvoices", "Median Frequency by Segment"),
        ("MonetaryNetGBP", "Median Net Monetary by Segment"),
    ]

    for feature, title in chart_features:

        values = (
            data.groupby("cluster_id")[feature]
            .median()
        )

        plt.figure(figsize=(8, 5))

        plt.bar(
            [
                CLUSTER_NAMES[x]
                for x in values.index
            ],
            values.values
        )

        plt.title(title)

        plt.ylabel(feature)

        plt.xticks(
            rotation=12,
            ha="right"
        )

        plt.grid(
            axis="y",
            alpha=.2
        )

        plt.tight_layout()

        plt.savefig(
            FIGURE_DIR / f"{feature}_median_by_cluster.png",
            dpi=180,
            bbox_inches="tight"
        )

        plt.close()

    # --------------------------------------------------------
    # 11. FREQUENCY VS MONETARY SCATTER
    # --------------------------------------------------------

    plt.figure(figsize=(9, 6))

    for cluster_id, group in data.groupby("cluster_id"):

        plt.scatter(
            group["FrequencyInvoices"],
            group["MonetaryNetGBP"],
            s=12,
            alpha=.45,
            label=CLUSTER_NAMES[cluster_id]
        )

    plt.xlabel("Frequency Invoices")

    plt.ylabel("Net Monetary GBP")

    plt.title("Customer Segments - Frequency vs Net Monetary")

    plt.legend()

    plt.grid(alpha=.2)

    plt.tight_layout()

    plt.savefig(
        FIGURE_DIR / "frequency_vs_monetary.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close()

    # --------------------------------------------------------
    # 12. REPORT
    # --------------------------------------------------------

    lines = [

        "GIFT GALORE - STAGE 5",

        "RFM CUSTOMER PROFILING REPORT",

        "=" * 60,

        "",

       "SELECTED RFM MODEL:",

        "Algorithm: K-Means",

        "Feature Candidate: Core RFM",

        "Scaler: StandardScaler",

        "Clusters: 3",

        "",

        "MODEL EVALUATION:",

        (
            "Validation Silhouette: "
            f"{model_row['validation_silhouette']:.6f}"
        ),

        (
            "Training Silhouette (sampled): "
            f"{model_row['training_silhouette_sampled']:.6f}"
        ),

        (
            "Davies-Bouldin: "
            f"{model_row['davies_bouldin_train']:.6f}"
        ),

        (
            "Bulk Sensitivity Overall ARI: "
            f"{bulk_row['overall_adjusted_rand_index']:.6f}"
        ),

        (
            "Standard vs Robust ARI: "
            f"{standard_robust_ari:.6f}"
        ),

        "",

        "CUSTOMER SEGMENT PROFILES:",

    ]

    for _, row in profile.iterrows():

        lines.extend([

            "",

            f"Cluster {int(row['cluster_id'])}: "
            f"{row['cluster_name']}",

            f"Customers: {int(row['customers']):,}",

            f"Customer Share: {row['customer_share_pct']:.2f}%",

            f"Median Recency: {row['recency_median']:.2f} days",

            f"Median Frequency: {row['frequency_median']:.2f} invoices",

            f"Median Net Monetary: "
            f"GBP {row['monetary_median']:.2f}",

            f"Net Monetary Contribution: "
            f"{row['net_monetary_contribution_pct']:.2f}%",

        ])

    lines.extend([

        "",

        "IMPORTANT INTERPRETATION NOTES:",

        "Cluster numbers are arbitrary identifiers.",

        "Segment names are descriptive and provisional.",

        (
            "A long Recency value does not independently "
            "prove permanent customer churn."
        ),

        (
            "Cluster profiles describe observed customer "
            "behaviour and are not causal findings."
        ),

        (
            "Final business recommendations belong to Stage 7."
        ),

    ])

    (OUTPUT_DIR / "customer_profiling_report.txt").write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    print("\n[PASS] Customer-level assignments exported.")

    print("[PASS] Cluster profiles generated.")

    print("[PASS] Feature quantiles generated.")

    print("[PASS] Training/validation cluster composition checked.")

    print("[PASS] Model and sensitivity evidence saved.")

    print("[PASS] Profiling figures generated.")

    print("\n" + "=" * 62)

    print("RFM CUSTOMER PROFILING COMPLETED SUCCESSFULLY")

    print("=" * 62)

    print(f"\nCustomers: {len(data):,}")

    print(f"Clusters: {K}")

    print(f"\nOutput directory: {OUTPUT_DIR}")


if __name__ == "__main__":

    main()
