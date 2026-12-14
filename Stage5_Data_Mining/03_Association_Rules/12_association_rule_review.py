
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


# ============================================================
# GIFT GALORE - STAGE 5
# ASSOCIATION RULE REVIEW AND STABILITY ANALYSIS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

FP_DIR = BASE_DIR / "fp_growth_outputs"

OUTPUT_DIR = BASE_DIR / "rule_review_outputs"

FIGURE_DIR = OUTPUT_DIR / "figures"


POPULATIONS = [
    "primary_all",
    "excluding_bulk",
    "excluding_largest_basket",
    "excluding_bulk_and_largest",
]

MAIN_SUPPORT = "0_010"

STRICT_SUPPORT = "0_015"

METRICS = [
    "support_count",
    "support",
    "confidence",
    "lift",
]


# ============================================================
# 1. LOAD AND VALIDATE RULE FILES
# ============================================================

def load_rules(population, support):

    path = (
        FP_DIR
        / "experiments"
        / population
        / f"support_{support}"
        / "all_association_rules.csv"
    )

    if not path.exists():
        raise FileNotFoundError(path)

    df = pd.read_csv(path)

    required = [
        "rule_key",
        "antecedent_stockcode",
        "consequent_stockcode",
        "readable_rule",
        "support_count",
        "support",
        "confidence",
        "lift",
        "antecedent_category",
        "consequent_category",
    ]

    missing = sorted(
        set(required) - set(df.columns)
    )

    if missing:
        raise ValueError(
            f"{population}/{support}: missing {missing}"
        )

    if df["rule_key"].duplicated().any():
        raise ValueError(
            f"{population}/{support}: duplicate rules."
        )

    if not df["confidence"].between(0, 1).all():
        raise ValueError(
            "Confidence must be between 0 and 1."
        )

    if (df["support"] <= 0).any():
        raise ValueError(
            "Support must be positive."
        )

    if not (df["lift"] > 0).all():
        raise ValueError(
            "Lift must be positive."
        )

    return df


# ============================================================
# 2. BUILD RULE STABILITY COMPARISON
# ============================================================

def build_stability_table():

    primary = load_rules(
        "primary_all",
        MAIN_SUPPORT
    )

    result = primary.copy()

    result = result.rename(columns={
        "support_count": "primary_support_count",
        "support": "primary_support",
        "confidence": "primary_confidence",
        "lift": "primary_lift",
    })

    for population in POPULATIONS[1:]:

        alternative = load_rules(
            population,
            MAIN_SUPPORT
        )

        alternative = alternative[
            ["rule_key"] + METRICS
        ].rename(columns={
            col: f"{population}_{col}"
            for col in METRICS
        })

        result = result.merge(
            alternative,
            on="rule_key",
            how="left",
            validate="one_to_one"
        )

        presence_column = (
            f"{population}_present"
        )

        result[presence_column] = (
            result[
                f"{population}_support"
            ].notna()
        )

    presence_columns = [
        f"{population}_present"
        for population in POPULATIONS[1:]
    ]

    result["stable_all_four_populations"] = (
        result[presence_columns].all(axis=1)
    )

    result["strict_candidate"] = (
        (result["primary_confidence"] >= 0.50)
        & (result["primary_lift"] > 1)
    )

    result["strong_candidate"] = (
        (result["primary_confidence"] >= 0.70)
        & (result["primary_lift"] > 5)
        & (result["primary_support_count"] >= 190)
        & result["stable_all_four_populations"]
    )

    # Calculate sensitivity ranges for retained rules.

    for metric in [
        "support",
        "confidence",
        "lift"
    ]:

        columns = [
            f"primary_{metric}"
        ] + [
            f"{population}_{metric}"
            for population in POPULATIONS[1:]
        ]

        result[f"{metric}_sensitivity_range"] = (
            result[columns].max(axis=1)
            - result[columns].min(axis=1)
        )

    return result


# ============================================================
# 3. CHECK CONSERVATIVE 1.5% RULES
# ============================================================

def build_conservative_candidates():

    primary = load_rules(
        "primary_all",
        STRICT_SUPPORT
    )

    stable_keys = set(primary["rule_key"])

    for population in POPULATIONS[1:]:

        alternative = load_rules(
            population,
            STRICT_SUPPORT
        )

        stable_keys.intersection_update(
            alternative["rule_key"]
        )

    primary["present_all_four_populations"] = (
        primary["rule_key"].isin(stable_keys)
    )

    result = primary[
        (primary["confidence"] >= 0.50)
        & (primary["lift"] > 1)
        & primary["present_all_four_populations"]
    ].copy()

    return result.sort_values(
        ["support_count", "confidence", "lift"],
        ascending=False
    ).reset_index(drop=True)


