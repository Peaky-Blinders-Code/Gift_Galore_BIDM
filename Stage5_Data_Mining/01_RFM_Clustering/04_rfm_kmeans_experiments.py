
from __future__ import annotations

import json
import warnings
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn

from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
    adjusted_rand_score,
)
from sklearn.preprocessing import StandardScaler, RobustScaler
from sklearn.exceptions import ConvergenceWarning


# ============================================================
# GIFT GALORE - STAGE 5
# RFM K-MEANS EXPERIMENTS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_DATA = BASE_DIR / "customer_rfm.csv"

EXBULK_DATA = (
    BASE_DIR
    / "contract_review_outputs"
    / "customer_rfm_excluding_bulk_pairs.csv"
)

SPLIT_FILE = (
    BASE_DIR
    / "preparation_outputs"
    / "split_assignments.csv"
)

OUTPUT_DIR = BASE_DIR / "kmeans_experiment_outputs"

FIGURE_DIR = OUTPUT_DIR / "figures"

MODEL_DIR = OUTPUT_DIR / "models"


# ------------------------------------------------------------
# Experiment configuration
# ------------------------------------------------------------

RANDOM_STATE = 42

K_VALUES = range(2, 11)

N_INIT = 20

MAX_ITER = 500

TRAIN_SILHOUETTE_SAMPLE = 1000


CANDIDATES = {
    "candidate_A_core_rfm": [
        "RecencyDays",
        "FrequencyInvoices_log1p",
        "MonetaryNetGBP_signed_log1p",
    ],

    "candidate_B_rfm_behavior": [
        "RecencyDays",
        "FrequencyInvoices_log1p",
        "MonetaryNetGBP_signed_log1p",
        "CategoryBreadth",
        "MeanBasketSKUs_log1p",
    ],
}


SCALERS = {
    "standard": StandardScaler,

    "robust": RobustScaler,
}


# ============================================================
# 1. INPUT VALIDATION
# ============================================================

def validate_inputs():

    for path in [
        DEFAULT_DATA,
        EXBULK_DATA,
        SPLIT_FILE,
    ]:

        if not path.exists():
            raise FileNotFoundError(
                f"Required file not found: {path}"
            )

    default_df = pd.read_csv(DEFAULT_DATA)

    exbulk_df = pd.read_csv(EXBULK_DATA)

    split_df = pd.read_csv(SPLIT_FILE)

    if len(default_df) != 4293:
        raise ValueError(
            "Default RFM must contain 4,293 customers."
        )

    if len(exbulk_df) != 4292:
        raise ValueError(
            "Ex-bulk RFM must contain 4,292 customers."
        )

    for name, df in [
        ("Default", default_df),
        ("Ex-bulk", exbulk_df),
        ("Split", split_df),
    ]:

        if df["CustomerKey"].isna().any():
            raise ValueError(
                f"{name}: missing CustomerKey."
            )

        if df["CustomerKey"].duplicated().any():
            raise ValueError(
                f"{name}: duplicate CustomerKey."
            )

    if set(split_df["partition"]) != {
        "train", "validation"
    }:
        raise ValueError(
            "Unexpected partition labels."
        )

    default_keys = set(default_df.CustomerKey)

    exbulk_keys = set(exbulk_df.CustomerKey)

    split_keys = set(split_df.CustomerKey)

    if default_keys != split_keys:
        raise ValueError(
            "Split assignments do not match default customers."
        )

    if not exbulk_keys.issubset(default_keys):
        raise ValueError(
            "Ex-bulk contains unexpected CustomerKeys."
        )

    removed_keys = default_keys - exbulk_keys

    if len(removed_keys) != 1:
        raise ValueError(
            "Expected exactly one customer without "
            "a non-bulk valid purchase."
        )

    return default_df, exbulk_df, split_df, removed_keys


# ============================================================
# 2. DETERMINISTIC FEATURE TRANSFORMATIONS
# ============================================================

