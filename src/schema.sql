-- Part 3: Star schema (SQLite).
-- This is a STARTING POINT. You choose the columns; change what you need and
-- document your decisions in the README.
-- Grain of fact_sales: one row per transaction.

CREATE TABLE dim_date (
    date_key    INTEGER PRIMARY KEY,   -- e.g. 20260405
    full_date   TEXT NOT NULL,         -- 'YYYY-MM-DD'
    year        INTEGER NOT NULL,
    month       INTEGER NOT NULL,
    day         INTEGER NOT NULL,
    day_of_week TEXT
);

CREATE TABLE dim_store (
    store_key   INTEGER PRIMARY KEY,
    store_id    TEXT NOT NULL UNIQUE,  -- natural key from the source
    store_name  TEXT,
    city        TEXT,
    state       TEXT,
    zip_code    TEXT,
    region      TEXT,
    opened_date TEXT
);

CREATE TABLE dim_product (
    product_key  INTEGER PRIMARY KEY,
    product_id   TEXT NOT NULL UNIQUE,
    product_name TEXT,
    category     TEXT,
    supplier_id  TEXT
    -- TODO: how will you handle products with more than one price on record?
);

CREATE TABLE fact_sales (
    transaction_id TEXT PRIMARY KEY,
    date_key       INTEGER NOT NULL REFERENCES dim_date(date_key),
    store_key      INTEGER NOT NULL REFERENCES dim_store(store_key),
    product_key    INTEGER NOT NULL REFERENCES dim_product(product_key),
    customer_id    TEXT,               -- NULL for guest transactions
    quantity       INTEGER NOT NULL,
    unit_price     REAL NOT NULL,
    total_amount   REAL NOT NULL,
    is_return      INTEGER NOT NULL DEFAULT 0
);
