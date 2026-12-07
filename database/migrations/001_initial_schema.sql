-- Initial relational schema reference for PostgreSQL / SQLite
-- Generated tables match SQLAlchemy ORM definitions in database/models.py

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone_number VARCHAR(40) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'owner',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS businesses (
    id SERIAL PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    business_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL DEFAULT 'Retail',
    location VARCHAR(200) NOT NULL DEFAULT 'Unknown',
    currency VARCHAR(10) NOT NULL DEFAULT 'USD',
    default_lead_time_days INTEGER NOT NULL DEFAULT 7,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    product_id VARCHAR(64) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    purchase_price DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    selling_price DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    current_stock DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    minimum_stock DOUBLE PRECISION NOT NULL DEFAULT 10.0,
    maximum_stock DOUBLE PRECISION NOT NULL DEFAULT 500.0,
    supplier VARCHAR(150),
    lead_time INTEGER NOT NULL DEFAULT 7,
    is_sample BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_products_biz_pid UNIQUE (business_id, product_id)
);

CREATE TABLE IF NOT EXISTS upload_histories (
    id SERIAL PRIMARY KEY,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    uploaded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(30) NOT NULL,
    dataset_type VARCHAR(30) NOT NULL DEFAULT 'sales',
    status VARCHAR(30) NOT NULL,
    total_rows INTEGER NOT NULL DEFAULT 0,
    inserted_rows INTEGER NOT NULL DEFAULT 0,
    duplicate_rows INTEGER NOT NULL DEFAULT 0,
    error_rows INTEGER NOT NULL DEFAULT 0,
    error_report TEXT,
    column_mapping TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sales (
    id SERIAL PRIMARY KEY,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    transaction_id VARCHAR(100) NOT NULL,
    order_date DATE NOT NULL,
    product_id VARCHAR(64) NOT NULL,
    product_ref_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    quantity DOUBLE PRECISION NOT NULL,
    unit_price DOUBLE PRECISION NOT NULL,
    cost_price DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    discount DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    total_amount DOUBLE PRECISION NOT NULL,
    profit DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    payment_method VARCHAR(60) NOT NULL DEFAULT 'Card',
    upload_id INTEGER REFERENCES upload_histories(id) ON DELETE SET NULL,
    is_sample BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_sales_biz_tx_pid UNIQUE (business_id, transaction_id, product_id)
);

CREATE TABLE IF NOT EXISTS inventory_movements (
    id SERIAL PRIMARY KEY,
    inventory_id VARCHAR(64) NOT NULL,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    product_id VARCHAR(64) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    stock_in DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    stock_out DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    available_stock DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    transaction_date DATE NOT NULL,
    notes VARCHAR(255),
    upload_id INTEGER REFERENCES upload_histories(id) ON DELETE SET NULL,
    is_sample BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_inventory_biz_invid UNIQUE (business_id, inventory_id)
);

CREATE TABLE IF NOT EXISTS model_evaluation_runs (
    id SERIAL PRIMARY KEY,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    model_name VARCHAR(100) NOT NULL,
    all_models_metrics TEXT NOT NULL,
    mae DOUBLE PRECISION NOT NULL,
    rmse DOUBLE PRECISION NOT NULL,
    wape DOUBLE PRECISION NOT NULL,
    r2 DOUBLE PRECISION NOT NULL,
    training_rows INTEGER NOT NULL DEFAULT 0,
    validation_rows INTEGER NOT NULL DEFAULT 0,
    test_rows INTEGER NOT NULL DEFAULT 0,
    artifact_path VARCHAR(500) NOT NULL,
    trained_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
