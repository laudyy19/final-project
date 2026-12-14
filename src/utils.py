"""Fungsi pembantu: logging, I/O Parquet/JSON atomik, exception khusus."""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


class DataQualityError(RuntimeError):
    """Dilempar saat kualitas data melanggar kontrak/ambang batas (fail-fast)."""


def get_logger(name: str) -> logging.Logger:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return logging.getLogger(name)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    """Tulis Parquet secara atomik: tulis file sementara lalu ganti (replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def write_or_remove(df: pd.DataFrame, path: Path) -> None:
    """Tulis df; kalau kosong, hapus file lama agar run ulang tidak meninggalkan sisa."""
    if df.empty:
        path.unlink(missing_ok=True)
    else:
        write_parquet(df, path)


def read_parquet(path: Path, columns: list[str] | None = None) -> pd.DataFrame:
    # dtype nullable (Int64/Float64) supaya NULL tidak mengubah int jadi float
    return pd.read_parquet(path, columns=columns, dtype_backend="numpy_nullable")


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
