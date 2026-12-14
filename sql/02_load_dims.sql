-- Dimensi dimuat penuh (snapshot): DELETE lalu INSERT -> idempotent.
-- stg_* adalah view sementara ke file Parquet hasil transformasi (dibuat oleh load_warehouse.py).

DELETE FROM dim_customer;
INSERT INTO dim_customer
SELECT customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state
FROM stg_dim_customer;

DELETE FROM dim_seller;
INSERT INTO dim_seller
SELECT seller_id, seller_zip_code_prefix, seller_city, seller_state
FROM stg_dim_seller;

DELETE FROM dim_product;
INSERT INTO dim_product
SELECT product_id, product_category_name, product_category_english, product_photos_qty,
       product_weight_g, product_length_cm, product_height_cm, product_width_cm, product_volume_cm3
FROM stg_dim_product;
