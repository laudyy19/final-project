"""Buat sampel kecil (relasional utuh) dari data mentah asli untuk dibagikan di repo.

    python scripts/make_sample.py --orders 1000
Hasil: data/sample/*.csv (order terpilih + item/pelanggan/produk/penjual yang terkait).
"""
import argparse
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "sample"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--orders", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    n = ap.parse_args().orders
    OUT.mkdir(parents=True, exist_ok=True)

    rd = lambda f: pd.read_csv(RAW / f, dtype=str)  # noqa: E731
    orders = rd("olist_orders_dataset.csv").sample(n=n, random_state=ap.parse_args().seed)
    items = rd("olist_order_items_dataset.csv")
    items = items[items["order_id"].isin(orders["order_id"])]
    customers = rd("olist_customers_dataset.csv")
    customers = customers[customers["customer_id"].isin(orders["customer_id"])]
    products = rd("olist_products_dataset.csv")
    products = products[products["product_id"].isin(items["product_id"])]
    sellers = rd("olist_sellers_dataset.csv")
    sellers = sellers[sellers["seller_id"].isin(items["seller_id"])]

    for name, df in {
        "olist_orders_dataset.csv": orders, "olist_order_items_dataset.csv": items,
        "olist_customers_dataset.csv": customers, "olist_products_dataset.csv": products,
        "olist_sellers_dataset.csv": sellers,
    }.items():
        df.to_csv(OUT / name, index=False)
        print(f"{name}: {len(df)} baris")
    shutil.copy(RAW / "product_category_name_translation.csv", OUT)


if __name__ == "__main__":
    main()
