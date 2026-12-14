import re
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

# ==========================================
# CONFIGURATION & PATHS (VS Code Safe)
# ==========================================
BASE_DIR = Path(__file__).resolve().parent
RAW_XLSX = next(
    (p for p in [
        BASE_DIR / "data" / "Online Retail.xlsx",
        BASE_DIR.parent / "online+retail" / "Online Retail.xlsx",
        BASE_DIR.parent / "data" / "Online Retail.xlsx",
        BASE_DIR / "Online Retail.xlsx",
    ] if p.exists()),
    BASE_DIR.parent / "online+retail" / "Online Retail.xlsx",
)
RAW_CSV = next(
    (p for p in [
        BASE_DIR / "data" / "Online Retail.csv",
        BASE_DIR.parent / "online+retail" / "Online Retail.csv",
        BASE_DIR.parent / "data" / "Online Retail.csv",
        BASE_DIR / "Online Retail.csv",
    ] if p.exists()),
    BASE_DIR.parent / "online+retail" / "Online Retail.csv",
)
OUT_DIR = BASE_DIR
DB_PATH = OUT_DIR / "gift_galore_dw.db"


# ==========================================
# 1. EXTRACT RAW DATA
# ==========================================
def load_raw_data() -> pd.DataFrame:
    if RAW_XLSX.exists():
        print(f"Loading raw Excel file: {RAW_XLSX} ...")
        df = pd.read_excel(RAW_XLSX, dtype={"InvoiceNo": str, "StockCode": str, "CustomerID": str})
    elif RAW_CSV.exists():
        print(f"Loading raw CSV file: {RAW_CSV} ...")
        df = pd.read_csv(RAW_CSV, dtype={"InvoiceNo": str, "StockCode": str, "CustomerID": str}, encoding="ISO-8859-1")
    else:
        raise FileNotFoundError(
            f"Place 'Online Retail.xlsx' or 'Online Retail.csv' in '{BASE_DIR.parent / 'online+retail'}' or '{BASE_DIR / 'data'}'."
        )

    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    print(f"[Step 1] Raw rows loaded: {len(df):,} | Date Range: {df['InvoiceDate'].min()} to {df['InvoiceDate'].max()}")
    return df


# ==========================================
# 2. GEOGRAPHY HIERARCHY (Country -> Region -> Continent -> MarketScope)
# ==========================================
GEO_HIERARCHY = {
    "Australia": ("Oceania", "Oceania", "International"),
    "Austria": ("Western Europe", "Europe", "International"),
    "Bahrain": ("Middle East", "Asia", "International"),
    "Belgium": ("Western Europe", "Europe", "International"),
    "Brazil": ("South America", "South America", "International"),
    "Canada": ("North America", "North America", "International"),
    "Channel Islands": ("Western Europe", "Europe", "International"),
    "Cyprus": ("Southern Europe", "Europe", "International"),
    "Czech Republic": ("Eastern Europe", "Europe", "International"),
    "Denmark": ("Northern Europe", "Europe", "International"),
    "EIRE": ("Western Europe", "Europe", "International"),
    "European Community": ("European Community Group", "Europe", "International"),
    "Finland": ("Northern Europe", "Europe", "International"),
    "France": ("Western Europe", "Europe", "International"),
    "Germany": ("Western Europe", "Europe", "International"),
    "Greece": ("Southern Europe", "Europe", "International"),
    "Hong Kong": ("East Asia", "Asia", "International"),
    "Iceland": ("Northern Europe", "Europe", "International"),
    "Israel": ("Middle East", "Asia", "International"),
    "Italy": ("Southern Europe", "Europe", "International"),
    "Japan": ("East Asia", "Asia", "International"),
    "Lebanon": ("Middle East", "Asia", "International"),
    "Lithuania": ("Northern Europe", "Europe", "International"),
    "Malta": ("Southern Europe", "Europe", "International"),
    "Netherlands": ("Western Europe", "Europe", "International"),
    "Norway": ("Northern Europe", "Europe", "International"),
    "Poland": ("Eastern Europe", "Europe", "International"),
    "Portugal": ("Southern Europe", "Europe", "International"),
    "RSA": ("Southern Africa", "Africa", "International"),
    "Saudi Arabia": ("Middle East", "Asia", "International"),
    "Singapore": ("Southeast Asia", "Asia", "International"),
    "Spain": ("Southern Europe", "Europe", "International"),
    "Sweden": ("Northern Europe", "Europe", "International"),
    "Switzerland": ("Western Europe", "Europe", "International"),
    "USA": ("North America", "North America", "International"),
    "United Arab Emirates": ("Middle East", "Asia", "International"),
    "United Kingdom": ("United Kingdom", "Europe", "Domestic (UK)"),
    "Unspecified": ("Unspecified", "Unspecified", "Unspecified"),
}


def map_geography(country: str) -> tuple:
    if country in GEO_HIERARCHY:
        return GEO_HIERARCHY[country]
    return ("Other International", "Other", "International")


