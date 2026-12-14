GIFT GALORE - STAGE 5 RFM FINAL DELIVERABLES

01_model: selected K-Means model bundle and scaler.
02_data: source data, customer assignments, and cluster profiles.
03_evaluation: final metrics and package validation checks.
04_figures: cluster profiles, EDA, Elbow, Silhouette, and Recency vs Net Monetary figures.
05_evidence: K-Means experiments, algorithm comparison, DBSCAN grid, preparation, and contract evidence.
06_reports: source profiling report and final technical report.
07_reproducibility_scripts: copies of the RFM scripts (01-08 and 18) and requirements.

ALGORITHM COMPARISON
K-Means, Agglomerative Clustering (Ward), and Gaussian Mixture were compared using K=3.
DBSCAN was evaluated over 15 combinations of eps and min_samples.
Ward validation assignments use nearest training centroids because Ward has no native predict() method.
DBSCAN silhouette excludes noise observations and is not directly comparable with fixed-K validation scores.

MODEL AND VALIDATION STATUS
Selected model: K-Means / Core RFM / StandardScaler / K=3.
Model status: Selected based on comparative experiments and internal clustering metrics.
Business note: Confirm segment usefulness against project objectives before action.
The 859-customer validation partition was used for model selection; it is not an untouched independent test set.
The prediction consistency check is a same-dataset artifact check, not independent external validation.

REPRODUCIBILITY NOTE
The scripts in 07_reproducibility_scripts are provided as copies for audit and reference.
Run the original scripts from Stage5_Data_Mining/01_RFM_Clustering, where their source data and output folders are located.
Do not run the copied scripts from inside this final package folder.
