
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "data" / "gift_galore_dw.db"


# ==========================================
# DATABASE FUNCTIONS
# ==========================================

@st.cache_data
def read_sql(query, params=()):
    """
    Execute SQL query and return a Pandas DataFrame.
    Results are cached to improve dashboard performance.
    """

    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query(
            query,
            conn,
            params=params
        )

    return df


@st.cache_data
def get_table_counts():

    tables = [
        "Fact_Sales",
        "Dim_Customer",
        "Dim_Product",
        "Dim_Date",
        "Dim_Geography"
    ]

    results = {}

    for table in tables:

        query = f"SELECT COUNT(*) AS total FROM {table}"

        df = read_sql(query)

        results[table] = int(df.iloc[0]["total"])

    return results


# ==========================================
# FORMATTING FUNCTIONS
# ==========================================

def format_currency(value):
    return f"£{value:,.2f}"


def format_percentage(value):
    return f"{value:.2f}%"


def render_metric_cards(metrics):

    cols = st.columns(len(metrics), gap="medium")

    value_font_size = "20px" if len(metrics) >= 5 else "23px"

    for col, (label, value) in zip(cols, metrics):

        with col:
            st.markdown(
                f"""
                <div style="
                    background-color: #FFFFFF;
                    border: 1px solid #E5D8C8;
                    border-radius: 12px;
                    padding: 22px 14px;
                    min-height: 145px;
                    display: flex;
                    flex-direction: column;
                    justify-content: center;
                    overflow-wrap: anywhere;
                ">
                    <div style="
                        color: #593B32;
                        font-size: 14px;
                        font-weight: 600;
                        min-height: 42px;
                        line-height: 1.4;
                    ">
                        {label}
                    </div>
                    <div style="
                        color: #B88746;
                        font-size: {value_font_size};
                        font-weight: 700;
                        line-height: 1.3;
                        margin-top: 12px;
                        white-space: normal;
                        overflow-wrap: anywhere;
                        letter-spacing: -0.5px;
                    ">
                        {value}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )


def format_number(value):
    return f"{value:,.0f}"


# ==========================================
# CACHE CONTROL
# ==========================================

def clear_dashboard_cache():
    st.cache_data.clear()


# ==========================================
# GLOBAL DASHBOARD FILTERS
# ==========================================

def save_global_filter(widget_key, saved_key):
    st.session_state[saved_key] = st.session_state[widget_key]


def render_global_filters():

    # Load available filter options
    years_data = read_sql("""
        SELECT DISTINCT Year
        FROM Dim_Date
        ORDER BY Year
    """)

    months_data = read_sql("""
        SELECT DISTINCT MonthNumber, MonthName
        FROM Dim_Date
        ORDER BY MonthNumber
    """)

    countries_data = read_sql("""
        SELECT DISTINCT Country
        FROM Dim_Geography
        ORDER BY Country
    """)

    categories_data = read_sql("""
        SELECT DISTINCT ProductCategory
        FROM Dim_Product
        ORDER BY ProductCategory
    """)

    transactions_data = read_sql("""
        SELECT DISTINCT TransactionType
        FROM Fact_Sales
        ORDER BY TransactionType
    """)

    customers_data = read_sql("""
        SELECT DISTINCT IdentificationStatus
        FROM Dim_Customer
        ORDER BY IdentificationStatus
    """)

    seasons_data = read_sql("""
        SELECT DISTINCT Season
        FROM Dim_Date
        ORDER BY Season
    """)

    # Convert database results into Python lists
    years = [int(x) for x in years_data["Year"].tolist()]
    months = months_data["MonthName"].tolist()
    countries = countries_data["Country"].tolist()
    categories = categories_data["ProductCategory"].tolist()
    transactions = transactions_data["TransactionType"].tolist()
    customers = customers_data["IdentificationStatus"].tolist()
    seasons = seasons_data["Season"].tolist()

    # Default date range
    default_start = pd.Timestamp("2010-12-01").date()
    default_end = pd.Timestamp("2011-11-30").date()

    # Persistent session state
    defaults = {
        "saved_gf_date_range": (default_start, default_end),
        "saved_gf_years": years.copy(),
        "saved_gf_months": months.copy(),
        "saved_gf_countries": countries.copy(),
        "saved_gf_categories": categories.copy(),
        "saved_gf_transactions": transactions.copy(),
        "saved_gf_customers": customers.copy(),
        "saved_gf_seasons": seasons.copy()
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    # Map widget keys to persistent keys
    widget_keys = {
        "gf_date_range": "saved_gf_date_range",
        "gf_years": "saved_gf_years",
        "gf_months": "saved_gf_months",
        "gf_countries": "saved_gf_countries",
        "gf_categories": "saved_gf_categories",
        "gf_transactions": "saved_gf_transactions",
        "gf_customers": "saved_gf_customers",
        "gf_seasons": "saved_gf_seasons"
    }

    # Restore widget values before rendering
    for widget_key, saved_key in widget_keys.items():
        st.session_state[widget_key] = st.session_state[saved_key]

    # Sidebar interface
    with st.sidebar:

        st.markdown("## Dashboard Filters")
        st.caption("Apply filters across analytics pages.")

        if st.button("Reset Filters", use_container_width=True):

            for widget_key, saved_key in widget_keys.items():
                st.session_state[saved_key] = defaults[saved_key]
                st.session_state[widget_key] = defaults[saved_key]

            st.rerun()

        st.divider()

        st.markdown("**Date Range**")

        st.date_input(
            "Select date range",
            min_value=default_start,
            max_value=pd.Timestamp("2011-11-30").date(),
            key="gf_date_range",
            on_change=save_global_filter,
            args=("gf_date_range", "saved_gf_date_range")
        )

        st.markdown("**Year**")

        st.multiselect(
            "Select years",
            options=years,
            key="gf_years",
            on_change=save_global_filter,
            args=("gf_years", "saved_gf_years")
        )

        st.markdown("**Month**")

        st.multiselect(
            "Select months",
            options=months,
            key="gf_months",
            on_change=save_global_filter,
            args=("gf_months", "saved_gf_months")
        )

        st.markdown("**Country**")

        st.multiselect(
            "Select countries",
            options=countries,
            key="gf_countries",
            on_change=save_global_filter,
            args=("gf_countries", "saved_gf_countries")
        )

        st.markdown("**Product Category**")

        st.multiselect(
            "Select categories",
            options=categories,
            key="gf_categories",
            on_change=save_global_filter,
            args=("gf_categories", "saved_gf_categories")
        )

        st.markdown("**Transaction Type**")

        st.multiselect(
            "Select transaction types",
            options=transactions,
            key="gf_transactions",
            on_change=save_global_filter,
            args=("gf_transactions", "saved_gf_transactions")
        )

        st.markdown("**Customer Identification**")

        st.multiselect(
            "Select customer types",
            options=customers,
            key="gf_customers",
            on_change=save_global_filter,
            args=("gf_customers", "saved_gf_customers")
        )

        st.markdown("**Season**")

        st.multiselect(
            "Select seasons",
            options=seasons,
            key="gf_seasons",
            on_change=save_global_filter,
            args=("gf_seasons", "saved_gf_seasons")
        )

    return {
        "date_range": st.session_state["saved_gf_date_range"],
        "years": st.session_state["saved_gf_years"],
        "months": st.session_state["saved_gf_months"],
        "countries": st.session_state["saved_gf_countries"],
        "categories": st.session_state["saved_gf_categories"],
        "transactions": st.session_state["saved_gf_transactions"],
        "customers": st.session_state["saved_gf_customers"],
        "seasons": st.session_state["saved_gf_seasons"]
    }

# ==========================================
# GLOBAL FILTER SQL BUILDER
# ==========================================

def build_global_filter_sql(
    filters,
    include_transaction_type=True,
    include_customer_type=True
):
    conditions = []
    params = []

    # Date Range
    selected_dates = filters.get("date_range")

    if selected_dates and len(selected_dates) == 2:
        conditions.append("DATE(d.FullDate) BETWEEN ? AND ?")
        params.extend([
            selected_dates[0].isoformat(),
            selected_dates[1].isoformat()
        ])
    else:
        conditions.append("1 = 0")

    # Year
    selected_years = filters.get("years", [])
    if selected_years:
        placeholders = ",".join("?" for _ in selected_years)
        conditions.append(f"d.Year IN ({placeholders})")
        params.extend(selected_years)
    else:
        conditions.append("1 = 0")

    # Month
    selected_months = filters.get("months", [])
    if selected_months:
        placeholders = ",".join("?" for _ in selected_months)
        conditions.append(f"d.MonthName IN ({placeholders})")
        params.extend(selected_months)
    else:
        conditions.append("1 = 0")

    # Country
    selected_countries = filters.get("countries", [])
    if selected_countries:
        placeholders = ",".join("?" for _ in selected_countries)
        conditions.append(f"g.Country IN ({placeholders})")
        params.extend(selected_countries)
    else:
        conditions.append("1 = 0")

    # Product Category
    selected_categories = filters.get("categories", [])
    if selected_categories:
        placeholders = ",".join("?" for _ in selected_categories)
        conditions.append(f"p.ProductCategory IN ({placeholders})")
        params.extend(selected_categories)
    else:
        conditions.append("1 = 0")

    # Transaction Type
    if include_transaction_type:
        selected_transactions = filters.get("transactions", [])
        if selected_transactions:
            placeholders = ",".join("?" for _ in selected_transactions)
            conditions.append(f"f.TransactionType IN ({placeholders})")
            params.extend(selected_transactions)
        else:
            conditions.append("1 = 0")

    # Customer Identification
    if include_customer_type:
        selected_customers = filters.get("customers", [])
        if selected_customers:
            placeholders = ",".join("?" for _ in selected_customers)
            conditions.append(f"c.IdentificationStatus IN ({placeholders})")
            params.extend(selected_customers)
        else:
            conditions.append("1 = 0")

    # Season
    selected_seasons = filters.get("seasons", [])
    if selected_seasons:
        placeholders = ",".join("?" for _ in selected_seasons)
        conditions.append(f"d.Season IN ({placeholders})")
        params.extend(selected_seasons)
    else:
        conditions.append("1 = 0")

    return " AND ".join(conditions), tuple(params)
