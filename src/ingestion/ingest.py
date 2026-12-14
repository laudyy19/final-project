"""Ingestion: CSV mentah Olist -> Parquet (staging/ingest) dengan watermark bulanan.

Prinsip:
* Idempotent  : nama file partisi deterministik (orders/2017-11.parquet), run ulang menimpa file sama.
* Incremental : hanya bulan > watermark yang diproses. Watermark baru dimajukan SETELAH data
                berhasil masuk warehouse (lihat commit_watermark), jadi kegagalan di tengah jalan
                tidak membuat data bulan tersebut "hilang".
* Aman        : file hilang -> FileNotFoundError yang jelas; baris yang tidak bisa di-parse
                langsung dikarantina.
"""
from __future__ import annotations

import argparse
import os
from typing import Iterable

import pandas as pd

from src.config import RAW_FILES, Paths, get_paths
from src.utils import (
    get_logger,
    now_iso,
    read_json,
    write_json,
    write_or_remove,
    write_parquet,
)

log = get_logger("ingest")

ORDER_DATE_COLS = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]
PRODUCT_COLS = [
    "product_id",
    "product_category_name",
    "product_photos_qty",
    "product_weight_g",
    "product_length_cm",
    "product_height_cm",
    "product_width_cm",
]
PRODUCT_NUM_COLS = PRODUCT_COLS[2:]


# ---------------------------------------------------------------- fungsi murni (mudah di-test)
def month_of(ts) -> str | None:
    """Timestamp -> 'YYYY-MM' (None jika kosong)."""
    if ts is None or pd.isna(ts):
        return None
    return pd.Timestamp(ts).strftime("%Y-%m")


def select_months(all_months: Iterable[str], watermark: str | None, max_months: int | None = None):
    """Bulan yang belum dimuat (> watermark), terurut, dibatasi max_months bila diisi."""
    pending = sorted({m for m in all_months if m and (watermark is None or m > watermark)})
    if max_months and max_months > 0:
        pending = pending[:max_months]
    return pending


def read_watermark(paths: Paths) -> str | None:
    return (read_json(paths.watermark_file, {}) or {}).get("last_loaded_month")


def commit_watermark(months: list[str], paths: Paths | None = None) -> str | None:
    """Majukan watermark ke bulan terbesar yang sudah sukses dimuat (tidak pernah mundur)."""
    paths = paths or get_paths()
    if not months:
        return read_watermark(paths)
    new = max(months)
    old = read_watermark(paths)
    if old is not None and old > new:
        new = old
    write_json(paths.watermark_file, {"last_loaded_month": new, "updated_at": now_iso()})
    log.info("watermark -> %s", new)
    return new


def read_manifest_months(paths: Paths | None = None) -> list[str]:
    paths = paths or get_paths()
    return (read_json(paths.manifest_file, {}) or {}).get("months", [])


# ---------------------------------------------------------------- pembaca CSV
def _check_raw_files(paths: Paths) -> None:
    missing = [n for n in RAW_FILES.values() if not (paths.raw / n).exists()]
    if missing:
        raise FileNotFoundError(f"File data mentah tidak ditemukan di {paths.raw}: {missing}")


def _csv(paths: Paths, key: str, **kw) -> pd.DataFrame:
    return pd.read_csv(paths.raw / RAW_FILES[key], dtype=str, encoding="utf-8-sig", **kw)


def read_orders(paths: Paths) -> pd.DataFrame:
    df = _csv(paths, "orders")
    for c in ORDER_DATE_COLS:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def read_items(paths: Paths) -> pd.DataFrame:
    df = _csv(paths, "order_items")
    df["order_item_id"] = pd.to_numeric(df["order_item_id"], errors="coerce").astype("Int64")
    df["shipping_limit_date"] = pd.to_datetime(df["shipping_limit_date"], errors="coerce")
    for c in ("price", "freight_value"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def read_products(paths: Paths) -> pd.DataFrame:
    df = _csv(paths, "products", usecols=PRODUCT_COLS)
    for c in PRODUCT_NUM_COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df[PRODUCT_COLS]


# ---------------------------------------------------------------- orkestrasi ingestion
def ingest(paths: Paths | None = None, max_months: int | None = None, reset: bool = False):
    """Jalankan ingestion. Mengembalikan daftar bulan ('YYYY-MM') yang diproses run ini."""
    paths = paths or get_paths()
    _check_raw_files(paths)
    if reset:
        paths.watermark_file.unlink(missing_ok=True)
        log.info("watermark di-reset")

    orders = read_orders(paths)
    items = read_items(paths)

    # 1) baris order dengan timestamp tidak valid -> karantina
    bad_ts = orders["order_purchase_timestamp"].isna()
    bad = orders[bad_ts].copy()
    bad["reject_reason"] = "order_purchase_timestamp kosong/tidak valid"
    write_or_remove(bad, paths.quarantine / "orders" / "_ingest_unparseable.parquet")
    orders = orders[~bad_ts].copy()
    orders["purchase_month"] = orders["order_purchase_timestamp"].dt.strftime("%Y-%m")

    # 2) tentukan bulan yang diproses
    watermark = read_watermark(paths)
    months = select_months(orders["purchase_month"].unique(), watermark, max_months)
    log.info("watermark=%s | bulan diproses=%s", watermark, months)

    # 3) tabel dimensi: snapshot penuh (ditimpa tiap run -> idempotent)
    snapshots = {
        "customers": _csv(paths, "customers"),
        "products": read_products(paths),
        "sellers": _csv(paths, "sellers"),
        "category_translation": _csv(paths, "category_translation"),
    }
    for name, df in snapshots.items():
        write_parquet(df, paths.ingested / name / f"{name}.parquet")

    # 4) item -> bulan lewat order induknya; item yatim dikarantina
    month_map = orders.drop_duplicates("order_id").set_index("order_id")["purchase_month"]
    items["purchase_month"] = items["order_id"].map(month_map)
    orphan = items[items["purchase_month"].isna()].copy()
    orphan["reject_reason"] = "order_id tidak ditemukan di tabel orders"
    write_or_remove(orphan, paths.quarantine / "order_items" / "_ingest_orphans.parquet")

    # 5) tulis partisi per bulan (nama deterministik)
    for m in months:
        write_parquet(orders[orders["purchase_month"] == m], paths.ingested / "orders" / f"{m}.parquet")
        write_parquet(items[items["purchase_month"] == m], paths.ingested / "order_items" / f"{m}.parquet")
        log.info("partisi %s ditulis", m)

    write_json(
        paths.manifest_file,
        {"months": months, "watermark_before": watermark, "created_at": now_iso()},
    )
    return months


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestion CSV Olist -> Parquet")
    parser.add_argument("--reset", action="store_true", help="hapus watermark (proses ulang semua)")
    parser.add_argument(
        "--max-months",
        type=int,
        default=int(os.environ.get("INGEST_MAX_MONTHS", "0")),
        help="batasi jumlah bulan per run (0 = semua). Berguna untuk demo incremental.",
    )
    args = parser.parse_args()
    months = ingest(max_months=args.max_months, reset=args.reset)
    print(f"Bulan diproses: {months}")


if __name__ == "__main__":
    main()
