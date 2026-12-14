-- =============================================================================
-- Gift-Galore BIDM — Stage 3 Standalone Executable SQL ROLAP Queries
-- =============================================================================
-- Engine: SQLite 3 (ROLAP over gift_galore_dw.db Star Schema)
-- Rule D13: SQLite lacks native ROLLUP / CUBE, so hierarchy roll-ups are
--           simulated using GROUP BY + UNION ALL.
-- Standard Scope: f.Is_In_Window = 1 AND f.Is_Merchandise = 1
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. OLAP ROLL-UP (Geography: Country -> Region -> Continent -> MarketScope -> Grand Total)
-- -----------------------------------------------------------------------------
WITH scoped_net AS (
    SELECT
        f.InvoiceNo,
        f.TransactionType,
        f.LineTotal,
        g.MarketScope,
        g.Continent,
        g.Region,
        g.Country
    FROM Fact_Sales f
    JOIN Dim_Geography g ON f.CountryKey = g.CountryKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType IN ('Valid Sale', 'Cancellation')
),
eligible_total AS (
    SELECT SUM(LineTotal) AS EligibleNetRevenue
    FROM scoped_net
    WHERE MarketScope != 'Unspecified'
)
SELECT
    'Country' AS RollupLevel,
    s.MarketScope,
    s.Continent,
    s.Region,
    s.Country,
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Valid Sale' THEN s.InvoiceNo END) AS ValidInvoices,
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Cancellation' THEN s.InvoiceNo END) AS CancelInvoices,
    ROUND(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 2) AS GrossRevenue_GBP,
    ROUND(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END), 2) AS CancelRevenue_GBP,
    ROUND(SUM(s.LineTotal), 2) AS NetRevenue_GBP,
    ROUND(ABS(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END)) * 100.0
          / NULLIF(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 0), 2) AS LeakageRate_Pct,
    ROUND(SUM(CASE WHEN s.MarketScope != 'Unspecified' THEN s.LineTotal ELSE 0 END) * 100.0
          / et.EligibleNetRevenue, 2) AS EligibleRevenueShare_Pct
FROM scoped_net s CROSS JOIN eligible_total et
GROUP BY s.MarketScope, s.Continent, s.Region, s.Country

UNION ALL

SELECT
    'Region' AS RollupLevel,
    s.MarketScope,
    s.Continent,
    s.Region,
    '' AS Country,
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Valid Sale' THEN s.InvoiceNo END),
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Cancellation' THEN s.InvoiceNo END),
    ROUND(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 2),
    ROUND(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END), 2),
    ROUND(SUM(s.LineTotal), 2),
    ROUND(ABS(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END)) * 100.0
          / NULLIF(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 0), 2),
    ROUND(SUM(CASE WHEN s.MarketScope != 'Unspecified' THEN s.LineTotal ELSE 0 END) * 100.0
          / et.EligibleNetRevenue, 2)
FROM scoped_net s CROSS JOIN eligible_total et
GROUP BY s.MarketScope, s.Continent, s.Region

UNION ALL

SELECT
    'Continent' AS RollupLevel,
    s.MarketScope,
    s.Continent,
    '' AS Region,
    '' AS Country,
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Valid Sale' THEN s.InvoiceNo END),
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Cancellation' THEN s.InvoiceNo END),
    ROUND(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 2),
    ROUND(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END), 2),
    ROUND(SUM(s.LineTotal), 2),
    ROUND(ABS(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END)) * 100.0
          / NULLIF(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 0), 2),
    ROUND(SUM(CASE WHEN s.MarketScope != 'Unspecified' THEN s.LineTotal ELSE 0 END) * 100.0
          / et.EligibleNetRevenue, 2)
FROM scoped_net s CROSS JOIN eligible_total et
GROUP BY s.MarketScope, s.Continent

UNION ALL

