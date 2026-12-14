"""Runner lokal (tanpa Airflow): menjalankan seluruh tahap berurutan.

    python -m src.pipeline [--reset] [--max-months N] [--skip-model]
"""
from __future__ import annotations

import argparse
import os

from src.analytics import eda, report
from src.config import Paths, get_paths
from src.ingestion.ingest import commit_watermark, ingest
from src.modeling.train import train
from src.transformation import clean, load_warehouse
from src.utils import get_logger
from src.validation import quality_checks, validate

log = get_logger("pipeline")


def run_all(paths: Paths | None = None, reset: bool = False, max_months: int | None = None,
            skip_model: bool = False) -> dict:
    paths = paths or get_paths()
    months = ingest(paths, max_months=max_months, reset=reset)
    validate.run(months, paths)
    clean.run(months, paths)
    counts = load_warehouse.run(months, paths)
    if load_warehouse.warehouse_has_data(paths):
        quality_checks.assert_quality(paths)
    commit_watermark(months, paths)
    if load_warehouse.warehouse_has_data(paths):
        if not skip_model:
            train(paths)
        eda.run(paths)
    report.run(paths)
    log.info("pipeline selesai. bulan diproses=%s", months)
    return {"months": months, "counts": counts}


def main() -> None:
    p = argparse.ArgumentParser(description="Jalankan pipeline Olist end-to-end (lokal)")
    p.add_argument("--reset", action="store_true")
    p.add_argument("--max-months", type=int, default=int(os.environ.get("INGEST_MAX_MONTHS", "0")))
    p.add_argument("--skip-model", action="store_true")
    a = p.parse_args()
    print(run_all(reset=a.reset, max_months=a.max_months, skip_model=a.skip_model))


if __name__ == "__main__":
    main()
