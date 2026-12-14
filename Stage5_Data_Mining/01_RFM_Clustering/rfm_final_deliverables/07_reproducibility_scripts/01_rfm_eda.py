
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ============================================================
# GIFT GALORE - STAGE 5
# RFM CLUSTERING - INITIAL DATA UNDERSTANDING AND EDA
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_PATH = BASE_DIR / "customer_rfm.csv"

OUTPUT_DIR = BASE_DIR / "eda_outputs"

FIGURE_DIR = OUTPUT_DIR / "figures"

EXPECTED_ROWS = 4293

EXPECTED_REFERENCE_DATE = pd.Timestamp("2011-12-01")


# Expected Stage 4 dataset structure
EXPECTED_COLUMNS = [
    "CustomerKey",
    "ReferenceDate",
    "LastValidPurchaseDate",
    "RecencyDays",
    "FrequencyInvoices",
    "MonetaryNetGBP",
    "GrossSalesGBP",
    "CancellationAbsGBP",
    "CancellationInvoices",
    "CancellationInvoiceRatePct",
    "CustomerAOV_GBP",
    "MeanBasketSKUs",
    "MedianBasketSKUs",
    "CategoryBreadth",
    "ActiveMonths",
    "ValidSalesUnits",
    "DomesticInvoiceSharePct",
    "InternationalInvoiceSharePct",
    "UnspecifiedInvoiceSharePct",
    "TradeMedianInvoiceUnits",
    "TradeMedianBasketSKUs",
    "TradeIntensityScore",
    "TradeStyleProxy",
    "TradeProxyRuleVersion"
]


# Features used for descriptive profiling
PROFILE_COLUMNS = [
    "RecencyDays",
    "FrequencyInvoices",
    "MonetaryNetGBP",
    "GrossSalesGBP",
    "CancellationAbsGBP",
    "CancellationInvoices",
    "CancellationInvoiceRatePct",
    "CustomerAOV_GBP",
    "MeanBasketSKUs",
    "MedianBasketSKUs",
    "CategoryBreadth",
    "ActiveMonths",
    "ValidSalesUnits",
    "DomesticInvoiceSharePct",
    "InternationalInvoiceSharePct",
    "UnspecifiedInvoiceSharePct",
    "TradeMedianInvoiceUnits",
    "TradeMedianBasketSKUs",
    "TradeIntensityScore"
]


# Features selected for distribution plots
PLOT_COLUMNS = [
    "RecencyDays",
    "FrequencyInvoices",
    "MonetaryNetGBP",
    "GrossSalesGBP",
    "CancellationAbsGBP",
    "CustomerAOV_GBP",
    "MeanBasketSKUs",
    "MedianBasketSKUs",
    "CategoryBreadth",
    "ActiveMonths",
    "ValidSalesUnits"
]


