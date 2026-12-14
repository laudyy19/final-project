"""Muat data bersih ke DuckDB (star schema). Seluruh load berjalan dalam satu transaksi."""
from __future__ import annotations

import argparse

import duckdb

from src.config import Paths, get_paths
from src.ingestion.ingest import read_manifest_months
from src.utils import get_logger

log = get_logger("load_warehouse")

TABLES = ["dim_customer", "dim_seller", "dim_product", "dim_date", "fact_order_items"]


def _sql(paths: Paths, name: str) -> str:
    return (paths.sql_dir / name).read_text(encoding="utf-8")


def table_counts(paths: Paths | None = None) -> dict[str, int]:
    paths = paths or get_paths()
    con = duckdb.connect(str(paths.db_path), read_only=True)
    try:
        return {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in TABLES}
    finally:
        con.close()


def warehouse_has_data(paths: Paths | None = None) -> bool:
    paths = paths or get_paths()
    if not paths.db_path.exists():
        return False
    try:
        return table_counts(paths)["fact_order_items"] > 0
    except duckdb.Error:
        return False


def run(months: list[str] | None = None, paths: Paths | None = None) -> dict[str, int]:
    paths = paths or get_paths()
    months = read_manifest_months(paths) if months is None else months
    paths.warehouse_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(paths.db_path))
    try:
        con.execute(_sql(paths, "01_create_schema.sql"))
        if months:
            clean = paths.clean
            for dim in ("dim_customer", "dim_seller", "dim_product"):
                con.execute(
                    f"CREATE OR REPLACE TEMP VIEW stg_{dim} AS "
                    f"SELECT * FROM read_parquet('{clean / (dim + '.parquet')}')"
                )
            files = ", ".join(f"'{clean / 'fact_order_items' / (m + '.parquet')}'" for m in months)
            con.execute(
                "CREATE OR REPLACE TEMP VIEW stg_fact_order_items AS "
                f"SELECT * FROM read_parquet([{files}])"
            )
            con.execute("BEGIN TRANSACTION")
            try:
                con.execute(_sql(paths, "02_load_dims.sql"))
                con.execute(_sql(paths, "03_load_fact.sql"))
                con.execute(_sql(paths, "04_build_dim_date.sql"))
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
        else:
            log.info("tidak ada bulan baru, load warehouse dilewati")
    finally:
        con.close()

    counts = table_counts(paths)
    log.info("jumlah baris: %s", counts)
    return counts


def main() -> None:
    argparse.ArgumentParser(description="Load star schema ke DuckDB").parse_args()
    print(run())


if __name__ == "__main__":
    main()