SELECT
    'MarketScope' AS RollupLevel,
    s.MarketScope,
    '' AS Continent,
    '' AS Region,
    '' AS Country,
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Valid Sale' THEN s.InvoiceNo END),
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Cancellation' THEN s.InvoiceNo END),
    ROUND(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 2),
    ROUND(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END), 2),
    ROUND(SUM(s.LineTotal), 2),
    ROUND(ABS(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END)) * 100.0
          / NULLIF(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 0), 2),
    ROUND(SUM(CASE WHEN s.MarketScope != 'Unspecified' THEN s.LineTotal ELSE 0 END) * 100.0
          / et.EligibleNetRevenue, 2)
FROM scoped_net s CROSS JOIN eligible_total et
GROUP BY s.MarketScope

UNION ALL

SELECT
    'Grand Total' AS RollupLevel,
    '' AS MarketScope,
    '' AS Continent,
    '' AS Region,
    '' AS Country,
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Valid Sale' THEN s.InvoiceNo END),
    COUNT(DISTINCT CASE WHEN s.TransactionType = 'Cancellation' THEN s.InvoiceNo END),
    ROUND(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 2),
    ROUND(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END), 2),
    ROUND(SUM(s.LineTotal), 2),
    ROUND(ABS(SUM(CASE WHEN s.TransactionType = 'Cancellation' THEN s.LineTotal ELSE 0 END)) * 100.0
          / NULLIF(SUM(CASE WHEN s.TransactionType = 'Valid Sale' THEN s.LineTotal ELSE 0 END), 0), 2),
    100.00
FROM scoped_net s;


-- -----------------------------------------------------------------------------
-- 2. OLAP ROLL-UP (Time: YearMonth -> Season / Quarter -> Year -> Grand Total)
-- -----------------------------------------------------------------------------
WITH time_net AS (
    SELECT
        f.InvoiceNo,
        f.TransactionType,
        f.LineTotal,
        d.Year,
        d.Quarter,
        d.Season,
        d.YearMonth
    FROM Fact_Sales f
    JOIN Dim_Date d ON f.DateKey = d.DateKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType IN ('Valid Sale', 'Cancellation')
)
SELECT
    'YearMonth' AS RollupLevel,
    CAST(Year AS TEXT) AS Year,
    '' AS Quarter,
    '' AS Season,
    YearMonth,
    COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END) AS ValidInvoices,
    COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END) AS CancelInvoices,
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END), 2) AS GrossRevenue_GBP,
    ROUND(SUM(CASE WHEN TransactionType = 'Cancellation' THEN LineTotal ELSE 0 END), 2) AS CancelRevenue_GBP,
    ROUND(SUM(LineTotal), 2) AS NetRevenue_GBP,
    ROUND(COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END) * 100.0
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2) AS CreditNoteRate_Pct,
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END)
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2) AS AOV_GBP
FROM time_net
GROUP BY Year, YearMonth

UNION ALL

SELECT
    'Season', '', '', Season, '',
    COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END),
    COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END),
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END), 2),
    ROUND(SUM(CASE WHEN TransactionType = 'Cancellation' THEN LineTotal ELSE 0 END), 2),
    ROUND(SUM(LineTotal), 2),
    ROUND(COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END) * 100.0
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2),
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END)
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2)
FROM time_net
GROUP BY Season

UNION ALL

SELECT
    'Quarter', CAST(Year AS TEXT), Quarter, '', '',
    COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END),
    COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END),
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END), 2),
    ROUND(SUM(CASE WHEN TransactionType = 'Cancellation' THEN LineTotal ELSE 0 END), 2),
    ROUND(SUM(LineTotal), 2),
    ROUND(COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END) * 100.0
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2),
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END)
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2)
FROM time_net
GROUP BY Year, Quarter

UNION ALL

SELECT
    'Year', CAST(Year AS TEXT), '', '', '',
    COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END),
    COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END),
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END), 2),
    ROUND(SUM(CASE WHEN TransactionType = 'Cancellation' THEN LineTotal ELSE 0 END), 2),
    ROUND(SUM(LineTotal), 2),
    ROUND(COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END) * 100.0
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2),
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END)
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2)
FROM time_net
GROUP BY Year

UNION ALL

