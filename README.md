# Final Project: Pipeline Data End-to-End (Olist E-Commerce)

Pipeline data batch dari CSV mentah sampai tabel analitik dan model prediksi, diorkestrasi Airflow.

**Pertanyaan analitik:** apakah sebuah pesanan akan terlambat diterima pelanggan? (klasifikasi, label `late_flag`)

## Dataset
Brazilian E-Commerce Public Dataset by Olist (Kaggle). Detail sumber, lisensi, dan keterbatasan: `docs/data_dictionary.md`.

## Teknologi
Python, pandas + Parquet, Pydantic v2 (kontrak data), DuckDB (star schema), Apache Airflow (Docker Compose),
scikit-learn, pytest + ruff, GitHub Actions, webhook Discord/Slack.

## Struktur
```
dags/        DAG Airflow + callback notifikasi
src/         ingestion, validation, transformation, modeling, analytics, monitoring
sql/         DDL dan load star schema DuckDB
tests/       unit/, data_quality/, dags/   (memakai data tiruan, tidak butuh dataset asli)
docs/        architecture.md, data_dictionary.md
reports/     final_report.md + hasil run (metrik, grafik)
scripts/     make_sample.py, inject_bad_rows.py
```

## Instalasi lokal (WSL2 Ubuntu / Linux / macOS)
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```
Unduh dataset Olist dari Kaggle, ekstrak, salin 6 file ke `data/raw/`:
`olist_orders_dataset.csv, olist_order_items_dataset.csv, olist_customers_dataset.csv, olist_products_dataset.csv, olist_sellers_dataset.csv, product_category_name_translation.csv`.

## Menjalankan tanpa Airflow
```bash
python -m src.pipeline                      # semua tahap
python -m src.pipeline --max-months 6       # demo incremental: 6 bulan per run
python -m src.pipeline --reset              # proses ulang dari awal (tetap tanpa duplikasi)
```
Per tahap: `python -m src.ingestion.ingest`, `src.validation.validate`, `src.transformation.clean`,
`src.transformation.load_warehouse`, `src.validation.quality_checks`, `src.modeling.train`, `src.analytics.eda`, `src.analytics.report`.

## Menjalankan dengan Airflow (Docker)
```bash
echo "AIRFLOW_UID=$(id -u)" > .env && cat .env.example | grep -v AIRFLOW_UID >> .env
docker compose build
docker compose up airflow-init
docker compose up -d
docker compose ps
```
Buka http://localhost:8080, cari DAG `pipeline_olist`, unpause, lalu **Trigger** (manual).
Terjadwal: otomatis setiap hari 07.00 WIB (`0 7 * * *`).
Variable opsional (Admin -> Variables): `ingest_max_months` (mis. 6), `reset_watermark` (`true`/`false`).

## Testing
```bash
ruff check .
pytest -v
```

## CI/CD
`.github/workflows/ci.yml` menjalankan ruff + pytest pada setiap push/PR, dan memvalidasi `docker-compose.yml`.
Deployment: `git pull && docker compose up -d --build`.

## Skenario gagal (demo)
1. `mv data/raw/olist_orders_dataset.csv data/raw/orders_backup.csv` -> trigger DAG -> `ingest` gagal (`FileNotFoundError`), retry, alert masuk -> kembalikan file -> trigger ulang.
2. `python scripts/inject_bad_rows.py --fraction 0.10` -> `validate` gagal (`DataQualityError`, >5% ditolak) -> `python scripts/inject_bad_rows.py --restore`.

## Hasil
Lihat `reports/pipeline_run_summary.md` dan `reports/final_report.md`.

## Anggota
- Laudita (3324600050)

## Catatan
Pipeline diuji dengan 51 tes otomatis dan dijalankan lewat Airflow (Docker Compose).
