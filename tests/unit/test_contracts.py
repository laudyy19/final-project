from datetime import datetime

import pandas as pd
import pytest
from pydantic import ValidationError

from src.validation.contracts import CustomerContract, OrderContract, OrderItemContract
from src.validation.validate import validate_frame

T0 = datetime(2017, 1, 1, 10)
T1 = datetime(2017, 1, 10, 10)
T2 = datetime(2017, 1, 20, 10)


def order(**kw):
    base = dict(order_id="o1", customer_id="c1", order_status="delivered",
                order_purchase_timestamp=T0, order_delivered_customer_date=T1,
                order_estimated_delivery_date=T2)
    base.update(kw)
    return base


def test_valid_order_passes():
    OrderContract.model_validate(order())


@pytest.mark.parametrize("override", [
    {"order_status": "unknown"},
    {"order_delivered_customer_date": None},                       # delivered tapi tanpa tanggal
    {"order_delivered_customer_date": datetime(2016, 1, 1)},        # diterima sebelum dibeli
    {"order_estimated_delivery_date": datetime(2016, 1, 1)},
    {"hacker_field": "x"},                                          # extra="forbid"
])
def test_invalid_orders_fail(override):
    with pytest.raises(ValidationError):
        OrderContract.model_validate(order(**override))


def test_item_rules():
    ok = dict(order_id="o", order_item_id=1, product_id="p", seller_id="s",
              shipping_limit_date=T0, price=10.0, freight_value=1.0)
    OrderItemContract.model_validate(ok)
    for bad in ({"price": -1.0}, {"order_item_id": 0}, {"freight_value": -0.1}):
        with pytest.raises(ValidationError):
            OrderItemContract.model_validate({**ok, **bad})


def test_customer_state_length():
    ok = dict(customer_id="c", customer_unique_id="u", customer_zip_code_prefix="123",
              customer_city="x", customer_state="SP")
    CustomerContract.model_validate(ok)
    with pytest.raises(ValidationError):
        CustomerContract.model_validate({**ok, "customer_state": "SAO"})


def test_validate_frame_splits_and_records_reason():
    df = pd.DataFrame([
        dict(order_id="a", order_item_id=1, product_id="p", seller_id="s", shipping_limit_date=T0,
             price=5.0, freight_value=1.0),
        dict(order_id="b", order_item_id=1, product_id="p", seller_id="s", shipping_limit_date=T0,
             price=-5.0, freight_value=1.0),
        dict(order_id="a", order_item_id=1, product_id="p", seller_id="s", shipping_limit_date=T0,
             price=7.0, freight_value=1.0),  # duplikat key
    ])
    valid, rejected = validate_frame(df, OrderItemContract, ["order_id", "order_item_id"])
    assert len(valid) == 1 and len(rejected) == 2
    reasons = " | ".join(rejected["reject_reason"])
    assert "price" in reasons and "duplikat" in reasons