SELECT
    'Grand Total', '', '', '', '',
    COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END),
    COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END),
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END), 2),
    ROUND(SUM(CASE WHEN TransactionType = 'Cancellation' THEN LineTotal ELSE 0 END), 2),
    ROUND(SUM(LineTotal), 2),
    ROUND(COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END) * 100.0
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2),
    ROUND(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END)
          / NULLIF(COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END), 0), 2)
FROM time_net;


-- -----------------------------------------------------------------------------
-- 3. OLAP DRILL-DOWN (Season -> DayName -> IsWeekend -> HourOfDay [06..20])
-- -----------------------------------------------------------------------------
WITH inv_baskets AS (
    SELECT
        d.Season,
        d.DayName,
        d.IsWeekend,
        f.HourOfDay,
        f.InvoiceNo,
        SUM(f.Quantity) AS InvUnits,
        SUM(f.LineTotal) AS InvRevenue,
        COUNT(DISTINCT p.StockCode) AS InvSKUs
    FROM Fact_Sales f
    JOIN Dim_Date d ON f.DateKey = d.DateKey
    JOIN Dim_Product p ON f.ProductKey = p.ProductKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType = 'Valid Sale'
      AND f.HourOfDay BETWEEN 6 AND 20
    GROUP BY d.Season, d.DayName, d.IsWeekend, f.HourOfDay, f.InvoiceNo
)
SELECT
    Season,
    DayName,
    IsWeekend,
    HourOfDay,
    COUNT(*) AS ValidInvoices,
    SUM(InvUnits) AS TotalUnits,
    ROUND(SUM(InvRevenue), 2) AS NetRevenue_GBP,
    ROUND(AVG(InvSKUs), 2) AS AvgBasketSKUs
FROM inv_baskets
GROUP BY Season, DayName, IsWeekend, HourOfDay
ORDER BY Season, DayName, HourOfDay;


-- -----------------------------------------------------------------------------
-- 4. OLAP SLICE (IdentificationStatus = 'Registered' vs 'Unidentified')
-- -----------------------------------------------------------------------------
WITH valid_baskets AS (
    SELECT
        cus.IdentificationStatus,
        f.InvoiceNo,
        COUNT(DISTINCT p.StockCode) AS BasketSKUs
    FROM Fact_Sales f
    JOIN Dim_Customer cus ON f.CustomerKey = cus.CustomerKey
    JOIN Dim_Product p ON f.ProductKey = p.ProductKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType = 'Valid Sale'
    GROUP BY cus.IdentificationStatus, f.InvoiceNo
),
gross_total AS (
    SELECT SUM(LineTotal) AS TotGross
    FROM Fact_Sales
    WHERE Is_In_Window = 1 AND Is_Merchandise = 1 AND TransactionType = 'Valid Sale'
)
SELECT
    cus.IdentificationStatus,
    COUNT(DISTINCT CASE WHEN f.CustomerKey != -1 AND f.TransactionType = 'Valid Sale' THEN f.CustomerKey END) AS DistinctCustomers,
    COUNT(DISTINCT CASE WHEN f.TransactionType = 'Valid Sale' THEN f.InvoiceNo END) AS ValidInvoices,
    ROUND(SUM(CASE WHEN f.TransactionType = 'Valid Sale' THEN f.LineTotal ELSE 0 END), 2) AS GrossRevenue_GBP,
    ROUND(SUM(f.LineTotal), 2) AS NetRevenue_GBP,
    ROUND(SUM(CASE WHEN f.TransactionType = 'Valid Sale' THEN f.LineTotal ELSE 0 END) * 100.0 / gt.TotGross, 2) AS GrossRevenueShare_Pct,
    ROUND(SUM(CASE WHEN f.TransactionType = 'Valid Sale' THEN f.LineTotal ELSE 0 END)
          / NULLIF(COUNT(DISTINCT CASE WHEN f.TransactionType = 'Valid Sale' THEN f.InvoiceNo END), 0), 2) AS AOV_GBP,
    ROUND((SELECT AVG(vb.BasketSKUs) FROM valid_baskets vb WHERE vb.IdentificationStatus = cus.IdentificationStatus), 2) AS MeanBasketSKUs
