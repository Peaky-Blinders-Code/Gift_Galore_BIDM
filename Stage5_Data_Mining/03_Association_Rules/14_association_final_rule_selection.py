
from __future__ import annotations

import json
import math
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# GIFT GALORE | STAGE 5
# FINAL ASSOCIATION RULE SELECTION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

FP_ROOT = BASE_DIR / "fp_growth_outputs" / "experiments"

TRIPLE_ROOT = BASE_DIR / "three_item_outputs" / "experiments"

OUTPUT_DIR = BASE_DIR / "final_rule_selection_outputs"

POPULATIONS = [
    "primary_all",
    "excluding_bulk",
    "excluding_largest_basket",
    "excluding_bulk_and_largest",
]

SUPPORTS = {
    "0_010": 0.010,
    "0_015": 0.015,
}

LEVELS = {
    "strict": (0.50, 1.0),
    "strong": (0.70, 5.0),
}

MAIN_TOKEN = "0_010"


# ============================================================
# 1. LOAD AND VALIDATE RULE FILES
# ============================================================

def read_rules(kind, population, token):

    if kind == "pairwise":
        root = FP_ROOT
        filename = "all_association_rules.csv"

    elif kind == "three_item":
        root = TRIPLE_ROOT
        filename = "three_item_association_rules.csv"

    else:
        raise ValueError(f"Unknown technique: {kind}")

    path = root / population / f"support_{token}" / filename

    if not path.exists():
        raise FileNotFoundError(path)

    df = pd.read_csv(path)

    required = {
        "rule_key",
        "support_count",
        "support",
        "confidence",
        "lift",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns in {path}: {sorted(missing)}"
        )

    if df["rule_key"].duplicated().any():
        raise ValueError(f"Duplicate rules: {path}")

    if not df["confidence"].between(0, 1).all():
        raise ValueError("Invalid confidence values.")

    if (
        not (df["support"] > 0).all()
        or not (df["lift"] > 0).all()
    ):
        raise ValueError("Invalid support or lift.")

    return df


def minimum_support_count(support, population):

    totals = {
        "primary_all": 18957,
        "excluding_bulk": 18956,
        "excluding_largest_basket": 18956,
        "excluding_bulk_and_largest": 18955,
    }

    return math.ceil(support * totals[population])


# ============================================================
# 2. STRICT STABILITY AUDIT
# ============================================================

def qualify(df, population, support, level):

    min_confidence, min_lift = LEVELS[level]

    min_count = minimum_support_count(
        support,
        population
    )

    return (
        (df["support_count"] >= min_count)
        & (df["confidence"] >= min_confidence)
        & (df["lift"] > min_lift)
    )


def stability_audit(kind, token, support, level):

    frames = {
        p: read_rules(kind, p, token)
        for p in POPULATIONS
    }

    qualified_sets = {
        p: set(
            df.loc[
                qualify(df, p, support, level),
                "rule_key"
            ]
        )
        for p, df in frames.items()
    }

    # Start with primary rules that meet the threshold.
    out = frames["primary_all"].loc[
        qualify(
            frames["primary_all"],
            "primary_all",
            support,
            level
        )
    ].copy()

    for population in POPULATIONS[1:]:

        alt = frames[population][
            [
                "rule_key",
                "support_count",
                "support",
                "confidence",
                "lift",
            ]
        ].rename(
            columns={
                c: f"{population}_{c}"
                for c in [
                    "support_count",
                    "support",
                    "confidence",
                    "lift",
                ]
            }
        )

        out = out.merge(
            alt,
            on="rule_key",
            how="left",
            validate="one_to_one"
        )

        out[f"{population}_present"] = (
            out[f"{population}_support"].notna()
        )

        out[f"{population}_passes_same_threshold"] = (
            out["rule_key"].isin(
                qualified_sets[population]
            )
        )

    out["present_all_four_populations"] = out[
        [f"{p}_present" for p in POPULATIONS[1:]]
    ].all(axis=1)

    out["passes_same_threshold_all_four"] = out[
        [
            f"{p}_passes_same_threshold"
            for p in POPULATIONS[1:]
        ]
    ].all(axis=1)

    stable = out[
        out["passes_same_threshold_all_four"]
    ].copy()

    summary = {

        "technique": kind,

        "support": support,

        "threshold": level,

        "confidence_minimum": LEVELS[level][0],

        "lift_strictly_greater_than": LEVELS[level][1],

        "primary_qualified": len(
            qualified_sets["primary_all"]
        ),

        "excluding_bulk_qualified": len(
            qualified_sets["excluding_bulk"]
        ),

        "excluding_largest_qualified": len(
            qualified_sets["excluding_largest_basket"]
        ),

        "excluding_both_qualified": len(
            qualified_sets["excluding_bulk_and_largest"]
        ),

        "present_in_all_four": int(
            out["present_all_four_populations"].sum()
        ),

        "qualifies_in_all_four": len(stable),
    }

    return stable, summary


