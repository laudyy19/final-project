"""EDA langsung dari tabel analitik di DuckDB (bukan dari CSV mentah) -> grafik PNG + ringkasan JSON."""
from __future__ import annotations

import argparse

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.config import Paths, get_paths  # noqa: E402
from src.utils import get_logger, now_iso, write_json  # noqa: E402

log = get_logger("eda")

Q_LATE_SHARE = """
SELECT late_flag, count(DISTINCT order_id) AS orders
FROM fact_order_items WHERE late_flag IS NOT NULL GROUP BY late_flag ORDER BY late_flag
"""
Q_BY_STATE = """
SELECT c.customer_state AS state, count(DISTINCT f.order_id) AS orders, avg(f.late_flag) AS late_rate
FROM fact_order_items f JOIN dim_customer c USING (customer_id)
WHERE f.late_flag IS NOT NULL GROUP BY 1 HAVING count(DISTINCT f.order_id) >= 10
ORDER BY orders DESC LIMIT 10
"""
Q_MONTHLY = """
SELECT purchase_month, count(DISTINCT order_id) AS orders, avg(late_flag) AS late_rate
FROM fact_order_items GROUP BY 1 ORDER BY 1
"""
Q_ESTIMATED = """
SELECT CAST(floor(estimated_days / 7) * 7 AS INTEGER) AS est_days_bin, count(*) AS n,
       avg(late_flag) AS late_rate
FROM fact_order_items WHERE late_flag IS NOT NULL AND estimated_days IS NOT NULL
GROUP BY 1 HAVING count(*) >= 20 ORDER BY 1
"""
Q_FREIGHT = """
SELECT bucket, count(*) AS n, avg(late_flag) AS late_rate FROM (
  SELECT late_flag, ntile(5) OVER (ORDER BY freight_ratio) AS bucket
  FROM fact_order_items WHERE late_flag IS NOT NULL AND freight_ratio IS NOT NULL
) GROUP BY bucket ORDER BY bucket
"""


def run(paths: Paths | None = None) -> dict:
    paths = paths or get_paths()
    paths.figures.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(paths.db_path), read_only=True)
    try:
        share = con.execute(Q_LATE_SHARE).df()
        by_state = con.execute(Q_BY_STATE).df()
        monthly = con.execute(Q_MONTHLY).df()
        est = con.execute(Q_ESTIMATED).df()
        freight = con.execute(Q_FREIGHT).df()
    finally:
        con.close()

    # 1) proporsi terlambat
    fig, ax = plt.subplots(figsize=(5, 4))
    labels = ["Tepat waktu" if v == 0 else "Terlambat" for v in share["late_flag"]]
    ax.bar(labels, share["orders"], color=["#4c9f70", "#d9534f"][: len(labels)])
    ax.set_title("Jumlah pesanan: tepat waktu vs terlambat")
    ax.set_ylabel("Pesanan")
    fig.tight_layout()
    fig.savefig(paths.figures / "01_late_share.png", dpi=120)
    plt.close(fig)

    # 2) per negara bagian
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(by_state["state"], by_state["late_rate"] * 100, color="#5b8def")
    ax.set_title("Persentase terlambat per negara bagian pelanggan (10 terbanyak)")
    ax.set_ylabel("% terlambat")
    fig.tight_layout()
    fig.savefig(paths.figures / "02_late_by_state.png", dpi=120)
    plt.close(fig)

    # 3) tren bulanan
    fig, ax1 = plt.subplots(figsize=(8, 4))
    ax1.bar(monthly["purchase_month"], monthly["orders"], color="#c9d6f2")
    ax1.set_ylabel("Pesanan")
    ax1.tick_params(axis="x", rotation=90)
    ax2 = ax1.twinx()
    ax2.plot(monthly["purchase_month"], monthly["late_rate"] * 100, color="#d9534f", marker="o")
    ax2.set_ylabel("% terlambat")
    ax1.set_title("Tren pesanan dan persentase terlambat per bulan")
    fig.tight_layout()
    fig.savefig(paths.figures / "03_monthly_trend.png", dpi=120)
    plt.close(fig)

    # 4) estimasi hari & rasio ongkir
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4))
    a.bar(est["est_days_bin"].astype(str), est["late_rate"] * 100, color="#f0ad4e")
    a.set_title("% terlambat vs estimasi (bin 7 hari)")
    a.set_xlabel("Estimasi hari")
    b.bar(freight["bucket"].astype(str), freight["late_rate"] * 100, color="#9b59b6")
    b.set_title("% terlambat vs kuintil rasio ongkir/harga")
    b.set_xlabel("Kuintil (1=rendah)")
    fig.tight_layout()
    fig.savefig(paths.figures / "04_drivers.png", dpi=120)
    plt.close(fig)

    total = int(share["orders"].sum()) if len(share) else 0
    late = int(share.loc[share["late_flag"] == 1, "orders"].sum()) if len(share) else 0
    summary = {
        "created_at": now_iso(),
        "orders_with_delivery_info": total,
        "late_orders": late,
        "late_rate": (late / total) if total else None,
        "top_states": by_state.to_dict("records"),
        "figures": sorted(p.name for p in paths.figures.glob("*.png")),
    }
    write_json(paths.reports / "eda_summary.json", summary)
    return summary


def main() -> None:
    argparse.ArgumentParser(description="EDA dari DuckDB").parse_args()
    print(run())


if __name__ == "__main__":
    main()
