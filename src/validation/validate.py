"""Validasi kontrak data + karantina + ambang gagal (fail-fast).

* Baris valid     -> data/staging/validated/<tabel>/...
* Baris tidak valid -> data/quarantine/<tabel>/... lengkap dengan kolom reject_reason
* Jika rasio baris ditolak (per tabel, agregat run ini) > MAX_REJECT_RATIO -> DataQualityError
"""
from __future__ import annotations

import argparse

import pandas as pd
from pydantic import BaseModel, ValidationError

from src.config import Paths, get_paths, max_reject_ratio
from src.ingestion.ingest import read_manifest_months
from src.utils import (
    DataQualityError,
    get_logger,
    now_iso,
    read_parquet,
    write_json,
    write_or_remove,
    write_parquet,
)
from src.validation.contracts import (
    CustomerContract,
    OrderContract,
    OrderItemContract,
    ProductContract,
    SellerContract,
)

log = get_logger("validate")

PARTITIONED = {
    "orders": (OrderContract, ["order_id"]),
    "order_items": (OrderItemContract, ["order_id", "order_item_id"]),
}
SNAPSHOTS = {
    "customers": (CustomerContract, ["customer_id"]),
    "products": (ProductContract, ["product_id"]),
    "sellers": (SellerContract, ["seller_id"]),
}


def _records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> list dict Python murni (NaN/NaT -> None) agar cocok dengan strict mode."""
    return df.astype(object).where(df.notna(), None).to_dict("records")


def _format_errors(exc: ValidationError) -> str:
    parts = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e["loc"]) or "model"
        parts.append(f"{loc}: {e['msg']}")
    return "; ".join(parts)


def validate_frame(df: pd.DataFrame, model: type[BaseModel], key_cols: list[str]):
    """Validasi tiap baris terhadap kontrak. Return (valid_df, rejected_df)."""
    df = df.reset_index(drop=True)
    fields = list(model.model_fields)
    reasons: dict[int, str] = {}
    for idx, rec in zip(df.index, _records(df[fields])):
        try:
            model.model_validate(rec)
        except ValidationError as exc:
            reasons[idx] = _format_errors(exc)

    valid = df.drop(index=list(reasons))
    # aturan tambahan: primary key harus unik (baris kembar setelah yang pertama ditolak)
    dup_mask = valid.duplicated(subset=key_cols, keep="first")
    for idx in valid.index[dup_mask]:
        reasons[idx] = f"duplikat key {key_cols}"
    valid = valid[~dup_mask]

    rejected = df.loc[list(reasons)].copy()
    rejected["reject_reason"] = pd.Series(reasons)
    return valid.reset_index(drop=True), rejected.reset_index(drop=True)


def _process(paths: Paths, table: str, model, key, name: str) -> dict:
    src = paths.ingested / table / f"{name}.parquet"
    df = read_parquet(src)
    valid, rejected = validate_frame(df, model, key)
    write_parquet(valid, paths.validated / table / f"{name}.parquet")
    write_or_remove(rejected, paths.quarantine / table / f"{name}.parquet")
    row = {"table": table, "partition": name, "total": len(df), "valid": len(valid),
           "rejected": len(rejected)}
    log.info("%s/%s: total=%d valid=%d ditolak=%d", table, name, row["total"], row["valid"],
             row["rejected"])
    return row


def run(months: list[str] | None = None, paths: Paths | None = None) -> list[dict]:
    paths = paths or get_paths()
    months = read_manifest_months(paths) if months is None else months
    rows: list[dict] = []
    if not months:
        log.info("tidak ada bulan baru, validasi dilewati")
        return rows

    for table, (model, key) in PARTITIONED.items():
        for m in months:
            rows.append(_process(paths, table, model, key, m))
    for table, (model, key) in SNAPSHOTS.items():
        rows.append(_process(paths, table, model, key, table))

    threshold = max_reject_ratio()
    per_table: dict[str, dict] = {}
    for r in rows:
        t = per_table.setdefault(r["table"], {"total": 0, "rejected": 0})
        t["total"] += r["total"]
        t["rejected"] += r["rejected"]
    for t in per_table.values():
        t["ratio"] = round(t["rejected"] / t["total"], 6) if t["total"] else 0.0

    write_json(
        paths.staging / "_validation_summary.json",
        {"updated_at": now_iso(), "months": months, "threshold": threshold,
         "per_table": per_table, "rows": rows},
    )

    failed = {k: v for k, v in per_table.items() if v["ratio"] > threshold}
    if failed:
        detail = ", ".join(f"{k}: {v['ratio']:.1%} ({v['rejected']}/{v['total']})"
                           for k, v in failed.items())
        raise DataQualityError(
            f"FAIL-FAST: rasio baris ditolak melebihi ambang {threshold:.0%} -> {detail}. "
            f"Lihat {paths.quarantine} untuk alasan penolakan."
        )
    return rows


def main() -> None:
    argparse.ArgumentParser(description="Validasi kontrak data (Pydantic)").parse_args()
    run()


if __name__ == "__main__":
    main()