# ============================================================
# 4. CREATE UNIQUE PRODUCT PAIR SUMMARY
# ============================================================

def build_pair_summary(strong_rules):

    if strong_rules.empty:
        return pd.DataFrame()

    df = strong_rules.copy()

    required_columns = [
        "antecedent_stockcode",
        "consequent_stockcode",
        "primary_support_count",
        "primary_support",
        "primary_confidence",
        "primary_lift",
        "readable_rule",
    ]

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing columns in strong rules: {missing}"
        )

    df["pair_key"] = df.apply(
        lambda row: "|".join(
            sorted([
                str(row["antecedent_stockcode"]),
                str(row["consequent_stockcode"]),
            ])
        ),
        axis=1
    )

    records = []

    for pair_key, group in df.groupby("pair_key"):

        # Correct column name: primary_confidence
        group = group.sort_values(
            "primary_confidence",
            ascending=False
        )

        first = group.iloc[0]

        products = sorted([
            str(first["antecedent_stockcode"]),
            str(first["consequent_stockcode"])
        ])

        records.append({

            "pair_key": pair_key,

            "product_A": products[0],

            "product_B": products[1],

            "product_pair": (
                f"{products[0]} + {products[1]}"
            ),

            "number_of_directions_qualifying": len(group),

            "support_count": int(
                first["primary_support_count"]
            ),

            "support": float(
                first["primary_support"]
            ),

            "maximum_confidence": float(
                group["primary_confidence"].max()
            ),

            "minimum_confidence": float(
                group["primary_confidence"].min()
            ),

            "lift": float(
                first["primary_lift"]
            ),

            "best_direction": first["readable_rule"],

        })

    return pd.DataFrame(records).sort_values(
        ["support_count", "maximum_confidence"],
        ascending=False
    ).reset_index(drop=True)

# ============================================================
# 5. CATEGORY-LEVEL RULE SUMMARY
# ============================================================

def build_category_summary(strong_rules):

    if strong_rules.empty:
        return pd.DataFrame()

    result = (
        strong_rules.groupby(
            [
                "antecedent_category",
                "consequent_category"
            ],
            dropna=False
        )
        .agg(
            directed_rules=("rule_key", "count"),
            mean_support=("primary_support", "mean"),
            mean_confidence=("primary_confidence", "mean"),
            mean_lift=("primary_lift", "mean"),
            max_lift=("primary_lift", "max"),
        )
        .reset_index()
        .sort_values(
            "directed_rules",
            ascending=False
        )
    )

    return result


# ============================================================
# 6. SAVE TOP CANDIDATE CHARTS
# ============================================================

