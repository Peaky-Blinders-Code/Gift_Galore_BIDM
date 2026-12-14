import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

from utils import (
    read_sql,
    format_currency,
    format_percentage,
    render_global_filters,
    build_global_filter_sql,
    render_metric_cards
)
st.markdown("""
<style>
    .stApp {
        background-color: #F5EFE6 !important;
        color: #593B32 !important;
    }

    [data-testid="stAppViewContainer"] {
        background-color: #F5EFE6 !important;
    }

    [data-testid="stHeader"] {
        background-color: #F5EFE6 !important;
    }

    [data-testid="stMarkdownContainer"],
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stCaptionContainer"],
    label {
        color: #593B32 !important;
    }

    [data-testid="stMetricLabel"] {
        color: #593B32 !important;
    }

    [data-testid="stMetricValue"] {
        color: #B88746 !important;
    }

    hr {
        border-color: #D8C8B8 !important;
    }
</style>
""", unsafe_allow_html=True)

st.title("Executive Overview")
filters = render_global_filters()

st.markdown(
    "A strategic overview of Gift Galore's business performance, "
    "sales results, and customer activity."
)





st.divider()

st.subheader("Business Performance Indicators")

st.caption(
    "Core financial and operational indicators "
    "based on the approved project definitions."
)

filter_conditions, filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

query = f"""
SELECT
    SUM(CASE
        WHEN f.TransactionType IN ('Valid Sale', 'Cancellation')
        THEN f.LineTotal ELSE 0 END) AS NetRevenue,

    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.LineTotal ELSE 0 END) AS GrossSales,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.InvoiceNo END) AS ValidInvoices,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Cancellation'
        THEN f.InvoiceNo END) AS CancelledInvoices,

    SUM(CASE
        WHEN f.TransactionType = 'Cancellation'
        THEN ABS(f.LineTotal) ELSE 0 END) AS CancelledRevenue

FROM Fact_Sales f

JOIN Dim_Date d
    ON f.DateKey = d.DateKey

JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey

JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey

JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND ({filter_conditions})
"""

kpi_result = read_sql(query, filter_params)

if kpi_result.empty:
    st.error("No data found for the selected filters.")
    st.stop()

kpi_data = kpi_result.fillna(0).iloc[0]

net_revenue = kpi_data["NetRevenue"]
gross_sales = kpi_data["GrossSales"]
valid_invoices = kpi_data["ValidInvoices"]
cancelled_invoices = kpi_data["CancelledInvoices"]
cancelled_revenue_kpi = kpi_data["CancelledRevenue"]

aov = gross_sales / valid_invoices if valid_invoices else 0

credit_note_rate = (
    cancelled_invoices / valid_invoices * 100
    if valid_invoices else 0
)
revenue_leakage = (
    cancelled_revenue_kpi / gross_sales * 100
    if gross_sales else 0
)



executive_metrics = [
    ("Net Merchandise Revenue", f"£{net_revenue:,.2f}"),
    ("Average Order Value", f"£{aov:,.2f}"),
    ("Credit-Note Rate", f"{credit_note_rate:.2f}%"),
    ("Revenue Leakage Rate", f"{revenue_leakage:.2f}%"),
    ("Valid Sales Invoices", f"{valid_invoices:,.0f}")
]
render_metric_cards(executive_metrics)

st.divider()


st.markdown("""
<div style="
    background-color: #F5EFE6;
    border: 1px solid #B88746;
    border-left: 5px solid #B88746;
    border-radius: 8px;
    padding: 14px 18px;
    color: #593B32;
    font-size: 14px;
">
    All financial KPIs follow the approved merchandise transaction
    definitions and exclude adjustments.
</div>
""", unsafe_allow_html=True)
st.divider()

st.subheader("Monthly Revenue Trend")

st.caption(
    "Monthly gross merchandise revenue generated from valid sales."
)

monthly_filter_conditions, monthly_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

monthly_query = f"""
SELECT
    d.YearMonth AS Month,
    SUM(f.LineTotal) AS Revenue

FROM Fact_Sales f

JOIN Dim_Date d
    ON f.DateKey = d.DateKey

JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey

JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey

JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType = 'Valid Sale'
  AND ({monthly_filter_conditions})

GROUP BY d.YearMonth
ORDER BY d.YearMonth
"""

monthly_data = read_sql(monthly_query, monthly_filter_params)

monthly_data["Month"] = pd.to_datetime(monthly_data["Month"])

fig = px.line(
    monthly_data,
    x="Month",
    y="Revenue",
    markers=True,
    title="Monthly Gross Merchandise Revenue",
    labels={
        "Month": "Month",
        "Revenue": "Revenue (£)"
    }
)

