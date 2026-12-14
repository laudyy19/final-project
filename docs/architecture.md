# Arsitektur dan Aliran Data

```mermaid
flowchart LR
    A[Kaggle: Olist CSV<br/>data/raw] --> B[Ingestion<br/>Parquet + watermark bulanan]
    B --> C{Validasi kontrak<br/>Pydantic strict}
    C -- baris tidak valid --> Q[(Quarantine<br/>+ reject_reason)]
    C -- baris valid --> D[Cleaning & transformasi<br/>fitur: delivery_days, late_flag, ...]
    D --> E[(DuckDB<br/>star schema)]
    E --> F[Data quality check<br/>query + pytest]
    F --> W[Commit watermark]
    E --> G[EDA + model klasifikasi]
    G --> H[Laporan]
    subgraph Airflow DAG pipeline_olist
      B; C; D; E; F; W; G; H
    end
    Airflow[Airflow callback] -. gagal/retry .-> N[Discord / Slack webhook]
    GH[GitHub Actions<br/>ruff + pytest] -. CI .-> Repo[(Git repo)]
```

## Tahapan DAG `pipeline_olist`

`ingest >> validate >> transform >> load_warehouse >> data_quality_check >> commit_watermark >> train_model >> analytics_report`

| Task | Fungsi | Output |
|---|---|---|
| ingest | CSV -> Parquet, partisi per bulan, hanya bulan > watermark | `data/staging/ingest/` |
| validate | Kontrak Pydantic, karantina, ambang gagal 5% | `data/staging/validated/`, `data/quarantine/` |
| transform | Cleaning, fitur turunan, flag outlier | `data/staging/clean/` |
| load_warehouse | DELETE+INSERT per bulan dalam satu transaksi | `data/warehouse/olist.duckdb` |
| data_quality_check | 15 query pelanggaran (duplikat, FK yatim, nilai negatif, ...) | log + error bila gagal |
| commit_watermark | Majukan watermark setelah data aman di warehouse | `data/staging/_watermark.json` |
| train_model | Logistic Regression vs Random Forest, split waktu | `models/model.joblib`, `reports/model_metrics.json` |
| analytics_report | EDA dari DuckDB + ringkasan | `reports/figures/`, `reports/pipeline_run_summary.md` |

## Star schema

Grain fakta: satu baris = satu item dalam satu pesanan.

```
dim_customer --\
dim_product  ---+--> fact_order_items <-- dim_date
dim_seller   --/
```

## Idempotency dan recovery

* Nama file partisi deterministik, ditulis atomik (tulis `.tmp` lalu `os.replace`).
* Warehouse: `DELETE` partisi bulan lalu `INSERT`, dalam satu transaksi (rollback jika gagal).
* Watermark baru maju **setelah** load dan quality check sukses, sehingga task yang gagal otomatis memproses ulang bulan yang sama.
