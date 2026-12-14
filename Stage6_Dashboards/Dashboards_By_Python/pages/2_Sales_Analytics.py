
import streamlit as st
import pandas as pd
import plotly.express as px

from utils import (
    read_sql,
    format_currency,
    format_percentage,
    render_global_filters,
    build_global_filter_sql,
    render_metric_cards
)
# Page Configuration
st.set_page_config(
    page_title="Sales Analytics | Gift Galore",
    page_icon="📊",
    layout="wide"
)

# Page Styling
st.markdown("""
<style>
    .stApp {
        background-color: #F5EFE6 !important;
        color: #593B32 !important;
    }

    [data-testid="stAppViewContainer"],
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

# Page Header
st.title("Sales Analytics")
filters = render_global_filters()
st.markdown(
    "Explore sales performance, revenue patterns, "
    "transaction behavior, and merchandise trends."
)

st.markdown("---")

st.info("Sales Analytics – Detailed sales performance analysis.")

# Sales Performance KPIs


sales_kpi_filter_conditions, sales_kpi_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

sales_kpi_query = f"""
SELECT
    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.LineTotal ELSE 0
    END) AS GrossSales,

    SUM(CASE
        WHEN f.TransactionType IN ('Valid Sale', 'Cancellation')
        THEN f.LineTotal ELSE 0
    END) AS NetRevenue,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.InvoiceNo
    END) AS ValidInvoices,

    SUM(CASE
        WHEN f.TransactionType = 'Cancellation'
        THEN ABS(f.LineTotal) ELSE 0
    END) AS CancelledValue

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
  AND ({sales_kpi_filter_conditions})
"""

sales_kpi = read_sql(
    sales_kpi_query,
    sales_kpi_filter_params
).fillna(0).iloc[0]

gross_sales = sales_kpi["GrossSales"]
net_revenue = sales_kpi["NetRevenue"]
valid_invoices = sales_kpi["ValidInvoices"]
cancelled_value = sales_kpi["CancelledValue"]

aov = gross_sales / valid_invoices if valid_invoices else 0


st.subheader("Sales Performance Overview")

sales_metrics = [
    ("Gross Merchandise Sales", format_currency(gross_sales)),
    ("Net Merchandise Revenue", format_currency(net_revenue)),
    ("Valid Sales Invoices", f"{valid_invoices:,.0f}"),
    ("Average Order Value", format_currency(aov))
]

render_metric_cards(sales_metrics)


st.divider()

st.markdown("---")

# Monthly Sales Trend


monthly_sales_filter_conditions, monthly_sales_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

monthly_sales_query = f"""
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
  AND ({monthly_sales_filter_conditions})

GROUP BY d.YearMonth
ORDER BY d.YearMonth
"""

monthly_sales = read_sql(
    monthly_sales_query,
    monthly_sales_filter_params
)

monthly_sales["Month"] = pd.to_datetime(monthly_sales["Month"])

st.subheader("Monthly Sales Trend")

fig = px.line(
    monthly_sales,
    x="Month",
    y="Revenue",
    markers=True,
    labels={
        "Month": "Month",
        "Revenue": "Gross Sales Revenue (£)"
    }
)

fig.update_traces(
    line=dict(color="#B88746", width=3),
    marker=dict(color="#879078", size=7),
    hovertemplate="<b>%{x|%b %Y}</b><br>Revenue: £%{y:,.2f}<extra></extra>"
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
xaxis=dict(
    title="Month",
    showgrid=False,
    tickformat="%b %Y",
    dtick="M1",
    tickangle=-45
),
    yaxis=dict(
        title="Revenue (£)",
        gridcolor="#E8D8C3",
        tickprefix="£",
        separatethousands=True
    ),
    margin=dict(t=30, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

# Sales by Season


season_sales_filter_conditions, season_sales_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

season_sales_query = f"""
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
  AND ({season_sales_filter_conditions})

