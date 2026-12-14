
from pathlib import Path
import sqlite3

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
DB = BASE.parent.parent / "Stage2_ETL_&Warehouse" / "gift_galore_dw.db"
RFM = BASE / "customer_rfm.csv"
OUT = BASE / "contract_review_outputs"
FIG = OUT / "figures"

REF_DATE = pd.Timestamp("2011-12-01")

CHECK_COLS = [
    "RecencyDays", "FrequencyInvoices", "MonetaryNetGBP",
    "GrossSalesGBP", "CancellationAbsGBP", "CancellationInvoices",
    "CancellationInvoiceRatePct", "CustomerAOV_GBP",
    "MeanBasketSKUs", "MedianBasketSKUs", "CategoryBreadth",
    "ActiveMonths", "ValidSalesUnits"
]


def read_facts():

    if not DB.exists():
        raise FileNotFoundError(
            f"Stage 2 database not found: {DB}\n"
            "Check the parent BIDM_Stage1-4_Independent_Review folder."
        )

    uri = DB.resolve().as_uri() + "?mode=ro"

    con = sqlite3.connect(uri, uri=True)

    try:
        con.execute("PRAGMA query_only=ON")

        q = """
        SELECT f.CustomerKey, f.InvoiceNo, f.InvoiceTimestamp,
               f.Quantity, f.LineTotal, f.TransactionType,
               f.Is_Bulk_Pair, p.StockCode, p.ProductCategory
        FROM Fact_Sales f
        JOIN Dim_Product p USING (ProductKey)
        WHERE f.Is_In_Window=1 AND f.Is_Merchandise=1
          AND f.TransactionType IN ('Valid Sale','Cancellation')
          AND f.CustomerKey<>-1
        """

        x = pd.read_sql_query(q, con)

    finally:
        con.close()

    if x.empty or x.isna().any().any():
        raise ValueError(
            "Fact query is empty or contains missing values."
        )

    if not x["Is_Bulk_Pair"].isin([0, 1]).all():
        raise ValueError("Is_Bulk_Pair must contain only 0/1.")

    return x


def build_rfm(x):

    valid = x[x.TransactionType.eq("Valid Sale")]

    cancel = x[x.TransactionType.eq("Cancellation")]

    net = (
        x.groupby("CustomerKey")
        .LineTotal.sum()
        .rename("MonetaryNetGBP")
    )

    v = valid.groupby("CustomerKey").agg(
        GrossSalesGBP=("LineTotal", "sum"),
        FrequencyInvoices=("InvoiceNo", "nunique"),
        LastValidPurchase=("InvoiceTimestamp", "max"),
        ActiveMonths=(
            "InvoiceTimestamp",
            lambda s: s.astype(str).str[:7].nunique()
        ),
        ValidSalesUnits=("Quantity", "sum"),
        CategoryBreadth=("ProductCategory", "nunique"),
    )

    c = cancel.groupby("CustomerKey").agg(
        CancellationAbsGBP=(
            "LineTotal", lambda s: s.abs().sum()
        ),
        CancellationInvoices=("InvoiceNo", "nunique"),
    )

    baskets = (
        valid.groupby(["CustomerKey", "InvoiceNo"])
        .agg(BasketSKUs=("StockCode", "nunique"))
        .reset_index()
    )

    b = baskets.groupby("CustomerKey").BasketSKUs.agg(
        MeanBasketSKUs="mean",
        MedianBasketSKUs="median"
    )

    out = (
        net.to_frame()
        .join(v, how="inner")
        .join(c, how="left")
        .join(b)
    )

    out[["CancellationAbsGBP", "CancellationInvoices"]] = (
        out[["CancellationAbsGBP", "CancellationInvoices"]].fillna(0)
    )

    out["CancellationInvoices"] = (
        out["CancellationInvoices"].astype(int)
    )

    out["RecencyDays"] = (
        REF_DATE - pd.to_datetime(out["LastValidPurchase"].str[:10])
    ).dt.days

    out["CancellationInvoiceRatePct"] = (
        out["CancellationInvoices"] / out["FrequencyInvoices"] * 100
    )

    out["CustomerAOV_GBP"] = (
        out["GrossSalesGBP"] / out["FrequencyInvoices"]
    )

    return (
        out.reset_index()
        .sort_values("CustomerKey")
        .reset_index(drop=True)
    )