def main():

    # --------------------------------------------------------
    # 1. Check input file
    # --------------------------------------------------------

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Cannot find {DATA_PATH.name}. "
            "Place it beside this script."
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("GIFT GALORE - RFM DATA ANALYSIS")
    print("=" * 60)

    df = pd.read_csv(DATA_PATH)

    print("\nDataset loaded successfully.")

    # --------------------------------------------------------
    # 2. Validate dataset structure
    # --------------------------------------------------------

    missing_columns = sorted(
        set(EXPECTED_COLUMNS) - set(df.columns)
    )

    unexpected_columns = sorted(
        set(df.columns) - set(EXPECTED_COLUMNS)
    )

    if missing_columns:
        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    if unexpected_columns:
        raise ValueError(
            f"Unexpected columns: {unexpected_columns}"
        )

    if len(df) != EXPECTED_ROWS:
        raise ValueError(
            f"Expected {EXPECTED_ROWS} rows, "
            f"found {len(df)}."
        )

    if df["CustomerKey"].isna().any():
        raise ValueError("Missing CustomerKey detected.")

    if df["CustomerKey"].duplicated().any():
        raise ValueError("Duplicate CustomerKey detected.")

    print("\n[PASS] Dataset structure validated.")
    print(f"Rows: {df.shape[0]:,}")
    print(f"Columns: {df.shape[1]}")

    # --------------------------------------------------------
    # 3. Missing values check
    # --------------------------------------------------------

    missing_values = df.isnull().sum()

    total_missing = int(missing_values.sum())

    if total_missing > 0:
        missing_report = missing_values[
            missing_values > 0
        ].to_dict()

        raise ValueError(
            f"Missing values found: {missing_report}. "
            "Do not impute silently."
        )

    print("\n[PASS] No missing values detected.")

    # --------------------------------------------------------
    # 4. Date validation
    # --------------------------------------------------------

    reference_dates = pd.to_datetime(
        df["ReferenceDate"],
        errors="coerce"
    )

    last_purchase_dates = pd.to_datetime(
        df["LastValidPurchaseDate"],
        errors="coerce"
    )

    if (
        reference_dates.isna().any()
        or last_purchase_dates.isna().any()
    ):
        raise ValueError("Invalid date values detected.")

    if (
        reference_dates.nunique() != 1
        or reference_dates.iloc[0] != EXPECTED_REFERENCE_DATE
    ):
        raise ValueError("Incorrect ReferenceDate.")

    calculated_recency = (
        reference_dates - last_purchase_dates
    ).dt.days

    if not np.array_equal(
        calculated_recency.to_numpy(),
        df["RecencyDays"].to_numpy()
    ):
        raise ValueError(
            "RecencyDays does not match the date difference."
        )

    if (
        (last_purchase_dates < pd.Timestamp("2010-12-01")).any()
        or
        (last_purchase_dates > pd.Timestamp("2011-11-30")).any()
    ):
        raise ValueError(
            "Purchase dates outside the RFM analysis window."
        )

    print("\n[PASS] Date validation completed.")

    # --------------------------------------------------------
    # 5. Business and numerical validation
    # --------------------------------------------------------

    if (df["FrequencyInvoices"] < 1).any():
        raise ValueError(
            "Every eligible customer must have at least "
            "one valid purchase invoice."
        )

    nonnegative_columns = [
        "GrossSalesGBP",
        "CancellationAbsGBP",
        "CancellationInvoices",
        "CustomerAOV_GBP",
        "MeanBasketSKUs",
        "MedianBasketSKUs",
        "CategoryBreadth",
        "ActiveMonths",
        "ValidSalesUnits",
        "TradeMedianInvoiceUnits",
        "TradeMedianBasketSKUs",
        "TradeIntensityScore"
    ]

    for column in nonnegative_columns:
        if (df[column] < 0).any():
            raise ValueError(
                f"Unexpected negative values in {column}"
            )

    # Check geographical invoice shares
    share_columns = [
        "DomesticInvoiceSharePct",
        "InternationalInvoiceSharePct",
        "UnspecifiedInvoiceSharePct"
    ]

    share_sum = df[share_columns].sum(axis=1)

    valid_shares = np.isclose(
        share_sum,
        100.0,
        atol=0.02
    )

    if not valid_shares.all():
        raise ValueError(
            "Some market share percentages do not sum to 100%."
        )

    if not df["TradeStyleProxy"].isin([0, 1]).all():
        raise ValueError("Invalid TradeStyleProxy values.")

    # IMPORTANT:
    # Negative MonetaryNetGBP values are valid.
    # They must not be removed or changed.

    negative_monetary = int(
        (df["MonetaryNetGBP"] < 0).sum()
    )

    zero_monetary = int(
        (df["MonetaryNetGBP"] == 0).sum()
    )

    print("\n[PASS] Numerical and business validation completed.")

    # --------------------------------------------------------
    # 6. Descriptive statistical analysis
    # --------------------------------------------------------

    profile = df[PROFILE_COLUMNS].describe(
        percentiles=[
            0.01,
            0.05,
            0.25,
            0.50,
            0.75,
            0.95,
            0.99
        ]
    ).T

    profile["missing_count"] = (
        df[PROFILE_COLUMNS].isna().sum()
    )

    profile["zero_count"] = (
        df[PROFILE_COLUMNS] == 0
    ).sum()

    profile["negative_count"] = (
        df[PROFILE_COLUMNS] < 0
    ).sum()

    profile.to_csv(
        OUTPUT_DIR / "numeric_profile.csv"
    )

    print("\n[PASS] Descriptive statistics generated.")

    # --------------------------------------------------------
    # 7. Skewness analysis
    # --------------------------------------------------------

    skewness = (
        df[PROFILE_COLUMNS]
        .skew(numeric_only=True)
        .sort_values(
            key=lambda x: x.abs(),
            ascending=False
        )
    )

    skewness.rename("skewness").to_csv(
        OUTPUT_DIR / "skewness_report.csv"
    )

    print("\n[PASS] Skewness analysis completed.")

    # --------------------------------------------------------
    # 8. Spearman correlation analysis
    # --------------------------------------------------------

    correlation_columns = [
        "RecencyDays",
        "FrequencyInvoices",
        "MonetaryNetGBP",
        "GrossSalesGBP",
        "CancellationAbsGBP",
        "CustomerAOV_GBP",
        "MeanBasketSKUs",
        "MedianBasketSKUs",
        "CategoryBreadth",
        "ActiveMonths",
        "ValidSalesUnits",
        "TradeMedianInvoiceUnits",
        "TradeMedianBasketSKUs",
        "TradeIntensityScore"
    ]

    correlation = df[
        correlation_columns
    ].corr(method="spearman")

    correlation.to_csv(
        OUTPUT_DIR / "spearman_correlation.csv"
    )

    print("\n[PASS] Spearman correlation generated.")

    # --------------------------------------------------------
    # 9. Create data quality report
    # --------------------------------------------------------

    report = [
        "GIFT GALORE - STAGE 5",
        "RFM INITIAL EDA AND DATA QUALITY REPORT",
        "=" * 55,
        "",
        f"Dataset: {DATA_PATH.name}",
        f"Number of customers: {len(df):,}",
        f"Number of columns: {len(df.columns)}",
        f"Unique customers: {df['CustomerKey'].nunique():,}",
        f"Missing values: {total_missing}",
        f"Duplicate customer keys: {df['CustomerKey'].duplicated().sum()}",
        "",
        f"Reference date: {reference_dates.iloc[0].date()}",
        (
            "Last purchase date range: "
            f"{last_purchase_dates.min().date()} to "
            f"{last_purchase_dates.max().date()}"
        ),
        "Recency date consistency: PASS",
        "Market share validation: PASS",
        "",
        (
            "Negative MonetaryNetGBP values retained: "
            f"{negative_monetary}"
        ),
        f"Zero MonetaryNetGBP values: {zero_monetary}",
        "",
        (
            "TradeStyleProxy distribution: "
            f"{df['TradeStyleProxy'].value_counts().sort_index().to_dict()}"
        ),
        "",
        "IMPORTANT NOTES:",
        "1. CustomerKey is an identifier, not a clustering feature.",
        "2. Negative MonetaryNetGBP values must be preserved.",
        (
            "3. TradeIntensityScore and TradeStyleProxy are "
            "full-population descriptive proxy outputs."
        ),
        (
            "4. This script performs EDA only; "
            "no clustering model has been fitted."
        ),
        (
            "5. Final transformations and scaling must be "
            "fitted on the designated training partition only."
        )
    ]

    report_path = OUTPUT_DIR / "data_quality_report.txt"

    report_path.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    # Machine-readable checks
    checks = pd.DataFrame([
        {
            "check": "expected_row_count",
            "result": "PASS",
            "value": len(df)
        },
        {
            "check": "unique_customer_key",
            "result": "PASS",
            "value": df["CustomerKey"].nunique()
        },
        {
            "check": "missing_cells",
            "result": "PASS",
            "value": total_missing
        },
        {
            "check": "reference_date",
            "result": "PASS",
            "value": str(reference_dates.iloc[0].date())
        },
        {
            "check": "recency_date_arithmetic",
            "result": "PASS",
            "value": "all rows"
        },
        {
            "check": "market_share_sums",
            "result": "PASS",
            "value": "all rows within 0.02 pp"
        },
        {
            "check": "negative_net_monetary_retained",
            "result": "INFO",
            "value": negative_monetary
        }
    ])

    checks.to_csv(
        OUTPUT_DIR / "quality_checks.csv",
        index=False
    )

    # --------------------------------------------------------
    # 10. Feature distribution visualizations
    # --------------------------------------------------------

    number_of_columns = 3

    number_of_rows = int(
        np.ceil(len(PLOT_COLUMNS) / number_of_columns)
    )

    fig, axes = plt.subplots(
        number_of_rows,
        number_of_columns,
        figsize=(16, 4.2 * number_of_rows)
    )

    axes = np.array(axes).reshape(-1)

    for ax, column in zip(axes, PLOT_COLUMNS):

        values = df[column].dropna()

        ax.hist(values, bins=40)

        ax.set_title(column)

        ax.set_xlabel("Raw value")

        ax.set_ylabel("Number of customers")

        ax.grid(alpha=0.2)

    for ax in axes[len(PLOT_COLUMNS):]:
        ax.set_visible(False)

    fig.suptitle(
        "RFM and Behaviour Feature Distributions - Raw Values",
        fontsize=15
    )

    fig.tight_layout(
        rect=[0, 0, 1, 0.98]
    )

    fig.savefig(
        FIGURE_DIR / "raw_feature_histograms.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    # --------------------------------------------------------
    # 11. Correlation heatmap
    # --------------------------------------------------------

    fig, ax = plt.subplots(
        figsize=(13, 10)
    )

    image = ax.imshow(
        correlation.to_numpy(),
        aspect="auto",
        vmin=-1,
        vmax=1
    )

    ax.set_xticks(
        range(len(correlation.columns))
    )

    ax.set_yticks(
        range(len(correlation.index))
    )

    ax.set_xticklabels(
        correlation.columns,
        rotation=75,
        ha="right",
        fontsize=8
    )

    ax.set_yticklabels(
        correlation.index,
        fontsize=8
    )

    ax.set_title(
        "Spearman Correlation - Candidate Behaviour Measures"
    )

    fig.colorbar(
        image,
        ax=ax,
        label="Spearman correlation"
    )

    fig.tight_layout()

    fig.savefig(
        FIGURE_DIR / "spearman_correlation_heatmap.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    # --------------------------------------------------------
    # 12. Final output
    # --------------------------------------------------------

    print("\n" + "=" * 60)

    print("RFM INITIAL EDA COMPLETED SUCCESSFULLY")

    print("=" * 60)

    print(f"\nCustomers analyzed: {len(df):,}")

    print(
        "Negative net monetary values retained:",
        negative_monetary
    )

    print(f"\nOutput directory: {OUTPUT_DIR}")

    print("\nGenerated files:")

    print("- numeric_profile.csv")
    print("- skewness_report.csv")
    print("- spearman_correlation.csv")
    print("- quality_checks.csv")
    print("- data_quality_report.txt")
    print("- figures/raw_feature_histograms.png")
    print("- figures/spearman_correlation_heatmap.png")

    print("\nReview all outputs before model development.")


if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print(f"\nERROR: {error}", file=sys.stderr)

        sys.exit(1)
