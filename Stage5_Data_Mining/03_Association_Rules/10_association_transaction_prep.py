
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


# ============================================================
# GIFT GALORE - STAGE 5
# ASSOCIATION TRANSACTION PREPARATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_PATH = BASE_DIR / "basket_invoice_sku.csv"

AUDIT_DIR = BASE_DIR / "association_audit_outputs"

OUTPUT_DIR = BASE_DIR / "transaction_prep_outputs"

EXPECTED_ROWS = 492_911

EXPECTED_TRANSACTIONS = 18_957

EXPECTED_PRODUCTS = 3_796

EXPECTED_BULK_INVOICE = 541431

EXPECTED_LARGEST_INVOICE = 573585

EXPECTED_LARGEST_BASKET = 1106


# ------------------------------------------------------------
# 1. HELPERS
# ------------------------------------------------------------

def sha256_file(path: Path) -> str:

    digest = hashlib.sha256()

    with path.open("rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):

            digest.update(chunk)

    return digest.hexdigest()


def save_csv(df: pd.DataFrame, path: Path):

    df.to_csv(
        path,
        index=False,
        encoding="utf-8-sig"
    )


def build_transaction_table(
    source: pd.DataFrame,
    population_name: str,
    excluded_invoice_ids: set
):

    # Remove entire invoices, not individual SKU rows.

    work = source[
        ~source["InvoiceNo"].isin(excluded_invoice_ids)
    ].copy()

    if work.empty:
        raise ValueError(
            f"{population_name}: empty transaction population."
        )

    # One row per InvoiceNo.
    # ItemsJSON contains unique canonical StockCodes.

    transactions = (
        work.groupby("InvoiceNo", sort=True)
        .agg(

            InvoiceTimestampMin=(
                "InvoiceTimestamp",
                "min"
            ),

            InvoiceTimestampMax=(
                "InvoiceTimestamp",
                "max"
            ),

            YearMonth=(
                "YearMonth",
                "first"
            ),

            Season=(
                "Season",
                "first"
            ),

            CustomerKey=(
                "CustomerKey",
                "first"
            ),

            IdentificationStatus=(
                "IdentificationStatus",
                "first"
            ),

            Country=(
                "Country",
                "first"
            ),

            MarketScope=(
                "MarketScope",
                "first"
            ),

            SKUCount=(
                "StockCode",
                "nunique"
            ),

            PairRows=(
                "StockCode",
                "size"
            ),

            TotalUnits=(
                "PairQuantity",
                "sum"
            ),

            GrossRevenueGBP=(
                "PairGrossRevenueGBP",
                "sum"
            ),

            IsBulkInvoice=(
                "IsBulkPair",
                "max"
            ),

            ItemsJSON=(
                "StockCode",
                lambda values: json.dumps(
                    sorted(set(values.astype(str)))
                )
            ),
        )
        .reset_index()
    )

    transactions["Population"] = population_name

    # Validate the constructed transactions.

    for _, row in transactions.iterrows():

        items = json.loads(row["ItemsJSON"])

        if len(items) != len(set(items)):
            raise ValueError(
                "Repeated items found inside a transaction."
            )

        if len(items) != int(row["SKUCount"]):
            raise ValueError(
                "Item count does not match SKUCount."
            )

        if len(items) < 1:
            raise ValueError(
                "An empty transaction was generated."
            )

    if transactions["InvoiceNo"].duplicated().any():
        raise ValueError(
            "Duplicate InvoiceNo in transaction output."
        )

    return transactions.sort_values(
        "InvoiceNo"
    ).reset_index(drop=True)


# ------------------------------------------------------------
# 2. MAIN
# ------------------------------------------------------------

def main():

    if not DATA_PATH.exists():
        raise FileNotFoundError(DATA_PATH)

    if not AUDIT_DIR.exists():
        raise FileNotFoundError(
            "Run the association data audit first."
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)

    print("GIFT GALORE - ASSOCIATION TRANSACTION PREPARATION")

    print("=" * 65)

    source = pd.read_csv(
        DATA_PATH,
        dtype={"StockCode": "string"}
    )

    # --------------------------------------------------------
    # 3. SOURCE VALIDATION
    # --------------------------------------------------------

    if len(source) != EXPECTED_ROWS:
        raise ValueError(
            "Unexpected source row count."
        )

    if source.isna().any().any():
        raise ValueError(
            "Missing values detected in source data."
        )

    if source.duplicated(
        ["InvoiceNo", "StockCode"]
    ).any():
        raise ValueError(
            "Duplicate InvoiceNo-StockCode pairs detected."
        )

    if (
        source["StockCode"].astype(str).str.strip().eq("")
    ).any():
        raise ValueError(
            "Blank StockCode detected."
        )

    if (
        source["PairQuantity"] <= 0
    ).any():
        raise ValueError(
            "Invalid pair quantity."
        )

    if (
        source["WeightedUnitPriceGBP"] <= 0
    ).any():
        raise ValueError(
            "Invalid weighted unit price."
        )

    print("\n[PASS] Source data validated.")

    # --------------------------------------------------------
    # 4. IDENTIFY SPECIAL INVOICES
    # --------------------------------------------------------

    bulk_invoice_ids = set(
        source.loc[
            source["IsBulkPair"].eq(1),
            "InvoiceNo"
        ].unique()
    )

    invoice_sizes = (
        source.groupby("InvoiceNo")["StockCode"]
        .nunique()
    )

    largest_invoice = int(
        invoice_sizes.idxmax()
    )

    largest_basket_size = int(
        invoice_sizes.max()
    )

    if bulk_invoice_ids != {EXPECTED_BULK_INVOICE}:

        raise ValueError(
            f"Unexpected bulk invoice IDs: {bulk_invoice_ids}"
        )

    if largest_invoice != EXPECTED_LARGEST_INVOICE:
        raise ValueError(
            f"Unexpected largest invoice: {largest_invoice}"
        )

    if largest_basket_size != EXPECTED_LARGEST_BASKET:
        raise ValueError(
            "Unexpected largest basket size."
        )

    print(
        f"[INFO] Bulk invoice: {sorted(bulk_invoice_ids)}"
    )

    print(
        f"[INFO] Largest basket: "
        f"{largest_invoice} ({largest_basket_size} SKUs)"
    )

    # --------------------------------------------------------
    # 5. DEFINE FOUR POPULATIONS
    # --------------------------------------------------------

    populations = {

        "primary_all": set(),

        "excluding_bulk": bulk_invoice_ids,

        "excluding_largest_basket": {
            largest_invoice
        },

        "excluding_bulk_and_largest": (
            bulk_invoice_ids | {largest_invoice}
        ),
    }

    summaries = []

    generated_files = {}

    all_transaction_tables = {}

    # --------------------------------------------------------
    # 6. BUILD TRANSACTION LISTS
    # --------------------------------------------------------

    for population_name, excluded_ids in populations.items():

        print(
            f"\nBuilding: {population_name}"
        )

        transactions = build_transaction_table(
            source,
            population_name,
            excluded_ids
        )

        filename = (
            f"transactions_{population_name}.csv"
        )

        save_csv(
            transactions,
            OUTPUT_DIR / filename
        )

        all_transaction_tables[
            population_name
        ] = transactions

        generated_files[population_name] = filename

        # Validate population size.

        expected_count = (
            EXPECTED_TRANSACTIONS
            - len(excluded_ids)
        )

        if len(transactions) != expected_count:
            raise ValueError(
                f"{population_name}: unexpected transaction count."
            )

        if (
            transactions["ItemsJSON"]
            .isna()
            .any()
        ):
            raise ValueError(
                "Missing ItemsJSON values."
            )

        summary = {

            "population": population_name,

            "excluded_invoices": len(excluded_ids),

            "transaction_count": len(transactions),

            "invoice_sku_pairs": int(
                transactions["PairRows"].sum()
            ),

            "unique_products": len(
                set(
                    item
                    for items_json in transactions["ItemsJSON"]
                    for item in json.loads(items_json)
                )
            ),

            "mean_basket_size": (
                transactions["SKUCount"].mean()
            ),

            "median_basket_size": (
                transactions["SKUCount"].median()
            ),

            "p90_basket_size": (
                transactions["SKUCount"].quantile(.90)
            ),

            "p95_basket_size": (
                transactions["SKUCount"].quantile(.95)
            ),

            "p99_basket_size": (
                transactions["SKUCount"].quantile(.99)
            ),

            "maximum_basket_size": int(
                transactions["SKUCount"].max()
            ),

            "unidentified_invoices": int(
                transactions[
                    "IdentificationStatus"
                ].eq("Unidentified").sum()
            ),

            "timestamp_variance_invoices": int(
                (
                    transactions["InvoiceTimestampMin"]
                    != transactions["InvoiceTimestampMax"]
                ).sum()
            ),
        }

        summaries.append(summary)

        print(
            f"[PASS] {population_name}: "
            f"{len(transactions):,} transactions"
        )

    # --------------------------------------------------------
    # 7. PRODUCT CATALOG
    # --------------------------------------------------------

    product_catalog = (
        source[
            [
                "ProductKey",
                "StockCode",
                "Description",
                "ProductCategory"
            ]
        ]
        .drop_duplicates()
        .sort_values("StockCode")
        .reset_index(drop=True)
    )

    if product_catalog["StockCode"].duplicated().any():
        raise ValueError(
            "A StockCode maps to multiple catalog records."
        )

    save_csv(
        product_catalog,
        OUTPUT_DIR / "product_catalog.csv"
    )

    # --------------------------------------------------------
    # 8. POPULATION SUMMARY
    # --------------------------------------------------------

    summary_df = pd.DataFrame(summaries)

    save_csv(
        summary_df,
        OUTPUT_DIR / "transaction_population_summary.csv"
    )

    # --------------------------------------------------------
    # 9. OUTLIER INVESTIGATION
    # --------------------------------------------------------

    primary = all_transaction_tables["primary_all"]

    special_invoice_ids = [
        EXPECTED_BULK_INVOICE,
        EXPECTED_LARGEST_INVOICE
    ]

    special_details = primary[
        primary["InvoiceNo"].isin(
            special_invoice_ids
        )
    ].copy()

    save_csv(
        special_details,
        OUTPUT_DIR / "special_invoice_review.csv"
    )

    # --------------------------------------------------------
    # 10. REPRODUCIBILITY MANIFEST
    # --------------------------------------------------------

    manifest = {

        "project": "Gift Galore - Stage 5 Association",

        "source_file": DATA_PATH.name,

        "source_sha256": sha256_file(DATA_PATH),

        "source_rows": len(source),

        "transaction_definition": (
            "One InvoiceNo represents one transaction. "
            "Distinct canonical StockCode represents one item."
        ),

        "quantity_rule": (
            "PairQuantity and PairFactLineCount do not "
            "multiply item presence."
        ),

        "unidentified_rule": (
            "CustomerKey=-1 is a pooled sentinel, "
            "not one customer. Unidentified invoices remain included."
        ),

        "bulk_invoice_ids": sorted(
            int(x) for x in bulk_invoice_ids
        ),

        "largest_basket": {

            "invoice": largest_invoice,

            "sku_count": largest_basket_size,
        },

        "populations": {

            name: {

                "excluded_invoices": sorted(
                    int(x) for x in excluded
                ),

                "transaction_count": len(
                    all_transaction_tables[name]
                ),

                "output_file": generated_files[name],
            }

            for name, excluded in populations.items()
        },

        "generated_at_utc": (
            datetime.now(timezone.utc).isoformat()
        ),
    }

    (OUTPUT_DIR / "transaction_prep_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # 11. HUMAN-READABLE REPORT
    # --------------------------------------------------------

    lines = [

        "GIFT GALORE - ASSOCIATION TRANSACTION PREPARATION",

        "=" * 60,

        "",

        "TRANSACTION DEFINITION:",

        "One invoice number = one transaction.",

        "One distinct StockCode = one product item.",

        "Quantity does not create repeated basket items.",

        "Unidentified invoices remain included.",

        "",

        "POPULATION COMPARISON:",

    ]

    for _, row in summary_df.iterrows():

        lines.extend([

            "",

            str(row["population"]),

            f"Transactions: {int(row['transaction_count']):,}",

            f"Unique products: {int(row['unique_products']):,}",

            f"Mean basket size: {row['mean_basket_size']:.2f}",

            f"Median basket size: {row['median_basket_size']:.2f}",

            f"Maximum basket size: {int(row['maximum_basket_size']):,}",

        ])

    lines.extend([

        "",

        "SENSITIVITY DESIGN:",

        "Primary: all invoices.",

        "Sensitivity 1: exclude the bulk invoice.",

        "Sensitivity 2: exclude the largest basket.",

        "Sensitivity 3: exclude both invoices.",

        "",

        "No original source values were changed.",

    ])

    (
        OUTPUT_DIR / "transaction_preparation_report.txt"
    ).write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # 12. FINAL STATUS
    # --------------------------------------------------------

    print("\n" + "=" * 65)

    print("TRANSACTION PREPARATION COMPLETED SUCCESSFULLY")

    print("=" * 65)

    print("\nGenerated populations:")

    for name, filename in generated_files.items():

        print(f"- {filename}")

    print("\nAdditional outputs:")

    print("- product_catalog.csv")

    print("- transaction_population_summary.csv")

    print("- special_invoice_review.csv")

    print("- transaction_prep_manifest.json")

    print("- transaction_preparation_report.txt")

    print(f"\nOutput directory: {OUTPUT_DIR}")


if __name__ == "__main__":

    main()