def build_feature_matrix(df):

    required = [
        "CustomerKey",
        "RecencyDays",
        "FrequencyInvoices",
        "MonetaryNetGBP",
        "CategoryBreadth",
        "MeanBasketSKUs",
    ]

    missing = sorted(
        set(required) - set(df.columns)
    )

    if missing:
        raise ValueError(
            f"Missing feature columns: {missing}"
        )

    result = pd.DataFrame(index=df.index)

    result["RecencyDays"] = (
        pd.to_numeric(
            df["RecencyDays"],
            errors="raise"
        ).astype(float)
    )

    frequency = pd.to_numeric(
        df["FrequencyInvoices"],
        errors="raise"
    ).astype(float)

    monetary = pd.to_numeric(
        df["MonetaryNetGBP"],
        errors="raise"
    ).astype(float)

    category = pd.to_numeric(
        df["CategoryBreadth"],
        errors="raise"
    ).astype(float)

    basket = pd.to_numeric(
        df["MeanBasketSKUs"],
        errors="raise"
    ).astype(float)

    if (
        (frequency < 0).any()
        or (category < 0).any()
        or (basket < 0).any()
        or (result["RecencyDays"] < 0).any()
    ):
        raise ValueError(
            "Unexpected negative values in nonnegative features."
        )

    # Fixed mathematical transformations.
    # They estimate no population-level parameters.

    result["FrequencyInvoices_log1p"] = np.log1p(
        frequency
    )

    # Signed Log1p preserves negative monetary values.

    result["MonetaryNetGBP_signed_log1p"] = (
        np.sign(monetary) * np.log1p(np.abs(monetary))
    )

    result["CategoryBreadth"] = category

    result["MeanBasketSKUs_log1p"] = np.log1p(
        basket
    )

    if not np.isfinite(
        result.to_numpy(dtype=float)
    ).all():

        raise ValueError(
            "Non-finite values in feature matrix."
        )

    return result


# ============================================================
# 3. METRIC HELPERS
# ============================================================

def safe_silhouette(x, labels, sample_size=None):

    unique_labels = np.unique(labels)

    if (
        len(unique_labels) < 2
        or len(unique_labels) >= len(labels)
    ):

        return np.nan

    try:

        if sample_size is not None:

            size = min(sample_size, len(labels))

            return float(
                silhouette_score(
                    x,
                    labels,
                    sample_size=size,
                    random_state=RANDOM_STATE,
                )
            )

        return float(
            silhouette_score(x, labels)
        )

    except ValueError:

        return np.nan


def calculate_cluster_sizes(
    labels,
    keys,
    population,
    candidate,
    scaler_name,
    k,
    partition,
):

    counts = np.bincount(
        labels,
        minlength=k
    )

    records = []

    total = len(labels)

    for cluster_id, count in enumerate(counts):

        records.append({

            "population": population,

            "candidate": candidate,

            "scaler": scaler_name,

            "k": k,

            "partition": partition,

            "cluster": cluster_id,

            "customers": int(count),

            "percentage": float(
                count / total * 100
            ),

            "partition_total": total,
        })

    return records


# ============================================================
# 4. RUN ONE K-MEANS EXPERIMENT
# ============================================================

