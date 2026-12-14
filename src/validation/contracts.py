"""Kontrak data (Pydantic v2) untuk tabel Olist: skema, tipe, rentang, dan aturan bisnis."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Contract(BaseModel):
    # strict: tidak ada coercion diam-diam; forbid: kolom di luar kontrak ditolak
    model_config = ConfigDict(strict=True, extra="forbid")


class OrderContract(_Contract):
    order_id: str = Field(min_length=1)
    customer_id: str = Field(min_length=1)
    order_status: Literal[
        "created",
        "approved",
        "invoiced",
        "processing",
        "shipped",
        "delivered",
        "unavailable",
        "canceled",
    ]
    order_purchase_timestamp: datetime
    order_approved_at: datetime | None = None
    order_delivered_carrier_date: datetime | None = None
    order_delivered_customer_date: datetime | None = None
    order_estimated_delivery_date: datetime

    @model_validator(mode="after")
    def check_business_rules(self):
        if self.order_status == "delivered" and self.order_delivered_customer_date is None:
            raise ValueError("status delivered wajib punya order_delivered_customer_date")
        if (
            self.order_delivered_customer_date is not None
            and self.order_delivered_customer_date < self.order_purchase_timestamp
        ):
            raise ValueError("tanggal diterima lebih awal dari tanggal pembelian")
        if self.order_estimated_delivery_date < self.order_purchase_timestamp:
            raise ValueError("estimasi pengiriman lebih awal dari tanggal pembelian")
        return self


class OrderItemContract(_Contract):
    order_id: str = Field(min_length=1)
    order_item_id: int = Field(gt=0)
    product_id: str = Field(min_length=1)
    seller_id: str = Field(min_length=1)
    shipping_limit_date: datetime
    price: float = Field(ge=0)
    freight_value: float = Field(ge=0)


class CustomerContract(_Contract):
    customer_id: str = Field(min_length=1)
    customer_unique_id: str = Field(min_length=1)
    customer_zip_code_prefix: str = Field(min_length=1)
    customer_city: str = Field(min_length=1)
    customer_state: str = Field(min_length=2, max_length=2)


class SellerContract(_Contract):
    seller_id: str = Field(min_length=1)
    seller_zip_code_prefix: str = Field(min_length=1)
    seller_city: str = Field(min_length=1)
    seller_state: str = Field(min_length=2, max_length=2)


class ProductContract(_Contract):
    product_id: str = Field(min_length=1)
    product_category_name: str | None = None
    product_photos_qty: float | None = Field(default=None, ge=0)
    product_weight_g: float | None = Field(default=None, ge=0)
    product_length_cm: float | None = Field(default=None, ge=0)
    product_height_cm: float | None = Field(default=None, ge=0)
    product_width_cm: float | None = Field(default=None, ge=0)