fig.update_traces(
    line=dict(color="#B88746", width=3),
    marker=dict(size=8)
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#FFFFFF",
    font=dict(
        family="Arial",
        color="#593B32",
        size=14
    ),
    title=dict(
        text="Monthly Gross Merchandise Revenue",
        font=dict(size=20, color="#593B32")
    ),
    xaxis=dict(
    title="Month",
    showgrid=False,
    tickformat="%b %Y",
    dtick="M1",
    tickangle=-45
),
    yaxis=dict(
        title=dict(text="Revenue (£)", font=dict(color="#593B32", size=14)),
        tickfont=dict(color="#593B32", size=12),
        showgrid=True,
        gridcolor="#EAE2D8",
        tickprefix="£",
        showline=False
    ),
    margin=dict(l=30, r=20, t=65, b=45),
    hoverlabel=dict(
        bgcolor="#593B32",
        font=dict(color="#FFFFFF", size=13)
    )
)
st.plotly_chart(fig, use_container_width=True)

st.divider()

st.subheader("Revenue by Season")

st.caption(
    "Comparison of gross merchandise revenue across different seasons."
)

season_filter_conditions, season_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

season_query = f"""
SELECT
    d.Season,
    SUM(f.LineTotal) AS Revenue

FROM Fact_Sales f

JOIN Dim_Date d
    ON f.DateKey = d.DateKey

JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey

JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey

JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType = 'Valid Sale'
  AND ({season_filter_conditions})

GROUP BY d.Season
ORDER BY Revenue DESC
"""

season_data = read_sql(season_query, season_filter_params)

fig_season = px.bar(
    season_data,
    x="Season",
    y="Revenue",
    color="Season",
    title="Gross Merchandise Revenue by Season",
    labels={
        "Season": "Season",
        "Revenue": "Revenue (£)"
    },
    color_discrete_sequence=[
        "#B88746",
        "#879078",
        "#A86F68",
        "#593B32"
    ]
)

fig_season.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#FFFFFF",
    font=dict(
        family="Arial",
        color="#593B32",
        size=14
    ),
    title_font=dict(size=20, color="#593B32"),
    showlegend=False,
    xaxis=dict(
        title="Season",
        showgrid=False
    ),
    yaxis=dict(
        title="Revenue (£)",
        tickprefix="£",
        showgrid=True,
        gridcolor="#EAE2D8"
    ),
    margin=dict(l=30, r=20, t=65, b=40)
)

st.plotly_chart(fig_season, use_container_width=True)

st.divider()

st.subheader("Transaction Performance")

st.caption(
    "Distribution of merchandise transactions by transaction type."
)


transaction_filter_conditions, transaction_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=True,
    include_customer_type=True
)

transaction_query = f"""
SELECT
    f.TransactionType,
    COUNT(DISTINCT f.InvoiceNo) AS InvoiceCount
FROM Fact_Sales f

JOIN Dim_Date d
    ON f.DateKey = d.DateKey

JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey

JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey

JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND ({transaction_filter_conditions})

GROUP BY f.TransactionType
ORDER BY InvoiceCount DESC
"""

transaction_data = read_sql(transaction_query, transaction_filter_params)


fig_transaction = px.bar(
    transaction_data,
    x="TransactionType",
    y="InvoiceCount",
    color="TransactionType",
    title="Transaction Distribution",
    labels={
        "TransactionType": "Transaction Type",
        "InvoiceCount": "Number of Invoices"
    },
    color_discrete_map={
        "Valid Sale": "#879078",
        "Cancellation": "#A86F68",
        "Adjustment": "#B88746"
    }
)

fig_transaction.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#FFFFFF",
    font=dict(
        family="Arial",
        color="#593B32",
        size=14
    ),
    title_font=dict(size=20, color="#593B32"),
    showlegend=False,
    xaxis=dict(showgrid=False),
    yaxis=dict(
        title="Number of Invoices",
        showgrid=True,
        gridcolor="#EAE2D8"
    ),
    margin=dict(l=30, r=20, t=65, b=40)
)

st.plotly_chart(fig_transaction, use_container_width=True)

st.divider()

st.subheader("Top 10 Countries by Net Revenue")

st.caption(
    "Top geographical markets ranked by net merchandise revenue, "
    "including valid sales and cancellations."
)


country_filter_conditions, country_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

country_query = f"""
SELECT
    g.Country,
    SUM(f.LineTotal) AS NetRevenue
FROM Fact_Sales f

JOIN Dim_Date d
    ON f.DateKey = d.DateKey

JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey

JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey

JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND g.MarketScope != 'Unspecified'
  AND ({country_filter_conditions})

GROUP BY g.Country
ORDER BY NetRevenue DESC
LIMIT 10
"""

