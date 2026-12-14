# Laporan Akhir: Pipeline Data Olist dan Prediksi Keterlambatan Pengiriman

> Template. Isi dari artefak yang dihasilkan pipeline: `reports/pipeline_run_summary.md`,
> `reports/model_metrics.json`, `reports/eda_summary.json`, `reports/figures/`,
> `data/staging/clean/_cleaning_report.json`, `data/staging/_validation_summary.json`.

## 1. Latar belakang dan pertanyaan analitik
TODO. Pertanyaan: apakah sebuah pesanan akan terlambat dikirim (label `late_flag`)?

## 2. Dataset
Lihat `docs/data_dictionary.md` (tautan, lisensi, tanggal unduh, periode, unit observasi, keterbatasan).

## 3. Arsitektur dan alasan pemilihan teknologi
Sisipkan diagram dari `docs/architecture.md`. Jelaskan: batch (bukan streaming) karena data historis;
DuckDB karena analitik kolumnar tanpa server; Airflow untuk dependensi, retry, dan jadwal.

## 4. Kualitas data dan cleaning
Tabel validasi (baris ditolak per tabel), alasan penolakan terbanyak, dan dampak tiap keputusan cleaning
terhadap hasil (lihat tabel di `docs/data_dictionary.md`).

## 5. Hasil analisis eksploratif
Sisipkan 4 grafik di `reports/figures/` dan tulis insight tiap grafik.

## 6. Model dan evaluasi
Tabel metrik (precision, recall, F1, ROC-AUC, PR-AUC) untuk baseline, Logistic Regression, Random Forest;
alasan memilih split waktu; fitur paling berpengaruh; interpretasi.

## 7. Monitoring, alerting, dan skenario gagal
Skenario 1: file mentah hilang -> `FileNotFoundError` di task `ingest` -> retry -> alert Discord -> pemulihan.
Skenario 2 (opsional): baris rusak > 5% -> `DataQualityError` di task `validate`. Sertakan screenshot dan log.

## 8. CI/CD
Alur: commit -> push -> GitHub Actions (ruff + pytest) -> `git pull` + `docker compose up -d --build`.

## 9. Keterbatasan dan rekomendasi
TODO (mis. data lama, tidak ada fitur jarak geografis, model belum di-deploy sebagai layanan).
