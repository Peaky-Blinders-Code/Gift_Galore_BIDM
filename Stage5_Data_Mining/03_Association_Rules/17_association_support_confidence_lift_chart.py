from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LogNorm

BASE_DIR = Path(__file__).resolve().parent
DELIVERABLES = BASE_DIR / "association_final_deliverables"
OUTPUT_PATH = DELIVERABLES / "figures" / "support_confidence_lift.png"

rules = pd.read_csv(DELIVERABLES / "pairwise_strict_stable_rules_1pct.csv")

fig, ax = plt.subplots(figsize=(10, 6.5))

points = ax.scatter(
    rules["support"] * 100,
    rules["confidence"] * 100,
    c=rules["lift"],
    cmap="viridis",
    norm=LogNorm(),
    s=45,
    alpha=0.85,
    edgecolors="white",
    linewidths=0.5,
)

ax.axhline(50, color="gray", linestyle="--", linewidth=1)
ax.axhline(70, color="gray", linestyle=":", linewidth=1)
ax.text(rules["support"].max() * 100, 50.5, "Strict: confidence >= 50%", ha="right", fontsize=9, color="gray")
ax.text(rules["support"].max() * 100, 70.5, "Strong: confidence >= 70%", ha="right", fontsize=9, color="gray")

colorbar = fig.colorbar(points, ax=ax)
colorbar.set_label("Lift (log scale)")

ax.set_xlabel("Support (% of invoices)")
ax.set_ylabel("Confidence (%)")
ax.set_title("Stable Pairwise Association Rules (1% support): Support vs Confidence vs Lift")
ax.grid(alpha=0.25)

fig.tight_layout()
OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUTPUT_PATH, dpi=200)
print("Saved:", OUTPUT_PATH)