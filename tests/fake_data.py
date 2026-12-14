"""Generator data TIRUAN berformat Olist, khusus untuk test/CI (BUKAN dataset proyek)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

CATS_PT = ["beleza_saude", "informatica_acessorios", "esporte_lazer", "moveis_decoracao", "brinquedos"]
CATS_EN = ["health_beauty", "computers_accessories", "sports_leisure", "furniture_decor", "toys"]
STATES = ["SP", "RJ", "MG", "RS", "PR", "BA"]
FMT = "%Y-%m-%d %H:%M:%S"


def write_fake_olist(raw_dir: Path, n_orders: int = 600, seed: int = 0, bad_item_rows: int = 0,
                     missing_delivered: int = 2) -> None:
    rng = np.random.default_rng(seed)
    raw_dir.mkdir(parents=True, exist_ok=True)

    customers = pd.DataFrame({
        "customer_id": [f"cust{i:05d}" for i in range(n_orders)],
        "customer_unique_id": [f"uniq{i:05d}" for i in range(n_orders)],
        "customer_zip_code_prefix": [f"{rng.integers(1000, 99999)}" for _ in range(n_orders)],
        "customer_city": [" Sao Paulo "] * n_orders,
        "customer_state": rng.choice(STATES, n_orders),
    })
    sellers = pd.DataFrame({
        "seller_id": [f"sell{i:03d}" for i in range(20)],
        "seller_zip_code_prefix": ["13023"] * 20,
        "seller_city": ["campinas"] * 20,
        "seller_state": rng.choice(STATES, 20),
    })
    n_prod = 60
    products = pd.DataFrame({
        "product_id": [f"prod{i:04d}" for i in range(n_prod)],
        "product_category_name": rng.choice(CATS_PT, n_prod),
        "product_name_lenght": 40, "product_description_lenght": 300,
        "product_photos_qty": rng.integers(1, 6, n_prod).astype(float),
        "product_weight_g": rng.integers(100, 5000, n_prod).astype(float),
        "product_length_cm": rng.integers(10, 60, n_prod).astype(float),
        "product_height_cm": rng.integers(5, 40, n_prod).astype(float),
        "product_width_cm": rng.integers(5, 40, n_prod).astype(float),
    })
    products.loc[:3, "product_category_name"] = np.nan      # kategori kosong
    products.loc[4:6, "product_weight_g"] = np.nan          # berat kosong
    translation = pd.DataFrame({"product_category_name": CATS_PT, "product_category_english": CATS_EN})

    start = pd.Timestamp("2017-01-01")
    purchase = start + pd.to_timedelta(rng.integers(0, 180 * 24 * 3600, n_orders), unit="s")
    est_days = rng.integers(10, 30, n_orders)
    cust_state = customers["customer_state"].to_numpy()
    seller_idx = rng.integers(0, 20, n_orders)
    cross = cust_state != sellers["seller_state"].to_numpy()[seller_idx]
    actual_days = est_days * rng.uniform(0.35, 1.05, n_orders) + np.where(cross, 5, 0)
    status = rng.choice(["delivered", "shipped", "canceled"], n_orders, p=[0.9, 0.05, 0.05])

    orders = pd.DataFrame({
        "order_id": [f"ord{i:05d}" for i in range(n_orders)],
        "customer_id": customers["customer_id"],
        "order_status": status,
        "order_purchase_timestamp": purchase,
        "order_approved_at": purchase + pd.Timedelta(hours=1),
        "order_delivered_carrier_date": purchase + pd.Timedelta(days=2),
        "order_delivered_customer_date": purchase + pd.to_timedelta(actual_days, unit="D"),
        "order_estimated_delivery_date": purchase + pd.to_timedelta(est_days, unit="D"),
    })
    orders.loc[orders["order_status"] != "delivered", "order_delivered_customer_date"] = pd.NaT
    delivered_idx = orders.index[orders["order_status"] == "delivered"][:missing_delivered]
    orders.loc[delivered_idx, "order_delivered_customer_date"] = pd.NaT  # pelanggaran kontrak

    rows = []
    for i, oid in enumerate(orders["order_id"]):
        for k in range(1, int(rng.integers(1, 4)) + 1):
            rows.append({
                "order_id": oid, "order_item_id": k,
                "product_id": f"prod{rng.integers(0, n_prod):04d}",
                "seller_id": sellers["seller_id"].iloc[seller_idx[i]],
                "shipping_limit_date": purchase[i] + pd.Timedelta(days=3),
                "price": float(rng.gamma(2.0, 60.0)) + 5,
                "freight_value": float(rng.gamma(2.0, 8.0)) + 2,
            })
    items = pd.DataFrame(rows)
    if bad_item_rows:
        items.loc[items.index[:bad_item_rows], "price"] = -1.0

    def dump(df: pd.DataFrame, name: str) -> None:
        out = df.copy()
        for c in out.columns:
            if pd.api.types.is_datetime64_any_dtype(out[c]):
                out[c] = out[c].dt.strftime(FMT)
        out.to_csv(raw_dir / name, index=False)

    dump(orders, "olist_orders_dataset.csv")
    dump(items, "olist_order_items_dataset.csv")
    dump(customers, "olist_customers_dataset.csv")
    dump(products, "olist_products_dataset.csv")
    dump(sellers, "olist_sellers_dataset.csv")
    dump(translation, "product_category_name_translation.csv")