country_data = read_sql(country_query, country_filter_params)


fig_country = px.bar(
    country_data.sort_values("NetRevenue", ascending=True),
    x="NetRevenue",
    y="Country",
    orientation="h",
    title="Top 10 Countries by Net Revenue",
    labels={
        "NetRevenue": "Net Revenue (£)",
        "Country": "Country"
    },
    color_discrete_sequence=["#B88746"]
)

fig_country.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#FFFFFF",
    font=dict(
        family="Arial",
        color="#593B32",
        size=14
    ),
    title_font=dict(size=20, color="#593B32"),
    xaxis=dict(
        title="Net Revenue (£)",
        tickprefix="£",
        showgrid=True,
        gridcolor="#EAE2D8"
    ),
    yaxis=dict(
        title="Country",
        showgrid=False
    ),
    margin=dict(l=30, r=20, t=65, b=40)
)

st.plotly_chart(fig_country, use_container_width=True)

st.divider()

st.subheader("Executive Insights")

st.caption(
    "Key business observations generated from the data warehouse."
)


international_filter_conditions, international_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

international_query = f"""
SELECT
    SUM(
        CASE
            WHEN g.MarketScope = 'International'
            THEN f.LineTotal ELSE 0
        END
    ) AS InternationalRevenue,

    SUM(f.LineTotal) AS KnownMarketRevenue

FROM Fact_Sales f

JOIN Dim_Date d
    ON f.DateKey = d.DateKey

JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey

JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey

JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND g.MarketScope IN ('International', 'Domestic (UK)')
  AND ({international_filter_conditions})
"""

international_data = read_sql(
    international_query,
    international_filter_params
).fillna(0).iloc[0]


international_revenue = international_data["InternationalRevenue"]
known_market_revenue = international_data["KnownMarketRevenue"]

international_share = (
    international_revenue / known_market_revenue * 100
    if known_market_revenue else 0
)

st.markdown(f"""
<div style="
    background-color: #FFFFFF;
    border-left: 5px solid #879078;
    border-radius: 8px;
    padding: 18px;
    margin-bottom: 12px;
">
    <div style="color: #593B32; font-size: 16px; font-weight: bold;">
        International Market Contribution
    </div>
    <div style="color: #B88746; font-size: 28px; font-weight: bold; margin-top: 8px;">
        {international_share:.2f}%
    </div>
    <div style="color: #593B32; font-size: 14px;">
        Share of net revenue generated by international markets,
        excluding unspecified geography.
    </div>
</div>
""", unsafe_allow_html=True)


repeat_filter_conditions, repeat_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

repeat_query = f"""
SELECT
    COUNT(*) AS EligibleCustomers,
    SUM(CASE WHEN InvoiceCount > 1 THEN 1 ELSE 0 END) AS RepeatCustomers
FROM (
    SELECT
        f.CustomerKey,
        COUNT(DISTINCT f.InvoiceNo) AS InvoiceCount
    FROM Fact_Sales f

    JOIN Dim_Date d
        ON f.DateKey = d.DateKey

    JOIN Dim_Geography g
        ON f.CountryKey = g.CountryKey

    JOIN Dim_Product p
        ON f.ProductKey = p.ProductKey

    JOIN Dim_Customer c
        ON f.CustomerKey = c.CustomerKey

    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType = 'Valid Sale'
      AND f.CustomerKey != -1
      AND ({repeat_filter_conditions})

    GROUP BY f.CustomerKey
)
"""

repeat_data = read_sql(
    repeat_query,
    repeat_filter_params
).fillna(0).iloc[0]


eligible_customers = repeat_data["EligibleCustomers"]
repeat_customers = repeat_data["RepeatCustomers"]

repeat_rate = (
    repeat_customers / eligible_customers * 100
    if eligible_customers else 0
)

st.markdown(f"""
<div style="
    background-color: #FFFFFF;
    border-left: 5px solid #B88746;
    border-radius: 8px;
    padding: 18px;
    margin-bottom: 12px;
">
    <div style="color: #593B32; font-size: 16px; font-weight: bold;">
        Customer Repeat Rate
    </div>
    <div style="color: #B88746; font-size: 28px; font-weight: bold; margin-top: 8px;">
        {repeat_rate:.2f}%
    </div>
    <div style="color: #593B32; font-size: 14px;">
        {repeat_customers:,.0f} repeat customers out of
        {eligible_customers:,.0f} eligible registered customers.
    </div>
</div>
""", unsafe_allow_html=True)


leakage_filter_conditions, leakage_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

