-- Fakta dimuat per partisi bulan: hapus bulan yang sedang diproses, lalu masukkan ulang.
-- Run ulang dengan data yang sama menghasilkan jumlah baris yang sama (tanpa duplikasi).

DELETE FROM fact_order_items
WHERE purchase_month IN (SELECT DISTINCT purchase_month FROM stg_fact_order_items);

INSERT INTO fact_order_items
SELECT order_id, order_item_id, customer_id, product_id, seller_id, date_key, purchase_month,
       purchase_ts, order_status, price, freight_value, delivery_days, estimated_days,
       late_flag, freight_ratio, price_outlier_flag
FROM stg_fact_order_items;
