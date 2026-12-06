# Inventory Intelligence files

Copy these files into your existing project, preserving the folder paths:

- `ml/inventory.py` -> `D:\business-intelligence-ai\ml\inventory.py`
- `app/pages/9_Inventory_Intelligence.py` -> `D:\business-intelligence-ai\app\pages\9_Inventory_Intelligence.py`
- `data/sample/inventory_template.csv` is an example inventory upload template.

## Run

From the project root in the activated virtual environment:

```powershell
streamlit run app/main.py
```

Open **9 Inventory Intelligence** in the Streamlit sidebar.

The page supports both manual stock entry and CSV upload. The CSV must contain
one row per product with `product_id` and `current_stock` columns. The optional
`product_name` column is not required because product names are matched from
the sales data.

The calculation uses the latest 7 calendar days of recorded quantity sales.
It assumes the sales data is complete and products were available. It is a
baseline decision-support estimate, not a validated demand model or automatic
purchase order.
