"""Regenerate frequency_vs_monetary.png with log-scaled axes (clustering was fitted on log-scale features).
Run from the 01_RFM_Clustering folder:  python 07_rfm_scatter_log_fix.py
Reads customer_profiling_outputs/customer_segment_assignments.csv (no model is refitted, no data changes)."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent
data = pd.read_csv(BASE / "customer_profiling_outputs" / "customer_segment_assignments.csv")
names = data.drop_duplicates("cluster_id").set_index("cluster_id")["cluster_name"].to_dict()

plt.figure(figsize=(9, 6))
for cluster_id, group in data.groupby("cluster_id"):
    plt.scatter(group["FrequencyInvoices"], group["MonetaryNetGBP"],
                s=12, alpha=.45, label=names[cluster_id])

plt.xscale("log")                        # Frequency >= 1, so plain log is safe
plt.yscale("symlog", linthresh=100)      # symlog keeps the 2 negative and 11 zero net-spend customers visible
plt.ylim(bottom=-300)                    # trim the empty negative range
plt.xlabel("Frequency Invoices (log scale)")
plt.ylabel("Net Monetary GBP (symlog scale)")
plt.title("Customer Segments - Frequency vs Net Monetary (log axes)")
plt.legend()
plt.grid(alpha=.2)
plt.tight_layout()

targets = [BASE / "customer_profiling_outputs" / "figures" / "frequency_vs_monetary.png",
           BASE / "rfm_final_deliverables" / "04_figures" / "frequency_vs_monetary.png"]
for t in targets:
    t.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(t, dpi=180, bbox_inches="tight")
    print("saved:", t)
plt.close()