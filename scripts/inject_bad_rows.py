"""Skenario gagal #2 (karantina/fail-fast): rusak sebagian baris item pesanan di data mentah.

    python scripts/inject_bad_rows.py --fraction 0.10   # set price = -1 pada 10% baris (backup dibuat)
    python scripts/inject_bad_rows.py --restore         # kembalikan file asli
"""
import argparse
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "data" / "raw" / "olist_order_items_dataset.csv"
BAK = F.with_suffix(".csv.bak")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fraction", type=float, default=0.10)
    ap.add_argument("--restore", action="store_true")
    a = ap.parse_args()
    if a.restore:
        shutil.move(BAK, F)
        print("File asli dipulihkan.")
        return
    if not BAK.exists():
        shutil.copy(F, BAK)
    df = pd.read_csv(BAK, dtype=str)
    idx = df.sample(frac=a.fraction, random_state=1).index
    df.loc[idx, "price"] = "-1"
    df.to_csv(F, index=False)
    print(f"{len(idx)} baris dirusak (price=-1). Backup: {BAK.name}")


if __name__ == "__main__":
    main()
