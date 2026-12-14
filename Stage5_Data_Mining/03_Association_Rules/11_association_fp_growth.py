
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import mlxtend
import numpy as np
import pandas as pd

from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import (
    fpgrowth,
    association_rules,
)


# ============================================================
# GIFT GALORE | STAGE 5
# FP-GROWTH AND ASSOCIATION RULES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

PREP_DIR = BASE_DIR / "transaction_prep_outputs"

CATALOG_PATH = PREP_DIR / "product_catalog.csv"

OUTPUT_DIR = BASE_DIR / "fp_growth_outputs"

FIGURE_DIR = OUTPUT_DIR / "figures"

EXPERIMENTS_DIR = OUTPUT_DIR / "experiments"


# Four prepared transaction populations.
POPULATIONS = {
    "primary_all": "transactions_primary_all.csv",

    "excluding_bulk": "transactions_excluding_bulk.csv",

    "excluding_largest_basket":
        "transactions_excluding_largest_basket.csv",

    "excluding_bulk_and_largest":
        "transactions_excluding_bulk_and_largest.csv",
}


EXPECTED_TRANSACTIONS = {
    "primary_all": 18957,

    "excluding_bulk": 18956,

    "excluding_largest_basket": 18956,

    "excluding_bulk_and_largest": 18955,
}


SUPPORT_LEVELS = [
    0.005,
    0.01,
    0.015,
]

MAX_ITEMSET_LENGTH = 2

MIN_CONFIDENCE_FOR_SCREENING = 0.30

STRICT_CONFIDENCE_FOR_SCREENING = 0.50

MIN_LIFT_FOR_SCREENING = 1.0

PRIMARY_POPULATION = "primary_all"


# ============================================================
# 1. HELPER FUNCTIONS
# ============================================================

def support_token(value):

    return (
        f"{value:.3f}"
        .replace(".", "_")
    )


def load_json_items(value):

    try:
        items = json.loads(value)

    except (TypeError, json.JSONDecodeError) as error:

        raise ValueError(
            f"Invalid ItemsJSON value: {value}"
        ) from error

    if not isinstance(items, list):
        raise ValueError(
            "ItemsJSON must contain a list."
        )

    items = [str(item).strip() for item in items]

    if not items or any(not item for item in items):
        raise ValueError(
            "An empty or invalid product item was found."
        )

    if len(items) != len(set(items)):
        raise ValueError(
            "Repeated StockCodes exist inside a transaction."
        )

    return sorted(items)


def sku_list(items):

    return sorted(str(item) for item in items)


def describe_items(items, description_map):

    labels = []

    for sku in sku_list(items):

        description = description_map.get(
            sku,
            "Description unavailable"
        )

        labels.append(
            f"{sku} - {description}"
        )

    return " + ".join(labels)


def metric_value(row, column):

    value = row.get(column, np.nan)

    if pd.isna(value):
        return np.nan

    return float(value)


# ============================================================
# 2. LOAD AND VALIDATE TRANSACTIONS
# ============================================================

