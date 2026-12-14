"""Cleaning & transformasi: dari data tervalidasi -> tabel fakta/dimensi bersih (Parquet).

Keputusan cleaning (semuanya dicatat di data/staging/clean/_cleaning_report.json
agar dampaknya bisa dibahas di laporan):
* kategori produk kosong      -> 'unknown'
* dimensi/berat produk kosong -> median per kategori (fallback median global)
* outlier harga               -> DITANDAI (IQR), tidak dihapus: harga tinggi itu sah
* item yang order induk/dimensinya tidak lolos validasi -> dibuang (integritas referensial)
"""
from __future__ import annotations

import argparse
import glob

import pandas as pd

from src.config import Paths, get_paths
from src.ingestion.ingest import read_manifest_months
from src.utils import get_logger, now_iso, read_json, read_parquet, write_json, write_parquet

log = get_logger("clean")

PRODUCT_NUM_COLS = [
    "product_photos_qty",
    "product_weight_g",
    "product_length_cm",
    "product_height_cm",
    "product_width_cm",
]


# ---------------------------------------------------------------- fungsi murni
def days_between(start: pd.Series, end: pd.Series) -> pd.Series:
    """Selisih hari (float, 2 desimal) dari start ke end."""
    return ((end - start).dt.total_seconds() / 86400).round(2)


def compute_late_flag(delivered: pd.Series, estimated: pd.Series) -> pd.Series:
    """1 jika diterima setelah estimasi, 0 jika tepat waktu, <NA> jika belum diterima."""
    flag = (delivered > estimated).astype("Int8")
    flag[delivered.isna() | estimated.isna()] = pd.NA
    return flag


def compute_outlier_bounds(prices: pd.Series, k: float = 1.5) -> dict:
    q1, q3 = float(prices.quantile(0.25)), float(prices.quantile(0.75))
    iqr = q3 - q1
    return {"q1": q1, "q3": q3, "lower": q1 - k * iqr, "upper": q3 + k * iqr}


def compute_freight_ratio(freight: pd.Series, price: pd.Series) -> pd.Series:
    ratio = freight / price.where(price > 0)
    return ratio.round(4)


# ---------------------------------------------------------------- dimensi
def clean_products(products: pd.DataFrame, translation: pd.DataFrame):
    p = products.drop_duplicates("product_id").copy()
    stats: dict = {"products_total": int(len(p))}

    cat = p["product_category_name"]
    missing_cat = cat.isna() | (cat.astype(str).str.strip() == "")
    p.loc[missing_cat, "product_category_name"] = "unknown"
    stats["category_missing_filled"] = int(missing_cat.sum())

    tr = translation.rename(columns={"product_category_name_english": "product_category_english"})
    tr = tr[["product_category_name", "product_category_english"]].drop_duplicates("product_category_name")
    p = p.merge(tr, on="product_category_name", how="left")
    p["product_category_english"] = p["product_category_english"].fillna(p["product_category_name"])

    imputed = {}
    for col in PRODUCT_NUM_COLS:
        p[col] = p[col].astype("float64")
        n_missing = int(p[col].isna().sum())
        by_cat = p.groupby("product_category_name")[col].transform("median")
        p[col] = p[col].fillna(by_cat).fillna(p[col].median())
        imputed[col] = n_missing
    stats["numeric_imputed"] = imputed

    p["product_volume_cm3"] = (
        p["product_length_cm"] * p["product_height_cm"] * p["product_width_cm"]
    )
    return p, stats


def clean_geo_dim(df: pd.DataFrame, prefix: str) -> pd.DataFrame:
    out = df.drop_duplicates(f"{prefix}_id").copy()
    out[f"{prefix}_city"] = out[f"{prefix}_city"].str.strip().str.lower()
    out[f"{prefix}_state"] = out[f"{prefix}_state"].str.strip().str.upper()
    return out


# ---------------------------------------------------------------- fakta
FACT_COLUMNS = [
    "order_id", "order_item_id", "customer_id", "product_id", "seller_id", "date_key",
    "purchase_month", "purchase_ts", "order_status", "price", "freight_value",
    "delivery_days", "estimated_days", "late_flag", "freight_ratio", "price_outlier_flag",
]


