
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import mlxtend

from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import (
    fpgrowth,
    association_rules
)


# ============================================================
# GIFT GALORE | STAGE 5
# THREE-ITEM ASSOCIATION ANALYSIS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

PREP_DIR = BASE_DIR / "transaction_prep_outputs"

OUTPUT_DIR = BASE_DIR / "three_item_outputs"

EXPERIMENT_DIR = OUTPUT_DIR / "experiments"

EXPECTED_COUNTS = {
    "primary_all": 18957,
    "excluding_bulk": 18956,
    "excluding_largest_basket": 18956,
    "excluding_bulk_and_largest": 18955,
}

POPULATIONS = {
    "primary_all": "transactions_primary_all.csv",
    "excluding_bulk": "transactions_excluding_bulk.csv",
    "excluding_largest_basket":
        "transactions_excluding_largest_basket.csv",
    "excluding_bulk_and_largest":
        "transactions_excluding_bulk_and_largest.csv",
}

SUPPORT_LEVELS = {
    "primary_all": [0.005, 0.010, 0.015],
    "excluding_bulk": [0.010, 0.015],
    "excluding_largest_basket": [0.010, 0.015],
    "excluding_bulk_and_largest": [0.010, 0.015],
}

MAIN_SUPPORT = 0.010
CONSERVATIVE_SUPPORT = 0.015

MAX_ITEMSET_LENGTH = 3

CONFIDENCE_STRONG = 0.70
LIFT_STRONG = 5.0

CONFIDENCE_CONSERVATIVE = 0.50


# ============================================================
# 1. UTILITIES
# ============================================================

def support_token(value):

    return f"{value:.3f}".replace(".", "_")


def load_items(value):

    items = json.loads(value)

    if not isinstance(items, list):
        raise ValueError("Invalid transaction item list.")

    items = [str(x).strip() for x in items]

    if not items or len(items) != len(set(items)):
        raise ValueError("Empty or duplicated transaction items.")

    return sorted(items)


def describe(items, description_map):

    return " + ".join(
        f"{item} ({description_map.get(item, 'N/A')})"
        for item in sorted(items)
    )


# ============================================================
# 2. INPUT VALIDATION
# ============================================================

def load_inputs():

    catalog_path = PREP_DIR / "product_catalog.csv"

    if not catalog_path.exists():
        raise FileNotFoundError(catalog_path)

    catalog = pd.read_csv(
        catalog_path,
        dtype={"StockCode": "string"}
    )

    if catalog["StockCode"].duplicated().any():
        raise ValueError("Duplicate StockCodes in catalog.")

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

    populations = {}

    catalog_codes = set(description_map)

    for population, filename in POPULATIONS.items():

        path = PREP_DIR / filename

        if not path.exists():
            raise FileNotFoundError(path)

        df = pd.read_csv(
            path,
            dtype={"InvoiceNo": "string"}
        )

        if len(df) != EXPECTED_COUNTS[population]:
            raise ValueError(
                f"{population}: unexpected transaction count."
            )

        if df["InvoiceNo"].duplicated().any():
            raise ValueError(
                f"{population}: duplicate InvoiceNo."
            )

        if df["ItemsJSON"].isna().any():
            raise ValueError(
                f"{population}: missing ItemsJSON."
            )

        baskets = []

        for _, row in df.iterrows():

            items = load_items(row["ItemsJSON"])

            if len(items) != int(row["SKUCount"]):
                raise ValueError(
                    f"SKU count mismatch: {row['InvoiceNo']}"
                )

            if not set(items).issubset(catalog_codes):
                raise ValueError(
                    "Unknown products detected in catalog."
                )

            baskets.append(items)

        df["parsed_items"] = baskets

        populations[population] = df

    return populations, description_map, category_map


# ============================================================
# 3. BUILD SPARSE TRANSACTION MATRIX
# ============================================================

