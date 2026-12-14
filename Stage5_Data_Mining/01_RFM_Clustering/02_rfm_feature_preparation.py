
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import platform

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, RobustScaler


# ============================================================
# GIFT GALORE | STAGE 5 | RFM FEATURE PREPARATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "customer_rfm.csv"
OUTPUT_DIR = BASE_DIR / "preparation_outputs"
SCALER_DIR = OUTPUT_DIR / "scalers"

EXPECTED_ROWS = 4293
RANDOM_STATE = 42
VALIDATION_SIZE = 0.20

# CustomerKey is retained for matching results back to customers,
# but it is NEVER included in a clustering feature matrix.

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

REQUIRED_COLUMNS = [
    "CustomerKey",
    "RecencyDays",
    "FrequencyInvoices",
    "MonetaryNetGBP",
    "CategoryBreadth",
    "MeanBasketSKUs",
]


def sha256_file(path: Path) -> str:

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def main():

    print("=" * 62)
    print("GIFT GALORE - RFM FEATURE PREPARATION")
    print("=" * 62)

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Cannot find {DATA_PATH.name}. "
            "Put it beside this script."
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    SCALER_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATA_PATH)

    # --------------------------------------------------------
    # 1. INPUT VALIDATION
    # --------------------------------------------------------

    missing_columns = sorted(
        set(REQUIRED_COLUMNS) - set(df.columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    if len(df) != EXPECTED_ROWS:
        raise ValueError(
            f"Expected {EXPECTED_ROWS} rows; found {len(df)}."
        )

    if (
        df["CustomerKey"].isna().any()
        or df["CustomerKey"].duplicated().any()
    ):
        raise ValueError(
            "CustomerKey must be present and unique."
        )

    numeric_columns = REQUIRED_COLUMNS[1:]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column], errors="raise"
        )

    if df[numeric_columns].isna().any().any():
        raise ValueError(
            "Missing values found in selected input features."
        )

    if not np.isfinite(
        df[numeric_columns].to_numpy(dtype=float)
    ).all():
        raise ValueError(
            "Infinite/non-finite numeric values detected."
        )

    if (
        (df["RecencyDays"] < 0).any()
        or (df["FrequencyInvoices"] < 1).any()
    ):
        raise ValueError(
            "Unexpected RecencyDays or FrequencyInvoices values."
        )

    if (
        (df["MeanBasketSKUs"] < 0).any()
        or (df["CategoryBreadth"] < 0).any()
    ):
        raise ValueError(
            "MeanBasketSKUs and CategoryBreadth cannot be negative."
        )

    # --------------------------------------------------------
    # 2. CREATE TRANSFORMED FEATURES
    # --------------------------------------------------------

    transformed = pd.DataFrame(index=df.index)

    transformed["RecencyDays"] = (
        df["RecencyDays"].astype(float)
    )

    transformed["FrequencyInvoices_log1p"] = np.log1p(
        df["FrequencyInvoices"].astype(float)
    )

    # Sign-preserving log transformation:
    # Negative monetary values remain negative.

    monetary = df["MonetaryNetGBP"].astype(float)

    transformed["MonetaryNetGBP_signed_log1p"] = (
        np.sign(monetary) * np.log1p(np.abs(monetary))
    )

    transformed["CategoryBreadth"] = (
        df["CategoryBreadth"].astype(float)
    )

    transformed["MeanBasketSKUs_log1p"] = np.log1p(
        df["MeanBasketSKUs"].astype(float)
    )

    if not np.isfinite(
        transformed.to_numpy(dtype=float)
    ).all():
        raise ValueError(
            "A transformation produced non-finite values."
        )

    # --------------------------------------------------------
    # 3. TRAIN / VALIDATION SPLIT
    # --------------------------------------------------------

    indices = np.arange(len(df))

    train_idx, validation_idx = train_test_split(
        indices,
        test_size=VALIDATION_SIZE,
        random_state=RANDOM_STATE,
        shuffle=True,
    )

    train_idx = np.sort(train_idx)
    validation_idx = np.sort(validation_idx)

    train_keys = set(
        df.iloc[train_idx]["CustomerKey"]
    )

    validation_keys = set(
        df.iloc[validation_idx]["CustomerKey"]
    )

    if train_keys.intersection(validation_keys):
        raise RuntimeError(
            "A CustomerKey appears in both partitions."
        )

    if len(train_idx) + len(validation_idx) != len(df):
        raise RuntimeError(
            "Train and validation counts do not add up."
        )

    split = pd.DataFrame({
        "CustomerKey": df["CustomerKey"],
        "partition": np.where(
            df.index.isin(train_idx),
            "train",
            "validation"
        ),
    })

    split.to_csv(
        OUTPUT_DIR / "split_assignments.csv",
        index=False
    )

    # Preserve all original Stage 4 columns and raw values.

    df.iloc[train_idx].to_csv(
        OUTPUT_DIR / "raw_customers_train.csv",
        index=False
    )

    df.iloc[validation_idx].to_csv(
        OUTPUT_DIR / "raw_customers_validation.csv",
        index=False
    )

    # Save unscaled transformed features.

    transformed_export = pd.concat(
        [df[["CustomerKey"]], transformed],
        axis=1
    )

    transformed_export.iloc[train_idx].to_csv(
        OUTPUT_DIR / "transformed_features_train.csv",
        index=False
    )

    transformed_export.iloc[validation_idx].to_csv(
        OUTPUT_DIR / "transformed_features_validation.csv",
        index=False
    )

    # --------------------------------------------------------
    # 4. DOCUMENT FEATURE CANDIDATES
    # --------------------------------------------------------

    definitions = [
        [
            "A - Core RFM",
            "RecencyDays",
            "RecencyDays",
            "Raw",
            "Days since the last valid purchase."
        ],
        [
            "A - Core RFM",
            "FrequencyInvoices_log1p",
            "FrequencyInvoices",
            "log1p(x)",
            "Core RFM frequency; right-skewed invoice count."
        ],
        [
            "A - Core RFM",
            "MonetaryNetGBP_signed_log1p",
            "MonetaryNetGBP",
            "sign(x) * log1p(abs(x))",
            "Core net spend; preserves negative and zero values."
        ],
        [
            "B - RFM + Behaviour",
            "RecencyDays",
            "RecencyDays",
            "Raw",
            "Days since the last valid purchase."
        ],
        [
            "B - RFM + Behaviour",
            "FrequencyInvoices_log1p",
            "FrequencyInvoices",
            "log1p(x)",
            "Core RFM frequency; right-skewed invoice count."
        ],
        [
            "B - RFM + Behaviour",
            "MonetaryNetGBP_signed_log1p",
            "MonetaryNetGBP",
            "sign(x) * log1p(abs(x))",
            "Core net spend; preserves negative and zero values."
        ],
        [
            "B - RFM + Behaviour",
            "CategoryBreadth",
            "CategoryBreadth",
            "Raw",
            "Adds the breadth of merchandise categories purchased."
        ],
        [
            "B - RFM + Behaviour",
            "MeanBasketSKUs_log1p",
            "MeanBasketSKUs",
            "log1p(x)",
            "Adds average basket-size behaviour; right-skewed."
        ],
    ]

    pd.DataFrame(
        definitions,
        columns=[
            "candidate",
            "model_feature",
            "source_column",
            "transformation",
            "reason"
        ],
    ).to_csv(
        OUTPUT_DIR / "feature_candidate_definitions.csv",
        index=False
    )

    exclusions = [
        [
            "CustomerKey",
            "Join key only; never a predictor."
        ],
        [
            "GrossSalesGBP",
            "Overlaps strongly with MonetaryNetGBP "
            "(Spearman about 0.993)."
        ],
        [
            "ActiveMonths",
            "Overlaps strongly with FrequencyInvoices "
            "(Spearman about 0.962)."
        ],
        [
            "MedianBasketSKUs / TradeMedianBasketSKUs",
            "Overlaps strongly with MeanBasketSKUs "
            "(Spearman about 0.978)."
        ],
        [
            "TradeIntensityScore / TradeStyleProxy",
            "Descriptive behavioural proxies, "
            "not ground-truth customer types."
        ],
        [
            "Market-scope share percentages",
            "Kept for post-cluster profiling; "
            "domestic/international shares are near-duplicates."
        ],
        [
            "Cancellation measures",
            "Kept for post-cluster profiling so the initial "
            "segmentation focuses on RFM/purchase behaviour."
        ],
        [
            "CustomerAOV_GBP / ValidSalesUnits / TradeMedianInvoiceUnits",
            "Reserved for profiling and sensitivity analysis "
            "due to overlap or strong skew."
        ],
    ]

    pd.DataFrame(
        exclusions,
        columns=["excluded_column", "reason"]
    ).to_csv(
        OUTPUT_DIR / "feature_exclusion_decisions.csv",
        index=False
    )

    # --------------------------------------------------------
    # 5. COMPARE STANDARD SCALER AND ROBUST SCALER
    # --------------------------------------------------------

    scaler_classes = {
        "standard": StandardScaler,
        "robust": RobustScaler,
    }

    scaler_parameters = []
    generated_files = []

    for candidate_name, feature_columns in CANDIDATES.items():

        x_train = transformed.iloc[train_idx][feature_columns]

        x_validation = transformed.iloc[
            validation_idx
        ][feature_columns]

        for scaler_name, scaler_class in scaler_classes.items():

            scaler = scaler_class()

            # Fit ONLY on training customers.
            train_scaled = scaler.fit_transform(x_train)

            # Apply the same fitted scaler to validation.
            validation_scaled = scaler.transform(
                x_validation
            )

            if (
                not np.isfinite(train_scaled).all()
                or not np.isfinite(validation_scaled).all()
            ):
                raise ValueError(
                    f"Non-finite scaled data in "
                    f"{candidate_name}/{scaler_name}."
                )

            safe_name = candidate_name.replace("-", "_")

            train_out = pd.DataFrame(
                train_scaled,
                columns=feature_columns
            )

            train_out.insert(
                0,
                "CustomerKey",
                df.iloc[train_idx]["CustomerKey"].to_numpy()
            )

            validation_out = pd.DataFrame(
                validation_scaled,
                columns=feature_columns
            )

            validation_out.insert(
                0,
                "CustomerKey",
                df.iloc[validation_idx]["CustomerKey"].to_numpy()
            )

            train_file = (
                f"train_{safe_name}_{scaler_name}.csv"
            )

            validation_file = (
                f"validation_{safe_name}_{scaler_name}.csv"
            )

            train_out.to_csv(
                OUTPUT_DIR / train_file,
                index=False
            )

            validation_out.to_csv(
                OUTPUT_DIR / validation_file,
                index=False
            )

            scaler_file = (
                f"{safe_name}_{scaler_name}_scaler.joblib"
            )

            joblib.dump(
                scaler,
                SCALER_DIR / scaler_file
            )

            generated_files.extend([
                train_file,
                validation_file,
                f"scalers/{scaler_file}"
            ])

            centers = (
                scaler.mean_
                if hasattr(scaler, "mean_")
                else scaler.center_
            )

            for feature, center, scale in zip(
                feature_columns,
                centers,
                scaler.scale_
            ):

                scaler_parameters.append({
                    "candidate": candidate_name,
                    "scaler": scaler_name,
                    "feature": feature,
                    "training_center": float(center),
                    "training_scale": float(scale),
                })

    pd.DataFrame(scaler_parameters).to_csv(
        OUTPUT_DIR / "scaler_parameters.csv",
        index=False
    )

    # --------------------------------------------------------
    # 6. SAVE REPRODUCIBILITY MANIFEST
    # --------------------------------------------------------

    manifest = {
        "project": "Gift Galore BIDM - Stage 5 RFM",

        "input_file": DATA_PATH.name,

        "input_sha256": sha256_file(DATA_PATH),

        "customers": int(len(df)),

        "negative_MonetaryNetGBP_retained": int(
            (df["MonetaryNetGBP"] < 0).sum()
        ),

        "zero_MonetaryNetGBP_retained": int(
            (df["MonetaryNetGBP"] == 0).sum()
        ),

        "split": {
            "protocol": "customer-level unsupervised train/validation",

            "train_fraction": 1 - VALIDATION_SIZE,

            "validation_fraction": VALIDATION_SIZE,

            "random_state": RANDOM_STATE,

            "train_rows": int(len(train_idx)),

            "validation_rows": int(len(validation_idx)),

            "overlap": False,
        },

        "candidates": CANDIDATES,

        "transformations": {
            "RecencyDays": "raw",

            "FrequencyInvoices": "log1p(x)",

            "MonetaryNetGBP":
                "sign(x) * log1p(abs(x)); raw column preserved",

            "CategoryBreadth": "raw",

            "MeanBasketSKUs": "log1p(x)",
        },

        "scalers": [
            "StandardScaler",
            "RobustScaler"
        ],

        "scaler_rule":
            "Fit on training rows only; "
            "apply unchanged to validation rows.",

        "CustomerKey":
            "Retained only for joining; excluded from model inputs.",

        "versions": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
        },

        "generated_at_utc":
            datetime.now(timezone.utc).isoformat(),

        "generated_files": generated_files,
    }

    (OUTPUT_DIR / "preparation_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # 7. FINAL CHECKS
    # --------------------------------------------------------

    print("\n[PASS] Input validation")
    print("[PASS] Raw Stage 4 values preserved")
    print("[PASS] Sign-preserving MonetaryNetGBP transformation")
    print("[PASS] Train/validation split with no customer overlap")
    print("[PASS] Scalers fitted on training data only")
    print("[PASS] Same fitted scalers applied to validation data")
    print("[PASS] CustomerKey excluded from modelling features")

    print(f"\nTraining customers:   {len(train_idx):,}")
    print(f"Validation customers: {len(validation_idx):,}")

    print(
        "\nCandidates: Core RFM (3 features), "
        "RFM + Behaviour (5 features)"
    )

    print("Scalers: StandardScaler and RobustScaler")

    print(f"\nOutputs saved to: {OUTPUT_DIR}")

    print("\nRFM FEATURE PREPARATION COMPLETED SUCCESSFULLY")


if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print(f"\nERROR: {error}")

        raise