FROM Fact_Sales f
JOIN Dim_Customer cus ON f.CustomerKey = cus.CustomerKey
CROSS JOIN gross_total gt
WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
GROUP BY cus.IdentificationStatus;


-- -----------------------------------------------------------------------------
-- 5. OLAP DICE (MarketScope = 'International' AND Season IN ('Autumn','Winter') AND Top 5 Categories)
-- -----------------------------------------------------------------------------
WITH top5_cats AS (
    SELECT p.ProductCategory
    FROM Fact_Sales f
    JOIN Dim_Date d ON f.DateKey = d.DateKey
    JOIN Dim_Geography g ON f.CountryKey = g.CountryKey
    JOIN Dim_Product p ON f.ProductKey = p.ProductKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType IN ('Valid Sale', 'Cancellation')
      AND g.MarketScope = 'International'
      AND d.Season IN ('Autumn', 'Winter')
    GROUP BY p.ProductCategory
    ORDER BY SUM(f.LineTotal) DESC
    LIMIT 5
)
SELECT
    g.Continent,
    g.Region,
    g.Country,
    d.Season,
    p.ProductCategory,
    COUNT(DISTINCT CASE WHEN f.TransactionType = 'Valid Sale' THEN f.InvoiceNo END) AS ValidInvoices,
    SUM(f.Quantity) AS TotalUnits,
    ROUND(SUM(f.LineTotal), 2) AS NetRevenue_GBP,
    ROUND(ABS(SUM(CASE WHEN f.TransactionType = 'Cancellation' THEN f.LineTotal ELSE 0 END)) * 100.0
          / NULLIF(SUM(CASE WHEN f.TransactionType = 'Valid Sale' THEN f.LineTotal ELSE 0 END), 0), 2) AS LeakageRate_Pct
FROM Fact_Sales f
JOIN Dim_Date d ON f.DateKey = d.DateKey
JOIN Dim_Geography g ON f.CountryKey = g.CountryKey
JOIN Dim_Product p ON f.ProductKey = p.ProductKey
WHERE f.Is_In_Window = 1
  AND f.Is_Merchandise = 1
  AND f.TransactionType IN ('Valid Sale', 'Cancellation')
  AND g.MarketScope = 'International'
  AND d.Season IN ('Autumn', 'Winter')
  AND p.ProductCategory IN (SELECT ProductCategory FROM top5_cats)
GROUP BY g.Continent, g.Region, g.Country, d.Season, p.ProductCategory
ORDER BY g.Continent, g.Region, g.Country, d.Season, p.ProductCategory;


-- -----------------------------------------------------------------------------
-- 6. OLAP PIVOT #1 (ProductCategory x Season via Conditional SQL Aggregation)
-- -----------------------------------------------------------------------------
WITH cat_catalog AS (
    SELECT
        ProductCategory,
        COUNT(DISTINCT StockCode) AS SKUCount,
        (SELECT COUNT(DISTINCT StockCode) FROM Dim_Product WHERE Is_Merchandise = 1) AS TotalMerchSKUs
    FROM Dim_Product
    WHERE Is_Merchandise = 1
    GROUP BY ProductCategory
),
cat_sales AS (
    SELECT
        p.ProductCategory,
        SUM(CASE WHEN d.Season = 'Winter' THEN f.LineTotal ELSE 0 END) AS Winter_GBP,
        SUM(CASE WHEN d.Season = 'Spring' THEN f.LineTotal ELSE 0 END) AS Spring_GBP,
        SUM(CASE WHEN d.Season = 'Summer' THEN f.LineTotal ELSE 0 END) AS Summer_GBP,
        SUM(CASE WHEN d.Season = 'Autumn' THEN f.LineTotal ELSE 0 END) AS Autumn_GBP,
        SUM(f.LineTotal) AS Total_NetRevenue_GBP
    FROM Fact_Sales f
    JOIN Dim_Date d ON f.DateKey = d.DateKey
    JOIN Dim_Product p ON f.ProductKey = p.ProductKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType IN ('Valid Sale', 'Cancellation')
    GROUP BY p.ProductCategory
)
SELECT
    c.ProductCategory,
    ROUND(COALESCE(s.Winter_GBP, 0), 2) AS Winter_GBP,
    ROUND(COALESCE(s.Spring_GBP, 0), 2) AS Spring_GBP,
    ROUND(COALESCE(s.Summer_GBP, 0), 2) AS Summer_GBP,
    ROUND(COALESCE(s.Autumn_GBP, 0), 2) AS Autumn_GBP,
    ROUND(COALESCE(s.Total_NetRevenue_GBP, 0), 2) AS Total_NetRevenue_GBP,
    ROUND(c.SKUCount * 100.0 / c.TotalMerchSKUs, 2) AS CatalogShare_Pct,
    ROUND(COALESCE(s.Autumn_GBP, 0) * 100.0 / NULLIF(s.Total_NetRevenue_GBP, 0), 2) AS AutumnPeakShare_Pct