def load_population(population_name, filename):

    path = PREP_DIR / filename

    if not path.exists():

        raise FileNotFoundError(
            f"Missing transaction file: {path}"
        )

    df = pd.read_csv(
        path,
        dtype={
            "InvoiceNo": "string"
        }
    )

    required = [
        "InvoiceNo",
        "SKUCount",
        "ItemsJSON",
        "IsBulkInvoice",
    ]

    missing = sorted(
        set(required) - set(df.columns)
    )

    if missing:

        raise ValueError(
            f"{population_name}: missing columns {missing}"
        )

    if len(df) != EXPECTED_TRANSACTIONS[population_name]:

        raise ValueError(
            f"{population_name}: expected "
            f"{EXPECTED_TRANSACTIONS[population_name]} "
            f"transactions, received {len(df)}."
        )

    if df["InvoiceNo"].isna().any():

        raise ValueError(
            f"{population_name}: missing InvoiceNo."
        )

    if df["InvoiceNo"].duplicated().any():

        raise ValueError(
            f"{population_name}: duplicate InvoiceNo."
        )

    if df["ItemsJSON"].isna().any():

        raise ValueError(
            f"{population_name}: missing ItemsJSON."
        )

    if df["SKUCount"].isna().any():

        raise ValueError(
            f"{population_name}: missing SKUCount."
        )

    if (
        pd.to_numeric(
            df["SKUCount"],
            errors="raise"
        ) < 1
    ).any():

        raise ValueError(
            f"{population_name}: invalid basket size."
        )

    item_lists = []

    for _, row in df.iterrows():

        items = load_json_items(row["ItemsJSON"])

        if len(items) != int(row["SKUCount"]):

            raise ValueError(
                f"SKUCount mismatch for InvoiceNo "
                f"{row['InvoiceNo']}."
            )

        item_lists.append(items)

    df["parsed_items"] = item_lists

    # The primary population should contain the bulk invoice.
    # Sensitivity populations should not.

    # Validate bulk invoice membership for each population.

    df["IsBulkInvoice"] = pd.to_numeric(
        df["IsBulkInvoice"],
        errors="raise"
    )

    if not set(df["IsBulkInvoice"].unique()).issubset({0, 1}):
        raise ValueError(
            f"{population_name}: invalid bulk flags."
        )

    expected_bulk_invoice_ids = {
        "primary_all": {"541431"},
        "excluding_bulk": set(),
        "excluding_largest_basket": {"541431"},
        "excluding_bulk_and_largest": set(),
    }

    expected_ids = expected_bulk_invoice_ids.get(
        population_name
    )

    if expected_ids is None:
        raise ValueError(
            f"Unknown population: {population_name}"
        )

    actual_bulk_invoice_ids = set(
        df.loc[
            df["IsBulkInvoice"].eq(1),
            "InvoiceNo"
        ].astype(str)
    )

    if actual_bulk_invoice_ids != expected_ids:

        raise ValueError(
            f"{population_name}: unexpected bulk invoices. "
            f"Actual={actual_bulk_invoice_ids}, "
            f"Expected={expected_ids}"
        )

    return df

# ============================================================
# 3. BUILD THE PRODUCT CATALOG
# ============================================================

def load_product_catalog():

    if not CATALOG_PATH.exists():

        raise FileNotFoundError(
            f"Product catalog not found: {CATALOG_PATH}"
        )

    catalog = pd.read_csv(
        CATALOG_PATH,
        dtype={"StockCode": "string"}
    )

    required = [
        "StockCode",
        "Description",
        "ProductCategory",
    ]

    if not set(required).issubset(catalog.columns):

        raise ValueError(
            "Product catalog is missing required columns."
        )

    if catalog["StockCode"].duplicated().any():

        raise ValueError(
            "Duplicate StockCodes in product catalog."
        )

    catalog["StockCode"] = (
        catalog["StockCode"].astype(str).str.strip()
    )

    description_map = (
        catalog.set_index("StockCode")["Description"]
        .fillna("Description unavailable")
        .astype(str)
        .to_dict()
    )

    category_map = (
        catalog.set_index("StockCode")["ProductCategory"]
        .fillna("Unclassified")
        .astype(str)
        .to_dict()
    )

    return catalog, description_map, category_map


# ============================================================
# 4. CONVERT TRANSACTIONS TO A SPARSE MATRIX
# ============================================================

def build_sparse_matrix(transactions):

    baskets = transactions["parsed_items"].tolist()

    encoder = TransactionEncoder()

    encoded = encoder.fit(baskets).transform(
        baskets,
        sparse=True
    )

    sparse_df = pd.DataFrame.sparse.from_spmatrix(
        encoded,
        columns=encoder.columns_
    )

    # Validate the encoded transaction matrix.

    if sparse_df.shape[0] != len(transactions):

        raise ValueError(
            "Sparse matrix row count mismatch."
        )

    actual_row_totals = np.asarray(
        encoded.sum(axis=1)
    ).ravel()

    expected_row_totals = (
        transactions["SKUCount"].to_numpy()
    )

    if not np.array_equal(
        actual_row_totals,
        expected_row_totals
    ):

        raise ValueError(
            "Sparse matrix changed basket sizes."
        )

    density = (
        encoded.nnz
        / (encoded.shape[0] * encoded.shape[1])
    )

    return sparse_df, encoded, density


