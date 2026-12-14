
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

st.set_page_config(
    page_title="Customer Analytics | Gift Galore",
    page_icon="👥",
    layout="wide"
)

# Page Styling
st.markdown("""
<style>
    .stApp {
        background-color: #F5EFE6;
        color: #593B32;
    }

    h1, h2, h3 {
        color: #593B32 !important;
    }

    p, label, span {
        color: #593B32;
    }

    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E8D8C3;
        padding: 15px;
        border-radius: 10px;
    }
</style>
""", unsafe_allow_html=True)

# Page Header
st.title("Customer Analytics")
filters = render_global_filters()

st.markdown(
    "Understand customer behavior, purchasing patterns, "
    "customer value, and loyalty."
)

st.markdown("---")

st.info(
    "Customer Analytics – Explore customer performance "
    "and segmentation insights."
)
st.caption(
    "Global filters dynamically update customer performance, "
    "top customer rankings, and repeat-purchase analysis. "
    "RFM segmentation and related customer profiles remain based "
    "on the original full-window Stage 5 analysis."
)


# Customer Performance Overview

customer_overview_filter_conditions, customer_overview_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

customer_overview_query = f"""
WITH CustomerOrders AS (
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
      AND ({customer_overview_filter_conditions})
    GROUP BY f.CustomerKey
)

SELECT
    COUNT(*) AS RegisteredCustomers,
    COALESCE(SUM(CASE WHEN InvoiceCount >= 2 THEN 1 ELSE 0 END), 0) AS RepeatCustomers,
    COALESCE(AVG(InvoiceCount * 1.0), 0) AS AvgInvoices
FROM CustomerOrders
"""

customer_overview = read_sql(
    customer_overview_query,
    customer_overview_filter_params
)

total_customers = int(
    customer_overview.iloc[0]["RegisteredCustomers"] or 0
)
repeat_customers = int(
    customer_overview.iloc[0]["RepeatCustomers"] or 0
)
repeat_rate = (repeat_customers / total_customers * 100) if total_customers else 0
avg_invoices = float(
    customer_overview.iloc[0]["AvgInvoices"] or 0
)

st.subheader("Customer Performance Overview")

customer_metrics = [
    ("Eligible Registered Customers", f"{total_customers:,}"),
    ("Repeat Customers", f"{repeat_customers:,}"),
    ("Customer Repeat Rate", format_percentage(repeat_rate)),
    ("Avg. Invoices per Customer", f"{avg_invoices:.2f}")
]

render_metric_cards(customer_metrics)

st.divider()

# Registered vs Unidentified Customer Comparison

identification_filter_conditions, identification_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

identification_query = f"""
SELECT
    CASE
        WHEN f.CustomerKey = -1 THEN 'Unidentified Customers'
        ELSE 'Registered Customers'
    END AS CustomerType,

    SUM(
        CASE
            WHEN f.TransactionType = 'Valid Sale'
            THEN f.LineTotal ELSE 0
        END
    ) AS GrossSales,

    SUM(
        CASE
            WHEN f.TransactionType IN ('Valid Sale', 'Cancellation')
            THEN f.LineTotal ELSE 0
        END
    ) AS NetRevenue,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.InvoiceNo
    END) AS ValidInvoices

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
  AND ({identification_filter_conditions})

GROUP BY
    CASE
        WHEN f.CustomerKey = -1 THEN 'Unidentified Customers'
        ELSE 'Registered Customers'
    END

ORDER BY CustomerType
"""

identification_data = read_sql(
    identification_query,
    identification_filter_params
).fillna(0)

identification_data["AOV"] = (
    identification_data["GrossSales"]
    / identification_data["ValidInvoices"].replace(0, pd.NA)
).fillna(0)

st.subheader("Registered vs Unidentified Customers")

col1, col2 = st.columns(2)

