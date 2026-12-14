"""Data quality check pada warehouse. Tiap check = query yang mengembalikan JUMLAH PELANGGARAN (0 = lulus)."""
from __future__ import annotations

import duckdb

from src.config import Paths, get_paths
from src.utils import DataQualityError, get_logger

log = get_logger("quality")


def _orphans(dim: str, key: str) -> str:
    return (
        f"SELECT count(*) FROM fact_order_items f "
        f"LEFT JOIN {dim} d ON f.{key} = d.{key} WHERE d.{key} IS NULL"
    )


def _dup(table: str, cols: str) -> str:
    return f"SELECT count(*) FROM (SELECT {cols} FROM {table} GROUP BY {cols} HAVING count(*) > 1)"


CHECKS: dict[str, str] = {
    "fact_not_empty": "SELECT CASE WHEN count(*) > 0 THEN 0 ELSE 1 END FROM fact_order_items",
    "fact_unique_order_item": _dup("fact_order_items", "order_id, order_item_id"),
    "dim_customer_unique": _dup("dim_customer", "customer_id"),
    "dim_product_unique": _dup("dim_product", "product_id"),
    "dim_seller_unique": _dup("dim_seller", "seller_id"),
    "dim_date_unique": _dup("dim_date", "date_key"),
    "price_non_negative": "SELECT count(*) FROM fact_order_items WHERE price < 0",
    "freight_non_negative": "SELECT count(*) FROM fact_order_items WHERE freight_value < 0",
    "no_null_keys": (
        "SELECT count(*) FROM fact_order_items WHERE order_id IS NULL OR customer_id IS NULL "
        "OR product_id IS NULL OR seller_id IS NULL OR date_key IS NULL"
    ),
    "no_orphan_customer": _orphans("dim_customer", "customer_id"),
    "no_orphan_product": _orphans("dim_product", "product_id"),
    "no_orphan_seller": _orphans("dim_seller", "seller_id"),
    "no_orphan_date": _orphans("dim_date", "date_key"),
    "late_flag_is_binary": (
        "SELECT count(*) FROM fact_order_items WHERE late_flag IS NOT NULL AND late_flag NOT IN (0, 1)"
    ),
    "delivery_days_non_negative": "SELECT count(*) FROM fact_order_items WHERE delivery_days < 0",
}


def run_checks(con: duckdb.DuckDBPyConnection) -> list[dict]:
    results = []
    for name, sql in CHECKS.items():
        violations = int(con.execute(sql).fetchone()[0])
        results.append({"check": name, "violations": violations, "passed": violations == 0})
    return results


def assert_quality(paths: Paths | None = None) -> list[dict]:
    """Jalankan semua check; lempar DataQualityError jika ada yang gagal."""
    paths = paths or get_paths()
    con = duckdb.connect(str(paths.db_path), read_only=True)
    try:
        results = run_checks(con)
    finally:
        con.close()
    for r in results:
        log.info("%-28s %s (pelanggaran=%d)", r["check"], "PASS" if r["passed"] else "FAIL", r["violations"])
    failed = [r for r in results if not r["passed"]]
    if failed:
        raise DataQualityError(
            "Data quality check gagal: " + ", ".join(f"{r['check']}={r['violations']}" for r in failed)
        )
    return results


def main() -> None:
    assert_quality()
    print("Semua data quality check lulus.")


if __name__ == "__main__":
    main()
