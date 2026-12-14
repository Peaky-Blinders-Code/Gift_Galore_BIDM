
# Gift Galore
## Business Intelligence & Data Mining Dashboard

### Project Overview
Gift Galore is an interactive Business Intelligence and Data Mining Dashboard developed using Python and Streamlit.

The dashboard provides insights into sales performance, customer behavior, product performance, geographical markets, and data mining results.

### Main Features
- Executive Overview and Business Performance KPIs.
- Sales Analytics and Revenue Trends.
- Customer Analytics and RFM Segmentation.
- Product and Basket Analytics.
- Market and Geographical Performance.
- Data Mining Insights, including Classification and Association Rules.

### Technologies Used
- Python
- Streamlit
- Pandas
- Plotly
- SQLite

### Project Structure
```text
Stage6_Dashboards/
│
├── app.py
├── utils.py
├── requirements.txt
├── README.md
│
├── assets/
│   └── style.css
│
├── data/
│   └── gift_galore_dw.db
│
├── pages/
│   ├── 1_Executive_Overview.py
│   ├── 2_Sales_Analytics.py
│   ├── 3_Customer_Analytics.py
│   ├── 4_Product_Basket.py
│   ├── 5_Market_Analytics.py
│   └── 6_Data_Mining_Insights.py
│
└── reports/
    └── Data Mining Reports
```

### Installation

1. Install Python 3.12 or a compatible version.
2. Open a terminal in the project directory.
3. Create a virtual environment:

```bash
python -m venv .venv
```

4. Activate the virtual environment.

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

5. Install the required packages:

```bash
pip install -r requirements.txt
```

### Run the Dashboard

Execute:

```bash
python -m streamlit run app.py
```

The dashboard will open in your default web browser.

### Database
The project uses a SQLite data warehouse stored at:

`data/gift_galore_dw.db`

### Notes
- The database file must remain inside the `data` directory.
- Data mining reports must remain inside the `reports` directory.
- Global dashboard filters are shared across analytics pages.