def build_sparse_matrix(df):

    baskets = df["parsed_items"].tolist()

    encoder = TransactionEncoder()

    encoded = encoder.fit(baskets).transform(
        baskets,
        sparse=True
    )

    sparse_df = pd.DataFrame.sparse.from_spmatrix(
        encoded,
        columns=encoder.columns_
    )

    expected_counts = df["SKUCount"].to_numpy()

    actual_counts = np.asarray(
        encoded.sum(axis=1)
    ).ravel()

    if not np.array_equal(
        expected_counts,
        actual_counts
    ):
        raise ValueError(
            "Sparse matrix does not preserve basket sizes."
        )

    density = (
        encoded.nnz
        / (encoded.shape[0] * encoded.shape[1])
    )

    return sparse_df, density


# ============================================================
# 4. EXPORT THREE-ITEM FREQUENT ITEMSETS
# ============================================================

def export_triplets(
    frequent_itemsets,
    population,
    support,
    transaction_count,
    description_map,
    category_map
):

    triple_itemsets = frequent_itemsets[
        frequent_itemsets["itemsets"].map(len).eq(3)
    ]

    records = []

    for _, row in triple_itemsets.iterrows():

        items = sorted(
            str(x) for x in row["itemsets"]
        )

        records.append({

            "population": population,

            "minimum_support": support,

            "itemset_size": 3,

            "items_json": json.dumps(items),

            "stockcodes": " + ".join(items),

            "descriptions": describe(
                items,
                description_map
            ),

            "categories": " | ".join(
                sorted({
                    category_map.get(x, "Unclassified")
                    for x in items
                })
            ),

            "support": float(row["support"]),

            "support_count": int(
                round(
                    float(row["support"])
                    * transaction_count
                )
            ),

            "transaction_count": transaction_count,

        })

    return pd.DataFrame(records)


# ============================================================
# 5. CREATE DIRECTED RULES FROM THREE-ITEMSETS
# ============================================================

def export_three_item_rules(
    frequent_itemsets,
    population,
    support,
    transaction_count,
    description_map,
    category_map
):

    if frequent_itemsets.empty:
        return pd.DataFrame()

    rules = association_rules(
        frequent_itemsets,
        metric="confidence",
        min_threshold=0.0
    )

    # Keep rules whose union contains exactly 3 products.

    rules = rules[
        rules.apply(
            lambda row: len(
                set(row["antecedents"])
                | set(row["consequents"])
            ) == 3,
            axis=1
        )
    ]

    records = []

    for _, row in rules.iterrows():

        antecedents = sorted(
            str(x) for x in row["antecedents"]
        )

        consequents = sorted(
            str(x) for x in row["consequents"]
        )

        all_items = sorted(
            set(antecedents + consequents)
        )

        if len(antecedents) + len(consequents) != 3:
            raise ValueError(
                "Invalid three-product rule partition."
            )

        support_value = float(row["support"])

        confidence = float(row["confidence"])

        lift = float(row["lift"])

        rule_type = (
            f"{len(antecedents)}_to_{len(consequents)}"
        )

        rule_key = json.dumps(
            [antecedents, consequents],
            separators=(",", ":")
        )

        records.append({

            "population": population,

            "minimum_support": support,

            "rule_key": rule_key,

            "rule_type": rule_type,

            "antecedent_skus": json.dumps(antecedents),

            "consequent_skus": json.dumps(consequents),

            "all_three_skus": json.dumps(all_items),

            "antecedent_description": describe(
                antecedents,
                description_map
            ),

            "consequent_description": describe(
                consequents,
                description_map
            ),

            "three_product_description": describe(
                all_items,
                description_map
            ),

            "antecedent_categories": " | ".join(
                sorted({
                    category_map.get(x, "Unclassified")
                    for x in antecedents
                })
            ),

            "consequent_categories": " | ".join(
                sorted({
                    category_map.get(x, "Unclassified")
                    for x in consequents
                })
            ),

            "support": support_value,

            "support_count": int(
                round(
                    support_value
                    * transaction_count
                )
            ),

            "confidence": confidence,

            "antecedent_support": float(
                row["antecedent support"]
            ),

            "consequent_support": float(
                row["consequent support"]
            ),

            "lift": lift,

            "leverage": float(row["leverage"]),

            "conviction": float(row["conviction"]),

        })

    return pd.DataFrame(records)


# ============================================================
# 6. RUN ONE EXPERIMENT
# ============================================================

