-- dim_date dibangun ulang dari rentang tanggal pembelian pada tabel fakta.
DELETE FROM dim_date;

INSERT INTO dim_date
WITH bounds AS (
    SELECT CAST(min(purchase_ts) AS DATE) AS d0, CAST(max(purchase_ts) AS DATE) AS d1
    FROM fact_order_items
),
days AS (
    SELECT CAST(unnest(generate_series(d0, d1, INTERVAL 1 DAY)) AS DATE) AS d FROM bounds
)
SELECT CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
       d                                       AS full_date,
       year(d), month(d), day(d),
       strftime(d, '%Y-%m')                    AS year_month,
       dayofweek(d)                            AS day_of_week,
       dayname(d)                              AS day_name,
       dayofweek(d) IN (0, 6)                  AS is_weekend
FROM days;