GROUP BY d.Season
ORDER BY Revenue DESC
"""

season_sales = read_sql(
    season_sales_query,
    season_sales_filter_params
)


st.subheader("Sales Performance by Season")

season_colors = {
    "Winter": "#B88746",
    "Spring": "#879078",
    "Summer": "#A86F68",
    "Autumn": "#593B32"
}

fig = px.bar(
    season_sales,
    x="Season",
    y="Revenue",
    color="Season",
    color_discrete_map=season_colors,
    text="Revenue",
    labels={
        "Season": "Season",
        "Revenue": "Gross Sales Revenue (£)"
    }
)

fig.update_traces(
    texttemplate="£%{y:,.0f}",
    textposition="outside",
    hovertemplate="<b>%{x}</b><br>Revenue: £%{y:,.2f}<extra></extra>"
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    showlegend=False,
    yaxis=dict(
        title="Revenue (£)",
        gridcolor="#E8D8C3",
        tickprefix="£"
    ),
    xaxis=dict(
        title="Season",
        showgrid=False
    ),
    margin=dict(t=40, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

# Transaction Performance Analysis


transaction_filter_conditions, transaction_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=True,
    include_customer_type=True
)

transaction_query = f"""
SELECT
    f.TransactionType,
    COUNT(DISTINCT f.InvoiceNo) AS InvoiceCount,
    SUM(f.LineTotal) AS TransactionValue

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

transaction_data = read_sql(
    transaction_query,
    transaction_filter_params
)


st.subheader("Transaction Performance Analysis")

transaction_colors = {
    "Valid Sale": "#879078",
    "Cancellation": "#A86F68",
    "Adjustment": "#B88746"
}

fig = px.bar(
    transaction_data,
    x="TransactionType",
    y="InvoiceCount",
    color="TransactionType",
    color_discrete_map=transaction_colors,
    text="InvoiceCount",
    labels={
        "TransactionType": "Transaction Type",
        "InvoiceCount": "Number of Invoices"
    }
)

