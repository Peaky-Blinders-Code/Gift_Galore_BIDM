import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "outputs"
CHARTS = OUT / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)
comp = pd.read_csv(OUT / "model_comparison.csv")
cms = json.load(open(OUT / "confusion_matrices.json", encoding="utf-8"))
fi = pd.read_csv(OUT / "feature_importance.csv")
best = comp.sort_values("selection_rank").iloc[0]["model"]

metrics = ["roc_auc", "pr_auc", "f1", "accuracy"]
x = np.arange(len(comp)); w = 0.8 / len(metrics)
plt.figure(figsize=(9, 4.8))
for i, m in enumerate(metrics):
    plt.bar(x + i * w, comp[m], width=w, label=m)
plt.xticks(x + w * (len(metrics) - 1) / 2, comp["model"], rotation=15, ha="right")
plt.ylim(0, 1.05); plt.ylabel("Score (test set)"); plt.title("Model comparison (test set)")
plt.legend(); plt.tight_layout(); plt.savefig(CHARTS / "model_comparison.png", dpi=150); plt.close()

cm = np.array(cms[best])
plt.figure(figsize=(4.8, 4.2)); plt.imshow(cm, cmap="Blues"); plt.colorbar()
for r in range(2):
    for c in range(2):
        plt.text(c, r, str(cm[r, c]), ha="center", va="center", color="white" if cm[r, c] > cm.max() / 2 else "black", fontsize=12)
plt.xticks([0, 1], ["Pred 0 (returns)", "Pred 1 (non-return)"]); plt.yticks([0, 1], ["True 0", "True 1"])
plt.title(f"Confusion matrix - {best}"); plt.tight_layout()
plt.savefig(CHARTS / "confusion_matrix_logreg.png", dpi=150); plt.close()

top = fi[fi["model"] == best].sort_values("importance_mean", ascending=False).head(10).iloc[::-1]
plt.figure(figsize=(8, 4.8))
plt.barh(top["feature"], top["importance_mean"], xerr=top["importance_std"])
plt.xlabel("Permutation importance (drop in ROC-AUC on test set)")
plt.title(f"Top features - {best}"); plt.tight_layout()
plt.savefig(CHARTS / "feature_importance.png", dpi=150); plt.close()
print("CHARTS_OK")