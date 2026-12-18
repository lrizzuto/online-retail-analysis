# Online Retail Dashboard (Streamlit)

Two pages built from the analysis notebooks:

1. **Business Overview**: KPIs (net revenue, customers, orders, AOV, return rate), revenue trends, geography, product performance. Filters in the sidebar (date range, countries).
2. **Customer RFM**: look up any customer, see their segment, R/F/M scores, personalised recommendations, profile, top products and categories. A second tab shows the segment overview.

## Run it
```bash
pip install -r requirements.txt
streamlit run app.py          # opens http://localhost:8501
```

## Data
`data/transactions.parquet` and `data/rfm.parquet` are included. If they are missing, the app rebuilds them
from `Online_Retail_Cleaned.xlsx` (place it next to `app.py`; it is created by the cleaning notebook).
To rebuild manually: `python data_prep.py path/to/Online_Retail_Cleaned.xlsx`

## Files
- `app.py` navigation | `views/overview.py`, `views/customer_rfm.py` pages
- `common.py` styling and helpers | `rfm_logic.py` segment playbook and recommendations
- `categories.py` keyword rules for product categories | `data_prep.py` builds the data files
