import pandas as pd
from pathlib import Path

# Load the dataset
data_path = Path(
    "stage4_python_analytics/outputs/stage5_handoff/nonreturn_model.csv"
)

df = pd.read_csv(data_path)

# Basic information
print("Dataset Shape:")
print(df.shape)

print("\nFirst 5 Rows:")
print(df.head())

print("\nColumn Names:")
print(df.columns.tolist())

print("\nData Types:")
print(df.dtypes)

print("\nMissing Values:")
print(df.isnull().sum())

print("\nTarget Distribution:")
print(df["target_nonreturn"].value_counts())

print("\nTarget Percentages:")
print(df["target_nonreturn"].value_counts(normalize=True) * 100)