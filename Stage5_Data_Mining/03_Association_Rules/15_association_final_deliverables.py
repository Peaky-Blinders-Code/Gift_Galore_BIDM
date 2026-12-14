
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


# ============================================================
# GIFT GALORE - STAGE 5
# ASSOCIATION FINAL DELIVERABLES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

FINAL_SOURCE = (
    BASE_DIR / "final_rule_selection_outputs"
)

FP_SOURCE = (
    BASE_DIR / "fp_growth_outputs"
)

OUTPUT_DIR = (
    BASE_DIR / "association_final_deliverables"
)

FIGURE_DIR = OUTPUT_DIR / "figures"


# ============================================================
# 1. FILE LOADING
# ============================================================

def load_file(filename, expected_rows=None):

    path = FINAL_SOURCE / filename

    if not path.exists():
        raise FileNotFoundError(path)

    df = pd.read_csv(path)

    if expected_rows is not None:
        if len(df) != expected_rows:
            raise ValueError(
                f"{filename}: expected {expected_rows} "
                f"rows, received {len(df)}."
            )

    return df


def validate_columns(df, columns, filename):

    missing = [
        c for c in columns
        if c not in df.columns
    ]

    if missing:
        raise ValueError(
            f"{filename}: missing columns {missing}"
        )


# ============================================================
# 2. LOAD FINAL ANALYSIS RESULTS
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

    print("=" * 65)
    print("GIFT GALORE - ASSOCIATION FINAL DELIVERABLES")
    print("=" * 65)

    pairwise_strong = load_file(
        "pairwise_strong_stable_0_010.csv",
        56
    )

    pairwise_strict = load_file(
        "pairwise_strict_stable_0_010.csv",
        242
    )

    three_strong = load_file(
        "three_item_strong_stable_0_010.csv",
        156
    )

    three_strict = load_file(
        "three_item_strict_stable_0_010.csv",
        532
    )

    incremental = load_file(
        "final_three_item_incremental_shortlist.csv",
        148
    )

    incremental_10pp = load_file(
        "final_three_item_incremental_10pp.csv",
        100
    )

    joint_rules = load_file(
        "final_three_item_joint_consequent_shortlist.csv",
        8
    )

    stability = load_file(
        "rule_stability_audit_summary.csv",
        8
    )

    pairwise_comparison = load_file(
        "pairwise_vs_three_item_summary.csv",
        2
    )

    incremental_summary = load_file(
        "three_item_incremental_summary.csv",
        4
    )

    # --------------------------------------------------------
    # 3. VALIDATE SOURCE COLUMNS
    # --------------------------------------------------------

    validate_columns(
        pairwise_strong,
        [
            "antecedent_stockcode",
            "consequent_stockcode",
            "readable_rule",
            "support_count",
            "support",
            "confidence",
            "lift",
            "antecedent_category",
            "consequent_category",
        ],
        "pairwise_strong_stable_0_010.csv"
    )

    validate_columns(
        three_strong,
        [
            "rule_type",
            "three_product_description",
            "antecedent_description",
            "consequent_description",
            "support_count",
            "support",
            "confidence",
            "lift",
        ],
        "three_item_strong_stable_0_010.csv"
    )

    validate_columns(
        incremental,
        [
            "triplet_descriptions",
            "antecedent_stockcodes",
            "consequent_stockcode",
            "triple_support_count",
            "confidence_two_item_antecedent",
            "best_single_antecedent_confidence",
            "incremental_confidence_pp",
            "lift_two_item_antecedent",
            "stable_strong_all_four",
        ],
        "final_three_item_incremental_shortlist.csv"
    )

    # --------------------------------------------------------
    # 3B. EXPORT COMPLETE FINAL RULE TABLES
    # --------------------------------------------------------

    full_rule_exports = [
        (
            pairwise_strict,
            "pairwise_strict_stable_rules_1pct.csv",
        ),
        (
            pairwise_strong,
            "pairwise_strong_stable_rules_1pct.csv",
        ),
        (
            three_strict,
            "three_item_strict_stable_rules_1pct.csv",
        ),
        (
            three_strong,
            "three_item_strong_stable_rules_1pct.csv",
        ),
        (
            incremental,
            "three_item_incremental_shortlist_148.csv",
        ),
        (
            incremental_10pp,
            "three_item_incremental_10pp_100.csv",
        ),
        (
            joint_rules,
            "three_item_joint_consequent_secondary_rules_8.csv",
        ),
    ]

    for frame, filename in full_rule_exports:
        frame.to_csv(
            OUTPUT_DIR / filename,
            index=False,
            encoding="utf-8-sig",
        )


    # --------------------------------------------------------
    # 4. SELECT UNIQUE PAIRWISE EXAMPLES
    # --------------------------------------------------------

    pairwise = pairwise_strong.copy()

    pairwise["pair_key"] = pairwise.apply(
        lambda row: "|".join(
            sorted([
                str(row["antecedent_stockcode"]),
                str(row["consequent_stockcode"]),
            ])
        ),
        axis=1
    )

    # Select one strongest direction per unordered pair.
    # Tie breaking: support count, confidence, then lift.

    pairwise = pairwise.sort_values(
        [
            "support_count",
            "confidence",
            "lift"
        ],
        ascending=[False, False, False]
    )

    unique_pairs = (
        pairwise.drop_duplicates(
            "pair_key"
        )
        .head(12)
        .copy()
    )

    unique_pairs["selection_basis"] = (
        "Highest-support direction per unique product pair "
        "among strong rules stable in all four populations."
    )

    pair_columns = [
        "antecedent_stockcode",
        "consequent_stockcode",
        "readable_rule",
        "antecedent_category",
        "consequent_category",
        "support_count",
        "support",
        "confidence",
        "lift",
        "selection_basis",
    ]

    unique_pairs[pair_columns].to_csv(
        OUTPUT_DIR / "selected_pairwise_examples.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 5. SELECT THREE-ITEM EXAMPLES
    # --------------------------------------------------------

    two_to_one = three_strong[
        three_strong["rule_type"].eq("2_to_1")
    ].copy()

    if len(two_to_one) != 148:
        raise ValueError(
            "Expected 148 stable strong 2-to-1 rules."
        )

    # Main examples by occurrence support count.

    three_support_examples = (
        two_to_one.sort_values(
            [
                "support_count",
                "confidence",
                "lift",
            ],
            ascending=[False, False, False]
        )
        .head(12)
        .copy()
    )

    three_support_examples[
        [
            "three_product_description",
            "antecedent_description",
            "consequent_description",
            "support_count",
            "support",
            "confidence",
            "lift",
        ]
    ].to_csv(
        OUTPUT_DIR / "selected_three_item_support_examples.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 6. INCREMENTAL VALUE EXAMPLES
    # --------------------------------------------------------

    incremental_examples = (
        incremental_10pp.sort_values(
            [
                "incremental_confidence_pp",
                "triple_support_count",
                "confidence_two_item_antecedent",
            ],
            ascending=[False, False, False]
        )
        .head(12)
        .copy()
    )

    incremental_examples.to_csv(
        OUTPUT_DIR / "selected_incremental_value_examples.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 6B. BUSINESS INTERPRETATION EXAMPLES
    # --------------------------------------------------------

    pairwise_cups = unique_pairs[
        (
            unique_pairs["antecedent_stockcode"].astype(str)
            == "21086"
        )
        & (
            unique_pairs["consequent_stockcode"].astype(str)
            == "21094"
        )
    ]

    pairwise_christmas = unique_pairs[
        (
            unique_pairs["antecedent_stockcode"].astype(str)
            == "22578"
        )
        & (
            unique_pairs["consequent_stockcode"].astype(str)
            == "22577"
        )
    ]

    antecedent_text = (
        three_support_examples["antecedent_description"].astype(str)
    )

    consequent_text = (
        three_support_examples["consequent_description"].astype(str)
    )

    regency_triplet = three_support_examples[
        antecedent_text.str.contains(
            "22698 (PINK REGENCY TEACUP AND SAUCER)",
            regex=False
        )
        & antecedent_text.str.contains(
            "22699 (ROSES REGENCY TEACUP AND SAUCER)",
            regex=False
        )
        & consequent_text.str.contains(
            "22697 (GREEN REGENCY TEACUP AND SAUCER)",
            regex=False
        )
    ]

    if (
        len(pairwise_cups) != 1
        or len(pairwise_christmas) != 1
        or len(regency_triplet) != 1
    ):
        raise ValueError(
            "Required business interpretation examples "
            "were not found in the selected rule outputs."
        )

    cups = pairwise_cups.iloc[0]
    christmas = pairwise_christmas.iloc[0]
    regency = regency_triplet.iloc[0]

    business_rows = [
        {
            "rule_type": "Pairwise",
            "rule": str(cups["readable_rule"]),
            "support_count": int(cups["support_count"]),
            "support_pct": round(float(cups["support"]) * 100, 2),
            "confidence_pct": round(float(cups["confidence"]) * 100, 2),
            "lift": round(float(cups["lift"]), 2),
            "business_interpretation": (
                "Matching red spotty paper cups and plates "
                "frequently occur in the same invoices. This "
                "is consistent with coordinated party-tableware "
                "purchases and may inform product grouping analysis."
            ),
            "limitation": (
                "Invoice co-occurrence does not prove customer "
                "intent or promotional effectiveness."
            ),
        },
        {
            "rule_type": "Pairwise",
            "rule": str(christmas["readable_rule"]),
            "support_count": int(christmas["support_count"]),
            "support_pct": round(float(christmas["support"]) * 100, 2),
            "confidence_pct": round(float(christmas["confidence"]) * 100, 2),
            "lift": round(float(christmas["lift"]), 2),
            "business_interpretation": (
                "Wooden Star and Wooden Heart Christmas decorations "
                "show strong invoice-level co-occurrence. This "
                "illustrates a complementary seasonal product pattern."
            ),
            "limitation": (
                "The observed association does not establish "
                "year-round demand or a causal promotion effect."
            ),
        },
        {
            "rule_type": "Three-item 2-to-1",
            "rule": (
                str(regency["antecedent_description"])
                + " -> "
                + str(regency["consequent_description"])
            ),
            "support_count": int(regency["support_count"]),
            "support_pct": round(float(regency["support"]) * 100, 2),
            "confidence_pct": round(float(regency["confidence"]) * 100, 2),
            "lift": round(float(regency["lift"]), 2),
            "business_interpretation": (
                "Invoices containing both Pink and Roses Regency "
                "teacups frequently also contain the Green Regency "
                "teacup. This indicates a three-product collection "
                "co-purchase pattern."
            ),
            "limitation": (
                "The rule does not establish purchase sequence, "
                "customer-level intent, or causality."
            ),
        },
    ]

    business_interpretations = pd.DataFrame(business_rows)

    business_interpretations.to_csv(
        OUTPUT_DIR / "association_business_interpretations.csv",
        index=False,
        encoding="utf-8-sig"
    )


    # --------------------------------------------------------
    # 7. ONE-TO-TWO RULE REVIEW
    # --------------------------------------------------------

    enrichment = joint_rules.copy()

    enrichment["interpretation_status"] = (
        "Stable strong rule, but conditional enrichment "
        "is modest; retain as secondary evidence."
    )

    enrichment.to_csv(
        OUTPUT_DIR / "joint_consequent_secondary_rules.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 8. FINAL EVALUATION SUMMARY
    # --------------------------------------------------------

    # Validate the 148 stable incremental rules.

    if len(incremental) != len(two_to_one):
        raise ValueError(
            "Incremental and stable 2-to-1 rule counts differ."
        )

    if set(incremental["rule_key"]) != set(two_to_one["rule_key"]):
        raise ValueError(
            "Incremental rules do not match stable 2-to-1 rules."
        )

    if not incremental["stable_strong_all_four"].astype(str).str.lower().eq("true").all():
        raise ValueError(
            "Some incremental rules failed stability validation."
        )

    stable_two_to_one = incremental.copy()

    improvement_positive = int(
        (
            stable_two_to_one[
                "incremental_confidence_pp"
            ] > 0
        ).sum()
    )

    improvement_10pp = int(
        (
            stable_two_to_one[
                "incremental_confidence_pp"
            ] >= 10
        ).sum()
    )

    enrichment_values = (
        enrichment["conditional_pair_enrichment"]
    )

    summary_rows = [

        {
            "metric": "Pairwise strict stable rules at 1%",
            "value": len(pairwise_strict),
            "interpretation": (
                "Confidence >= 50%, lift > 1, "
                "minimum support count satisfied in all populations."
            ),
        },

        {
            "metric": "Pairwise strong stable rules at 1%",
            "value": len(pairwise_strong),
            "interpretation": (
                "Confidence >= 70%, lift > 5, "
                "support threshold and stability satisfied."
            ),
        },

        {
            "metric": "Unique pairs among strong pairwise rules",
            "value": pairwise["pair_key"].nunique(),
            "interpretation": (
                "Unordered product pairs; directed rules can appear twice."
            ),
        },

        {
            "metric": "Three-item strict stable rules at 1%",
            "value": len(three_strict),
            "interpretation": "Stable rules with confidence >= 50% and lift > 1.",
        },

        {
            "metric": "Three-item strong stable rules at 1%",
            "value": len(three_strong),
            "interpretation": "Stable rules with confidence >= 70% and lift > 5.",
        },

        {
            "metric": "Stable strong 2-to-1 rules",
            "value": len(stable_two_to_one),
            "interpretation": "Two products in antecedent predict one product.",
        },

        {
            "metric": "Positive confidence improvement",
            "value": improvement_positive,
            "interpretation": (
                "Compared with the stronger single-product antecedent."
            ),
        },

        {
            "metric": "Confidence improvement >= 10 pp",
            "value": improvement_10pp,
            "interpretation": (
                "Descriptive incremental confidence improvement."
            ),
        },

        {
            "metric": "Stable strong 1-to-2 rules",
            "value": len(enrichment),
            "interpretation": (
                "One product in antecedent predicts a joint pair."
            ),
        },

        {
            "metric": "Median conditional pair enrichment",
            "value": float(enrichment_values.median()),
            "interpretation": (
                "Joint co-occurrence conditional on one product, "
                "relative to conditional independence."
            ),
        },

        {
            "metric": "Mean conditional pair enrichment",
            "value": float(enrichment_values.mean()),
            "interpretation": "Descriptive conditional enrichment measure.",
        },

        {
            "metric": "Strong stable 1-to-2 rules with enrichment >= 1.5",
            "value": int((enrichment_values >= 1.5).sum()),
            "interpretation": (
                "No or limited additional joint-enrichment evidence."
            ),
        },

    ]

    evaluation = pd.DataFrame(summary_rows)

    evaluation.to_csv(
        OUTPUT_DIR / "association_final_evaluation.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 9. METHOD AND METRIC DEFINITIONS
    # --------------------------------------------------------

    methodology = pd.DataFrame([

        {
            "component": "Transaction",
            "definition": "One InvoiceNo = one transaction.",
        },

        {
            "component": "Product item",
            "definition": (
                "One distinct StockCode per invoice; "
                "quantity does not multiply item presence."
            ),
        },

        {
            "component": "Algorithm",
            "definition": "FP-Growth.",
        },

        {
            "component": "Pairwise maximum itemset length",
            "definition": "2 products.",
        },

        {
            "component": "Three-item maximum itemset length",
            "definition": "3 products.",
        },

        {
            "component": "Minimum Support",
            "definition": "0.5%, 1.0%, and 1.5%.",
        },

        {
            "component": "Sensitivity populations",
            "definition": (
                "All invoices; excluding bulk; excluding largest basket; "
                "excluding both."
            ),
        },

        {
            "component": "Support",
            "definition": (
                "Transactions containing the complete itemset "
                "divided by total transactions."
            ),
        },

        {
            "component": "Confidence",
            "definition": (
                "Transactions containing antecedent and consequent "
                "divided by transactions containing antecedent."
            ),
        },

        {
            "component": "Lift",
            "definition": (
                "Confidence divided by consequent support. "
                "Lift > 1 indicates positive association."
            ),
        },

        {
            "component": "Leverage",
            "definition": (
                "Joint support minus the product of marginal supports."
            ),
        },

        {
            "component": "Conviction",
            "definition": (
                "Measure of directional association based on "
                "antecedent occurrence and confidence."
            ),
        },

        {
            "component": "Stability",
            "definition": (
                "Rule must appear and pass the same support-count, "
                "confidence, and lift thresholds in all four populations."
            ),
        },

        {
            "component": "Incremental confidence",
            "definition": (
                "P(C|A,B) minus max(P(C|A), P(C|B)); "
                "descriptive, not causal."
            ),
        },
        {
            "component": "Conditional pair enrichment",
            "definition": (
                "P(B,C|A) divided by [P(B|A) * P(C|A)]."
            ),
        },

        {
            "component": "Technique selection rationale",
            "definition": (
                "FP-Growth was selected for sparse invoice-level "
                "transaction baskets to discover frequent itemsets "
                "without explicit candidate generation."
            ),
        },

        {
            "component": "Main reporting support",
            "definition": (
                "1.0% is the main reporting threshold; 0.5% is "
                "exploratory and 1.5% is conservative sensitivity."
            ),
        },

        {
            "component": "Strict rule threshold",
            "definition": (
                "Confidence >= 0.50 and Lift > 1.00, with "
                "population-specific minimum support count."
            ),
        },

        {
            "component": "Strong rule threshold",
            "definition": (
                "Confidence >= 0.70 and Lift > 5.00, with "
                "population-specific minimum support count."
            ),
        },

        {
            "component": "Threshold status",
            "definition": (
                "Strict and Strong are project-defined screening "
                "criteria, not universal standards."
            ),
        },

        {
            "component": "Stability evaluation scope",
            "definition": (
                "Sensitivity across four variants of the same "
                "observed transaction set; not independent "
                "out-of-sample validation."
            ),
        },

    ])

    methodology.to_csv(
        OUTPUT_DIR / "association_methodology_and_metrics.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 10. STABILITY TABLE
    # --------------------------------------------------------

    stability.to_csv(
        OUTPUT_DIR / "association_stability_evidence.csv",
        index=False,
        encoding="utf-8-sig"
    )

    pairwise_comparison.to_csv(
        OUTPUT_DIR / "pairwise_vs_three_item_evidence.csv",
        index=False,
        encoding="utf-8-sig"
    )

    incremental_summary.to_csv(
        OUTPUT_DIR / "incremental_analysis_evidence.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 11. CHARTS
    # --------------------------------------------------------

    # Pairwise support chart.

    chart = unique_pairs.sort_values(
        "support_count"
    )

    fig, ax = plt.subplots(figsize=(11, 7))

    ax.barh(
        chart["readable_rule"],
        chart["support_count"]
    )

    ax.set_title(
        "Selected Stable Pairwise Association Rules"
    )

    ax.set_xlabel("Number of invoices")

    ax.grid(
        axis="x",
        alpha=0.2
    )

    fig.tight_layout()

    fig.savefig(
        FIGURE_DIR / "selected_pairwise_rules.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    # Three-item incremental confidence chart.

    chart = incremental_examples.sort_values(
        "incremental_confidence_pp"
    )

    fig, ax = plt.subplots(figsize=(11, 8))

    ax.barh(
        chart["antecedent_stockcodes"]
        + " -> "
        + chart["consequent_stockcode"],
        chart["incremental_confidence_pp"]
    )

    ax.set_title(
        "Incremental Confidence from Two-Product Antecedents"
    )

    ax.set_xlabel("Improvement in percentage points")

    ax.grid(
        axis="x",
        alpha=0.2
    )

    fig.tight_layout()

    fig.savefig(
        FIGURE_DIR / "three_item_incremental_confidence.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    # Pairwise and three-item rule count chart.

    plot_data = pd.DataFrame({

        "Technique": [
            "Pairwise",
            "Three-item"
        ],

        "Strict": [
            len(pairwise_strict),
            len(three_strict)
        ],

        "Strong": [
            len(pairwise_strong),
            len(three_strong)
        ],

    })

    fig, ax = plt.subplots(figsize=(8, 5))

    x = np.arange(len(plot_data))

    width = 0.32

    ax.bar(
        x - width / 2,
        plot_data["Strict"],
        width,
        label="Strict"
    )

    ax.bar(
        x + width / 2,
        plot_data["Strong"],
        width,
        label="Strong"
    )

    ax.set_xticks(x)

    ax.set_xticklabels(
        plot_data["Technique"]
    )

    ax.set_ylabel("Stable directed rules")

    ax.set_title(
        "Pairwise vs Three-Item Stable Rules"
    )

    ax.legend()

    ax.grid(
        axis="y",
        alpha=0.2
    )

    fig.tight_layout()

    fig.savefig(
        FIGURE_DIR / "pairwise_vs_three_item.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

    # --------------------------------------------------------
    # 12. TECHNICAL REPORT
    # --------------------------------------------------------

    report = [

        "GIFT GALORE - STAGE 5",

        "ASSOCIATION RULE MINING - FINAL TECHNICAL SUMMARY",

        "=" * 68,

        "",

        "1. OBJECTIVE",

        (
            "Discover products that frequently occur together "
            "within valid merchandise sales invoices."
        ),

        "",

        "2. TRANSACTION DEFINITION",

        "One InvoiceNo represents one transaction.",

        "Each distinct StockCode represents one item.",

        "PairQuantity is not used as repeated basket-item count.",

        "Unidentified invoices remain included as independent transactions.",

        "",

        "3. TECHNIQUE AND JUSTIFICATION",

        (
            "FP-Growth was selected because the invoice-item data "
            "form a sparse, high-dimensional transaction matrix "
            "(18,957 invoices, 3,796 distinct StockCodes, with "
            "approximately 0.685% matrix density)."
        ),

        (
            "FP-Growth mines frequent itemsets using an FP-tree "
            "without explicitly generating candidate itemsets. "
            "This makes it suitable for the observed sparse "
            "transaction-basket structure."
        ),

        (
            "The selection is based on data structure and algorithm "
            "suitability. No head-to-head runtime benchmark against "
            "Apriori was conducted."
        ),

        (
            "Pairwise and three-item analyses were capped at maximum "
            "itemset lengths of 2 and 3 to focus on interpretable "
            "product pairs and small product combinations."
        ),

        (
            "Minimum support settings of 0.5%, 1.0%, and 1.5% were "
            "compared. 1.0% is the main reporting threshold; 0.5% "
            "is exploratory and 1.5% is a more conservative setting."
        ),

        (
            "Strict rules use confidence >= 0.50 and lift > 1.00. "
            "Strong rules use confidence >= 0.70 and lift > 5.00. "
            "These are project-defined screening thresholds, "
            "not universal statistical standards."
        ),

        (
            "A rule is classified as stable only if it appears and "
            "passes the applicable support-count, confidence, and "
            "lift thresholds in all four sensitivity populations."
        ),

        "",


        "4. EVALUATION",

        (
            f"Pairwise strict stable rules at 1% support: "
            f"{len(pairwise_strict)}"
        ),

        (
            f"Pairwise strong stable rules at 1% support: "
            f"{len(pairwise_strong)}"
        ),

        (
            f"Three-item strict stable rules at 1% support: "
            f"{len(three_strict)}"
        ),

        (
            f"Three-item strong stable rules at 1% support: "
            f"{len(three_strong)}"
        ),

        (
            f"Strong stable 2-to-1 rules: "
            f"{len(stable_two_to_one)}"
        ),

        (
            f"Strong stable 2-to-1 rules with >= 10 pp "
            f"incremental confidence: {improvement_10pp}"
        ),

        "",

        "5. SENSITIVITY ANALYSIS",

        (
            "Results were compared across four populations: "
            "all transactions, excluding the bulk invoice, "
            "excluding the largest basket, and excluding both."
        ),

        (
            "A rule was classified as stable only when it both "
            "appeared and passed the same evaluation thresholds "
            "in all four populations."
        ),

        "",

        "6. INTERPRETATION",

        (
            "Support measures how frequently the complete itemset "
            "occurs in transactions."
        ),

        (
            "Confidence measures the conditional occurrence of "
            "the consequent given the antecedent."
        ),

        (
            "Lift greater than one indicates positive co-occurrence "
            "relative to independent occurrence."
        ),

        (
            "Incremental confidence is a descriptive comparison "
            "between two-item and single-item antecedents."
        ),

        "",


        "7. BUSINESS INTERPRETATION",

        (
            f"Matching party tableware: "
            f"{business_rows[0]['confidence_pct']:.2f}% confidence, "
            f"{business_rows[0]['support_count']} invoices, "
            f"{business_rows[0]['lift']:.2f} lift. "
            "The cups and matching plates frequently co-occur."
        ),

        business_rows[0]["business_interpretation"],

        (
            f"Seasonal Christmas decorations: "
            f"{business_rows[1]['confidence_pct']:.2f}% confidence, "
            f"{business_rows[1]['support_count']} invoices, "
            f"{business_rows[1]['lift']:.2f} lift. "
            "The wooden star and heart designs frequently co-occur."
        ),

        business_rows[1]["business_interpretation"],

        (
            f"Regency three-item combination: "
            f"{business_rows[2]['confidence_pct']:.2f}% confidence, "
            f"{business_rows[2]['support_count']} invoices, "
            f"{business_rows[2]['lift']:.2f} lift."
        ),

        business_rows[2]["business_interpretation"],

        (
            "These findings describe invoice-level co-occurrence "
            "and should not be interpreted as causal effects."
        ),

        "",
       "8. LIMITATIONS",

        (
            "Association rules describe co-occurrence and do not "
            "establish causality or prove promotional effectiveness."
        ),

        (
            "The dataset represents invoice-level valid merchandise "
            "sales, not necessarily all customer purchasing behaviour."
        ),

        (
            "Unidentified invoices cannot be linked to known customer "
            "profiles."
        ),

        (
            "Final business recommendations should be developed "
            "in Stage 7."
        ),

    ]

    (
        OUTPUT_DIR / "association_final_technical_report.txt"
    ).write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    # --------------------------------------------------------
    # 13. FINAL VALIDATION
    # --------------------------------------------------------

    expected = {

        "pairwise_strict": 242,

        "pairwise_strong": 56,

        "three_strict": 532,

        "three_strong": 156,

        "stable_two_to_one": 148,

        "incremental_10pp": 100,

        "joint_consequent": 8,

    }

    observed = {

        "pairwise_strict": len(pairwise_strict),

        "pairwise_strong": len(pairwise_strong),

        "three_strict": len(three_strict),

        "three_strong": len(three_strong),

        "stable_two_to_one": len(stable_two_to_one),

        "incremental_10pp": improvement_10pp,

        "joint_consequent": len(enrichment),

    }

    if observed != expected:

        raise ValueError(
            f"Final validation failed. "
            f"Observed={observed}, expected={expected}"
        )

    print("\n[PASS] Pairwise examples generated.")

    print("[PASS] Three-item examples generated.")

    print("[PASS] Sensitivity evidence packaged.")

    print("[PASS] Metric definitions documented.")

    print("[PASS] Technical report generated.")

    print("[PASS] All final expected counts validated.")

    print("\nASSOCIATION FINAL DELIVERABLES COMPLETED.")

    print(f"\nOutput directory: {OUTPUT_DIR}")


if __name__ == "__main__":

    main()