# ============================================================
# 5. CONVERT FREQUENT ITEMSETS TO OUTPUT TABLE
# ============================================================

def export_itemsets(
    frequent_itemsets,
    transaction_count,
    min_support,
    description_map,
    population_name,
):

    records = []

    for _, row in frequent_itemsets.iterrows():

        items = sku_list(row["itemsets"])

        count = int(
            round(
                float(row["support"])
                * transaction_count
            )
        )

        records.append({

            "population": population_name,

            "minimum_support_threshold": min_support,

            "itemset_size": len(items),

            "items_json": json.dumps(
                items,
                ensure_ascii=False
            ),

            "stockcodes": " + ".join(items),

            "product_descriptions": describe_items(
                items,
                description_map
            ),

            "support": float(row["support"]),

            "transaction_count": count,

            "total_transactions": transaction_count,
        })

    columns = [
        "population",
        "minimum_support_threshold",
        "itemset_size",
        "items_json",
        "stockcodes",
        "product_descriptions",
        "support",
        "transaction_count",
        "total_transactions",
    ]

    result = pd.DataFrame(
        records,
        columns=columns
    )

    if not result.empty:

        result = result.sort_values(
            ["itemset_size", "support", "stockcodes"],
            ascending=[True, False, True]
        ).reset_index(drop=True)

    return result


# ============================================================
# 6. GENERATE DIRECTED ASSOCIATION RULES
# ============================================================

def export_rules(
    frequent_itemsets,
    transaction_count,
    min_support,
    description_map,
    category_map,
    population_name,
):

    if frequent_itemsets.empty:

        return pd.DataFrame()

    pair_count = int(
        frequent_itemsets["itemsets"]
        .map(len)
        .eq(2)
        .sum()
    )

    if pair_count == 0:

        return pd.DataFrame()

    # Generate all valid directional rules.
    # No confidence threshold is applied here.

    rules = association_rules(
        frequent_itemsets,
        metric="confidence",
        min_threshold=0.0,
    )

    records = []

    for _, row in rules.iterrows():

        antecedents = sku_list(
            row["antecedents"]
        )

        consequents = sku_list(
            row["consequents"]
        )

        if (
            len(antecedents) != 1
            or len(consequents) != 1
        ):

            raise ValueError(
                "Unexpected non-pairwise rule generated."
            )

        a = antecedents[0]

        c = consequents[0]

        support = metric_value(row, "support")

        confidence = metric_value(row, "confidence")

        lift = metric_value(row, "lift")

        antecedent_support = metric_value(
            row,
            "antecedent support"
        )

        consequent_support = metric_value(
            row,
            "consequent support"
        )

        leverage = metric_value(
            row,
            "leverage"
        )

        conviction = metric_value(
            row,
            "conviction"
        )

        rule_key = json.dumps(
            [antecedents, consequents],
            ensure_ascii=False,
            separators=(",", ":")
        )

        records.append({

            "population": population_name,

            "minimum_support_threshold": min_support,

            "minimum_support_count": math.ceil(
                min_support * transaction_count
            ),

            "rule_key": rule_key,

            "antecedent_skus": json.dumps(antecedents),

            "consequent_skus": json.dumps(consequents),

            "antecedent_stockcode": a,

            "consequent_stockcode": c,

            "antecedent_description": description_map.get(
                a,
                "Description unavailable"
            ),

            "consequent_description": description_map.get(
                c,
                "Description unavailable"
            ),

            "antecedent_category": category_map.get(
                a,
                "Unclassified"
            ),

            "consequent_category": category_map.get(
                c,
                "Unclassified"
            ),

            "rule_text": (
                f"{a} -> {c}"
            ),

            "readable_rule": (
                f"{a} ({description_map.get(a, 'N/A')})"
                f" -> "
                f"{c} ({description_map.get(c, 'N/A')})"
            ),

            "support": support,

            "support_count": int(
                round(support * transaction_count)
            ),

            "antecedent_support": antecedent_support,

            "antecedent_invoice_count": int(
                round(
                    antecedent_support * transaction_count
                )
            ),

            "consequent_support": consequent_support,

            "consequent_invoice_count": int(
                round(
                    consequent_support * transaction_count
                )
            ),

            "confidence": confidence,

            "lift": lift,

            "leverage": leverage,

            "conviction": conviction,
        })

    output = pd.DataFrame(records)

    if output.empty:

        return output

    output = output.sort_values(
        ["lift", "confidence", "support"],
        ascending=[False, False, False]
    ).reset_index(drop=True)

    return output