FROM cat_catalog c
LEFT JOIN cat_sales s ON c.ProductCategory = s.ProductCategory
ORDER BY c.ProductCategory;


-- -----------------------------------------------------------------------------
-- 7. OLAP PIVOT #2 (Dec-Aug Cohort Return Status x Spend / Order Metrics)
-- -----------------------------------------------------------------------------
WITH dec_aug_cust AS (
    SELECT
        f.CustomerKey,
        SUM(f.LineTotal) AS DecAug_Spend,
        COUNT(DISTINCT f.InvoiceNo) AS DecAug_Orders
    FROM Fact_Sales f
    JOIN Dim_Date d ON f.DateKey = d.DateKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType = 'Valid Sale'
      AND f.CustomerKey != -1
      AND d.CohortPeriod = 'Dec-Aug Active'
    GROUP BY f.CustomerKey
),
sep_nov_cust AS (
    SELECT DISTINCT f.CustomerKey
    FROM Fact_Sales f
    JOIN Dim_Date d ON f.DateKey = d.DateKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType = 'Valid Sale'
      AND f.CustomerKey != -1
      AND d.CohortPeriod = 'Sep-Nov Label'
),
labeled AS (
    SELECT
        da.CustomerKey,
        da.DecAug_Spend,
        da.DecAug_Orders,
        CASE WHEN sn.CustomerKey IS NOT NULL THEN 'Returned' ELSE 'Did Not Return' END AS CohortStatus
    FROM dec_aug_cust da
    LEFT JOIN sep_nov_cust sn ON da.CustomerKey = sn.CustomerKey
)
SELECT
    CohortStatus,
    COUNT(*) AS CustomerCount,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM labeled), 2) AS CohortShare_Pct,
    ROUND(AVG(DecAug_Spend), 2) AS DecAug_AvgSpend_GBP,
    ROUND(AVG(DecAug_Orders), 2) AS DecAug_AvgOrders
FROM labeled
GROUP BY CohortStatus
ORDER BY CohortStatus DESC;