# ==========================================
# 3. PRODUCT TAXONOMY (15 Merchandise Categories + 1 Non-Merchandise = 16 Total - Rule D10)
# ==========================================
def classify_product_category(desc: str, is_merch: int) -> str:
    if is_merch == 0:
        return "Non-Merchandise / Fees"
    if not desc or desc == "No Description":
        return "Unclassified Merchandise"

    d = desc.upper()
    if any(k in d for k in ["CANDLE", "LANTERN", "LIGHT", "LAMP", "T-LIGHT", "TEALIGHT", "NIGHT LIGHT", "TORCH"]):
        return "Lighting & Candles"
    if any(k in d for k in ["CHRISTMAS", "XMAS", "EASTER", "HALLOWEEN", "PARTY", "BUNTING", "GARLAND", "BALLOON", "TREE", "SANTA", "REINDEER"]):
        return "Seasonal & Party"
    if any(k in d for k in ["MUG", "CUP", "PLATE", "BOWL", "CAKE", "TEA", "COFFEE", "KITCHEN", "PANTRY", "SPOON", "FORK", "KNIFE", "CUTLERY", "APRON", "NAPKIN", "JAR", "BOTTLE", "TIN", "TRAY", "COASTER", "EGG", "BREAD", "SUGAR", "MILK"]):
        return "Kitchen & Dining"
    if any(k in d for k in ["BAG", "SHOPPER", "TOTE", "PURSE", "WALLET", "LUGGAGE", "POUCH", "BACKPACK", "RUCKSACK", "HANDBAG", "WASHBAG", "UMBRELLA"]):
        return "Bags & Travel"
    if any(k in d for k in ["CARD", "PAPER", "NOTEBOOK", "PENCIL", "PEN", "WRAP", "TAPE", "STICKER", "RIBBON", "TAG", "BOOK", "DIARY", "CALENDAR", "ENVELOPE", "ERASER", "RULER", "CHALKBOARD"]):
        return "Stationery & Paper"
    if any(k in d for k in ["CUSHION", "PILLOW", "BLANKET", "THROWN", "TOWEL", "RUG", "MAT", "FABRIC", "FELT", "QUILT"]):
        return "Home Textiles"
    if any(k in d for k in ["SOAP", "BATH", "HAND CREAM", "LIP BALM", "MIRROR", "COMB", "BRUSH", "COSMETIC", "MAKE UP"]):
        return "Personal Care"
    if any(k in d for k in ["INCENSE", "FRAGRANCE", "SCENTED", "DIFFUSER", "POT POURRI", "LAVENDER"]):
        return "Home Fragrance"
    if any(k in d for k in ["GARDEN", "BIRD", "FLOWER", "PLANT", "POT", "WATERING", "SEED", "BUTTERFLY", "BEE", "OWL", "HERB", "GNOME"]):
        return "Garden & Outdoor"
    if any(k in d for k in ["GAME", "TOY", "DOLL", "PUZZLE", "PLAY", "KIDS", "CHILDREN", "SKITTLES", "DOMINOES", "MARBLES", "SPINNING TOP", "HARMONICA"]):
        return "Toys & Games"
    if any(k in d for k in ["NECKLACE", "BRACELET", "RING", "EARRINGS", "BROOCH", "SCARF", "HAIR", "CHARM", "BADGE", "KEYRING", "KEY FOB"]):
        return "Fashion & Accessories"
    if any(k in d for k in ["SWEET", "CHOCOLATE", "CANDY", "BISCUIT", "POPCORN", "MARSHMALLOW", "JAM"]):
        return "Food & Sweets"
    if any(k in d for k in ["SIGN", "FRAME", "CLOCK", "VASE", "HEART", "HANGING", "WALL", "PLAQUE", "HOOK", "DOORSTOP", "BOX", "BASKET", "DRAWER", "CABINET", "HOLDER", "STAND", "ORNAMENT", "PICTURE"]):
        return "Home Décor"
    return "Novelty & Gifts"


