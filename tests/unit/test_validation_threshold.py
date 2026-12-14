import pytest

from src.ingestion.ingest import ingest
from src.utils import DataQualityError
from src.validation import validate
from tests.fake_data import write_fake_olist


def test_validation_quarantines_and_passes_under_threshold(fresh_paths):
    months = ingest(fresh_paths)
    rows = validate.run(months, fresh_paths)
    assert rows
    # 2 order delivered tanpa tanggal -> masuk karantina dengan alasan tercatat
    import pandas as pd
    q = pd.concat([pd.read_parquet(p) for p in (fresh_paths.quarantine / "orders").glob("*.parquet")])
    assert len(q) == 2
    assert q["reject_reason"].str.contains("delivered").all()


def test_fail_fast_when_too_many_invalid(tmp_path):
    from src.config import Paths
    paths = Paths(tmp_path)
    write_fake_olist(paths.raw, bad_item_rows=300)  # ~ >10% item harga negatif
    months = ingest(paths)
    with pytest.raises(DataQualityError, match="FAIL-FAST"):
        validate.run(months, paths)
    assert any((paths.quarantine / "order_items").glob("*.parquet"))  # bukti tetap tersimpan
