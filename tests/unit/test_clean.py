import pandas as pd

from src.transformation.clean import (
    clean_products,
    compute_freight_ratio,
    compute_late_flag,
    compute_outlier_bounds,
    days_between,
)


def test_late_flag():
    est = pd.Series(pd.to_datetime(["2017-01-10", "2017-01-10", "2017-01-10"]))
    dlv = pd.Series(pd.to_datetime(["2017-01-12", "2017-01-09", None]))
    flag = compute_late_flag(dlv, est)
    assert flag.iloc[0] == 1 and flag.iloc[1] == 0 and pd.isna(flag.iloc[2])


def test_days_between():
    a = pd.Series(pd.to_datetime(["2017-01-01"]))
    b = pd.Series(pd.to_datetime(["2017-01-11 12:00"]))
    assert days_between(a, b).iloc[0] == 10.5


def test_outlier_bounds():
    b = compute_outlier_bounds(pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 100.0]))
    assert b["upper"] < 100 and b["lower"] < b["q1"] < b["q3"] < b["upper"]


def test_freight_ratio_zero_price_is_na():
    r = compute_freight_ratio(pd.Series([2.0, 3.0]), pd.Series([10.0, 0.0]))
    assert r.iloc[0] == 0.2 and pd.isna(r.iloc[1])


def test_clean_products_fills_missing():
    products = pd.DataFrame({
        "product_id": ["a", "b", "c", "a"],
        "product_category_name": ["x", None, "x", "x"],
        "product_photos_qty": [1.0, 2.0, 3.0, 1.0],
        "product_weight_g": [100.0, None, 300.0, 100.0],
        "product_length_cm": [10.0, 10.0, 10.0, 10.0],
        "product_height_cm": [5.0, 5.0, 5.0, 5.0],
        "product_width_cm": [2.0, 2.0, 2.0, 2.0],
    })
    tr = pd.DataFrame({"product_category_name": ["x"], "product_category_english": ["ex"]})
    out, stats = clean_products(products, tr)
    assert len(out) == 3  # duplikat dibuang
    assert stats["category_missing_filled"] == 1
    assert out.loc[out.product_id == "b", "product_category_name"].iloc[0] == "unknown"
    assert out["product_weight_g"].notna().all()
    assert out.loc[out.product_id == "a", "product_category_english"].iloc[0] == "ex"