def run_experiment(
    population,
    df,
    support,
    description_map,
    category_map
):

    start = time.perf_counter()

    sparse_df, density = build_sparse_matrix(df)

    n = len(df)

    frequent_itemsets = fpgrowth(
        sparse_df,
        min_support=support,
        use_colnames=True,
        max_len=MAX_ITEMSET_LENGTH
    )

    triplets = export_triplets(
        frequent_itemsets,
        population,
        support,
        n,
        description_map,
        category_map
    )

    rules = export_three_item_rules(
        frequent_itemsets,
        population,
        support,
        n,
        description_map,
        category_map
    )

    token = support_token(support)

    output = (
        EXPERIMENT_DIR
        / population
        / f"support_{token}"
    )

    output.mkdir(
        parents=True,
        exist_ok=True
    )

    triplets.to_csv(
        output / "frequent_three_itemsets.csv",
        index=False,
        encoding="utf-8-sig"
    )

    rules.to_csv(
        output / "three_item_association_rules.csv",
        index=False,
        encoding="utf-8-sig"
    )

    elapsed = time.perf_counter() - start

    summary = {

        "population": population,

        "transactions": n,

        "minimum_support": support,

        "minimum_support_count": math.ceil(
            support * n
        ),

        "frequent_itemsets_all_sizes": len(
            frequent_itemsets
        ),

        "frequent_three_itemsets": len(triplets),

        "directed_three_item_rules": len(rules),

        "rules_1_to_2": (
            int(rules["rule_type"].eq("1_to_2").sum())
            if not rules.empty else 0
        ),

        "rules_2_to_1": (
            int(rules["rule_type"].eq("2_to_1").sum())
            if not rules.empty else 0
        ),

        "candidate_rules_confidence_ge_50_lift_gt_1": (
            int(
                (
                    (rules["confidence"] >= 0.50)
                    & (rules["lift"] > 1)
                ).sum()
            )
            if not rules.empty else 0
        ),

        "matrix_density": density,

        "runtime_seconds": elapsed,

    }

    print(
        f"[PASS] {population} | "
        f"Support={support:.1%} | "
        f"Triplets={len(triplets):,} | "
        f"Rules={len(rules):,}"
    )

    return summary, rules


# ============================================================
# 7. THREE-ITEM RULE STABILITY
# ============================================================

def build_stability(all_rules):

    summaries = []

    details = []

    for support in [
        MAIN_SUPPORT,
        CONSERVATIVE_SUPPORT
    ]:

        primary = all_rules[
            ("primary_all", support)
        ]

        primary = primary.copy()

        presence = []

        for population in POPULATIONS:

            candidate = all_rules[
                (population, support)
            ]

            keys = set(candidate["rule_key"])

            column = (
                "present_"
                + population
            )

            primary[column] = (
                primary["rule_key"].isin(keys)
            )

            presence.append(column)

        primary["stable_all_four_populations"] = (
            primary[presence].all(axis=1)
        )

        primary["strong_candidate"] = (
            (primary["confidence"] >= CONFIDENCE_STRONG)
            & (primary["lift"] > LIFT_STRONG)
            & (
                primary["support_count"]
                >= math.ceil(MAIN_SUPPORT * len(
                    all_rules[("primary_all", support)]
                ) * 0 + 190)
                if support == MAIN_SUPPORT
                else True
            )
            & primary["stable_all_four_populations"]
        )

        # The strong candidate rule uses the fixed main
        # population support count of 190 at 1%.
        # At 1.5%, conservative screening is used instead.

        if support == MAIN_SUPPORT:

            selected = primary[
                primary["strong_candidate"]
            ].copy()

        else:

            selected = primary[
                (primary["confidence"] >= CONFIDENCE_CONSERVATIVE)
                & (primary["lift"] > 1)
                & primary["stable_all_four_populations"]
            ].copy()

        selected["review_support"] = support

        details.append(primary)

        summaries.append({

            "support": support,

            "primary_three_item_rules": len(primary),

            "stable_rules_all_four_populations": int(
                primary["stable_all_four_populations"].sum()
            ),

            "selected_candidate_rules": len(selected),

        })

        token = support_token(support)

        selected.to_csv(
            OUTPUT_DIR / f"three_item_candidates_{token}.csv",
            index=False,
            encoding="utf-8-sig"
        )

    detail_df = pd.concat(
        details,
        ignore_index=True
    )

    return pd.DataFrame(summaries), detail_df