# ==========================================
# 4. MAIN ETL PIPELINE (Rules D1 - D14)
# ==========================================
def run_etl():
    raw_df = load_raw_data()

    # Step 2: Exact Deduplication (Rule D2)
    df = raw_df.drop_duplicates().copy()
    dups_removed = len(raw_df) - len(df)
    print(f"[Step 2] Deduplication (Rule D2): {dups_removed:,} exact duplicates removed -> {len(df):,} rows retained.")

    # Step 3: String Normalization (Rule D10)
    df["InvoiceNo_Clean"] = df["InvoiceNo"].astype(str).str.strip().str.upper()
    df["StockCode_Clean"] = df["StockCode"].astype(str).str.strip().str.upper()
    df["Country_Clean"] = df["Country"].fillna("Unspecified").astype(str).str.strip()
    df["Description_Clean"] = df["Description"].fillna("").astype(str).str.strip()
    df.loc[df["Description_Clean"] == "", "Description_Clean"] = "No Description"

    # Clean CustomerID strings (handle floats like '17850.0' if read via pandas)
    cust_clean = df["CustomerID"].fillna("").astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    df["CustomerID_Clean"] = np.where(cust_clean == "", "Unidentified", cust_clean)

    # Step 4: Transaction Classification (Rule D3)
    cond_cancel = df["InvoiceNo_Clean"].str.startswith("C")
    cond_adjust = (~cond_cancel) & (
        df["InvoiceNo_Clean"].str.startswith("A") | (df["Quantity"] <= 0) | (df["UnitPrice"] <= 0)
    )
    df["TransactionType"] = np.select(
        [cond_cancel, cond_adjust],
        ["Cancellation", "Adjustment"],
        default="Valid Sale"
    )
    print(f"[Step 4] TransactionType (Rule D3): {df['TransactionType'].value_counts().to_dict()}")

    # Step 5: Merchandise Classification (Rule D4)
    is_standard_sku = df["StockCode_Clean"].str.match(r"^[0-9]{5}[A-Z0-9]*$")
    is_dcgs_gift = df["StockCode_Clean"].str.match(r"^DCGS[A-Z0-9]+$")
    df["Is_Merchandise"] = np.where(is_standard_sku | is_dcgs_gift, 1, 0)
    print(f"[Step 5] Merchandise Flag (Rule D4): Merch={(df['Is_Merchandise']==1).sum():,}, Non-Merch={(df['Is_Merchandise']==0).sum():,}")

    # Step 6: Time Window & Bulk-Pair Flags (Rules D6 & D9)
    df["Is_In_Window"] = np.where(
        (df["InvoiceDate"] >= "2010-12-01") & (df["InvoiceDate"] < "2011-12-01"), 1, 0
    )
    bulk_invoices = {"541431", "C541433", "581483", "C581484"}
    df["Is_Bulk_Pair"] = np.where(df["InvoiceNo_Clean"].isin(bulk_invoices), 1, 0)
    df["LineTotal"] = (df["Quantity"] * df["UnitPrice"]).round(4)

    # ==========================================
    # BUILD DIMENSION TABLES
    # ==========================================

    # --- A. Dim_Date (Rules D7 & D8) ---
    unique_dates = pd.Series(df["InvoiceDate"].dt.date.unique()).sort_values().reset_index(drop=True)
    dim_date = pd.DataFrame({"FullDate": pd.to_datetime(unique_dates)})
    dim_date["DateKey"] = dim_date["FullDate"].dt.strftime("%Y%m%d").astype(int)
    dim_date["Year"] = dim_date["FullDate"].dt.year
    dim_date["Quarter"] = "Q" + dim_date["FullDate"].dt.quarter.astype(str)
    dim_date["MonthNumber"] = dim_date["FullDate"].dt.month
    dim_date["MonthName"] = dim_date["FullDate"].dt.month_name()
    dim_date["YearMonth"] = dim_date["FullDate"].dt.strftime("%Y-%m")
    dim_date["DayOfMonth"] = dim_date["FullDate"].dt.day
    dim_date["DayName"] = dim_date["FullDate"].dt.day_name()
    dim_date["IsWeekend"] = dim_date["FullDate"].dt.dayofweek.isin([5, 6]).astype(int)

    def get_season(m: int) -> str:
        if m in (12, 1, 2):
            return "Winter"
        if m in (3, 4, 5):
            return "Spring"
        if m in (6, 7, 8):
            return "Summer"
        return "Autumn"

    def get_cohort(dt: pd.Timestamp) -> str:
        if dt < pd.Timestamp("2011-09-01"):
            return "Dec-Aug Active"
        if dt < pd.Timestamp("2011-12-01"):
            return "Sep-Nov Label"
        return "Out-of-Window"

    dim_date["Season"] = dim_date["MonthNumber"].apply(get_season)
    dim_date["CohortPeriod"] = dim_date["FullDate"].apply(get_cohort)
    dim_date["FullDate"] = dim_date["FullDate"].dt.strftime("%Y-%m-%d")
    dim_date = dim_date[
        ["DateKey", "FullDate", "Year", "Quarter", "MonthNumber", "MonthName",
         "YearMonth", "DayOfMonth", "DayName", "IsWeekend", "Season", "CohortPeriod"]
    ]

    # --- B. Dim_Customer (Rules D5 & D11) ---
    reg_ids = sorted(df.loc[df["CustomerID_Clean"] != "Unidentified", "CustomerID_Clean"].unique())
    dim_customer = pd.DataFrame({
        "CustomerKey": [-1] + list(range(1, len(reg_ids) + 1)),
        "CustomerID": ["Unidentified"] + reg_ids,
        "IdentificationStatus": ["Unidentified"] + ["Registered"] * len(reg_ids)
    })
    cust_map = dict(zip(dim_customer["CustomerID"], dim_customer["CustomerKey"]))

    # --- C. Dim_Product (Rules D4 & D10 - 15 Merchandise Categories + Non-Merchandise / Fees) ---
    valid_desc_df = df[df["Description_Clean"] != "No Description"]
    modal_desc = (
        valid_desc_df.groupby("StockCode_Clean")["Description_Clean"]
        .agg(lambda s: s.value_counts().index[0])
        .to_dict()
    )
    prod_base = (
        df[["StockCode_Clean", "Is_Merchandise"]]
        .drop_duplicates(subset=["StockCode_Clean"])
        .sort_values("StockCode_Clean")
        .reset_index(drop=True)
    )
    prod_base.insert(0, "ProductKey", range(1, len(prod_base) + 1))
    prod_base.rename(columns={"StockCode_Clean": "StockCode"}, inplace=True)
    prod_base["Description"] = prod_base["StockCode"].map(modal_desc).fillna("No Description")
    prod_base["ProductCategory"] = [
        classify_product_category(desc, m)
        for desc, m in zip(prod_base["Description"], prod_base["Is_Merchandise"])
    ]
    dim_product = prod_base[["ProductKey", "StockCode", "Description", "ProductCategory", "Is_Merchandise"]]
    prod_map = dict(zip(dim_product["StockCode"], dim_product["ProductKey"]))

    # --- D. Dim_Geography (Country -> Region -> Continent -> MarketScope) ---
    countries = sorted(df["Country_Clean"].unique())
    geo_rows = []
    for idx, c in enumerate(countries, start=1):
        reg, cont, scope = map_geography(c)
        geo_rows.append({
            "CountryKey": idx,
            "Country": c,
            "Region": reg,
            "Continent": cont,
            "MarketScope": scope
        })
    dim_geography = pd.DataFrame(geo_rows)
    geo_map = dict(zip(dim_geography["Country"], dim_geography["CountryKey"]))

    # ==========================================
    # BUILD FACT TABLE (Fact_Sales)
    # ==========================================
    fact_sales = pd.DataFrame({
        "SalesKey": range(1, len(df) + 1),
        "DateKey": df["InvoiceDate"].dt.strftime("%Y%m%d").astype(int),
        "CustomerKey": df["CustomerID_Clean"].map(cust_map),
        "ProductKey": df["StockCode_Clean"].map(prod_map),
        "CountryKey": df["Country_Clean"].map(geo_map),
        "InvoiceNo": df["InvoiceNo_Clean"],
        "InvoiceTimestamp": df["InvoiceDate"].dt.strftime("%Y-%m-%d %H:%M:%S"),
        "HourOfDay": df["InvoiceDate"].dt.hour,
        "Quantity": df["Quantity"].astype(int),
        "UnitPrice": df["UnitPrice"].astype(float),
        "LineTotal": df["LineTotal"].astype(float),
        "TransactionType": df["TransactionType"],
        "Is_Merchandise": df["Is_Merchandise"].astype(int),
        "Is_In_Window": df["Is_In_Window"].astype(int),
        "Is_Bulk_Pair": df["Is_Bulk_Pair"].astype(int),
    })

    # ==========================================
    # WRITE TO SQLITE DATA WAREHOUSE (Rule D13)
    # ==========================================
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")

    conn.executescript("""
    CREATE TABLE Dim_Date (
        DateKey INTEGER PRIMARY KEY,
        FullDate TEXT NOT NULL,
        Year INTEGER NOT NULL,
        Quarter TEXT NOT NULL,
        MonthNumber INTEGER NOT NULL,
        MonthName TEXT NOT NULL,
        YearMonth TEXT NOT NULL,
        DayOfMonth INTEGER NOT NULL,
        DayName TEXT NOT NULL,
        IsWeekend INTEGER NOT NULL,
        Season TEXT NOT NULL,
        CohortPeriod TEXT NOT NULL
    );

    CREATE TABLE Dim_Customer (
        CustomerKey INTEGER PRIMARY KEY,
        CustomerID TEXT NOT NULL,
        IdentificationStatus TEXT NOT NULL
    );

    CREATE TABLE Dim_Product (
        ProductKey INTEGER PRIMARY KEY,
        StockCode TEXT NOT NULL UNIQUE,
        Description TEXT NOT NULL,
        ProductCategory TEXT NOT NULL,
        Is_Merchandise INTEGER NOT NULL
    );

    CREATE TABLE Dim_Geography (
        CountryKey INTEGER PRIMARY KEY,
        Country TEXT NOT NULL UNIQUE,
        Region TEXT NOT NULL,
        Continent TEXT NOT NULL,
        MarketScope TEXT NOT NULL
    );

    CREATE TABLE Fact_Sales (
        SalesKey INTEGER PRIMARY KEY,
        DateKey INTEGER NOT NULL,
        CustomerKey INTEGER NOT NULL,
        ProductKey INTEGER NOT NULL,
        CountryKey INTEGER NOT NULL,
        InvoiceNo TEXT NOT NULL,
        InvoiceTimestamp TEXT NOT NULL,
        HourOfDay INTEGER NOT NULL,
        Quantity INTEGER NOT NULL,
        UnitPrice REAL NOT NULL,
        LineTotal REAL NOT NULL,
        TransactionType TEXT NOT NULL,
        Is_Merchandise INTEGER NOT NULL,
        Is_In_Window INTEGER NOT NULL,
        Is_Bulk_Pair INTEGER NOT NULL,
        FOREIGN KEY (DateKey) REFERENCES Dim_Date(DateKey),
        FOREIGN KEY (CustomerKey) REFERENCES Dim_Customer(CustomerKey),
        FOREIGN KEY (ProductKey) REFERENCES Dim_Product(ProductKey),
        FOREIGN KEY (CountryKey) REFERENCES Dim_Geography(CountryKey)
    );
    """)

    dim_date.to_sql("Dim_Date", conn, if_exists="append", index=False)
    dim_customer.to_sql("Dim_Customer", conn, if_exists="append", index=False)
    dim_product.to_sql("Dim_Product", conn, if_exists="append", index=False)
    dim_geography.to_sql("Dim_Geography", conn, if_exists="append", index=False)
    fact_sales.to_sql("Fact_Sales", conn, if_exists="append", index=False)

    conn.executescript("""
    CREATE INDEX idx_fact_date ON Fact_Sales(DateKey);
    CREATE INDEX idx_fact_cust ON Fact_Sales(CustomerKey);
    CREATE INDEX idx_fact_prod ON Fact_Sales(ProductKey);
    CREATE INDEX idx_fact_geo ON Fact_Sales(CountryKey);
    CREATE INDEX idx_fact_inv ON Fact_Sales(InvoiceNo);
    CREATE INDEX idx_fact_flags ON Fact_Sales(Is_In_Window, Is_Merchandise, TransactionType, Is_Bulk_Pair);
    """)
    conn.commit()

    # Export clean CSVs for Pandas / R / BI tools
    dim_date.to_csv(OUT_DIR / "Dim_Date.csv", index=False)
    dim_customer.to_csv(OUT_DIR / "Dim_Customer.csv", index=False)
    dim_product.to_csv(OUT_DIR / "Dim_Product.csv", index=False)
    dim_geography.to_csv(OUT_DIR / "Dim_Geography.csv", index=False)
    fact_sales.to_csv(OUT_DIR / "Fact_Sales.csv", index=False)

    # Export Formal D14 Governance Change Log
    d14_log = pd.DataFrame([
        {"ChangeID": "D10-P1", "Change": "16-Category Retail Product Taxonomy & SKU Case Normalization", "Reason": "Normalize 4,070 raw case-variant StockCodes into 3,958 canonical SKUs via uppercasing and classify into retail giftware categories", "Impact": "Dim_Product holds 3,958 canonical SKUs across 15 merchandise categories (14 themes + Unclassified Merchandise) plus Non-Merchandise / Fees", "Version": "2.1", "Approval": "Approved for Stage 3"},
        {"ChangeID": "D04-R1", "Change": "Include DCGSSBOY & DCGSSGIRL in Rule D4 Merchandise Regex", "Reason": "Previous regex ^DCGS[0-9]+[A-Z]*$ excluded DCGSSBOY (Boys Party Bag) and DCGSSGIRL (Girls Party Bag), causing -£291.69 K1 variance", "Impact": "Updated regex to ^DCGS[A-Z0-9]+$; restored exact Stage 1 Non-Merchandise count (2,944), K1 (£9,330,918.60), and K4 (£508.14)", "Version": "2.1", "Approval": "Approved for Stage 3"},
        {"ChangeID": "D10-G1", "Change": "4-Level Geography Hierarchy", "Reason": "Support regional, continental, and international market roll-ups while isolating Unspecified", "Impact": "Added Region, Continent, and MarketScope to Dim_Geography", "Version": "2.0", "Approval": "Approved for Stage 3"},
        {"ChangeID": "D08-D1", "Change": "Calendar & Cohort Dimension", "Reason": "Support meteorological season slicing and Sep-Nov retention labeling (K7)", "Impact": "Created Dim_Date with Season and CohortPeriod attributes", "Version": "2.0", "Approval": "Approved for Stage 3"},
        {"ChangeID": "D09-F1", "Change": "Bulk-Pair Sensitivity Flag", "Reason": "Isolate Jan & Dec 2011 single-item bulk reversals (541431/C541433, 581483/C581484)", "Impact": "Added Is_Bulk_Pair flag on Fact_Sales for K3/K4 sensitivity toggles", "Version": "2.0", "Approval": "Approved for Stage 3"},
        {"ChangeID": "D06-K6", "Change": "Standardize K6 Customer Eligibility to Valid-Purchase Buyers", "Reason": "28 registered accounts had cancellations only in-window with zero valid purchases, pulling K6 below Stage 1 baseline", "Impact": "Gate 2 K6 restricted to the 4,293 registered customers with >=1 Valid Sale invoice (Med £632.04 / P95 £5,536.46 / P99 £16,668.93)", "Version": "2.1", "Approval": "Approved for Stage 3"},
        {"ChangeID": "D14-K10", "Change": "Add K10 Market Concentration Validation to Gate 2", "Reason": "Stage 1 Section 6/7 defines K10 (Top-1/Top-3 concentration & Unidentified coverage) but Stage 2 v2.0 omitted it from Gate 2", "Impact": "Added K10 country concentration and CustomerID coverage verification to acceptance gates", "Version": "2.1", "Approval": "Approved for Stage 3"},
        {"ChangeID": "D13-S1", "Change": "SQLite ROLAP Star Schema", "Reason": "Provide indexed single-file relational warehouse + CSV exports for Stage 3+", "Impact": "Generated gift_galore_dw.db and 5 Star Schema CSV tables", "Version": "2.0", "Approval": "Approved for Stage 3"}
    ])
    d14_log.to_csv(OUT_DIR / "D14_Change_Log.csv", index=False)

    # Run Mandatory Acceptance Gates (Section 11)
    run_acceptance_gates(conn, df)
    conn.close()
    print(f"\nUnified Warehouse successfully built at: {DB_PATH}")