with col1:
    fig = px.bar(
        identification_data,
        x="CustomerType",
        y="AOV",
        color="CustomerType",
        color_discrete_map={
            "Registered Customers": "#879078",
            "Unidentified Customers": "#B88746"
        },
        text="AOV",
        labels={
            "CustomerType": "Customer Identification",
            "AOV": "Average Order Value (£)"
        }
    )

    fig.update_traces(
        texttemplate="£%{y:,.2f}",
        textposition="outside",
        hovertemplate=(
            "<b>%{x}</b><br>"
            "Average Order Value: £%{y:,.2f}"
            "<extra></extra>"
        )
    )

    fig.update_layout(
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Arial", size=13, color="#593B32"),
        xaxis=dict(title="Customer Identification", showgrid=False),
        yaxis=dict(
            title="Average Order Value (£)",
            gridcolor="#E8D8C3",
            tickprefix="£"
        ),
        showlegend=False,
        margin=dict(t=40, b=40, l=20, r=20)
    )

    st.plotly_chart(fig, use_container_width=True)

with col2:
    fig = px.bar(
        identification_data,
        x="CustomerType",
        y="NetRevenue",
        color="CustomerType",
        color_discrete_map={
            "Registered Customers": "#879078",
            "Unidentified Customers": "#B88746"
        },
        text="NetRevenue",
        labels={
            "CustomerType": "Customer Identification",
            "NetRevenue": "Net Merchandise Revenue (£)"
        }
    )

    fig.update_traces(
        texttemplate="£%{y:,.0f}",
        textposition="outside",
        hovertemplate=(
            "<b>%{x}</b><br>"
            "Net Merchandise Revenue: £%{y:,.2f}"
            "<extra></extra>"
        )
    )

    fig.update_layout(
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Arial", size=13, color="#593B32"),
        xaxis=dict(title="Customer Identification", showgrid=False),
        yaxis=dict(
            title="Net Merchandise Revenue (£)",
            gridcolor="#E8D8C3",
            tickprefix="£",
            separatethousands=True
        ),
        showlegend=False,
        margin=dict(t=40, b=40, l=20, r=20)
    )

    st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Registered customers are identified through their customer records, "
    "while unidentified transactions use the unknown customer key. "
    "AOV is calculated using valid merchandise sales only. "
    "Net Merchandise Revenue includes valid sales and cancellations. "
    "Both customer groups remain visible regardless of the Customer Type filter."
)

st.markdown("---")


# Customer Segmentation Analysis

segment_data = pd.read_csv(
    BASE_DIR / "reports" / "customer_cluster_profile.csv"
)

st.subheader("Customer Segmentation Analysis")


fig = px.pie(
    segment_data,
    names="cluster_name",
    values="customers",
    hole=0.45,
    color_discrete_sequence=[
        "#879078",
        "#B88746",
        "#A86F68"
    ]
)

fig.update_traces(
    textposition="inside",
    textinfo="percent+label",
    hovertemplate=(
        "<b>%{label}</b><br>"
        "Customers: %{value:,.0f}<br>"
        "Share: %{percent}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Customer segments are based on the approved Stage 5 "
    "RFM K-Means clustering results."
)

st.markdown("---")


# Customer Segment Performance

st.subheader("Customer Segment Performance")

segment_metrics = segment_data[
    [
        "cluster_name",
        "frequency_median",
        "monetary_median",
        "recency_median"
    ]
].copy()

segment_metrics = segment_metrics.rename(
    columns={
        "cluster_name": "Customer Segment",
        "frequency_median": "Median Invoices",
        "monetary_median": "Median Net Value (£)",
        "recency_median": "Median Recency (Days)"
    }
)

st.dataframe(
    segment_metrics,
    use_container_width=True,
    hide_index=True
)

st.caption(
    "Segment performance is based on median RFM values from "
    "the approved Stage 5 customer clustering analysis."
)

st.markdown("---")


# Top 10 Customers by Net Revenue

top_customers_filter_conditions, top_customers_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

top_customers_query = f"""
SELECT
    c.CustomerID AS Customer,
    SUM(f.LineTotal) AS NetRevenue,
    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale' THEN f.InvoiceNo
    END) AS ValidInvoices
FROM Fact_Sales f
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND f.CustomerKey != -1
  AND ({top_customers_filter_conditions})
GROUP BY c.CustomerID
ORDER BY NetRevenue DESC
LIMIT 10
"""

top_customers_data = read_sql(
    top_customers_query,
    top_customers_filter_params
)

st.subheader("Top 10 Customers by Net Revenue")

fig = px.bar(
    top_customers_data.sort_values("NetRevenue"),
    x="NetRevenue",
    y="Customer",
    orientation="h",
    color_discrete_sequence=["#B88746"],
    labels={
        "NetRevenue": "Net Revenue (£)",
        "Customer": "Customer ID"
    },
    hover_data=["ValidInvoices"]
)

fig.update_traces(
    hovertemplate=(
        "<b>Customer: %{y}</b><br>"
        "Net Revenue: £%{x:,.2f}<br>"
        "<extra></extra>"
    )
)


fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(
        family="Arial",
        size=13,
        color="#593B32"
    ),
    height=550,
    xaxis=dict(
        title=dict(text="Net Revenue (£)", font=dict(size=14)),
        tickfont=dict(size=12),
        gridcolor="#E8D8C3"
    ),
    yaxis=dict(
        title=dict(text="Customer ID", font=dict(size=14)),
        tickfont=dict(size=11),
        showgrid=False,
        automargin=True
    ),
    margin=dict(t=40, b=50, l=100, r=30)
)

