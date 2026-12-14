
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


# ============================================================
# GIFT GALORE | STAGE 5 | ASSOCIATION DATA AUDIT
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "basket_invoice_sku.csv"

OUTPUT_DIR = BASE_DIR / "association_audit_outputs"
FIGURE_DIR = OUTPUT_DIR / "figures"

EXPECTED_ROWS = 492_911
EXPECTED_INVOICES = 18_957
EXPECTED_PRODUCTS = 3_796
EXPECTED_DIMENSION_CATEGORIES = 15

SUPPORT_LEVELS = (0.005, 0.01, 0.015)

REQUIRED_COLUMNS = [
    "InvoiceNo", "InvoiceTimestamp", "YearMonth", "Season",
    "CustomerKey", "IdentificationStatus", "Country", "Region",
    "Continent", "MarketScope", "ProductKey", "StockCode",
    "Description", "ProductCategory", "PairQuantity",
    "PairGrossRevenueGBP", "WeightedUnitPriceGBP",
    "PairFactLineCount", "IsBulkPair",
]


def sha256_file(path: Path) -> str:

    h = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)

    return h.hexdigest()


def check(rows, name, ok, observed, expected, note=""):

    rows.append({
        "check": name,
        "status": "PASS" if ok else "FAIL",
        "observed": str(observed),
        "expected": str(expected),
        "note": note,
    })

    if not ok:
        raise ValueError(
            f"Audit failed: {name}. "
            f"Observed={observed}; expected={expected}. {note}"
        )