def build_fact(orders: pd.DataFrame, items: pd.DataFrame, dims: dict, bounds: dict):
    """Gabungkan item + order, hitung fitur turunan. Return (fact_df, stats)."""
    stats = {"items_in": int(len(items))}
    orders = orders.drop_duplicates("order_id")
    items = items.drop_duplicates(["order_id", "order_item_id"])

    order_cols = ["order_id", "customer_id", "order_status", "order_purchase_timestamp",
                  "order_delivered_customer_date", "order_estimated_delivery_date"]
    joined = items.merge(orders[order_cols], on="order_id", how="inner", validate="many_to_one")
    stats["items_dropped_no_valid_order"] = stats["items_in"] - int(len(joined))

    before = len(joined)
    keep = (
        joined["customer_id"].isin(dims["customer_ids"])
        & joined["product_id"].isin(dims["product_ids"])
        & joined["seller_id"].isin(dims["seller_ids"])
    )
    joined = joined[keep].copy()
    stats["items_dropped_missing_dimension"] = int(before - len(joined))

    purchase = joined["order_purchase_timestamp"]
    joined["purchase_ts"] = purchase
    joined["purchase_month"] = purchase.dt.strftime("%Y-%m")
    joined["date_key"] = purchase.dt.strftime("%Y%m%d").astype("int64")
    joined["delivery_days"] = days_between(purchase, joined["order_delivered_customer_date"])
    joined["estimated_days"] = days_between(purchase, joined["order_estimated_delivery_date"])
    joined["late_flag"] = compute_late_flag(
        joined["order_delivered_customer_date"], joined["order_estimated_delivery_date"]
    )
    joined["freight_ratio"] = compute_freight_ratio(joined["freight_value"], joined["price"])
    joined["price_outlier_flag"] = joined["price"] > bounds["upper"]

    stats["price_outliers_flagged"] = int(joined["price_outlier_flag"].sum())
    stats["rows_without_delivery_date"] = int(joined["late_flag"].isna().sum())
    stats["rows_out"] = int(len(joined))
    return joined[FACT_COLUMNS].reset_index(drop=True), stats


def _price_bounds(paths: Paths) -> dict:
    files = glob.glob(str(paths.validated / "order_items" / "*.parquet"))
    prices = pd.concat([pd.read_parquet(f, columns=["price"])["price"] for f in files])
    return compute_outlier_bounds(prices.astype("float64"))


def run(months: list[str] | None = None, paths: Paths | None = None) -> dict:
    paths = paths or get_paths()
    months = read_manifest_months(paths) if months is None else months
    if not months:
        log.info("tidak ada bulan baru, transformasi dilewati")
        return {}

    translation = read_parquet(paths.ingested / "category_translation" / "category_translation.parquet")
    customers = clean_geo_dim(read_parquet(paths.validated / "customers" / "customers.parquet"), "customer")
    sellers = clean_geo_dim(read_parquet(paths.validated / "sellers" / "sellers.parquet"), "seller")
    products, product_stats = clean_products(
        read_parquet(paths.validated / "products" / "products.parquet"), translation
    )
    write_parquet(customers, paths.clean / "dim_customer.parquet")
    write_parquet(sellers, paths.clean / "dim_seller.parquet")
    write_parquet(products, paths.clean / "dim_product.parquet")

    dims = {
        "customer_ids": set(customers["customer_id"]),
        "product_ids": set(products["product_id"]),
        "seller_ids": set(sellers["seller_id"]),
    }
    bounds = _price_bounds(paths)

    report = read_json(paths.clean / "_cleaning_report.json", {}) or {}
    report.setdefault("months", {})
    for m in months:
        orders = read_parquet(paths.validated / "orders" / f"{m}.parquet")
        items = read_parquet(paths.validated / "order_items" / f"{m}.parquet")
        fact, stats = build_fact(orders, items, dims, bounds)
        write_parquet(fact, paths.clean / "fact_order_items" / f"{m}.parquet")
        report["months"][m] = stats
        log.info("fakta %s: %s", m, stats)

    totals: dict[str, int] = {}
    for st in report["months"].values():
        for k, v in st.items():
            totals[k] = totals.get(k, 0) + v
    report.update({"updated_at": now_iso(), "outlier_bounds": bounds,
                   "dimensions": product_stats, "totals": totals})
    write_json(paths.clean / "_cleaning_report.json", report)
    return report


def main() -> None:
    argparse.ArgumentParser(description="Cleaning & transformasi").parse_args()
    run()


if __name__ == "__main__":
    main()
