"""Model klasifikasi: apakah sebuah item pesanan akan TERLAMBAT diterima?

Label  : late_flag (1 = diterima setelah tanggal estimasi). Hanya pesanan yang sudah diterima.
Fitur  : hanya informasi yang sudah diketahui SAAT pembelian (tanpa delivery_days -> mencegah leakage).
Split  : berdasarkan waktu (80% awal = train, 20% akhir = test), bukan acak.
Metrik : precision, recall, F1, ROC-AUC, PR-AUC (kelas tidak seimbang).
"""
from __future__ import annotations

import argparse

import duckdb
import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.config import Paths, get_paths
from src.utils import get_logger, now_iso, write_json

log = get_logger("train")

FEATURE_SQL = """
SELECT f.purchase_ts, f.late_flag,
       f.price, f.freight_value, f.estimated_days, f.freight_ratio,
       p.product_weight_g, p.product_volume_cm3, p.product_photos_qty,
       p.product_category_english AS product_category,
       s.seller_state, c.customer_state
FROM fact_order_items f
JOIN dim_product  p ON f.product_id  = p.product_id
JOIN dim_seller   s ON f.seller_id   = s.seller_id
JOIN dim_customer c ON f.customer_id = c.customer_id
WHERE f.late_flag IS NOT NULL
ORDER BY f.purchase_ts
"""

NUMERIC = ["price", "freight_value", "estimated_days", "freight_ratio", "product_weight_g",
           "product_volume_cm3", "product_photos_qty", "purchase_month_num", "same_state"]
CATEGORICAL = ["product_category", "seller_state", "customer_state"]
MIN_ROWS = 50


def load_dataset(paths: Paths) -> pd.DataFrame:
    con = duckdb.connect(str(paths.db_path), read_only=True)
    try:
        df = con.execute(FEATURE_SQL).df()
    finally:
        con.close()
    df["purchase_month_num"] = df["purchase_ts"].dt.month
    df["same_state"] = (df["seller_state"] == df["customer_state"]).astype(int)
    df["late_flag"] = df["late_flag"].astype(int)
    return df


def time_split(df: pd.DataFrame, test_fraction: float = 0.2):
    """Split berdasarkan waktu: semua baris sebelum cutoff -> train, sisanya -> test."""
    cutoff = df["purchase_ts"].quantile(1 - test_fraction)
    return df[df["purchase_ts"] < cutoff], df[df["purchase_ts"] >= cutoff], cutoff


def make_preprocessor(scale: bool) -> ColumnTransformer:
    num_steps = [("impute", SimpleImputer(strategy="median"))]
    if scale:
        num_steps.append(("scale", StandardScaler()))
    return ColumnTransformer([
        ("num", Pipeline(num_steps), NUMERIC),
        ("cat", Pipeline([
            ("impute", SimpleImputer(strategy="constant", fill_value="unknown")),
            ("onehot", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=0.01)),
        ]), CATEGORICAL),
    ])


def evaluate(y_true, y_pred, y_score) -> dict:
    out = {
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": None,
        "pr_auc": None,
    }
    if y_true.nunique() == 2:
        out["roc_auc"] = float(roc_auc_score(y_true, y_score))
        out["pr_auc"] = float(average_precision_score(y_true, y_score))
    return out


def train(paths: Paths | None = None) -> dict:
    paths = paths or get_paths()
    df = load_dataset(paths)
    if len(df) < MIN_ROWS:
        raise ValueError(f"Data terlalu sedikit untuk melatih model ({len(df)} baris, min {MIN_ROWS})")

    train_df, test_df, cutoff = time_split(df)
    if train_df["late_flag"].nunique() < 2 or len(test_df) == 0:
        raise ValueError("Train/test tidak memiliki dua kelas; model tidak dapat dievaluasi")
    X_tr, y_tr = train_df[NUMERIC + CATEGORICAL], train_df["late_flag"]
    X_te, y_te = test_df[NUMERIC + CATEGORICAL], test_df["late_flag"]

    candidates = {
        "logistic_regression": Pipeline([
            ("prep", make_preprocessor(scale=True)),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ]),
        "random_forest": Pipeline([
            ("prep", make_preprocessor(scale=False)),
            ("clf", RandomForestClassifier(
                n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                n_jobs=-1, random_state=42)),
        ]),
    }

    baseline = DummyClassifier(strategy="most_frequent").fit(X_tr, y_tr)
    results: dict[str, dict] = {
        "baseline_most_frequent": {
            "accuracy": float((baseline.predict(X_te) == y_te).mean()),
            **evaluate(y_te, baseline.predict(X_te), baseline.predict_proba(X_te)[:, 1]),
        }
    }
    fitted = {}
    for name, pipe in candidates.items():
        pipe.fit(X_tr, y_tr)
        pred = pipe.predict(X_te)
        score = pipe.predict_proba(X_te)[:, 1]
        results[name] = {"accuracy": float((pred == y_te).mean()), **evaluate(y_te, pred, score)}
        fitted[name] = pipe
        log.info("%s: %s", name, results[name])

    def rank(n: str):
        m = results[n]
        return m["roc_auc"] if m["roc_auc"] is not None else m["f1"]

    best = max(fitted, key=rank)
    paths.models.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": fitted[best], "features": NUMERIC + CATEGORICAL, "name": best},
                paths.models / "model.joblib")

    top_features = []
    rf = fitted["random_forest"]
    names = rf.named_steps["prep"].get_feature_names_out()
    imp = rf.named_steps["clf"].feature_importances_
    for n, v in sorted(zip(names, imp), key=lambda t: -t[1])[:10]:
        top_features.append({"feature": str(n), "importance": float(v)})

    metrics = {
        "created_at": now_iso(),
        "dataset": {
            "rows_total": int(len(df)),
            "rows_train": int(len(train_df)),
            "rows_test": int(len(test_df)),
            "time_cutoff": str(cutoff),
            "late_rate_train": float(y_tr.mean()),
            "late_rate_test": float(y_te.mean()),
        },
        "models": results,
        "best_model": best,
        "rf_top_features": top_features,
    }
    write_json(paths.reports / "model_metrics.json", metrics)
    return metrics


def main() -> None:
    argparse.ArgumentParser(description="Latih model prediksi keterlambatan").parse_args()
    m = train()
    print(f"Model terbaik: {m['best_model']}")
    for k, v in m["models"].items():
        print(k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()})


if __name__ == "__main__":
    main()