def main():

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Cannot find {DATA_PATH.name}. "
            "Put it beside this script."
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("GIFT GALORE - ASSOCIATION DATA AUDIT")
    print("=" * 60)

    df = pd.read_csv(
        DATA_PATH,
        dtype={"StockCode": "string"}
    )

    checks = []

    # --------------------------------------------------------
    # 1. SCHEMA AND ROW-GRAIN VALIDATION
    # --------------------------------------------------------

    missing_cols = sorted(
        set(REQUIRED_COLUMNS) - set(df.columns)
    )

    extra_cols = sorted(
        set(df.columns) - set(REQUIRED_COLUMNS)
    )

    check(
        checks,
        "required_columns_present",
        not missing_cols,
        missing_cols,
        "none"
    )

    check(
        checks,
        "no_unexpected_columns",
        not extra_cols,
        extra_cols,
        "none"
    )

    check(
        checks,
        "row_count",
        len(df) == EXPECTED_ROWS,
        len(df),
        EXPECTED_ROWS
    )

    missing = df[REQUIRED_COLUMNS].isna().sum()

    missing.rename("missing_count").rename_axis(
        "column"
    ).reset_index().to_csv(
        OUTPUT_DIR / "missing_values_report.csv",
        index=False
    )

    check(
        checks,
        "no_missing_values",
        int(missing.sum()) == 0,
        int(missing.sum()),
        0
    )

    duplicate_pairs = int(
        df.duplicated(["InvoiceNo", "StockCode"]).sum()
    )

    check(
        checks,
        "unique_invoice_stockcode_pairs",
        duplicate_pairs == 0,
        duplicate_pairs,
        0
    )

    duplicate_product_pairs = int(
        df.duplicated(["InvoiceNo", "ProductKey"]).sum()
    )

    check(
        checks,
        "unique_invoice_productkey_pairs",
        duplicate_product_pairs == 0,
        duplicate_product_pairs,
        0
    )

    invoice_count = int(df["InvoiceNo"].nunique())
    product_count = int(df["StockCode"].nunique())
    product_key_count = int(df["ProductKey"].nunique())

    check(
        checks,
        "unique_invoice_count",
        invoice_count == EXPECTED_INVOICES,
        invoice_count,
        EXPECTED_INVOICES
    )

    check(
        checks,
        "unique_stockcode_count",
        product_count == EXPECTED_PRODUCTS,
        product_count,
        EXPECTED_PRODUCTS
    )

    check(
        checks,
        "unique_productkey_count",
        product_key_count == EXPECTED_PRODUCTS,
        product_key_count,
        EXPECTED_PRODUCTS
    )

    # --------------------------------------------------------
    # 2. DATE VALIDATION
    # --------------------------------------------------------

    # InvoiceNo, not timestamp, defines the transaction.

    ts = pd.to_datetime(
        df["InvoiceTimestamp"],
        errors="coerce"
    )

    check(
        checks,
        "valid_invoice_timestamps",
        ts.notna().all(),
        int(ts.isna().sum()),
        0
    )

    df["InvoiceTimestampParsed"] = ts

    date = ts.dt.normalize()

    in_window = (
        (date >= pd.Timestamp("2010-12-01"))
        & (date < pd.Timestamp("2011-12-01"))
    )

    check(
        checks,
        "dates_within_stage1_window",
        in_window.all(),
        f"{date.min().date()} to {date.max().date()}",
        "2010-12-01 through 2011-11-30"
    )

    ym_mismatch = int(
        (
            ts.dt.strftime("%Y-%m")
            != df["YearMonth"].astype(str)
        ).sum()
    )

    check(
        checks,
        "yearmonth_matches_timestamp",
        ym_mismatch == 0,
        ym_mismatch,
        0
    )

    # --------------------------------------------------------
    # 3. NUMERICAL AND BUSINESS VALIDATION
    # --------------------------------------------------------

    numeric_cols = [
        "PairQuantity",
        "PairGrossRevenueGBP",
        "WeightedUnitPriceGBP",
        "PairFactLineCount",
        "IsBulkPair",
        "CustomerKey",
        "ProductKey",
    ]

    for col in numeric_cols:
        df[col] = pd.to_numeric(
            df[col],
            errors="raise"
        )

    check(
        checks,
        "positive_pair_quantity",
        (df.PairQuantity > 0).all(),
        int((df.PairQuantity <= 0).sum()),
        0
    )

    fractional_qty = int(
        (
            ~np.isclose(
                df.PairQuantity,
                np.round(df.PairQuantity)
            )
        ).sum()
    )

    check(
        checks,
        "integer_pair_quantity",
        fractional_qty == 0,
        fractional_qty,
        0
    )

    check(
        checks,
        "positive_pair_gross_revenue",
        (df.PairGrossRevenueGBP > 0).all(),
        int((df.PairGrossRevenueGBP <= 0).sum()),
        0
    )

    check(
        checks,
        "positive_weighted_unit_price",
        (df.WeightedUnitPriceGBP > 0).all(),
        int((df.WeightedUnitPriceGBP <= 0).sum()),
        0
    )

    check(
        checks,
        "positive_pair_fact_line_count",
        (df.PairFactLineCount > 0).all(),
        int((df.PairFactLineCount <= 0).sum()),
        0
    )

    bulk_values = sorted(
        df.IsBulkPair.dropna().unique().tolist()
    )

    check(
        checks,
        "binary_bulk_flag",
        set(bulk_values).issubset({0, 1}),
        bulk_values,
        "0 or 1"
    )

    calculated_price = (
        df.PairGrossRevenueGBP / df.PairQuantity
    )

    max_price_diff = float(
        (
            calculated_price
            - df.WeightedUnitPriceGBP
        ).abs().max()
    )

    price_ok = np.allclose(
        calculated_price,
        df.WeightedUnitPriceGBP,
        rtol=1e-9,
        atol=1e-7
    )

    check(
        checks,
        "weighted_unit_price_reconciles",
        price_ok,
        f"max absolute difference={max_price_diff:.12g}",
        "floating-point tolerance"
    )

    # --------------------------------------------------------
    # 4. CUSTOMER IDENTIFICATION VALIDATION
    # --------------------------------------------------------

    allowed_status = {
        "Registered",
        "Unidentified"
    }

    statuses = set(
        df.IdentificationStatus.dropna().unique()
    )

    check(
        checks,
        "valid_identification_status",
        statuses.issubset(allowed_status),
        sorted(statuses),
        sorted(allowed_status)
    )

    id_ok = (
        (
            (df.CustomerKey == -1)
            & (df.IdentificationStatus == "Unidentified")
        )
        |
        (
            (df.CustomerKey > 0)
            & (df.IdentificationStatus == "Registered")
        )
    )

    check(
        checks,
        "customer_key_matches_status",
        id_ok.all(),
        int((~id_ok).sum()),
        0
    )

    # --------------------------------------------------------
    # 5. INVOICE AND PRODUCT CONSISTENCY
    # --------------------------------------------------------

    invoice_meta = [
        "YearMonth",
        "Season",
        "CustomerKey",
        "IdentificationStatus",
        "Country",
        "Region",
        "Continent",
        "MarketScope",
    ]

    meta_variation = {
        col: int(
            df.groupby("InvoiceNo")[col]
            .nunique(dropna=False)
            .gt(1).sum()
        )
        for col in invoice_meta
    }

    check(
        checks,
        "invoice_metadata_consistency",
        sum(meta_variation.values()) == 0,
        meta_variation,
        "zero inconsistent invoice-level metadata"
    )

    product_conflicts = {
        "ProductKey_to_StockCode": int(
            df.groupby("ProductKey")
            .StockCode.nunique().gt(1).sum()
        ),

        "StockCode_to_ProductKey": int(
            df.groupby("StockCode")
            .ProductKey.nunique().gt(1).sum()
        ),

        "StockCode_to_Category": int(
            df.groupby("StockCode")
            .ProductCategory.nunique().gt(1).sum()
        ),
    }

    check(
        checks,
        "product_dimension_consistency",
        sum(product_conflicts.values()) == 0,
        product_conflicts,
        "zero conflicting mappings"
    )

    # --------------------------------------------------------
    # 6. DOCUMENT TIMESTAMP VARIATION
    # --------------------------------------------------------

    timestamp_summary = (
        df.groupby("InvoiceNo").InvoiceTimestampParsed
        .agg(
            timestamp_value_count="nunique",
            timestamp_min="min",
            timestamp_max="max"
        )
        .reset_index()
    )

    timestamp_variance = timestamp_summary[
        timestamp_summary.timestamp_value_count > 1
    ].copy()

    timestamp_variance.to_csv(
        OUTPUT_DIR / "invoice_timestamp_variance.csv",
        index=False
    )

    timestamp_variance_count = len(timestamp_variance)

    # Warning only. The source file stays unchanged.
    checks.append({
        "check": "invoice_timestamp_constant_within_invoice",
        "status": (
            "WARNING"
            if timestamp_variance_count
            else "PASS"
        ),
        "observed": str(timestamp_variance_count),
        "expected": "0",
        "note": (
            "Stage 4 dictionary describes this as invoice "
            "minimum timestamp. InvoiceNo defines baskets."
        ),
    })

    # --------------------------------------------------------
    # 7. PRODUCT CATEGORY COVERAGE
    # --------------------------------------------------------

    categories = sorted(
        df.ProductCategory.dropna().unique().tolist()
    )

    check(
        checks,
        "observed_basket_categories",
        len(categories) <= EXPECTED_DIMENSION_CATEGORIES,
        len(categories),
        f"no more than {EXPECTED_DIMENSION_CATEGORIES} dimension categories",
        "Categories without valid-sale basket rows are absent."
    )

    # --------------------------------------------------------
    # 8. CREATE ONE ROW PER INVOICE
    # --------------------------------------------------------

    invoices = df.groupby(
        "InvoiceNo",
        as_index=False
    ).agg(
        InvoiceTimestampMin=(
            "InvoiceTimestampParsed", "min"
        ),
        InvoiceTimestampMax=(
            "InvoiceTimestampParsed", "max"
        ),
        TimestampValueCount=(
            "InvoiceTimestampParsed", "nunique"
        ),
        YearMonth=("YearMonth", "first"),
        Season=("Season", "first"),
        CustomerKey=("CustomerKey", "first"),
        IdentificationStatus=(
            "IdentificationStatus", "first"
        ),
        Country=("Country", "first"),
        SKUCount=("StockCode", "nunique"),
        PairRows=("StockCode", "size"),
        TotalUnits=("PairQuantity", "sum"),
        GrossRevenueGBP=(
            "PairGrossRevenueGBP", "sum"
        ),
        IsBulkInvoice=("IsBulkPair", "max"),
    )

    check(
        checks,
        "invoice_summary_count",
        len(invoices) == EXPECTED_INVOICES,
        len(invoices),
        EXPECTED_INVOICES
    )

    invoices.to_csv(
        OUTPUT_DIR / "invoice_transaction_summary.csv",
        index=False
    )

    # Basket size distribution.

    size_dist = (
        invoices.groupby("SKUCount")
        .size()
        .rename("InvoiceCount")
        .reset_index()
    )

    size_dist["InvoiceSharePct"] = (
        size_dist.InvoiceCount / invoice_count * 100
    )

    size_dist.to_csv(
        OUTPUT_DIR / "basket_size_distribution.csv",
        index=False
    )

    # Largest baskets for review.

    invoices.nlargest(
        20,
        "SKUCount"
    ).to_csv(
        OUTPUT_DIR / "largest_20_baskets.csv",
        index=False
    )

    # --------------------------------------------------------
    # 9. PRODUCT SUPPORT ANALYSIS
    # --------------------------------------------------------

    product_freq = df.groupby(
        "StockCode",
        as_index=False
    ).agg(
        InvoiceCount=("InvoiceNo", "nunique"),
        Description=("Description", "first"),
        ProductCategory=("ProductCategory", "first"),
    )

    product_freq["Support"] = (
        product_freq.InvoiceCount / invoice_count
    )

    product_freq = product_freq.sort_values(
        ["InvoiceCount", "StockCode"],
        ascending=[False, True]
    )

    product_freq.to_csv(
        OUTPUT_DIR / "product_frequency_support.csv",
        index=False
    )

    # Compare minimum support thresholds.

    support_rows = []

    for support in SUPPORT_LEVELS:

        min_count = math.ceil(
            support * invoice_count
        )

        support_rows.append({
            "minimum_support": support,
            "minimum_invoice_count": min_count,
            "frequent_single_items": int(
                (product_freq.InvoiceCount >= min_count).sum()
            ),
            "transaction_count": invoice_count,
        })

    pd.DataFrame(support_rows).to_csv(
        OUTPUT_DIR / "support_threshold_analysis.csv",
        index=False
    )

    # --------------------------------------------------------
    # 10. REGISTERED VS UNIDENTIFIED TRANSACTIONS
    # --------------------------------------------------------

    id_summary = invoices.groupby(
        "IdentificationStatus",
        as_index=False
    ).agg(
        InvoiceCount=("InvoiceNo", "nunique"),
        CustomerKeyCount=("CustomerKey", "nunique"),
        PairRows=("PairRows", "sum"),
    )

    id_summary["InvoiceSharePct"] = (
        id_summary.InvoiceCount / invoice_count * 100
    )

    id_summary.to_csv(
        OUTPUT_DIR / "invoice_identification_summary.csv",
        index=False
    )

    # --------------------------------------------------------
    # 11. BULK SENSITIVITY
    # --------------------------------------------------------

    bulk_pairs = df[
        df.IsBulkPair.eq(1)
    ].copy()

    bulk_invoice_ids = sorted(
        bulk_pairs.InvoiceNo.unique().tolist()
    )

    exbulk_df = df[
        ~df.InvoiceNo.isin(bulk_invoice_ids)
    ].copy()

    exbulk_invoices = invoices[
        ~invoices.InvoiceNo.isin(bulk_invoice_ids)
    ].copy()

    pd.DataFrame([
        {
            "population": "primary_all_transactions",
            "transactions": int(
                invoices.InvoiceNo.nunique()
            ),
            "invoice_sku_pairs": int(len(df)),
            "unique_products": int(df.StockCode.nunique()),
        },
        {
            "population": "sensitivity_excluding_bulk_invoices",
            "transactions": int(
                exbulk_invoices.InvoiceNo.nunique()
            ),
            "invoice_sku_pairs": int(len(exbulk_df)),
            "unique_products": int(
                exbulk_df.StockCode.nunique()
            ),
        },
    ]).to_csv(
        OUTPUT_DIR / "bulk_sensitivity_summary.csv",
        index=False
    )

    bulk_pairs.to_csv(
        OUTPUT_DIR / "bulk_flagged_pairs.csv",
        index=False
    )

    # --------------------------------------------------------
    # 12. CATEGORY COVERAGE REPORT
    # --------------------------------------------------------

    category_summary = df.groupby(
        "ProductCategory",
        as_index=False
    ).agg(
        InvoiceSKUPairs=("StockCode", "size"),
        UniqueProducts=("StockCode", "nunique"),
        Transactions=("InvoiceNo", "nunique"),
    ).sort_values(
        "InvoiceSKUPairs",
        ascending=False
    )

    category_summary.to_csv(
        OUTPUT_DIR / "category_coverage.csv",
        index=False
    )

    # --------------------------------------------------------
    # 13. VISUALIZATIONS
    # --------------------------------------------------------

    fig, ax = plt.subplots(figsize=(10, 5))

    ax.hist(
        invoices.SKUCount,
        bins=50
    )

    ax.set(
        title="Basket Size Distribution",
        xlabel="Unique SKUs per Invoice",
        ylabel="Number of Invoices"
    )

    ax.grid(alpha=0.2)

    fig.tight_layout()

    fig.savefig(
        FIGURE_DIR / "basket_size_histogram.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    top20 = product_freq.head(20).sort_values(
        "InvoiceCount"
    )

    fig, ax = plt.subplots(figsize=(10, 7))

    ax.barh(
        top20.StockCode.astype(str),
        top20.InvoiceCount
    )

    ax.set(
        title="Top 20 Products by Invoice Support",
        xlabel="Number of Invoices",
        ylabel="StockCode"
    )

    ax.grid(axis="x", alpha=0.2)

    fig.tight_layout()

    fig.savefig(
        FIGURE_DIR / "top_20_product_support.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    # --------------------------------------------------------
    # 14. SAVE AUDIT REPORTS
    # --------------------------------------------------------

    pd.DataFrame(checks).to_csv(
        OUTPUT_DIR / "data_quality_checks.csv",
        index=False
    )

    largest = invoices.loc[
        invoices.SKUCount.idxmax()
    ]

    summary = [
        "GIFT GALORE - STAGE 5 ASSOCIATION DATA AUDIT",
        "=" * 58,

        f"Input: {DATA_PATH.name}",
        f"SHA-256: {sha256_file(DATA_PATH)}",

        f"Invoice-SKU rows: {len(df):,}",
        f"Transactions: {invoice_count:,}",
        f"Unique StockCodes: {product_count:,}",
        f"Observed basket categories: {len(categories)}",

        f"Missing values: {int(missing.sum())}",
        f"Duplicate invoice-SKU pairs: {duplicate_pairs}",

        (
            "Unidentified invoices: "
            f"{int((invoices.IdentificationStatus == 'Unidentified').sum()):,}"
        ),

        f"Bulk-flagged invoices: {len(bulk_invoice_ids)}",

        (
            "Transactions excluding bulk invoices: "
            f"{len(exbulk_invoices):,}"
        ),

        f"Mean basket size: {invoices.SKUCount.mean():.4f} SKUs",
        f"Median basket size: {invoices.SKUCount.median():.0f} SKUs",

        (
            f"Largest basket: Invoice {int(largest.InvoiceNo)} "
            f"({int(largest.SKUCount):,} SKUs)"
        ),

        f"Invoices with timestamp variance: {timestamp_variance_count}",

        "",

        "TRANSACTION DEFINITION:",
        "One InvoiceNo = one transaction.",
        "One distinct canonical StockCode = one item.",
        "PairQuantity is a quantity measure, not item multiplicity.",
        "PairFactLineCount is a QA measure, not basket multiplicity.",
        "CustomerKey=-1 / Unidentified remains included.",
        "This handoff contains valid-sale merchandise baskets only.",
        "The original CSV was not changed.",
    ]

    (OUTPUT_DIR / "association_audit_summary.txt").write_text(
        "\n".join(summary),
        encoding="utf-8"
    )

    manifest = {
        "input_file": DATA_PATH.name,
        "input_sha256": sha256_file(DATA_PATH),
        "rows": int(len(df)),
        "transactions": invoice_count,
        "unique_stockcodes": product_count,
        "unique_productkeys": product_key_count,
        "observed_categories": len(categories),
        "missing_values": int(missing.sum()),
        "duplicate_invoice_stockcode_pairs": duplicate_pairs,
        "bulk_invoice_ids": [
            int(x) for x in bulk_invoice_ids
        ],
        "exbulk_transaction_count": int(
            len(exbulk_invoices)
        ),
        "timestamp_variance_invoice_count": int(
            timestamp_variance_count
        ),
        "support_levels_to_test": list(SUPPORT_LEVELS),
        "transaction_definition": (
            "one InvoiceNo = one transaction; "
            "distinct StockCode = one item"
        ),
    }

    (OUTPUT_DIR / "audit_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # 15. FINAL STATUS
    # --------------------------------------------------------

    print("\n[PASS] Dataset schema, row counts, and pair grain validated.")
    print("[PASS] Missing values, identifiers, dates, and numeric fields checked.")
    print("[PASS] Invoice-level and product-level consistency checked.")
    print("[PASS] Transaction, product support, and basket-size reports generated.")
    print("[PASS] Bulk sensitivity population generated.")

    print(
        f"[INFO] {len(categories)} of "
        f"{EXPECTED_DIMENSION_CATEGORIES} dimension categories appear "
        "in valid-sale baskets."
    )

    print(
        f"[WARNING] {timestamp_variance_count} invoices contain "
        "multiple InvoiceTimestamp values across pair rows."
    )

    print(
        f"[INFO] Largest basket: Invoice {int(largest.InvoiceNo)} "
        f"with {int(largest.SKUCount):,} SKUs."
    )

    print(f"\nOutputs: {OUTPUT_DIR}")
    print("ASSOCIATION DATA AUDIT COMPLETED.")


if __name__ == "__main__":
    main()