fig.update_xaxes(
    tickfont=dict(size=13, color="#593B32"),
    title_font=dict(size=15, color="#593B32")
)

fig.update_yaxes(
    tickfont=dict(size=13, color="#593B32"),
    title_font=dict(size=15, color="#593B32")
)
fig.update_yaxes(
    type="category",
    categoryorder="total ascending"
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Top registered customers ranked by net merchandise revenue "
    "within the approved analysis window. Valid sales and cancellations "
    "are included; adjustments and unidentified customers are excluded."
)

st.markdown("---")



# One-time vs Repeat Customers Analysis

customer_type_filter_conditions, customer_type_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

customer_type_query = f"""
WITH CustomerOrders AS (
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
      AND ({customer_type_filter_conditions})
    GROUP BY f.CustomerKey
)

SELECT
    CASE
        WHEN InvoiceCount >= 2 THEN 'Repeat Customers'
        ELSE 'One-time Customers'
    END AS CustomerType,
    COUNT(*) AS CustomerCount
FROM CustomerOrders
GROUP BY CustomerType
"""

customer_type_data = read_sql(
    customer_type_query,
    customer_type_filter_params
)

st.subheader("One-time vs Repeat Customers")

fig = px.pie(
    customer_type_data,
    names="CustomerType",
    values="CustomerCount",
    hole=0.45,
    color="CustomerType",
    color_discrete_map={
        "Repeat Customers": "#879078",
        "One-time Customers": "#B88746"
    }
)

