from pathlib import Path
import json
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix,
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "processed_data"
OUT_DIR = BASE_DIR / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TARGET_COL = "target_nonreturn"

train_path = DATA_DIR / "train_nonreturn.csv"
test_path = DATA_DIR / "test_nonreturn.csv"
if not train_path.exists() or not test_path.exists():
    raise FileNotFoundError("Run 02_preprocess_and_split.py before model training.")

train_df = pd.read_csv(train_path)
test_df = pd.read_csv(test_path)
X_train = train_df.drop(columns=[TARGET_COL])
y_train = train_df[TARGET_COL].astype(int)
X_test = test_df.drop(columns=[TARGET_COL])
y_test = test_df[TARGET_COL].astype(int)

if list(X_train.columns) != list(X_test.columns):
    raise ValueError("Train and test feature columns do not match.")
if X_train.columns.duplicated().any():
    raise ValueError("Duplicate feature names remain in the training data.")

# DummyClassifier is the baseline: it predicts the majority class and provides
# a reference point that real models should improve upon.
models = {
    "Baseline_Dummy": DummyClassifier(strategy="most_frequent"),
    "LogisticRegression": make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=1000, random_state=42),
    ),
    "RandomForest": RandomForestClassifier(
        n_estimators=300,
        random_state=42,
        n_jobs=-1,
    ),
    "HistGradientBoosting": HistGradientBoostingClassifier(random_state=42),
}

results = []
confusion_matrices = {}
importance_rows = []

for name, clf in models.items():
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)
    y_prob = clf.predict_proba(X_test)[:, 1]

    metrics = {
        "model": name,
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_test, y_prob)), 4),
    }
    results.append(metrics)
    confusion_matrices[name] = confusion_matrix(y_test, y_pred).tolist()

    # Baseline has no meaningful input-feature importance.
    if name != "Baseline_Dummy":
        perm = permutation_importance(
            clf,
            X_test,
            y_test,
            n_repeats=10,
            random_state=42,
            scoring="roc_auc",
        )
        for feat, imp_mean, imp_std in zip(
            X_test.columns, perm.importances_mean, perm.importances_std
        ):
            importance_rows.append({
                "model": name,
                "feature": feat,
                "importance_mean": round(float(imp_mean), 6),
                "importance_std": round(float(imp_std), 6),
            })

# Primary selection criterion: ROC-AUC; PR-AUC and F1 break ties.
results_df = pd.DataFrame(results).sort_values(
    by=["roc_auc", "pr_auc", "f1"], ascending=False
).reset_index(drop=True)
results_df.insert(0, "selection_rank", range(1, len(results_df) + 1))
results_df.to_csv(OUT_DIR / "model_comparison.csv", index=False)

with open(OUT_DIR / "confusion_matrices.json", "w", encoding="utf-8") as f:
    json.dump(confusion_matrices, f, indent=2)

imp_df = pd.DataFrame(importance_rows)
if not imp_df.empty:
    imp_df = imp_df.sort_values(
        by=["model", "importance_mean"], ascending=[True, False]
    )
imp_df.to_csv(OUT_DIR / "feature_importance.csv", index=False)

best_model = results_df.iloc[0]["model"]
print("=== Model Comparison (ROC-AUC, then PR-AUC, then F1) ===")
print(results_df.to_string(index=False))
print("\nSelected top-ranked model:", best_model)
print("Baseline included for comparison: Baseline_Dummy")
if not imp_df.empty:
    print("\n=== Top 10 Features (LogisticRegression) ===")
    lr_top = imp_df[imp_df["model"] == "LogisticRegression"].head(10)
    print(lr_top.to_string(index=False))
