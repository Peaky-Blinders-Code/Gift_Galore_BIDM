from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE = Path(__file__).resolve().parent
data = pd.read_csv(BASE / "customer_profiling_outputs" / "customer_segment_assignments.csv")
names = data.drop_duplicates("cluster_id").set_index("cluster_id")["cluster_name"].to_dict()

plt.figure(figsize=(9, 6))
for cluster_id, group in data.groupby("cluster_id"):
    plt.scatter(
        group["RecencyDays"],
        group["MonetaryNetGBP"],
        s=12,
        alpha=0.45,
        label=names[cluster_id],
    )

plt.yscale("symlog", linthresh=100)
plt.ylim(bottom=-300)
plt.xlabel("Recency (days since last purchase)")
plt.ylabel("Net Monetary GBP (symlog scale)")
plt.title("Customer Segments - Recency vs Net Monetary")
plt.legend()
plt.grid(alpha=0.2)
plt.tight_layout()

targets = [
    BASE / "customer_profiling_outputs" / "figures" / "recency_vs_monetary.png",
    BASE / "rfm_final_deliverables" / "04_figures" / "recency_vs_monetary.png",
]
for target in targets:
    target.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(target, dpi=180, bbox_inches="tight")
    print("saved:", target)
plt.close()