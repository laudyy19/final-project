"""Konfigurasi path dan konstanta proyek.

Semua path dibangun dari satu root supaya mudah dipindah (lokal, Docker, test).
Root default = folder proyek; bisa di-override dengan env PROJECT_ROOT.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]

# nama file CSV mentah Olist yang dipakai pipeline
RAW_FILES: dict[str, str] = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

DEFAULT_MAX_REJECT_RATIO = 0.05


@dataclass(frozen=True)
class Paths:
    root: Path

    @property
    def raw(self) -> Path:
        return self.root / "data" / "raw"

    @property
    def staging(self) -> Path:
        return self.root / "data" / "staging"

    @property
    def ingested(self) -> Path:
        return self.staging / "ingest"

    @property
    def validated(self) -> Path:
        return self.staging / "validated"

    @property
    def clean(self) -> Path:
        return self.staging / "clean"

    @property
    def quarantine(self) -> Path:
        return self.root / "data" / "quarantine"

    @property
    def warehouse_dir(self) -> Path:
        return self.root / "data" / "warehouse"

    @property
    def db_path(self) -> Path:
        return self.warehouse_dir / "olist.duckdb"

    @property
    def watermark_file(self) -> Path:
        return self.staging / "_watermark.json"

    @property
    def manifest_file(self) -> Path:
        return self.staging / "_manifest.json"

    @property
    def models(self) -> Path:
        return self.root / "models"

    @property
    def reports(self) -> Path:
        return self.root / "reports"

    @property
    def figures(self) -> Path:
        return self.reports / "figures"

    @property
    def sql_dir(self) -> Path:
        return PACKAGE_ROOT / "sql"


def get_paths(root: str | Path | None = None) -> Paths:
    if root is None:
        root = os.environ.get("PROJECT_ROOT") or PACKAGE_ROOT
    return Paths(Path(root))


def max_reject_ratio() -> float:
    return float(os.environ.get("MAX_REJECT_RATIO", DEFAULT_MAX_REJECT_RATIO))
