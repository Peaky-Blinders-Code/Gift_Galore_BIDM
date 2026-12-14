
import streamlit as st
import pandas as pd
import plotly.express as px

from utils import (
    read_sql,
    format_currency,
    render_global_filters,
    build_global_filter_sql,
    render_metric_cards
)

st.set_page_config(
    page_title="Product & Basket Analytics | Gift Galore",
    page_icon="🛍️",
    layout="wide"
)

# Page Styling
st.markdown("""
<style>
    .stApp {
        background-color: #F5EFE6;
        color: #593B32;
    }

    h1, h2, h3, p, label {
        color: #593B32 !important;
    }

    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E8D8C3;
        padding: 15px;
        border-radius: 12px;
    }
</style>
""", unsafe_allow_html=True)

# Page Header
st.title("Product & Basket Analytics")
st.markdown(
    "Explore product performance, merchandise categories, "
    "and customer purchasing basket behavior."
)

st.markdown("---")

st.info(
    "Product & Basket Analytics – Analyze product sales, "
    "category performance, and basket composition."
)

st.markdown("---")


# Product Performance Overview

st.header("Product Performance Overview")

filters = render_global_filters()

product_filter_sql, product_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

product_kpi_query = f"""
SELECT
    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.ProductKey END) AS ProductsSold,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.InvoiceNo END) AS ValidInvoices,

    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.LineTotal ELSE 0 END) AS GrossRevenue,

    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.Quantity ELSE 0 END) AS UnitsSold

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
  AND ({product_filter_sql})
"""

product_kpi = read_sql(
    product_kpi_query,
    product_filter_params
)

products_sold = int(product_kpi.iloc[0]["ProductsSold"] or 0)
valid_invoices = int(product_kpi.iloc[0]["ValidInvoices"] or 0)
gross_revenue = float(product_kpi.iloc[0]["GrossRevenue"] or 0)
units_sold = int(product_kpi.iloc[0]["UnitsSold"] or 0)

product_metrics = [
    ("Products Sold", f"{products_sold:,}"),
    ("Valid Sales Invoices", f"{valid_invoices:,}"),
    ("Gross Merchandise Revenue", format_currency(gross_revenue)),
    ("Units Sold", f"{units_sold:,}")
]

render_metric_cards(product_metrics)

st.divider()

# Product Category Performance

st.header("Product Category Performance")

category_filter_sql, category_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

category_query = f"""
SELECT
    p.ProductCategory AS Category,

    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.LineTotal ELSE 0 END) AS Revenue,

    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.Quantity ELSE 0 END) AS UnitsSold,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.ProductKey END) AS ProductsCount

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
  AND ({category_filter_sql})

GROUP BY p.ProductCategory
ORDER BY Revenue DESC
"""

category_data = read_sql(
    category_query,
    category_filter_params
)

