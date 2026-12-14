
from pathlib import Path
import sys
import pandas as pd

BASE = (
    Path(__file__).resolve().parent
    / "association_final_deliverables"
)

failures = []


def check(label, passed, details=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {label}")

    if details:
        print(f"       {details}")

    if not passed:
        failures.append(label)


def load_csv(filename):
    path = BASE / filename

    if not path.is_file():
        raise FileNotFoundError(path)

    return pd.read_csv(path)


def bool_series(series):
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "yes"])
    )


print("=" * 65)
print("ASSOCIATION FINAL RULE EXPORT VALIDATION")
print("=" * 65)

specifications = [
    (
        "pairwise_strict_stable_rules_1pct.csv",
        242, 0.50, 1.00, "strict"
    ),
    (
        "pairwise_strong_stable_rules_1pct.csv",
        56, 0.70, 5.00, "strong"
    ),
    (
        "three_item_strict_stable_rules_1pct.csv",
        532, 0.50, 1.00, "strict"
    ),
    (
        "three_item_strong_stable_rules_1pct.csv",
        156, 0.70, 5.00, "strong"
    ),
]

for filename, expected, min_conf, min_lift, kind in specifications:

    df = load_csv(filename)

    required = {
        "rule_key",
        "support",
        "confidence",
        "lift",
        "support_count",
        "passes_same_threshold_all_four",
    }

    missing = required - set(df.columns)

    if missing:
        check(filename, False, f"Missing columns: {sorted(missing)}")
        continue

    support = pd.to_numeric(df["support"], errors="coerce")
    confidence = pd.to_numeric(df["confidence"], errors="coerce")
    lift = pd.to_numeric(df["lift"], errors="coerce")

    stable = bool_series(
        df["passes_same_threshold_all_four"]
    )

    count_ok = len(df) == expected
    unique_ok = df["rule_key"].nunique() == expected
    duplicates_ok = not df.duplicated().any()
    support_ok = support.notna().all() and support.ge(0.01).all()
    confidence_ok = (
        confidence.notna().all()
        and confidence.ge(min_conf).all()
    )
    lift_ok = lift.notna().all() and lift.gt(min_lift).all()
    stable_ok = stable.all()

    passed = all([
        count_ok,
        unique_ok,
        duplicates_ok,
        support_ok,
        confidence_ok,
        lift_ok,
        stable_ok,
    ])

    details = (
        f"Rows={len(df)}/{expected}; "
        f"unique_keys={unique_ok}; "
        f"duplicates={int(df.duplicated().sum())}; "
        f"support={support_ok}; "
        f"confidence={confidence_ok}; "
        f"lift={lift_ok}; "
        f"stable_all_four={stable_ok}"
    )

    check(filename, passed, details)


# Validate the 148-rule incremental shortlist.
incremental = load_csv(
    "three_item_incremental_shortlist_148.csv"
)

inc_stable = bool_series(
    incremental["stable_strong_all_four"]
)

inc_gain = pd.to_numeric(
    incremental["incremental_confidence_pp"],
    errors="coerce"
)

incremental_ok = (
    len(incremental) == 148
    and incremental["rule_key"].nunique() == 148
    and not incremental.duplicated().any()
    and inc_stable.all()
    and inc_gain.notna().all()
    and inc_gain.gt(0).all()
)

check(
    "Incremental shortlist (148)",
    incremental_ok,
    f"Rows={len(incremental)}; "
    f"all stable={inc_stable.all()}; "
    f"all improvements positive={inc_gain.gt(0).all()}",
)


# Validate the 100 rules with at least 10 percentage points gain.
incremental_10 = load_csv(
    "three_item_incremental_10pp_100.csv"
)

gain_10 = pd.to_numeric(
    incremental_10["incremental_confidence_pp"],
    errors="coerce"
)

keys_148 = set(incremental["rule_key"])
keys_100 = set(incremental_10["rule_key"])

incremental_10_ok = (
    len(incremental_10) == 100
    and incremental_10["rule_key"].nunique() == 100
    and not incremental_10.duplicated().any()
    and gain_10.notna().all()
    and gain_10.ge(10).all()
    and keys_100.issubset(keys_148)
    and bool_series(
        incremental_10["stable_strong_all_four"]
    ).all()
)

check(
    "Incremental rules >= 10 percentage points (100)",
    incremental_10_ok,
    f"Rows={len(incremental_10)}; "
    f"all gains >=10pp={gain_10.ge(10).all()}; "
    f"subset of 148={keys_100.issubset(keys_148)}",
)


# Validate the 8 secondary joint-consequent rules.
joint = load_csv(
    "three_item_joint_consequent_secondary_rules_8.csv"
)

joint_ok = (
    len(joint) == 8
    and joint["rule_key"].nunique() == 8
    and not joint.duplicated().any()
    and bool_series(
        joint["stable_strong_all_four"]
    ).all()
    and pd.to_numeric(
        joint["conditional_pair_enrichment"],
        errors="coerce"
    ).notna().all()
)

check(
    "Joint-consequent secondary rules (8)",
    joint_ok,
    f"Rows={len(joint)}; "
    f"all stable={bool_series(joint['stable_strong_all_four']).all()}",
)


print("\n" + "=" * 65)

if failures:
    print(f"VALIDATION FAILED: {len(failures)} checks need review.")
    for item in failures:
        print(" -", item)
    sys.exit(1)

print("ALL ASSOCIATION EXPORT VALIDATION CHECKS PASSED.")
