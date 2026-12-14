-- Star schema Olist. Grain fakta: satu baris = satu item dalam satu pesanan.
-- Catatan: tanpa PRIMARY KEY/FOREIGN KEY fisik agar DELETE+INSERT per partisi aman di DuckDB;
-- keunikan kunci dan integritas referensial diuji oleh data quality check (src/validation/quality_checks.py).

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id              VARCHAR,
    customer_unique_id       VARCHAR,
    customer_zip_code_prefix VARCHAR,
    customer_city            VARCHAR,
    customer_state           VARCHAR
);

CREATE TABLE IF NOT EXISTS dim_seller (
    seller_id              VARCHAR,
    seller_zip_code_prefix VARCHAR,
    seller_city            VARCHAR,
    seller_state           VARCHAR
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id               VARCHAR,
    product_category_name    VARCHAR,
    product_category_english VARCHAR,
    product_photos_qty       DOUBLE,
    product_weight_g         DOUBLE,
    product_length_cm        DOUBLE,
    product_height_cm        DOUBLE,
    product_width_cm         DOUBLE,
    product_volume_cm3       DOUBLE
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key     INTEGER,
    full_date    DATE,
    year         INTEGER,
    month        INTEGER,
    day          INTEGER,
    year_month   VARCHAR,
    day_of_week  INTEGER,
    day_name     VARCHAR,
    is_weekend   BOOLEAN
);

CREATE TABLE IF NOT EXISTS fact_order_items (
    order_id           VARCHAR,
    order_item_id      INTEGER,
    customer_id        VARCHAR,
    product_id         VARCHAR,
    seller_id          VARCHAR,
    date_key           INTEGER,
    purchase_month     VARCHAR,
    purchase_ts        TIMESTAMP,
    order_status       VARCHAR,
    price              DOUBLE,
    freight_value      DOUBLE,
    delivery_days      DOUBLE,
    estimated_days     DOUBLE,
    late_flag          TINYINT,
    freight_ratio      DOUBLE,
    price_outlier_flag BOOLEAN
);