def compare_default(stage4, rebuilt):

    m = stage4[["CustomerKey"] + CHECK_COLS].merge(
        rebuilt[["CustomerKey"] + CHECK_COLS],
        on="CustomerKey",
        suffixes=("_stage4", "_rebuilt"),
        validate="one_to_one",
        indicator=True
    )

    if not m["_merge"].eq("both").all():
        raise ValueError(
            "Default RFM customer keys do not match Stage 4."
        )

    rows = []

    for col in CHECK_COLS:

        a = m[f"{col}_stage4"].astype(float)
        b = m[f"{col}_rebuilt"].astype(float)

        ok = np.isclose(a, b, rtol=1e-9, atol=1e-7)

        rows.append({
            "field": col,
            "mismatches": int((~ok).sum()),
            "max_absolute_difference": float(
                np.max(np.abs(a-b))
            ),
            "result": "PASS" if ok.all() else "FAIL"
        })

    result = pd.DataFrame(rows)

    if not result.result.eq("PASS").all():
        raise ValueError(
            "Rebuilt default RFM failed Stage 4 reconciliation."
        )

    return result


def transformations(stage4):

    definitions = {
        "FrequencyInvoices": (
            "FrequencyInvoices_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),

        "MonetaryNetGBP": (
            "MonetaryNetGBP_signed_log1p",
            lambda s: np.sign(s) * np.log1p(np.abs(s)),
            "signed_log1p"
        ),

        "GrossSalesGBP": (
            "GrossSalesGBP_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),

        "CancellationAbsGBP": (
            "CancellationAbsGBP_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),

        "CustomerAOV_GBP": (
            "CustomerAOV_GBP_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),

        "MeanBasketSKUs": (
            "MeanBasketSKUs_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),

        "MedianBasketSKUs": (
            "MedianBasketSKUs_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),

        "ValidSalesUnits": (
            "ValidSalesUnits_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),

        "TradeMedianInvoiceUnits": (
            "TradeMedianInvoiceUnits_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),

        "TradeMedianBasketSKUs": (
            "TradeMedianBasketSKUs_log1p",
            lambda s: np.log1p(s),
            "log1p"
        ),
    }

    enriched = stage4.copy()
    rows = []

    for raw_col, (new_col, fn, label) in definitions.items():

        raw = pd.to_numeric(
            enriched[raw_col],
            errors="raise"
        ).astype(float)

        if raw.isna().any() or not np.isfinite(raw).all():
            raise ValueError(f"Invalid values in {raw_col}.")

        if label == "log1p" and (raw < 0).any():
            raise ValueError(
                f"{raw_col} has negative values; log1p not valid."
            )

        transformed = fn(raw)

        enriched[new_col] = transformed

        rows.append({
            "raw_feature": raw_col,
            "transformed_feature": new_col,
            "transformation": label,
            "raw_skewness": raw.skew(),
            "transformed_skewness": transformed.skew(),
            "raw_min": raw.min(),
            "raw_median": raw.median(),
            "raw_p95": raw.quantile(.95),
            "raw_max": raw.max(),
            "transformed_min": transformed.min(),
            "transformed_median": transformed.median(),
            "transformed_p95": transformed.quantile(.95),
            "transformed_max": transformed.max(),
            "negative_values_retained": int((raw < 0).sum()),
            "zero_values": int((raw == 0).sum())
        })

    return enriched, pd.DataFrame(rows)


def main():

    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    stage4 = pd.read_csv(RFM)

    if len(stage4) != 4293 or stage4.CustomerKey.duplicated().any():
        raise ValueError(
            "Stage 4 RFM must have 4,293 unique customers."
        )

    facts = read_facts()

    print(
        f"[PASS] Read {len(facts):,} relevant warehouse fact rows read-only."
    )

    # 1. Rebuild default RFM and reconcile against Stage 4.

    default = build_rfm(facts)

    if len(default) != 4293:
        raise ValueError(
            f"Expected 4,293 default customers; got {len(default)}."
        )

    reconciliation = compare_default(stage4, default)

    reconciliation.to_csv(
        OUT / "default_rfm_reconciliation.csv",
        index=False
    )

    print(
        "[PASS] Rebuilt default RFM reconciles with "
        "all selected Stage 4 fields."
    )

    # 2. Exclude bulk-pair fact rows for sensitivity analysis.

    exbulk = build_rfm(
        facts[facts.Is_Bulk_Pair.eq(0)].copy()
    )

    exbulk_keys = set(exbulk.CustomerKey)
    all_keys = set(stage4.CustomerKey)

    missing_keys = sorted(all_keys - exbulk_keys)

    if not exbulk_keys.issubset(all_keys):
        raise ValueError("Unexpected keys in ex-bulk data.")

    exbulk.to_csv(
        OUT / "customer_rfm_excluding_bulk_pairs.csv",
        index=False
    )

    sorted_keys = sorted(all_keys)

    pd.DataFrame({
        "CustomerKey": sorted_keys,
        "has_nonbulk_valid_purchase": [
            key in exbulk_keys for key in sorted_keys
        ],
        "status": [
            "Included" if key in exbulk_keys
            else "No non-bulk valid purchase"
            for key in sorted_keys
        ]
    }).to_csv(
        OUT / "bulk_sensitivity_customer_membership.csv",
        index=False
    )

    # Compare only the customers present in both populations.

    common = default[
        default.CustomerKey.isin(exbulk_keys)
    ].merge(
        exbulk,
        on="CustomerKey",
        suffixes=("_all", "_exbulk"),
        validate="one_to_one"
    )

    compare_cols = [
        "RecencyDays",
        "FrequencyInvoices",
        "MonetaryNetGBP",
        "GrossSalesGBP",
        "CancellationAbsGBP",
        "CancellationInvoices",
        "CustomerAOV_GBP",
        "MeanBasketSKUs",
        "MedianBasketSKUs",
        "CategoryBreadth",
        "ActiveMonths",
        "ValidSalesUnits"
    ]

    rows = []

    for col in compare_cols:

        a = common[f"{col}_all"].astype(float)
        b = common[f"{col}_exbulk"].astype(float)

        rows.append({
            "feature": col,
            "customers_compared": len(common),
            "mean_all_purchases": a.mean(),
            "mean_excluding_bulk": b.mean(),
            "median_all_purchases": a.median(),
            "median_excluding_bulk": b.median(),
            "customers_changed": int(
                (~np.isclose(
                    a, b, rtol=1e-9, atol=1e-7
                )).sum()
            ),
            "max_absolute_difference": float(
                np.max(np.abs(a-b))
            )
        })

    pd.DataFrame(rows).to_csv(
        OUT / "bulk_sensitivity_feature_comparison.csv",
        index=False
    )

    (
        facts[facts.Is_Bulk_Pair.eq(1)]
        .groupby(["CustomerKey", "TransactionType"])
        .agg(
            fact_rows=("InvoiceNo", "size"),
            invoices=("InvoiceNo", "nunique"),
            signed_line_total_gbp=("LineTotal", "sum")
        )
        .reset_index()
        .to_csv(
            OUT / "bulk_flagged_fact_rows_by_customer.csv",
            index=False
        )
    )

    # 3. Create separate transformed columns and compare distributions.

    enriched, diag = transformations(stage4)

    enriched.to_csv(
        OUT / "customer_rfm_with_transform_candidates.csv",
        index=False
    )

    diag.to_csv(
        OUT / "transformation_diagnostics.csv",
        index=False
    )

    # 4. Save Raw vs Transformed histograms.

    fig, axes = plt.subplots(
        len(diag), 2,
        figsize=(13, 2.5 * len(diag))
    )

    for i, row in diag.iterrows():

        raw_col = row.raw_feature
        trans_col = row.transformed_feature

        axes[i, 0].hist(
            enriched[raw_col],
            bins=40
        )

        axes[i, 0].set_title(f"{raw_col} - Raw")

        axes[i, 1].hist(
            enriched[trans_col],
            bins=40
        )

        axes[i, 1].set_title(
            f"{trans_col} - Transformed"
        )

        axes[i, 0].grid(alpha=.2)
        axes[i, 1].grid(alpha=.2)

    fig.suptitle("RFM Raw vs Transformed Distributions")

    fig.tight_layout(rect=[0, 0, 1, .995])

    fig.savefig(
        FIG / "raw_vs_transformed_distributions.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    # 5. Write summary.

    summary = [
        "GIFT GALORE - STAGE 5 RFM CONTRACT REVIEW",
        f"Stage 4 default customers: {len(all_keys)}",
        f"Customers with non-bulk valid purchases: {len(exbulk_keys)}",
        f"Customers without non-bulk valid purchases: {len(missing_keys)}",
        (
            "Default fields reconciled: "
            f"{(reconciliation.result == 'PASS').sum()}/"
            f"{len(reconciliation)}"
        ),
        "Default RFM includes all valid purchases.",
        (
            "Ex-bulk sensitivity filters Is_Bulk_Pair=1 "
            "from valid sales and cancellation measures."
        ),
        (
            "Customers without a non-bulk valid purchase "
            "are listed separately."
        ),
        "Raw values are retained; transformed columns are diagnostic candidates.",
        "No winsorization or negative MonetaryNetGBP deletion was applied."
    ]

    (OUT / "contract_review_summary.txt").write_text(
        "\n".join(summary),
        encoding="utf-8"
    )

    print(f"[INFO] Ex-bulk customer count: {len(exbulk_keys):,}")
    print(f"[INFO] No non-bulk purchase: {len(missing_keys):,}")
    print("[PASS] Bulk sensitivity and raw/transformed diagnostics generated.")

    print(f"\nOutputs: {OUT}")
    print("RFM CONTRACT REVIEW COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
