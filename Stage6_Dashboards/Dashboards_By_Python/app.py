
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

# Page configuration
st.set_page_config(
    page_title="Gift Galore | Business Intelligence",
    page_icon="🎁",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Project paths
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "data" / "gift_galore_dw.db"
CSS_PATH = BASE_DIR / "assets" / "style.css"

# Load dashboard styling
if CSS_PATH.exists():
    with open(CSS_PATH, "r", encoding="utf-8") as css_file:
        st.markdown(
            f"<style>{css_file.read()}</style>",
            unsafe_allow_html=True
        )
else:
    st.warning("Dashboard styling file (style.css) was not found.")


@st.cache_resource
def get_connection():
    return sqlite3.connect(
        DB_PATH,
        check_same_thread=False
    )


@st.cache_data
def get_table_counts():
    conn = get_connection()

    tables = [
        "Fact_Sales",
        "Dim_Customer",
        "Dim_Product",
        "Dim_Date",
        "Dim_Geography"
    ]

    results = {}

    for table in tables:
        query = f"SELECT COUNT(*) FROM {table}"
        results[table] = pd.read_sql_query(
            query, conn
        ).iloc[0, 0]

    return results


# Main page
st.title("Gift Galore")
st.subheader("Business Intelligence & Data Mining Dashboard")

st.write(
    "Welcome to the Gift Galore interactive analytics platform."
)

st.divider()

try:
    table_counts = get_table_counts()

    st.markdown("""
    <div class="database-status">
        <span class="status-dot"></span>
        Database connected successfully!
    </div>
""", unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Sales Records",
        f"{table_counts['Fact_Sales']:,}"
    )

    col2.metric(
        "Customer Dimension Records",
        f"{table_counts['Dim_Customer']:,}"
    )

    col3.metric(
        "Products",
        f"{table_counts['Dim_Product']:,}"
    )

    st.subheader("Data Warehouse Overview")

    overview = pd.DataFrame({
        "Dimension / Fact": list(table_counts.keys()),
        "Records": list(table_counts.values())
    })

    st.dataframe(
        overview,
        use_container_width=True,
        hide_index=True
    )

except Exception as e:
    st.error(f"Database connection error: {e}")