# ============================================================
# 8. MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    EXPERIMENT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)

    print("GIFT GALORE - THREE-ITEM ASSOCIATION ANALYSIS")

    print("=" * 65)

    print(
        f"mlxtend version: {mlxtend.__version__}"
    )

    print(
        f"Maximum itemset length: {MAX_ITEMSET_LENGTH}"
    )

    populations, descriptions, categories = load_inputs()

    print("\n[PASS] All four transaction populations validated.")

    summaries = []

    all_rules = {}

    all_rule_frames = []

    for population, df in populations.items():

        sparse_supports = SUPPORT_LEVELS[population]

        print("\n" + "-" * 55)

        print(
            f"POPULATION: {population}"
        )

        for support in sparse_supports:

            print(
                f"\nRunning three-item FP-Growth "
                f"at support={support:.1%}"
            )

            summary, rules = run_experiment(
                population,
                df,
                support,
                descriptions,
                categories
            )

            summaries.append(summary)

            all_rules[
                (population, support)
            ] = rules

            if not rules.empty:

                all_rule_frames.append(
                    rules.copy()
                )

    # --------------------------------------------------------
    # MASTER OUTPUTS
    # --------------------------------------------------------

    summary_df = pd.DataFrame(summaries)

    summary_df.to_csv(
        OUTPUT_DIR / "three_item_experiment_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    if all_rule_frames:

        combined_rules = pd.concat(
            all_rule_frames,
            ignore_index=True
        )

    else:

        combined_rules = pd.DataFrame()

    combined_rules.to_csv(
        OUTPUT_DIR / "all_three_item_rules_all_experiments.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # SENSITIVITY STABILITY
    # --------------------------------------------------------

    stability_summary, stability_details = (
        build_stability(all_rules)
    )

    stability_summary.to_csv(
        OUTPUT_DIR / "three_item_stability_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    stability_details.to_csv(
        OUTPUT_DIR / "three_item_stability_details.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # MAIN REPORT
    # --------------------------------------------------------

    lines = [

        "GIFT GALORE - THREE-ITEM ASSOCIATION RESULTS",

        "=" * 60,

        "",

        "Algorithm: FP-Growth",

        "Maximum Itemset Length: 3",

        "Primary Population: All transactions",

        "Main Support: 1.0%",

        "Conservative Support: 1.5%",

        "Exploratory Support: 0.5% on primary population",

        "",

        "Rule types:",

        "1 -> 2: One product predicts the co-occurrence of two products.",

        "2 -> 1: Two products predict the co-occurrence of a third.",

        "",

        "All rules are associations, not causal effects.",

        "",

        "EXPERIMENT SUMMARY:",

    ]

    for _, row in summary_df.iterrows():

        lines.extend([

            "",

            (
                f"{row['population']} | "
                f"Support={row['minimum_support']:.1%}"
            ),

            (
                "Frequent three-itemsets: "
                f"{int(row['frequent_three_itemsets']):,}"
            ),

            (
                "Directed three-item rules: "
                f"{int(row['directed_three_item_rules']):,}"
            ),

            (
                "Confidence >= 50%, Lift > 1: "
                f"{int(row['candidate_rules_confidence_ge_50_lift_gt_1']):,}"
            ),

        ])

    (OUTPUT_DIR / "three_item_results_report.txt").write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # FINAL STATUS
    # --------------------------------------------------------

    print("\n" + "=" * 65)

    print("THREE-ITEM ASSOCIATION ANALYSIS COMPLETED")

    print("=" * 65)

    print(
        f"\nTotal experiments: {len(summary_df)}"
    )

    print(
        f"Three-item rules generated: {len(combined_rules):,}"
    )

    print(
        f"Output directory: {OUTPUT_DIR}"
    )


if __name__ == "__main__":

    main()
