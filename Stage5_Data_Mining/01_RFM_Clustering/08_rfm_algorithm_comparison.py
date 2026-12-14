"""RFM clustering - algorithm comparison (supplement to 04_rfm_kmeans_experiments.py).
Compares K-Means with Agglomerative (Ward), Gaussian Mixture and DBSCAN on the SAME prepared
Core-RFM StandardScaler features (train/validation split from preparation_outputs).
Run from the 01_RFM_Clustering folder:  python 08_rfm_algorithm_comparison.py
Outputs: algorithm_comparison_outputs/algorithm_comparison.csv, dbscan_grid.csv, algorithm_comparison.txt
Nothing in the existing pipeline is modified."""
from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, AgglomerativeClustering, DBSCAN
from sklearn.mixture import GaussianMixture
from sklearn.metrics import (silhouette_score, davies_bouldin_score,
                             calinski_harabasz_score, adjusted_rand_score)

warnings.filterwarnings("ignore")
BASE = Path(__file__).resolve().parent
PREP = BASE / "preparation_outputs"
OUT = BASE / "algorithm_comparison_outputs"
OUT.mkdir(exist_ok=True)
SEED, K = 42, 3

train = pd.read_csv(PREP / "train_candidate_A_core_rfm_standard.csv")
valid = pd.read_csv(PREP / "validation_candidate_A_core_rfm_standard.csv")
feats = [c for c in train.columns if c != "CustomerKey"]
Xtr, Xva = train[feats].to_numpy(), valid[feats].to_numpy()

def nearest_centroid_labels(X, centroids):
    d = ((X[:, None, :] - centroids[None, :, :]) ** 2).sum(axis=2)
    return d.argmin(axis=1)

def score(name, tr_labels, va_labels, note=""):
    return {
        "algorithm": name, "k": len(set(tr_labels)),
        "validation_silhouette": round(silhouette_score(Xva, va_labels), 4),
        "train_davies_bouldin": round(davies_bouldin_score(Xtr, tr_labels), 4),
        "train_calinski_harabasz": round(calinski_harabasz_score(Xtr, tr_labels), 2),
        "smallest_cluster_pct_train": round(100 * np.bincount(tr_labels).min() / len(tr_labels), 2),
        "ari_vs_kmeans_train": None, "note": note,
    }

rows, labels = [], {}
km = KMeans(n_clusters=K, random_state=SEED, n_init=20, max_iter=500).fit(Xtr)
labels["K-Means"] = km.labels_
rows.append(score("K-Means", km.labels_, km.predict(Xva), "predict() built in; centroids interpretable"))

ag = AgglomerativeClustering(n_clusters=K, linkage="ward").fit(Xtr)
cent = np.vstack([Xtr[ag.labels_ == c].mean(axis=0) for c in range(K)])
labels["Agglomerative (Ward)"] = ag.labels_
rows.append(score("Agglomerative (Ward)", ag.labels_, nearest_centroid_labels(Xva, cent),
                  "no predict(); validation assigned to nearest train centroid"))

gm = GaussianMixture(n_components=K, covariance_type="full", n_init=10, random_state=SEED).fit(Xtr)
labels["Gaussian Mixture"] = gm.predict(Xtr)
rows.append(score("Gaussian Mixture", gm.predict(Xtr), gm.predict(Xva), "soft clusters; full covariance"))

for r in rows:
    r["ari_vs_kmeans_train"] = round(adjusted_rand_score(labels["K-Means"], labels[r["algorithm"]]), 4)
res = pd.DataFrame(rows)

# DBSCAN: no K to choose; scan eps / min_samples and report what it produces
grid = []
for eps in [0.15, 0.25, 0.35, 0.5, 0.75]:
    for ms in [10, 25, 50]:
        lab = DBSCAN(eps=eps, min_samples=ms).fit_predict(Xtr)
        nc = len(set(lab)) - (1 if -1 in lab else 0)
        noise = 100 * (lab == -1).mean()
        sil = silhouette_score(Xtr[lab != -1], lab[lab != -1]) if nc >= 2 else np.nan
        biggest = 100 * np.bincount(lab[lab != -1]).max() / len(lab) if nc >= 1 else 0
        grid.append({"eps": eps, "min_samples": ms, "n_clusters": nc, "noise_pct": round(noise, 2),
                     "largest_cluster_pct": round(biggest, 2),
                     "silhouette_excl_noise": None if np.isnan(sil) else round(sil, 4)})
grid = pd.DataFrame(grid)

res.to_csv(OUT / "algorithm_comparison.csv", index=False)
grid.to_csv(OUT / "dbscan_grid.csv", index=False)
with open(OUT / "algorithm_comparison.txt", "w", encoding="utf-8") as f:
    f.write("RFM ALGORITHM COMPARISON (Core RFM, StandardScaler, K=3 for K-Means/Ward/GMM)\n")
    f.write(res.to_string(index=False) + "\n\nDBSCAN grid (train):\n" + grid.to_string(index=False) + "\n")
print(res.to_string(index=False)); print(); print(grid.to_string(index=False))