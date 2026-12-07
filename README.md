# business-intelligence-ai prediction platform

A full-stack, multi-tenant Business Intelligence, Inventory Optimization, and Machine Learning Forecasting platform built with **FastAPI**, **PostgreSQL / SQLite**, **SQLAlchemy**, **Scikit-learn**, **XGBoost**, **Plotly**, and **Streamlit**.

Designed for small retail shops, supermarkets, grocery stores, e-commerce sellers, and quick-commerce dark stores (similar to Blinkit, Zepto, and Swiggy Instamart).

---

## Architecture Overview

```text
business-intelligence-ai/
├── app/                         # Streamlit Multi-Page SaaS Frontend (native components + Plotly)
│   ├── main.py                  # Authenticated st.navigation entrypoint
│   ├── config.py                # UI constants, palettes, and API base URL
│   ├── api_client.py            # FastAPI REST client with JWT header injection
│   ├── components/              # Auth UI, sidebar switcher, KPI cards, Plotly charts, empty states
│   └── pages/                   # 9 functional BI, AI forecasting, inventory, data & export pages
├── backend/                     # FastAPI REST API & Multi-Tenant Business Logic
│   ├── main.py                  # FastAPI app, CORS, request logging, health probes
│   ├── auth.py                  # Bcrypt password hashing & JWT token utilities
│   ├── dependencies.py          # Auth & strict business_id tenant isolation guards
│   ├── models/                  # ORM model exports
│   ├── schemas/                 # Pydantic v2 request/response validation schemas
│   ├── services/                # Analytics, inventory, forecasting, ingestion, report exporters
│   └── routes/                  # /auth, /businesses, /dashboard, /sales, /products, /inventory, /forecast, /data, /reports
├── ml/                          # Machine Learning & Insights Pipeline
│   ├── preprocessing/           # Contiguous daily sales & product demand series preparation
│   ├── feature_engineering/     # Strictly causal calendar, lag, rolling, and seasonal features
│   ├── evaluation/              # Chronological train/val/test split & MAE, RMSE, WAPE, R² metrics
│   ├── models/                  # Sales forecaster (Linear, RF, GB, XGBoost), demand forecaster, Joblib artifacts
│   ├── insights.py              # Data-backed AI Business Insights generator
│   ├── train.py                 # Model benchmarking & artifact persistence entrypoint
│   └── predict.py               # Forecasting entrypoint
├── ingestion/                   # CSV, Excel (.xlsx), REST API, and SQL DB Ingestion
│   ├── csv_upload.py
│   ├── excel_upload.py
│   ├── column_mapper.py         # Auto-suggestion + custom schema column mapping
│   ├── validation.py            # Row-level type coercion, error reporting, duplicate detection
│   ├── api_ingestion.py         # External POS/webhook JSON normalizer
│   └── db_connector.py          # External SQL table connector
├── database/                    # SQLAlchemy ORM, Connection, Initialization & SQL Migrations
│   ├── connection.py
│   ├── models.py
│   ├── init_db.py
│   └── migrations/001_initial_schema.sql
├── data/sample/                 # 14-month grocery/retail demonstration CSVs & generator
├── config/                      # Pydantic settings & secret-redacting logging configuration
├── notebooks/                   # Exploratory analysis & forecasting benchmark notebook
└── tests/                       # Pytest API, ML, ingestion, tenant isolation, and AppTest UI suite
```

---

## Key Features Implemented

- **Multi-Tenant Authentication & Isolation**: Business owner registration (full name, business name, email, phone, password confirmation, business category, location, currency), bcrypt password hashing, JWT bearer auth, multi-business support per owner, and strict `business_id` isolation on every endpoint.
- **Executive Dashboard**: 8 live KPIs (Revenue, Orders, Profit, AOV, Products, Units Sold, Inventory Value, Gross Margin), period-over-period growth summary, daily/monthly revenue trends, category & weekday breakdowns, top/low products, recent transactions, live sale entry, inventory alerts, and data-backed AI Business Insights.
- **Sales Analytics**: Daily, weekly, monthly, and yearly aggregations, revenue growth rates, AOV, profit margins, payment method mix, and CSV/Excel exports.
- **AI Sales Forecasting & Evaluation**: Chronological train/validation/test benchmarking across **Linear Regression (Ridge)**, **Random Forest**, **Gradient Boosting**, and **XGBoost** with MAE, RMSE, WAPE, and R², Joblib model persistence per business, 7/30/60/90-day revenue forecasts with 80% prediction intervals, weekday comparison, and data-driven peak/low day identification.
- **Product Insights & Catalog CRUD**: Best/worst selling SKUs, highest revenue/profit products, category performance matrix, monthly SKU trends, and full product CRUD.
- **Inventory Intelligence**: Real-time stock valuation, inventory turnover, sales velocity, estimated days until stockout, dynamic reorder points using configurable lead times, stock movement ledger, and Out-of-Stock / Critical / Low Stock / Overstocked alerts.
- **Product & Category Demand Forecasting**: 7-day and 30-day SKU & category unit demand predictions with rising/declining momentum indicators.
- **Data Management & Column Mapping**: CSV and Excel (`.xlsx`) preview, worksheet selection, interactive column mapping, row-level validation without silently dropping bad rows, duplicate detection, upload history audit log, REST API JSON ingestion, and 1-click 14-month demo dataset loading/clearing.
- **Reports & Exports**: Date-filtered CSV and Excel exports for Sales, Products, Inventory, Forecasts, and a multi-sheet Executive Summary Workbook.

---

## Local Setup & Execution (Windows PowerShell)

### 1. Create and Activate Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Edit `.env` to set a strong `JWT_SECRET_KEY` (and set `DATABASE_URL` to your PostgreSQL connection string for PostgreSQL, or leave the SQLite default for local development):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 4. Initialize Database & Sample Data

```powershell
python -m database.init_db
python data/sample/generate_sample_data.py
```

### 5. Start the FastAPI Backend (Terminal 1)

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

- API Base URL: `http://127.0.0.1:8000`
- Swagger API Docs: `http://127.0.0.1:8000/docs`

### 6. Start the Streamlit Frontend (Terminal 2)

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/main.py --server.port 8501
```

- Dashboard URL: `http://localhost:8501`

---

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Deployment Guide

### Docker Compose (PostgreSQL + FastAPI + Streamlit)

```powershell
docker compose up --build
```

### Production Configuration Notes

1. **PostgreSQL**: Set `DATABASE_URL=postgresql+psycopg2://<user>:<password>@<host>:5432/<db>` in production environment variables. Never commit `.env` to GitHub.
2. **Backend (FastAPI)**: Deploy `Dockerfile.api` to Render, Railway, Fly.io, AWS ECS, or Google Cloud Run. Configure `JWT_SECRET_KEY`, `DATABASE_URL`, and `ALLOWED_ORIGINS`.
3. **Frontend (Streamlit)**: Deploy `Dockerfile.streamlit` to Streamlit Community Cloud, Render, Railway, or Cloud Run (WebSocket-capable host). Set `API_BASE_URL` to your deployed FastAPI URL.
   > Note: Vercel serverless functions are not suited for hosting stateful WebSocket Streamlit apps directly; host FastAPI and Streamlit on container/WebSocket-capable platforms.
