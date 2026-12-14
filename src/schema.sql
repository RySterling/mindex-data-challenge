-- Part 3: Star schema (SQLite)
-- fact_sales grain: one row per transaction, sales and returns.
-- Dimensions use surrogate integer keys; source IDs are kept as unique natural keys.

CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY,           -- 20260405
    full_date       TEXT    NOT NULL UNIQUE,       -- '2026-04-05'; SQLite has no DATE type
    year            INTEGER NOT NULL,
    quarter         INTEGER NOT NULL,
    month           INTEGER NOT NULL,
    month_name      TEXT    NOT NULL,
    year_month      TEXT    NOT NULL,              -- '2026-04', handy for monthly reports
    day             INTEGER NOT NULL,
    day_of_week     TEXT    NOT NULL,              -- 'Sunday'
    day_of_week_num INTEGER NOT NULL,              -- 1 = Monday ... 7 = Sunday (ISO)
    iso_week        INTEGER NOT NULL,
    is_weekend      INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE dim_store (
    store_key     INTEGER PRIMARY KEY,
    store_id      TEXT NOT NULL UNIQUE,            -- natural key from the source
    store_name    TEXT NOT NULL,
    city          TEXT,
    state         TEXT,
    zip_code      TEXT,                            -- NULL when the source value was malformed
    zip_is_valid  INTEGER NOT NULL CHECK (zip_is_valid IN (0, 1)),
    region        TEXT NOT NULL,
    region_source TEXT NOT NULL,                   -- 'source' or 'inferred_from_state'
    opened_date   TEXT
);

CREATE TABLE dim_product (
    product_key     INTEGER PRIMARY KEY,
    product_id      TEXT NOT NULL UNIQUE,
    product_name    TEXT NOT NULL,
    category        TEXT NOT NULL,
    category_source TEXT NOT NULL,                 -- 'source', 'inferred_from_supplier', 'unknown'
    supplier_id     TEXT,
    list_price      REAL,                          -- NULL only when no usable price exists
    price_source    TEXT NOT NULL,                 -- 'catalog', 'catalog_confirmed_by_sales', 'observed_sales', 'missing'
    price_note      TEXT NOT NULL DEFAULT ''       -- explains any price conflict
);

CREATE TABLE fact_sales (
    transaction_id         TEXT    PRIMARY KEY,
    date_key               INTEGER NOT NULL REFERENCES dim_date(date_key),
    store_key              INTEGER NOT NULL REFERENCES dim_store(store_key),
    product_key            INTEGER NOT NULL REFERENCES dim_product(product_key),
    customer_id            TEXT,                   -- NULL for guest purchases
    quantity               INTEGER NOT NULL CHECK (quantity <> 0),
    unit_price             REAL    NOT NULL,       -- price actually charged
    total_amount           REAL    NOT NULL,       -- money that changed hands (negative for returns)
    gross_amount           REAL    NOT NULL,       -- quantity x unit_price
    discount_amount        REAL    NOT NULL,       -- |gross| - |total|; > 0 means charged less than list
    has_amount_discrepancy INTEGER NOT NULL CHECK (has_amount_discrepancy IN (0, 1)),
    is_return              INTEGER NOT NULL CHECK (is_return IN (0, 1)),
    is_guest               INTEGER NOT NULL CHECK (is_guest IN (0, 1)),
    CHECK (is_return = (quantity < 0))
);

CREATE INDEX idx_fact_date     ON fact_sales(date_key);
CREATE INDEX idx_fact_store    ON fact_sales(store_key);
CREATE INDEX idx_fact_product  ON fact_sales(product_key);
CREATE INDEX idx_fact_customer ON fact_sales(customer_id);