def create_charts(strong_rules):

    if strong_rules.empty:
        return

    # Chart 1: Most frequent strong rules

    top_support = strong_rules.nlargest(
        15,
        "primary_support_count"
    ).sort_values("primary_support_count")

    fig, ax = plt.subplots(figsize=(11, 7))

    ax.barh(
        top_support["readable_rule"],
        top_support["primary_support_count"]
    )

    ax.set_title(
        "Strong Association Rules - Support Count"
    )

    ax.set_xlabel("Number of Transactions")

    ax.grid(
        axis="x",
        alpha=0.2
    )

    fig.tight_layout()

    fig.savefig(
        FIGURE_DIR / "strong_rules_by_support.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    # Chart 2: Highest lift among strong rules

    top_lift = strong_rules.nlargest(
        15,
        "primary_lift"
    ).sort_values("primary_lift")

    fig, ax = plt.subplots(figsize=(11, 7))

    ax.barh(
        top_lift["readable_rule"],
        top_lift["primary_lift"]
    )

    ax.set_title(
        "Strong Association Rules - Lift"
    )

    ax.set_xlabel("Lift")

    ax.grid(
        axis="x",
        alpha=0.2
    )

    fig.tight_layout()

    fig.savefig(
        FIGURE_DIR / "strong_rules_by_lift.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)


# ============================================================
# 7. MAIN
# ============================================================

def main():

    for population in POPULATIONS:

        for support in [
            MAIN_SUPPORT,
            STRICT_SUPPORT
        ]:

            path = (
                FP_DIR
                / "experiments"
                / population
                / f"support_{support}"
                / "all_association_rules.csv"
            )

            if not path.exists():
                raise FileNotFoundError(path)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    FIGURE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("GIFT GALORE - ASSOCIATION RULE REVIEW")
    print("=" * 65)

    stability = build_stability_table()

    # --------------------------------------------------------
    # Full primary rules with sensitivity metrics
    # --------------------------------------------------------

    stability.to_csv(
        OUTPUT_DIR / "all_primary_rules_with_sensitivity.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Strict screening at 1%
    # --------------------------------------------------------

    strict = stability[
        stability["strict_candidate"]
    ].copy()

    strict = strict.sort_values(
        [
            "stable_all_four_populations",
            "primary_support_count",
            "primary_confidence",
            "primary_lift",
        ],
        ascending=[False, False, False, False]
    )

    strict.to_csv(
        OUTPUT_DIR / "strict_candidate_rules_1pct.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Strong, stable screening
    # --------------------------------------------------------

    strong = stability[
        stability["strong_candidate"]
    ].copy()

    strong = strong.sort_values(
        [
            "primary_support_count",
            "primary_confidence",
            "primary_lift",
        ],
        ascending=False
    )

    strong.to_csv(
        OUTPUT_DIR / "robust_candidate_rules_1pct.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Conservative 1.5% confirmation
    # --------------------------------------------------------

    conservative = build_conservative_candidates()

    conservative.to_csv(
        OUTPUT_DIR / "conservative_candidate_rules_1_5pct.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Unique product pairs and category summaries
    # --------------------------------------------------------

    pair_summary = build_pair_summary(
        strong
    )

    pair_summary.to_csv(
        OUTPUT_DIR / "unique_strong_product_pairs.csv",
        index=False,
        encoding="utf-8-sig"
    )

    category_summary = build_category_summary(
        strong
    )

    category_summary.to_csv(
        OUTPUT_DIR / "strong_rule_category_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Exploratory 0.5% rules
    # --------------------------------------------------------

    exploratory = load_rules(
        "primary_all",
        "0_005"
    )

    exploratory = exploratory.sort_values(
        ["lift", "confidence", "support"],
        ascending=False
    ).head(100)

    exploratory.to_csv(
        OUTPUT_DIR / "top_100_exploratory_rules_0_5pct.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # Figures
    # --------------------------------------------------------

    create_charts(strong)

    # --------------------------------------------------------
    # Summary and expected-count validation
    # --------------------------------------------------------

    expected = {
        "primary_rules_1pct": 1780,
        "strict_rules_1pct": 244,
        "strict_stable_all_four": 243,
        "strong_stable_rules_1pct": 56,
        "primary_rules_1_5pct": 478,
        "strict_stable_all_four_1_5pct": 101,
    }

    observed = {
        "primary_rules_1pct": len(stability),

        "strict_rules_1pct": len(strict),

        "strict_stable_all_four": int(
            strict["stable_all_four_populations"].sum()
        ),

        "strong_stable_rules_1pct": len(strong),

        "primary_rules_1_5pct": len(
            load_rules("primary_all", STRICT_SUPPORT)
        ),

        "strict_stable_all_four_1_5pct": len(conservative),
    }

    if observed != expected:

        raise ValueError(
            "Review counts differ from the audited reference. "
            f"Observed={observed}; expected={expected}"
        )

    summary = [

        "GIFT GALORE - ASSOCIATION RULE REVIEW",

        "=" * 60,

        "",

        "PRIMARY REPORTING SUPPORT: 1.0%",

        "CONSERVATIVE CHECK: 1.5%",

        "EXPLORATORY SUPPORT: 0.5%",

        "",

        f"Primary directed rules: {len(stability):,}",

        f"Strict candidates at 1%: {len(strict):,}",

        (
            "Strict rules present in all four populations: "
            f"{int(strict['stable_all_four_populations'].sum()):,}"
        ),

        (
            "Strong stable candidates at 1%: "
            f"{len(strong):,}"
        ),

        (
            "Unique product pairs in strong shortlist: "
            f"{len(pair_summary):,}"
        ),

        (
            "Strict stable candidates at 1.5%: "
            f"{len(conservative):,}"
        ),

        "",

        "STRONG CANDIDATE FILTER:",

        "Confidence >= 0.70",

        "Lift > 5",

        "Support count >= 190",

        "Rule present in all four sensitivity populations.",

        "",

        "IMPORTANT:",

        "This is a transparent screening stage, not automatic",
        "business recommendation or proof of causality.",

        "Reverse directions are separate directed rules.",

        "Final rule selection requires business interpretation.",

    ]

    (
        OUTPUT_DIR / "association_rule_review_summary.txt"
    ).write_text(
        "\n".join(summary),
        encoding="utf-8"
    )

    print("\n[PASS] All primary rules compared with sensitivity populations.")

    print(f"[PASS] Strict 1% candidates: {len(strict)}")

    print(f"[PASS] Strong stable candidates: {len(strong)}")

    print(
        f"[PASS] Conservative 1.5% candidates: "
        f"{len(conservative)}"
    )

    print(
        f"[PASS] Unique strong product pairs: "
        f"{len(pair_summary)}"
    )

    print("\nASSOCIATION RULE REVIEW COMPLETED.")

    print(f"\nOutputs: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