# ============================================================
# 7. RUN FP-GROWTH FOR ONE POPULATION
# ============================================================

def run_population(
    population_name,
    transactions,
    description_map,
    category_map,
):

    population_dir = (
        EXPERIMENTS_DIR / population_name
    )

    population_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    transaction_count = len(transactions)

    unique_product_count = int(
        transactions["parsed_items"]
        .explode()
        .nunique()
    )

    print("\n" + "-" * 65)

    print(f"POPULATION: {population_name}")

    print(f"Transactions: {transaction_count:,}")

    print(f"Unique products: {unique_product_count:,}")

    # Build the matrix only once per population.

    sparse_df, encoded, density = build_sparse_matrix(
        transactions
    )

    print(
        f"Sparse matrix: {encoded.shape[0]:,} x "
        f"{encoded.shape[1]:,}"
    )

    print(
        f"Matrix density: {density:.6%}"
    )

    print(
        f"Nonzero product indicators: {encoded.nnz:,}"
    )

    experiment_rows = []

    rules_by_support = {}

    for min_support in SUPPORT_LEVELS:

        start_time = time.perf_counter()

        token = support_token(min_support)

        print(
            f"\nRunning FP-Growth: "
            f"min_support={min_support:.3%}"
        )

        minimum_count = math.ceil(
            min_support * transaction_count
        )

        # ----------------------------------------------------
        # FP-GROWTH
        # ----------------------------------------------------

        frequent_itemsets = fpgrowth(
            sparse_df,
            min_support=min_support,
            use_colnames=True,
            max_len=MAX_ITEMSET_LENGTH,
        )

        itemsets_output = export_itemsets(
            frequent_itemsets,
            transaction_count,
            min_support,
            description_map,
            population_name,
        )

        # ----------------------------------------------------
        # ASSOCIATION RULES
        # ----------------------------------------------------

        rules_output = export_rules(
            frequent_itemsets,
            transaction_count,
            min_support,
            description_map,
            category_map,
            population_name,
        )

        if rules_output.empty:

            screened_30 = pd.DataFrame()

            screened_50 = pd.DataFrame()

            top_100 = pd.DataFrame()

        else:

            # Candidate screening only.
            # All original rules are preserved separately.

            screened_30 = rules_output[
                (
                    rules_output["confidence"]
                    >= MIN_CONFIDENCE_FOR_SCREENING
                )
                &
                (
                    rules_output["lift"]
                    > MIN_LIFT_FOR_SCREENING
                )
            ].copy()

            screened_50 = rules_output[
                (
                    rules_output["confidence"]
                    >= STRICT_CONFIDENCE_FOR_SCREENING
                )
                &
                (
                    rules_output["lift"]
                    > MIN_LIFT_FOR_SCREENING
                )
            ].copy()

            top_100 = rules_output.head(100).copy()

        # ----------------------------------------------------
        # SAVE FILES
        # ----------------------------------------------------

        save_dir = population_dir / f"support_{token}"

        save_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        itemsets_output.to_csv(
            save_dir / "frequent_itemsets.csv",
            index=False,
            encoding="utf-8-sig"
        )

        rules_output.to_csv(
            save_dir / "all_association_rules.csv",
            index=False,
            encoding="utf-8-sig"
        )

        screened_30.to_csv(
            save_dir / "candidate_rules_confidence_30_lift_gt_1.csv",
            index=False,
            encoding="utf-8-sig"
        )

        screened_50.to_csv(
            save_dir / "candidate_rules_confidence_50_lift_gt_1.csv",
            index=False,
            encoding="utf-8-sig"
        )

        top_100.to_csv(
            save_dir / "top_100_rules_by_lift.csv",
            index=False,
            encoding="utf-8-sig"
        )

        rules_by_support[min_support] = rules_output.copy()

        # ----------------------------------------------------
        # EXPERIMENT SUMMARY
        # ----------------------------------------------------

        itemset_sizes = (
            itemsets_output["itemset_size"]
            if not itemsets_output.empty
            else pd.Series(dtype=int)
        )

        singleton_count = int(
            itemset_sizes.eq(1).sum()
        )

        pair_itemset_count = int(
            itemset_sizes.eq(2).sum()
        )

        elapsed = (
            time.perf_counter() - start_time
        )

        max_lift = (
            float(rules_output["lift"].max())
            if not rules_output.empty
            else np.nan
        )

        median_lift = (
            float(rules_output["lift"].median())
            if not rules_output.empty
            else np.nan
        )

        experiment_rows.append({

            "population": population_name,

            "transactions": transaction_count,

            "unique_products": unique_product_count,

            "minimum_support": min_support,

            "minimum_support_transaction_count": minimum_count,

            "frequent_single_items": singleton_count,

            "frequent_product_pairs": pair_itemset_count,

            "directed_association_rules": len(rules_output),

            "candidate_rules_confidence_ge_30_lift_gt_1":
                len(screened_30),

            "candidate_rules_confidence_ge_50_lift_gt_1":
                len(screened_50),

            "maximum_lift": max_lift,

            "median_rule_lift": median_lift,

            "matrix_density": density,

            "sparse_nonzero_entries": int(encoded.nnz),

            "runtime_seconds": elapsed,
        })

        print(
            f"[PASS] Frequent single items: {singleton_count:,}"
        )

        print(
            f"[PASS] Frequent product pairs: {pair_itemset_count:,}"
        )

        print(
            f"[PASS] Directed rules: {len(rules_output):,}"
        )

        print(
            f"[INFO] Candidate rules (confidence >= 0.30, lift > 1): "
            f"{len(screened_30):,}"
        )

        print(
            f"[INFO] Runtime: {elapsed:.2f} seconds"
        )

    del sparse_df
    del encoded

    return experiment_rows, rules_by_support