# ============================================================
# 3. LOAD PAIRWISE ITEMSET COUNTS
# ============================================================

def load_pair_itemset_counts():

    path = (
        FP_ROOT
        / "primary_all"
        / f"support_{MAIN_TOKEN}"
        / "frequent_itemsets.csv"
    )

    df = pd.read_csv(path)

    counts = {}

    for row in df.itertuples(index=False):

        key = frozenset(
            str(x) for x in json.loads(row.items_json)
        )

        if len(key) not in (1, 2):
            raise ValueError(
                "Unexpected itemset size."
            )

        counts[key] = int(row.transaction_count)

    totals = df["total_transactions"].dropna().unique()

    if len(totals) != 1:
        raise ValueError(
            "Inconsistent transaction totals."
        )

    return counts, int(totals[0])


# ============================================================
# 4. LOAD THREE-ITEM DATA
# ============================================================

def load_primary_triples():

    folder = (
        TRIPLE_ROOT
        / "primary_all"
        / f"support_{MAIN_TOKEN}"
    )

    itemsets = pd.read_csv(
        folder / "frequent_three_itemsets.csv"
    )

    rules = pd.read_csv(
        folder / "three_item_association_rules.csv"
    )

    return itemsets, rules


def make_rule_key(antecedent, consequent):

    return json.dumps(
        [
            sorted(antecedent),
            sorted(consequent)
        ],
        separators=(",", ":")
    )


# ============================================================
# 5. INCREMENTAL VALUE ANALYSIS
# ============================================================

