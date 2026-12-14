# Data Dictionary dan Dokumentasi Sumber Data

## Sumber data (ISI SENDIRI bagian bertanda TODO)

| Item | Isi |
|---|---|
| Nama dataset | Brazilian E-Commerce Public Dataset by Olist |
| Tautan | TODO: tempel URL halaman Kaggle |
| Pemilik/penerbit | Olist (via Kaggle) |
| Lisensi / ketentuan | TODO: salin dari halaman dataset di Kaggle |
| Tanggal akses/unduh | TODO: isi tanggal kamu mengunduh |
| Versi / periode data | TODO: isi versi di Kaggle; periode pesanan sekitar 2016-2018 (cek `min/max` di warehouse) |
| Unit observasi | Satu item dalam satu pesanan (`fact_order_items`) |

## Keterbatasan dataset

* Hanya satu marketplace di Brasil, periode terbatas (tidak mewakili kondisi sekarang).
* Data pelanggan/penjual sudah dianonimkan; nama toko dan produk disamarkan.
* Tabel yang tidak dipakai pipeline ini: reviews, payments, geolocation.
* Label keterlambatan hanya ada untuk pesanan yang sudah diterima (`order_delivered_customer_date` terisi).

## Kontrak data (ringkas, lengkap di `src/validation/contracts.py`)

| Tabel | Aturan utama |
|---|---|
| orders | `order_status` salah satu dari 8 status; status `delivered` wajib punya tanggal diterima; tanggal diterima/estimasi tidak boleh sebelum tanggal beli; key `order_id` unik |
| order_items | `order_item_id > 0`; `price >= 0`; `freight_value >= 0`; key (`order_id`, `order_item_id`) unik |
| customers | `customer_state` 2 huruf; key `customer_id` unik |
| sellers | `seller_state` 2 huruf; key `seller_id` unik |
| products | dimensi/berat >= 0 atau kosong; key `product_id` unik |

## Tabel warehouse

**fact_order_items**: `order_id, order_item_id, customer_id, product_id, seller_id, date_key, purchase_month, purchase_ts, order_status, price, freight_value, delivery_days, estimated_days, late_flag (1=terlambat, 0=tepat waktu, NULL=belum diterima), freight_ratio (freight/price), price_outlier_flag (IQR)`

**dim_customer**: `customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state`

**dim_seller**: `seller_id, seller_zip_code_prefix, seller_city, seller_state`

**dim_product**: `product_id, product_category_name, product_category_english, product_photos_qty, product_weight_g, product_length_cm, product_height_cm, product_width_cm, product_volume_cm3`

**dim_date**: `date_key (YYYYMMDD), full_date, year, month, day, year_month, day_of_week, day_name, is_weekend`

## Keputusan cleaning (dampaknya ada di `data/staging/clean/_cleaning_report.json`)

| Keputusan | Alasan | Dampak yang dicatat |
|---|---|---|
| Kategori kosong -> `unknown` | Baris tidak dibuang agar penjualan tidak berkurang | jumlah kategori diisi |
| Berat/dimensi kosong -> median per kategori | Produk sejenis punya ukuran mirip | jumlah nilai diimputasi per kolom |
| Outlier harga hanya DITANDAI (IQR) | Harga tinggi di e-commerce wajar; dibuang akan bias | `price_outliers_flagged` |
| Item tanpa order/dimensi valid dibuang | Menjaga integritas referensial | `items_dropped_*` |
| Order `delivered` tanpa tanggal diterima dikarantina | Label keterlambatan tidak bisa dihitung | file di `data/quarantine/orders/` |
