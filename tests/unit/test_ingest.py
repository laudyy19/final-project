import pandas as pd
import pytest

from src.ingestion.ingest import (
    commit_watermark,
    ingest,
    month_of,
    read_manifest_months,
    read_watermark,
    select_months,
)


def test_month_of():
    assert month_of(pd.Timestamp("2017-11-05 10:00")) == "2017-11"
    assert month_of(pd.NaT) is None
    assert month_of(None) is None


def test_select_months_respects_watermark_and_limit():
    months = ["2017-03", "2017-01", "2017-02", "2017-02"]
    assert select_months(months, None) == ["2017-01", "2017-02", "2017-03"]
    assert select_months(months, "2017-01") == ["2017-02", "2017-03"]
    assert select_months(months, None, max_months=2) == ["2017-01", "2017-02"]
    assert select_months(months, "2017-03") == []


def test_watermark_never_moves_backwards(fresh_paths):
    assert read_watermark(fresh_paths) is None
    commit_watermark(["2017-02", "2017-03"], fresh_paths)
    assert read_watermark(fresh_paths) == "2017-03"
    commit_watermark(["2017-01"], fresh_paths)
    assert read_watermark(fresh_paths) == "2017-03"


def test_ingest_writes_partitions_and_is_idempotent(fresh_paths):
    months = ingest(fresh_paths)
    assert months and months == sorted(months)
    first = {p.name: p.stat().st_size for p in (fresh_paths.ingested / "orders").glob("*.parquet")}
    assert set(first) == {f"{m}.parquet" for m in months}
    assert read_manifest_months(fresh_paths) == months

    ingest(fresh_paths)  # run ulang (watermark belum dimajukan)
    second = {p.name: p.stat().st_size for p in (fresh_paths.ingested / "orders").glob("*.parquet")}
    assert first == second


def test_ingest_incremental_with_max_months(fresh_paths):
    first = ingest(fresh_paths, max_months=2)
    assert len(first) == 2
    commit_watermark(first, fresh_paths)
    second = ingest(fresh_paths, max_months=2)
    assert not set(first) & set(second)
    assert min(second) > max(first)


def test_ingest_missing_file_raises(fresh_paths):
    (fresh_paths.raw / "olist_orders_dataset.csv").unlink()
    with pytest.raises(FileNotFoundError):
        ingest(fresh_paths)