leakage_query = f"""
SELECT
    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.LineTotal ELSE 0
    END) AS GrossSales,

    SUM(CASE
        WHEN f.TransactionType = 'Cancellation'
        THEN ABS(f.LineTotal) ELSE 0
    END) AS CancelledRevenue

FROM Fact_Sales f

JOIN Dim_Date d
    ON f.DateKey = d.DateKey

JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey

JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey

JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND ({leakage_filter_conditions})
"""

leakage_data = read_sql(
    leakage_query,
    leakage_filter_params
).fillna(0).iloc[0]


gross_sales_value = leakage_data["GrossSales"]
cancelled_revenue = leakage_data["CancelledRevenue"]

leakage_rate = (
    cancelled_revenue / gross_sales_value * 100
    if gross_sales_value else 0
)

st.markdown(f"""
<div style="
    background-color: #FFFFFF;
    border-left: 5px solid #A86F68;
    border-radius: 8px;
    padding: 18px;
    margin-bottom: 12px;
">
    <div style="color: #593B32; font-size: 16px; font-weight: bold;">
        Revenue Leakage Insight
    </div>
    <div style="color: #A86F68; font-size: 28px; font-weight: bold; margin-top: 8px;">
        {leakage_rate:.2f}%
    </div>
    <div style="color: #593B32; font-size: 14px;">
        Cancellation value represents this percentage of gross
        valid merchandise sales.
    </div>
</div>
""", unsafe_allow_html=True)


customer_value_filter_conditions, customer_value_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

customer_value_data = read_sql(f"""
SELECT
    f.CustomerKey,
    SUM(f.LineTotal) AS MonetaryNetGBP
FROM Fact_Sales f

JOIN Dim_Date d
    ON f.DateKey = d.DateKey

JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey

JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey

JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND f.CustomerKey != -1
  AND ({customer_value_filter_conditions})

GROUP BY f.CustomerKey

HAVING SUM(
    CASE WHEN f.TransactionType = 'Valid Sale'
    THEN 1 ELSE 0 END
) > 0
""", customer_value_filter_params)


customer_count = len(customer_value_data)

median_customer_value = (
    customer_value_data["MonetaryNetGBP"].median()
    if customer_count > 0 else 0
)

st.markdown(f"""
<div style="
    background-color: #FFFFFF;
    border-left: 5px solid #879078;
    border-radius: 8px;
    padding: 18px;
    margin-bottom: 12px;
">
    <div style="color: #593B32; font-size: 16px; font-weight: bold;">
        Observed Customer Value
    </div>
    <div style="color: #879078; font-size: 28px; font-weight: bold; margin-top: 8px;">
        {format_currency(median_customer_value)}
    </div>
    <div style="color: #593B32; font-size: 14px;">
        Median historical net merchandise value per registered customer,
        including valid sales and cancellations.
    </div>
    <div style="color: #593B32; font-size: 13px; margin-top: 8px;">
        Based on {customer_count:,} registered customers.
    </div>
</div>
""", unsafe_allow_html=True)

# Customer Segmentation Insight

cluster_data = pd.read_csv(BASE_DIR / "reports" / "customer_cluster_profile.csv")

cluster_colors = {
    "Regular / Moderate-value Active": "#B88746",
    "High-value Frequent Active": "#879078",
    "Long-lapsed / Low-frequency": "#A86F68"
}

st.markdown("---")
st.subheader("Customer Segmentation – RFM Analysis")

fig = px.pie(
    cluster_data,
    names="cluster_name",
    values="customers",
    hole=0.55,
    color="cluster_name",
    color_discrete_map=cluster_colors
)

fig.update_traces(
    textposition="inside",
    textinfo="percent",
    marker=dict(line=dict(color="#FFFFFF", width=2))
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    legend_title_text="Customer Segments",
    margin=dict(t=25, b=25, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)
st.caption(
    "RFM segmentation is based on the original full-window customer "
    "clustering model Results remain fixed regardless of dashboard "
    "filter selections."
)

high_value = cluster_data[
    cluster_data["cluster_name"] == "High-value Frequent Active"
].iloc[0]

st.markdown(f"""
<div style="
    background-color: #FFFFFF;
    border-left: 5px solid #879078;
    border-radius: 8px;
    padding: 18px;
    margin-bottom: 12px;
">
    <div style="color: #593B32; font-size: 16px; font-weight: bold;">
        Key Customer Insight
    </div>
    <div style="color: #879078; font-size: 26px; font-weight: bold; margin-top: 8px;">
        {high_value['net_monetary_contribution_pct']:.2f}%
    </div>
    <div style="color: #593B32; font-size: 14px;">
        High-value Frequent Active customers represent
        {high_value['customer_share_pct']:.2f}% of customers,
        contributing {high_value['net_monetary_contribution_pct']:.2f}%
        of total net customer value.
    </div>
</div>
""", unsafe_allow_html=True)
