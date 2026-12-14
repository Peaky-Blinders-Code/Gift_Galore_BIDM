-- Gift-Galore BIDM Stage 2 — SQLite Star Schema DDL (Rule D13)
-- Engine: SQLite 3 (ROLAP Star Schema)
-- Grain: Fact_Sales = 1 deduplicated invoice line item (536,641 rows)

PRAGMA foreign_keys = ON;

CREATE TABLE Dim_Date (
    DateKey INTEGER PRIMARY KEY,          -- YYYYMMDD
    FullDate TEXT NOT NULL,               -- YYYY-MM-DD
    Year INTEGER NOT NULL,
    Quarter TEXT NOT NULL,                -- Q1..Q4
    MonthNumber INTEGER NOT NULL,
    MonthName TEXT NOT NULL,
    YearMonth TEXT NOT NULL,              -- YYYY-MM
    DayOfMonth INTEGER NOT NULL,
    DayName TEXT NOT NULL,
    IsWeekend INTEGER NOT NULL,           -- 0/1
    Season TEXT NOT NULL,                 -- Winter/Spring/Summer/Autumn (Rule D7)
    CohortPeriod TEXT NOT NULL            -- Dec-Aug Active / Sep-Nov Label / Out-of-Window (Rule D8)
);

CREATE TABLE Dim_Customer (
    CustomerKey INTEGER PRIMARY KEY,      -- -1 = Unidentified; 1..4372 = Registered (Rule D5)
    CustomerID TEXT NOT NULL,
    IdentificationStatus TEXT NOT NULL    -- 'Registered' | 'Unidentified'
);

CREATE TABLE Dim_Product (
    ProductKey INTEGER PRIMARY KEY,
    StockCode TEXT NOT NULL UNIQUE,       -- 3,958 uppercase-normalized SKUs (from 4,070 raw case-variants)
    Description TEXT NOT NULL,            -- Modal valid description ('No Description' if blank)
    ProductCategory TEXT NOT NULL,        -- 15 merchandise categories + 'Non-Merchandise / Fees' (Rule D10)
    Is_Merchandise INTEGER NOT NULL       -- 1 = 5-digit SKU or DCGS*; 0 = non-merchandise fees/vouchers (Rule D4)
);

CREATE TABLE Dim_Geography (
    CountryKey INTEGER PRIMARY KEY,
    Country TEXT NOT NULL UNIQUE,         -- 38 distinct values incl. 'Unspecified'
    Region TEXT NOT NULL,                 -- 13 sub-regions + Unspecified
    Continent TEXT NOT NULL,              -- 7 continents + Unspecified
    MarketScope TEXT NOT NULL             -- 'Domestic (UK)' | 'International' | 'Unspecified' (Rule K9)
);

CREATE TABLE Fact_Sales (
    SalesKey INTEGER PRIMARY KEY,
    DateKey INTEGER NOT NULL,
    CustomerKey INTEGER NOT NULL,
    ProductKey INTEGER NOT NULL,
    CountryKey INTEGER NOT NULL,
    InvoiceNo TEXT NOT NULL,              -- Degenerate dimension
    InvoiceTimestamp TEXT NOT NULL,
    HourOfDay INTEGER NOT NULL,
    Quantity INTEGER NOT NULL,
    UnitPrice REAL NOT NULL,
    LineTotal REAL NOT NULL,
    TransactionType TEXT NOT NULL,        -- 'Valid Sale' | 'Cancellation' | 'Adjustment' (Rule D3)
    Is_Merchandise INTEGER NOT NULL,      -- Rule D4
    Is_In_Window INTEGER NOT NULL,        -- 1 = 2010-12-01..2011-11-30; 0 = partial Dec 2011 (Rule D6)
    Is_Bulk_Pair INTEGER NOT NULL,        -- 1 = 541431/C541433 or 581483/C581484 (Rule D9)
    FOREIGN KEY (DateKey) REFERENCES Dim_Date(DateKey),
    FOREIGN KEY (CustomerKey) REFERENCES Dim_Customer(CustomerKey),
    FOREIGN KEY (ProductKey) REFERENCES Dim_Product(ProductKey),
    FOREIGN KEY (CountryKey) REFERENCES Dim_Geography(CountryKey)
);

CREATE INDEX idx_fact_date  ON Fact_Sales(DateKey);
CREATE INDEX idx_fact_cust  ON Fact_Sales(CustomerKey);
CREATE INDEX idx_fact_prod  ON Fact_Sales(ProductKey);
CREATE INDEX idx_fact_geo   ON Fact_Sales(CountryKey);
CREATE INDEX idx_fact_inv   ON Fact_Sales(InvoiceNo);
CREATE INDEX idx_fact_flags ON Fact_Sales(Is_In_Window, Is_Merchandise, TransactionType, Is_Bulk_Pair);