def run_one_experiment(
    population,
    candidate,
    scaler_name,
    k,
    x_train,
    x_validation,
    train_keys,
    validation_keys,
):

    scaler_class = SCALERS[scaler_name]

    feature_columns = CANDIDATES[candidate]

    # Fit scaler ONLY on training customers.

    scaler = scaler_class()

    x_train_scaled = scaler.fit_transform(
        x_train[feature_columns]
    )

    # Apply unchanged scaler to validation customers.

    x_validation_scaled = scaler.transform(
        x_validation[feature_columns]
    )

    if (
        not np.isfinite(x_train_scaled).all()
        or not np.isfinite(x_validation_scaled).all()
    ):

        raise ValueError(
            "Non-finite scaled feature values."
        )

    unique_training_rows = np.unique(
        x_train_scaled,
        axis=0
    ).shape[0]

    if k > unique_training_rows:

        raise ValueError(
            f"k={k} exceeds unique training observations."
        )

    model = KMeans(
        n_clusters=k,

        random_state=RANDOM_STATE,

        n_init=N_INIT,

        max_iter=MAX_ITER,

        algorithm="lloyd",
    )

    with warnings.catch_warnings(record=True) as caught:

        warnings.simplefilter("always")

        warnings.simplefilter(
            "always",
            ConvergenceWarning
        )

        train_labels = model.fit_predict(
            x_train_scaled
        )

    validation_labels = model.predict(
        x_validation_scaled
    )

    actual_train_clusters = len(
        np.unique(train_labels)
    )

    actual_validation_clusters = len(
        np.unique(validation_labels)
    )

    train_silhouette = safe_silhouette(
        x_train_scaled,
        train_labels,
        sample_size=TRAIN_SILHOUETTE_SAMPLE,
    )

    validation_silhouette = safe_silhouette(
        x_validation_scaled,
        validation_labels,
    )

    if actual_train_clusters >= 2:

        db_index = float(
            davies_bouldin_score(
                x_train_scaled,
                train_labels
            )
        )

        ch_index = float(
            calinski_harabasz_score(
                x_train_scaled,
                train_labels
            )
        )

    else:

        db_index = np.nan

        ch_index = np.nan

    distances = model.transform(
        x_validation_scaled
    )

    validation_mean_nearest_centroid_sq_distance = float(
        np.mean(
            np.min(distances ** 2, axis=1)
        )
    )

    train_counts = np.bincount(
        train_labels,
        minlength=k
    )

    validation_counts = np.bincount(
        validation_labels,
        minlength=k
    )

    metric_row = {

        "population": population,

        "candidate": candidate,

        "scaler": scaler_name,

        "k": k,

        "actual_train_clusters": actual_train_clusters,

        "actual_validation_clusters": actual_validation_clusters,

        "training_customers": len(train_keys),

        "validation_customers": len(validation_keys),

        "inertia": float(model.inertia_),

        "inertia_per_training_customer": float(
            model.inertia_ / len(train_keys)
        ),

        "training_silhouette_sampled": train_silhouette,

        "validation_silhouette": validation_silhouette,

        "davies_bouldin_train": db_index,

        "calinski_harabasz_train": ch_index,

        "validation_mean_nearest_centroid_sq_distance":
            validation_mean_nearest_centroid_sq_distance,

        "minimum_train_cluster_customers": int(
            train_counts.min()
        ),

        "minimum_validation_cluster_customers": int(
            validation_counts.min()
        ),

        "minimum_train_cluster_pct": float(
            train_counts.min() / len(train_keys) * 100
        ),

        "minimum_validation_cluster_pct": float(
            validation_counts.min() / len(validation_keys) * 100
        ),

        "convergence_warnings": " | ".join(
            str(w.message) for w in caught
        ),

        "model_iterations": int(model.n_iter_),
    }

    # Store train and validation assignments.

    train_assignment = pd.Series(
        train_labels,
        index=np.asarray(train_keys),
    )

    validation_assignment = pd.Series(
        validation_labels,
        index=np.asarray(validation_keys),
    )

    # Save model and scaler together.

    artifact_name = (
        f"{population}__{candidate}__"
        f"{scaler_name}__k{k:02d}.joblib"
    )

    artifact = {

        "model": model,

        "scaler": scaler,

        "features": feature_columns,

        "population": population,

        "candidate": candidate,

        "scaler_name": scaler_name,

        "k": k,

        "random_state": RANDOM_STATE,

        "n_init": N_INIT,
    }

    joblib.dump(
        artifact,
        MODEL_DIR / artifact_name
    )

    sizes = []

    sizes.extend(
        calculate_cluster_sizes(
            train_labels,
            train_keys,
            population,
            candidate,
            scaler_name,
            k,
            "train",
        )
    )

    sizes.extend(
        calculate_cluster_sizes(
            validation_labels,
            validation_keys,
            population,
            candidate,
            scaler_name,
            k,
            "validation",
        )
    )

    return (
        metric_row,
        sizes,
        train_assignment,
        validation_assignment,
    )


