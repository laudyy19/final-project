# Ringkasan Run Pipeline Olist

Dibuat: 2026-12-14T09:24:28+00:00

## Incremental loading
- Watermark (bulan terakhir dimuat): `2018-10`

## Isi warehouse (DuckDB)

| Tabel | Baris |
|---|---|
| dim_customer | 99,441 |
| dim_seller | 3,095 |
| dim_product | 32,951 |
| dim_date | 730 |
| fact_order_items | 112,642 |

## Validasi kontrak data (run terakhir)

| Tabel | Total | Ditolak | Rasio |
|---|---|---|---|
| orders | 99,441 | 8 | 0.01% |
| order_items | 112,650 | 0 | 0.00% |
| customers | 99,441 | 0 | 0.00% |
| products | 32,951 | 0 | 0.00% |
| sellers | 3,095 | 0 | 0.00% |

Ambang gagal: 5%

## Dampak cleaning (kumulatif)

- items_in: 112,650
- items_dropped_no_valid_order: 8
- items_dropped_missing_dimension: 0
- price_outliers_flagged: 8,426
- rows_without_delivery_date: 2,446
- rows_out: 112,642
- batas outlier harga (IQR): `{'q1': 39.9, 'q3': 134.9, 'lower': -102.6, 'upper': 277.4}`

## Model prediksi keterlambatan

Model terbaik: **random_forest**  |  data: {'rows_total': 110196, 'rows_train': 88156, 'rows_test': 22040, 'time_cutoff': '2018-05-25 16:19:08', 'late_rate_train': 0.0859272199283089, 'late_rate_test': 0.05172413793103448}

| Model | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|
| baseline_most_frequent | 0.000 | 0.000 | 0.000 | 0.500 | 0.052 |
| logistic_regression | 0.091 | 0.814 | 0.164 | 0.715 | 0.100 |
| random_forest | 0.124 | 0.049 | 0.070 | 0.719 | 0.098 |

## EDA
- Pesanan dengan info pengiriman: 96,476
- Pesanan terlambat: 7,827 (8.11%)
- Grafik: `reports/figures/01_late_share.png`, `reports/figures/02_late_by_state.png`, `reports/figures/03_monthly_trend.png`, `reports/figures/04_drivers.png`