# ============================================================
# 8. COMPARE RULES ACROSS SENSITIVITY POPULATIONS
# ============================================================

def compare_rule_sensitivity(all_rule_results):

    sensitivity_rows = []

    detail_frames = []

    alternative_populations = [
        "excluding_bulk",
        "excluding_largest_basket",
        "excluding_bulk_and_largest",
    ]

    for min_support in SUPPORT_LEVELS:

        primary = all_rule_results[
            (
                PRIMARY_POPULATION,
                min_support
            )
        ]

        for alternative in alternative_populations:

            other = all_rule_results[
                (
                    alternative,
                    min_support
                )
            ]

            left = primary[
                [
                    "rule_key",
                    "support",
                    "confidence",
                    "lift",
                ]
            ].copy()

            right = other[
                [
                    "rule_key",
                    "support",
                    "confidence",
                    "lift",
                ]
            ].copy()

            left = left.rename(columns={
                "support": "primary_support",
                "confidence": "primary_confidence",
                "lift": "primary_lift",
            })

            right = right.rename(columns={
                "support": "sensitivity_support",
                "confidence": "sensitivity_confidence",
                "lift": "sensitivity_lift",
            })

            comparison = left.merge(
                right,
                on="rule_key",
                how="outer",
                indicator=True,
                validate="one_to_one"
            )

            comparison["population"] = alternative

            comparison["minimum_support"] = min_support

            comparison["rule_status"] = (
                comparison["_merge"].map({
                    "both": "retained",
                    "left_only": "primary_only",
                    "right_only": "sensitivity_only",
                })
            )

            comparison["support_change"] = (
                comparison["sensitivity_support"]
                - comparison["primary_support"]
            )

            comparison["confidence_change"] = (
                comparison["sensitivity_confidence"]
                - comparison["primary_confidence"]
            )

            comparison["lift_change"] = (
                comparison["sensitivity_lift"]
                - comparison["primary_lift"]
            )

            base_count = len(left)

            alternative_count = len(right)

            common_count = int(
                comparison["_merge"].eq("both").sum()
            )

            primary_only = int(
                comparison["_merge"].eq("left_only").sum()
            )

            alternative_only = int(
                comparison["_merge"].eq("right_only").sum()
            )

            union_count = (
                base_count
                + alternative_count
                - common_count
            )

            jaccard = (
                common_count / union_count
                if union_count
                else 1.0
            )

            common_rules = comparison[
                comparison["_merge"].eq("both")
            ]

            sensitivity_rows.append({

                "population": alternative,

                "minimum_support": min_support,

                "primary_rule_count": base_count,

                "sensitivity_rule_count": alternative_count,

                "common_rules": common_count,

                "primary_only_rules": primary_only,

                "sensitivity_only_rules": alternative_only,

                "jaccard_similarity": jaccard,

                "median_absolute_support_change": (
                    common_rules["support_change"].abs().median()
                    if common_count else np.nan
                ),

                "median_absolute_confidence_change": (
                    common_rules["confidence_change"].abs().median()
                    if common_count else np.nan
                ),

                "median_absolute_lift_change": (
                    common_rules["lift_change"].abs().median()
                    if common_count else np.nan
                ),
            })

            detail_frames.append(
                comparison.drop(columns="_merge")
            )

    summary_df = pd.DataFrame(
        sensitivity_rows
    )

    details_df = (
        pd.concat(
            detail_frames,
            ignore_index=True
        )
        if detail_frames
        else pd.DataFrame()
    )

    return summary_df, details_df


