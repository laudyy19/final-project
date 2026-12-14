"""DAG pipeline Olist: ingest -> validate -> transform -> load -> quality -> watermark -> model -> report.

Aturan: XCom hanya membawa data kecil (daftar bulan/jumlah baris), bukan dataset.
Variable Airflow opsional (Admin -> Variables):
  ingest_max_months  : batasi bulan per run (demo incremental), default 0 = semua
  reset_watermark    : "true" untuk memproses ulang dari awal (ingat set kembali ke "false")
"""
from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow.sdk import Variable, dag, task
from notification_utils import dag_failure_callback, task_failure_callback, task_retry_callback


def _var(name: str, default: str) -> str:
    try:
        return str(Variable.get(name, default))
    except Exception:  # noqa: BLE001 - variable belum dibuat -> pakai default
        return default


@dag(
    dag_id="pipeline_olist",
    description="Pipeline end-to-end Olist: ingestion, validasi, DuckDB star schema, model",
    schedule="0 7 * * *",
    start_date=pendulum.datetime(2026, 1, 1, tz="Asia/Jakarta"),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "final-project",
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
        "on_failure_callback": task_failure_callback,
        "on_retry_callback": task_retry_callback,
    },
    on_failure_callback=dag_failure_callback,
    tags=["final-project", "olist", "etl"],
)
def pipeline_olist():
    @task
    def ingest() -> dict:
        from src.ingestion.ingest import ingest as run_ingest

        max_months = int(_var("ingest_max_months", "0"))
        reset = _var("reset_watermark", "false").lower() == "true"
        months = run_ingest(max_months=max_months, reset=reset)
        return {"months": months}

    @task
    def validate(prev: dict) -> dict:
        from src.validation.validate import run

        rows = run(prev["months"])
        return {"months": prev["months"], "partitions_validated": len(rows)}

    @task
    def transform(prev: dict) -> dict:
        from src.transformation.clean import run

        run(prev["months"])
        return {"months": prev["months"]}

    @task
    def load_warehouse(prev: dict) -> dict:
        from src.transformation.load_warehouse import run

        counts = run(prev["months"])
        return {"months": prev["months"], "counts": counts}

    @task
    def data_quality_check(prev: dict) -> dict:
        from src.transformation.load_warehouse import warehouse_has_data
        from src.validation.quality_checks import assert_quality

        if warehouse_has_data():
            results = assert_quality()  # raise DataQualityError jika ada yang gagal
            return {"months": prev["months"], "checks_passed": len(results)}
        return {"months": prev["months"], "checks_passed": 0}

    @task
    def commit_watermark(prev: dict) -> dict:
        from src.ingestion.ingest import commit_watermark as commit

        return {"months": prev["months"], "watermark": commit(prev["months"])}

    @task
    def train_model(prev: dict) -> dict:
        from src.modeling.train import train
        from src.transformation.load_warehouse import warehouse_has_data

        if not warehouse_has_data():
            return {"trained": False}
        metrics = train()
        return {"trained": True, "best_model": metrics["best_model"]}

    @task
    def analytics_report(prev: dict) -> str:
        from src.analytics import eda, report
        from src.transformation.load_warehouse import warehouse_has_data

        if warehouse_has_data():
            eda.run()
        return str(report.run())

    # Dependensi terbentuk lewat aliran output antartask:
    ingested = ingest()
    validated = validate(ingested)
    transformed = transform(validated)
    loaded = load_warehouse(transformed)
    checked = data_quality_check(loaded)
    committed = commit_watermark(checked)
    trained = train_model(committed)
    analytics_report(trained)


pipeline_olist()