fig.update_traces(
    texttemplate="%{y:,.0f}",
    textposition="outside",
    hovertemplate=(
        "<b>%{x}</b><br>"
        "Invoices: %{y:,.0f}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    showlegend=False,
    xaxis=dict(showgrid=False, title="Transaction Type"),
    yaxis=dict(
        title="Number of Invoices",
        gridcolor="#E8D8C3"
    ),
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

# Cancellation Analysis


cancellation_filter_conditions, cancellation_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

cancellation_query = f"""
SELECT
    SUM(CASE
        WHEN f.TransactionType = 'Cancellation'
        THEN ABS(f.LineTotal) ELSE 0
    END) AS CancelledRevenue,

    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.LineTotal ELSE 0
    END) AS GrossSales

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
  AND ({cancellation_filter_conditions})
"""

cancellation_data = read_sql(
    cancellation_query,
    cancellation_filter_params
).fillna(0).iloc[0]


cancelled_revenue = cancellation_data["CancelledRevenue"]
gross_sales = cancellation_data["GrossSales"]

cancellation_rate = (
    cancelled_revenue / gross_sales * 100
    if gross_sales else 0
)

st.subheader("Cancellation Analysis")

col1, col2 = st.columns(2)

with col1:
    st.metric(
        "Cancelled Revenue",
        format_currency(cancelled_revenue)
    )

with col2:
    st.metric(
        "Cancellation Value Rate",
        format_percentage(cancellation_rate)
    )

st.caption(
    "Cancellation Value Rate = Absolute cancellation value "
    "divided by gross valid merchandise sales."
)

st.markdown("---")

# Monthly Cancellation Trend


monthly_cancellation_filter_conditions, monthly_cancellation_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

monthly_cancellation_query = f"""
SELECT
    d.YearMonth AS Month,
    SUM(ABS(f.LineTotal)) AS CancelledRevenue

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
  AND f.TransactionType = 'Cancellation'
  AND ({monthly_cancellation_filter_conditions})

GROUP BY d.YearMonth
ORDER BY d.YearMonth
"""

monthly_cancellations = read_sql(
    monthly_cancellation_query,
    monthly_cancellation_filter_params
)


monthly_cancellations["Month"] = pd.to_datetime(
    monthly_cancellations["Month"]
)

st.subheader("Monthly Cancellation Trend")

fig = px.line(
    monthly_cancellations,
    x="Month",
    y="CancelledRevenue",
    markers=True,
    labels={
        "Month": "Month",
        "CancelledRevenue": "Cancelled Revenue (£)"
    }
)

fig.update_traces(
    line=dict(color="#A86F68", width=3),
    marker=dict(color="#B88746", size=7),
    hovertemplate=(
        "<b>%{x|%b %Y}</b><br>"
        "Cancelled Revenue: £%{y:,.2f}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    xaxis=dict(
        title="Month",
        showgrid=False,
        tickformat="%b %Y",
        dtick="M1",
        tickangle=-45
    ),
    yaxis=dict(
        title="Cancelled Revenue (£)",
        gridcolor="#E8D8C3",
        tickprefix="£"
    ),
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

# Revenue by Transaction Type


transaction_revenue_filter_conditions, transaction_revenue_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=True,
    include_customer_type=True
)

transaction_revenue_query = f"""
SELECT
    f.TransactionType,
    SUM(ABS(f.LineTotal)) AS TransactionValue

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
  AND ({transaction_revenue_filter_conditions})

GROUP BY f.TransactionType
"""

transaction_revenue = read_sql(
    transaction_revenue_query,
    transaction_revenue_filter_params
)


st.subheader("Revenue by Transaction Type")

revenue_colors = {
    "Valid Sale": "#879078",
    "Cancellation": "#A86F68",
    "Adjustment": "#B88746"
}

fig = px.bar(
    transaction_revenue,
    x="TransactionType",
    y="TransactionValue",
    color="TransactionType",
    color_discrete_map=revenue_colors,
    text="TransactionValue",
    labels={
        "TransactionType": "Transaction Type",
        "TransactionValue": "Transaction Value (£)"
    }
)

fig.update_traces(
    texttemplate="£%{y:,.0f}",
    textposition="outside",
    hovertemplate=(
        "<b>%{x}</b><br>"
        "Value: £%{y:,.2f}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    showlegend=False,
    xaxis=dict(
        title="Transaction Type",
        showgrid=False
    ),
    yaxis=dict(
        title="Transaction Value (£)",
        tickprefix="£",
        gridcolor="#E8D8C3"
    ),
    margin=dict(t=40, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Cancellation values are displayed as absolute amounts "
    "for comparison. Adjustments are retained as a separate "
    "transaction category."
)

st.markdown("---")

# Month-over-Month Sales Growth


mom_filter_conditions, mom_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

mom_query = f"""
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
  AND ({mom_filter_conditions})

GROUP BY d.YearMonth
ORDER BY d.YearMonth
"""

mom_data = read_sql(
    mom_query,
    mom_filter_params
)


mom_data["Month"] = pd.to_datetime(mom_data["Month"])


mom_data["GrowthPct"] = (
    mom_data["Revenue"].pct_change() * 100
)

mom_data = mom_data.dropna(subset=["GrowthPct"])

st.subheader("Month-over-Month Sales Growth")

fig = px.bar(
    mom_data,
    x="Month",
    y="GrowthPct",
    color="GrowthPct",
    color_continuous_scale=["#A86F68", "#F5EFE6", "#879078"],
    labels={
        "Month": "Month",
        "GrowthPct": "Monthly Growth (%)"
    }
)

fig.update_traces(
    hovertemplate=(
        "<b>%{x|%b %Y}</b><br>"
        "Growth: %{y:.2f}%<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    xaxis=dict(
        title="Month",
        showgrid=False,
        tickformat="%b %Y",
        dtick="M1",
        tickangle=-45
    ),
    yaxis=dict(
        title="Growth (%)",
        ticksuffix="%",
        gridcolor="#E8D8C3",
        zeroline=True,
        zerolinecolor="#593B32"
    ),
    coloraxis_showscale=False,
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Month-over-Month Growth measures the percentage change "
    "in gross valid merchandise sales compared with the previous month. "
    "The first month is excluded because no previous month is available."
)

st.markdown("---")


# Top 10 Best-Selling Products

top_products_filter_conditions, top_products_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

top_products_query = f"""
SELECT
    p.ProductKey,
    p.Description AS Product,
    SUM(f.LineTotal) AS Revenue
FROM Fact_Sales f
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey
WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType = 'Valid Sale'
  AND ({top_products_filter_conditions})
GROUP BY p.ProductKey, p.Description
ORDER BY Revenue DESC
LIMIT 10
"""

top_products_data = read_sql(
    top_products_query,
    top_products_filter_params
)
st.subheader("Top 10 Best-Selling Products")

fig = px.bar(
    top_products_data.sort_values("Revenue"),
    x="Revenue",
    y="Product",
    orientation="h",
    color="Revenue",
    color_continuous_scale=["#E8D8C3", "#B88746", "#593B32"],
    labels={
        "Revenue": "Sales Revenue (£)",
        "Product": "Product"
    }
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    xaxis=dict(
        title="Sales Revenue (£)",
        showgrid=True,
        gridcolor="#E8D8C3"
    ),
    yaxis=dict(
        title="Product",
        showgrid=False
    ),
    coloraxis_showscale=False,
    margin=dict(t=35, b=30, l=20, r=20)
)

fig.update_traces(
    hovertemplate=(
        "<b>%{y}</b><br>"
        "Revenue: £%{x:,.2f}<extra></extra>"
    )
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Top 10 products ranked by gross valid merchandise sales "
    "within the approved analysis window. Cancellations and adjustments are excluded."
)

st.markdown("---")


# Sales Revenue by Product Category

category_filter_conditions, category_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

category_revenue_query = f"""
SELECT
    p.ProductCategory AS Category,
    SUM(f.LineTotal) AS Revenue
FROM Fact_Sales f
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey
WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType = 'Valid Sale'
  AND ({category_filter_conditions})
GROUP BY p.ProductCategory
ORDER BY Revenue DESC
"""

category_revenue_data = read_sql(
    category_revenue_query,
    category_filter_params
)

st.subheader("Sales Revenue by Product Category")

fig = px.pie(
    category_revenue_data,
    names="Category",
    values="Revenue",
    hole=0.45,
    color_discrete_sequence=[
        "#B88746",
        "#879078",
        "#A86F68",
        "#593B32",
        "#D8BFA0"
    ]
)

fig.update_traces(
    textposition="inside",
    textinfo="percent+label",
    hovertemplate=(
        "<b>%{label}</b><br>"
        "Revenue: £%{value:,.2f}<br>"
        "Share: %{percent}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    showlegend=True,
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Revenue contribution by product category, based on valid "
    "merchandise sales within the approved analysis window."
)

st.markdown("---")


# Monthly Average Order Value Trend

aov_filter_conditions, aov_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

monthly_aov_query = f"""
SELECT
    d.YearMonth AS Month,
    SUM(f.LineTotal) * 1.0 / COUNT(DISTINCT f.InvoiceNo) AS AOV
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
  AND ({aov_filter_conditions})
GROUP BY d.YearMonth
ORDER BY d.YearMonth
"""

monthly_aov_data = read_sql(
    monthly_aov_query,
    aov_filter_params
)

monthly_aov_data["Month"] = pd.to_datetime(monthly_aov_data["Month"])
st.subheader("Monthly Average Order Value (AOV)")

fig = px.line(
    monthly_aov_data,
    x="Month",
    y="AOV",
    markers=True,
    color_discrete_sequence=["#B88746"],
    labels={
        "Month": "Month",
        "AOV": "Average Order Value (£)"
    }
)

fig.update_traces(
    line=dict(width=3),
    marker=dict(size=8, color="#879078"),
    hovertemplate=(
        "<b>%{x|%b %Y}</b><br>"
        "Average Order Value: £%{y:,.2f}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    xaxis=dict(
        title="Month",
        showgrid=False,
        tickformat="%b %Y",
        dtick="M1",
        tickangle=-45
    ),
    yaxis=dict(
        title="Average Order Value (£)",
        gridcolor="#E8D8C3"
    ),
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Monthly AOV is calculated as gross valid merchandise sales "
    "divided by the number of distinct valid sales invoices in each month."
)

st.markdown("---")


# Monthly Sales Quantity Trend

quantity_filter_conditions, quantity_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

monthly_quantity_query = f"""
SELECT
    d.YearMonth AS Month,
    SUM(f.Quantity) AS UnitsSold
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
AND f.Quantity > 0
AND ({quantity_filter_conditions})
GROUP BY d.YearMonth
ORDER BY d.YearMonth
"""

monthly_quantity_data = read_sql(
    monthly_quantity_query,
    quantity_filter_params
)

monthly_quantity_data["Month"] = pd.to_datetime(
    monthly_quantity_data["Month"]
)

st.subheader("Monthly Sales Quantity Trend")

fig = px.bar(
    monthly_quantity_data,
    x="Month",
    y="UnitsSold",
    color_discrete_sequence=["#879078"],
    labels={
        "Month": "Month",
        "UnitsSold": "Units Sold"
    }
)

fig.update_traces(
    hovertemplate=(
        "<b>%{x|%b %Y}</b><br>"
        "Units Sold: %{y:,.0f}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    xaxis=dict(
        title="Month",
        showgrid=False,
        tickformat="%b %Y",
        dtick="M1",
        tickangle=-45
    ),
    yaxis=dict(
        title="Units Sold",
        gridcolor="#E8D8C3"
    ),
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Monthly units sold are calculated from positive valid merchandise "
    "sales only. Cancellations and adjustments are excluded."
)

st.markdown("---")


# Sales Performance by Day of Week

weekday_filter_conditions, weekday_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

weekday_sales_query = f"""
SELECT
    d.DayName AS Day,
    SUM(f.LineTotal) AS Revenue,
    SUM(f.Quantity) AS UnitsSold,
    COUNT(DISTINCT f.InvoiceNo) AS ValidInvoices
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
  AND ({weekday_filter_conditions})
GROUP BY d.DayName
ORDER BY
    CASE d.DayName
        WHEN 'Monday' THEN 1
        WHEN 'Tuesday' THEN 2
        WHEN 'Wednesday' THEN 3
        WHEN 'Thursday' THEN 4
        WHEN 'Friday' THEN 5
        WHEN 'Saturday' THEN 6
        WHEN 'Sunday' THEN 7
    END
"""

weekday_sales_data = read_sql(
    weekday_sales_query,
    weekday_filter_params
)

st.subheader("Sales Performance by Day of Week")

fig = px.bar(
    weekday_sales_data,
    x="Day",
    y="Revenue",
    color_discrete_sequence=["#B88746"],
    labels={
        "Day": "Day of Week",
        "Revenue": "Sales Revenue (£)"
    }
)

fig.update_traces(
    hovertemplate=(
        "<b>%{x}</b><br>"
        "Revenue: £%{y:,.2f}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    xaxis=dict(
        title="Day of Week",
        showgrid=False,
        categoryorder="array",
        categoryarray=[
            "Monday", "Tuesday", "Wednesday",
            "Thursday", "Friday", "Saturday", "Sunday"
        ]
    ),
    yaxis=dict(
        title="Sales Revenue (£)",
        gridcolor="#E8D8C3"
    ),
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Daily sales revenue is based on valid merchandise sales "
    "within the approved analysis window."
)

st.markdown("---")