def incremental_analysis(
    pair_counts,
    total_transactions,
    triples,
    primary_three_rules,
    stable_strong_keys,
):

    actual_rules = (
        primary_three_rules
        .set_index("rule_key")
        .to_dict("index")
    )

    rows_2to1 = []
    rows_1to2 = []

    for t in triples.itertuples(index=False):

        items = sorted(
            str(x) for x in json.loads(t.items_json)
        )

        if len(items) != 3:
            raise ValueError(
                f"Expected three products: {items}"
            )

        n_abc = int(t.support_count)

        triple_support = (
            n_abc / total_transactions
        )

        triple_description = str(t.descriptions)

        # Validate downward closure.
        # Every single item and every pair must exist.

        for size in (1, 2):

            for subset in combinations(items, size):

                if frozenset(subset) not in pair_counts:
                    raise ValueError(
                        f"Missing itemset subset: {subset}"
                    )

        # ----------------------------------------------------
        # A. TWO PRODUCTS -> ONE PRODUCT
        # ----------------------------------------------------

        for target in items:

            antecedent = sorted(
                x for x in items if x != target
            )

            a, b = antecedent

            key = make_rule_key(
                antecedent,
                [target]
            )

            n_ab = pair_counts[
                frozenset(antecedent)
            ]

            n_a = pair_counts[frozenset([a])]

            n_b = pair_counts[frozenset([b])]

            n_c = pair_counts[frozenset([target])]

            n_ac = pair_counts[
                frozenset([a, target])
            ]

            n_bc = pair_counts[
                frozenset([b, target])
            ]

            combined_confidence = (
                n_abc / n_ab
            )

            confidence_a = n_ac / n_a

            confidence_b = n_bc / n_b

            best_single_confidence = max(
                confidence_a,
                confidence_b
            )

            incremental = (
                combined_confidence
                - best_single_confidence
            )

            lift = (
                combined_confidence
                / (n_c / total_transactions)
            )

            # Independently verify against FP-Growth.
            actual = actual_rules.get(key)

            if actual is None:
                raise ValueError(
                    f"Missing generated rule: {key}"
                )

            if not np.isclose(
                combined_confidence,
                float(actual["confidence"]),
                atol=1e-10
            ):
                raise ValueError(
                    f"Confidence mismatch: {key}"
                )

            if not np.isclose(
                triple_support,
                float(actual["support"]),
                atol=1e-10
            ):
                raise ValueError(
                    f"Support mismatch: {key}"
                )

            if not np.isclose(
                lift,
                float(actual["lift"]),
                atol=1e-10
            ):
                raise ValueError(
                    f"Lift mismatch: {key}"
                )

            rows_2to1.append({

                "rule_key": key,

                "triplet_stockcodes": " + ".join(items),

                "triplet_descriptions": triple_description,

                "antecedent_stockcodes": " + ".join(antecedent),

                "consequent_stockcode": target,

                "triple_support_count": n_abc,

                "triple_support": triple_support,

                "confidence_two_item_antecedent":
                    combined_confidence,

                "confidence_single_A_to_C":
                    confidence_a,

                "confidence_single_B_to_C":
                    confidence_b,

                "best_single_antecedent_confidence":
                    best_single_confidence,

                "incremental_confidence": incremental,

                "incremental_confidence_pp":
                    incremental * 100,

                "relative_confidence_gain_pct": (
                    (combined_confidence / best_single_confidence - 1)
                    * 100
                    if best_single_confidence else np.nan
                ),

                "lift_two_item_antecedent": lift,

                "stable_strong_all_four": (
                    key in stable_strong_keys
                ),

            })

        # ----------------------------------------------------
        # B. ONE PRODUCT -> TWO PRODUCTS
        # ----------------------------------------------------

        for anchor in items:

            consequents = sorted(
                x for x in items if x != anchor
            )

            b, c = consequents

            key = make_rule_key(
                [anchor],
                consequents
            )

            n_a = pair_counts[
                frozenset([anchor])
            ]

            n_ab = pair_counts[
                frozenset([anchor, b])
            ]

            n_ac = pair_counts[
                frozenset([anchor, c])
            ]

            n_bc = pair_counts[
                frozenset(consequents)
            ]

            joint_confidence = n_abc / n_a

            confidence_b_given_a = n_ab / n_a

            confidence_c_given_a = n_ac / n_a

            expected_joint = (
                confidence_b_given_a
                * confidence_c_given_a
            )

            enrichment = (
                joint_confidence / expected_joint
                if expected_joint
                else np.nan
            )

            lift = (
                joint_confidence
                / (n_bc / total_transactions)
            )

            actual = actual_rules.get(key)

            if actual is None:
                raise ValueError(
                    f"Missing generated rule: {key}"
                )

            if not np.isclose(
                joint_confidence,
                float(actual["confidence"]),
                atol=1e-10
            ):
                raise ValueError(
                    f"Confidence mismatch: {key}"
                )

            if not np.isclose(
                triple_support,
                float(actual["support"]),
                atol=1e-10
            ):
                raise ValueError(
                    f"Support mismatch: {key}"
                )

            if not np.isclose(
                lift,
                float(actual["lift"]),
                atol=1e-10
            ):
                raise ValueError(
                    f"Lift mismatch: {key}"
                )

            rows_1to2.append({

                "rule_key": key,

                "triplet_stockcodes": " + ".join(items),

                "triplet_descriptions": triple_description,

                "antecedent_stockcode": anchor,

                "consequent_stockcodes": " + ".join(consequents),

                "triple_support_count": n_abc,

                "triple_support": triple_support,

                "confidence_single_antecedent_to_joint_pair":
                    joint_confidence,

                "confidence_A_to_B":
                    confidence_b_given_a,

                "confidence_A_to_C":
                    confidence_c_given_a,

                "expected_joint_confidence_if_conditionally_independent":
                    expected_joint,

                "conditional_pair_enrichment":
                    enrichment,

                "lift_to_joint_pair": lift,

                "stable_strong_all_four": (
                    key in stable_strong_keys
                ),

            })

    return (
        pd.DataFrame(rows_2to1),
        pd.DataFrame(rows_1to2)
    )


# ============================================================
# 6. THREE-ITEMSET STABILITY
# ============================================================