# ============================================================
# 9. MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    FIGURE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    EXPERIMENTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)

    print("GIFT GALORE - FP-GROWTH AND ASSOCIATION RULES")

    print("=" * 65)

    print(
        f"mlxtend version: {mlxtend.__version__}"
    )

    print(
        f"Maximum itemset length: {MAX_ITEMSET_LENGTH}"
    )

    catalog, description_map, category_map = (
        load_product_catalog()
    )

    print(
        f"\n[PASS] Product catalog loaded: "
        f"{len(catalog):,} products."
    )

    experiment_summaries = []

    all_rule_results = {}

    combined_rule_frames = []

    for population_name, filename in POPULATIONS.items():

        print(
            f"\nLoading population: {population_name}"
        )

        transactions = load_population(
            population_name,
            filename
        )

        # Verify every basket product has a catalog entry.

        observed_codes = set(
            transactions["parsed_items"].explode()
        )

        catalog_codes = set(
            catalog["StockCode"].astype(str)
        )

        unknown_codes = observed_codes - catalog_codes

        if unknown_codes:

            raise ValueError(
                f"Unknown StockCodes in {population_name}: "
                f"{sorted(unknown_codes)[:10]}"
            )

        rows, rules_by_support = run_population(
            population_name,
            transactions,
            description_map,
            category_map,
        )

        experiment_summaries.extend(rows)

        for support, rules in rules_by_support.items():

            all_rule_results[
                (population_name, support)
            ] = rules

            if not rules.empty:

                combined_rule_frames.append(
                    rules.copy()
                )

    # --------------------------------------------------------
    # SAVE MASTER EXPERIMENT SUMMARY
    # --------------------------------------------------------

    summary_df = pd.DataFrame(
        experiment_summaries
    )

    summary_df.to_csv(
        OUTPUT_DIR / "fp_growth_experiment_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # SAVE CONSOLIDATED RULES
    # --------------------------------------------------------

    if combined_rule_frames:

        combined_rules = pd.concat(
            combined_rule_frames,
            ignore_index=True
        )

    else:

        combined_rules = pd.DataFrame()

    combined_rules.to_csv(
        OUTPUT_DIR / "all_rules_all_experiments.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # RULE SENSITIVITY COMPARISON
    # --------------------------------------------------------

    sensitivity_summary, sensitivity_details = (
        compare_rule_sensitivity(
            all_rule_results
        )
    )

    sensitivity_summary.to_csv(
        OUTPUT_DIR / "rule_sensitivity_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    sensitivity_details.to_csv(
        OUTPUT_DIR / "rule_sensitivity_details.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # FINAL MANIFEST
    # --------------------------------------------------------

    manifest = {

        "project": "Gift Galore - BIDM Stage 5",

        "technique": "FP-Growth Association Rule Mining",

        "mlxtend_version": mlxtend.__version__,

        "transaction_definition": (
            "One InvoiceNo = one transaction; "
            "one distinct StockCode = one product item."
        ),

        "populations": list(POPULATIONS.keys()),

        "minimum_support_levels": SUPPORT_LEVELS,

        "maximum_itemset_length": MAX_ITEMSET_LENGTH,

        "association_rules": {

            "generation_confidence_threshold": 0.0,

            "candidate_screen_confidence": (
                MIN_CONFIDENCE_FOR_SCREENING
            ),

            "strict_screen_confidence": (
                STRICT_CONFIDENCE_FOR_SCREENING
            ),

            "candidate_screen_lift": (
                MIN_LIFT_FOR_SCREENING
            ),
        },

        "metrics": [
            "Support",
            "Confidence",
            "Lift",
            "Leverage",
            "Conviction",
        ],

        "primary_population": PRIMARY_POPULATION,

        "sensitivity_populations": [
            "excluding_bulk",
            "excluding_largest_basket",
            "excluding_bulk_and_largest",
        ],

        "max_len_note": (
            "This run mines single items and product pairs. "
            "Three-item combinations require a separate justified run."
        ),

        "interpretation_note": (
            "Association indicates co-occurrence, not causality."
        ),
    }

    (OUTPUT_DIR / "fp_growth_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # HUMAN-READABLE REPORT
    # --------------------------------------------------------

    lines = [

        "GIFT GALORE - STAGE 5",

        "FP-GROWTH ASSOCIATION RULE RESULTS",

        "=" * 65,

        "",

        f"mlxtend version: {mlxtend.__version__}",

        "Algorithm: FP-Growth",

        "Maximum itemset length: 2",


        "Exploratory minimum support: 0.5%",

        "Main reporting support: 1.0% (conservative sensitivity: 1.5%)",

        "Rule generation confidence threshold: 0.0",

        "Candidate screening: confidence >= 0.30 and lift > 1",

        "Strict candidate screening: confidence >= 0.50 and lift > 1",

        "",

        "METRIC DEFINITIONS:",

        "Support = P(A and B) across invoices.",

        "Confidence(A -> B) = P(B | A).",

        "Lift(A -> B) = Confidence(A -> B) / Support(B).",

        "Lift > 1 indicates positive co-occurrence association.",

        "Association does not establish causality.",

        "",

        "EXPERIMENT SUMMARY:",

    ]

    for _, row in summary_df.iterrows():

        lines.extend([

            "",

            (
                f"{row['population']} | "
                f"Support={row['minimum_support']:.3%}"
            ),

            f"Transactions: {int(row['transactions']):,}",

            (
                "Frequent single items: "
                f"{int(row['frequent_single_items']):,}"
            ),

            (
                "Frequent product pairs: "
                f"{int(row['frequent_product_pairs']):,}"
            ),

            (
                "Directed rules: "
                f"{int(row['directed_association_rules']):,}"
            ),

            (
                "Candidate rules (Confidence >= 0.30, Lift > 1): "
                f"{int(row['candidate_rules_confidence_ge_30_lift_gt_1']):,}"
            ),

        ])

    lines.extend([

        "",

        "IMPORTANT LIMITATIONS:",

        "Rules describe invoice-level co-occurrence.",

        "Unidentified invoices remain valid independent transactions.",

        "A large basket can generate many co-occurrences.",

        "Sensitivity results must be reviewed before selecting rules.",

        "No causal or promotional-effect claim is made.",

        "No final rules are selected automatically.",

    ])

    (
        OUTPUT_DIR / "fp_growth_results_report.txt"
    ).write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # FINAL STATUS
    # --------------------------------------------------------

    print("\n" + "=" * 65)

    print("FP-GROWTH EXPERIMENTS COMPLETED SUCCESSFULLY")

    print("=" * 65)

    print(
        f"\nTotal experiments: {len(summary_df)}"
    )

    print(
        f"Total saved directed rules: {len(combined_rules):,}"
    )

    print(
        f"Total sensitivity comparisons: "
        f"{len(sensitivity_summary)}"
    )

    print(
        f"\nOutput directory: {OUTPUT_DIR}"
    )

    print("\nReview all rules before business interpretation.")


if __name__ == "__main__":

    main()
