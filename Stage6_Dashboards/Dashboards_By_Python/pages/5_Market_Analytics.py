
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
st.set_page_config(
    page_title="Market Analytics | Gift Galore",
    page_icon="🌍",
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
st.title("Market Analytics")
filters = render_global_filters()

st.markdown(
    "Explore geographical sales performance, "
    "international markets, and country-level revenue patterns."
)

st.markdown("---")

st.info(
    "Market Analytics – Understand market contribution, "
    "geographical distribution, and customer concentration."
)

st.markdown("---")


# Market Performance Overview

st.header("Market Performance Overview")

market_kpi_query = """
SELECT
    COUNT(DISTINCT CASE
        WHEN g.MarketScope IN ('Domestic (UK)', 'International')
        THEN g.Country END) AS TotalMarkets,

    SUM(CASE
        WHEN g.MarketScope = 'Domestic (UK)'
        THEN f.LineTotal ELSE 0 END) AS DomesticRevenue,

    SUM(CASE
        WHEN g.MarketScope = 'International'
        THEN f.LineTotal ELSE 0 END) AS InternationalRevenue,

    SUM(CASE
        WHEN g.MarketScope = 'Unspecified'
        THEN f.LineTotal ELSE 0 END) AS UnspecifiedRevenue

FROM Fact_Sales f
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
"""

market_filter_sql, market_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

market_kpi_query += f" AND {market_filter_sql}"

market_kpi = read_sql(
    market_kpi_query,
    market_filter_params
).iloc[0]

domestic_revenue = (
    float(market_kpi["DomesticRevenue"])
    if pd.notna(market_kpi["DomesticRevenue"]) else 0.0
)

international_revenue = (
    float(market_kpi["InternationalRevenue"])
    if pd.notna(market_kpi["InternationalRevenue"]) else 0.0
)

unspecified_revenue = (
    float(market_kpi["UnspecifiedRevenue"])
    if pd.notna(market_kpi["UnspecifiedRevenue"]) else 0.0
)

known_revenue = domestic_revenue + international_revenue

international_share = (
    international_revenue / known_revenue * 100
    if known_revenue != 0 else 0
)
market_metrics = [
    ("Countries Analyzed", f"{market_kpi['TotalMarkets']:,.0f}"),
    ("Domestic Net Revenue", format_currency(domestic_revenue)),
    ("International Revenue Share", format_percentage(international_share)),
    ("Unspecified Net Revenue", format_currency(unspecified_revenue))
]

render_metric_cards(market_metrics)

st.divider()


# Net Revenue by Country

st.header("Net Revenue by Country")

country_revenue_query = """
SELECT
    g.Country,
    g.MarketScope,
    SUM(f.LineTotal) AS NetRevenue
FROM Fact_Sales f
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey
WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
"""

country_filter_sql, country_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

country_revenue_query += f"""
AND {country_filter_sql}
GROUP BY g.Country, g.MarketScope
ORDER BY NetRevenue DESC
"""

country_revenue_data = read_sql(
    country_revenue_query,
    country_filter_params
)

fig = px.bar(
    country_revenue_data.sort_values("NetRevenue"),
    x="NetRevenue",
    y="Country",
    orientation="h",
    color="MarketScope",
    color_discrete_map={
        "Domestic (UK)": "#B88746",
        "International": "#879078",
        "Unspecified": "#A86F68"
    },
    hover_data=["MarketScope"],
    title="Net Revenue by Country",
    labels={
        "NetRevenue": "Net Revenue (£)",
        "Country": "Country",
        "MarketScope": "Market Scope"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    xaxis_title="Net Revenue (£)",
    yaxis_title="",
    legend_title="Market Scope"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="net_revenue_by_country"
)

st.markdown("---")


# Domestic vs International Market Comparison

st.header("Domestic vs International Market Comparison")

market_comparison_query = """
SELECT
    g.MarketScope AS Market,
    COUNT(DISTINCT g.Country) AS CountriesCount,

    SUM(CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.LineTotal ELSE 0 END)
    +
    SUM(CASE
        WHEN f.TransactionType = 'Cancellation'
        THEN f.LineTotal ELSE 0 END) AS NetRevenue,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.InvoiceNo END) AS ValidInvoices

FROM Fact_Sales f
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND g.MarketScope IN ('Domestic (UK)', 'International')
"""

comparison_filter_sql, comparison_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

market_comparison_query += f"""
AND {comparison_filter_sql}
GROUP BY g.MarketScope
"""

market_comparison_data = read_sql(
    market_comparison_query,
    comparison_filter_params
)
fig = px.bar(
    market_comparison_data,
    x="Market",
    y="NetRevenue",
    color="Market",
    text="NetRevenue",
    color_discrete_map={
        "Domestic (UK)": "#B88746",
        "International": "#879078"
    },
    hover_data=["CountriesCount", "ValidInvoices"],
    title="Domestic vs International Net Revenue",
    labels={
        "Market": "Market",
        "NetRevenue": "Net Revenue (£)"
    }
)

fig.update_traces(
    texttemplate="£%{y:,.0f}",
    textposition="outside"
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    xaxis_title="Market",
    yaxis_title="Net Revenue (£)"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="domestic_international_comparison"
)

st.markdown("---")


# International Revenue Contribution by Country

st.header("International Revenue Contribution by Country")

international_query = """
SELECT
    g.Country,
    SUM(f.LineTotal) AS NetRevenue
FROM Fact_Sales f
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey
WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND g.MarketScope = 'International'
"""

international_filter_sql, international_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

international_query += f"""
AND {international_filter_sql}
GROUP BY g.Country
ORDER BY NetRevenue DESC
"""

international_data = read_sql(
    international_query,
    international_filter_params
)

total_international_revenue = international_data["NetRevenue"].sum()

international_data["RevenueShare"] = (
    international_data["NetRevenue"] / total_international_revenue * 100
    if total_international_revenue != 0
    else 0
)

fig = px.bar(
    international_data.sort_values("NetRevenue"),
    x="NetRevenue",
    y="Country",
    orientation="h",
    color="NetRevenue",
    color_continuous_scale=["#E8D8C3", "#879078"],
    hover_data={"RevenueShare": ":.2f"},
    title="International Net Revenue by Country",
    labels={
        "NetRevenue": "Net Revenue (£)",
        "Country": "Country",
        "RevenueShare": "Share of International Revenue (%)"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    xaxis_title="Net Revenue (£)",
    yaxis_title=""
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="international_revenue_by_country"
)

st.markdown("---")


# Customer Concentration by Country

st.header("Customer Revenue Concentration by Country")

concentration_filter_sql, concentration_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

concentration_query = f"""
WITH CountryTotals AS (
    SELECT
        f.CountryKey,
        SUM(f.LineTotal) AS CountryRevenue
    FROM Fact_Sales f
    JOIN Dim_Geography g
        ON f.CountryKey = g.CountryKey
    JOIN Dim_Date d
        ON f.DateKey = d.DateKey
    JOIN Dim_Product p
        ON f.ProductKey = p.ProductKey
    JOIN Dim_Customer c
        ON f.CustomerKey = c.CustomerKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType IN ('Valid Sale', 'Cancellation')
      AND {concentration_filter_sql}
    GROUP BY f.CountryKey
),

CustomerTotals AS (
    SELECT
        f.CountryKey,
        f.CustomerKey,
        SUM(f.LineTotal) AS CustomerRevenue
    FROM Fact_Sales f
    JOIN Dim_Geography g
        ON f.CountryKey = g.CountryKey
    JOIN Dim_Date d
        ON f.DateKey = d.DateKey
    JOIN Dim_Product p
        ON f.ProductKey = p.ProductKey
    JOIN Dim_Customer c
        ON f.CustomerKey = c.CustomerKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType IN ('Valid Sale', 'Cancellation')
      AND f.CustomerKey != -1
      AND {concentration_filter_sql}
    GROUP BY f.CountryKey, f.CustomerKey
),

RankedCustomers AS (
    SELECT
        CountryKey,
        CustomerRevenue,
        ROW_NUMBER() OVER (
            PARTITION BY CountryKey
            ORDER BY CustomerRevenue DESC
        ) AS CustomerRank
    FROM CustomerTotals
),

Concentration AS (
    SELECT
        CountryKey,
        MAX(CASE
            WHEN CustomerRank = 1
            THEN CustomerRevenue END) AS Top1Revenue,
        SUM(CASE
            WHEN CustomerRank <= 3
            THEN CustomerRevenue ELSE 0 END) AS Top3Revenue
    FROM RankedCustomers
    GROUP BY CountryKey
)

SELECT
    g.Country,
    g.MarketScope,
    ct.CountryRevenue,
    COALESCE(c.Top1Revenue, 0) AS Top1Revenue,
    COALESCE(c.Top3Revenue, 0) AS Top3Revenue,

    COALESCE(c.Top1Revenue, 0)
        * 100.0 / NULLIF(ct.CountryRevenue, 0) AS Top1Share,

    COALESCE(c.Top3Revenue, 0)
        * 100.0 / NULLIF(ct.CountryRevenue, 0) AS Top3Share

FROM CountryTotals ct
JOIN Dim_Geography g
    ON ct.CountryKey = g.CountryKey
LEFT JOIN Concentration c
    ON ct.CountryKey = c.CountryKey
WHERE g.MarketScope IN ('Domestic (UK)', 'International')
ORDER BY Top3Share DESC
"""

concentration_data = read_sql(
    concentration_query,
    concentration_filter_params + concentration_filter_params
)
st.dataframe(
    concentration_data.rename(columns={
        "Country": "Country",
        "MarketScope": "Market Scope",
        "CountryRevenue": "Country Net Revenue (£)",
        "Top1Revenue": "Top Customer Revenue (£)",
        "Top3Revenue": "Top 3 Customers Revenue (£)",
        "Top1Share": "Top 1 Customer Share (%)",
        "Top3Share": "Top 3 Customers Share (%)"
    }).style.format({
        "Country Net Revenue (£)": "£{:,.2f}",
        "Top Customer Revenue (£)": "£{:,.2f}",
        "Top 3 Customers Revenue (£)": "£{:,.2f}",
        "Top 1 Customer Share (%)": "{:.2f}%",
        "Top 3 Customers Share (%)": "{:.2f}%"
    }),
    use_container_width=True,
    hide_index=True
)

st.markdown("---")


# Revenue by Continent

st.header("Revenue by Continent")

continent_query = """
SELECT
    g.Continent,
    SUM(f.LineTotal) AS NetRevenue,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.InvoiceNo END) AS ValidInvoices,

    COUNT(DISTINCT g.Country) AS CountriesCount

FROM Fact_Sales f
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND g.MarketScope IN ('Domestic (UK)', 'International')
"""

continent_filter_sql, continent_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

continent_query += f"""
AND {continent_filter_sql}
GROUP BY g.Continent
ORDER BY NetRevenue DESC
"""

continent_data = read_sql(
    continent_query,
    continent_filter_params
)
fig = px.bar(
    continent_data.sort_values("NetRevenue"),
    x="NetRevenue",
    y="Continent",
    orientation="h",
    color="NetRevenue",
    color_continuous_scale=["#E8D8C3", "#B88746"],
    hover_data=["ValidInvoices", "CountriesCount"],
    title="Net Revenue by Continent",
    labels={
        "NetRevenue": "Net Revenue (£)",
        "Continent": "Continent",
        "ValidInvoices": "Valid Sales Invoices",
        "CountriesCount": "Number of Countries"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    xaxis_title="Net Revenue (£)",
    yaxis_title=""
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="revenue_by_continent"
)

st.markdown("---")


# International Market Share by Country

st.header("International Market Share by Country")

market_share_query = """
WITH CountryRevenue AS (
    SELECT
        g.Country,
        g.MarketScope,
        SUM(f.LineTotal) AS NetRevenue
    FROM Fact_Sales f
    JOIN Dim_Geography g
        ON f.CountryKey = g.CountryKey
    JOIN Dim_Date d
        ON f.DateKey = d.DateKey
    JOIN Dim_Product p
        ON f.ProductKey = p.ProductKey
    JOIN Dim_Customer c
        ON f.CustomerKey = c.CustomerKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType IN ('Valid Sale', 'Cancellation')
      AND g.MarketScope IN ('Domestic (UK)', 'International')
"""

market_share_filter_sql, market_share_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

market_share_query += f"""
    AND {market_share_filter_sql}
    GROUP BY g.Country, g.MarketScope
),

KnownMarketRevenue AS (
    SELECT SUM(NetRevenue) AS TotalKnownRevenue
    FROM CountryRevenue
)

SELECT
    cr.Country,
    cr.NetRevenue,
    cr.NetRevenue * 100.0 /
        NULLIF(kmr.TotalKnownRevenue, 0) AS MarketShare
FROM CountryRevenue cr
CROSS JOIN KnownMarketRevenue kmr
WHERE cr.MarketScope = 'International'
ORDER BY cr.NetRevenue DESC
"""

market_share_data = read_sql(
    market_share_query,
    market_share_filter_params
)

fig = px.bar(
    market_share_data.sort_values("MarketShare"),
    x="MarketShare",
    y="Country",
    orientation="h",
    color="MarketShare",
    color_continuous_scale=["#E8D8C3", "#879078"],
    text="MarketShare",
    title="International Countries' Share of Total Known-Market Revenue",
    labels={
        "MarketShare": "Share of Total Known-Market Revenue (%)",
        "Country": "Country"
    }
)

fig.update_traces(
    texttemplate="%{x:.2f}%",
    textposition="outside",
    cliponaxis=False
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    showlegend=False,
    xaxis_title="Share of Total Known-Market Revenue (%)",
    yaxis_title=""
)

fig.update_xaxes(
    showgrid=True,
    gridcolor="#E8D8C3"
)

fig.update_yaxes(showgrid=False)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="international_market_share"
)

st.markdown("---")


# Revenue by Region

st.header("Revenue by Region")

region_query = """
SELECT
    g.Region,
    g.Continent,
    SUM(f.LineTotal) AS NetRevenue,

    COUNT(DISTINCT CASE
        WHEN f.TransactionType = 'Valid Sale'
        THEN f.InvoiceNo END) AS ValidInvoices

FROM Fact_Sales f
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND g.MarketScope IN ('Domestic (UK)', 'International')
"""

region_filter_sql, region_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

region_query += f"""
AND {region_filter_sql}
GROUP BY g.Region, g.Continent
ORDER BY NetRevenue DESC
"""

region_data = read_sql(
    region_query,
    region_filter_params
)
fig = px.bar(
    region_data.sort_values("NetRevenue"),
    x="NetRevenue",
    y="Region",
    orientation="h",
    color="Continent",
    hover_data=["ValidInvoices"],
    title="Net Revenue by Geographical Region",
    color_discrete_sequence=[
        "#B88746",
        "#879078",
        "#A86F68",
        "#593B32"
    ],
    labels={
        "NetRevenue": "Net Revenue (£)",
        "Region": "Region",
        "Continent": "Continent",
        "ValidInvoices": "Valid Sales Invoices"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    xaxis_title="Net Revenue (£)",
    yaxis_title="",
    legend_title="Continent"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="revenue_by_region"
)

st.markdown("---")


# Registered Customers by Country

st.header("Customers with Valid Purchases by Country")

customer_country_query = """
SELECT
    g.Country,
    g.MarketScope,
    COUNT(DISTINCT f.CustomerKey) AS RegisteredCustomers

FROM Fact_Sales f
JOIN Dim_Geography g
    ON f.CountryKey = g.CountryKey
JOIN Dim_Date d
    ON f.DateKey = d.DateKey
JOIN Dim_Product p
    ON f.ProductKey = p.ProductKey
JOIN Dim_Customer c
    ON f.CustomerKey = c.CustomerKey

WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType = 'Valid Sale'
  AND f.CustomerKey != -1
  AND g.MarketScope IN ('Domestic (UK)', 'International')
"""

customer_country_filter_sql, customer_country_filter_params = build_global_filter_sql(
    filters,
    include_transaction_type=False,
    include_customer_type=False
)

customer_country_query += f"""
AND {customer_country_filter_sql}
GROUP BY g.Country, g.MarketScope
ORDER BY RegisteredCustomers DESC
LIMIT 10
"""

customer_country_data = read_sql(
    customer_country_query,
    customer_country_filter_params
)

fig = px.bar(
    customer_country_data.sort_values("RegisteredCustomers"),
    x="RegisteredCustomers",
    y="Country",
    orientation="h",
    color="MarketScope",
    color_discrete_map={
        "Domestic (UK)": "#B88746",
        "International": "#879078"
    },
    title="Top 10 Countries by Customers with Valid Purchases",
    labels={
        "RegisteredCustomers": "Registered Customers",
        "Country": "Country",
        "MarketScope": "Market Scope"
    }
)

fig.update_layout(
    plot_bgcolor="#FFFFFF",
    paper_bgcolor="#F5EFE6",
    font_color="#593B32",
    xaxis_title="Number of Registered Customers",
    yaxis_title="",
    legend_title="Market Scope"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="registered_customers_by_country"
)

st.markdown("---")