def triplet_itemset_stability(token, support):

    frames = {}
    keysets = {}

    for population in POPULATIONS:

        path = (
            TRIPLE_ROOT
            / population
            / f"support_{token}"
            / "frequent_three_itemsets.csv"
        )

        df = pd.read_csv(path)

        df["itemset_key"] = df["items_json"].apply(
            lambda value: json.dumps(
                sorted(json.loads(value)),
                separators=(",", ":")
            )
        )

        frames[population] = df

        keysets[population] = set(
            df["itemset_key"]
        )

    common = set.intersection(
        *keysets.values()
    )

    primary = frames["primary_all"].copy()

    stable = primary[
        primary["itemset_key"].isin(common)
    ].copy()

    summary = {

        "support": support,

        "primary_triplets": len(
            keysets["primary_all"]
        ),

        "excluding_bulk_triplets": len(
            keysets["excluding_bulk"]
        ),

        "excluding_largest_triplets": len(
            keysets["excluding_largest_basket"]
        ),

        "excluding_both_triplets": len(
            keysets["excluding_bulk_and_largest"]
        ),

        "triplets_present_in_all_four": len(common),

    }

    return stable, summary


# ============================================================
# 7. MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 68)

    print("GIFT GALORE - FINAL ASSOCIATION RULE SELECTION")

    print("=" * 68)

    stability_rows = []

    stable_sets = {}

    # --------------------------------------------------------
    # Re-evaluate all rule thresholds independently
    # within each of the four populations.
    # --------------------------------------------------------

    for kind in ["pairwise", "three_item"]:

        for token, support in SUPPORTS.items():

            for level in ["strict", "strong"]:

                stable, summary = stability_audit(
                    kind,
                    token,
                    support,
                    level
                )

                stable_sets[
                    (kind, token, level)
                ] = stable

                filename = (
                    f"{kind}_{level}_stable_{token}.csv"
                )

                stable.to_csv(
                    OUTPUT_DIR / filename,
                    index=False,
                    encoding="utf-8-sig"
                )

                stability_rows.append(summary)

                print(
                    f"[PASS] {kind} {token} {level}: "
                    f"{len(stable):,} rules qualify "
                    "in all four populations."
                )

    pd.DataFrame(
        stability_rows
    ).to_csv(
        OUTPUT_DIR / "rule_stability_audit_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Select the main 1% stable rule sets.
    # --------------------------------------------------------

    pair_strict = stable_sets[
        ("pairwise", MAIN_TOKEN, "strict")
    ]

    pair_strong = stable_sets[
        ("pairwise", MAIN_TOKEN, "strong")
    ]

    triple_strict = stable_sets[
        ("three_item", MAIN_TOKEN, "strict")
    ]

    triple_strong = stable_sets[
        ("three_item", MAIN_TOKEN, "strong")
    ]

    # --------------------------------------------------------
    # Recompute incremental information measures.
    # --------------------------------------------------------

    pair_counts, total_transactions = (
        load_pair_itemset_counts()
    )

    triples, primary_three_rules = (
        load_primary_triples()
    )

    stable_triple_keys = set(
        triple_strong["rule_key"]
    )

    two_to_one, one_to_two = incremental_analysis(
        pair_counts,
        total_transactions,
        triples,
        primary_three_rules,
        stable_triple_keys
    )

    two_to_one.to_csv(
        OUTPUT_DIR / "three_item_incremental_comparison_2_to_1.csv",
        index=False,
        encoding="utf-8-sig"
    )

    one_to_two.to_csv(
        OUTPUT_DIR / "three_item_conditional_pair_enrichment_1_to_2.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Final stable 2 -> 1 shortlist.
    # --------------------------------------------------------

    stable_2to1 = two_to_one[
        two_to_one["stable_strong_all_four"]
    ].copy()

    stable_2to1 = stable_2to1.sort_values(
        [
            "incremental_confidence_pp",
            "triple_support_count",
            "confidence_two_item_antecedent",
        ],
        ascending=[False, False, False]
    )

    stable_2to1.to_csv(
        OUTPUT_DIR / "final_three_item_incremental_shortlist.csv",
        index=False,
        encoding="utf-8-sig"
    )

    stable_2to1[
        stable_2to1["incremental_confidence_pp"] >= 10
    ].to_csv(
        OUTPUT_DIR / "final_three_item_incremental_10pp.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Final stable 1 -> 2 shortlist.
    # --------------------------------------------------------

    stable_1to2 = one_to_two[
        one_to_two["stable_strong_all_four"]
    ].copy()

    stable_1to2 = stable_1to2.sort_values(
        [
            "conditional_pair_enrichment",
            "triple_support_count",
        ],
        ascending=[False, False]
    )

    stable_1to2.to_csv(
        OUTPUT_DIR / "final_three_item_joint_consequent_shortlist.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Stability of undirected three-itemsets.
    # --------------------------------------------------------

    itemset_summaries = []

    for token, support in SUPPORTS.items():

        stable_items, summary = (
            triplet_itemset_stability(
                token,
                support
            )
        )

        stable_items.to_csv(
            OUTPUT_DIR / f"stable_frequent_triplets_{token}.csv",
            index=False,
            encoding="utf-8-sig"
        )

        itemset_summaries.append(summary)

    pd.DataFrame(
        itemset_summaries
    ).to_csv(
        OUTPUT_DIR / "frequent_triplet_stability_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Incremental value summary.
    # --------------------------------------------------------

    stable_2to1 = two_to_one[
        two_to_one["stable_strong_all_four"]
    ]

    stable_1to2 = one_to_two[
        one_to_two["stable_strong_all_four"]
    ]

    incremental_summary = pd.DataFrame([

        {
            "analysis": "all_primary_1pct_2_to_1",

            "rules": len(two_to_one),

            "positive_confidence_improvement": int(
                (two_to_one.incremental_confidence > 0).sum()
            ),

            "improvement_at_least_10pp": int(
                (two_to_one.incremental_confidence_pp >= 10).sum()
            ),

            "improvement_at_least_20pp": int(
                (two_to_one.incremental_confidence_pp >= 20).sum()
            ),

            "median_improvement_pp":
                two_to_one.incremental_confidence_pp.median(),

            "mean_improvement_pp":
                two_to_one.incremental_confidence_pp.mean(),
        },

        {
            "analysis": "stable_strong_all_four_1pct_2_to_1",

            "rules": len(stable_2to1),

            "positive_confidence_improvement": int(
                (stable_2to1.incremental_confidence > 0).sum()
            ),

            "improvement_at_least_10pp": int(
                (stable_2to1.incremental_confidence_pp >= 10).sum()
            ),

            "improvement_at_least_20pp": int(
                (stable_2to1.incremental_confidence_pp >= 20).sum()
            ),

            "median_improvement_pp":
                stable_2to1.incremental_confidence_pp.median(),

            "mean_improvement_pp":
                stable_2to1.incremental_confidence_pp.mean(),
        },

        {
            "analysis": "all_primary_1pct_1_to_2",

            "rules": len(one_to_two),

            "positive_conditional_enrichment_over_1": int(
                (one_to_two.conditional_pair_enrichment > 1).sum()
            ),

            "conditional_enrichment_at_least_1_5": int(
                (one_to_two.conditional_pair_enrichment >= 1.5).sum()
            ),

            "median_conditional_pair_enrichment":
                one_to_two.conditional_pair_enrichment.median(),

            "mean_conditional_pair_enrichment":
                one_to_two.conditional_pair_enrichment.mean(),
        },

        {
            "analysis": "stable_strong_all_four_1pct_1_to_2",

            "rules": len(stable_1to2),

            "positive_conditional_enrichment_over_1": int(
                (stable_1to2.conditional_pair_enrichment > 1).sum()
            ),

            "conditional_enrichment_at_least_1_5": int(
                (stable_1to2.conditional_pair_enrichment >= 1.5).sum()
            ),

            "median_conditional_pair_enrichment":
                stable_1to2.conditional_pair_enrichment.median(),

            "mean_conditional_pair_enrichment":
                stable_1to2.conditional_pair_enrichment.mean(),
        },

    ])

    incremental_summary.to_csv(
        OUTPUT_DIR / "three_item_incremental_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Pairwise versus three-item comparison.
    # --------------------------------------------------------

    comparison = pd.DataFrame([

        {
            "technique": "Pairwise",

            "support": 0.01,

            "strict_primary": 244,

            "strict_stable_all_four": len(pair_strict),

            "strong_primary": 56,

            "strong_stable_all_four": len(pair_strong),
        },

        {
            "technique": "Three-item",

            "support": 0.01,

            "strict_primary": 555,

            "strict_stable_all_four": len(triple_strict),

            "strong_primary": 165,

            "strong_stable_all_four": len(triple_strong),
        },

    ])

    comparison.to_csv(
        OUTPUT_DIR / "pairwise_vs_three_item_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Final validation against reviewed reference results.
    # --------------------------------------------------------

    expected = {

        "pairwise_strict_1pct": 242,

        "pairwise_strong_1pct": 56,

        "pairwise_strict_1_5pct": 100,

        "pairwise_strong_1_5pct": 17,

        "three_item_strict_1pct": 532,

        "three_item_strong_1pct": 156,

        "three_item_strict_1_5pct": 107,

        "three_item_strong_1_5pct": 28,

        "stable_strong_2_to_1": 148,

        "stable_strong_1_to_2": 8,

        "stable_strong_2_to_1_ge_10pp": 100,

    }

    observed = {

        "pairwise_strict_1pct": len(pair_strict),

        "pairwise_strong_1pct": len(pair_strong),

        "pairwise_strict_1_5pct": len(
            stable_sets[("pairwise", "0_015", "strict")]
        ),

        "pairwise_strong_1_5pct": len(
            stable_sets[("pairwise", "0_015", "strong")]
        ),

        "three_item_strict_1pct": len(triple_strict),

        "three_item_strong_1pct": len(triple_strong),

        "three_item_strict_1_5pct": len(
            stable_sets[("three_item", "0_015", "strict")]
        ),

        "three_item_strong_1_5pct": len(
            stable_sets[("three_item", "0_015", "strong")]
        ),

        "stable_strong_2_to_1": len(stable_2to1),

        "stable_strong_1_to_2": len(stable_1to2),

        "stable_strong_2_to_1_ge_10pp": int(
            (stable_2to1.incremental_confidence_pp >= 10).sum()
        ),

    }

    if observed != expected:
        raise ValueError(
            f"Reference validation failed: "
            f"{observed} != {expected}"
        )

    # --------------------------------------------------------
    # Final readable report.
    # --------------------------------------------------------

    report = [

        "GIFT GALORE - FINAL ASSOCIATION RULE SELECTION",

        "=" * 65,

        "",

        "Stability means the rule appears AND meets the same",

        "support-count, confidence, and lift thresholds in all four populations.",

        "",

        "Strict: Confidence >= 0.50 and Lift > 1.",

        "Strong: Confidence >= 0.70 and Lift > 5.",

        "",

        f"Pairwise strict stable at 1%: {len(pair_strict)}",

        f"Pairwise strong stable at 1%: {len(pair_strong)}",

        f"Three-item strict stable at 1%: {len(triple_strict)}",

        f"Three-item strong stable at 1%: {len(triple_strong)}",

        "",

        f"All 2->1 rules at 1%: {len(two_to_one)}",

        (
            "Positive confidence improvement: "
            f"{(two_to_one.incremental_confidence > 0).sum()}"
        ),

        (
            "Improvement of at least 10 percentage points: "
            f"{(two_to_one.incremental_confidence_pp >= 10).sum()}"
        ),

        f"Stable strong 2->1 rules: {len(stable_2to1)}",

        (
            "Stable strong 2->1 rules with at least 10 percentage "
            "points improvement: "
            f"{(stable_2to1.incremental_confidence_pp >= 10).sum()}"
        ),

        f"Stable strong 1->2 rules: {len(stable_1to2)}",

        "",

        "Incremental measures are descriptive comparisons,",

        "not causal effects.",

        "",

        "Previous presence-only stability counts are superseded",

        "by this threshold-based audit.",

    ]

    (
        OUTPUT_DIR / "final_association_selection_report.txt"
    ).write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # FINAL STATUS
    # --------------------------------------------------------

    print("\n[PASS] Threshold qualification rechecked in all four populations.")

    print("[PASS] Three-item Support, Confidence and Lift independently recalculated.")

    print("[PASS] Recalculated metrics match FP-Growth outputs.")

    print("[PASS] Incremental value of Three-Item Rules evaluated.")

    print("\nFINAL ASSOCIATION RULE SELECTION COMPLETED.")

    print(f"Pairwise strict stable: {len(pair_strict)}")

    print(f"Pairwise strong stable: {len(pair_strong)}")

    print(f"Three-item strict stable: {len(triple_strict)}")

    print(f"Three-item strong stable: {len(triple_strong)}")

    print(f"Stable strong 2 -> 1 rules: {len(stable_2to1)}")

    print(f"Stable strong 1 -> 2 rules: {len(stable_1to2)}")

    print(f"\nOutput directory: {OUTPUT_DIR}")


if __name__ == "__main__":

    main()