# ============================================================
# 5. MAIN EXPERIMENT LOOP
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    FIGURE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)

    print("GIFT GALORE - RFM K-MEANS EXPERIMENTS")

    print("=" * 65)

    (
        default_df,
        exbulk_df,
        split_df,
        removed_keys,
    ) = validate_inputs()

    print("\n[PASS] All input files validated.")

    print(
        f"Customers excluded from ex-bulk population: "
        f"{sorted(removed_keys)}"
    )

    # Use the existing Stage 5 split assignments.
    # The same common customers retain their original partition.

    split_map = (
        split_df
        .set_index("CustomerKey")["partition"]
    )

    populations = {

        "all_purchases": default_df,

        "excluding_bulk": exbulk_df,
    }

    metric_records = []

    cluster_size_records = []

    assignment_store = {}

    total_runs = 0

    for population, raw_df in populations.items():

        data = raw_df.copy()

        data["partition"] = (
            data["CustomerKey"].map(split_map)
        )

        if data["partition"].isna().any():

            raise ValueError(
                f"{population}: missing split assignment."
            )

        train_df = (
            data[data.partition.eq("train")]
            .sort_values("CustomerKey")
            .reset_index(drop=True)
        )

        validation_df = (
            data[data.partition.eq("validation")]
            .sort_values("CustomerKey")
            .reset_index(drop=True)
        )

        if (
            set(train_df.CustomerKey)
            .intersection(set(validation_df.CustomerKey))
        ):

            raise RuntimeError(
                "Customer leakage between partitions."
            )

        x_train_all = build_feature_matrix(
            train_df
        )

        x_validation_all = build_feature_matrix(
            validation_df
        )

        print("\n" + "-" * 55)

        print(f"POPULATION: {population}")

        print(
            f"Training: {len(train_df):,} | "
            f"Validation: {len(validation_df):,}"
        )

        train_keys = train_df.CustomerKey.to_numpy()

        validation_keys = (
            validation_df.CustomerKey.to_numpy()
        )

        for candidate, feature_columns in CANDIDATES.items():

            for scaler_name in SCALERS:

                print(
                    f"\nRunning {candidate} | "
                    f"{scaler_name}"
                )

                x_train = x_train_all[feature_columns]

                x_validation = (
                    x_validation_all[feature_columns]
                )

                for k in K_VALUES:

                    (
                        metrics,
                        sizes,
                        train_assignment,
                        validation_assignment,
                    ) = run_one_experiment(
                        population,
                        candidate,
                        scaler_name,
                        k,
                        x_train,
                        x_validation,
                        train_keys,
                        validation_keys,
                    )

                    metric_records.append(metrics)

                    cluster_size_records.extend(sizes)

                    train_column = (
                        f"{population}__{candidate}__"
                        f"{scaler_name}__k{k}__train"
                    )

                    validation_column = (
                        f"{population}__{candidate}__"
                        f"{scaler_name}__k{k}__validation"
                    )

                    assignment_store[train_column] = (
                        train_assignment
                    )

                    assignment_store[validation_column] = (
                        validation_assignment
                    )

                    total_runs += 1

                print(
                    f"[PASS] {candidate} | "
                    f"{scaler_name} completed."
                )

    # --------------------------------------------------------
    # SAVE METRICS
    # --------------------------------------------------------

    metrics_df = pd.DataFrame(metric_records)

    metrics_df.to_csv(
        OUTPUT_DIR / "kmeans_metrics.csv",
        index=False
    )

    cluster_sizes_df = pd.DataFrame(
        cluster_size_records
    )

    cluster_sizes_df.to_csv(
        OUTPUT_DIR / "cluster_sizes.csv",
        index=False
    )

    # --------------------------------------------------------
    # SAVE CUSTOMER ASSIGNMENTS
    # --------------------------------------------------------

    all_customer_keys = sorted(
        set(default_df.CustomerKey)
    )

    assignment_df = pd.DataFrame({

        "CustomerKey": all_customer_keys

    })

    for column, series in assignment_store.items():

        assignment_df[column] = (
            assignment_df.CustomerKey.map(series)
        )

    assignment_df.to_csv(
        OUTPUT_DIR / "cluster_assignments.csv",
        index=False
    )

    # --------------------------------------------------------
    # 6. BULK SENSITIVITY: ADJUSTED RAND INDEX
    # --------------------------------------------------------

    ari_records = []

    for candidate in CANDIDATES:

        for scaler_name in SCALERS:

            for k in K_VALUES:

                prefix_full = (
                    f"all_purchases__{candidate}__"
                    f"{scaler_name}__k{k}"
                )

                prefix_exbulk = (
                    f"excluding_bulk__{candidate}__"
                    f"{scaler_name}__k{k}"
                )

                train_full = assignment_store[
                    prefix_full + "__train"
                ]

                train_exbulk = assignment_store[
                    prefix_exbulk + "__train"
                ]

                validation_full = assignment_store[
                    prefix_full + "__validation"
                ]

                validation_exbulk = assignment_store[
                    prefix_exbulk + "__validation"
                ]

                common_train = (
                    train_full.index.intersection(
                        train_exbulk.index
                    )
                )

                common_validation = (
                    validation_full.index.intersection(
                        validation_exbulk.index
                    )
                )

                if len(common_train) < 2:
                    raise RuntimeError(
                        "Insufficient common training customers."
                    )

                if len(common_validation) < 2:
                    raise RuntimeError(
                        "Insufficient common validation customers."
                    )

                common_all = (
                    common_train.union(common_validation)
                )

                labels_full_all = pd.concat([
                    train_full,
                    validation_full
                ])

                labels_exbulk_all = pd.concat([
                    train_exbulk,
                    validation_exbulk
                ])

                ari_records.append({

                    "candidate": candidate,

                    "scaler": scaler_name,

                    "k": k,

                    "common_customers": len(common_all),

                    "training_customers": len(common_train),

                    "validation_customers": len(common_validation),

                    "training_adjusted_rand_index":
                        adjusted_rand_score(
                            train_full.loc[common_train],
                            train_exbulk.loc[common_train],
                        ),

                    "validation_adjusted_rand_index":
                        adjusted_rand_score(
                            validation_full.loc[common_validation],
                            validation_exbulk.loc[common_validation],
                        ),

                    "overall_adjusted_rand_index":
                        adjusted_rand_score(
                            labels_full_all.loc[common_all],
                            labels_exbulk_all.loc[common_all],
                        ),
                })

    ari_df = pd.DataFrame(ari_records)

    ari_df.to_csv(
        OUTPUT_DIR / "bulk_cluster_sensitivity_ari.csv",
        index=False
    )

    # --------------------------------------------------------
    # 7. GENERATE METRIC COMPARISON CHARTS
    # --------------------------------------------------------

    for population in populations:

        for candidate in CANDIDATES:

            for scaler_name in SCALERS:

                subset = metrics_df[
                    metrics_df.population.eq(population)
                    & metrics_df.candidate.eq(candidate)
                    & metrics_df.scaler.eq(scaler_name)
                ].sort_values("k")

                fig, axes = plt.subplots(
                    2, 1,
                    figsize=(10, 8)
                )

                axes[0].plot(
                    subset.k,
                    subset.inertia_per_training_customer,
                    marker="o"
                )

                axes[0].set_title(
                    "Elbow Method - Normalized Inertia"
                )

                axes[0].set_xlabel("Number of Clusters (K)")

                axes[0].set_ylabel(
                    "Inertia per training customer"
                )

                axes[0].grid(alpha=.3)

                axes[1].plot(
                    subset.k,
                    subset.training_silhouette_sampled,
                    marker="o",
                    label="Training (sampled)"
                )

                axes[1].plot(
                    subset.k,
                    subset.validation_silhouette,
                    marker="s",
                    label="Validation (full)"
                )

                axes[1].set_title(
                    "Silhouette Comparison"
                )

                axes[1].set_xlabel("Number of Clusters (K)")

                axes[1].set_ylabel("Silhouette Score")

                axes[1].legend()

                axes[1].grid(alpha=.3)

                fig.suptitle(
                    f"{population} | {candidate} | {scaler_name}"
                )

                fig.tight_layout()

                filename = (
                    f"metrics_{population}_{candidate}_"
                    f"{scaler_name}.png"
                )

                fig.savefig(
                    FIGURE_DIR / filename,
                    dpi=180,
                    bbox_inches="tight"
                )

                plt.close(fig)

    # --------------------------------------------------------
    # 8. REPRODUCIBILITY MANIFEST
    # --------------------------------------------------------

    manifest = {

        "project": "Gift Galore - Stage 5 RFM K-Means",

        "created_at_utc": (
            datetime.now(timezone.utc).isoformat()
        ),

        "populations": {

            "all_purchases": len(default_df),

            "excluding_bulk": len(exbulk_df),

            "excluded_customer_keys": sorted(
                [int(x) for x in removed_keys]
            ),
        },

        "split_file": SPLIT_FILE.name,

        "split_protocol": (
            "Existing customer-level Stage 5 split; "
            "same common customers retain the same partition."
        ),

        "candidates": CANDIDATES,

        "scalers": list(SCALERS.keys()),

        "k_values": list(K_VALUES),

        "random_state": RANDOM_STATE,

        "n_init": N_INIT,

        "max_iter": MAX_ITER,

        "training_silhouette_sample_size":
            TRAIN_SILHOUETTE_SAMPLE,

        "validation_silhouette":
            "Full validation partition when labels permit.",

        "transformations": {
            "frequency": "log1p(x)",

            "monetary": "sign(x) * log1p(abs(x))",

            "mean_basket": "log1p(x)",

            "recency": "raw",

            "category_breadth": "raw",
        },

        "preprocessing_rule": (
            "Fixed deterministic transformations; "
            "scaler fitted on training data only and "
            "applied unchanged to validation data."
        ),

        "metrics": [
            "Inertia",
            "Training Silhouette (sampled)",
            "Validation Silhouette",
            "Davies-Bouldin",
            "Calinski-Harabasz",
            "Cluster Sizes",
            "Adjusted Rand Index for bulk sensitivity",
        ],

        "total_models": total_runs,

        "sklearn_version": sklearn.__version__,
    }

    (OUTPUT_DIR / "experiment_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # 9. FINAL REPORT
    # --------------------------------------------------------

    summary = [

        "GIFT GALORE - RFM K-MEANS EXPERIMENT SUMMARY",

        "=" * 55,

        f"Model runs: {total_runs}",

        "Populations: all purchases and excluding bulk",

        "Feature candidates: Core RFM and RFM + Behaviour",

        "Scalers: StandardScaler and RobustScaler",

        "K range: 2 to 10",

        f"Training silhouette sample size: {TRAIN_SILHOUETTE_SAMPLE}",

        "Validation silhouette: full validation partition",

        "Cluster assignments saved for each run.",

        "Bulk sensitivity compared using Adjusted Rand Index.",

        "",

        "IMPORTANT:",

        "No automatic final model selection was performed.",

        "Silhouette and other metrics are diagnostic evidence,",

        "not ground-truth proof of customer segments.",

        "Final features remain provisional pending Stage 1 approval.",

    ]

    (OUTPUT_DIR / "experiment_summary.txt").write_text(
        "\n".join(summary),
        encoding="utf-8"
    )

    print("\n" + "=" * 65)

    print("RFM K-MEANS EXPERIMENTS COMPLETED SUCCESSFULLY")

    print("=" * 65)

    print(f"\nTotal model runs: {total_runs}")

    print(f"Results directory: {OUTPUT_DIR}")

    print("\nGenerated files:")

    print("- kmeans_metrics.csv")

    print("- cluster_sizes.csv")

    print("- cluster_assignments.csv")

    print("- bulk_cluster_sensitivity_ari.csv")

    print("- experiment_manifest.json")

    print("- experiment_summary.txt")

    print("- figures/")

    print("- models/")

    print("\nReview results before selecting a final model.")


if __name__ == "__main__":

    main()