fig.update_traces(
    textposition="inside",
    textinfo="percent+label",
    hovertemplate=(
        "<b>%{label}</b><br>"
        "Customers: %{value:,.0f}<br>"
        "Share: %{percent}<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(color="#593B32"),
    margin=dict(t=35, b=30, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Customers are classified as Repeat Customers if they made "
    "two or more valid merchandise purchases, and One-time Customers "
    "if they made exactly one, during the analysis window."
)

st.markdown("---")


# Customer Revenue Contribution by Segment

st.subheader("Customer Revenue Contribution by Segment")

revenue_contribution = segment_data[
    ["cluster_name", "net_monetary_contribution_pct"]
].copy()

revenue_contribution = revenue_contribution.sort_values(
    "net_monetary_contribution_pct",
    ascending=True
)

fig = px.bar(
    revenue_contribution,
    x="net_monetary_contribution_pct",
    y="cluster_name",
    orientation="h",
    color="cluster_name",
    color_discrete_sequence=[
        "#879078",
        "#B88746",
        "#A86F68"
    ],
    labels={
        "cluster_name": "Customer Segment",
        "net_monetary_contribution_pct": "Revenue Contribution (%)"
    }
)

fig.update_traces(
    hovertemplate=(
        "<b>%{y}</b><br>"
        "Revenue Contribution: %{x:.2f}%"
        "<extra></extra>"
    )
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(
        family="Arial",
        size=13,
        color="#593B32"
    ),
    xaxis=dict(
        title="Revenue Contribution (%)",
        ticksuffix="%",
        gridcolor="#E8D8C3"
    ),
    yaxis=dict(
        title="Customer Segment",
        showgrid=False,
        automargin=True
    ),
    showlegend=False,
    height=450,
    margin=dict(t=35, b=40, l=20, r=30)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Revenue contribution represents each RFM segment's share "
    "of total net customer monetary value, based on Stage 5 results."
)

st.markdown("---")

# Customer Analytics KPIs

st.subheader("Customer Analytics KPIs")

basket_data = pd.read_csv(
    BASE_DIR / "reports" / "customer_segment_assignments.csv"
)

# K6 - Registered Customer Net Spend

st.subheader("Registered Customer Net Spend (K6)")

customer_net_spend = basket_data["MonetaryNetGBP"]

k6_metrics = [
    ("Median Net Spend", f"£{customer_net_spend.quantile(0.50, interpolation='linear'):,.2f}"),
    ("95th Percentile", f"£{customer_net_spend.quantile(0.95, interpolation='linear'):,.2f}"),
    ("99th Percentile", f"£{customer_net_spend.quantile(0.99, interpolation='linear'):,.2f}")
]

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Median Net Spend", k6_metrics[0][1])

with col2:
    st.metric("95th Percentile", k6_metrics[1][1])

with col3:
    st.metric("99th Percentile", k6_metrics[2][1])

st.caption(
    "Customer net spend is calculated from signed merchandise "
    "Valid Sale and Cancellation values for 4,293 eligible "
    "registered customers. Results are based on the full-window "
    "Stage 5 analysis."
)

st.divider()

# K7 - Non-return Rate

st.subheader("Customer Non-return Rate (K7)")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Non-return Rate", "43.69%")

with col2:
    st.metric("Non-return Customers", "1,448")

with col3:
    st.metric("Eligible Cohort", "3,314")

st.caption(
    "Non-return rate represents the percentage of eligible "
    "registered customers active during December–August who "
    "made no valid merchandise purchase during September–November. "
    "Results are based on the original Stage 5 cohort."
)

st.divider()


# K8 - Average Basket Size

st.subheader("Average Basket Size (K8)")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Average Basket Size", "26.00 SKUs")

with col2:
    st.metric("Median Basket Size", "15 SKUs")

with col3:
    st.metric("Invoices with 5 SKUs or Less", "21.99%")

with col4:
    st.metric("Single-SKU Invoices", "7.61%")

st.caption(
    "Basket size is measured by the number of distinct "
    "canonical SKUs per valid merchandise invoice. "
    "Results are based on 18,957 valid merchandise invoices "
    "from the full-window Stage 5 analysis."
)

st.divider()


# Product Category Breadth by Customer Segment

st.subheader("Product Category Breadth by Customer Segment")

category_breadth = (
    basket_data.groupby("cluster_name", as_index=False)
    .agg(
        AverageCategories=("CategoryBreadth", "mean")
    )
)

fig = px.bar(
    category_breadth,
    x="cluster_name",
    y="AverageCategories",
    color="cluster_name",
    color_discrete_sequence=[
        "#879078",
        "#B88746",
        "#A86F68"
    ],
    labels={
        "cluster_name": "Customer Segment",
        "AverageCategories": "Average Number of Categories"
    }
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(family="Arial", size=13, color="#593B32"),
    xaxis=dict(title="Customer Segment", showgrid=False, tickangle=-15),
    yaxis=dict(
        title="Average Number of Categories",
        gridcolor="#E8D8C3"
    ),
    showlegend=False,
    margin=dict(t=35, b=60, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Category breadth represents the number of distinct product "
    "categories purchased by each customer."
)

st.markdown("---")


# Customer Spending Distribution by Segment

st.subheader("Customer Spending Distribution by Segment")

spending_data = basket_data.copy()

fig = px.box(
    spending_data,
    x="cluster_name",
    y="MonetaryNetGBP",
    color="cluster_name",
    color_discrete_sequence=[
        "#879078",
        "#B88746",
        "#A86F68"
    ],
    labels={
        "cluster_name": "Customer Segment",
        "MonetaryNetGBP": "Net Customer Spending (£)"
    },
    points=False
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(family="Arial", size=13, color="#593B32"),
    xaxis=dict(
        title="Customer Segment",
        showgrid=False,
        tickangle=-15
    ),
    yaxis=dict(
        title="Net Customer Spending (£)",
        gridcolor="#E8D8C3",
        tickprefix="£",
        separatethousands=True
    ),
    showlegend=False,
    margin=dict(t=35, b=60, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Box plots compare customer spending distributions across RFM "
    "segments. Extreme values are retained and may affect the scale."
)

st.markdown("---")


# Customer Activity by Segment

st.subheader("Customer Activity by Segment")

activity_data = (
    basket_data.groupby("cluster_name", as_index=False)
    .agg(
        AverageActiveMonths=("ActiveMonths", "mean")
    )
)

fig = px.bar(
    activity_data,
    x="cluster_name",
    y="AverageActiveMonths",
    color="cluster_name",
    color_discrete_sequence=[
        "#879078",
        "#B88746",
        "#A86F68"
    ],
    text="AverageActiveMonths",
    labels={
        "cluster_name": "Customer Segment",
        "AverageActiveMonths": "Average Active Months"
    }
)

fig.update_traces(
    texttemplate="%{y:.2f} months",
    textposition="outside"
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(family="Arial", size=13, color="#593B32"),
    xaxis=dict(
        title="Customer Segment",
        showgrid=False,
        tickangle=-15
    ),
    yaxis=dict(
        title="Average Active Months",
        gridcolor="#E8D8C3"
    ),
    showlegend=False,
    margin=dict(t=45, b=60, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Average active months measures the average number of distinct "
    "months in which customers made valid purchases."
)

st.markdown("---")


# Customer Cancellation Behavior by Segment

st.subheader("Median Cancellation-to-Sales Invoice Ratio by Segment")

cancellation_data = (
    basket_data.groupby("cluster_name", as_index=False)
    .agg(
        MedianCancellationRate=(
            "CancellationInvoiceRatePct", "median"
        )
    )
)

fig = px.bar(
    cancellation_data,
    x="cluster_name",
    y="MedianCancellationRate",
    color="cluster_name",
    color_discrete_sequence=[
        "#879078",
        "#B88746",
        "#A86F68"
    ],
    text="MedianCancellationRate",
    labels={
        "cluster_name": "Customer Segment",
        "MedianCancellationRate": "Median Cancellation Rate (%)"
    }
)

fig.update_traces(
    texttemplate="%{y:.2f}%",
    textposition="outside"
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(family="Arial", size=13, color="#593B32"),
    xaxis=dict(
        title="Customer Segment",
        showgrid=False,
        tickangle=-15
    ),
    yaxis=dict(
        title="Median Cancellation Rate (%)",
        gridcolor="#E8D8C3",
        ticksuffix="%"
    ),
    showlegend=False,
    margin=dict(t=45, b=60, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Median number of cancellation invoices relative to valid sales "
    "invoices, expressed as a percentage. Values may exceed 100% "
    "when cancellation invoices outnumber valid sales invoices."
)

st.markdown("---")


# Average Customer Cancellation Rate by Segment

st.subheader("Average Cancellation-to-Sales Invoice Ratio by Segment")

avg_cancellation = (
    basket_data.groupby("cluster_name", as_index=False)
    .agg(
        AverageCancellationRate=(
            "CancellationInvoiceRatePct", "mean"
        )
    )
)

fig = px.bar(
    avg_cancellation,
    x="cluster_name",
    y="AverageCancellationRate",
    color="cluster_name",
    color_discrete_sequence=[
        "#879078",
        "#B88746",
        "#A86F68"
    ],
    text="AverageCancellationRate",
    labels={
        "cluster_name": "Customer Segment",
        "AverageCancellationRate": "Average Cancellation Rate (%)"
    }
)

fig.update_traces(
    texttemplate="%{y:.2f}%",
    textposition="outside"
)

fig.update_layout(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(family="Arial", size=13, color="#593B32"),
    xaxis=dict(title="Customer Segment", showgrid=False, tickangle=-15),
    yaxis=dict(
        title="Average Cancellation Rate (%)",
        gridcolor="#E8D8C3",
        ticksuffix="%"
    ),
    showlegend=False,
    margin=dict(t=45, b=60, l=20, r=20)
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Average customer-level ratio of cancellation invoices to valid "
    "sales invoices, expressed as a percentage. Values may exceed "
    "100% when cancellation invoices outnumber valid sales invoices."
)

st.markdown("---")