fig = px.bar(
    category_data,
    x="Category",
    y="Revenue",
    color="Revenue",
    color_continuous_scale=["#E8D8C3", "#B88746"],
    title="Gross Revenue by Product Category",
    labels={
        "Category": "Product Category",
        "Revenue": "Gross Revenue (£)"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")


# Top 10 Best-Selling Products

st.header("Top 10 Best-Selling Products")

top_products_filter_sql, top_products_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

top_products_query = f"""
SELECT
    p.StockCode AS ProductCode,
    p.Description AS Product,
    SUM(f.LineTotal) AS Revenue,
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
  AND ({top_products_filter_sql})

GROUP BY p.StockCode, p.Description
ORDER BY Revenue DESC
LIMIT 10
"""

top_products = read_sql(
    top_products_query,
    top_products_filter_params
)
fig = px.bar(
    top_products.sort_values("Revenue"),
    x="Revenue",
    y="Product",
    orientation="h",
    text="Revenue",
    title="Top 10 Products by Gross Revenue",
    color="Revenue",
    color_continuous_scale=["#E8D8C3", "#B88746"],
    hover_data=["ProductCode", "UnitsSold"],
    labels={
        "Revenue": "Gross Revenue (£)",
        "Product": "Product Description"
    }
)

fig.update_traces(texttemplate="£%{x:,.0f}", textposition="outside")

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    yaxis_title="",
    xaxis_title="Gross Revenue (£)"
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")


# Top 10 Products by Quantity Sold

st.header("Top 10 Products by Quantity Sold")

quantity_filter_sql, quantity_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

quantity_query = f"""
SELECT
    p.StockCode AS ProductCode,
    p.Description AS Product,
    SUM(f.Quantity) AS UnitsSold,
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
  AND ({quantity_filter_sql})

GROUP BY p.StockCode, p.Description
ORDER BY UnitsSold DESC
LIMIT 10
"""

quantity_data = read_sql(
    quantity_query,
    quantity_filter_params
)
fig = px.bar(
    quantity_data.sort_values("UnitsSold"),
    x="UnitsSold",
    y="Product",
    orientation="h",
    text="UnitsSold",
    title="Top 10 Products by Units Sold",
    color="UnitsSold",
    color_continuous_scale=["#E8D8C3", "#879078"],
    hover_data=["ProductCode", "Revenue"],
    labels={
        "UnitsSold": "Units Sold",
        "Product": "Product Description"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    yaxis_title="",
    xaxis_title="Units Sold"
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")


# Basket Size Distribution

st.header("Basket Size Distribution")

basket_filter_sql, basket_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

basket_query = f"""
SELECT
    f.InvoiceNo,
    COUNT(DISTINCT f.ProductKey) AS DistinctProducts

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
  AND ({basket_filter_sql})

GROUP BY f.InvoiceNo
"""

basket_data = read_sql(
    basket_query,
    basket_filter_params
)

fig = px.histogram(
    basket_data,
    x="DistinctProducts",
    nbins=30,
    title="Distribution of Basket Size",
    labels={
        "DistinctProducts": "Number of Distinct Products per Invoice",
        "count": "Number of Invoices"
    },
    color_discrete_sequence=["#B88746"]
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    xaxis_title="Distinct Products per Invoice",
    yaxis_title="Number of Invoices",
    showlegend=False
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")


# Basket Size Overview

st.header("Basket Size Overview")

basket_kpis_filter_sql, basket_kpis_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

basket_kpis_query = f"""
WITH InvoiceBaskets AS (
    SELECT
        f.InvoiceNo,
        COUNT(DISTINCT f.ProductKey) AS BasketSize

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
      AND ({basket_kpis_filter_sql})

    GROUP BY f.InvoiceNo
)

SELECT
    COUNT(*) AS TotalInvoices,
    AVG(BasketSize) AS AverageBasketSize,
    SUM(CASE WHEN BasketSize <= 5 THEN 1 ELSE 0 END) AS SmallBaskets,
    SUM(CASE WHEN BasketSize = 1 THEN 1 ELSE 0 END) AS SingleProductBaskets

FROM InvoiceBaskets
"""

basket_kpis = read_sql(
    basket_kpis_query,
    basket_kpis_filter_params
).iloc[0]

total_invoices = int(basket_kpis["TotalInvoices"] or 0)

average_basket_size = float(
    basket_kpis["AverageBasketSize"] or 0
)

small_baskets = int(basket_kpis["SmallBaskets"] or 0)

single_baskets = int(
    basket_kpis["SingleProductBaskets"] or 0
)

small_rate = (
    small_baskets / total_invoices * 100
    if total_invoices else 0
)

single_rate = (
    single_baskets / total_invoices * 100
    if total_invoices else 0
)
st.subheader("Basket Size Overview")

product_metrics = [
    ("Valid Invoices", f"{total_invoices:,.0f}"),
    ("Average Basket Size", f"{average_basket_size:.1f} SKUs"),
    ("Invoices with 5 SKUs or Less", f"{small_rate:.2f}%"),
    ("Single-SKU Invoices", f"{single_rate:.2f}%")
]

render_metric_cards(product_metrics)

st.divider()


# Category Revenue vs Units Sold

st.header("Category Revenue vs Units Sold")

fig = px.scatter(
    category_data,
    x="UnitsSold",
    y="Revenue",
    size="ProductsCount",
    color="Category",
    hover_name="Category",
    hover_data={
        "UnitsSold": ":,.0f",
        "Revenue": ":,.2f",
        "ProductsCount": True
    },
    title="Relationship Between Category Revenue and Units Sold",
    labels={
        "UnitsSold": "Units Sold",
        "Revenue": "Gross Revenue (£)",
        "Category": "Product Category",
        "ProductsCount": "Number of Products"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    xaxis_title="Units Sold",
    yaxis_title="Gross Revenue (£)"
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")


# Basket Category Diversity

st.header("Basket Category Diversity")

diversity_filter_sql, diversity_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

diversity_query = f"""
SELECT
    f.InvoiceNo,
    COUNT(DISTINCT p.ProductCategory) AS CategoryCount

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
  AND ({diversity_filter_sql})

GROUP BY f.InvoiceNo
"""

diversity_data = read_sql(
    diversity_query,
    diversity_filter_params
)

fig = px.histogram(
    diversity_data,
    x="CategoryCount",
    nbins=20,
    title="Number of Product Categories per Invoice",
    color_discrete_sequence=["#879078"],
    labels={
        "CategoryCount": "Distinct Product Categories",
        "count": "Number of Invoices"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    xaxis_title="Distinct Product Categories per Invoice",
    yaxis_title="Number of Invoices",
    showlegend=False
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")


# Monthly Product Category Trends

st.header("Monthly Product Category Trends")

monthly_category_filter_sql, monthly_category_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

monthly_category_query = f"""
SELECT
    d.YearMonth AS Month,
    p.ProductCategory AS Category,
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
  AND ({monthly_category_filter_sql})

GROUP BY d.YearMonth, p.ProductCategory
ORDER BY d.YearMonth
"""

monthly_category_data = read_sql(
    monthly_category_query,
    monthly_category_filter_params
)

monthly_category_data["Month"] = pd.to_datetime(
    monthly_category_data["Month"]
)

fig = px.line(
    monthly_category_data,
    x="Month",
    y="Revenue",
    color="Category",
    markers=True,
    title="Monthly Revenue Trends by Product Category",
    labels={
        "Month": "Month",
        "Revenue": "Gross Revenue (£)",
        "Category": "Product Category"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    xaxis=dict(
        title="Month",
        tickformat="%b %Y",
        dtick="M1",
        tickangle=-45
    ),
    yaxis_title="Gross Revenue (£)",
    legend_title="Product Category"
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")


# Product Variety by Category

st.header("Product Variety by Category")

product_variety_query = """
SELECT
    ProductCategory AS Category,
    COUNT(DISTINCT ProductKey) AS ProductCount
FROM Dim_Product
WHERE ProductCategory != 'Non-Merchandise / Fees'
GROUP BY ProductCategory
ORDER BY ProductCount DESC
"""

product_variety_data = read_sql(product_variety_query)
st.caption(
    "Shows the total number of products available in the product catalog "
    "for each category, including products not sold during the analysis window."
)

fig = px.bar(
    product_variety_data,
    x="Category",
    y="ProductCount",
    color="ProductCount",
    color_continuous_scale=["#E8D8C3", "#879078"],
    title="Number of Products in Each Category",
    labels={
        "Category": "Product Category",
        "ProductCount": "Number of Products"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    xaxis_title="Product Category",
    yaxis_title="Number of Products"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="product_variety_by_category"
)

st.markdown("---")


# Product Cancellation Analysis

st.header("Product Cancellation Analysis")

cancellation_category_filter_sql, cancellation_category_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

cancellation_category_query = f"""
SELECT
    p.ProductCategory AS Category,

    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.Quantity ELSE 0 END) AS SoldUnits,

    SUM(CASE
        WHEN f.TransactionType = 'Cancellation'
        THEN ABS(f.Quantity) ELSE 0 END) AS CancelledUnits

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
  AND ({cancellation_category_filter_sql})

GROUP BY p.ProductCategory
"""

cancellation_category_data = read_sql(
    cancellation_category_query,
    cancellation_category_filter_params
)

st.caption(
    "This metric compares cancelled units with sold units by category. "
    "It is a unit-based ratio, not the revenue leakage rate (K3)."
)

cancellation_category_data["CancellationRate"] = (
    cancellation_category_data["CancelledUnits"]
    .div(cancellation_category_data["SoldUnits"].replace(0, pd.NA))
    * 100
)

fig = px.bar(
    cancellation_category_data.sort_values("CancellationRate", ascending=False),
    x="Category",
    y="CancellationRate",
    color="CancellationRate",
    color_continuous_scale=["#E8D8C3", "#A86F68"],
    title="Cancelled Units as % of Sold Units by Product Category",
    labels={
        "Category": "Product Category",
        "CancellationRate": "Cancelled Units / Sold Units (%)"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    xaxis_title="Product Category",
    yaxis_title="Cancelled Units / Sold Units (%)"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="product_cancellation_analysis"
)

st.markdown("---")


# Product Revenue Contribution

st.header("Product Revenue Contribution")


fig = px.pie(
    category_data,
    names="Category",
    values="Revenue",
    hole=0.45,
    title="Revenue Contribution by Product Category",
    color_discrete_sequence=[
        "#B88746",
        "#879078",
        "#A86F68",
        "#593B32",
        "#D8BFA3"
    ]
)

fig.update_traces(
    textposition="inside",
    textinfo="percent+label"
)

fig.update_layout(
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    legend_title="Product Category"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="product_revenue_contribution"
)

st.markdown("---")


# Average Selling Price by Category

st.header("Average Selling Price by Product Category")

average_price_filter_sql, average_price_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

average_price_query = f"""
SELECT
    p.ProductCategory AS Category,
    SUM(f.LineTotal) AS TotalRevenue,
    SUM(f.Quantity) AS TotalUnits,
    SUM(f.LineTotal) / NULLIF(SUM(f.Quantity), 0) AS AverageUnitPrice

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
  AND ({average_price_filter_sql})

GROUP BY p.ProductCategory
ORDER BY AverageUnitPrice DESC
"""

average_price_data = read_sql(
    average_price_query,
    average_price_filter_params
)

fig = px.bar(
    average_price_data.sort_values("AverageUnitPrice", ascending=False),
    x="Category",
    y="AverageUnitPrice",
    color="AverageUnitPrice",
    color_continuous_scale=["#E8D8C3", "#B88746"],
    title="Average Selling Price per Unit by Category",
    hover_data=["TotalRevenue", "TotalUnits"],
    labels={
        "Category": "Product Category",
        "AverageUnitPrice": "Average Unit Price (£)"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    xaxis_title="Product Category",
    yaxis_title="Average Unit Price (£)"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="average_selling_price_category"
)

st.markdown("---")

