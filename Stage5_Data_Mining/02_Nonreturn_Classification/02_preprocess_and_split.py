from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent
DATA_PATH = (
    PROJECT_ROOT
    / "stage4_python_analytics"
    / "outputs"
    / "stage5_handoff"
    / "nonreturn_model.csv"
)
OUT_DIR = BASE_DIR / "processed_data"
OUT_DIR.mkdir(parents=True, exist_ok=True)

TARGET_COL = "target_nonreturn"
DROP_OR_META_COLS = [
    "CustomerKey",
    "FeatureStart",
    "FeatureEnd",
    "LabelStart",
    "LabelEnd",
    "FeatureCutoffDate",
]
# These columns contain exactly the same values. Keep the clearer canonical field.
DUPLICATE_FEATURES_TO_DROP = ["MedianBasketSKUs_Raw_DecAug"]

if not DATA_PATH.exists():
    raise FileNotFoundError(
        f"Could not find the Stage 4 handoff dataset: {DATA_PATH}"
    )

df = pd.read_csv(DATA_PATH)
if TARGET_COL not in df.columns:
    raise KeyError(f"Required target column '{TARGET_COL}' is missing.")

# Confirm the duplicate is genuinely identical before dropping it.
for duplicate_col in DUPLICATE_FEATURES_TO_DROP:
    if duplicate_col in df.columns:
        canonical_col = "MedianBasketSKUs_DecAug"
        if canonical_col not in df.columns or not df[duplicate_col].equals(df[canonical_col]):
            raise ValueError(
                f"Expected {duplicate_col} to be an exact duplicate of {canonical_col}, "
                "but the columns differ. Review the data before continuing."
            )

excluded_cols = set(DROP_OR_META_COLS + DUPLICATE_FEATURES_TO_DROP + [TARGET_COL])
feature_cols = [c for c in df.columns if c not in excluded_cols]
X = df[feature_cols].copy()
y = df[TARGET_COL].astype(int)

if X.columns.duplicated().any():
    raise ValueError("Duplicate feature column names detected.")
if X.isna().any().any():
    raise ValueError("Missing values found in model features; handle them before training.")

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

train_df = X_train.copy()
train_df[TARGET_COL] = y_train

test_df = X_test.copy()
test_df[TARGET_COL] = y_test

train_df.to_csv(OUT_DIR / "train_nonreturn.csv", index=False)
test_df.to_csv(OUT_DIR / "test_nonreturn.csv", index=False)

print("Duplicate feature removed:", DUPLICATE_FEATURES_TO_DROP)
print("Retained canonical feature: MedianBasketSKUs_DecAug")
print("Features count:", len(feature_cols))
print("Feature columns:", feature_cols)
print("Train shape:", X_train.shape, "| Test shape:", X_test.shape)
print("Train target rate (1):", round(y_train.mean() * 100, 2), "%")
print("Test target rate (1):", round(y_test.mean() * 100, 2), "%")