-- -----------------------------------------------------------------------------
-- 8. KPI K10 — Market Concentration & Unidentified Revenue Coverage
-- -----------------------------------------------------------------------------
WITH country_cust AS (
    SELECT
        g.Country,
        f.CustomerKey,
        SUM(f.LineTotal) AS CustNetRev
    FROM Fact_Sales f
    JOIN Dim_Geography g ON f.CountryKey = g.CountryKey
    WHERE f.Is_In_Window = 1
      AND f.Is_Merchandise = 1
      AND f.TransactionType IN ('Valid Sale', 'Cancellation')
      AND g.Country IN ('Netherlands', 'Australia', 'EIRE', 'Germany', 'France', 'United Kingdom')
    GROUP BY g.Country, f.CustomerKey
),
ranked_reg AS (
    SELECT
        Country,
        CustomerKey,
        CustNetRev,
        ROW_NUMBER() OVER (PARTITION BY Country ORDER BY CustNetRev DESC) AS rn
    FROM country_cust
    WHERE CustomerKey != -1
),
country_totals AS (
    SELECT
        Country,
        SUM(CustNetRev) AS CountryK1_GBP,
        SUM(CASE WHEN CustomerKey = -1 THEN CustNetRev ELSE 0 END) AS UnidentifiedRev_GBP
    FROM country_cust
    GROUP BY Country
)
SELECT
    ct.Country,
    ROUND(ct.CountryK1_GBP, 2) AS CountryK1_GBP,
    ROUND(ct.UnidentifiedRev_GBP * 100.0 / NULLIF(ct.CountryK1_GBP, 0), 2) AS UnidentifiedShare_Pct,
    ROUND(MAX(CASE WHEN rr.rn = 1 THEN rr.CustNetRev ELSE 0 END) * 100.0 / NULLIF(ct.CountryK1_GBP, 0), 1) AS Top1CustomerShare_Pct,
    ROUND(SUM(CASE WHEN rr.rn <= 3 THEN rr.CustNetRev ELSE 0 END) * 100.0 / NULLIF(ct.CountryK1_GBP, 0), 1) AS Top3CustomerShare_Pct
FROM country_totals ct
LEFT JOIN ranked_reg rr ON ct.Country = rr.Country
GROUP BY ct.Country, ct.CountryK1_GBP, ct.UnidentifiedRev_GBP
ORDER BY ct.CountryK1_GBP DESC;


-- -----------------------------------------------------------------------------
-- 9. Stage 1 v3.1 supplemental KPI sensitivities: K3 all-lines and K8 basket mix
-- Denominators:
--   K3 all-lines = absolute cancellation value / gross valid-sale value,
--     in-window across all product codes, with Adjustment lines excluded.
--   K8 shares = qualifying valid merchandise invoices / all valid merchandise
--     invoices in-window. Basket size is distinct canonical ProductKey count.
-- -----------------------------------------------------------------------------
WITH all_line_scope AS (
    SELECT TransactionType, LineTotal
    FROM Fact_Sales
    WHERE Is_In_Window = 1
      AND TransactionType IN ('Valid Sale', 'Cancellation')
),
merchandise_baskets AS (
    SELECT InvoiceNo, COUNT(DISTINCT ProductKey) AS DistinctSKUs
    FROM Fact_Sales
    WHERE Is_In_Window = 1
      AND Is_Merchandise = 1
      AND TransactionType = 'Valid Sale'
    GROUP BY InvoiceNo
),
all_line_metric AS (
    SELECT
        ROUND(
            ABS(SUM(CASE WHEN TransactionType = 'Cancellation' THEN LineTotal ELSE 0 END))
            * 100.0 / NULLIF(SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END), 0),
            2
        ) AS K3_AllLines_Leakage_Pct
    FROM all_line_scope
),
basket_metrics AS (
    SELECT
        ROUND(SUM(CASE WHEN DistinctSKUs <= 5 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2)
            AS K8_UpTo5SKU_InvoiceShare_Pct,
        ROUND(SUM(CASE WHEN DistinctSKUs = 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2)
            AS K8_SingleSKU_InvoiceShare_Pct,
        SUM(CASE WHEN DistinctSKUs <= 5 THEN 1 ELSE 0 END) AS K8_UpTo5SKU_InvoiceCount,
        SUM(CASE WHEN DistinctSKUs = 1 THEN 1 ELSE 0 END) AS K8_SingleSKU_InvoiceCount,
        COUNT(*) AS K8_ValidMerchandiseInvoiceCount
    FROM merchandise_baskets
)
SELECT
    all_line_metric.K3_AllLines_Leakage_Pct,
    basket_metrics.K8_UpTo5SKU_InvoiceShare_Pct,
    basket_metrics.K8_SingleSKU_InvoiceShare_Pct,
    basket_metrics.K8_UpTo5SKU_InvoiceCount,
    basket_metrics.K8_SingleSKU_InvoiceCount,
    basket_metrics.K8_ValidMerchandiseInvoiceCount
FROM all_line_metric CROSS JOIN basket_metrics;