# ==========================================
# 5. ACCEPTANCE GATES (Section 11)
# ==========================================
def run_acceptance_gates(conn: sqlite3.Connection, df: pd.DataFrame):
    print("\n" + "=" * 65)
    print("STAGE 2 ACCEPTANCE GATES RECONCILIATION (SECTION 11)")
    print("=" * 65)

    # --- GATE 1: ROW-COUNT AUDIT ---
    total_rows = pd.read_sql("SELECT COUNT(*) AS n FROM Fact_Sales", conn)["n"].iloc[0]
    c_rows = pd.read_sql("SELECT COUNT(*) AS n FROM Fact_Sales WHERE TransactionType = 'Cancellation'", conn)["n"].iloc[0]
    zero_price = (df["UnitPrice"] == 0).sum()
    zero_price_all_pos = ((df["UnitPrice"] == 0) & (df["Quantity"] > 0)).sum()
    zero_price_merch = ((df["UnitPrice"] == 0) & (df["Is_Merchandise"] == 1)).sum()
    zero_price_merch_pos = ((df["UnitPrice"] == 0) & (df["Is_Merchandise"] == 1) & (df["Quantity"] > 0)).sum()
    non_merch = pd.read_sql("SELECT COUNT(*) AS n FROM Fact_Sales WHERE Is_Merchandise = 0", conn)["n"].iloc[0]

    print("\n--- GATE 1: DEDUPLICATED ROW AUDIT ---")
    print(f"Total Warehouse Rows : {total_rows:,} (Target: 536,641)")
    print(f"C-Prefixed Rows      : {c_rows:,} (Target: 9,251)")
    print(f"Zero-Price Rows      : {zero_price:,} (Target: 2,510 | All Pos Qty: {zero_price_all_pos:,} | Merch: {zero_price_merch:,} [Pos: {zero_price_merch_pos:,} / Neg: {zero_price_merch - zero_price_merch_pos:,}])")
    print(f"Non-Merchandise Rows : {non_merch:,} (Target: 2,944)")

    # --- GATE 2: KPI BASELINE RECONCILIATION (K1 - K10) ---
    print("\n--- GATE 2: KPI BASELINE RECONCILIATION (K1-K10) ---")

    k1 = pd.read_sql("""
        SELECT ROUND(SUM(LineTotal), 2) AS val
        FROM Fact_Sales
        WHERE Is_In_Window = 1 AND Is_Merchandise = 1
          AND TransactionType IN ('Valid Sale', 'Cancellation')
    """, conn)["val"].iloc[0]
    print(f"K1 Net Merchandise Revenue : £{k1:,.2f} (Target: £9,330,918.60)")

    k2_df = pd.read_sql("""
        SELECT
            COUNT(DISTINCT CASE WHEN TransactionType = 'Cancellation' THEN InvoiceNo END) AS c_inv,
            COUNT(DISTINCT CASE WHEN TransactionType = 'Valid Sale' THEN InvoiceNo END) AS v_inv
        FROM Fact_Sales
        WHERE Is_In_Window = 1 AND Is_Merchandise = 1
    """, conn)
    k2 = round(k2_df["c_inv"].iloc[0] / k2_df["v_inv"].iloc[0] * 100, 2)
    print(f"K2 Credit-Note Rate        : {k2:.2f}% [{k2_df['c_inv'].iloc[0]:,} / {k2_df['v_inv'].iloc[0]:,}] (Target: 17.33%)")

    k3_df = pd.read_sql("""
        SELECT
            ABS(SUM(CASE WHEN TransactionType = 'Cancellation' THEN LineTotal ELSE 0 END)) AS cancel_abs,
            SUM(CASE WHEN TransactionType = 'Valid Sale' THEN LineTotal ELSE 0 END) AS gross_val,
            ABS(SUM(CASE WHEN TransactionType = 'Cancellation' AND Is_Bulk_Pair = 0 THEN LineTotal ELSE 0 END)) AS cancel_nobulk,
            SUM(CASE WHEN TransactionType = 'Valid Sale' AND Is_Bulk_Pair = 0 THEN LineTotal ELSE 0 END) AS gross_nobulk
        FROM Fact_Sales
        WHERE Is_In_Window = 1 AND Is_Merchandise = 1
    """, conn)
    k3_all = round(k3_df["cancel_abs"].iloc[0] / k3_df["gross_val"].iloc[0] * 100, 2)
    k3_nb = round(k3_df["cancel_nobulk"].iloc[0] / k3_df["gross_nobulk"].iloc[0] * 100, 2)
    print(f"K3 Merchandise Leakage     : {k3_all:.2f}% | Excl. Jan Bulk: {k3_nb:.2f}% (Targets: 3.13% | 2.35%)")

    k4 = round(k3_df["gross_val"].iloc[0] / k2_df["v_inv"].iloc[0], 2)
    k4_nobulk = round(k3_df["gross_nobulk"].iloc[0] / (k2_df["v_inv"].iloc[0] - 1), 2)
    print(f"K4 AOV                     : £{k4:,.2f} | Excl. Jan Bulk: £{k4_nobulk:,.2f} (Targets: £508.14 | £504.09)")

    k5_df = pd.read_sql("""
        SELECT CustomerKey, COUNT(DISTINCT InvoiceNo) AS inv_cnt
        FROM Fact_Sales
        WHERE Is_In_Window = 1 AND Is_Merchandise = 1
          AND TransactionType = 'Valid Sale' AND CustomerKey != -1
        GROUP BY CustomerKey
    """, conn)
    k5 = round((k5_df["inv_cnt"] >= 2).mean() * 100, 2)
    print(f"K5 Customer Repeat Rate    : {k5:.2f}% (Target: 63.87%)")

    k6_df = pd.read_sql("""
        SELECT CustomerKey, SUM(LineTotal) AS net_val
        FROM Fact_Sales
        WHERE Is_In_Window = 1 AND Is_Merchandise = 1
          AND TransactionType IN ('Valid Sale', 'Cancellation')
          AND CustomerKey IN (
              SELECT DISTINCT CustomerKey
              FROM Fact_Sales
              WHERE Is_In_Window = 1 AND Is_Merchandise = 1
                AND TransactionType = 'Valid Sale' AND CustomerKey != -1
          )
        GROUP BY CustomerKey
    """, conn)
    print(f"K6 Observed Customer Value : Median £{k6_df['net_val'].median():,.2f} | P95 £{np.percentile(k6_df['net_val'], 95):,.2f} | P99 £{np.percentile(k6_df['net_val'], 99):,.2f} (Targets: £632.04 | £5,536.46 | £16,668.93 | n={len(k6_df):,})")

    k7_df = pd.read_sql("""
        SELECT
            COUNT(DISTINCT CASE WHEN d.CohortPeriod = 'Dec-Aug Active' THEN f.CustomerKey END) AS active_base,
            COUNT(DISTINCT CASE WHEN d.CohortPeriod = 'Dec-Aug Active'
                                 AND f.CustomerKey IN (
                                     SELECT DISTINCT f2.CustomerKey
                                     FROM Fact_Sales f2
                                     JOIN Dim_Date d2 ON f2.DateKey = d2.DateKey
                                     WHERE f2.Is_In_Window = 1 AND f2.Is_Merchandise = 1
                                       AND f2.TransactionType = 'Valid Sale'
                                       AND f2.CustomerKey != -1
                                       AND d2.CohortPeriod = 'Sep-Nov Label'
                                 ) THEN f.CustomerKey END) AS returned
        FROM Fact_Sales f
        JOIN Dim_Date d ON f.DateKey = d.DateKey
        WHERE f.Is_In_Window = 1 AND f.Is_Merchandise = 1
          AND f.TransactionType = 'Valid Sale' AND f.CustomerKey != -1
    """, conn)
    k7 = round((1 - k7_df["returned"].iloc[0] / k7_df["active_base"].iloc[0]) * 100, 2)
    print(f"K7 Autumn Non-Return Rate  : {k7:.2f}% (Target: 43.69%)")

    k8_df = pd.read_sql("""
        SELECT InvoiceNo, COUNT(DISTINCT ProductKey) AS sku_cnt
        FROM Fact_Sales
        WHERE Is_In_Window = 1 AND Is_Merchandise = 1 AND TransactionType = 'Valid Sale'
        GROUP BY InvoiceNo
    """, conn)
    print(f"K8 Basket Size             : Mean {k8_df['sku_cnt'].mean():.2f} | Med {k8_df['sku_cnt'].median():.0f} | <=5 SKUs {(k8_df['sku_cnt']<=5).mean()*100:.2f}% | 1-SKU {(k8_df['sku_cnt']==1).mean()*100:.2f}%")

    k9_df = pd.read_sql("""
        SELECT
            SUM(CASE WHEN g.MarketScope = 'International' THEN f.LineTotal ELSE 0 END) AS intl_rev,
            SUM(f.LineTotal) AS tot_rev
        FROM Fact_Sales f
        JOIN Dim_Geography g ON f.CountryKey = g.CountryKey
        WHERE f.Is_In_Window = 1 AND f.Is_Merchandise = 1
          AND f.TransactionType IN ('Valid Sale', 'Cancellation')
    """, conn)
    k9 = round(k9_df["intl_rev"].iloc[0] / k9_df["tot_rev"].iloc[0] * 100, 2)
    print(f"K9 International Share     : {k9:.2f}% (Target: 15.47%)")

    # K10 Market Concentration & Unidentified Revenue Share (Stage 1 Section 6 & 7)
    k10_df = pd.read_sql("""
        SELECT g.Country, f.CustomerKey, SUM(f.LineTotal) AS net_val
        FROM Fact_Sales f
        JOIN Dim_Geography g ON f.CountryKey = g.CountryKey
        WHERE f.Is_In_Window = 1 AND f.Is_Merchandise = 1
          AND f.TransactionType IN ('Valid Sale', 'Cancellation')
          AND g.Country IN ('Netherlands', 'Australia', 'EIRE', 'Germany', 'France', 'United Kingdom')
        GROUP BY g.Country, f.CustomerKey
    """, conn)
    k10_targets = {
        "Netherlands": (98.3, None, 0.00),
        "Australia": (90.3, None, 0.00),
        "EIRE": (None, 95.1, 4.90),
        "Germany": (7.4, None, 0.00),
        "France": (10.6, None, 0.39),
        "United Kingdom": (None, None, 17.47),
    }
    print("K10 Market Concentration   :")
    for country, (t1_tgt, t3_tgt, unid_tgt) in k10_targets.items():
        sub = k10_df[k10_df["Country"] == country]
        tot_k1 = sub["net_val"].sum()
        unid_rev = sub.loc[sub["CustomerKey"] == -1, "net_val"].sum()
        reg_sorted = sub[sub["CustomerKey"] != -1].sort_values("net_val", ascending=False)["net_val"]
        top1_pct = round(reg_sorted.iloc[0] / tot_k1 * 100, 1) if len(reg_sorted) >= 1 else 0.0
        top3_pct = round(reg_sorted.iloc[:3].sum() / tot_k1 * 100, 1) if len(reg_sorted) >= 3 else 0.0
        unid_pct = round(unid_rev / tot_k1 * 100, 2)
        print(
            f"   {country:15s} | Top-1={top1_pct:5.1f}% (Tgt: {t1_tgt if t1_tgt is not None else '—'})"
            f" | Top-3={top3_pct:5.1f}% (Tgt: {t3_tgt if t3_tgt is not None else '—'})"
            f" | Unid={unid_pct:5.2f}% (Tgt: {unid_tgt:5.2f}%)"
        )

    # --- GATE 3: COMPLETE ZERO-PRICE MERCHANDISE AUDIT SUITE (Section 9) ---
    print("\n--- GATE 3: ZERO-PRICE MERCHANDISE AUDIT PROFILE (SECTION 9) ---")
    zp_summary = pd.read_sql("""
        SELECT
            CASE WHEN Quantity > 0 THEN 'Positive Qty (Promo/Bundle Candidate)'
                 ELSE 'Negative/Zero Qty (Write-off)' END AS QtyBucket,
            COUNT(*) AS LineCount,
            COUNT(DISTINCT InvoiceNo) AS DistinctInvoices,
            COUNT(DISTINCT ProductKey) AS DistinctSKUs,
            SUM(CASE WHEN CustomerKey != -1 THEN 1 ELSE 0 END) AS RegisteredLines,
            SUM(CASE WHEN CustomerKey = -1 THEN 1 ELSE 0 END) AS UnidentifiedLines
        FROM Fact_Sales
        WHERE UnitPrice = 0 AND Is_Merchandise = 1
        GROUP BY QtyBucket
    """, conn)
    print(zp_summary.to_string(index=False))
    zp_summary.to_csv(OUT_DIR / "zero_price_merchandise_audit.csv", index=False)

    # Line-level positive-quantity zero-price audit detail (merged from Jass)
    zp_detail = pd.read_sql("""
        SELECT
            f.SalesKey, f.InvoiceNo, p.StockCode, p.Description, p.ProductCategory,
            f.Quantity, f.InvoiceTimestamp, f.UnitPrice,
            c.CustomerID, c.IdentificationStatus, g.Country,
            f.Is_In_Window, d.Season
        FROM Fact_Sales f
        JOIN Dim_Product p ON f.ProductKey = p.ProductKey
        JOIN Dim_Customer c ON f.CustomerKey = c.CustomerKey
        JOIN Dim_Geography g ON f.CountryKey = g.CountryKey
        JOIN Dim_Date d ON f.DateKey = d.DateKey
        WHERE f.UnitPrice = 0 AND f.Is_Merchandise = 1 AND f.Quantity > 0
        ORDER BY f.InvoiceTimestamp
    """, conn)
    zp_detail.to_csv(OUT_DIR / "zero_price_audit_detail.csv", index=False)

    # SKU-level zero-price product profile (merged from Jass)
    zp_sku_profile = (
        zp_detail.groupby(["StockCode", "Description", "ProductCategory"], as_index=False)
        .agg(
            LineCount=("SalesKey", "count"),
            DistinctInvoices=("InvoiceNo", "nunique"),
            TotalQuantity=("Quantity", "sum"),
            RegisteredLines=("IdentificationStatus", lambda s: (s == "Registered").sum()),
            UnidentifiedLines=("IdentificationStatus", lambda s: (s == "Unidentified").sum()),
        )
        .sort_values(["LineCount", "TotalQuantity"], ascending=[False, False])
    )
    zp_sku_profile.to_csv(OUT_DIR / "zero_price_product_profile.csv", index=False)
    print(f"Exported Gate 3 Detail ({len(zp_detail):,} rows) & SKU Profile ({len(zp_sku_profile):,} unique SKUs).")


if __name__ == "__main__":
    run_etl()